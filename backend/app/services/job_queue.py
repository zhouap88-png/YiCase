"""通用后台 Job 队列。

Postgres `jobs` 表存状态(真相源),Redis list 仅做投递(LPUSH 入队 / worker BRPOP 出队)。
"""
from typing import Any

import redis
from sqlmodel import Session

from app.config import settings
from app.models.job import Job

QUEUE_KEY = "testflow:jobs:queue"


class JobCanceled(Exception):
    """worker 心跳检测到任务被取消时抛出,用于中止 handler。"""


_redis: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """进程内复用一个 Redis 连接。"""
    global _redis
    if _redis is None:
        _redis = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


def enqueue(
    session: Session,
    *,
    type: str,
    payload: dict[str, Any],
    owner_id: int,
    project_id: int | None = None,
) -> Job:
    """建 Job 行(queued)→ 投递 id 到 Redis → 返回已落库的 Job。"""
    job = Job(type=type, payload=payload, owner_id=owner_id, project_id=project_id)
    session.add(job)
    session.commit()
    session.refresh(job)
    get_redis().lpush(QUEUE_KEY, str(job.id))
    return job
