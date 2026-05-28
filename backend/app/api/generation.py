"""4 阶段流水线触发 endpoint(按模块同步)。"""
from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUser, SessionDep
from app.services import generation_service

router = APIRouter(tags=["generation"])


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
