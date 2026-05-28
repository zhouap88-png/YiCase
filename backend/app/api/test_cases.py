"""测试用例 API:项目级列表(带过滤)、单条 CRUD。"""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.test_point import TestPoint
from app.schemas.test_case import TestCaseListItem, TestCasePublic, TestCaseUpdate

router = APIRouter(tags=["test-cases"])


def _verify_project_access(project_id: int, session: Session, user_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def _verify_case_access(case_id: int, session: Session, user_id: int) -> TestCase:
    """通过 case → test_point → req_point → module → project 链校验所有权。"""
    case = session.get(TestCase, case_id)
    if case is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test case not found")

    tp = session.get(TestPoint, case.test_point_id)
    rp = session.get(RequirementPoint, tp.requirement_point_id) if tp else None
    module = session.get(Module, rp.module_id) if rp else None
    project = session.get(Project, module.project_id) if module else None

    if not project or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test case not found")
    return case


@router.get(
    "/projects/{project_id}/test-cases",
    response_model=list[TestCaseListItem],
    summary="项目级用例列表(支持过滤)",
)
def list_project_test_cases(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    module_id: int | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    priority: str | None = None,
    execution_result: Annotated[
        str | None,
        Query(description="passed/failed/blocked/skipped/not_executed"),
    ] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[TestCaseListItem]:
    _verify_project_access(project_id, session, user.id)

    # 每个用例的最近一次执行子查询
    latest_subq = (
        select(
            TestCaseExecution.test_case_id,
            func.max(TestCaseExecution.executed_at).label("latest_at"),
        )
        .group_by(TestCaseExecution.test_case_id)
        .subquery()
    )

    # 主查询:用例 + 模块名 + 最近执行
    stmt = (
        select(
            TestCase,
            Module.id,
            Module.name,
            TestCaseExecution.result,
            TestCaseExecution.executed_at,
        )
        .join(TestPoint, TestPoint.id == TestCase.test_point_id)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .join(Module, Module.id == RequirementPoint.module_id)
        .outerjoin(
            latest_subq,
            latest_subq.c.test_case_id == TestCase.id,
        )
        .outerjoin(
            TestCaseExecution,
            (TestCaseExecution.test_case_id == TestCase.id)
            & (TestCaseExecution.executed_at == latest_subq.c.latest_at),
        )
        .where(Module.project_id == project_id)
    )

    if module_id is not None:
        stmt = stmt.where(Module.id == module_id)
    if status_filter:
        stmt = stmt.where(TestCase.status == status_filter)
    if priority:
        stmt = stmt.where(TestCase.priority == priority)
    if execution_result:
        if execution_result == "not_executed":
            stmt = stmt.where(TestCaseExecution.result.is_(None))
        else:
            stmt = stmt.where(TestCaseExecution.result == execution_result)

    stmt = stmt.order_by(TestCase.updated_at.desc()).limit(limit).offset(offset)

    items: list[TestCaseListItem] = []
    for case, mod_id, mod_name, exec_result, exec_at in session.exec(stmt):
        items.append(
            TestCaseListItem(
                id=case.id,
                code=case.code,
                title=case.title,
                priority=case.priority,
                status=case.status,
                automation=case.automation,
                design_method=case.design_method,
                module_id=mod_id,
                module_name=mod_name,
                latest_execution_result=exec_result,
                latest_executed_at=exec_at,
                updated_at=case.updated_at,
            )
        )
    return items


@router.get("/test-cases/{case_id}", response_model=TestCasePublic)
def get_test_case(case_id: int, session: SessionDep, user: CurrentUser) -> TestCase:
    return _verify_case_access(case_id, session, user.id)


@router.put("/test-cases/{case_id}", response_model=TestCasePublic)
def update_test_case(
    case_id: int,
    payload: TestCaseUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> TestCase:
    case = _verify_case_access(case_id, session, user.id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(case, key, value)
    case.updated_by = user.id

    session.add(case)
    session.commit()
    session.refresh(case)
    return case


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(case_id: int, session: SessionDep, user: CurrentUser) -> None:
    case = _verify_case_access(case_id, session, user.id)
    session.delete(case)
    session.commit()
