"""功能模块。

source = ai_inferred:由 AI 从 SOW 章节自动推断,用户确认后落库
source = manual:用户手动创建
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, func
from sqlmodel import Field, SQLModel


class Module(SQLModel, table=True):
    __tablename__ = "modules"

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )

    name: str = Field(max_length=128, index=True)
    description: str | None = None

    source: str = Field(default="manual", max_length=32, index=True)
    status: str = Field(default="planning", max_length=32, index=True)
    chapter_index: str | None = Field(default=None, max_length=32)
    order_num: int = Field(default=0)

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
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
