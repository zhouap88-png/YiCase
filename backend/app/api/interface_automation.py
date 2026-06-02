"""接口自动化 API: Swagger 上传 + 端点解析。"""
import json

import yaml
from fastapi import APIRouter, HTTPException, UploadFile, status
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.interface_spec import ApiEndpoint, InterfaceSpec
from app.models.project import Project
from app.schemas.interface_automation import (
    ApiEndpointListItem,
    ApiEndpointPublic,
    InterfaceSpecPublic,
    SwaggerUploadResponse,
)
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
