"""AI 配置解析 + 播种。

- resolve_task: 流水线调用点用它拿到 (base_url, api_key, model_name, system_prompt)。
  无任何有效配置时回退到 settings + prompts.py —— 与改造前行为完全一致(向后兼容的关键)。
- ensure_seeded: 首次访问 AI 配置页时惰性播种 .env 现有配置,让页面立刻反映"正在用"的设置。
"""
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.config import settings
from app.models.llm_model import LLMModel
from app.models.llm_provider import LLMProvider
from app.models.task_config import TaskConfig
from app.prompts import (
    REQUIREMENT_SPLITTER_SYSTEM,
    TEST_CASE_DESIGNER_SYSTEM,
    TEST_CASE_OPTIMIZER_SYSTEM,
    TEST_POINT_GENERATOR_SYSTEM,
)

# 4 个流水线任务 → 默认系统提示词(单一真源:resolve / seed / 默认值展示共用)
TASK_DEFAULT_PROMPTS: dict[str, str] = {
    "requirement_split": REQUIREMENT_SPLITTER_SYSTEM,
    "test_point_generation": TEST_POINT_GENERATOR_SYSTEM,
    "test_case_design": TEST_CASE_DESIGNER_SYSTEM,
    "test_case_optimization": TEST_CASE_OPTIMIZER_SYSTEM,
}

# 前 3 个已接线到真实流水线,第 4 个(用例优化)目前是占位
IMPLEMENTED_TASKS = {"requirement_split", "test_point_generation", "test_case_design"}

# 播种 + GET 返回顺序
TASK_ORDER = [
    "requirement_split",
    "test_point_generation",
    "test_case_design",
    "test_case_optimization",
]


@dataclass
class ResolvedTaskConfig:
    base_url: str
    api_key: str
    model_name: str
    system_prompt: str


def resolve_task(task_key: str, session: Session) -> ResolvedTaskConfig:
    """解析任务的运行时 LLM 目标。无有效配置则回退 .env + prompts.py。"""
    default_prompt = TASK_DEFAULT_PROMPTS.get(task_key, "")
    fallback = ResolvedTaskConfig(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key or "",
        model_name=settings.default_model,
        system_prompt=default_prompt,
    )

    config = session.exec(
        select(TaskConfig).where(TaskConfig.task_key == task_key)
    ).first()
    if config is None or config.model_id is None:
        return fallback

    model = session.get(LLMModel, config.model_id)
    if model is None or not model.is_active:
        return fallback
    provider = session.get(LLMProvider, model.provider_id)
    if provider is None or not provider.is_active:
        return fallback

    return ResolvedTaskConfig(
        base_url=provider.base_url or fallback.base_url,
        api_key=provider.api_key or fallback.api_key,
        model_name=model.model_name or fallback.model_name,
        system_prompt=config.system_prompt or default_prompt,
    )


def ensure_seeded(session: Session) -> None:
    """惰性播种:若无 provider/task 则建 1 provider(取 .env)+ 1 model + 4 task 行。幂等。"""
    has_tasks = session.exec(select(TaskConfig.id)).first() is not None
    has_provider = session.exec(select(LLMProvider.id)).first() is not None
    if has_tasks and has_provider:
        return

    try:
        seeded_model_id: int | None = None
        if not has_provider:
            provider = LLMProvider(
                name="默认网关",
                base_url=settings.openai_base_url,
                api_key=settings.openai_api_key or "",
                is_active=True,
            )
            session.add(provider)
            session.flush()  # 拿 provider.id

            model = LLMModel(
                provider_id=provider.id,
                name=settings.default_model,
                model_name=settings.default_model,
                vendor="",
                is_active=True,
                test_status="unknown",
            )
            session.add(model)
            session.flush()
            seeded_model_id = model.id
        else:
            existing = session.exec(
                select(LLMModel).where(LLMModel.is_active == True)  # noqa: E712
            ).first()
            seeded_model_id = existing.id if existing else None

        existing_keys = set(session.exec(select(TaskConfig.task_key)).all())
        for task_key in TASK_ORDER:
            if task_key in existing_keys:
                continue
            implemented = task_key in IMPLEMENTED_TASKS
            session.add(
                TaskConfig(
                    task_key=task_key,
                    model_id=seeded_model_id if implemented else None,
                    system_prompt=None,
                    is_implemented=implemented,
                )
            )
        session.commit()
    except IntegrityError:
        # 并发首访竞争:另一个请求已播种,回滚即可
        session.rollback()
