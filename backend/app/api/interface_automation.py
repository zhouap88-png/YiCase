"""接口自动化 API: Swagger 上传 + 端点解析 + M2 匹配 + M3 场景 + M4 导出。"""
import json

import yaml
from fastapi import APIRouter, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.automation_scenario import AutomationScenario
from app.models.endpoint_match import EndpointMatch
from app.models.interface_spec import ApiEndpoint, InterfaceSpec
from app.models.job import Job
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.schemas.interface_automation import (
    ApiEndpointListItem,
    ApiEndpointPublic,
    EndpointMatchDetail,
    EndpointMatchPublic,
    InterfaceSpecPublic,
    MatchCreate,
    ScenarioPublic,
    SwaggerUploadResponse,
)
from app.schemas.job import JobRead
from app.services import job_queue, match_service, scenario_generator
from app.services.swagger_parser import parse_spec

router = APIRouter(tags=["interface-automation"])


def _verify_project(project_id: int, session: Session, user_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.post(
    "/projects/{project_id}/swagger",
    response_model=SwaggerUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="上传 Swagger/OpenAPI 文件并解析端点",
)
async def upload_swagger(
    project_id: int,
    file: UploadFile,
    session: SessionDep,
    user: CurrentUser,
) -> SwaggerUploadResponse:
    _verify_project(project_id, session, user.id)

    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "Swagger file too large (max 2MB)",
        )

    # 解析 JSON 或 YAML
    try:
        if file.filename and file.filename.endswith((".yaml", ".yml")):
            raw = yaml.safe_load(content)
        else:
            raw = json.loads(content)
    except Exception as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Invalid file format: {exc}",
        ) from exc

    if not isinstance(raw, dict):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File must be a JSON/YAML object")

    # 解析 spec
    try:
        result = parse_spec(raw)
    except Exception as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Failed to parse spec: {exc}",
        ) from exc

    # 存 InterfaceSpec
    spec = InterfaceSpec(
        project_id=project_id,
        filename=file.filename or "untitled.json",
        spec_version=result["version"],
        title=result["title"],
        base_url=result["base_url"],
        raw_spec=raw,
        uploaded_by=user.id,
    )
    session.add(spec)
    session.flush()

    # 存 ApiEndpoint
    endpoints: list[ApiEndpoint] = []
    for ep in result["endpoints"]:
        endpoint = ApiEndpoint(
            spec_id=spec.id,
            project_id=project_id,
            method=ep["method"],
            path=ep["path"],
            summary=ep.get("summary"),
            description=ep.get("description"),
            tags=ep.get("tags"),
            parameters=ep.get("parameters"),
            request_body=ep.get("request_body"),
            responses=ep.get("responses"),
        )
        session.add(endpoint)
        endpoints.append(endpoint)

    session.commit()
    session.refresh(spec)
    for ep in endpoints:
        session.refresh(ep)

    return SwaggerUploadResponse(
        spec=InterfaceSpecPublic(
            id=spec.id,
            project_id=spec.project_id,
            filename=spec.filename,
            spec_version=spec.spec_version,
            title=spec.title,
            base_url=spec.base_url,
            uploaded_by=spec.uploaded_by,
            created_at=spec.created_at,
        ),
        endpoints_count=len(endpoints),
        endpoints=[
            ApiEndpointPublic(
                id=ep.id,
                spec_id=ep.spec_id,
                project_id=ep.project_id,
                method=ep.method,
                path=ep.path,
                summary=ep.summary,
                description=ep.description,
                tags=ep.tags,
                parameters=ep.parameters,
                request_body=ep.request_body,
                responses=ep.responses,
                created_at=ep.created_at,
            )
            for ep in endpoints
        ],
    )


@router.get(
    "/projects/{project_id}/specs",
    response_model=list[InterfaceSpecPublic],
    summary="项目已上传的接口规范列表",
)
def list_specs(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> list[InterfaceSpec]:
    _verify_project(project_id, session, user.id)
    stmt = (
        select(InterfaceSpec)
        .where(InterfaceSpec.project_id == project_id)
        .order_by(InterfaceSpec.created_at.desc())
    )
    return list(session.exec(stmt))


@router.get(
    "/projects/{project_id}/endpoints",
    response_model=list[ApiEndpointListItem],
    summary="项目所有端点列表(可按 spec_id / method / tag 过滤)",
)
def list_endpoints(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    spec_id: int | None = None,
    method: str | None = None,
    tag: str | None = None,
) -> list[ApiEndpoint]:
    _verify_project(project_id, session, user.id)
    stmt = (
        select(ApiEndpoint)
        .where(ApiEndpoint.project_id == project_id)
    )
    if spec_id is not None:
        stmt = stmt.where(ApiEndpoint.spec_id == spec_id)
    if method:
        stmt = stmt.where(ApiEndpoint.method == method.upper())
    stmt = stmt.order_by(ApiEndpoint.path, ApiEndpoint.method)
    results = list(session.exec(stmt))
    # tag 过滤在 Python 层做(SQL JSON 查询语法跨 DB 不一致)
    if tag:
        results = [ep for ep in results if ep.tags and tag in ep.tags]
    return results


@router.delete(
    "/specs/{spec_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除接口规范及其所有端点",
)
def delete_spec(
    spec_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> None:
    spec = session.get(InterfaceSpec, spec_id)
    if spec is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Spec not found")
    project = session.get(Project, spec.project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Spec not found")
    session.delete(spec)
    session.commit()


# === M2: 端点↔需求点匹配 ===


@router.post(
    "/projects/{project_id}/endpoint-matches/auto",
    response_model=list[EndpointMatchPublic],
    summary="自动匹配端点↔需求点(清除旧的自动匹配,重新生成)",
)
def auto_match_endpoints(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> list[EndpointMatch]:
    _verify_project(project_id, session, user.id)
    return match_service.auto_match(project_id, session)


@router.get(
    "/projects/{project_id}/endpoint-matches",
    response_model=list[EndpointMatchDetail],
    summary="获取项目端点匹配列表(含端点和需求点详情)",
)
def list_matches(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    endpoint_id: int | None = None,
    requirement_point_id: int | None = None,
) -> list[dict]:
    _verify_project(project_id, session, user.id)
    stmt = select(EndpointMatch).where(EndpointMatch.project_id == project_id)
    if endpoint_id is not None:
        stmt = stmt.where(EndpointMatch.endpoint_id == endpoint_id)
    if requirement_point_id is not None:
        stmt = stmt.where(EndpointMatch.requirement_point_id == requirement_point_id)
    stmt = stmt.order_by(EndpointMatch.confidence.desc())

    matches = list(session.exec(stmt))
    if not matches:
        return []

    # 批量查端点和需求点
    ep_ids = {m.endpoint_id for m in matches}
    rp_ids = {m.requirement_point_id for m in matches}
    endpoints = {ep.id: ep for ep in session.exec(select(ApiEndpoint).where(ApiEndpoint.id.in_(ep_ids)))}
    rps = {rp.id: rp for rp in session.exec(select(RequirementPoint).where(RequirementPoint.id.in_(rp_ids)))}

    result = []
    for m in matches:
        ep = endpoints.get(m.endpoint_id)
        rp = rps.get(m.requirement_point_id)
        if ep and rp:
            result.append(EndpointMatchDetail(
                id=m.id,
                endpoint_id=m.endpoint_id,
                endpoint_method=ep.method,
                endpoint_path=ep.path,
                endpoint_summary=ep.summary,
                requirement_point_id=m.requirement_point_id,
                requirement_point_code=rp.code,
                requirement_point_title=rp.title,
                confidence=m.confidence,
                match_source=m.match_source,
            ))
    return result


@router.post(
    "/projects/{project_id}/endpoint-matches",
    response_model=EndpointMatchPublic,
    status_code=status.HTTP_201_CREATED,
    summary="手动创建端点↔需求点匹配",
)
def create_match(
    project_id: int,
    payload: MatchCreate,
    session: SessionDep,
    user: CurrentUser,
) -> EndpointMatch:
    _verify_project(project_id, session, user.id)
    # 校验端点属于该项目
    ep = session.get(ApiEndpoint, payload.endpoint_id)
    if ep is None or ep.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Endpoint not found")
    # 校验需求点属于该项目
    rp = session.get(RequirementPoint, payload.requirement_point_id)
    if rp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Requirement point not found")
    from app.models.module import Module
    module = session.get(Module, rp.module_id)
    if module is None or module.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Requirement point not found")
    # 检查重复
    existing = session.exec(
        select(EndpointMatch).where(
            EndpointMatch.endpoint_id == payload.endpoint_id,
            EndpointMatch.requirement_point_id == payload.requirement_point_id,
        )
    ).first()
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Match already exists")
    match = EndpointMatch(
        endpoint_id=payload.endpoint_id,
        requirement_point_id=payload.requirement_point_id,
        project_id=project_id,
        confidence=1.0,
        match_source="manual",
    )
    session.add(match)
    session.commit()
    session.refresh(match)
    return match


@router.delete(
    "/endpoint-matches/{match_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除匹配",
)
def delete_match(
    match_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> None:
    match = session.get(EndpointMatch, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found")
    project = session.get(Project, match.project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found")
    session.delete(match)
    session.commit()


# === M3: 场景清单 IR ===


@router.post(
    "/projects/{project_id}/scenarios/generate",
    response_model=JobRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="生成场景清单(契约层 + 业务层),入队后台 Job",
)
def generate_scenarios(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> Job:
    _verify_project(project_id, session, user.id)
    return job_queue.enqueue(
        session,
        type="scenario_generation",
        payload={"project_id": project_id},
        owner_id=user.id,
        project_id=project_id,
    )


@router.get(
    "/projects/{project_id}/scenarios",
    response_model=list[ScenarioPublic],
    summary="获取项目场景列表(可按 type/endpoint_id 过滤)",
)
def list_scenarios(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    scenario_type: str | None = None,
    endpoint_id: int | None = None,
) -> list[AutomationScenario]:
    _verify_project(project_id, session, user.id)
    stmt = select(AutomationScenario).where(AutomationScenario.project_id == project_id)
    if scenario_type:
        stmt = stmt.where(AutomationScenario.scenario_type == scenario_type)
    if endpoint_id is not None:
        stmt = stmt.where(AutomationScenario.endpoint_id == endpoint_id)
    stmt = stmt.order_by(AutomationScenario.created_at.desc())
    return list(session.exec(stmt))


@router.delete(
    "/scenarios/{scenario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除场景",
)
def delete_scenario(
    scenario_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> None:
    scenario = session.get(AutomationScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scenario not found")
    project = session.get(Project, scenario.project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scenario not found")
    session.delete(scenario)
    session.commit()


# === M4: 脚本渲染 + 导出 ===


@router.get("/projects/{project_id}/scenarios/export")
def export_scripts(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    format: str = Query("all", pattern="^(all|pytest|postman|java)$"),
) -> StreamingResponse:
    """把场景 IR 渲染成可执行脚本并打包成 ZIP 下载。"""
    from app.services.script_renderer import render_and_zip

    project = _verify_project(project_id, session, user.id)

    scenarios = session.exec(
        select(AutomationScenario).where(AutomationScenario.project_id == project_id)
    ).all()
    if not scenarios:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No scenarios found. Generate them first.")

    # 查端点 base_url
    first_ep = session.exec(
        select(ApiEndpoint).where(ApiEndpoint.project_id == project_id)
    ).first()
    spec = session.get(InterfaceSpec, first_ep.spec_id) if first_ep else None
    base_url = spec.base_url if spec and spec.base_url else "http://localhost:8000"

    # 序列化场景
    scenario_dicts = []
    for s in scenarios:
        ep = session.get(ApiEndpoint, s.endpoint_id)
        scenario_dicts.append({
            "name": s.name,
            "description": s.description or "",
            "priority": s.priority,
            "scenario_type": s.scenario_type,
            "input": {
                **s.input,
                "_method": ep.method if ep else "GET",
                "_path": ep.path if ep else "/",
            },
            "assertions": s.assertions,
        })

    formats = ["pytest", "postman", "java"] if format == "all" else [format]
    zip_bytes = render_and_zip(scenario_dicts, project.name, base_url, formats)

    import io
    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={project.name}-api-tests.zip"},
    )
