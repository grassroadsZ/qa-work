"""用例语义树页面：过滤、卡片、详情与批量执行入口。"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from qaw.core import VALIDATION_ERROR, QawError, catalog_service
from qaw.interfaces.web.common import (
    DbConn,
    is_htmx,
    render_page,
    render_partial,
    resolve_project,
)

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("", response_class=HTMLResponse)
def cases_page(
    request: Request,
    conn: DbConn,
    q: str = "",
    module: str = "",
    marker: str = "",
    status: str = "",
    limit: int = 100,
    offset: int = 0,
) -> HTMLResponse:
    project = resolve_project(conn, request)
    page = (
        catalog_service.search_cases(
            conn,
            project.id,
            q=q,
            module=module,
            marker=marker,
            status=status,
            limit=max(1, min(limit, 300)),
            offset=max(0, offset),
        )
        if project is not None
        else None
    )
    filters = {
        "q": q,
        "module": module,
        "marker": marker,
        "status": status,
        "limit": max(1, min(limit, 300)),
        "offset": max(0, offset),
    }
    context = {
        "page": page,
        "filters": filters,
        "module_tree": (
            catalog_service.get_case_module_tree(conn, project.id) if project else []
        ),
        "case_total": (
            catalog_service.search_cases(conn, project.id, limit=1).total if project else 0
        ),
        "envs": list(project.config.environments.keys()) if project else [],
    }
    if is_htmx(request) and request.headers.get("HX-History-Restore-Request") != "true":
        return render_partial(
            request,
            "partials/_case_workspace.html",
            **context,
        )
    return render_page(
        request,
        conn,
        "cases.html",
        current_project=project,
        synced=request.query_params.get("synced", ""),
        **context,
    )


@router.get("/{case_id:path}", response_class=HTMLResponse)
def case_detail(
    request: Request,
    case_id: str,
    conn: DbConn,
) -> HTMLResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    case = catalog_service.get_case_detail(conn, project.id, case_id)
    return render_page(
        request,
        conn,
        "case_detail.html",
        current_project=project,
        case=case,
    )
