"""泳道 A 项目注册与 Recipe 服务测试。"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from qaw.core import ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import get_project, list_projects, register_project
from qaw.core.recipe_service import list_recipes, sync_recipes, validate_recipe_params
from qaw.db import connect, init_db

SAMPLE_REPO = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


def _database(tmp_path: Path) -> sqlite3.Connection:
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    return conn


def test_register_project_reads_yaml_and_upserts(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    try:
        project = register_project(conn, str(SAMPLE_REPO))
        assert project.id == "sample-shop"
        assert project.name == "示例电商接口项目"
        assert project.adapter_type == "generic_pytest"
        assert project.config.python_bin == "python3"
        assert project.config.environments["staging"].allow_write is False
        assert project.last_synced_at is None

        original_created_at = project.created_at
        conn.execute(
            "UPDATE projects SET last_synced_at = ? WHERE id = ?",
            ("2026-12-06T00:00:00+00:00", project.id),
        )
        refreshed = register_project(conn, str(SAMPLE_REPO))
        assert refreshed.created_at == original_created_at
        assert refreshed.last_synced_at == "2026-12-06T00:00:00+00:00"
        assert list_projects(conn) == [refreshed]
        assert get_project(conn, project.id) == refreshed

        with pytest.raises(QawError) as exc_info:
            get_project(conn, "missing")
        assert exc_info.value.code == NOT_FOUND
    finally:
        conn.close()


def test_register_project_rejects_missing_or_invalid_config(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    try:
        # 缺配置文件不再报错：自动生成默认配置（见 test_project_auto_config.py）。
        project = register_project(conn, str(tmp_path))
        assert (tmp_path / ".qaw" / "project.yaml").is_file()
        assert project.config.adapter == "generic_pytest"

        root = tmp_path / "broken-repo"
        (root / ".qaw").mkdir(parents=True)
        (root / ".qaw" / "project.yaml").write_text(
            "project:\n  id: broken\n  name: 缺少适配器\n  adapter: no_such_adapter\n",
            encoding="utf-8",
        )
        with pytest.raises(QawError) as exc_info:
            register_project(conn, str(root))
        assert exc_info.value.code == VALIDATION_ERROR
    finally:
        conn.close()


def test_sync_recipes_and_validate_params(tmp_path: Path) -> None:
    repo = tmp_path / "sample_repo"
    shutil.copytree(SAMPLE_REPO, repo)
    conn = _database(tmp_path)
    try:
        project = register_project(conn, str(repo))
        assert sync_recipes(conn, project.id) == 1
        recipes = list_recipes(conn, project.id)
        assert len(recipes) == 1
        recipe = recipes[0]
        assert recipe.id == "sample-seed-order"
        assert [param.name for param in recipe.params] == ["amount", "channel_order"]
        assert recipe.output.expose_fields[0].key == "order_id"

        assert validate_recipe_params(conn, project.id, recipe.id, "test", {}) == {
            "amount": 100,
            "channel_order": ["vx", "zfb"],
        }
        assert validate_recipe_params(
            conn,
            project.id,
            recipe.id,
            "test",
            {"amount": 1, "channel_order": ["vx"]},
        ) == {"amount": 1, "channel_order": ["vx"]}

        with pytest.raises(QawError) as exc_info:
            validate_recipe_params(conn, project.id, recipe.id, "staging", {})
        assert exc_info.value.code == ENV_FORBIDDEN

        invalid_cases = [
            {"amount": 0},
            {"amount": "100"},
            {"amount": 100, "channel_order": ["bank"]},
            {"amount": 100, "unknown": True},
        ]
        for params in invalid_cases:
            with pytest.raises(QawError) as exc_info:
                validate_recipe_params(conn, project.id, recipe.id, "test", params)
            assert exc_info.value.code == VALIDATION_ERROR

        (repo / ".qaw" / "recipes" / "seed_order.yaml").unlink()
        assert sync_recipes(conn, project.id) == 0
        assert list_recipes(conn, project.id) == []
    finally:
        conn.close()
