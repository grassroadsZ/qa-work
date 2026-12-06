"""执行台页面：队列、历史、详情、SSE 日志、取消与报告下载。"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse

from qaw.core import VALIDATION_ERROR, QawError, defect_service, project_service, runner_service
from qaw.db import connect
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    is_htmx,
    render_page,
    render_partial,
    resolve_project,
)

router = APIRouter(prefix="/runs", tags=["runs"])

ACTIVE_STATUSES = {"queued", "running"}
TERMINAL_STATUSES = {"passed", "failed", "cancelled", "error"}


def _split_targets(raw: str) -> list[str]:
    parts: list[str] = []
    for line in raw.replace(",", "\n").splitlines():
        value = line.strip()
        if value:
            parts.append(value)
    return parts


@router.get("", response_class=HTMLResponse)
def runs_page(
    request: Request,
    conn: DbConn,
    targets: Annotated[list[str] | None, Query()] = None,
    new: int = 0,
) -> HTMLResponse:
    project = resolve_project(conn, request)
    runs = runner_service.list_runs(conn, project.id, limit=50) if project else []
    envs = list(project.config.environments.keys()) if project else []
    target_list = targets or []
    filters = {"targets": target_list, "new": new}
    if is_htmx(request):
        return render_partial(
            request,
            "partials/_run_list.html",
            runs=runs,
        )
    return render_page(
        request,
        conn,
        "runs.html",
        current_project=project,
        runs=runs,
        envs=envs,
        filters=filters,
        active_count=sum(1 for run in runs if run.status in ACTIVE_STATUSES),
    )


@router.post("")
async def enqueue_run(
    request: Request,
    conn: DbConn,
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    form = await request.form()
    env = str(form.get("env") or "").strip()
    targets = _split_targets(str(form.get("targets") or ""))
    markers = str(form.get("markers") or "").strip()
    run = runner_service.enqueue_pytest_run(
        conn,
        project.id,
        env=env,
        targets=targets,
        markers=markers,
        operator=current_operator(request),
    )
    return RedirectResponse(f"/runs/{run.id}", status_code=303)


@router.get("/{run_id}", response_class=HTMLResponse)
def run_detail(
    request: Request,
    run_id: str,
    conn: DbConn,
) -> HTMLResponse:
    run = runner_service.get_run(conn, run_id)
    project = project_service.get_project(conn, run.project_id)
    return render_page(
        request,
        conn,
        "run_detail.html",
        current_project=project,
        run=run,
        is_active=run.status in ACTIVE_STATUSES,
    )


@router.post("/{run_id}/cancel")
def cancel_run_action(
    run_id: str,
    conn: DbConn,
) -> RedirectResponse:
    runner_service.cancel_run(conn, run_id)
    return RedirectResponse(f"/runs/{run_id}", status_code=303)


def _log_path(request: Request, run_id: str, run_log_path: str | None) -> Path:
    if run_log_path:
        return Path(run_log_path)
    return request.app.state.config.runs_dir / f"{run_id}.log"


@router.get("/{run_id}/events")
async def run_events(request: Request, run_id: str) -> StreamingResponse:
    async def stream() -> Any:
        yield ": connected\n\n"
        offset = 0
        last_heartbeat = time.monotonic()
        while True:
            if await request.is_disconnected():
                break
            conn = connect(request.app.state.config.db_path)
            try:
                run = runner_service.get_run(conn, run_id)
            except QawError as exc:
                yield f"event: error\ndata: {exc.message}\n\n"
                break
            finally:
                conn.close()
            path = _log_path(request, run_id, run.log_path)
            if path.is_file():
                try:
                    with path.open("rb") as handle:
                        handle.seek(offset)
                        chunk = handle.read()
                        offset = handle.tell()
                except OSError:
                    chunk = b""
                if chunk:
                    text = chunk.decode("utf-8", errors="replace")
                    for line in text.splitlines():
                        yield f"data: {line}\n\n"
            if run.status in TERMINAL_STATUSES:
                yield f"event: done\ndata: {run.status}\n\n"
                break
            if time.monotonic() - last_heartbeat >= 15:
                yield ": keep-alive\n\n"
                last_heartbeat = time.monotonic()
            await asyncio.sleep(0.5)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/{run_id}/report.md")
def download_report(
    run_id: str,
    conn: DbConn,
) -> Response:
    markdown = defect_service.export_run_report_md(conn, run_id)
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="qaw-report-{run_id}.md"'},
    )
