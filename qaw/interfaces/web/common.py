"""Web 层共享工具：模板环境、连接依赖、项目上下文与统一错误渲染。"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.responses import Response

from qaw.core import ENV_FORBIDDEN, LOCK_BUSY, NOT_FOUND, QawError, project_service
from qaw.db import connect
from qaw.models import ProjectOut

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _format_time(value: Any) -> str:
    if not value:
        return "-"
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    return parsed.astimezone().strftime("%m-%d %H:%M:%S")


def _pretty_json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, indent=2, default=str)
    except (TypeError, ValueError):
        return str(value)


templates.env.filters["localtime"] = _format_time
templates.env.filters["pretty_json"] = _pretty_json


def db_connection(request: Request) -> Iterator[sqlite3.Connection]:
    """每个请求独立打开 SQLite 连接，请求结束后关闭。"""
    conn = connect(request.app.state.config.db_path)
    try:
        yield conn
    finally:
        conn.close()


DbConn = Annotated[sqlite3.Connection, Depends(db_connection)]


def current_operator(request: Request) -> str:
    return (request.cookies.get("qaw_operator") or "").strip() or "local"


def load_projects(conn: sqlite3.Connection) -> list[ProjectOut]:
    try:
        return project_service.list_projects(conn)
    except (QawError, NotImplementedError) as exc:
        logger.warning("读取项目列表失败: %s", exc)
        return []


def resolve_project(
    conn: sqlite3.Connection,
    request: Request,
    projects: list[ProjectOut] | None = None,
) -> ProjectOut | None:
    items = projects if projects is not None else load_projects(conn)
    cookie = (request.cookies.get("qaw_project") or "").strip()
    if cookie:
        for project in items:
            if project.id == cookie:
                return project
        try:
            return project_service.get_project(conn, cookie)
        except QawError:
            pass
    return items[0] if items else None


def build_context(
    request: Request,
    conn: sqlite3.Connection,
    *,
    projects: list[ProjectOut] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    items = projects if projects is not None else load_projects(conn)
    project = resolve_project(conn, request, items)
    context: dict[str, Any] = {
        "request": request,
        "projects": items,
        "current_project": project,
        "operator": current_operator(request),
    }
    context.update(extra)
    return context


def render_page(
    request: Request,
    conn: sqlite3.Connection,
    template_name: str,
    *,
    status_code: int = 200,
    **context: Any,
) -> HTMLResponse:
    payload = build_context(request, conn, **context)
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=payload,
        status_code=status_code,
    )


def render_partial(
    request: Request,
    template_name: str,
    *,
    status_code: int = 200,
    **context: Any,
) -> HTMLResponse:
    payload: dict[str, Any] = {"request": request, "operator": current_operator(request)}
    payload.update(context)
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=payload,
        status_code=status_code,
    )


def is_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request", "").lower() == "true"


def wants_json(request: Request) -> bool:
    if request.url.path.startswith("/api/"):
        return True
    accept = request.headers.get("accept", "")
    return "application/json" in accept and "text/html" not in accept


def error_status_code(error: QawError) -> int:
    return {
        NOT_FOUND: 404,
        ENV_FORBIDDEN: 403,
        LOCK_BUSY: 409,
    }.get(error.code, 400)


def render_error(request: Request, error: QawError) -> Response:
    status_code = error_status_code(error)
    if wants_json(request):
        return JSONResponse(
            status_code=status_code,
            content={"ok": False, "error": error.to_dict()},
        )
    if is_htmx(request):
        return render_partial(request, "partials/_error.html", error=error)
    context: dict[str, Any] = {
        "request": request,
        "projects": [],
        "current_project": None,
        "operator": current_operator(request),
        "error": error,
    }
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context=context,
        status_code=status_code,
    )


def safe_call(
    func: Any,
    default: Any,
    errors: list[str] | None = None,
) -> Any:
    """页面局部数据加载失败时降级为空数据，并收集中文错误提示。"""
    try:
        return func()
    except QawError as exc:
        if errors is not None:
            errors.append(exc.message)
        logger.warning("页面数据加载失败: %s", exc.message)
        return default
    except NotImplementedError as exc:
        if errors is not None:
            errors.append(f"功能尚未实现: {exc}")
        logger.warning("页面数据加载失败（服务未实现）: %s", exc)
        return default
