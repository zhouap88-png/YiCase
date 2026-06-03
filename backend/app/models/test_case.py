"""测试用例 + 执行记录。"""
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class TestCase(SQLModel, table=True):
    __tablename__ = "test_cases"

    id: int | None = Field(default=None, primary_key=True)
    test_point_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("test_points.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )

    code: str = Field(max_length=32, index=True)  # TC-0142
    title: str = Field(max_length=255)
    preconditions: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )
    # 步骤列表:[{"step": 1, "action": "...", "expected": "..."}, ...]
    steps: list[dict[str, Any]] | None = Field(
        default=None, sa_column=Column(JSON, nullable=True)
    )
    expected_result: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )

    priority: str = Field(default="P2", max_length=8, index=True)
    design_method: str | None = Field(default=None, max_length=64)
    test_category: str | None = Field(default=None, max_length=64)
    # draft / under_review / approved / rejected
    status: str = Field(default="draft", max_length=32, index=True)
    # manual / automated
    automation: str = Field(default="manual", max_length=16)
    source: str = Field(default="manual", max_length=32)
    review_comment: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )

    created_by: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=False)
    )
    updated_by: int | None = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=True),
    )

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


class TestCaseExecution(SQLModel, table=True):
    """单次执行记录。一个用例可以有多条记录(回归测试)。"""

    __tablename__ = "test_case_executions"

    id: int | None = Field(default=None, primary_key=True)
    test_case_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("test_cases.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    executed_by: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=False)
    )

    # passed / failed / blocked / skipped
    result: str = Field(max_length=16, index=True)
    comment: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )
    duration_seconds: int | None = None
    environment: str | None = Field(default=None, max_length=64)
    build_version: str | None = Field(default=None, max_length=64)

    executed_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
            index=True,
        ),
    )
