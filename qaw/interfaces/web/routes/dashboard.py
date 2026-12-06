"""仪表盘与全局项目/操作人切换路由。"""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import (
    VALIDATION_ERROR,
    QawError,
    apifox_service,
    catalog_service,
    project_service,
    recipe_service,
    runner_service,
)
from qaw.interfaces.web.common import (
    DbConn,
    load_projects,
    render_page,
    resolve_project,
    safe_call,
)

router = APIRouter()


def _safe_next(value: str) -> str:
    candidate = (value or "/").strip()
    if not candidate.startswith("/") or candidate.startswith("//"):
        return "/"
    if urlsplit(candidate).netloc:
        return "/"
    return candidate


@router.post("/project/switch")
def switch_project(
    project_id: Annotated[str, Form()],
    conn: DbConn,
    next: Annotated[str, Form()] = "/",
) -> RedirectResponse:
    project_service.get_project(conn, project_id)
    response = RedirectResponse(_safe_next(next), status_code=303)
    response.set_cookie("qaw_project", project_id, httponly=True, samesite="lax")
    return response


@router.post("/operator")
def switch_operator(
    operator: Annotated[str, Form()] = "local",
    next: Annotated[str, Form()] = "/",
) -> RedirectResponse:
    clean = operator.strip()[:64] or "local"
    response = RedirectResponse(_safe_next(next), status_code=303)
    response.set_cookie("qaw_operator", clean, max_age=365 * 24 * 3600, samesite="lax")
    return response


@router.post("/index/sync")
def sync_case_index(
    request: Request,
    conn: DbConn,
    next: Annotated[str, Form()] = "/cases",
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    result = catalog_service.sync_project_index(conn, project.id, full=True)
    target = _safe_next(next)
    if target not in {"/", "/cases"}:
        target = "/cases"
    message = (
        f"索引同步完成：扫描 {result.scanned_files} 个文件，"
        f"更新 {result.upserted_cases} 条用例，移除 {result.removed_cases} 条，"
        f"耗时 {result.duration_ms}ms。"
    )
    return RedirectResponse(f"{target}?{urlencode({'synced': message})}", status_code=303)


@router.get("/", response_class=HTMLResponse)
def dashboard_page(
    request: Request,
    conn: DbConn,
) -> HTMLResponse:
    projects = load_projects(conn)
    project = resolve_project(conn, request, projects)
    errors: list[str] = []
    stats: dict[str, Any] = {
        "case_total": 0,
        "case_passed": 0,
        "case_failed": 0,
        "endpoint_total": 0,
        "recipe_total": 0,
        "gap_total": 0,
        "pass_rate": "-",
    }
    recent_runs: list[Any] = []
    gaps: list[Any] = []
    if project is not None:
        case_total = safe_call(
            lambda: catalog_service.search_cases(conn, project.id, limit=1).total, 0, errors
        )
        case_passed = safe_call(
            lambda: catalog_service.search_cases(
                conn, project.id, status="passed", limit=1
            ).total,
            0,
            errors,
        )
        case_failed = safe_call(
            lambda: catalog_service.search_cases(
                conn, project.id, status="failed", limit=1
            ).total,
            0,
            errors,
        )
        endpoint_total = len(
            safe_call(lambda: apifox_service.search_endpoints(conn, project.id), [], errors)
        )
        recipe_total = len(
            safe_call(lambda: recipe_service.list_recipes(conn, project.id), [], errors)
        )
        recent_runs = safe_call(
            lambda: runner_service.list_runs(conn, project.id, limit=6), [], errors
        )
        all_gaps = safe_call(
            lambda: apifox_service.get_coverage_gaps(conn, project.id), [], errors
        )
        gaps = all_gaps[:8]
        stats.update(
            {
                "case_total": case_total,
                "case_passed": case_passed,
                "case_failed": case_failed,
                "endpoint_total": endpoint_total,
                "recipe_total": recipe_total,
                "gap_total": len(all_gaps),
                "pass_rate": (
                    f"{round(case_passed * 100 / case_total, 1)}%"
                    if case_total
                    else "-"
                ),
            }
        )
    return render_page(
        request,
        conn,
        "index.html",
        projects=projects,
        current_project=project,
        stats=stats,
        recent_runs=recent_runs,
        gaps=gaps,
        errors=errors,
        synced=request.query_params.get("synced", ""),
    )
