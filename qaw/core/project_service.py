"""项目注册与配置读取服务。"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.models import ProjectConfig, ProjectOut


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_from_row(row: sqlite3.Row) -> ProjectOut:
    config = project_config_from_row(row)
    return ProjectOut(
        id=row["id"],
        name=row["name"],
        root_path=row["root_path"],
        adapter_type=row["adapter_type"],
        config=config,
        last_synced_at=row["last_synced_at"],
        created_at=row["created_at"],
    )


def project_config_from_row(row: Any) -> ProjectConfig:
    """把 projects.config_json 解析成统一的 ProjectConfig。"""
    try:
        raw = json.loads(row["config_json"] or "{}")
        if isinstance(raw, dict) and "project" in raw:
            payload = {
                **raw.get("project", {}),
                "discovery": raw.get("discovery", {}),
                "environments": raw.get("environments", {}),
                "gates": raw.get("gates", {}),
            }
        else:
            payload = raw
        return ProjectConfig.model_validate(payload)
    except (KeyError, TypeError, ValueError) as exc:
        try:
            project_id = row["id"]
        except (KeyError, TypeError):
            project_id = "未知项目"
        raise QawError(
            VALIDATION_ERROR,
            f"项目配置解析失败: {project_id}",
            {"error": str(exc)},
        ) from exc


def _validation_message(exc: ValidationError) -> str:
    parts = []
    for item in exc.errors(include_url=False):
        location = ".".join(str(value) for value in item.get("loc", ()))
        message = item.get("msg", "配置值无效")
        parts.append(f"{location}: {message}" if location else str(message))
    return "；".join(parts)


def register_project(
    conn: sqlite3.Connection,
    root_path: str,
    adapter_type: str | None = None,
) -> ProjectOut:
    """注册或刷新挂载项目配置（读取 .qaw/project.yaml 并持久化）。"""
    root = Path(root_path).expanduser().resolve()
    if not root.is_dir():
        raise QawError(VALIDATION_ERROR, f"项目路径不存在或不是目录: {root}")
    config_path = root / ".qaw" / "project.yaml"
    if config_path.is_file():
        try:
            raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"项目配置文件读取失败: {config_path}",
                {"error": str(exc)},
            ) from exc
        if not isinstance(raw, dict):
            raise QawError(VALIDATION_ERROR, "项目配置文件必须为 YAML 对象")
        project_raw = raw.get("project")
        if not isinstance(project_raw, dict):
            raise QawError(VALIDATION_ERROR, "项目配置缺少 project 段")

        payload = {
            **project_raw,
            "adapter": adapter_type or project_raw.get("adapter", "generic_pytest"),
            "discovery": raw.get("discovery", {}),
            "environments": raw.get("environments", {}),
            "gates": raw.get("gates", {}),
        }
        try:
            config = ProjectConfig.model_validate(payload)
        except ValidationError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"项目配置校验失败: {_validation_message(exc)}",
                {"errors": [str(error) for error in exc.errors(include_url=False)]},
            ) from exc
    elif adapter_type == "testframework":
        from qaw.adapters.plugins.testframework import default_project_config

        config = default_project_config()
    elif adapter_type == "builtin_scaffold":
        from qaw.adapters.builtin_scaffold import default_project_config, slugify

        config = default_project_config(slugify(root.name), root.name)
    else:
        raise QawError(VALIDATION_ERROR, f"项目缺少配置文件: {config_path}")

    created_at = _now()
    with conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, name, root_path, adapter_type, config_json, last_synced_at, created_at
            ) VALUES (?, ?, ?, ?, ?, NULL, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                root_path = excluded.root_path,
                adapter_type = excluded.adapter_type,
                config_json = excluded.config_json
            """,
            (
                config.id,
                config.name,
                str(root),
                config.adapter,
                config.model_dump_json(),
                created_at,
            ),
        )
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (config.id,)).fetchone()
    return _project_from_row(row)


def init_scaffold_project(
    conn: sqlite3.Connection,
    root_path: str,
    *,
    project_id: str | None = None,
    name: str | None = None,
) -> ProjectOut:
    """为空目录一键初始化 builtin_scaffold 脚手架并挂载为项目。

    只在目标目录内写新文件（见 ``create_scaffold``）；目录已有
    ``.qaw/project.yaml`` 时拒绝，避免覆盖已有项目。
    """
    from qaw.adapters.builtin_scaffold import create_scaffold, default_project_config, slugify

    root = Path(root_path).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        raise QawError(VALIDATION_ERROR, f"项目路径不是目录: {root}")
    clean_id = slugify(project_id.strip()) if project_id and project_id.strip() else slugify(root.name)
    config = default_project_config(clean_id, (name or root.name).strip() or root.name)
    create_scaffold(root, config)
    return register_project(conn, str(root))


def list_projects(conn: sqlite3.Connection) -> list[ProjectOut]:
    """列出全部已挂载项目。"""
    rows = conn.execute(
        "SELECT * FROM projects ORDER BY created_at, id",
    ).fetchall()
    return [_project_from_row(row) for row in rows]


def get_project(conn: sqlite3.Connection, project_id: str) -> ProjectOut:
    """按 project_id 获取项目详情，不存在时抛出 QawError(NOT_FOUND)。"""
    row = conn.execute(
        "SELECT * FROM projects WHERE id = ?",
        (project_id,),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"项目不存在: {project_id}",
            {"project_id": project_id},
        )
    return _project_from_row(row)
