"""流水线任务 → 模型映射 + 可覆盖系统提示词。每个 task_key 一行。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text, func
from sqlmodel import Field, SQLModel


class TaskConfig(SQLModel, table=True):
    __tablename__ = "llm_task_configs"

    id: int | None = Field(default=None, primary_key=True)
    task_key: str = Field(max_length=64, unique=True, index=True)
    # 删模型不删映射:SET NULL → resolve 回退到 .env
    model_id: int | None = Field(
        default=None,
        sa_column=Column(
            Integer,
            ForeignKey("llm_models.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
    )
    # 覆盖系统提示词;为空则回退 prompts.py 常量
    system_prompt: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    is_implemented: bool = Field(default=True)  # False = 占位任务(未接线,不被调用)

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
