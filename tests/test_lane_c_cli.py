"""泳道 C CLI 入口测试：帮助、init、项目挂载与结构化错误。"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from qaw.interfaces.cli.main import app

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def test_cli_help_lists_all_commands() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ["init", "project", "index", "endpoint", "case", "recipe", "run", "report"]:
        assert command in result.output


def test_cli_init_creates_database(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["init"], env={"QAW_DATA_DIR": str(tmp_path)})
    assert result.exit_code == 0
    assert (tmp_path / "qaw.sqlite").is_file()


def test_cli_project_add_and_list_json(tmp_path: Path) -> None:
    sample_repo = FIXTURE_DIR / "sample_repo"
    runner = CliRunner()
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    added = runner.invoke(app, ["project", "add", str(sample_repo), "--json"], env=env)
    assert added.exit_code == 0, added.output
    payload = json.loads(added.output)
    assert payload["id"] == "sample-shop"

    listed = runner.invoke(app, ["project", "list", "--json"], env=env)
    assert listed.exit_code == 0
    projects = json.loads(listed.output)
    assert [project["id"] for project in projects] == ["sample-shop"]


def test_cli_qaw_error_returns_exit_one_and_json(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app,
        ["run", "show", "missing", "--json"],
        env={"QAW_DATA_DIR": str(tmp_path)},
    )
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "NOT_FOUND"
    assert "执行记录不存在" in payload["error"]["message"]


def test_cli_recipe_sync(tmp_path: Path) -> None:
    sample_repo = FIXTURE_DIR / "sample_repo"
    runner = CliRunner()
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    assert runner.invoke(app, ["project", "add", str(sample_repo)], env=env).exit_code == 0
    result = runner.invoke(app, ["recipe", "sync", "sample-shop", "--json"], env=env)
    assert result.exit_code == 0
    assert json.loads(result.output)["synced"] == 1
