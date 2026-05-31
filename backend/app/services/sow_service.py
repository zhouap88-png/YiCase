"""SOW 业务流程编排:上传 → 提取文本 → AI 解析章节 → 用户确认 → 批量建模块。"""
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlmodel import Session, select

from app.config import settings
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementFile, RequirementPoint
from app.schemas.sow import (
    ChapterConfirmInput,
    ChapterPreview,
    ChapterPreviewPoint,
    ConfirmedChapter,
    ParseChaptersResponse,
)
from app.services import ai_config_service, file_parser, llm_client

# LLM 输出的 high/medium/low 映射到我们的 P0-P3
PRIORITY_MAP = {"high": "P0", "medium": "P1", "low": "P2"}


def save_upload(
    project: Project,
    filename: str,
    content: bytes,
    mime_type: str,
    uploaded_by_id: int,
    session: Session,
) -> RequirementFile:
    """保存上传文件 + 同步提取文本。"""
    upload_dir = Path(settings.upload_dir) / "sow"
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_filename = Path(filename).name  # 防穿越
    storage_name = f"{uuid.uuid4().hex}_{safe_filename}"
    storage_path = upload_dir / storage_name
    storage_path.write_bytes(content)

    file_record = RequirementFile(
        project_id=project.id,
        uploaded_by=uploaded_by_id,
        filename=safe_filename,
        storage_path=str(storage_path),
        file_size=len(content),
        mime_type=mime_type,
        parse_status="parsing",
    )
    session.add(file_record)
    session.commit()
    session.refresh(file_record)

    # 同步提取文本(Week 2 Phase 1 简化,后续可改后台任务)
    try:
        text = file_parser.extract_text(str(storage_path), mime_type)
        file_record.extracted_text = text
        file_record.parse_status = "parsed"
        file_record.parsed_at = datetime.now(timezone.utc)
    except Exception as exc:
        file_record.parse_status = "failed"
        file_record.parse_error = str(exc)

    session.add(file_record)
    session.commit()
    session.refresh(file_record)
    return file_record


def parse_chapters(file_record: RequirementFile, session: Session) -> ParseChaptersResponse:
    """调 LLM 拆需求点,按模块名分组成章节,不落库。"""
    if file_record.parse_status != "parsed":
        raise ValueError(f"File not ready: status={file_record.parse_status}")
    if not file_record.extracted_text:
        raise ValueError("File has no extracted text")

    cfg = ai_config_service.resolve_task("requirement_split", session)
    result = llm_client.split_requirements(
        file_record.extracted_text,
        model=cfg.model_name,
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        system_prompt=cfg.system_prompt,
    )

    # 按 module 分组,保留首次出现顺序
    by_module: dict[str, list[ChapterPreviewPoint]] = defaultdict(list)
    for raw in result.requirement_points:
        by_module[raw.module].append(
            ChapterPreviewPoint(
                content=raw.content,
                priority=PRIORITY_MAP.get(raw.priority, "P2"),
                order_index=raw.order_index,
            )
        )

    chapters = [
        ChapterPreview(
            chapter_index=str(idx),
            name=module_name,
            points=points,
        )
        for idx, (module_name, points) in enumerate(by_module.items(), start=1)
    ]

    return ParseChaptersResponse(
        file_id=file_record.id,
        total_points=len(result.requirement_points),
        chapters=chapters,
    )


def confirm_chapters(
    file_record: RequirementFile,
    chapters_input: list[ChapterConfirmInput],
    session: Session,
) -> list[ConfirmedChapter]:
    """用户确认章节后,批量建模块 + 需求点。"""
    existing_modules = session.exec(
        select(Module).where(Module.project_id == file_record.project_id)
    ).all()
    next_order = max((m.order_num for m in existing_modules), default=0) + 1

    confirmed: list[ConfirmedChapter] = []
    rp_counter = (
        session.exec(
            select(RequirementPoint.id).where(
                RequirementPoint.module_id.in_(
                    [m.id for m in existing_modules] or [-1]
                )
            )
        ).all()
        if existing_modules
        else []
    )
    rp_seq = len(rp_counter)

    for idx, ch in enumerate(chapters_input):
        module = Module(
            project_id=file_record.project_id,
            name=ch.name,
            description=ch.description,
            source="ai_inferred",
            status="planning",
            chapter_index=ch.chapter_index,
            order_num=next_order + idx,
        )
        session.add(module)
        session.flush()  # 拿到 module.id

        for p in ch.points:
            rp_seq += 1
            session.add(
                RequirementPoint(
                    module_id=module.id,
                    source_file_id=file_record.id,
                    code=f"RP-{rp_seq:03d}",
                    title=p.content[:60],
                    content=p.content,
                    priority=p.priority,
                    source="ai_generated",
                    order_num=p.order_index,
                )
            )

        confirmed.append(
            ConfirmedChapter(
                module_id=module.id,
                name=module.name,
                point_count=len(ch.points),
            )
        )

    session.commit()
    return confirmed
