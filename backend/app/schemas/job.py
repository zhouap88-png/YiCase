"""Job schema:轮询响应 + 生成启动请求。"""
from datetime import datetime
from typing import Any

from sqlmodel import SQLModel


class JobRead(SQLModel):
    id: int
    type: str
    status: str  # queued / running / succeeded / failed / canceled
    progress_current: int
    progress_total: int
    progress_message: str | None
    logs: list[str]
    result: dict[str, Any] | None
    error: str | None
    project_id: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class StartGenerationRequest(SQLModel):
    project_id: int
    module_ids: list[int]
    stages: list[str] | None = None  # 默认 ["test_points", "test_cases"]
