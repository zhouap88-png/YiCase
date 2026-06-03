"""接口自动化场景清单 IR(中间表示)。

一个场景 = 一次可执行的测试:关联一个端点(+ 可选的需求点),包含输入和断言。
scenario_type 区分契约层(纯程序推导)和业务层(AI 生成)。
"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class AutomationScenario(SQLModel, table=True):
    __tablename__ = "automation_scenarios"

    id: int | None = Field(default=None, primary_key=True)

    project_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    endpoint_id: int = Field(
        sa_column=Column(
            Integer, ForeignKey("api_endpoints.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    requirement_point_id: int | None = Field(
        default=None,
        sa_column=Column(
            Integer, ForeignKey("requirement_points.id", ondelete="SET NULL"), nullable=True
        ),
    )

    # contract / business
    scenario_type: str = Field(max_length=16, index=True)
    name: str = Field(max_length=255)
    description: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    priority: str = Field(default="P1", max_length=8)

    # IR 核心:输入参数 + 断言
    # input: {path_params: {}, query_params: {}, headers: {}, body: {...}}
    input: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    # assertions: [{type: "status_code", expected: 400}, {type: "field_missing", field: "name"}, ...]
    assertions: list[dict[str, Any]] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )

    # program(契约层) / ai(业务层)
    source: str = Field(default="program", max_length=16)

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
