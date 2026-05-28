"""项目相关 schema。"""
from datetime import datetime

from sqlmodel import SQLModel


class ProjectCreate(SQLModel):
    name: str
    description: str | None = None


class ProjectUpdate(SQLModel):
    name: str | None = None
    description: str | None = None


class ProjectPublic(SQLModel):
    id: int
    name: str
    description: str | None
    owner_id: int
    created_at: datetime
    updated_at: datetime


class ProjectSummary(SQLModel):
    """项目级聚合统计,给用例工作台顶部状态条用。"""

    project_id: int
    total_test_cases: int
    by_status: dict[str, int]
    by_execution_result: dict[str, int]
    execution_progress: float  # 0..1
