"""接口规范 + 解析后的端点。"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class InterfaceSpec(SQLModel, table=True):
    """上传的 Swagger / OpenAPI 文件元数据。"""
    __tablename__ = "interface_specs"

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False, index=True,
        )
    )
    filename: str = Field(max_length=255)
    # openapi 3.0 / swagger 2.0
    spec_version: str = Field(max_length=16)
    title: str = Field(max_length=255, default="")
    base_url: str | None = Field(default=None, max_length=512)
    # 原始 JSON 存库(方便后续重新解析)
    raw_spec: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )

    uploaded_by: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=False)
    )
    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )


class ApiEndpoint(SQLModel, table=True):
    """解析后的单个 API 端点。"""
    __tablename__ = "api_endpoints"

    id: int | None = Field(default=None, primary_key=True)
    spec_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("interface_specs.id", ondelete="CASCADE"),
            nullable=False, index=True,
        )
    )
    project_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False, index=True,
        )
    )
    method: str = Field(max_length=8)       # GET / POST / PUT / DELETE / PATCH
    path: str = Field(max_length=512)        # /api/users/{id}
    summary: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    tags: list[str] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    # 参数列表:[{"name":"id","in":"path","required":true,"type":"integer"}, ...]
    parameters: list[dict[str, Any]] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    # 请求 body schema(简化后的 JSON Schema 片段)
    request_body: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    # 响应 schema:{status_code: schema_fragment}
    responses: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
