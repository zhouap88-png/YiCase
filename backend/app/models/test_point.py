"""测试点。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class TestPoint(SQLModel, table=True):
    __tablename__ = "test_points"

    id: int | None = Field(default=None, primary_key=True)
    requirement_point_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("requirement_points.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )

    code: str = Field(max_length=32, index=True)  # TP-018
    title: str = Field(sa_column=Column(Text, nullable=False))
    # 等价类划分 / 边界值 / 状态转换 / 场景法 / 错误推测
    design_method: str | None = Field(default=None, max_length=64)
    priority: str = Field(default="P2", max_length=8)
    source: str = Field(default="manual", max_length=32)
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
