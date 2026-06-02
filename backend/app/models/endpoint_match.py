"""端点↔需求点匹配(接口自动化 M2)。

一个端点可以匹配多个需求点(不同业务角度),一个需求点也可以匹配多个端点。
match_source 记录匹配来源:auto_tag / auto_verb / auto_keyword / manual。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, func, UniqueConstraint
from sqlmodel import Field, SQLModel


class EndpointMatch(SQLModel, table=True):
    __tablename__ = "endpoint_matches"
    __table_args__ = (
        UniqueConstraint("endpoint_id", "requirement_point_id", name="uq_ep_rp_match"),
    )

    id: int | None = Field(default=None, primary_key=True)

    endpoint_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("api_endpoints.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    requirement_point_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("requirement_points.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    project_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )

    confidence: float = Field(default=0.5, sa_column=Column(Float, nullable=False))
    # auto_tag / auto_verb / auto_keyword / manual
    match_source: str = Field(
        default="manual", sa_column=Column(String(32), nullable=False)
    )

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True), server_default=func.now(), nullable=False
        ),
    )
