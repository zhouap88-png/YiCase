"""测试点 / 测试用例生成业务编排。

按模块触发。这两个函数既被同步 HTTP endpoint 直接调用,也被后台 Job
worker 复用(传入 progress_cb 汇报细粒度进度);progress_cb 为 None 时行为不变。
"""
from collections.abc import Callable

from sqlmodel import Session, func, select

from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase
from app.models.test_point import TestPoint
from app.services import ai_config_service, llm_client

PRIORITY_MAP = {"high": "P0", "medium": "P1", "low": "P2"}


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

    # 全局 TP 序号
    next_tp_seq = (session.exec(select(func.count(TestPoint.id))).one()) + 1

    cfg = ai_config_service.resolve_task("test_point_generation", session)
    tp_count = 0
    errors: list[dict] = []

    total = len(rps)
    for i, rp in enumerate(rps):
        try:
            result = llm_client.generate_test_points(
                rp.content,
                model=cfg.model_name,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                system_prompt=cfg.system_prompt,
            )
        except Exception as exc:
            errors.append({"requirement_point_id": rp.id, "error": str(exc)})
            if progress_cb:
                progress_cb(i + 1, total, f"「{module.name}」需求点 {i + 1}/{total}")
            continue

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

        if progress_cb:
            progress_cb(i + 1, total, f"「{module.name}」需求点 {i + 1}/{total}")

    session.commit()

    return {
        "module_id": module_id,
        "module_name": module.name,
        "requirement_points_processed": len(rps),
        "test_points_created": tp_count,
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
    existing_tc_tp_ids = {
        row[0]
        for row in session.exec(
            select(TestCase.test_point_id).where(
                TestCase.test_point_id.in_([tp.id for tp in tps])
            )
        )
    }
    pending_tps = [tp for tp in tps if tp.id not in existing_tc_tp_ids]

    if not pending_tps:
        return {
            "module_id": module_id,
            "module_name": module.name,
            "test_points_processed": 0,
            "test_cases_created": 0,
            "errors": [{"info": "All test points already have test cases"}],
        }

    # 全局 TC 序号
    next_tc_seq = (session.exec(select(func.count(TestCase.id))).one()) + 1

    # 准备给 LLM 的输入(prompts.py 期待的字段)
    tps_payload = [
        {
            "id": tp.id,
            "content": tp.title,
            "test_type": "functional",  # 简化版:test_type 暂时统一,Week 4 优化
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
            result = llm_client.design_test_cases(
                batch,
                model=cfg.model_name,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                system_prompt=cfg.system_prompt,
            )
        except Exception as exc:
            errors.append({"batch_start": batch_idx, "error": str(exc)})
            if progress_cb:
                progress_cb(batch_no, total_batches, f"「{module.name}」用例批次 {batch_no}/{total_batches}")
            continue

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
                    test_category="functional",  # 简化
                    status="draft",
                    automation="manual",
                    source="ai_generated",
                    created_by=user_id,
                )
            )
            next_tc_seq += 1
            tc_count += 1

        if progress_cb:
            progress_cb(batch_no, total_batches, f"「{module.name}」用例批次 {batch_no}/{total_batches}")

    session.commit()

    return {
        "module_id": module_id,
        "module_name": module.name,
        "test_points_processed": len(pending_tps),
        "test_cases_created": tc_count,
        "errors": errors,
    }
