"""测试点 / 测试用例生成业务编排。

按模块触发。这两个函数既被同步 HTTP endpoint 直接调用,也被后台 Job
worker 复用(传入 progress_cb 汇报细粒度进度);progress_cb 为 None 时行为不变。

Phase 0 改进(2026-06-02):
  - 事务粒度:每需求点/每批 commit,worker 中断不丢已生成数据
  - 去重:跳过已有 ai_generated 测试点的需求点
  - 序号:每步 commit 后重算,避免并发竞态
  - 错误分类:只捕获 transient LLM 错误(超时/连接/5xx/限流),编程错误冒泡
  - 重试:transient 错误退避重试 2 次(共 3 次尝试)
"""
import time
from collections.abc import Callable

from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
from sqlmodel import Session, func, select

from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase
from app.models.test_point import TestPoint
from app.services import ai_config_service, llm_client

PRIORITY_MAP = {"high": "P0", "medium": "P1", "low": "P2"}

# transient LLM 错误:可重试(网络/上游波动)
TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, InternalServerError, RateLimitError)


def _call_with_retry(fn, *args, max_retries: int = 2, **kwargs):
    """对 transient LLM 错误做退避重试。非 transient 错误直接抛。"""
    for attempt in range(max_retries + 1):
        try:
            return fn(*args, **kwargs)
        except TRANSIENT_ERRORS:
            if attempt == max_retries:
                raise
            time.sleep(2 * (attempt + 1))  # 2s, 4s


def _verify_module_access(
    module_id: int, session: Session, user_id: int
) -> Module:
    module = session.get(Module, module_id)
    if module is None:
        raise PermissionError("Module not found")
    project = session.get(Project, module.project_id)
    if project is None or project.owner_id != user_id:
        raise PermissionError("Module not found")
    return module


def _next_code_seq(session: Session, model) -> int:
    """从数据库取当前最大 ID + 1 作为序号基数。"""
    return (session.exec(select(func.count(model.id))).one()) + 1


def generate_test_points_for_module(
    module_id: int,
    session: Session,
    user_id: int,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> dict:
    """为模块下所有需求点生成测试点。"""
    module = _verify_module_access(module_id, session, user_id)

    rps = session.exec(
        select(RequirementPoint).where(RequirementPoint.module_id == module_id)
    ).all()

    if not rps:
        return {
            "module_id": module_id,
            "module_name": module.name,
            "requirement_points_processed": 0,
            "test_points_created": 0,
            "errors": [],
        }

    # 去重:跳过已有 ai_generated 测试点的需求点
    existing_tp_rp_ids = set(
        session.exec(
            select(TestPoint.requirement_point_id).where(
                TestPoint.requirement_point_id.in_([rp.id for rp in rps]),
                TestPoint.source == "ai_generated",
            )
        ).all()
    )
    skipped = len(existing_tp_rp_ids)
    rps = [rp for rp in rps if rp.id not in existing_tp_rp_ids]

    if not rps:
        return {
            "module_id": module_id,
            "module_name": module.name,
            "requirement_points_processed": 0,
            "test_points_created": 0,
            "skipped": skipped,
            "errors": [],
        }

    cfg = ai_config_service.resolve_task("test_point_generation", session)
    tp_count = 0
    errors: list[dict] = []

    total = len(rps)
    for i, rp in enumerate(rps):
        try:
            result = _call_with_retry(
                llm_client.generate_test_points,
                rp.content,
                model=cfg.model_name,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                system_prompt=cfg.system_prompt,
            )
        except TRANSIENT_ERRORS as exc:
            # 重试用尽仍失败
            errors.append({"requirement_point_id": rp.id, "error": str(exc)})
            if progress_cb:
                progress_cb(i + 1, total, f"「{module.name}」需求点 {i + 1}/{total}")
            continue
        # 非 transient 错误(认证/格式/编程)直接冒泡,不吞

        # 每需求点 commit 后重算序号,避免并发竞态
        next_tp_seq = _next_code_seq(session, TestPoint)

        for idx, draft in enumerate(result.test_points):
            session.add(
                TestPoint(
                    requirement_point_id=rp.id,
                    code=f"TP-{next_tp_seq:03d}",
                    title=draft.content,
                    design_method=draft.design_method,
                    priority=PRIORITY_MAP.get(draft.priority, "P2"),
                    source="ai_generated",
                    order_num=idx + 1,
                )
            )
            next_tp_seq += 1
            tp_count += 1

        # 每需求点立即 commit — worker 中断不丢已生成数据
        session.commit()

        if progress_cb:
            progress_cb(i + 1, total, f"「{module.name}」需求点 {i + 1}/{total}")

    return {
        "module_id": module_id,
        "module_name": module.name,
        "requirement_points_processed": len(rps),
        "test_points_created": tp_count,
        "skipped": skipped,
        "errors": errors,
    }


def design_test_cases_for_module(
    module_id: int,
    session: Session,
    user_id: int,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> dict:
    """为模块下所有测试点(还没有用例的)设计测试用例。"""
    module = _verify_module_access(module_id, session, user_id)

    # 找该 module 下的 test_points,以及它们已有的 test_cases
    tps = session.exec(
        select(TestPoint)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .where(RequirementPoint.module_id == module_id)
    ).all()

    if not tps:
        return {
            "module_id": module_id,
            "module_name": module.name,
            "test_points_processed": 0,
            "test_cases_created": 0,
            "errors": [],
        }

    # 过滤掉已有用例的测试点(避免重复生成)
    existing_tc_tp_ids = set(
        session.exec(
            select(TestCase.test_point_id).where(
                TestCase.test_point_id.in_([tp.id for tp in tps])
            )
        ).all()
    )
    pending_tps = [tp for tp in tps if tp.id not in existing_tc_tp_ids]

    if not pending_tps:
        return {
            "module_id": module_id,
            "module_name": module.name,
            "test_points_processed": 0,
            "test_cases_created": 0,
            "errors": [{"info": "All test points already have test cases"}],
        }

    # 准备给 LLM 的输入(prompts.py 期待的字段)
    tps_payload = [
        {
            "id": tp.id,
            "content": tp.title,
            "test_type": "functional",
            "design_method": tp.design_method or "scenario",
            "priority": tp.priority,
            "requirement_point_id": tp.requirement_point_id,
        }
        for tp in pending_tps
    ]

    errors: list[dict] = []
    tc_count = 0

    cfg = ai_config_service.resolve_task("test_case_design", session)

    # 分批调用,避免单次 prompt 太长(prompts.py 鼓励批次)
    BATCH_SIZE = 5
    total_batches = (len(tps_payload) + BATCH_SIZE - 1) // BATCH_SIZE
    for batch_idx in range(0, len(tps_payload), BATCH_SIZE):
        batch = tps_payload[batch_idx : batch_idx + BATCH_SIZE]
        batch_no = batch_idx // BATCH_SIZE + 1
        try:
            result = _call_with_retry(
                llm_client.design_test_cases,
                batch,
                model=cfg.model_name,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                system_prompt=cfg.system_prompt,
            )
        except TRANSIENT_ERRORS as exc:
            errors.append({"batch_start": batch_idx, "error": str(exc)})
            if progress_cb:
                progress_cb(batch_no, total_batches, f"「{module.name}」用例批次 {batch_no}/{total_batches}")
            continue
        # 非 transient 错误直接冒泡

        # 每批 commit 后重算序号
        next_tc_seq = _next_code_seq(session, TestCase)

        # 用 test_point_id 找回对应 TestPoint,落库
        tps_by_id = {tp.id: tp for tp in pending_tps}
        for draft in result.test_cases:
            tp = tps_by_id.get(draft.test_point_id)
            if tp is None:
                errors.append(
                    {
                        "test_point_id": draft.test_point_id,
                        "error": "LLM returned an unknown test_point_id",
                    }
                )
                continue

            session.add(
                TestCase(
                    test_point_id=tp.id,
                    code=f"TC-{next_tc_seq:04d}",
                    title=draft.title,
                    preconditions=draft.preconditions,
                    steps=[step.model_dump() for step in draft.test_steps],
                    expected_result=None,  # 在 steps 里
                    priority=tp.priority,
                    design_method=tp.design_method,
                    test_category="functional",
                    status="draft",
                    automation="manual",
                    source="ai_generated",
                    created_by=user_id,
                )
            )
            next_tc_seq += 1
            tc_count += 1

        # 每批立即 commit — worker 中断不丢已生成数据
        session.commit()

        if progress_cb:
            progress_cb(batch_no, total_batches, f"「{module.name}」用例批次 {batch_no}/{total_batches}")

    return {
        "module_id": module_id,
        "module_name": module.name,
        "test_points_processed": len(pending_tps),
        "test_cases_created": tc_count,
        "errors": errors,
    }


def optimize_test_cases_for_module(
    module_id: int,
    session: Session,
    user_id: int,
    progress_cb = None,
) -> dict:
    """第 4 阶段:优化模块下已有的测试用例。"""
    from app.services.llm_client import optimize_test_cases

    module = _verify_module_access(module_id, session, user_id)

    cases = session.exec(
        select(TestCase)
        .join(TestPoint, TestPoint.id == TestCase.test_point_id)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .where(RequirementPoint.module_id == module_id)
    ).all()

    if not cases:
        return {"module_id": module_id, "module_name": module.name, "cases_processed": 0, "cases_optimized": 0, "errors": []}

    cfg = ai_config_service.resolve_task("test_case_optimization", session)
    BATCH_SIZE = 5
    total_batches = (len(cases) + BATCH_SIZE - 1) // BATCH_SIZE
    errors = []
    optimized_count = 0

    for batch_idx in range(0, len(cases), BATCH_SIZE):
        batch = cases[batch_idx : batch_idx + BATCH_SIZE]
        batch_no = batch_idx // BATCH_SIZE + 1
        batch_input = [{"id": c.id, "title": c.title, "preconditions": c.preconditions or "", "test_steps": c.steps or [], "priority": c.priority, "design_method": c.design_method or ""} for c in batch]

        try:
            result = _call_with_retry(optimize_test_cases, batch_input, model=cfg.model_name, base_url=cfg.base_url, api_key=cfg.api_key, system_prompt=cfg.system_prompt)
        except TRANSIENT_ERRORS as exc:
            errors.append({"batch_start": batch_idx, "error": str(exc)})
            if progress_cb: progress_cb(batch_no, total_batches, f"优化批次 {batch_no}/{total_batches}")
            continue

        cases_by_id = {c.id: c for c in batch}
        for optimized in result.optimized_cases:
            case = cases_by_id.get(optimized.id)
            if case is None: continue
            case.title = optimized.title
            case.preconditions = optimized.preconditions
            case.steps = [s.model_dump() for s in optimized.test_steps]
            case.design_method = optimized.design_method
            case.priority = optimized.priority
            case.updated_by = user_id
            session.add(case)
            optimized_count += 1

        session.commit()
        if progress_cb: progress_cb(batch_no, total_batches, f"优化批次 {batch_no}/{total_batches}")

    return {"module_id": module_id, "module_name": module.name, "cases_processed": len(cases), "cases_optimized": optimized_count, "errors": errors}
