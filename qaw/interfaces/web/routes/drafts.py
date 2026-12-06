"""无代码草案与门禁工作台页面：草案列表、详情、确认、渲染检查与采纳。

薄调用层：全部业务逻辑在 qaw/core/draft_service.py，路由只做表单解析
与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
"""

from __future__ import annotations

import json
import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import VALIDATION_ERROR, QawError, draft_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/drafts", tags=["drafts"])

_DRAFT_TYPE_LABELS = {
    "pytest_case": "pytest 用例",
    "recipe": "Recipe 脚本",
    "service_method": "Service 方法",
    "refactor_case": "用例重构",
}

_STATUS_LABELS = {
    "editing": "编辑中",
    "confirmed": "已确认",
    "rendered": "已渲染",
    "gate_failed": "门禁失败",
    "gate_passed": "门禁通过",
    "applied": "已采纳",
    "rejected": "已驳回",
}


def _require_project(conn: sqlite3.Connection, request: Request):
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


@router.get("", response_class=HTMLResponse)
def drafts_page(
    request: Request,
    conn: DbConn,
    status: str = "",
) -> HTMLResponse:
    project = resolve_project(conn, request)
    drafts = draft_service.list_drafts(conn, project.id, status=status) if project else []
    return render_page(
        request,
        conn,
        "drafts.html",
        current_project=project,
        drafts=drafts,
        status=status,
        type_labels=_DRAFT_TYPE_LABELS,
        status_labels=_STATUS_LABELS,
    )


@router.post("")
async def create_draft(request: Request, conn: DbConn) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    draft_type = str(form.get("draft_type") or "pytest_case").strip()
    raw_spec = str(form.get("spec_json") or "").strip()
    if not raw_spec:
        raise QawError(VALIDATION_ERROR, "草案内容不能为空，请粘贴草案 JSON")
    try:
        spec = json.loads(raw_spec)
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"草案 JSON 解析失败: {exc}") from exc
    if not isinstance(spec, dict):
        raise QawError(VALIDATION_ERROR, "草案内容必须是 JSON 对象")
    draft = draft_service.submit_draft(
        conn,
        project.id,
        draft_type=draft_type,
        spec=spec,
        created_by=current_operator(request),
    )
    return RedirectResponse(f"/drafts/{draft.id}", status_code=303)


@router.get("/{draft_id}", response_class=HTMLResponse)
def draft_detail_page(
    request: Request,
    draft_id: str,
    conn: DbConn,
) -> HTMLResponse:
    draft = draft_service.get_draft(conn, draft_id)
    return render_page(
        request,
        conn,
        "draft_detail.html",
        current_project=resolve_project(conn, request),
        draft=draft,
        type_labels=_DRAFT_TYPE_LABELS,
        status_labels=_STATUS_LABELS,
    )


@router.post("/{draft_id}/confirm")
async def confirm_draft_route(
    request: Request,
    draft_id: str,
    conn: DbConn,
) -> RedirectResponse:
    form = await request.form()
    raw_spec = str(form.get("spec_json") or "").strip()
    spec_patch: dict | None = None
    if raw_spec:
        try:
            parsed = json.loads(raw_spec)
        except json.JSONDecodeError as exc:
            raise QawError(VALIDATION_ERROR, f"草案 JSON 解析失败: {exc}") from exc
        if not isinstance(parsed, dict):
            raise QawError(VALIDATION_ERROR, "草案修正内容必须是 JSON 对象")
        spec_patch = parsed
    draft_service.confirm_draft(
        conn, draft_id, spec_patch=spec_patch, operator=current_operator(request)
    )
    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)


@router.post("/{draft_id}/render")
async def render_draft_route(
    request: Request,
    draft_id: str,
    conn: DbConn,
) -> RedirectResponse:
    form = await request.form()
    run_smoke = str(form.get("run_smoke", "")).lower() in {"1", "true", "on"}
    draft_service.render_and_check_draft(conn, draft_id, run_smoke=run_smoke)
    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)


@router.post("/{draft_id}/apply")
async def apply_draft_route(
    request: Request,
    draft_id: str,
    conn: DbConn,
) -> RedirectResponse:
    form = await request.form()
    approved = str(form.get("approved", "")).lower() in {"1", "true", "on"}
    draft_service.apply_draft(conn, draft_id, operator=current_operator(request), approved=approved)
    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)
