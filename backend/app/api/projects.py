"""项目 API:CRUD + 聚合统计。"""
from collections import Counter

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func
from sqlmodel import select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.test_point import TestPoint
from app.schemas.project import (
    ProjectCreate,
    ProjectPublic,
    ProjectSummary,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _get_owned_project(project_id: int, session: SessionDep, user: CurrentUser) -> Project:
    """取出项目并校验所有权;否则 404。"""
    project = session.get(Project, project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.post("", response_model=ProjectPublic, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate, session: SessionDep, user: CurrentUser
) -> Project:
    project = Project(name=payload.name, description=payload.description, owner_id=user.id)
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


@router.get("", response_model=list[ProjectPublic])
def list_projects(session: SessionDep, user: CurrentUser) -> list[Project]:
    return list(
        session.exec(
            select(Project).where(Project.owner_id == user.id).order_by(Project.created_at.desc())
        )
    )


@router.get("/{project_id}", response_model=ProjectPublic)
def get_project(project_id: int, session: SessionDep, user: CurrentUser) -> Project:
    return _get_owned_project(project_id, session, user)


@router.put("/{project_id}", response_model=ProjectPublic)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> Project:
    project = _get_owned_project(project_id, session, user)
    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, session: SessionDep, user: CurrentUser) -> None:
    project = _get_owned_project(project_id, session, user)
    session.delete(project)
    session.commit()


@router.get("/{project_id}/summary", response_model=ProjectSummary)
def project_summary(
    project_id: int, session: SessionDep, user: CurrentUser
) -> ProjectSummary:
    """聚合统计:总用例数、按状态、按最近一次执行结果分布。"""
    _get_owned_project(project_id, session, user)

    # 项目下所有用例的 status
    stmt_status = (
        select(TestCase.id, TestCase.status)
        .join(TestPoint, TestPoint.id == TestCase.test_point_id)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .join(Module, Module.id == RequirementPoint.module_id)
        .where(Module.project_id == project_id)
    )
    rows = list(session.exec(stmt_status))
    total = len(rows)
    by_status: Counter[str] = Counter(row[1] for row in rows)
    case_ids = [row[0] for row in rows]

    # 每个用例的最近一次执行
    by_execution: Counter[str] = Counter()
    executed_case_ids: set[int] = set()
    if case_ids:
        latest_subq = (
            select(
                TestCaseExecution.test_case_id,
                func.max(TestCaseExecution.executed_at).label("latest_at"),
            )
            .where(TestCaseExecution.test_case_id.in_(case_ids))
            .group_by(TestCaseExecution.test_case_id)
            .subquery()
        )
        latest_stmt = (
            select(TestCaseExecution.test_case_id, TestCaseExecution.result)
            .join(
                latest_subq,
                (TestCaseExecution.test_case_id == latest_subq.c.test_case_id)
                & (TestCaseExecution.executed_at == latest_subq.c.latest_at),
            )
        )
        for case_id, result in session.exec(latest_stmt):
            by_execution[result] += 1
            executed_case_ids.add(case_id)

    not_executed = total - len(executed_case_ids)
    by_execution["not_executed"] = not_executed
    progress = (total - not_executed) / total if total > 0 else 0.0

    return ProjectSummary(
        project_id=project_id,
        total_test_cases=total,
        by_status=dict(by_status),
        by_execution_result=dict(by_execution),
        execution_progress=round(progress, 4),
    )
