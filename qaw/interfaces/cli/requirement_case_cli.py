"""需求用例 CLI 子应用：generate/list/export/submit。

由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
``app.add_typer(requirement_case_app, name="requirement-case")`` 接线，
本模块不改 main.py。
``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。

生成是无状态的：每次调用都按挂载项目里
``.qaw/requirements/<slug>/index.md`` 的当前文档重新生成同一批用例；
submit 回传选中的 case id，服务端重新生成后过滤提交。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from qaw.core import VALIDATION_ERROR, QawError, requirement_case_service
from qaw.core.project_service import get_project
from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors

requirement_case_app = typer.Typer(help="需求文档生成可执行测试用例", no_args_is_help=True)


def _resolve_root(conn: Any, project_id: str) -> tuple[str, str]:
    project = get_project(conn, project_id)
    return project.root_path, project.id


@requirement_case_app.command("generate")
@_handle_errors
def requirement_case_generate(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug（.qaw/requirements/<slug>/index.md）")],
    json_output: JsonFlag = False,
) -> None:
    """按需求文档确定性生成用例（每规则至少 1 条正向，边界信号加 1 条边界）。"""
    with _db() as (_, conn):
        root_path, resolved_id = _resolve_root(conn, project_id)
        cases = requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)

    def human() -> None:
        typer.echo(f"需求 {slug}：共生成 {len(cases)} 条用例")
        for case in cases:
            kind = "正向" if case.kind == "positive" else "边界"
            typer.echo(f"{case.id}\t[{kind}]\t规则 {case.rule_no}\t{case.title}")

    _emit(cases, json_output, human)


@requirement_case_app.command("list")
@_handle_errors
def requirement_case_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    json_output: JsonFlag = False,
) -> None:
    """列出需求文档生成的用例（重新生成，与 generate 同一批）。"""
    with _db() as (_, conn):
        root_path, resolved_id = _resolve_root(conn, project_id)
        cases = requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)

    def human() -> None:
        if not cases:
            typer.echo("该需求暂无业务规则。")
            return
        for case in cases:
            kind = "正向" if case.kind == "positive" else "边界"
            typer.echo(f"{case.id}\t[{kind}]\t{case.title}")

    _emit(cases, json_output, human)


@requirement_case_app.command("export")
@_handle_errors
def requirement_case_export(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    fmt: Annotated[str, typer.Option("--fmt", help="导出格式：markdown / json / csv")] = "markdown",
    output: Annotated[str, typer.Option("--output", "-o", help="输出文件路径，默认打印到标准输出")] = "-",
    json_output: JsonFlag = False,
) -> None:
    """导出需求用例（纯读操作，不写仓库）。"""
    with _db() as (_, conn):
        root_path, resolved_id = _resolve_root(conn, project_id)
        filename, content = requirement_case_service.export_cases(
            root_path, slug, fmt, conn=conn, project_id=resolved_id
        )
    if output == "-":
        if json_output:
            typer.echo(json.dumps({"filename": filename, "content": content}, ensure_ascii=False))
        else:
            typer.echo(content)
        return
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if json_output:
        typer.echo(json.dumps({"filename": filename, "output": str(path)}, ensure_ascii=False))
    else:
        typer.echo(f"已导出: {path}（建议文件名 {filename}）")


@requirement_case_app.command("submit")
@_handle_errors
def requirement_case_submit(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    case_id: Annotated[
        list[str] | None,
        typer.Option("--case-id", help="要提交的用例 ID，可多次指定"),
    ] = None,
    all_cases: Annotated[bool, typer.Option("--all", help="提交全部生成的用例")] = False,
    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
    json_output: JsonFlag = False,
) -> None:
    """把选中的用例提交为 pytest_case 草案（editing 状态，幂等）。"""
    with _db() as (_, conn):
        root_path, resolved_id = _resolve_root(conn, project_id)
        wanted = list(case_id or [])
        if all_cases:
            wanted = [
                case.id
                for case in requirement_case_service.generate_cases(
                    root_path, slug, conn=conn, project_id=resolved_id
                )
            ]
        if not wanted:
            raise QawError(
                VALIDATION_ERROR,
                "请用 --case-id 指定至少 1 条用例，或用 --all 提交全部用例",
            )
        draft_ids = requirement_case_service.submit_cases_as_drafts(
            conn,
            resolved_id,
            root_path,
            slug,
            wanted,
            operator=operator,
        )

    def human() -> None:
        typer.echo(f"已提交 {len(draft_ids)} 条草案")
        for draft_id in draft_ids:
            typer.echo(draft_id)

    _emit(
        {"slug": slug, "draft_ids": draft_ids},
        json_output,
        human,
    )
