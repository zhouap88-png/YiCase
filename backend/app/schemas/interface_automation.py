"""接口自动化相关 schema。"""
from datetime import datetime
from typing import Any

from sqlmodel import SQLModel


class InterfaceSpecPublic(SQLModel):
    id: int
    project_id: int
    filename: str
    spec_version: str
    title: str
    base_url: str | None
    uploaded_by: int
    created_at: datetime


class ApiEndpointPublic(SQLModel):
    id: int
    spec_id: int
    project_id: int
    method: str
    path: str
    summary: str | None
    description: str | None
    tags: list[str] | None
    parameters: list[dict[str, Any]] | None
    request_body: dict[str, Any] | None
    responses: dict[str, Any] | None
    created_at: datetime


class ApiEndpointListItem(SQLModel):
    """列表页精简字段。"""
    id: int
    spec_id: int
    method: str
    path: str
    summary: str | None
    tags: list[str] | None


class SwaggerUploadResponse(SQLModel):
    """上传 + 解析后的汇总。"""
    spec: InterfaceSpecPublic
    endpoints_count: int
    endpoints: list[ApiEndpointPublic]
