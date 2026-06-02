"""Job 类型 → 处理函数 注册表。worker 按 job.type 分发到这里。

handler 签名:(job, ws, report) -> dict
  job    : 当前 Job(读 payload / owner_id;状态与进度更新交给 worker / report)
  ws     : 领域写库用的 work session(与 worker 管 Job 的 session 隔离,互不干扰事务)
  report : report(current=, total=, message=, log=) 进度心跳;内部检查取消并即时落库

handler 返回的 dict 会写入 Job.result。
"""
from collections.abc import Callable

from sqlmodel import Session

from app.models.job import Job
from app.models.module import Module
from app.services import generation_service

# job.type -> handler
HANDLERS: dict[str, Callable[[Job, Session, Callable], dict]] = {}


def handler(job_type: str) -> Callable:
    def deco(fn: Callable) -> Callable:
        HANDLERS[job_type] = fn
        return fn

    return deco


@handler("sow_generation")
def run_sow_generation(job: Job, ws: Session, report: Callable) -> dict:
    """按模块逐阶段生成测试点 + 用例,复用 generation_service。

    进度分两层:report 的 current/total 走「模块 × 阶段」粗粒度(驱动进度条),
    传给 service 的 progress_cb 走「需求点 / 批次」细粒度(只更新 message)。
    日志行沿用前端原有文案,直接 append 到 Job.logs。
    """
    payload = job.payload or {}
    module_ids: list[int] = payload.get("module_ids", [])
    stages: list[str] = payload.get("stages") or ["test_points", "test_cases"]

    total_units = len(module_ids) * len(stages)
    done = 0
    total_cases = 0
    total_errors = 0
    report(current=0, total=total_units, message="开始生成")

    # service 细粒度回调:只更新当前步文案
    def sub(_cur: int, _tot: int, msg: str) -> None:
        report(message=msg)

    for module_id in module_ids:
        module = ws.get(Module, module_id)
        name = module.name if module else f"#{module_id}"

        if "test_points" in stages:
            report(log=f"▶ 「{name}」生成测试点…")
            res = generation_service.generate_test_points_for_module(
                module_id, ws, job.owner_id, progress_cb=sub
            )
            done += 1
            errs = res.get("errors") or []
            total_errors += len(errs)
            line = f"  ✓ 测试点 {res.get('test_points_created', 0)} 个"
            if errs:
                line += f"(⚠ {len(errs)} 个失败)"
            report(current=done, log=line)

        if "test_cases" in stages:
            report(log=f"▶ 「{name}」设计测试用例…")
            res = generation_service.design_test_cases_for_module(
                module_id, ws, job.owner_id, progress_cb=sub
            )
            done += 1
            created = res.get("test_cases_created", 0)
            total_cases += created
            errs = res.get("errors") or []
            total_errors += len(errs)
            line = f"  ✓ 测试用例 {created} 个"
            if errs:
                line += f"(⚠ {len(errs)} 个失败)"
            report(current=done, log=line)

    summary = f"完成 · 共生成 {total_cases} 个测试用例"
    if total_errors:
        summary += f";{total_errors} 项失败(多为 LLM 调用错误,检查 AI 配置 / one-api 连通)"
    report(log=summary)
    return {
        "test_cases_created": total_cases,
        "modules": len(module_ids),
        "errors": total_errors,
    }
