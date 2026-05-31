"""模型库:某 provider 下可用的一个模型。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, func
from sqlmodel import Field, SQLModel


class LLMModel(SQLModel, table=True):
    __tablename__ = "llm_models"

    id: int | None = Field(default=None, primary_key=True)
    provider_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("llm_providers.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    name: str = Field(max_length=128)  # UI 展示名,如 "GPT-4 Turbo"
    model_name: str = Field(max_length=128, index=True)  # 发给 API 的 model 串,如 gpt-4-1106-preview
    vendor: str = Field(default="", max_length=64)  # 厂商标签,如 openai/anthropic/glm

    is_active: bool = Field(default=True)

    # 连通测试结果(仅展示用,不参与流水线 gating)
    test_status: str = Field(default="unknown", max_length=16)  # connected / error / unknown
    test_message: str | None = Field(default=None, max_length=512)
    last_tested_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )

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
