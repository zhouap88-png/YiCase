"""通用后台 Job。

不只给生成用:接口自动化(Swagger→脚本生成/打包导出)等耗时任务也复用同一张表。
Postgres 存状态 = 真相源(可查、可做历史与重启对账);Redis 仅做投递。
"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class Job(SQLModel, table=True):
    __tablename__ = "jobs"

    id: int | None = Field(default=None, primary_key=True)

    # sow_generation / (后续) script_generation ...
    type: str = Field(max_length=64, index=True)
    # queued / running / succeeded / failed / canceled
    status: str = Field(default="queued", max_length=16, index=True)

    # 任务入参(由各 handler 自行约定结构),如 {"module_ids": [...], "stages": [...]}
    payload: dict[str, Any] = Field(
        default_factory=dict, sa_column=Column(JSON, nullable=False)
    )

    progress_current: int = Field(default=0)
    progress_total: int = Field(default=0)
    progress_message: str | None = Field(default=None, max_length=255)
    # 实时日志行(前端直接渲染);更新时整列重新赋值,勿用 .append
    logs: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))

    # 最终汇总,如 {"test_cases_created": 42}
    result: dict[str, Any] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    error: str | None = Field(default=None, sa_column=Column(Text, nullable=True))

    owner_id: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    )
    # 软引用(通用任务不一定挂项目);用于历史过滤,故不加 FK 级联
    project_id: int | None = Field(default=None, index=True)

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
        ),
    )
    started_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    finished_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    updated_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
        ),
    )
