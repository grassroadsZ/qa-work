"""project add 自动生成默认配置（选项 A）的测试。"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

from qaw.core import VALIDATION_ERROR, QawError
from qaw.core.project_service import (
    register_project,
    register_project_with_notice,
)
from qaw.db import connect, init_db


def _database(tmp_path: Path) -> sqlite3.Connection:
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    return conn


def _make_pytest_repo(root: Path, *, with_tests_dir: bool = True) -> Path:
    """建一个无 .qaw/project.yaml 的普通 pytest 仓库。"""
    if with_tests_dir:
        tests_dir = root / "tests"
        tests_dir.mkdir(parents=True)
        (tests_dir / "test_sample.py").write_text(
            '"""示例用例。"""\n\n\ndef test_hello():\n    """问候用例。"""\n    assert 1 + 1 == 2\n',
            encoding="utf-8",
        )
    else:
        root.mkdir(parents=True)
    return root


def test_missing_config_auto_generates_default(tmp_path: Path) -> None:
    repo = _make_pytest_repo(tmp_path / "my-shop")
    conn = _database(tmp_path)
    try:
        project, auto_generated = register_project_with_notice(conn, str(repo))
        assert auto_generated is True
        assert project.id == "my-shop"
        assert project.name == "my-shop"
        assert project.adapter_type == "generic_pytest"
        # 解释器默认取当前工作台 venv 的解释器。
        assert project.config.python_bin == sys.executable
        assert project.config.discovery.case_dirs == ["tests"]
        assert project.config.environments["test"].allow_write is True

        # 生成的配置文件真实存在，且能被重新读回（写完即验）。
        config_path = repo / ".qaw" / "project.yaml"
        assert config_path.is_file()
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        assert raw["project"]["id"] == "my-shop"
        assert raw["project"]["adapter"] == "generic_pytest"

        # 再次注册：已有配置文件，不再生成、不覆盖。
        before = config_path.read_text(encoding="utf-8")
        project2, auto_generated2 = register_project_with_notice(conn, str(repo))
        assert auto_generated2 is False
        assert project2.id == project.id
        assert config_path.read_text(encoding="utf-8") == before
    finally:
        conn.close()


def test_missing_tests_dir_defaults_to_tests(tmp_path: Path) -> None:
    repo = _make_pytest_repo(tmp_path / "bare-repo", with_tests_dir=False)
    conn = _database(tmp_path)
    try:
        project = register_project(conn, str(repo))
        assert project.config.discovery.case_dirs == ["tests"]
    finally:
        conn.close()


def test_test_dir_is_inferred(tmp_path: Path) -> None:
    repo = tmp_path / "legacy-repo"
    (repo / "test").mkdir(parents=True)
    (repo / "test" / "test_legacy.py").write_text(
        'def test_ok():\n    assert True\n', encoding="utf-8"
    )
    conn = _database(tmp_path)
    try:
        project = register_project(conn, str(repo))
        assert project.config.discovery.case_dirs == ["test"]
    finally:
        conn.close()


def test_existing_config_is_never_overwritten(tmp_path: Path) -> None:
    repo = tmp_path / "custom-repo"
    (repo / ".qaw").mkdir(parents=True)
    config_text = (
        "project:\n  id: custom-id\n  name: 定制项目\n  adapter: generic_pytest\n  python_bin: python3\n"
        "discovery:\n  case_dirs: [spec]\n"
    )
    (repo / ".qaw" / "project.yaml").write_text(config_text, encoding="utf-8")
    conn = _database(tmp_path)
    try:
        project, auto_generated = register_project_with_notice(conn, str(repo))
        assert auto_generated is False
        assert project.id == "custom-id"
        assert project.config.discovery.case_dirs == ["spec"]
        assert (repo / ".qaw" / "project.yaml").read_text(encoding="utf-8") == config_text
    finally:
        conn.close()


def test_missing_path_still_errors(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    try:
        with pytest.raises(QawError) as exc_info:
            register_project(conn, str(tmp_path / "不存在"))
        assert exc_info.value.code == VALIDATION_ERROR
        with pytest.raises(QawError) as exc_info:
            register_project(conn, str(tmp_path / "qaw.sqlite"))
        assert exc_info.value.code == VALIDATION_ERROR
    finally:
        conn.close()


def test_unwritable_config_location_errors_in_chinese(tmp_path: Path) -> None:
    repo = _make_pytest_repo(tmp_path / "blocked-repo")
    # .qaw 是普通文件而非目录：建目录必然失败，模拟不可写。
    (repo / ".qaw").write_text("不是目录", encoding="utf-8")
    conn = _database(tmp_path)
    try:
        with pytest.raises(QawError) as exc_info:
            register_project(conn, str(repo))
        assert exc_info.value.code == VALIDATION_ERROR
        assert "无法写入默认项目配置" in exc_info.value.message
        assert not (repo / ".qaw" / "project.yaml").exists()
    finally:
        conn.close()


def test_cli_project_add_prints_auto_generated_notice(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from qaw.interfaces.cli.main import app

    repo = _make_pytest_repo(tmp_path / "cli-shop")
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    result = CliRunner().invoke(app, ["project", "add", str(repo)], env=env)
    assert result.exit_code == 0, result.output
    assert "已自动生成默认配置" in result.output
    assert (repo / ".qaw" / "project.yaml").is_file()

    # 已有配置文件时不再提示。
    result = CliRunner().invoke(app, ["project", "add", str(repo)], env=env)
    assert result.exit_code == 0, result.output
    assert "已自动生成默认配置" not in result.output
