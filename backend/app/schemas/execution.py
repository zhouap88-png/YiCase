"""测试用例执行记录相关 schema。"""
from datetime import datetime

from sqlmodel import SQLModel


class ExecutionCreate(SQLModel):
    """记录一次执行。"""

    result: str  # passed / failed / blocked / skipped
    comment: str | None = None
    duration_seconds: int | None = None
    environment: str | None = None
    build_version: str | None = None


class ExecutionPublic(SQLModel):
    id: int
    test_case_id: int
    executed_by: int
    executed_by_name: str | None  # 来自 JOIN user
    result: str
    comment: str | None
    duration_seconds: int | None
    environment: str | None
    build_version: str | None
    executed_at: datetime
