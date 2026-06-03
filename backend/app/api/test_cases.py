"""测试用例 API:项目级列表(带过滤)、单条 CRUD、导出。"""
import csv
import io
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.dependencies import CurrentUser, SessionDep
from app.models.module import Module
from app.models.project import Project
from app.models.requirement import RequirementPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.test_point import TestPoint
from app.schemas.test_case import BatchReviewRequest, TestCaseListItem, TestCasePublic, TestCaseUpdate

router = APIRouter(tags=["test-cases"])


def _verify_project_access(project_id: int, session: Session, user_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def _verify_case_access(case_id: int, session: Session, user_id: int) -> TestCase:
    """通过 case → test_point → req_point → module → project 链校验所有权。"""
    case = session.get(TestCase, case_id)
    if case is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test case not found")

    tp = session.get(TestPoint, case.test_point_id)
    rp = session.get(RequirementPoint, tp.requirement_point_id) if tp else None
    module = session.get(Module, rp.module_id) if rp else None
    project = session.get(Project, module.project_id) if module else None

    if not project or project.owner_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test case not found")
    return case


@router.get(
    "/projects/{project_id}/test-cases",
    response_model=list[TestCaseListItem],
    summary="项目级用例列表(支持过滤)",
)
def list_project_test_cases(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    module_id: int | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    priority: str | None = None,
    execution_result: Annotated[
        str | None,
        Query(description="passed/failed/blocked/skipped/not_executed"),
    ] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[TestCaseListItem]:
    _verify_project_access(project_id, session, user.id)

    # 每个用例的最近一次执行子查询
    latest_subq = (
        select(
            TestCaseExecution.test_case_id,
            func.max(TestCaseExecution.executed_at).label("latest_at"),
        )
        .group_by(TestCaseExecution.test_case_id)
        .subquery()
    )

    # 主查询:用例 + 模块名 + 最近执行
    stmt = (
        select(
            TestCase,
            Module.id,
            Module.name,
            TestCaseExecution.result,
            TestCaseExecution.executed_at,
        )
        .join(TestPoint, TestPoint.id == TestCase.test_point_id)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .join(Module, Module.id == RequirementPoint.module_id)
        .outerjoin(
            latest_subq,
            latest_subq.c.test_case_id == TestCase.id,
        )
        .outerjoin(
            TestCaseExecution,
            (TestCaseExecution.test_case_id == TestCase.id)
            & (TestCaseExecution.executed_at == latest_subq.c.latest_at),
        )
        .where(Module.project_id == project_id)
    )

    if module_id is not None:
        stmt = stmt.where(Module.id == module_id)
    if status_filter:
        stmt = stmt.where(TestCase.status == status_filter)
    if priority:
        stmt = stmt.where(TestCase.priority == priority)
    if execution_result:
        if execution_result == "not_executed":
            stmt = stmt.where(TestCaseExecution.result.is_(None))
        else:
            stmt = stmt.where(TestCaseExecution.result == execution_result)

    stmt = stmt.order_by(TestCase.updated_at.desc()).limit(limit).offset(offset)

    items: list[TestCaseListItem] = []
    for case, mod_id, mod_name, exec_result, exec_at in session.exec(stmt):
        items.append(
            TestCaseListItem(
                id=case.id,
                code=case.code,
                title=case.title,
                priority=case.priority,
                status=case.status,
                automation=case.automation,
                design_method=case.design_method,
                review_comment=case.review_comment,
                module_id=mod_id,
                module_name=mod_name,
                latest_execution_result=exec_result,
                latest_executed_at=exec_at,
                updated_at=case.updated_at,
            )
        )
    return items


@router.get("/test-cases/{case_id}", response_model=TestCasePublic)
def get_test_case(case_id: int, session: SessionDep, user: CurrentUser) -> TestCase:
    return _verify_case_access(case_id, session, user.id)


@router.put("/test-cases/{case_id}", response_model=TestCasePublic)
def update_test_case(
    case_id: int,
    payload: TestCaseUpdate,
    session: SessionDep,
    user: CurrentUser,
) -> TestCase:
    case = _verify_case_access(case_id, session, user.id)

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(case, key, value)
    case.updated_by = user.id

    session.add(case)
    session.commit()
    session.refresh(case)
    return case


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(case_id: int, session: SessionDep, user: CurrentUser) -> None:
    case = _verify_case_access(case_id, session, user.id)
    session.delete(case)
    session.commit()


@router.post("/test-cases/batch-review")
def batch_review(
    payload: BatchReviewRequest,
    session: SessionDep,
    user: CurrentUser,
) -> dict:
    """批量评审:approve 或 reject 多条用例。"""
    if payload.status not in ("approved", "rejected"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "status must be 'approved' or 'rejected'")
    if not payload.ids:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "ids cannot be empty")

    count = 0
    for case_id in payload.ids:
        case = session.get(TestCase, case_id)
        if case is None:
            continue
        # 校验所有权
        tp = session.get(TestPoint, case.test_point_id)
        rp = session.get(RequirementPoint, tp.requirement_point_id) if tp else None
        module = session.get(Module, rp.module_id) if rp else None
        project = session.get(Project, module.project_id) if module else None
        if not project or project.owner_id != user.id:
            continue

        case.status = payload.status
        case.review_comment = payload.review_comment
        case.updated_by = user.id
        session.add(case)
        count += 1

    session.commit()
    return {"updated": count}


def _collect_export_rows(project_id: int, session: Session, module_id: int | None = None):
    """查询导出数据:用例 + 模块名 + 最近执行结果。"""
    latest_subq = (
        select(
            TestCaseExecution.test_case_id,
            func.max(TestCaseExecution.executed_at).label("latest_at"),
        )
        .group_by(TestCaseExecution.test_case_id)
        .subquery()
    )
    stmt = (
        select(TestCase, Module.name, TestCaseExecution.result)
        .join(TestPoint, TestPoint.id == TestCase.test_point_id)
        .join(RequirementPoint, RequirementPoint.id == TestPoint.requirement_point_id)
        .join(Module, Module.id == RequirementPoint.module_id)
        .outerjoin(latest_subq, latest_subq.c.test_case_id == TestCase.id)
        .outerjoin(
            TestCaseExecution,
            (TestCaseExecution.test_case_id == TestCase.id)
            & (TestCaseExecution.executed_at == latest_subq.c.latest_at),
        )
        .where(Module.project_id == project_id)
    )
    if module_id is not None:
        stmt = stmt.where(Module.id == module_id)
    stmt = stmt.order_by(Module.order_num, TestCase.code)
    return session.exec(stmt).all()


def _flatten_steps(steps: list[dict] | None) -> list[str]:
    """把 steps JSON 拍平成 [动作1, 预期1, 动作2, 预期2, ...]。"""
    if not steps:
        return []
    parts = []
    for s in steps:
        parts.append(s.get("action", ""))
        parts.append(s.get("expected", ""))
    return parts


EXPORT_HEADERS = [
    "用例编号", "模块", "标题", "优先级", "状态", "前置条件",
    "步骤(动作/预期)", "设计方法", "测试类别", "来源", "最近执行结果",
]


def _rows_to_csv(rows) -> StreamingResponse:
    buf = io.StringIO()
    buf.write("﻿")  # BOM for Excel
    writer = csv.writer(buf)
    writer.writerow(EXPORT_HEADERS)
    for case, mod_name, exec_result in rows:
        steps_text = ""
        if case.steps:
            parts = []
            for i, s in enumerate(case.steps, 1):
                parts.append(f"{i}. {s.get('action', '')} → {s.get('expected', '')}")
            steps_text = "\n".join(parts)
        writer.writerow([
            case.code, mod_name, case.title, case.priority, case.status,
            case.preconditions or "", steps_text, case.design_method or "",
            case.test_category or "", case.source, exec_result or "",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=test-cases.csv"},
    )


def _rows_to_xlsx(rows) -> StreamingResponse:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "测试用例"

    # 表头样式
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    wrap = Alignment(wrap_text=True, vertical="top")

    for col, h in enumerate(EXPORT_HEADERS, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = wrap

    for row_idx, (case, mod_name, exec_result) in enumerate(rows, 2):
        steps_text = ""
        if case.steps:
            parts = []
            for i, s in enumerate(case.steps, 1):
                parts.append(f"{i}. {s.get('action', '')} → {s.get('expected', '')}")
            steps_text = "\n".join(parts)
        ws.cell(row=row_idx, column=1, value=case.code)
        ws.cell(row=row_idx, column=2, value=mod_name)
        ws.cell(row=row_idx, column=3, value=case.title)
        ws.cell(row=row_idx, column=4, value=case.priority)
        ws.cell(row=row_idx, column=5, value=case.status)
        ws.cell(row=row_idx, column=6, value=case.preconditions or "").alignment = wrap
        ws.cell(row=row_idx, column=7, value=steps_text).alignment = wrap
        ws.cell(row=row_idx, column=8, value=case.design_method or "")
        ws.cell(row=row_idx, column=9, value=case.test_category or "")
        ws.cell(row=row_idx, column=10, value=case.source)
        ws.cell(row=row_idx, column=11, value=exec_result or "")

    # 列宽
    widths = [12, 14, 40, 8, 10, 30, 50, 14, 12, 12, 12]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=test-cases.xlsx"},
    )


def _rows_to_pdf(rows, project_name: str) -> StreamingResponse:
    """生成可打印 HTML,浏览器端 Ctrl+P 存 PDF(天然支持中文,无需嵌入字体)。"""
    from collections import OrderedDict

    grouped: OrderedDict[str, list] = OrderedDict()
    for case, mod_name, exec_result in rows:
        grouped.setdefault(mod_name or "Unknown", []).append((case, exec_result))

    modules_html = []
    for mod_name, cases in grouped.items():
        rows_html = []
        for case, exec_result in cases:
            steps_html = ""
            if case.steps:
                parts = []
                for s in case.steps:
                    parts.append(f"<li><b>{s.get('action','')}</b> → {s.get('expected','')}</li>")
                steps_html = f"<ol>{''.join(parts)}</ol>"
            rows_html.append(
                f"<tr>"
                f"<td class='code'>{case.code}</td>"
                f"<td>{case.title}</td>"
                f"<td>{case.priority}</td>"
                f"<td>{case.status}</td>"
                f"<td class='pre'>{case.preconditions or '—'}</td>"
                f"<td>{steps_html or '—'}</td>"
                f"<td>{exec_result or '—'}</td>"
                f"</tr>"
            )
        modules_html.append(
            f"<h2>{mod_name} ({len(cases)} 条)</h2>"
            f"<table><thead><tr>"
            f"<th>编号</th><th>标题</th><th>优先级</th><th>状态</th><th>前置条件</th><th>步骤</th><th>执行结果</th>"
            f"</tr></thead><tbody>{''.join(rows_html)}</tbody></table>"
        )

    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>{project_name} — 测试用例</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; padding: 24px; color: #1a1a1a; }}
  h1 {{ font-size: 20px; border-bottom: 2px solid #333; padding-bottom: 8px; }}
  h2 {{ font-size: 16px; margin-top: 28px; background: #f0f4f8; padding: 8px 12px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 12px; }}
  th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #f8f8f8; font-weight: 600; }}
  .code {{ font-family: monospace; white-space: nowrap; }}
  .pre {{ white-space: pre-wrap; font-size: 11px; }}
  ol {{ margin: 0; padding-left: 18px; }}
  @media print {{ body {{ padding: 0; }} h2 {{ page-break-after: avoid; }} tr {{ page-break-inside: avoid; }} }}
</style></head><body>
<h1>{project_name} — 测试用例 ({len(rows)} 条)</h1>
{''.join(modules_html)}
<p style="font-size:11px;color:#888;margin-top:32px;">由 TestFlow 自动生成 · Ctrl+P 可存为 PDF</p>
</body></html>"""

    return StreamingResponse(
        iter([html]),
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f"inline; filename={project_name}-test-cases.html"},
    )


@router.get("/projects/{project_id}/test-cases/export")
def export_test_cases(
    project_id: int,
    session: SessionDep,
    user: CurrentUser,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    module_id: int | None = None,
) -> StreamingResponse:
    """导出测试用例(完整字段:含步骤/前置条件/预期结果)。"""
    project = _verify_project_access(project_id, session, user.id)
    rows = _collect_export_rows(project_id, session, module_id)
    if format == "xlsx":
        return _rows_to_xlsx(rows)
    if format == "pdf":
        return _rows_to_pdf(rows, project.name)
    return _rows_to_csv(rows)
