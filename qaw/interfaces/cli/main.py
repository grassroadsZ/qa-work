"""QAWorkbench CLI 入口：项目、索引、接口、用例、Recipe、执行与报告。"""

from __future__ import annotations

import functools
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any, TypeVar, cast

import typer
from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import VALIDATION_ERROR, QawError
from qaw.core.apifox_service import get_coverage_gaps, import_openapi_file, search_endpoints
from qaw.core.catalog_service import get_case_detail, search_cases, sync_project_index
from qaw.core.defect_service import export_run_report_md
from qaw.core.project_service import list_projects, register_project
from qaw.core.recipe_service import list_recipes, sync_recipes
from qaw.core.runner_service import (
    cancel_run,
    enqueue_pytest_run,
    enqueue_recipe_run,
    get_run,
    list_runs,
)
from qaw.db import connect, init_db

app = typer.Typer(help="QAWorkbench 独立测试工程师工作台 CLI", no_args_is_help=True)
project_app = typer.Typer(help="挂载项目管理", no_args_is_help=True)
index_app = typer.Typer(help="用例与能力索引", no_args_is_help=True)
endpoint_app = typer.Typer(help="接口契约导入与查询", no_args_is_help=True)
case_app = typer.Typer(help="用例检索与详情", no_args_is_help=True)
recipe_app = typer.Typer(help="造数与工具脚本", no_args_is_help=True)
run_app = typer.Typer(help="执行队列与历史", no_args_is_help=True)
report_app = typer.Typer(help="测试报告导出", no_args_is_help=True)

app.add_typer(project_app, name="project")
app.add_typer(index_app, name="index")
app.add_typer(endpoint_app, name="endpoint")
app.add_typer(case_app, name="case")
app.add_typer(recipe_app, name="recipe")
app.add_typer(run_app, name="run")
app.add_typer(report_app, name="report")

JsonFlag = Annotated[bool, typer.Option("--json", help="以 JSON 格式输出")]

F = TypeVar("F", bound=Callable[..., Any])


@contextmanager
def _db() -> Iterator[tuple[WorkbenchConfig, Any]]:
    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        yield cfg, conn
    finally:
        conn.close()


def _jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value


def _emit(value: Any, as_json: bool, human: Callable[[], None]) -> None:
    if as_json:
        typer.echo(json.dumps(_jsonable(value), ensure_ascii=False, indent=2))
    else:
        human()


def _handle_errors(func: F) -> F:
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except QawError as exc:
            payload = {"ok": False, "error": exc.to_dict()}
            if kwargs.get("json_output"):
                typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                typer.secho(f"[{exc.code}] {exc.message}", err=True, fg=typer.colors.RED)
                if exc.details:
                    typer.echo(json.dumps(exc.details, ensure_ascii=False, indent=2), err=True)
            raise typer.Exit(code=1) from exc
        except NotImplementedError as exc:
            if kwargs.get("json_output"):
                payload = {
                    "ok": False,
                    "error": {"code": "NOT_IMPLEMENTED", "message": str(exc), "details": {}},
                }
                typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                typer.secho(
                    f"[NOT_IMPLEMENTED] 该功能尚未实现：{exc}", err=True, fg=typer.colors.RED
                )
            raise typer.Exit(code=1) from exc

    return cast(F, wrapper)


@app.command("init")
def init_workbench() -> None:
    """初始化本地工作台数据目录与 SQLite 数据库。"""
    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
    finally:
        conn.close()
    typer.echo(f"QAWorkbench 已初始化: {cfg.db_path}")


@app.command("web")
def web_console(
    host: Annotated[str | None, typer.Option("--host", help="监听地址")] = None,
    port: Annotated[int | None, typer.Option("--port", help="监听端口")] = None,
) -> None:
    """启动 Web 控制台（默认读取 QAW_HOST / QAW_PORT）。"""
    import uvicorn

    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    uvicorn.run(
        "qaw.interfaces.web.app:app",
        host=host or cfg.host,
        port=port or cfg.port,
        reload=False,
    )


@app.command("worker")
def run_worker(
    once: Annotated[bool, typer.Option("--once", help="只执行一个任务后退出")] = False,
    poll_interval: Annotated[float, typer.Option("--poll", help="空队列轮询间隔（秒）")] = 0.5,
) -> None:
    """启动执行队列 Worker（Web 控制台已内置，CLI/MCP 独立使用时需要）。"""
    from qaw.core.worker import Worker

    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
    finally:
        conn.close()
    worker = Worker(cfg.db_path, poll_interval=poll_interval, runs_dir=cfg.runs_dir)
    try:
        if once:
            handled = worker.run_once()
            typer.echo("已执行 1 个任务。" if handled else "当前没有可执行任务。")
        else:
            typer.echo(f"Worker 已启动: {cfg.db_path}（Ctrl+C 停止）")
            worker.run_forever()
    finally:
        worker.close()


@project_app.command("add")
@_handle_errors
def project_add(
    root_path: Annotated[str, typer.Argument(help="项目根目录（需包含 .qaw/project.yaml）")],
    adapter: Annotated[str | None, typer.Option("--adapter", help="适配器类型覆盖")] = None,
    json_output: JsonFlag = False,
) -> None:
    """挂载或刷新一个项目。"""
    with _db() as (_, conn):
        project = register_project(conn, root_path, adapter)

    def human() -> None:
        typer.echo(f"已挂载项目: {project.name} ({project.id})")
        typer.echo(f"根目录: {project.root_path}")
        typer.echo(f"适配器: {project.adapter_type}")

    _emit(project, json_output, human)


@project_app.command("list")
@_handle_errors
def project_list(json_output: JsonFlag = False) -> None:
    """列出全部已挂载项目。"""
    with _db() as (_, conn):
        projects = list_projects(conn)

    def human() -> None:
        if not projects:
            typer.echo("暂无挂载项目，执行 qaw project add <路径> 添加。")
            return
        for project in projects:
            typer.echo(
                f"{project.id}\t{project.name}\t{project.adapter_type}\t{project.root_path}"
            )

    _emit(projects, json_output, human)


@index_app.command("sync")
@_handle_errors
def index_sync(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    full: Annotated[bool, typer.Option("--full", help="执行全量扫描而非增量")] = False,
    json_output: JsonFlag = False,
) -> None:
    """触发用例与能力目录 AST 扫描。"""
    with _db() as (_, conn):
        result = sync_project_index(conn, project_id, full=full)

    def human() -> None:
        typer.echo(
            f"索引同步完成: 扫描 {result.scanned_files} 个文件，"
            f"用例 +{result.upserted_cases}/-{result.removed_cases}，"
            f"能力 {result.upserted_capabilities}，耗时 {result.duration_ms}ms"
        )

    _emit(result, json_output, human)


@endpoint_app.command("import")
@_handle_errors
def endpoint_import(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    file_path: Annotated[str, typer.Argument(help="OpenAPI / Apifox JSON 或 YAML 文件")],
    version: Annotated[str, typer.Option("--version", "-v", help="版本标签")],
    json_output: JsonFlag = False,
) -> None:
    """导入接口文档快照并计算版本 Diff。"""
    with _db() as (_, conn):
        result = import_openapi_file(conn, project_id, file_path, version)

    def human() -> None:
        typer.echo(
            f"导入完成: 快照 {result.snapshot_id}，版本 {result.version_label}，"
            f"接口 {result.endpoint_count}"
        )
        typer.echo(
            f"新增 {len(result.added)}，修改 {len(result.modified)}，删除 {len(result.removed)}"
        )

    _emit(result, json_output, human)


@endpoint_app.command("list")
@_handle_errors
def endpoint_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    q: Annotated[str, typer.Option("--q", help="路径/摘要关键词")] = "",
    folder: Annotated[str, typer.Option("--folder", help="目录过滤")] = "",
    change_status: Annotated[
        str, typer.Option("--change-status", help="added/modified/unchanged/removed")
    ] = "",
    json_output: JsonFlag = False,
) -> None:
    """查询最新快照下的接口列表。"""
    with _db() as (_, conn):
        endpoints = search_endpoints(
            conn,
            project_id,
            q=q,
            folder=folder,
            change_status=change_status,
        )

    def human() -> None:
        if not endpoints:
            typer.echo("没有符合条件的接口。")
            return
        for endpoint in endpoints:
            typer.echo(
                f"{endpoint.method}\t{endpoint.path}\t{endpoint.change_status}\t{endpoint.summary}"
            )

    _emit(endpoints, json_output, human)


@endpoint_app.command("gaps")
@_handle_errors
def endpoint_gaps(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    snapshot_id: Annotated[
        str | None, typer.Option("--snapshot-id", help="指定快照，默认最新快照")
    ] = None,
    json_output: JsonFlag = False,
) -> None:
    """列出新增或变更且无关联用例的接口覆盖缺口。"""
    with _db() as (_, conn):
        gaps = get_coverage_gaps(conn, project_id, snapshot_id)

    def human() -> None:
        if not gaps:
            typer.echo("暂无覆盖缺口。")
            return
        for gap in gaps:
            typer.echo(f"{gap.method}\t{gap.path}\t{gap.change_status}")

    _emit(gaps, json_output, human)


@case_app.command("search")
@_handle_errors
def case_search(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    q: Annotated[str, typer.Option("--q", help="关键词")] = "",
    module: Annotated[str, typer.Option("--module", help="模块路径")] = "",
    marker: Annotated[str, typer.Option("--marker", help="marker")] = "",
    status: Annotated[str, typer.Option("--status", help="passed/failed/skipped/unrun")] = "",
    limit: Annotated[int, typer.Option("--limit", help="返回条数")] = 50,
    offset: Annotated[int, typer.Option("--offset", help="偏移量")] = 0,
    json_output: JsonFlag = False,
) -> None:
    """检索用例语义卡片。"""
    with _db() as (_, conn):
        page = search_cases(
            conn,
            project_id,
            q=q,
            module=module,
            marker=marker,
            status=status,
            limit=limit,
            offset=offset,
        )

    def human() -> None:
        typer.echo(f"共 {page.total} 条，当前显示 {len(page.items)} 条")
        for case in page.items:
            typer.echo(f"{case.id}\t{case.last_status}\t{case.title}\t{case.file_path}:{case.line_no}")

    _emit(page, json_output, human)


@case_app.command("show")
@_handle_errors
def case_show(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    case_id: Annotated[str, typer.Argument(help="用例 ID")],
    json_output: JsonFlag = False,
) -> None:
    """查看单条用例的语义卡片与源码片段。"""
    with _db() as (_, conn):
        case = get_case_detail(conn, project_id, case_id)

    def human() -> None:
        typer.echo(f"标题: {case.title}")
        typer.echo(f"位置: {case.file_path}:{case.line_no}")
        typer.echo(f"状态: {case.last_status}")
        typer.echo(f"预期: {case.expected or '-'}")
        typer.echo(f"Markers: {', '.join(case.markers) or '-'}")
        typer.echo("\n--- 源码片段 ---")
        typer.echo(case.source_snippet or "源码不可用")

    _emit(case, json_output, human)


@recipe_app.command("list")
@_handle_errors
def recipe_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    category: Annotated[str, typer.Option("--category", help="seed/cleanup/probe/flow")] = "",
    json_output: JsonFlag = False,
) -> None:
    """列出可用 Recipe。"""
    with _db() as (_, conn):
        recipes = list_recipes(conn, project_id, category=category)

    def human() -> None:
        if not recipes:
            typer.echo("暂无可用 Recipe。")
            return
        for recipe in recipes:
            typer.echo(
                f"{recipe.id}\t{recipe.category}\t{recipe.name}\t"
                f"envs={','.join(recipe.allowed_envs) or '-'}\tparams={len(recipe.params)}"
            )

    _emit(recipes, json_output, human)


@recipe_app.command("sync")
@_handle_errors
def recipe_sync(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    json_output: JsonFlag = False,
) -> None:
    """扫描并同步项目 .qaw/recipes 下的 Recipe 注册表。"""
    with _db() as (_, conn):
        count = sync_recipes(conn, project_id)
    _emit(
        {"project_id": project_id, "synced": count},
        json_output,
        lambda: typer.echo(f"Recipe 同步完成：共注册 {count} 个。"),
    )


def _parse_params(raw_params: list[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for raw in raw_params:
        if "=" not in raw:
            raise QawError(
                VALIDATION_ERROR,
                f"参数格式错误: {raw}，应为 key=value",
                {"param": raw},
            )
        key, raw_value = raw.split("=", 1)
        key = key.strip()
        if not key:
            raise QawError(VALIDATION_ERROR, f"参数 key 不能为空: {raw}")
        try:
            values[key] = json.loads(raw_value)
        except json.JSONDecodeError:
            values[key] = raw_value
    return values


@recipe_app.command("run")
@_handle_errors
def recipe_run(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    recipe_id: Annotated[str, typer.Argument(help="Recipe ID")],
    env: Annotated[str, typer.Option("--env", help="执行环境")],
    param: Annotated[
        list[str] | None,
        typer.Option("--param", "-p", help="参数 key=value，可多次指定；值支持 JSON"),
    ] = None,
    confirmed: Annotated[bool, typer.Option("--confirmed", help="确认执行危险 Recipe")] = False,
    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
    json_output: JsonFlag = False,
) -> None:
    """入队执行一个 Recipe。"""
    params = _parse_params(param or [])
    with _db() as (_, conn):
        run = enqueue_recipe_run(
            conn,
            project_id,
            recipe_id=recipe_id,
            env=env,
            params=params,
            operator=operator,
            confirmed=confirmed,
        )

    def human() -> None:
        typer.echo(f"已入队: run_id={run.id} 状态={run.status} Recipe={recipe_id}")
        typer.echo(f"查看详情: qaw run show {run.id}")

    _emit(run, json_output, human)


@run_app.command("pytest")
@_handle_errors
def pytest_run(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    env: Annotated[str, typer.Option("--env", help="执行环境")],
    target: Annotated[
        list[str],
        typer.Option("--target", "-t", help="用例 nodeid、文件或目录，可多次指定"),
    ],
    markers: Annotated[str, typer.Option("--markers", "-m", help="pytest marker 表达式")] = "",
    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
    json_output: JsonFlag = False,
) -> None:
    """将一个 pytest 执行任务加入队列。"""
    with _db() as (_, conn):
        run = enqueue_pytest_run(
            conn,
            project_id,
            env=env,
            targets=target,
            markers=markers,
            operator=operator,
        )

    def human() -> None:
        typer.echo(f"已入队: run_id={run.id} 状态={run.status} 环境={env}")
        typer.echo(f"查看详情: qaw run show {run.id}")

    _emit(run, json_output, human)


@run_app.command("list")
@_handle_errors
def run_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    limit: Annotated[int, typer.Option("--limit", help="返回条数")] = 30,
    json_output: JsonFlag = False,
) -> None:
    """查看执行队列与历史。"""
    with _db() as (_, conn):
        runs = list_runs(conn, project_id, limit=limit)

    def human() -> None:
        if not runs:
            typer.echo("暂无执行记录。")
            return
        for run in runs:
            typer.echo(
                f"{run.id}\t{run.status}\t{run.run_type}\t{run.environment}\t"
                f"{run.created_at}\t{run.target_ref}"
            )

    _emit(runs, json_output, human)


@run_app.command("show")
@_handle_errors
def run_show(
    run_id: Annotated[str, typer.Argument(help="执行 ID")],
    json_output: JsonFlag = False,
) -> None:
    """查看执行详情、断言与 HTTP 轨迹。"""
    with _db() as (_, conn):
        run = get_run(conn, run_id)

    def human() -> None:
        typer.echo(f"执行 {run.id}: {run.status} ({run.run_type}, env={run.environment})")
        typer.echo(
            f"汇总: 总数 {run.summary.total} 通过 {run.summary.passed} "
            f"失败 {run.summary.failed} 跳过 {run.summary.skipped} 错误 {run.summary.error}"
        )
        if run.command_text:
            typer.echo(f"命令: {run.command_text}")
        for case in run.case_results:
            typer.echo(f"- [{case.outcome}] {case.nodeid} ({case.duration_ms}ms)")
            if case.error_summary:
                typer.echo(f"  {case.error_summary.splitlines()[0][:300]}")

    _emit(run, json_output, human)


@run_app.command("cancel")
@_handle_errors
def run_cancel(
    run_id: Annotated[str, typer.Argument(help="执行 ID")],
    json_output: JsonFlag = False,
) -> None:
    """取消排队中或运行中的任务。"""
    with _db() as (_, conn):
        run = cancel_run(conn, run_id)

    def human() -> None:
        typer.echo(f"任务 {run.id} 已取消。")

    _emit(run, json_output, human)


@report_app.command("export")
@_handle_errors
def report_export(
    run_id: Annotated[str, typer.Argument(help="执行 ID")],
    output: Annotated[
        str, typer.Option("--output", "-o", help="输出文件路径，默认打印到标准输出")
    ] = "-",
    json_output: JsonFlag = False,
) -> None:
    """导出 Markdown 测试报告。"""
    with _db() as (_, conn):
        markdown = export_run_report_md(conn, run_id)
    if output == "-":
        if json_output:
            typer.echo(
                json.dumps(
                    {"run_id": run_id, "markdown": markdown},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            typer.echo(markdown)
        return
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    if json_output:
        typer.echo(json.dumps({"run_id": run_id, "output": str(path)}, ensure_ascii=False))
    else:
        typer.echo(f"报告已导出: {path}")


if __name__ == "__main__":
    app()
