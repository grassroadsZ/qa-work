"""业务需求 CLI 子应用：list/create/get/update/status/import。

需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
文档（文件式服务），list/create/get/update/status 均读写文档；
import 把文档导入数据库做快照（幂等 upsert，返回计数）。

由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
``app.add_typer(requirement_app, name="requirement")`` 接线，本模块不改
main.py。``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄
main.py 的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from qaw.core import VALIDATION_ERROR, QawError, requirement_service, traceability_service
from qaw.core.project_service import get_project
from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors

requirement_app = typer.Typer(help="业务需求文档（.qaw/requirements 下的 Markdown）", no_args_is_help=True)


def _project_root(conn: Any, project_id: str) -> Path:
    return Path(get_project(conn, project_id).root_path)


def _load_rules_json(raw: str | None, rules_file: str | None) -> list[dict[str, Any]] | None:
    """读取 --rules JSON 字符串或 --rules-file 文件内容；都不传返回 None。"""
    if rules_file:
        path = Path(rules_file).expanduser()
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise QawError(VALIDATION_ERROR, f"规则文件读取失败: {path}") from exc
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"规则 JSON 解析失败: {exc}") from exc
    if not isinstance(payload, list):
        raise QawError(VALIDATION_ERROR, "业务规则必须是 JSON 数组")
    return payload


@requirement_app.command("list")
@_handle_errors
def requirement_list(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    status: Annotated[str, typer.Option("--status", help="按状态过滤：draft/reviewing/approved/deprecated")] = "",
    json_output: JsonFlag = False,
) -> None:
    """列出指定项目下的需求文档。"""
    with _db() as (_, conn):
        docs = requirement_service.list_requirements(_project_root(conn, project_id))
    if status:
        docs = [doc for doc in docs if doc.status == status]

    def human() -> None:
        if not docs:
            typer.echo("暂无需求文档。")
            return
        for doc in docs:
            typer.echo(
                f"{doc.slug}\t{doc.status}\tv{doc.version}\t{len(doc.rules)} 条规则\t{doc.title}"
            )

    _emit(docs, json_output, human)


@requirement_app.command("create")
@_handle_errors
def requirement_create(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    title: Annotated[str, typer.Option("--title", "-t", help="需求标题")],
    background: Annotated[str, typer.Option("--background", help="背景")] = "",
    goal: Annotated[str, typer.Option("--goal", help="业务目标")] = "",
    scope: Annotated[str, typer.Option("--scope", help="适用范围")] = "",
    rules: Annotated[str | None, typer.Option("--rules", help="业务规则 JSON 数组字符串")] = None,
    rules_file: Annotated[str | None, typer.Option("--rules-file", help="业务规则 JSON 文件路径")] = None,
    owner: Annotated[str, typer.Option("--owner", help="负责人")] = "local",
    json_output: JsonFlag = False,
) -> None:
    """新建需求文档（写 `.qaw/requirements/<slug>/index.md`）。"""
    payload = _load_rules_json(rules, rules_file)
    with _db() as (_, conn):
        doc = requirement_service.create_requirement(
            _project_root(conn, project_id),
            title=title,
            background=background,
            goal=goal,
            scope=scope,
            rules=payload,
            owner=owner,
        )

    def human() -> None:
        typer.echo(f"需求文档已创建: {doc.slug}（{doc.title}，{len(doc.rules)} 条规则）")
        typer.echo(f"文件: {doc.path}")

    _emit(doc, json_output, human)


@requirement_app.command("get")
@_handle_errors
def requirement_get(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    json_output: JsonFlag = False,
) -> None:
    """查看单份需求文档（含业务规则表）。"""
    with _db() as (_, conn):
        doc = requirement_service.get_requirement(_project_root(conn, project_id), slug)

    def human() -> None:
        typer.echo(f"需求 {doc.slug}: {doc.title}（{doc.status}，v{doc.version}）")
        typer.echo(f"文件: {doc.path}")
        if doc.background:
            typer.echo(f"背景: {doc.background}")
        if doc.goal:
            typer.echo(f"业务目标: {doc.goal}")
        if doc.scope:
            typer.echo(f"适用范围: {doc.scope}")
        for rule in doc.rules:
            typer.echo(f"{rule.no}. [{rule.priority}] {rule.condition} -> {rule.expected}")

    _emit(doc, json_output, human)


@requirement_app.command("update")
@_handle_errors
def requirement_update(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    title: Annotated[str | None, typer.Option("--title", "-t", help="新标题")] = None,
    background: Annotated[str | None, typer.Option("--background", help="背景")] = None,
    goal: Annotated[str | None, typer.Option("--goal", help="业务目标")] = None,
    scope: Annotated[str | None, typer.Option("--scope", help="适用范围")] = None,
    status: Annotated[
        str | None,
        typer.Option("--status", help="新状态：draft/reviewing/approved/deprecated"),
    ] = None,
    rules: Annotated[str | None, typer.Option("--rules", help="业务规则 JSON 数组字符串，整组替换")] = None,
    rules_file: Annotated[str | None, typer.Option("--rules-file", help="业务规则 JSON 文件路径")] = None,
    json_output: JsonFlag = False,
) -> None:
    """更新需求文档；传 --rules 时整组替换规则并 version +1。"""
    payload = _load_rules_json(rules, rules_file)
    with _db() as (_, conn):
        doc = requirement_service.update_requirement(
            _project_root(conn, project_id),
            slug,
            title=title,
            background=background,
            goal=goal,
            scope=scope,
            status=status,
            rules=payload,
        )

    def human() -> None:
        typer.echo(f"需求文档已更新: {doc.slug}（{doc.status}，v{doc.version}）")

    _emit(doc, json_output, human)


@requirement_app.command("status")
@_handle_errors
def requirement_status(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    status: Annotated[str, typer.Argument(help="新状态：draft/reviewing/approved/deprecated")],
    json_output: JsonFlag = False,
) -> None:
    """切换需求状态。"""
    with _db() as (_, conn):
        doc = requirement_service.set_requirement_status(
            _project_root(conn, project_id), slug, status
        )

    def human() -> None:
        typer.echo(f"需求 {doc.slug} 状态已改为 {doc.status}。")

    _emit(doc, json_output, human)


@requirement_app.command("impact")
@_handle_errors
def requirement_impact(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    from_version: Annotated[int | None, typer.Option("--from-version", help="起始版本（须小于当前版本），不传则按当前版本全量关联列出")] = None,
    json_output: JsonFlag = False,
) -> None:
    """需求升版影响分析：关联用例标 needs_review、已生成代码标 stale，
    影响清单落到需求文件夹下 impact/v<版本>.md（可进 Git）。"""
    with _db() as (_, conn):
        report = traceability_service.analyze_impact(
            conn,
            project_id,
            _project_root(conn, project_id),
            slug,
            from_version=from_version,
        )

    def human() -> None:
        typer.echo(
            f"影响分析完成：{report.slug} v{report.version}，"
            f"{report.case_count} 条用例标 needs_review，"
            f"{len(report.stale_files)} 个已生成代码文件标 stale，"
            f"{len(report.suite_ids)} 个套件受影响，关联缺陷 {report.defect_count} 个。"
        )
        typer.echo(f"影响清单: {report.md_path}")

    _emit(report, json_output, human)


@requirement_app.command("impact-resolve")
@_handle_errors
def requirement_impact_resolve(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str, typer.Argument(help="需求 slug")],
    version: Annotated[int | None, typer.Option("--version", help="清单版本（如 2），不传则清最新一份")] = None,
    json_output: JsonFlag = False,
) -> None:
    """复核通过，清掉 needs_review 标记（清单 JSON 置为 resolved）。"""
    with _db() as (_, conn):
        record = traceability_service.resolve_impact(
            _project_root(conn, project_id), slug, version
        )

    def human() -> None:
        typer.echo(f"需求 {slug} v{record['version']} 的影响清单已复核通过，needs_review 标记已清除。")

    _emit(record, json_output, human)


@requirement_app.command("traceability")
@_handle_errors
def requirement_traceability(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    json_output: JsonFlag = False,
) -> None:
    """追溯矩阵：每行一个需求，列出用例数 / 已生成代码数 / 缺陷数 /
    最近执行结果 / 覆盖状态 / 套件；孤儿缺陷另列。"""
    with _db() as (_, conn):
        matrix = traceability_service.build_matrix(
            conn, project_id, _project_root(conn, project_id)
        )

    def human() -> None:
        if not matrix.rows:
            typer.echo("暂无需求文档。")
            return
        for row in matrix.rows:
            typer.echo(
                f"{row.slug}\tv{row.version}\t{row.coverage_status}\t"
                f"用例 {row.case_count}\t代码 {row.adopted_code_count}\t"
                f"缺陷 {row.defect_count}\t最近结果 {row.latest_result_label}\t"
                f"套件 {len(row.suites)} 个"
            )
        for defect in matrix.orphan_defects:
            typer.echo(f"孤儿缺陷: {defect.id}\t{defect.title}\t{defect.hint}")

    _emit(matrix, json_output, human)


@requirement_app.command("import")
@_handle_errors
def requirement_import(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    json_output: JsonFlag = False,
) -> None:
    """把项目下的需求文档导入数据库做快照（按 id 幂等 upsert）。"""
    with _db() as (_, conn):
        counts = requirement_service.import_requirements(
            conn, project_id, _project_root(conn, project_id)
        )

    def human() -> None:
        typer.echo(
            f"导入完成：新增 {counts['imported']}，更新 {counts['updated']}，跳过 {counts['skipped']}。"
        )

    _emit(counts, json_output, human)


@requirement_app.command("validate")
@_handle_errors
def requirement_validate(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    slug: Annotated[str | None, typer.Argument(help="需求 slug，不传时校验全部需求")] = None,
    json_output: JsonFlag = False,
) -> None:
    """严格校验需求 Markdown 文档格式（slug、frontmatter、规则表）。

    不带 slug 时校验项目下全部需求；任一文档未通过时退出码为 1。
    """
    with _db() as (_, conn):
        root = _project_root(conn, project_id)
        results = (
            [requirement_service.validate_requirement(root, slug)]
            if slug
            else requirement_service.validate_requirements(root)
        )

    def human() -> None:
        if not results:
            typer.echo("暂无需求文档。")
            return
        for result in results:
            if result.passed:
                typer.echo(f"✓ {result.slug}：校验通过")
            else:
                typer.echo(f"✗ {result.slug}：校验未通过（{len(result.issues)} 个问题）")
                for issue in result.issues:
                    location = f"第 {issue.line} 行 " if issue.line else ""
                    typer.echo(f"  {location}[{issue.field}] {issue.message}")

    failed = [result.slug for result in results if not result.passed]
    if failed:
        if json_output:
            raise QawError(
                VALIDATION_ERROR,
                f"需求文档格式校验未通过: {', '.join(failed)}，请按问题修复后再生成",
                {
                    "failed": failed,
                    "results": [result.model_dump(mode="json") for result in results],
                },
            )
        human()
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档格式校验未通过: {', '.join(failed)}，请按上述问题修复后再生成",
            {"failed": failed},
        )
    _emit(results, json_output, human)
