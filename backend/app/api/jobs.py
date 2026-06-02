"""通用 Job API:查询进度 / 历史列表 / 取消。

只读 Postgres 真相源,与 worker 解耦。所有查询按当前用户归属过滤。
"""
from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.job import Job
from app.schemas.job import JobRead

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_owned_job(job_id: int, session: SessionDep, user: CurrentUser) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return job


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: int, session: SessionDep, user: CurrentUser) -> Job:
    """轮询单个 job 的进度 / 日志 / 结果。"""
    return _get_owned_job(job_id, session, user)


@router.get("", response_model=list[JobRead])
def list_jobs(
    session: SessionDep,
    user: CurrentUser,
    project_id: int | None = Query(default=None),
    type: str | None = Query(default=None),
    limit: int = Query(default=50, le=200),
) -> list[Job]:
    """历史列表,按创建时间倒序。"""
    stmt = select(Job).where(Job.owner_id == user.id)
    if project_id is not None:
        stmt = stmt.where(Job.project_id == project_id)
    if type is not None:
        stmt = stmt.where(Job.type == type)
    stmt = stmt.order_by(Job.created_at.desc()).limit(limit)
    return list(session.exec(stmt))


@router.post("/{job_id}/cancel", response_model=JobRead)
def cancel_job(job_id: int, session: SessionDep, user: CurrentUser) -> Job:
    """协作式取消:置 canceled;worker 在下一次心跳时中止。"""
    job = _get_owned_job(job_id, session, user)
    if job.status in ("queued", "running"):
        job.status = "canceled"
        session.add(job)
        session.commit()
        session.refresh(job)
    return job
