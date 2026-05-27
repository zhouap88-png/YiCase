"""SOW 文件 + 需求点。

新设计:RequirementFile 先挂 project,等 AI 解析完章节再决定要不要建模块。
RequirementPoint 必须有 module_id,可选挂 source_file_id 做溯源。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class RequirementFile(SQLModel, table=True):
    """SOW 上传文件。"""

    __tablename__ = "requirement_files"

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    uploaded_by: int = Field(
        sa_column=Column(Integer, ForeignKey("users.id"), nullable=False)
    )

    filename: str = Field(max_length=255)
    storage_path: str = Field(max_length=512)
    file_size: int
    mime_type: str = Field(max_length=128)

    # pending / parsing / parsed / failed
    parse_status: str = Field(default="pending", max_length=32, index=True)
    extracted_text: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )
    parse_error: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )

    uploaded_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    parsed_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class RequirementPoint(SQLModel, table=True):
    """需求点。必须归属一个模块。"""

    __tablename__ = "requirement_points"

    id: int | None = Field(default=None, primary_key=True)
    module_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("modules.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    source_file_id: int | None = Field(
        default=None,
        sa_column=Column(
            Integer,
            ForeignKey("requirement_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    code: str = Field(max_length=32, index=True)  # RP-01
    title: str = Field(max_length=255)
    content: str = Field(sa_column=Column(Text, nullable=False))
    priority: str = Field(default="P2", max_length=8)
    source: str = Field(default="manual", max_length=32)
    order_num: int = Field(default=0)

    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    updated_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
        ),
    )
