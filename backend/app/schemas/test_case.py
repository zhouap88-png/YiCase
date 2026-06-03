"""测试用例相关 schema。"""
from datetime import datetime
from typing import Any

from sqlmodel import SQLModel


class TestCaseUpdate(SQLModel):
    title: str | None = None
    preconditions: str | None = None
    steps: list[dict[str, Any]] | None = None
    expected_result: str | None = None
    priority: str | None = None
    design_method: str | None = None
    test_category: str | None = None
    status: str | None = None
    automation: str | None = None
    review_comment: str | None = None


class TestCasePublic(SQLModel):
    id: int
    code: str
    title: str
    preconditions: str | None
    steps: list[dict[str, Any]] | None
    expected_result: str | None
    priority: str
    design_method: str | None
    test_category: str | None
    status: str
    automation: str
    source: str
    review_comment: str | None
    test_point_id: int
    created_at: datetime
    updated_at: datetime


class TestCaseListItem(SQLModel):
    """用例工作台一行的展示数据,带 JOIN 出来的模块名 + 最近一次执行结果。"""

    id: int
    code: str
    title: str
    priority: str
    status: str
    automation: str
    design_method: str | None
    review_comment: str | None

    module_id: int
    module_name: str

    # 最近一次执行的结果;None = 从未执行
    latest_execution_result: str | None
    latest_executed_at: datetime | None

    updated_at: datetime


class BatchReviewRequest(SQLModel):
    """批量评审请求。"""
    ids: list[int]
    status: str  # approved / rejected
    review_comment: str | None = None
