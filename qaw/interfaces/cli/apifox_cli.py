"""Apifox 在线同步 CLI 子应用（Phase 2B）。

由总协调人在 qaw/interfaces/cli/main.py 中以
``app.add_typer(apifox_app, name="apifox")`` 接线后生效，
本模块不直接修改 main.py。本文件自带 _db/_emit/_handle_errors，
与 main.py 同款模式但独立实现，避免 main.py 反向 import 时
形成循环依赖。
"""

from __future__ import annotations

import functools
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any, TypeVar, cast

import typer
from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import VALIDATION_ERROR, QawError
from qaw.core.apifox_service import (
    APIFOX_DEFAULT_BASE_URL,
    ApifoxConfigOut,
    ApifoxSyncResult,
    get_apifox_config,
    save_apifox_config,
    sync_from_apifox,
)
from qaw.db import connect, init_db

apifox_app = typer.Typer(help="Apifox 在线同步与配置", no_args_is_help=True)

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

    return cast(F, wrapper)


def _redacted_sync_payload(result: ApifoxSyncResult) -> dict[str, Any]:
    """同步结果的 JSON 视图：只含 Diff 与缺口，绝不含 Token。"""
    return _jsonable(result)


@apifox_app.command("sync")
@_handle_errors
def apifox_sync(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    apifox_project_id: Annotated[
        str | None,
        typer.Option("--apifox-project-id", help="Apifox 项目 ID，缺省用已保存的配置"),
    ] = None,
    token: Annotated[
        str | None,
        typer.Option("--token", help="Apifox 只读 Access Token，缺省用已保存的配置（建议用配置，避免进 shell 历史）"),
    ] = None,
    base_url: Annotated[str, typer.Option("--base-url", help="Apifox 服务地址")] = (
        APIFOX_DEFAULT_BASE_URL
    ),
    timeout: Annotated[float, typer.Option("--timeout", help="请求超时（秒）")] = 30,
    version: Annotated[
        str | None, typer.Option("--version", "-v", help="快照版本标签，缺省自动生成")
    ] = None,
    json_output: JsonFlag = False,
) -> None:
    """从 Apifox 在线拉取 OpenAPI 并增量同步（只读，不写回 Apifox）。"""
    with _db() as (cfg, conn):
        result = sync_from_apifox(
            conn,
            project_id,
            project_id_apifox=apifox_project_id,
            token=token,
            base_url=base_url,
            timeout=timeout,
            keys_dir=cfg.keys_dir,
            version_label=version,
        )

    def human() -> None:
        typer.echo(
            f"同步完成: 快照 {result.snapshot_id}，版本 {result.version_label}，"
            f"接口 {result.endpoint_count}"
        )
        typer.echo(
            f"新增 {len(result.added)}，修改 {len(result.modified)}，"
            f"删除 {len(result.removed)}，覆盖缺口 {len(result.coverage_gaps)}"
        )
        for label, items in (
            ("新增", result.added),
            ("修改", result.modified),
            ("删除", result.removed),
        ):
            for item in items:
                typer.echo(f"  {label}: {item}")
        for gap in result.coverage_gaps:
            typer.echo(f"  缺口: {gap.method} {gap.path} ({gap.change_status})")

    _emit(_redacted_sync_payload(result), json_output, human)


@apifox_app.command("config-save")
@_handle_errors
def apifox_config_save(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    apifox_project_id: Annotated[str, typer.Option("--apifox-project-id", help="Apifox 项目 ID")],
    token: Annotated[
        str | None,
        typer.Option(
            "--token",
            help="Apifox 只读 Access Token；不传则隐藏式交互输入",
            prompt=True,
            hide_input=True,
        ),
    ] = None,
    base_url: Annotated[str, typer.Option("--base-url", help="Apifox 服务地址")] = (
        APIFOX_DEFAULT_BASE_URL
    ),
    json_output: JsonFlag = False,
) -> None:
    """保存 Apifox 配置到 instance/keys/（文件 0600，返回只含掩码）。"""
    if not token:
        raise QawError(VALIDATION_ERROR, "Apifox Access Token 不能为空", {"field": "token"})
    with _db() as (cfg, _conn):
        saved: ApifoxConfigOut = save_apifox_config(
            cfg.keys_dir,
            project_id,
            project_id_apifox=apifox_project_id,
            token=token,
            base_url=base_url,
        )

    def human() -> None:
        typer.echo(f"Apifox 配置已保存: 项目 {saved.project_id}，Apifox 项目 {saved.apifox_project_id}")
        typer.echo(f"Token 掩码: {saved.token_masked}（明文仅存于 instance/keys/，0600）")

    _emit(saved, json_output, human)


@apifox_app.command("config-show")
@_handle_errors
def apifox_config_show(
    project_id: Annotated[str, typer.Argument(help="项目 ID")],
    json_output: JsonFlag = False,
) -> None:
    """查看 Apifox 配置（只显示 Token 掩码）。"""
    with _db() as (cfg, _conn):
        saved = get_apifox_config(cfg.keys_dir, project_id)

    def human() -> None:
        if saved is None:
            typer.echo("尚未配置 Apifox，请执行 qaw apifox config-save 保存。")
            return
        typer.echo(f"Apifox 项目: {saved.apifox_project_id}")
        typer.echo(f"服务地址: {saved.base_url}")
        typer.echo(f"Token 掩码: {saved.token_masked}")

    _emit(saved, json_output, human)


if __name__ == "__main__":
    apifox_app()
