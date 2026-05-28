"""LLM 调用封装。

用 instructor 让 LLM 输出直接走 Pydantic 校验,替代旧版手写 JSON 修复。
"""
from typing import Literal

import instructor
from openai import OpenAI
from pydantic import BaseModel, Field

from app.config import settings
from app.prompts import (
    REQUIREMENT_ANALYSIS_USER,
    REQUIREMENT_SPLITTER_SYSTEM,
    render_prompt,
)

Priority = Literal["high", "medium", "low"]


# === LLM 输出契约 ===


class RequirementPointDraft(BaseModel):
    """LLM 从文档拆分出的单个需求点。"""

    content: str = Field(description="需求点的完整描述")
    module: str = Field(description="所属功能模块名(将映射为系统模块)")
    priority: Priority = Field(description="业务优先级")
    order_index: int = Field(description="顺序号,从 1 开始", ge=1)


class SplitRequirementsResponse(BaseModel):
    """需求拆分接口的输出。"""

    requirement_points: list[RequirementPointDraft]


# === 客户端 ===


def _get_llm():
    """构建 instructor 包装的 OpenAI 兼容客户端。"""
    api_key = settings.openai_api_key
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured. Set it in .env to enable AI features."
        )
    client = OpenAI(api_key=api_key, base_url=settings.openai_base_url)
    return instructor.from_openai(client)


def split_requirements(
    document_content: str, model: str | None = None
) -> SplitRequirementsResponse:
    """用需求拆分 prompt 把 SOW 拆成需求点。

    返回里 `module` 字段就是 AI 推断的章节/模块名,前端按它分组展示给用户确认。
    """
    llm = _get_llm()
    return llm.chat.completions.create(
        model=model or settings.default_model,
        response_model=SplitRequirementsResponse,
        messages=[
            {"role": "system", "content": REQUIREMENT_SPLITTER_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(REQUIREMENT_ANALYSIS_USER, content=document_content),
            },
        ],
    )
