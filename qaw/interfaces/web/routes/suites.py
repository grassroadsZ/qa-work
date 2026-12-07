"""无代码编排套件页面：套件列表、新建/编辑、详情、一键执行与结果展示。

薄调用层：全部业务逻辑在 qaw/core/suite_service.py，路由只做表单解析
与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
执行结果不另建表持久化：执行后重定向到详情页并把各步 run_id
以 ``?run_ids=`` 查询串带回，详情页据此加载 runs 记录展示。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import (
    VALIDATION_ERROR,
    QawError,
    requirement_service,
    runner_service,
    suite_service,
)
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/suites", tags=["suites"])


def _require_project(conn: sqlite3.Connection, request: Request):
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


def _parse_steps_json(raw: str) -> list:
    raw = (raw or "").strip()
    if not raw:
        raise QawError(VALIDATION_ERROR, "套件步骤不能为空，请粘贴步骤 JSON 数组")
    try:
        steps = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"步骤 JSON 解析失败: {exc}") from exc
    if not isinstance(steps, list):
        raise QawError(VALIDATION_ERROR, "套件步骤必须是 JSON 数组")
    return steps


@router.get("", response_class=HTMLResponse)
def suites_page(request: Request, conn: DbConn) -> HTMLResponse:
    project = resolve_project(conn, request)
    requirement_slug = (request.query_params.get("requirement_slug") or "").strip()
    suites = (
        suite_service.list_suites(conn, project.id, requirement_slug=requirement_slug or None)
        if project
        else []
    )
    envs = list(project.config.environments.keys()) if project else []
    requirements = []
    if project:
        try:
            requirements = requirement_service.list_requirements(Path(project.root_path))
        except QawError:
            requirements = []
    return render_page(
        request,
        conn,
        "suites.html",
        current_project=project,
        suites=suites,
        envs=envs,
        requirements=requirements,
        requirement_filter=requirement_slug,
    )


@router.post("")
async def create_suite_route(request: Request, conn: DbConn) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    suite = suite_service.create_suite(
        conn,
        project.id,
        name=str(form.get("name") or ""),
        description=str(form.get("description") or ""),
        environment=str(form.get("environment") or "").strip(),
        steps=_parse_steps_json(str(form.get("steps_json") or "")),
        created_by=current_operator(request),
        requirement_slug=str(form.get("requirement_slug") or "").strip(),
    )
    return RedirectResponse(f"/suites/{suite.id}", status_code=303)


@router.post("/new")
async def create_suite_from_cases(request: Request, conn: DbConn) -> RedirectResponse:
    """从 /cases 页多选创建套件：选中的 nodeid 各为一个 pytest 步骤。"""
    project = _require_project(conn, request)
    form = await request.form()
    targets = [value.strip() for value in form.getlist("targets") if str(value).strip()]
    if not targets:
        raise QawError(VALIDATION_ERROR, "请先在用例列表中勾选至少 1 条用例，再存为套件")
    envs = list(project.config.environments.keys())
    environment = str(form.get("environment") or "").strip() or (envs[0] if envs else "")
    name = str(form.get("suite_name") or "").strip() or f"用例套件（{len(targets)} 条）"
    steps = [{"kind": "pytest", "target": target} for target in targets]
    suite = suite_service.create_suite(
        conn,
        project.id,
        name=name,
        description=f"从用例语义树勾选创建，共 {len(targets)} 条用例",
        environment=environment,
        steps=steps,
        created_by=current_operator(request),
        requirement_slug=str(form.get("requirement_slug") or "").strip(),
    )
    return RedirectResponse(f"/suites/{suite.id}", status_code=303)


@router.get("/{suite_id}", response_class=HTMLResponse)
def suite_detail_page(
    request: Request,
    suite_id: str,
    conn: DbConn,
    run_ids: str = "",
) -> HTMLResponse:
    suite = suite_service.get_suite(conn, suite_id)
    project = resolve_project(conn, request)
    envs = list(project.config.environments.keys()) if project else []
    run_results = []
    for run_id in [part.strip() for part in run_ids.split(",") if part.strip()]:
        try:
            run_results.append(runner_service.get_run(conn, run_id))
        except QawError:
            continue
    return render_page(
        request,
        conn,
        "suite_detail.html",
        current_project=project,
        suite=suite,
        envs=envs,
        steps_json=json.dumps(suite.steps, ensure_ascii=False, indent=2),
        run_results=run_results,
    )


@router.post("/{suite_id}/edit")
async def edit_suite_route(
    request: Request,
    suite_id: str,
    conn: DbConn,
) -> RedirectResponse:
    form = await request.form()
    suite_service.update_suite(
        conn,
        suite_id,
        name=str(form.get("name") or ""),
        description=str(form.get("description") or ""),
        environment=str(form.get("environment") or "").strip(),
        steps=_parse_steps_json(str(form.get("steps_json") or "")),
        requirement_slug=(
            str(form.get("requirement_slug") or "").strip()
            if "requirement_slug" in form
            else None
        ),
    )
    return RedirectResponse(f"/suites/{suite_id}", status_code=303)


@router.post("/{suite_id}/run")
async def run_suite_route(
    request: Request,
    suite_id: str,
    conn: DbConn,
) -> RedirectResponse:
    form = await request.form()
    confirmed = str(form.get("confirmed", "")).lower() in {"1", "true", "on"}
    # 同步按序执行：每步等上一步到终态再入队下一步，由 Web 后台 Worker
    # 执行任务；执行完重定向到详情页并带回各步 run_id 展示结果。
    result = suite_service.run_suite(
        conn,
        suite_id,
        operator=current_operator(request),
        confirmed=confirmed,
    )
    run_ids = ",".join(step.run_id for step in result.steps if step.run_id)
    suffix = f"?run_ids={run_ids}" if run_ids else ""
    return RedirectResponse(f"/suites/{suite_id}{suffix}", status_code=303)


@router.post("/{suite_id}/delete")
def delete_suite_route(suite_id: str, conn: DbConn) -> RedirectResponse:
    suite_service.delete_suite(conn, suite_id)
    return RedirectResponse("/suites", status_code=303)
