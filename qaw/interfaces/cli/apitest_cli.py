"""接口自动化测试工程导出 CLI 子应用：export。

由总协调人在 ``qaw/interfaces/cli/main.py`` 末尾以
``app.add_typer(apitest_app, name="apitest")`` 接线，本模块不改 main.py。
``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。

用法：

.. code-block:: bash

    qaw apitest export <project_id> --cases <id...> --out-dir <目录>
    qaw apitest export <project_id> --requirement <slug> --out-dir <目录>

先跑门禁（ruff + pytest --collect-only，临时暂存区），门禁失败时不写
任何文件并报中文错。
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from qaw.core import GATE_FAILED, VALIDATION_ERROR, QawError, api_test_gen_service
from qaw.core.project_service import get_project
from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors

apitest_app = typer.Typer(help="接口自动化测试工程导出", no_args_is_help=True)


@apitest_app.command("export")
@_handle_errors
def apitest_export(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    cases: Annotated[
        list[str] | None,
        typer.Option("--cases", help="草案 ID，可多次指定；与 --requirement 二选一"),
    ] = None,
    requirement: Annotated[
        str | None,
        typer.Option("--requirement", help="需求 slug，导出整需求的用例；与 --cases 二选一"),
    ] = None,
    base_url: Annotated[
        str, typer.Option("--base-url", help="接口服务根地址")
    ] = api_test_gen_service.DEFAULT_BASE_URL,
    out_dir: Annotated[
        str, typer.Option("--out-dir", "-o", help="输出目录（门禁通过后才写入）")
    ] = ...,
    json_output: JsonFlag = False,
) -> None:
    """导出接口自动化测试工程：生成 -> 门禁 -> 写出到 --out-dir。"""
    if bool(cases) == bool(requirement):
        raise QawError(
            VALIDATION_ERROR,
            "请二选一：--cases <草案 ID...> 或 --requirement <需求 slug>",
        )
    with _db() as (_, conn):
        project = get_project(conn, project_id)
        if requirement:
            specs = api_test_gen_service.specs_from_requirement(
                project.root_path, requirement, conn=conn, project_id=project_id
            )
        else:
            specs = api_test_gen_service.specs_from_drafts(conn, list(cases or []))
        files = api_test_gen_service.generate_api_test_project(
            specs, base_url, conn=conn, project_id=project_id
        )
        result = api_test_gen_service.validate_generated_project(files)
        if not result["passed"]:
            # 门禁失败：一个文件都不写。
            raise QawError(GATE_FAILED, api_test_gen_service.gate_failed_message(result))
        target = Path(out_dir).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        written: list[str] = []
        for relative_path in sorted(files):
            path = target / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[relative_path], encoding="utf-8")
            written.append(relative_path)

    def human() -> None:
        typer.echo(f"接口测试工程已导出: {target}（{len(written)} 个文件）")
        for relative_path in written:
            typer.echo(f"  {relative_path}")

    _emit(
        {"project_id": project_id, "out_dir": str(target), "files": written},
        json_output,
        human,
    )
