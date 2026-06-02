"""测试点 / 用例生成触发 endpoint。

- 异步(推荐):POST /generation/jobs 入队后台 Job,前端轮询 /jobs/{id}。
- 同步(保留):POST /modules/{id}/generate-* 直接阻塞返回,供调试 / 脚本 / 向后兼容。
"""
from fastapi import APIRouter, HTTPException, status
from openai import APIError as OpenAIError
from sqlmodel import select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.job import Job
from app.models.module import Module
from app.models.project import Project
from app.schemas.job import JobRead, StartGenerationRequest
from app.services import generation_service, job_queue

router = APIRouter(tags=["generation"])


@router.post(
    "/generation/jobs",
    response_model=JobRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="入队后台生成 Job(测试点 + 用例),立即返回 job 供轮询",
)
def start_generation_job(
    payload: StartGenerationRequest, session: SessionDep, user: CurrentUser
) -> Job:
    project = session.get(Project, payload.project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    if not payload.module_ids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "module_ids 不能为空")

    mods = session.exec(
        select(Module).where(Module.id.in_(payload.module_ids))
    ).all()
    if {m.id for m in mods} != set(payload.module_ids) or any(
        m.project_id != payload.project_id for m in mods
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "存在不属于该项目的模块")

    return job_queue.enqueue(
        session,
        type="sow_generation",
        payload={
            "module_ids": payload.module_ids,
            "stages": payload.stages or ["test_points", "test_cases"],
        },
        owner_id=user.id,
        project_id=payload.project_id,
    )


@router.post(
    "/modules/{module_id}/generate-test-points",
    summary="为模块下所有需求点同步生成测试点(可能耗时几十秒到几分钟)",
)
def generate_test_points(
    module_id: int, session: SessionDep, user: CurrentUser
) -> dict:
    try:
        return generation_service.generate_test_points_for_module(
            module_id, session, user.id
        )
    except PermissionError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except OpenAIError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"LLM 调用失败: {exc}") from exc


@router.post(
    "/modules/{module_id}/generate-test-cases",
    summary="为模块下所有测试点同步设计测试用例(批量,可能耗时几分钟)",
)
def generate_test_cases(
    module_id: int, session: SessionDep, user: CurrentUser
) -> dict:
    try:
        return generation_service.design_test_cases_for_module(
            module_id, session, user.id
        )
    except PermissionError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except OpenAIError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"LLM 调用失败: {exc}") from exc
