"""LLM 服务商(多厂商接入)。一个 provider = 一组 base_url + api_key。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, func
from sqlmodel import Field, SQLModel


class LLMProvider(SQLModel, table=True):
    __tablename__ = "llm_providers"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=128, index=True)  # 展示名,如 "默认网关" / "OpenAI"
    base_url: str = Field(max_length=512)  # OpenAI 兼容 endpoint
    api_key: str = Field(default="", max_length=512)  # 明文存,GET 一律掩码不回传
    is_active: bool = Field(default=True)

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
