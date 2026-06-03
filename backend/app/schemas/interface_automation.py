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


# === M2: 端点↔需求点匹配 ===


class EndpointMatchPublic(SQLModel):
    id: int
    endpoint_id: int
    requirement_point_id: int
    project_id: int
    confidence: float
    match_source: str
    created_at: datetime


class EndpointMatchDetail(SQLModel):
    """匹配详情(含端点和需求点信息)。"""
    id: int
    endpoint_id: int
    endpoint_method: str
    endpoint_path: str
    endpoint_summary: str | None
    requirement_point_id: int
    requirement_point_code: str
    requirement_point_title: str
    confidence: float
    match_source: str


class MatchCreate(SQLModel):
    """手动创建匹配。"""
    endpoint_id: int
    requirement_point_id: int


# === M3: 场景清单 IR ===


class ScenarioPublic(SQLModel):
    id: int
    project_id: int
    endpoint_id: int
    requirement_point_id: int | None
    scenario_type: str  # contract / business
    name: str
    description: str | None
    priority: str
    input: dict
    assertions: list[dict]
    source: str  # program / ai
    created_at: datetime
