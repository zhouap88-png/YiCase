"""后台 Job worker。

复用 backend 镜像,docker compose 里以 `python -m app.worker` 单独跑一个容器。
循环:BRPOP 取 job_id → 按 type 分发 handler → 执行并心跳更新进度 → 终态落库。
"""
import time
from datetime import datetime, timezone

from sqlmodel import Session, select

import app.models  # noqa: F401 - 确保所有 table 注册(worker 不经过 main.py)
from app.database import engine
from app.models.job import Job
from app.services import job_handlers  # noqa: F401 - 触发 HANDLERS 注册
from app.services.job_handlers import HANDLERS
from app.services.job_queue import QUEUE_KEY, JobCanceled, get_redis


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _make_report(js: Session, job: Job):
    """返回进度心跳闭包:每次更新 Job 并 commit,让轮询端即时看到。

    取消检查:每次 refresh 重读状态,被取消则抛 JobCanceled 中止 handler。
    logs 是 JSON 列,用整列重新赋值(而非 .append)以让 SQLAlchemy 检测到变化。
    """

    def report(*, current=None, total=None, message=None, log=None) -> None:
        js.refresh(job)
        if job.status == "canceled":
            raise JobCanceled()
        if current is not None:
            job.progress_current = current
        if total is not None:
            job.progress_total = total
        if message is not None:
            job.progress_message = message
        if log is not None:
            job.logs = [*job.logs, log]
        js.add(job)
        js.commit()

    return report


def process_job(job_id: int) -> None:
    with Session(engine) as js:
        job = js.get(Job, job_id)
        if job is None:
            return
        if job.status != "queued":
            # 已取消 / 已处理 / 重复投递
            return

        job.status = "running"
        job.started_at = _now()
        js.add(job)
        js.commit()

        report = _make_report(js, job)
        try:
            handler = HANDLERS.get(job.type)
            if handler is None:
                raise RuntimeError(f"未知 job type: {job.type}")
            with Session(engine) as ws:
                result = handler(job, ws, report)
            js.refresh(job)
            job.status = "succeeded"
            job.result = result
            job.progress_message = None
        except JobCanceled:
            js.refresh(job)
            job.status = "canceled"
            job.logs = [*job.logs, "✗ 已取消"]
        except Exception as exc:  # noqa: BLE001 - worker 兜底,任何异常都落 failed
            js.refresh(job)
            job.status = "failed"
            job.error = str(exc)
            job.logs = [*job.logs, f"✗ 生成出错:{exc}"]
        job.finished_at = _now()
        js.add(job)
        js.commit()


def reconcile_on_startup() -> None:
    """容器重启对账:Redis 易失,补回可能丢失的投递,并清理中断的任务。

    - running → failed:被重启打断,不自动重跑(生成是追加写,避免重复)。
    - queued → 重新 LPUSH:其 Redis 投递可能随重启丢失。
    """
    r = get_redis()
    with Session(engine) as s:
        running = list(s.exec(select(Job).where(Job.status == "running")))
        for job in running:
            job.status = "failed"
            job.error = "中断:worker 重启"
            job.logs = [*job.logs, "✗ 中断:worker 重启,请重试"]
            job.finished_at = _now()
            s.add(job)
        queued = list(s.exec(select(Job).where(Job.status == "queued")))
        queued_ids = [j.id for j in queued]
        s.commit()
    for jid in queued_ids:
        r.lpush(QUEUE_KEY, str(jid))
    if running or queued_ids:
        print(
            f"[worker] 对账:running→failed {len(running)} 个,queued 重新入队 {len(queued_ids)} 个",
            flush=True,
        )


def main() -> None:
    r = get_redis()
    print("[worker] 启动,等待 Redis…", flush=True)
    for _ in range(30):
        try:
            r.ping()
            break
        except Exception:  # noqa: BLE001
            time.sleep(1)
    # 等待 schema 就绪(由 backend 建表)。冷启动时 worker 可能先于 backend,
    # 这里重试而非崩溃,避免 restart 循环刷栈。
    for _ in range(60):
        try:
            reconcile_on_startup()
            break
        except Exception as exc:  # noqa: BLE001
            print(f"[worker] 等待 schema 就绪…({exc})", flush=True)
            time.sleep(1)
    print(f"[worker] 就绪,监听队列 {QUEUE_KEY}", flush=True)
    while True:
        item = r.brpop(QUEUE_KEY, timeout=5)
        if item is None:
            continue
        _, job_id = item
        try:
            process_job(int(job_id))
        except Exception as exc:  # noqa: BLE001 - 单个 job 失败不应杀掉 worker
            print(f"[worker] process_job({job_id}) 顶层异常:{exc}", flush=True)


if __name__ == "__main__":
    main()
