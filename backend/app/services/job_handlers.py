"""Job 类型 → 处理函数 注册表。worker 按 job.type 分发到这里。

handler 签名:(job, ws, report) -> dict
  job    : 当前 Job(读 payload / owner_id;状态与进度更新交给 worker / report)
  ws     : 领域写库用的 work session(与 worker 管 Job 的 session 隔离,互不干扰事务)
  report : report(current=, total=, message=, log=) 进度心跳;内部检查取消并即时落库

handler 返回的 dict 会写入 Job.result。
"""
from collections.abc import Callable

from sqlmodel import Session, select

from app.models.automation_scenario import AutomationScenario
from app.models.endpoint_match import EndpointMatch
from app.models.interface_spec import ApiEndpoint
from app.models.job import Job
from app.models.module import Module
from app.models.requirement import RequirementPoint
from app.models.test_point import TestPoint
from app.services import generation_service, scenario_generator
from app.services.generation_service import _call_with_retry, TRANSIENT_ERRORS
from app.services.scenario_generator import _all_body_fields

# job.type -> handler
HANDLERS: dict[str, Callable[[Job, Session, Callable], dict]] = {}


def handler(job_type: str) -> Callable:
    def deco(fn: Callable) -> Callable:
        HANDLERS[job_type] = fn
        return fn

    return deco


@handler("sow_generation")
def run_sow_generation(job: Job, ws: Session, report: Callable) -> dict:
    """按模块逐阶段生成/优化,复用 generation_service。

    支持 stages: test_points / test_cases / test_case_optimization。
    进度粒度:需求点级别(test_points)、批次级别(test_cases/optimization)。
    """
    payload = job.payload or {}
    module_ids: list[int] = payload.get("module_ids", [])
    stages: list[str] = payload.get("stages") or ["test_points", "test_cases"]

    # 预算总进度单元:需求点数(test_points 阶段)+ 批次数(test_cases 阶段)
    total_units = 0
    for mid in module_ids:
        if "test_points" in stages:
            rps = ws.exec(
                select(RequirementPoint).where(RequirementPoint.module_id == mid)
            ).all()
            total_units += len(rps)
        if "test_cases" in stages:
            tps = ws.exec(
                select(TestPoint)
                .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
                .where(RequirementPoint.module_id == mid)
            ).all()
            total_units += max(1, (len(tps) + 4) // 5)  # 每 5 个一批

    done = [0]  # 可变容器,sub 闭包可修改
    total_cases = 0
    total_errors = 0
    report(current=0, total=max(total_units, 1), message="开始生成")

    # service 细粒度回调:每次调用 = 处理完一个需求点或一批用例
    def sub(_cur: int, _tot: int, msg: str) -> None:
        done[0] += 1
        report(current=done[0], message=msg)

    for module_id in module_ids:
        module = ws.get(Module, module_id)
        name = module.name if module else f"#{module_id}"

        if "test_points" in stages:
            report(log=f"▶ 「{name}」生成测试点…")
            res = generation_service.generate_test_points_for_module(
                module_id, ws, job.owner_id, progress_cb=sub
            )
            errs = res.get("errors") or []
            total_errors += len(errs)
            skipped = res.get("skipped", 0)
            line = f"  ✓ 测试点 {res.get('test_points_created', 0)} 个"
            if skipped:
                line += f"(跳过 {skipped} 个已有)"
            if errs:
                line += f"(⚠ {len(errs)} 个失败)"
            report(log=line)

        if "test_cases" in stages:
            report(log=f"▶ 「{name}」设计测试用例…")
            res = generation_service.design_test_cases_for_module(
                module_id, ws, job.owner_id, progress_cb=sub
            )
            created = res.get("test_cases_created", 0)
            total_cases += created
            errs = res.get("errors") or []
            total_errors += len(errs)
            line = f"  ✓ 测试用例 {created} 个"
            if errs:
                line += f"(⚠ {len(errs)} 个失败)"
            report(log=line)

        if "test_case_optimization" in stages:
            report(log=f"▶ 「{name}」优化用例…")
            res = generation_service.optimize_test_cases_for_module(
                module_id, ws, job.owner_id, progress_cb=sub
            )
            optimized = res.get("cases_optimized", 0)
            total_cases += optimized
            errs = res.get("errors") or []
            total_errors += len(errs)
            line = f"  ✓ 优化 {optimized}/{res.get('cases_processed', 0)} 个"
            if errs:
                line += f"(⚠ {len(errs)} 个批次失败)"
            report(log=line)

    summary = f"完成 · 共处理 {total_cases} 个用例"
    if total_errors:
        summary += f";{total_errors} 项失败(多为 LLM 调用错误,检查 AI 配置 / one-api 连通)"
    report(log=summary)
    return {
        "test_cases_created": total_cases,
        "modules": len(module_ids),
        "errors": total_errors,
    }


@handler("scenario_generation")
def run_scenario_generation(job: Job, ws: Session, report: Callable) -> dict:
    """生成场景清单 IR:契约层(纯程序)+ 业务层(AI)。"""
    from app.services.llm_client import generate_business_scenarios
    from app.services import ai_config_service

    payload = job.payload or {}
    project_id: int = payload.get("project_id", 0)

    report(current=0, total=2, message="开始生成场景")

    # 1. 契约层(纯程序)
    report(log="▶ 契约层场景生成(纯程序)…")
    contract_scenarios = scenario_generator.generate_contract_scenarios(project_id, ws)
    report(current=1, log=f"  ✓ 契约层场景 {len(contract_scenarios)} 个")

    # 2. 业务层(AI)
    report(log="▶ 业务层场景生成(AI)…")
    business_count = 0
    errors = 0

    # 取有匹配的端点,逐个生成业务场景
    matched_ep_ids = {
        m.endpoint_id for m in ws.exec(
            select(EndpointMatch).where(EndpointMatch.project_id == project_id)
        )
    }
    cfg = ai_config_service.resolve_task("test_case_design", ws)  # 复用现有任务配置

    for ep_id in matched_ep_ids:
        ep = ws.get(ApiEndpoint, ep_id)
        if not ep:
            continue

        # 取关联的需求点
        match = ws.exec(
            select(EndpointMatch).where(EndpointMatch.endpoint_id == ep_id)
        ).first()
        rp = ws.get(RequirementPoint, match.requirement_point_id) if match else None

        # 取该需求点下已有的测试点(作为种子)
        tp_seeds = []
        if rp:
            tps = ws.exec(
                select(TestPoint).where(TestPoint.requirement_point_id == rp.id)
            ).all()
            tp_seeds = [{"content": tp.title, "design_method": tp.design_method} for tp in tps[:5]]

        endpoint_info = {
            "method": ep.method,
            "path": ep.path,
            "summary": ep.summary or "",
            "description": ep.description or "",
            "body_fields": _all_body_fields(ep),
            "response_codes": list((ep.responses or {}).keys()),
        }

        try:
            result = _call_with_retry(
                generate_business_scenarios,
                endpoint_info,
                requirement_content=rp.content if rp else "",
                test_points=tp_seeds,
                model=cfg.model_name,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                system_prompt=cfg.system_prompt,
            )
            for draft in result.scenarios:
                scenario = AutomationScenario(
                    project_id=project_id,
                    endpoint_id=ep.id,
                    requirement_point_id=match.requirement_point_id if match else None,
                    scenario_type="business",
                    name=draft.name,
                    description=draft.description,
                    priority=draft.priority,
                    input=draft.input,
                    assertions=[a.model_dump() for a in draft.assertions],
                    source="ai",
                )
                ws.add(scenario)
                business_count += 1
            ws.commit()
        except TRANSIENT_ERRORS:
            errors += 1
            continue

    report(current=2, log=f"  ✓ 业务层场景 {business_count} 个")

    summary = f"完成 · 契约层 {len(contract_scenarios)} 个 + 业务层 {business_count} 个场景"
    if errors:
        summary += f";{errors} 个端点的业务场景生成失败"
    report(log=summary)
    return {
        "contract_scenarios": len(contract_scenarios),
        "business_scenarios": business_count,
        "errors": errors,
    }


def _all_body_fields(ep) -> list[str]:
    rb = ep.request_body or {}
    schema = rb.get("schema") or {}
    return schema.get("properties") or []


@handler("test_case_optimization")
def run_test_case_optimization(job: Job, ws: Session, report: Callable) -> dict:
    """按模块优化测试用例(第 4 阶段智能体)。"""
    payload = job.payload or {}
    module_ids = payload.get("module_ids", [])

    total_units = len(module_ids)
    done = [0]
    total_optimized = 0
    total_errors = 0
    report(current=0, total=max(total_units, 1), message="开始优化用例")

    def sub(_cur, _tot, msg):
        done[0] += 1
        report(current=done[0], message=msg)

    for module_id in module_ids:
        module = ws.get(Module, module_id)
        name = module.name if module else f"#{module_id}"
        report(log=f"▶ 「{name}」优化用例…")
        res = generation_service.optimize_test_cases_for_module(module_id, ws, job.owner_id, progress_cb=sub)
        optimized = res.get("cases_optimized", 0)
        total_optimized += optimized
        errs = res.get("errors") or []
        total_errors += len(errs)
        cp = res.get("cases_processed", 0); line = f"  ✓ 优化 {optimized}/{cp} 个"
        if errs: line += f"(⚠ {len(errs)} 个批次失败)"
        report(log=line)

    summary = f"完成 · 共优化 {total_optimized} 个用例"
    if total_errors: summary += f";{total_errors} 个批次失败"
    report(log=summary)
    return {"cases_optimized": total_optimized, "modules": len(module_ids), "errors": total_errors}
