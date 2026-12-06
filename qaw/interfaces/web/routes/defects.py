"""缺陷归因页面：缺陷列表、详情、回归重跑与 Bug 草稿生成。

薄调用层：归因分类、证据组装、报告导出在 qaw/core/defect_service.py，
回归重跑只通过 runner_service.enqueue_pytest_run 入队，路由内不写 SQL、
不跑子进程、不直接写目标仓库。
"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import VALIDATION_ERROR, QawError, defect_service, project_service, runner_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/defects", tags=["defects"])

_CATEGORY_LABELS = {
    "bug": "真实缺陷",
    "env_block": "环境阻塞",
    "flaky": "不稳定用例",
    "spec_gap": "需求缺口",
}

_STATUS_LABELS = {
    "open": "待处理",
    "confirmed": "已确认",
    "fixed": "已修复",
    "closed": "已关闭",
}


def _require_project(conn: sqlite3.Connection, request: Request):
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


@router.get("", response_class=HTMLResponse)
def defects_page(
    request: Request,
    conn: DbConn,
    category: str = "",
    status: str = "",
) -> HTMLResponse:
    project = resolve_project(conn, request)
    defects = (
        defect_service.list_defects(conn, project.id, category=category, status=status)
        if project
        else []
    )
    return render_page(
        request,
        conn,
        "defects.html",
        current_project=project,
        defects=defects,
        category=category,
        status=status,
        category_labels=_CATEGORY_LABELS,
        status_labels=_STATUS_LABELS,
    )


@router.post("/from-run")
async def create_defect_from_run_route(
    request: Request,
    conn: DbConn,
) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    run_id = str(form.get("run_id") or "").strip()
    nodeid = str(form.get("nodeid") or "").strip()
    title = str(form.get("title") or "").strip()
    if not run_id:
        raise QawError(VALIDATION_ERROR, "请填写执行记录 ID（run_id），才能生成 Bug 草稿")
    if not nodeid:
        raise QawError(VALIDATION_ERROR, "请填写失败用例 nodeid，才能生成 Bug 草稿")
    defect = defect_service.create_defect_from_run(
        conn,
        project.id,
        run_id=run_id,
        nodeid=nodeid,
        title=title,
        operator=current_operator(request),
    )
    return RedirectResponse(f"/defects/{defect.id}", status_code=303)


@router.get("/{defect_id}", response_class=HTMLResponse)
def defect_detail_page(
    request: Request,
    defect_id: str,
    conn: DbConn,
) -> HTMLResponse:
    defect = defect_service.get_defect(conn, defect_id)
    project = project_service.get_project(conn, defect.project_id)
    envs = list(project.config.environments.keys())
    return render_page(
        request,
        conn,
        "defect_detail.html",
        current_project=project,
        defect=defect,
        envs=envs,
        category_labels=_CATEGORY_LABELS,
        status_labels=_STATUS_LABELS,
    )


@router.post("/{defect_id}/rerun")
async def rerun_regression_route(
    request: Request,
    defect_id: str,
    conn: DbConn,
) -> RedirectResponse:
    defect = defect_service.get_defect(conn, defect_id)
    if not defect.regression_list:
        raise QawError(VALIDATION_ERROR, "该缺陷暂无回归清单，无法重跑")
    project = project_service.get_project(conn, defect.project_id)
    form = await request.form()
    env = str(form.get("env") or "").strip()
    if not env:
        envs = list(project.config.environments.keys())
        if not envs:
            raise QawError(VALIDATION_ERROR, "项目未声明任何执行环境，无法重跑回归清单")
        env = envs[0]
    run = runner_service.enqueue_pytest_run(
        conn,
        defect.project_id,
        env=env,
        targets=list(defect.regression_list),
        operator=current_operator(request),
    )
    return RedirectResponse(f"/runs/{run.id}", status_code=303)
