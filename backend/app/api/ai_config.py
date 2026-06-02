"""AI 配置中心 API:服务商 / 模型库 / 任务配置。

全局单份配置(不按 user/project),仅要求登录。密钥明文入库但响应一律掩码。
"""
import time
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status
from openai import OpenAI
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.llm_model import LLMModel
from app.models.llm_provider import LLMProvider
from app.models.task_config import TaskConfig
from app.schemas.ai_config import (
    LLMModelCreate,
    LLMModelPublic,
    LLMModelTestResult,
    LLMModelUpdate,
    LLMProviderCreate,
    LLMProviderPublic,
    LLMProviderUpdate,
    TaskConfigPublic,
    TaskConfigUpdate,
    TestConfigRequest,
    is_masked_or_empty,
    mask_key,
)
from app.services import ai_config_service

router = APIRouter(prefix="/ai-config", tags=["ai-config"])


# === helpers ===


def _provider_public(p: LLMProvider) -> LLMProviderPublic:
    return LLMProviderPublic(
        id=p.id,
        name=p.name,
        base_url=p.base_url,
        api_key_masked=mask_key(p.api_key),
        is_active=p.is_active,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _get_provider(provider_id: int, session: Session) -> LLMProvider:
    p = session.get(LLMProvider, provider_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found")
    return p


def _get_model(model_id: int, session: Session) -> LLMModel:
    m = session.get(LLMModel, model_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Model not found")
    return m


def _task_public(c: TaskConfig) -> TaskConfigPublic:
    return TaskConfigPublic(
        id=c.id,
        task_key=c.task_key,
        model_id=c.model_id,
        system_prompt=c.system_prompt,
        default_system_prompt=ai_config_service.TASK_DEFAULT_PROMPTS.get(c.task_key, ""),
        is_implemented=c.is_implemented,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


# === 服务商 Providers ===


@router.post(
    "/providers", response_model=LLMProviderPublic, status_code=status.HTTP_201_CREATED
)
def create_provider(
    payload: LLMProviderCreate, session: SessionDep, user: CurrentUser
) -> LLMProviderPublic:
    p = LLMProvider(
        name=payload.name,
        base_url=payload.base_url,
        api_key=payload.api_key,
        is_active=payload.is_active,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return _provider_public(p)


@router.get("/providers", response_model=list[LLMProviderPublic])
def list_providers(session: SessionDep, user: CurrentUser) -> list[LLMProviderPublic]:
    ai_config_service.ensure_seeded(session)
    providers = session.exec(select(LLMProvider).order_by(LLMProvider.id)).all()
    return [_provider_public(p) for p in providers]


@router.get("/providers/{provider_id}", response_model=LLMProviderPublic)
def get_provider(
    provider_id: int, session: SessionDep, user: CurrentUser
) -> LLMProviderPublic:
    return _provider_public(_get_provider(provider_id, session))


@router.put("/providers/{provider_id}", response_model=LLMProviderPublic)
def update_provider(
    provider_id: int,
    payload: LLMProviderUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> LLMProviderPublic:
    p = _get_provider(provider_id, session)
    if payload.name is not None:
        p.name = payload.name
    if payload.base_url is not None:
        p.base_url = payload.base_url
    if payload.is_active is not None:
        p.is_active = payload.is_active
    if not is_masked_or_empty(payload.api_key):  # 空 / 掩码回写 → 不改 key
        p.api_key = payload.api_key
    session.add(p)
    session.commit()
    session.refresh(p)
    return _provider_public(p)


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_provider(provider_id: int, session: SessionDep, user: CurrentUser) -> None:
    # DB 级联:删 provider → 其 models CASCADE 删 → 相关 task 映射 SET NULL(回退 .env)
    session.delete(_get_provider(provider_id, session))
    session.commit()


# === 模型库 Models ===


@router.post(
    "/models", response_model=LLMModelPublic, status_code=status.HTTP_201_CREATED
)
def create_model(
    payload: LLMModelCreate, session: SessionDep, user: CurrentUser
) -> LLMModel:
    _get_provider(payload.provider_id, session)  # 校验 provider 存在
    m = LLMModel(
        provider_id=payload.provider_id,
        name=payload.name,
        model_name=payload.model_name,
        vendor=payload.vendor,
        is_active=payload.is_active,
    )
    session.add(m)
    session.commit()
    session.refresh(m)
    return m


@router.get("/models", response_model=list[LLMModelPublic])
def list_models(
    session: SessionDep,
    user: CurrentUser,
    provider_id: int | None = Query(default=None),
) -> list[LLMModel]:
    ai_config_service.ensure_seeded(session)
    stmt = select(LLMModel)
    if provider_id is not None:
        stmt = stmt.where(LLMModel.provider_id == provider_id)
    return list(session.exec(stmt.order_by(LLMModel.id)))


@router.get("/models/{model_id}", response_model=LLMModelPublic)
def get_model(model_id: int, session: SessionDep, user: CurrentUser) -> LLMModel:
    return _get_model(model_id, session)


@router.put("/models/{model_id}", response_model=LLMModelPublic)
def update_model(
    model_id: int, payload: LLMModelUpdate, session: SessionDep, user: CurrentUser
) -> LLMModel:
    m = _get_model(model_id, session)
    if payload.provider_id is not None:
        _get_provider(payload.provider_id, session)
        m.provider_id = payload.provider_id
    if payload.name is not None:
        m.name = payload.name
    if payload.model_name is not None:
        m.model_name = payload.model_name
    if payload.vendor is not None:
        m.vendor = payload.vendor
    if payload.is_active is not None:
        m.is_active = payload.is_active
    session.add(m)
    session.commit()
    session.refresh(m)
    return m


@router.delete("/models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(model_id: int, session: SessionDep, user: CurrentUser) -> None:
    session.delete(_get_model(model_id, session))
    session.commit()


@router.post("/models/{model_id}/test", response_model=LLMModelTestResult)
def test_model(
    model_id: int, session: SessionDep, user: CurrentUser
) -> LLMModelTestResult:
    """对模型做一次连通测试:先探 /v1/models,失败再回退一次极小 chat。"""
    m = _get_model(model_id, session)
    provider = _get_provider(m.provider_id, session)

    status_val = "error"
    message = ""
    start = time.perf_counter()
    try:
        client = OpenAI(
            api_key=provider.api_key or "sk-none",
            base_url=provider.base_url,
            timeout=10.0,
        )
        try:
            client.models.list()
            status_val, message = "connected", "models.list ok"
        except Exception:
            client.chat.completions.create(
                model=m.model_name,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
            status_val, message = "connected", "chat ok"
    except Exception as exc:
        status_val, message = "error", str(exc)[:480]

    latency_ms = int((time.perf_counter() - start) * 1000)
    now = datetime.now(timezone.utc)
    m.test_status = status_val
    m.test_message = message
    m.last_tested_at = now
    session.add(m)
    session.commit()
    return LLMModelTestResult(
        model_id=m.id,
        status=status_val,
        message=message,
        latency_ms=latency_ms,
        tested_at=now,
    )


@router.post("/test-config")
def test_config(
    payload: TestConfigRequest, session: SessionDep, user: CurrentUser
) -> dict:
    """测试一份模型配置是否生效:用给定 base_url + key 对 model_name 发一次极小 chat。

    base_url/key 来源:
      - provider_id:用库里 base_url + 明文 key(已有接入点)。
      - base_url + api_key:新建接入点、保存前先测(前端手里有明文 key)。
    返回 {status: connected/error, message, latency_ms};不抛。
    """
    base_url = payload.base_url
    api_key = payload.api_key
    if payload.provider_id is not None:
        provider = _get_provider(payload.provider_id, session)
        base_url = provider.base_url
        if is_masked_or_empty(api_key):
            api_key = provider.api_key
    if not base_url or not payload.model_name:
        return {"status": "error", "message": "缺少 base_url 或 model_name", "latency_ms": None}

    start = time.perf_counter()
    try:
        client = OpenAI(api_key=api_key or "sk-none", base_url=base_url, timeout=15.0)
        client.chat.completions.create(
            model=payload.model_name,
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=1,
        )
        return {
            "status": "connected",
            "message": "chat ok",
            "latency_ms": int((time.perf_counter() - start) * 1000),
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc)[:480],
            "latency_ms": int((time.perf_counter() - start) * 1000),
        }


# === 任务配置 Tasks ===


@router.get("/tasks", response_model=list[TaskConfigPublic])
def list_tasks(session: SessionDep, user: CurrentUser) -> list[TaskConfigPublic]:
    ai_config_service.ensure_seeded(session)
    configs = session.exec(select(TaskConfig)).all()
    by_key = {c.task_key: c for c in configs}
    ordered = [by_key[k] for k in ai_config_service.TASK_ORDER if k in by_key]
    ordered += [c for c in configs if c.task_key not in ai_config_service.TASK_ORDER]
    return [_task_public(c) for c in ordered]


@router.get("/tasks/{task_key}", response_model=TaskConfigPublic)
def get_task(task_key: str, session: SessionDep, user: CurrentUser) -> TaskConfigPublic:
    ai_config_service.ensure_seeded(session)
    c = session.exec(select(TaskConfig).where(TaskConfig.task_key == task_key)).first()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return _task_public(c)


@router.put("/tasks/{task_key}", response_model=TaskConfigPublic)
def update_task(
    task_key: str,
    payload: TaskConfigUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> TaskConfigPublic:
    c = session.exec(select(TaskConfig).where(TaskConfig.task_key == task_key)).first()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    if payload.model_id is not None:
        _get_model(payload.model_id, session)  # 校验存在
        c.model_id = payload.model_id
    if payload.system_prompt is not None:
        c.system_prompt = payload.system_prompt.strip() or None  # 空串 → 恢复默认
    session.add(c)
    session.commit()
    session.refresh(c)
    return _task_public(c)
