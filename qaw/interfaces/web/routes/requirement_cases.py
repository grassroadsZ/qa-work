"""需求用例页：由需求文档确定性生成可执行用例、批量提交为草案与导出。

薄调用层：全部业务逻辑在 qaw/core/requirement_case_service.py，
路由只做表单解析与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。

挂接（总协调人接线，本模块不改 app.py）：
    from qaw.interfaces.web.routes import requirement_cases
    application.include_router(requirement_cases.router)

生成是无状态的：每次打开页面都按当前文档重新生成同一批用例；
“提交为草案”表单回传选中的 case id，服务端重新生成后过滤提交，
不依赖数据库存中间态。提交只产生 editing 状态草案，后续确认 /
渲染 / 门禁 / 采纳仍走现有草案流程。
"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from qaw.core import VALIDATION_ERROR, QawError, requirement_case_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/requirements/{requirement_id}/cases", tags=["requirement-cases"])

_EXPORT_MEDIA_TYPES = {
    "markdown": "text/markdown; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
}


def _require_project(conn: sqlite3.Connection, request: Request):
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


@router.get("", response_class=HTMLResponse)
def requirement_cases_page(
    request: Request,
    requirement_id: str,
    conn: DbConn,
    submitted: str = "",
) -> HTMLResponse:
    project = _require_project(conn, request)
    load_error = ""
    doc = None
    cases: list = []
    try:
        doc = requirement_case_service.load_requirement(project.root_path, requirement_id)
        cases = requirement_case_service.generate_cases(
            project.root_path,
            requirement_id,
            conn=conn,
            project_id=project.id,
        )
    except QawError as exc:
        # 需求服务未就绪时页面仍可打开并说明原因，其余业务错误走统一错误页。
        if exc.code != "NOT_IMPLEMENTED":
            raise
        load_error = exc.message
    return render_page(
        request,
        conn,
        "requirement_cases.html",
        current_project=project,
        requirement_id=requirement_id,
        requirement=doc,
        requirement_title=(getattr(doc, "title", "") or requirement_id) if doc else requirement_id,
        cases=cases,
        load_error=load_error,
        submitted=submitted,
    )


@router.post("/generate")
def regenerate_cases_route(
    requirement_id: str,
    conn: DbConn,
    request: Request,
) -> RedirectResponse:
    """重新生成：生成是无状态的，回到列表页即按当前文档重新生成。"""
    _require_project(conn, request)
    return RedirectResponse(f"/requirements/{requirement_id}/cases", status_code=303)


@router.post("/submit")
async def submit_cases_route(
    request: Request,
    requirement_id: str,
    conn: DbConn,
) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    case_ids = [value.strip() for value in form.getlist("case_ids") if str(value).strip()]
    if not case_ids:
        raise QawError(VALIDATION_ERROR, "请先勾选至少 1 条用例，再提交为草案")
    draft_ids = requirement_case_service.submit_cases_as_drafts(
        conn,
        project.id,
        project.root_path,
        requirement_id,
        case_ids,
        operator=current_operator(request),
    )
    return RedirectResponse(
        f"/requirements/{requirement_id}/cases?submitted={len(draft_ids)}",
        status_code=303,
    )


@router.get("/export/{fmt}")
def export_cases_route(
    request: Request,
    requirement_id: str,
    fmt: str,
    conn: DbConn,
) -> Response:
    project = _require_project(conn, request)
    filename, content = requirement_case_service.export_cases(
        project.root_path,
        requirement_id,
        fmt,
        conn=conn,
        project_id=project.id,
    )
    return Response(
        content=content,
        media_type=_EXPORT_MEDIA_TYPES[fmt],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
