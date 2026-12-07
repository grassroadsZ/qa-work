"""套件 CLI 子应用：list/create/run/show/delete。

由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
``app.add_typer(suite_app, name="suite")`` 接线，本模块不改 main.py。
``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from qaw.core import VALIDATION_ERROR, QawError, suite_service
from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors

suite_app = typer.Typer(help="无代码编排套件", no_args_is_help=True)


def _load_steps_json(raw: str | None, steps_file: str | None) -> list[dict[str, Any]]:
    """读取 --steps JSON 字符串或 --steps-file 文件内容。"""
    if steps_file:
        path = Path(steps_file).expanduser()
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise QawError(VALIDATION_ERROR, f"步骤文件读取失败: {path}") from exc
    if not raw:
        raise QawError(VALIDATION_ERROR, "缺少套件步骤，请用 --steps 传入 JSON 数组或用 --steps-file 指定文件")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"步骤 JSON 解析失败: {exc}") from exc
    if not isinstance(payload, list):
        raise QawError(VALIDATION_ERROR, "套件步骤必须是 JSON 数组")
    return payload


@suite_app.command("list")
@_handle_errors
def suite_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    requirement_slug: Annotated[str, typer.Option("--requirement-slug", help="只列出归属该需求的套件")] = "",
    json_output: JsonFlag = False,
) -> None:
    """列出指定项目的套件。"""
    with _db() as (_, conn):
        suites = suite_service.list_suites(
            conn, project_id, requirement_slug=requirement_slug or None
        )

    def human() -> None:
        if not suites:
            typer.echo("暂无套件。")
            return
        for suite in suites:
            typer.echo(
                f"{suite.id}\t{suite.environment}\t{len(suite.steps)} 步\t"
                f"{suite.name}\t{suite.updated_at}"
                f"\t归属需求: {suite.requirement_slug or '未归属'}"
            )

    _emit(suites, json_output, human)


@suite_app.command("create")
@_handle_errors
def suite_create(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    name: Annotated[str, typer.Option("--name", "-n", help="套件名称")],
    environment: Annotated[str, typer.Option("--env", "-e", help="执行环境")],
    steps: Annotated[str | None, typer.Option("--steps", help="步骤 JSON 数组字符串")] = None,
    steps_file: Annotated[str | None, typer.Option("--steps-file", help="步骤 JSON 文件路径")] = None,
    description: Annotated[str, typer.Option("--description", "-d", help="套件描述")] = "",
    requirement_slug: Annotated[str, typer.Option("--requirement-slug", help="归属需求 slug（一个需求可有多个场景套件）")] = "",
    operator: Annotated[str, typer.Option("--operator", help="创建人")] = "local",
    json_output: JsonFlag = False,
) -> None:
    """创建套件（步骤经服务校验：recipe 须存在、target 非空）。"""
    payload = _load_steps_json(steps, steps_file)
    with _db() as (_, conn):
        suite = suite_service.create_suite(
            conn,
            project_id,
            name=name,
            description=description,
            environment=environment,
            steps=payload,
            created_by=operator,
            requirement_slug=requirement_slug,
        )

    def human() -> None:
        typer.echo(f"套件已创建: {suite.id}（{suite.name}，{len(suite.steps)} 步，环境 {suite.environment}）")

    _emit(suite, json_output, human)


@suite_app.command("show")
@_handle_errors
def suite_show(
    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
    json_output: JsonFlag = False,
) -> None:
    """查看套件详情与步骤。"""
    with _db() as (_, conn):
        suite = suite_service.get_suite(conn, suite_id)

    def human() -> None:
        typer.echo(f"套件 {suite.id}: {suite.name}（环境 {suite.environment}）")
        typer.echo(f"归属需求: {suite.requirement_slug or '未归属'}")
        if suite.description:
            typer.echo(f"描述: {suite.description}")
        for index, step in enumerate(suite.steps, start=1):
            ref = step.get("recipe_id") or step.get("target") or step.get("ref") or "-"
            typer.echo(f"{index}. [{step.get('kind', '-')}] {step.get('name', ref)} -> {ref}")

    _emit(suite, json_output, human)


@suite_app.command("run")
@_handle_errors
def suite_run(
    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
    timeout: Annotated[float, typer.Option("--timeout", help="每步等待终态的超时（秒）")] = 120.0,
    confirmed: Annotated[bool, typer.Option("--confirmed", help="确认执行危险 Recipe 步骤")] = False,
    drive: Annotated[bool, typer.Option("--drive/--no-drive", help="在 CLI 进程内驱动 Worker 执行队列（默认开启）")] = True,
    json_output: JsonFlag = False,
) -> None:
    """按序执行套件：每步等上一步到终态再入队下一步，失败步骤后停止。

    默认在 CLI 进程内驱动 Worker（``--no-drive`` 则只入队轮询，
    依赖外部已运行的 Worker）。
    """
    with _db() as (cfg, conn):
        worker = None
        drive_fn = None
        if drive:
            from qaw.core.worker import Worker

            worker = Worker(cfg.db_path, runs_dir=cfg.runs_dir)
            drive_fn = worker.run_once
        try:
            result = suite_service.run_suite(
                conn,
                suite_id,
                operator=operator,
                timeout_seconds=timeout,
                drive=drive_fn,
                confirmed=confirmed,
            )
        finally:
            if worker is not None:
                worker.close()

    def human() -> None:
        typer.echo(f"套件执行结果: {result.status}（{result.passed_steps}/{result.total_steps} 步通过）")
        for step in result.steps:
            typer.echo(
                f"{step.index + 1}. [{step.kind}] {step.name} -> {step.status}"
                + (f" run_id={step.run_id}" if step.run_id else "")
                + (f" 错误: {step.error}" if step.error else "")
            )
        if result.message:
            typer.echo(result.message)

    _emit(result, json_output, human)
    if result.status != "passed":
        raise typer.Exit(code=1)


@suite_app.command("delete")
@_handle_errors
def suite_delete(
    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
    json_output: JsonFlag = False,
) -> None:
    """删除套件（不删已产生的 runs 执行记录）。"""
    with _db() as (_, conn):
        suite_service.delete_suite(conn, suite_id)

    def human() -> None:
        typer.echo(f"套件 {suite_id} 已删除。")

    _emit({"suite_id": suite_id, "deleted": True}, json_output, human)
