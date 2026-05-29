"""演示数据种子脚本。给指定项目灌入多样化的真实测试用例。

用法(在 backend 容器内):
    python seed_demo.py [project_id]
默认 project_id=1。会清掉该项目下已有的模块/用例再重新灌,保证可重复运行。
"""
import sys
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select, delete

from app.database import engine
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.test_point import TestPoint
from app.models.user import User

PROJECT_ID = int(sys.argv[1]) if len(sys.argv) > 1 else 1

# 模块 → 需求点 → 用例(标题, 优先级, 状态, 设计方法, 执行结果列表)
DATA = {
    "用户认证": [
        ("支持邮箱+密码登录", [
            ("邮箱密码正确时成功登录并跳转工作台", "P0", "approved", "等价类", ["passed"]),
            ("密码错误时提示错误且不登录", "P1", "approved", "边界值", ["passed", "passed"]),
            ("连续 5 次失败锁定账号 30 分钟", "P0", "under_review", "状态转换", []),
        ]),
        ("OAuth 第三方登录", [
            ("Google 首次登录自动创建账号", "P2", "draft", "场景法", []),
            ("第三方授权取消时回到登录页", "P2", "approved", "场景法", ["passed"]),
        ]),
        ("忘记密码邮箱重置", [
            ("重置链接 24 小时内有效", "P1", "approved", "边界值", ["passed"]),
            ("重置链接过期后提示重新申请", "P1", "rejected", "边界值", ["failed"]),
        ]),
    ],
    "订单管理": [
        ("创建订单", [
            ("必填字段为空时阻止提交", "P1", "approved", "等价类", ["passed"]),
            ("订单金额超 100 万需主管二次审批", "P0", "under_review", "边界值", []),
            ("库存不足时下单失败并提示", "P0", "approved", "场景法", ["failed", "passed"]),
        ]),
        ("订单取消与退款", [
            ("已支付订单 7 天内可退款", "P1", "approved", "边界值", ["passed"]),
            ("超过 7 天不可退款", "P1", "approved", "边界值", ["passed"]),
            ("取消后库存 5 秒内释放", "P1", "draft", "场景法", []),
        ]),
    ],
    "支付结算": [
        ("支付宝扫码支付", [
            ("支付成功后订单状态自动变更", "P0", "approved", "场景法", ["passed"]),
            ("支付失败 5 秒内回调,超时重试 3 次", "P0", "approved", "错误推测", ["blocked"]),
        ]),
        ("发票管理", [
            ("单笔订单可开具增值税电子发票", "P2", "draft", "等价类", []),
            ("发票金额与订单金额一致", "P1", "under_review", "边界值", []),
        ]),
    ],
    "客户管理": [
        ("新增客户", [
            ("手机号必须为 11 位有效号码", "P1", "approved", "边界值", ["passed"]),
            ("重复手机号时提示客户已存在", "P2", "approved", "等价类", ["passed"]),
        ]),
        ("客户标签", [
            ("单个客户最多关联 20 个标签", "P3", "approved", "边界值", ["passed"]),
            ("删除标签后关联关系同步移除", "P3", "draft", "场景法", []),
        ]),
    ],
}


def steps_for(title: str) -> list[dict]:
    return [
        {"step": 1, "action": f"进入相关功能页面,准备验证「{title}」", "expected": "页面正常加载,无报错"},
        {"step": 2, "action": "按用例条件输入测试数据并提交", "expected": "系统按预期校验输入"},
        {"step": 3, "action": "观察系统响应与状态变化", "expected": title},
    ]


def main() -> None:
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        project = db.get(Project, PROJECT_ID)
        if not project:
            print(f"✗ 项目 {PROJECT_ID} 不存在")
            return
        user = db.exec(select(User)).first()
        if not user:
            print("✗ 没有用户")
            return

        # 清掉该项目已有的模块链(级联删 rp/tp/tc/execution)
        old_modules = db.exec(select(Module).where(Module.project_id == PROJECT_ID)).all()
        for m in old_modules:
            rps = db.exec(select(RequirementPoint).where(RequirementPoint.module_id == m.id)).all()
            for rp in rps:
                tps = db.exec(select(TestPoint).where(TestPoint.requirement_point_id == rp.id)).all()
                for tp in tps:
                    tcs = db.exec(select(TestCase).where(TestCase.test_point_id == tp.id)).all()
                    for tc in tcs:
                        db.exec(delete(TestCaseExecution).where(TestCaseExecution.test_case_id == tc.id))
                        db.delete(tc)
                    db.delete(tp)
                db.delete(rp)
            db.delete(m)
        db.commit()

        rp_seq = tp_seq = tc_seq = 0
        total_tc = total_exec = 0

        for m_order, (module_name, rps) in enumerate(DATA.items(), start=1):
            module = Module(
                project_id=PROJECT_ID, name=module_name, source="ai_inferred",
                status="active", chapter_index=str(m_order), order_num=m_order,
            )
            db.add(module)
            db.flush()

            for rp_order, (rp_title, cases) in enumerate(rps, start=1):
                rp_seq += 1
                rp = RequirementPoint(
                    module_id=module.id, code=f"RP-{rp_seq:03d}", title=rp_title,
                    content=rp_title, priority="P1", source="ai_generated", order_num=rp_order,
                )
                db.add(rp)
                db.flush()

                for c_order, (title, prio, status, method, results) in enumerate(cases, start=1):
                    tp_seq += 1
                    tp = TestPoint(
                        requirement_point_id=rp.id, code=f"TP-{tp_seq:03d}", title=title,
                        design_method=method, priority=prio, source="ai_generated", order_num=c_order,
                    )
                    db.add(tp)
                    db.flush()

                    tc_seq += 1
                    tc = TestCase(
                        test_point_id=tp.id, code=f"TC-{tc_seq:04d}", title=title,
                        preconditions=f"已完成「{module_name}」相关的前置配置,测试账号可用。",
                        steps=steps_for(title), priority=prio, design_method=method,
                        test_category="functional", status=status, automation="manual",
                        source="ai_generated", created_by=user.id,
                    )
                    db.add(tc)
                    db.flush()
                    total_tc += 1

                    # 执行历史(最新在后,executed_at 递增)
                    for ei, result in enumerate(results):
                        db.add(TestCaseExecution(
                            test_case_id=tc.id, executed_by=user.id, result=result,
                            comment="自动回归" if result == "passed" else ("待复核" if result == "failed" else "环境阻塞"),
                            environment="staging", build_version="v2.0.0",
                            executed_at=now - timedelta(days=len(results) - ei, hours=ei),
                        ))
                        total_exec += 1

        db.commit()
        print(f"✓ 项目 {PROJECT_ID}「{project.name}」灌入完成:")
        print(f"  模块 {len(DATA)} · 用例 {total_tc} · 执行记录 {total_exec}")


if __name__ == "__main__":
    main()
