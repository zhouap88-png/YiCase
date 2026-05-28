"""测试用例执行记录 API。"""
from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.test_point import TestPoint
from app.models.user import User
from app.schemas.execution import ExecutionCreate, ExecutionPublic

router = APIRouter(tags=["executions"])

ALLOWED_RESULTS = {"passed", "failed", "blocked", "skipped"}


def _verify_case_access(case_id: int, session: Session, user_id: int) -> TestCase:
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


@router.post(
    "/test-cases/{case_id}/executions",
    response_model=ExecutionPublic,
    status_code=status.HTTP_201_CREATED,
    summary="记录一次执行",
)
def record_execution(
    case_id: int,
    payload: ExecutionCreate,
    session: SessionDep,
    user: CurrentUser,
) -> ExecutionPublic:
    _verify_case_access(case_id, session, user.id)
    if payload.result not in ALLOWED_RESULTS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"result must be one of {sorted(ALLOWED_RESULTS)}",
        )

    execution = TestCaseExecution(
        test_case_id=case_id,
        executed_by=user.id,
        result=payload.result,
        comment=payload.comment,
        duration_seconds=payload.duration_seconds,
        environment=payload.environment,
        build_version=payload.build_version,
    )
    session.add(execution)
    session.commit()
    session.refresh(execution)

    return ExecutionPublic(
        id=execution.id,
        test_case_id=execution.test_case_id,
        executed_by=execution.executed_by,
        executed_by_name=user.full_name or user.username,
        result=execution.result,
        comment=execution.comment,
        duration_seconds=execution.duration_seconds,
        environment=execution.environment,
        build_version=execution.build_version,
        executed_at=execution.executed_at,
    )


@router.get(
    "/test-cases/{case_id}/executions",
    response_model=list[ExecutionPublic],
    summary="执行历史(最新在前)",
)
def list_executions(
    case_id: int, session: SessionDep, user: CurrentUser
) -> list[ExecutionPublic]:
    _verify_case_access(case_id, session, user.id)

    stmt = (
        select(TestCaseExecution, User.username, User.full_name)
        .join(User, User.id == TestCaseExecution.executed_by)
        .where(TestCaseExecution.test_case_id == case_id)
        .order_by(TestCaseExecution.executed_at.desc())
    )
    out: list[ExecutionPublic] = []
    for execution, username, full_name in session.exec(stmt):
        out.append(
            ExecutionPublic(
                id=execution.id,
                test_case_id=execution.test_case_id,
                executed_by=execution.executed_by,
                executed_by_name=full_name or username,
                result=execution.result,
                comment=execution.comment,
                duration_seconds=execution.duration_seconds,
                environment=execution.environment,
                build_version=execution.build_version,
                executed_at=execution.executed_at,
            )
        )
    return out
