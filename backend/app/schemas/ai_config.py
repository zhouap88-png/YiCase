"""AI 配置中心 schema:服务商 / 模型库 / 任务配置。

约定:api_key 明文入库,但任何 Public 响应都只回掩码(末 4 位),
全量 key 仅通过 Create/Update 写入。
"""
from datetime import datetime

from sqlmodel import SQLModel

MASK_PREFIX = "••••"


def mask_key(api_key: str | None) -> str:
    """把 api_key 掩成 ••••abcd;空则返回空串。"""
    if not api_key:
        return ""
    tail = api_key[-4:] if len(api_key) >= 4 else api_key
    return f"{MASK_PREFIX}{tail}"


def is_masked_or_empty(value: str | None) -> bool:
    """Update 时判断 api_key 是否应视为"不改"(空 / 掩码回写)。"""
    return not value or value.startswith(MASK_PREFIX)


# === 服务商 Provider ===


class LLMProviderCreate(SQLModel):
    name: str
    base_url: str
    api_key: str = ""
    is_active: bool = True


class LLMProviderUpdate(SQLModel):
    name: str | None = None
    base_url: str | None = None
    api_key: str | None = None  # 空 / ••••开头 → 不改
    is_active: bool | None = None


class LLMProviderPublic(SQLModel):
    id: int
    name: str
    base_url: str
    api_key_masked: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


# === 模型库 Model ===


class LLMModelCreate(SQLModel):
    provider_id: int
    name: str
    model_name: str
    vendor: str = ""
    is_active: bool = True


class LLMModelUpdate(SQLModel):
    provider_id: int | None = None
    name: str | None = None
    model_name: str | None = None
    vendor: str | None = None
    is_active: bool | None = None


class LLMModelPublic(SQLModel):
    id: int
    provider_id: int
    name: str
    model_name: str
    vendor: str
    is_active: bool
    test_status: str
    test_message: str | None
    last_tested_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LLMModelTestResult(SQLModel):
    model_id: int
    status: str  # connected / error
    message: str
    latency_ms: int | None = None
    tested_at: datetime


class TestConfigRequest(SQLModel):
    """测试一份模型配置:传 provider_id(用库里 key)或 base_url+api_key(新建时),
    对 model_name 发一次极小 chat 验证是否生效。"""

    provider_id: int | None = None
    base_url: str | None = None
    api_key: str | None = None
    model_name: str


# === 任务配置 TaskConfig ===


class TaskConfigUpdate(SQLModel):
    model_id: int | None = None
    system_prompt: str | None = None  # 空串 → 恢复默认


class TaskConfigPublic(SQLModel):
    id: int
    task_key: str
    model_id: int | None
    system_prompt: str | None  # None = 用默认
    default_system_prompt: str  # prompts.py 的回退值,供前端展示占位
    is_implemented: bool
    created_at: datetime
    updated_at: datetime
