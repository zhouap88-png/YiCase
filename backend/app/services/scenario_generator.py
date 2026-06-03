"""场景清单 IR 生成器。

契约层:纯程序,零 AI。从 endpoint schema 推导测试场景。
业务层:AI,从需求点 + 端点信息生成业务断言和跨接口流程。
"""
from typing import Any

from sqlmodel import Session, select

from app.models.automation_scenario import AutomationScenario
from app.models.endpoint_match import EndpointMatch
from app.models.interface_spec import ApiEndpoint
from app.models.requirement import RequirementPoint
from app.models.test_point import TestPoint


def _make_scenario(
    *,
    project_id: int,
    endpoint_id: int,
    requirement_point_id: int | None,
    scenario_type: str,
    name: str,
    description: str,
    priority: str,
    input_data: dict[str, Any],
    assertions: list[dict[str, Any]],
    source: str = "program",
) -> AutomationScenario:
    return AutomationScenario(
        project_id=project_id,
        endpoint_id=endpoint_id,
        requirement_point_id=requirement_point_id,
        scenario_type=scenario_type,
        name=name,
        description=description,
        priority=priority,
        input=input_data,
        assertions=assertions,
        source=source,
    )


def _path_params(ep: ApiEndpoint) -> list[dict]:
    """提取路径参数。"""
    return [p for p in (ep.parameters or []) if p.get("in") == "path"]


def _query_params(ep: ApiEndpoint) -> list[dict]:
    return [p for p in (ep.parameters or []) if p.get("in") == "query"]


def _required_body_fields(ep: ApiEndpoint) -> list[str]:
    """从 request_body schema 提取必填字段。"""
    rb = ep.request_body or {}
    schema = rb.get("schema") or {}
    return schema.get("required") or []


def _all_body_fields(ep: ApiEndpoint) -> list[str]:
    """从 request_body schema 提取所有字段名。"""
    rb = ep.request_body or {}
    schema = rb.get("schema") or {}
    return schema.get("properties") or []


def _response_codes(ep: ApiEndpoint) -> list[str]:
    """返回定义的响应状态码列表。"""
    return list((ep.responses or {}).keys())


# === 契约层场景生成(纯程序) ===


def generate_contract_scenarios(
    project_id: int, session: Session
) -> list[AutomationScenario]:
    """对项目下所有有匹配的端点,用规则推导契约层场景。"""
    # 清除旧的契约层场景
    old = session.exec(
        select(AutomationScenario).where(
            AutomationScenario.project_id == project_id,
            AutomationScenario.scenario_type == "contract",
        )
    ).all()
    for s in old:
        session.delete(s)

    # 取有匹配的端点
    matched_ep_ids = {
        m.endpoint_id
        for m in session.exec(
            select(EndpointMatch).where(EndpointMatch.project_id == project_id)
        )
    }
    endpoints = session.exec(
        select(ApiEndpoint).where(ApiEndpoint.project_id == project_id)
    ).all()

    scenarios: list[AutomationScenario] = []

    for ep in endpoints:
        # 每个端点取第一个匹配的需求点(用于关联)
        rp_id = None
        match = session.exec(
            select(EndpointMatch).where(EndpointMatch.endpoint_id == ep.id)
        ).first()
        if match:
            rp_id = match.requirement_point_id

        # 1. 正向场景:正确调用
        scenarios.append(_make_scenario(
            project_id=project_id,
            endpoint_id=ep.id,
            requirement_point_id=rp_id,
            scenario_type="contract",
            name=f"{ep.method} {ep.path} — 正向调用",
            description=f"正确调用 {ep.summary or ep.path},验证响应状态码和 schema",
            priority="P0",
            input_data=_build_valid_input(ep),
            assertions=[
                {"type": "status_code", "expected": _success_code(ep)},
                {"type": "response_schema", "schema": _response_schema_for_code(ep, _success_code(ep))},
            ],
        ))

        # 2. 必填字段缺失
        required_fields = _required_body_fields(ep)
        for field in required_fields:
            scenarios.append(_make_scenario(
                project_id=project_id,
                endpoint_id=ep.id,
                requirement_point_id=rp_id,
                scenario_type="contract",
                name=f"{ep.method} {ep.path} — 缺少必填字段 {field}",
                description=f"请求体缺少必填字段 '{field}',期望返回 400/422",
                priority="P0",
                input_data=_build_input_missing_field(ep, field),
                assertions=[
                    {"type": "status_code", "expected": "4xx"},
                ],
            ))

        # 3. 必填查询参数缺失
        required_qp = [p for p in _query_params(ep) if p.get("required")]
        for p in required_qp:
            scenarios.append(_make_scenario(
                project_id=project_id,
                endpoint_id=ep.id,
                requirement_point_id=rp_id,
                scenario_type="contract",
                name=f"{ep.method} {ep.path} — 缺少查询参数 {p['name']}",
                description=f"缺少必填查询参数 '{p['name']}',期望返回 400",
                priority="P1",
                input_data=_build_input_missing_query(ep, p["name"]),
                assertions=[
                    {"type": "status_code", "expected": "4xx"},
                ],
            ))

        # 4. 路径参数类型错误
        for p in _path_params(ep):
            if p.get("type") in ("integer", "number"):
                scenarios.append(_make_scenario(
                    project_id=project_id,
                    endpoint_id=ep.id,
                    requirement_point_id=rp_id,
                    scenario_type="contract",
                    name=f"{ep.method} {ep.path} — 路径参数 {p['name']} 类型错误",
                    description=f"路径参数 '{p['name']}' 传入非数字值,期望返回 400/404",
                    priority="P1",
                    input_data=_build_input_bad_path_type(ep, p["name"]),
                    assertions=[
                        {"type": "status_code", "expected": "4xx"},
                    ],
                ))

        # 5. 边界值:数字参数传 0 和负数
        for p in _query_params(ep) + _path_params(ep):
            if p.get("type") in ("integer", "number"):
                scenarios.append(_make_scenario(
                    project_id=project_id,
                    endpoint_id=ep.id,
                    requirement_point_id=rp_id,
                    scenario_type="contract",
                    name=f"{ep.method} {ep.path} — {p['name']} = 0",
                    description=f"参数 '{p['name']}' 传入 0,验证边界处理",
                    priority="P2",
                    input_data=_build_input_with_value(ep, p["name"], 0),
                    assertions=[
                        {"type": "status_code_range", "min": 200, "max": 499},
                    ],
                ))

        # 6. 错误码覆盖:对 401/403/404 触发场景
        for code in _response_codes(ep):
            if code == "401":
                scenarios.append(_make_scenario(
                    project_id=project_id,
                    endpoint_id=ep.id,
                    requirement_point_id=rp_id,
                    scenario_type="contract",
                    name=f"{ep.method} {ep.path} — 未认证访问",
                    description="不带 Authorization 头调用,期望返回 401",
                    priority="P0",
                    input_data=_build_input_no_auth(ep),
                    assertions=[{"type": "status_code", "expected": 401}],
                ))
            elif code == "404":
                scenarios.append(_make_scenario(
                    project_id=project_id,
                    endpoint_id=ep.id,
                    requirement_point_id=rp_id,
                    scenario_type="contract",
                    name=f"{ep.method} {ep.path} — 资源不存在",
                    description="使用不存在的 ID,期望返回 404",
                    priority="P1",
                    input_data=_build_input_nonexistent_id(ep),
                    assertions=[{"type": "status_code", "expected": 404}],
                ))

    session.add_all(scenarios)
    session.commit()
    return scenarios


# === 辅助:构建 input 数据 ===


def _build_valid_input(ep: ApiEndpoint) -> dict:
    """构建一个合法的输入(占位值)。"""
    input_data: dict[str, Any] = {"path_params": {}, "query_params": {}, "headers": {}}
    for p in _path_params(ep):
        input_data["path_params"][p["name"]] = f"{{{p['name']}}}"  # 占位
    for p in _query_params(ep):
        input_data["query_params"][p["name"]] = f"{{{p['name']}}}"
    rb = ep.request_body or {}
    schema = rb.get("schema") or {}
    fields = schema.get("properties") or []
    body = {}
    for f in fields:
        body[f] = f"{{test_{f}}}"
    if body:
        input_data["body"] = body
    return input_data


def _build_input_missing_field(ep: ApiEndpoint, missing_field: str) -> dict:
    data = _build_valid_input(ep)
    body = dict(data.get("body") or {})
    body.pop(missing_field, None)
    data["body"] = body
    return data


def _build_input_missing_query(ep: ApiEndpoint, missing_param: str) -> dict:
    data = _build_valid_input(ep)
    data["query_params"].pop(missing_param, None)
    return data


def _build_input_bad_path_type(ep: ApiEndpoint, param_name: str) -> dict:
    data = _build_valid_input(ep)
    data["path_params"][param_name] = "not_a_number"
    return data


def _build_input_with_value(ep: ApiEndpoint, param_name: str, value) -> dict:
    data = _build_valid_input(ep)
    if param_name in data["path_params"]:
        data["path_params"][param_name] = value
    else:
        data["query_params"][param_name] = value
    return data


def _build_input_no_auth(ep: ApiEndpoint) -> dict:
    data = _build_valid_input(ep)
    data["headers"] = {}  # 不带 Authorization
    return data


def _build_input_nonexistent_id(ep: ApiEndpoint) -> dict:
    data = _build_valid_input(ep)
    for k in data["path_params"]:
        if "id" in k.lower():
            data["path_params"][k] = 999999
            break
    return data


def _success_code(ep: ApiEndpoint) -> int:
    """取第一个 2xx 状态码。"""
    for code in (ep.responses or {}):
        if code.startswith("2"):
            return int(code)
    return 200


def _response_schema_for_code(ep: ApiEndpoint, code: int) -> dict | None:
    resp = (ep.responses or {}).get(str(code)) or {}
    return resp.get("schema")
