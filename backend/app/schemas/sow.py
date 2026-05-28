"""SOW 流程相关 schema:章节预览 + 用户确认。"""
from datetime import datetime

from sqlmodel import SQLModel


# === 上传 ===


class FilePublic(SQLModel):
    id: int
    project_id: int
    filename: str
    file_size: int
    mime_type: str
    parse_status: str  # pending / parsing / parsed / failed
    parse_error: str | None
    uploaded_at: datetime
    parsed_at: datetime | None


# === AI 解析章节预览(返给前端供用户确认)===


class ChapterPreviewPoint(SQLModel):
    """章节内一个需求点。priority 已映射成 P0-P3。"""

    content: str
    priority: str
    order_index: int


class ChapterPreview(SQLModel):
    """LLM 推断出的一个章节(= 一个潜在模块)。"""

    chapter_index: str
    name: str
    points: list[ChapterPreviewPoint]


class ParseChaptersResponse(SQLModel):
    file_id: int
    total_points: int
    chapters: list[ChapterPreview]


# === 用户确认 ===


class ChapterConfirmInput(SQLModel):
    """用户确认后提交的章节(可编辑章节名、需求点内容)。"""

    chapter_index: str | None = None
    name: str
    description: str | None = None
    points: list[ChapterPreviewPoint]


class ConfirmedChapter(SQLModel):
    module_id: int
    name: str
    point_count: int
