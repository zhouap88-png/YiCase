"""SOW 文件上传 + AI 解析章节 + 用户确认 endpoint。"""
from fastapi import APIRouter, HTTPException, UploadFile, status
from sqlmodel import Session

from app.config import settings
from app.core.dependencies import CurrentUser, SessionDep
from app.models.project import Project
from app.models.requirement import RequirementFile
from app.schemas.sow import (
    ChapterConfirmInput,
    ConfirmedChapter,
    FilePublic,
    ParseChaptersResponse,
)
from app.services import sow_service

router = APIRouter(tags=["sow"])


def _verify_project(project_id: int, session: Session, user_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def _get_owned_file(file_id: int, session: Session, user_id: int) -> RequirementFile:
    file_record = session.get(RequirementFile, file_id)
    if file_record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    project = session.get(Project, file_record.project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return file_record


@router.post(
    "/projects/{project_id}/files",
    response_model=FilePublic,
    status_code=status.HTTP_201_CREATED,
    summary="上传 SOW 文件(不绑定模块,先挂项目)",
)
async def upload_sow_file(
    project_id: int,
    file: UploadFile,
    session: SessionDep,
    user: CurrentUser,
) -> RequirementFile:
    project = _verify_project(project_id, session, user.id)

    content = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File too large (max {settings.max_upload_size_mb}MB)",
        )

    return sow_service.save_upload(
        project=project,
        filename=file.filename or "untitled",
        content=content,
        mime_type=file.content_type or "application/octet-stream",
        uploaded_by_id=user.id,
        session=session,
    )


@router.get(
    "/files/{file_id}",
    response_model=FilePublic,
    summary="文件详情(含解析状态)",
)
def get_file(file_id: int, session: SessionDep, user: CurrentUser) -> RequirementFile:
    return _get_owned_file(file_id, session, user.id)


@router.post(
    "/files/{file_id}/parse-chapters",
    response_model=ParseChaptersResponse,
    summary="AI 解析章节(不落库,返回章节预览供用户编辑)",
)
def parse_chapters(
    file_id: int, session: SessionDep, user: CurrentUser
) -> ParseChaptersResponse:
    file_record = _get_owned_file(file_id, session, user.id)
    try:
        return sow_service.parse_chapters(file_record, session)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except RuntimeError as exc:
        # 通常是没配置 OPENAI_API_KEY
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


@router.post(
    "/files/{file_id}/confirm-chapters",
    response_model=list[ConfirmedChapter],
    status_code=status.HTTP_201_CREATED,
    summary="用户确认后批量建立模块 + 需求点",
)
def confirm_chapters(
    file_id: int,
    chapters: list[ChapterConfirmInput],
    session: SessionDep,
    user: CurrentUser,
) -> list[ConfirmedChapter]:
    file_record = _get_owned_file(file_id, session, user.id)
    return sow_service.confirm_chapters(file_record, chapters, session)
