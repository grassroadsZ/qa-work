"""泳道 B 执行队列与 Worker 测试。"""

from __future__ import annotations

import json
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from qaw.adapters.base import FakeProjectAdapter
from qaw.core import recipe_service, runner_service
from qaw.core.errors import ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.worker import Worker
from qaw.db import connect, init_db


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_config(project_id: str) -> dict[str, Any]:
    return {
        "project": {
            "id": project_id,
            "name": "泳道B示例项目",
            "adapter": "generic_pytest",
            "python_bin": sys.executable,
        },
        "discovery": {
            "case_dirs": ["tests"],
            "capability_dirs": [],
            "recipe_dirs": [".qaw/recipes"],
            "catalog_file": None,
        },
        "environments": {
            "test": {
                "pytest_args": [],
                "default_exclude_markers": [],
                "parallel_args": [],
                "allow_write": True,
            },
            "staging": {
                "pytest_args": [],
                "default_exclude_markers": [],
                "parallel_args": [],
                "allow_write": False,
            },
        },
        "gates": {
            "ruff_enabled": False,
            "collect_only": False,
            "forbid_raw_sleep": False,
            "require_docstring_title": False,
            "require_assertion": False,
        },
    }


def _make_project(
    tmp_path: Path,
    *,
    project_id: str = "lane-b-demo",
) -> tuple[Any, Path, str, Path, Path]:
    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    init_db(conn)
    root = tmp_path / "repo"
    root.mkdir()
    (root / ".qaw").mkdir()
    (root / "tests").mkdir()
    config = _project_config(project_id)
    (root / ".qaw" / "project.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    conn.execute(
        """
        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            config["project"]["name"],
            str(root),
            "generic_pytest",
            json.dumps(config, ensure_ascii=False),
            _now(),
        ),
    )
    conn.commit()
    return conn, root, project_id, db_path, tmp_path / "runs"


def _write_test_file(root: Path, relative_path: str, content: str) -> None:
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _insert_recipe(
    conn: Any,
    project_id: str,
    *,
    recipe_id: str,
    entrypoint: str,
    params_schema: list[dict[str, Any]],
    allowed_envs: list[str] | None = None,
    is_dangerous: bool = False,
    output_spec: dict[str, Any] | None = None,
) -> str:
    now = _now()
    conn.execute(
        """
        INSERT INTO recipes (
            id, project_id, name, category, description, exec_type, entrypoint,
            allowed_envs, params_schema, output_spec, is_dangerous, source_file, updated_at
        ) VALUES (?, ?, ?, 'seed', '', 'python_script', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            recipe_id,
            project_id,
            f"测试 Recipe {recipe_id}",
            entrypoint,
            json.dumps(allowed_envs or ["test"], ensure_ascii=False),
            json.dumps(params_schema, ensure_ascii=False),
            json.dumps(output_spec or {}, ensure_ascii=False),
            int(is_dangerous),
            ".qaw/recipes/test.yaml",
            now,
        ),
    )
    conn.commit()
    return recipe_id


def _fake_validate_recipe_params(
    conn: Any,
    project_id: str,
    recipe_id: str,
    env: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM recipes WHERE id = ? AND project_id = ?",
        (recipe_id, project_id),
    ).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"Recipe 不存在: {recipe_id}")
    allowed_envs = json.loads(row["allowed_envs"] or "[]")
    if env not in allowed_envs:
        raise QawError(
            ENV_FORBIDDEN,
            f"Recipe {recipe_id} 不允许在环境 {env} 执行",
        )
    specs = json.loads(row["params_schema"] or "[]")
    cleaned = dict(params)
    for spec in specs:
        name = spec["name"]
        if name in cleaned:
            continue
        if spec.get("default") is not None:
            cleaned[name] = spec["default"]
        elif spec.get("required"):
            raise QawError(VALIDATION_ERROR, f"缺少必填参数: {name}")
    return cleaned


@pytest.fixture
def project(tmp_path: Path):
    conn, root, project_id, db_path, runs_dir = _make_project(tmp_path)
    try:
        yield conn, root, project_id, db_path, runs_dir
    finally:
        conn.close()


@pytest.fixture(autouse=True)
def fake_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_service, "_load_adapter", lambda row: FakeProjectAdapter())


def test_enqueue_pytest_validation_lock_and_list(project) -> None:
    conn, root, project_id, _db_path, _runs_dir = project
    _write_test_file(root, "tests/test_demo.py", "def test_ok():\n    assert True\n")

    with pytest.raises(QawError) as missing_project:
        runner_service.enqueue_pytest_run(conn, "missing", env="test", targets=["tests/test_demo.py"])
    assert missing_project.value.code == NOT_FOUND

    with pytest.raises(QawError) as bad_env:
        runner_service.enqueue_pytest_run(conn, project_id, env="prod", targets=["tests/test_demo.py"])
    assert bad_env.value.code == ENV_FORBIDDEN

    with pytest.raises(QawError) as empty_targets:
        runner_service.enqueue_pytest_run(conn, project_id, env="test", targets=[])
    assert empty_targets.value.code == VALIDATION_ERROR

    write_run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_demo.py"],
        markers="write",
        operator="qa-user",
    )
    assert write_run.status == "queued"
    assert write_run.lock_key == f"{project_id}:test:write"
    assert "pytest" in write_run.command_text
    assert "tests/test_demo.py" in write_run.command_text

    detail = runner_service.get_run(conn, write_run.id)
    assert detail.params == {"targets": ["tests/test_demo.py"], "markers": "write"}
    assert detail.case_results == []

    read_run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_demo.py"],
        markers="readonly",
    )
    assert read_run.lock_key is None

    runs = runner_service.list_runs(conn, project_id)
    assert [run.id for run in runs][:2] == [read_run.id, write_run.id]

    cancelled = runner_service.cancel_run(conn, write_run.id)
    assert cancelled.status == "cancelled"
    assert cancelled.finished_at is not None
    with pytest.raises(QawError) as cancel_again:
        runner_service.cancel_run(conn, write_run.id)
    assert cancel_again.value.code == VALIDATION_ERROR


def test_worker_pytest_success_records_results_and_log(project) -> None:
    conn, root, project_id, db_path, runs_dir = project
    _write_test_file(
        root,
        "tests/test_demo.py",
        (
            "import pytest\n\n"
            "def test_ok():\n"
            "    assert 1 + 1 == 2\n\n"
            "@pytest.mark.skip(reason='演示跳过')\n"
            "def test_skip():\n"
            "    assert True\n"
        ),
    )
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_demo.py"],
        operator="qa-user",
    )
    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    try:
        assert worker.run_once() is True
        assert worker.run_once() is False
    finally:
        worker.close()

    detail = runner_service.get_run(conn, run.id)
    assert detail.status == "passed"
    assert detail.summary.total == 2
    assert detail.summary.passed == 1
    assert detail.summary.skipped == 1
    assert detail.summary.failed == 0
    assert len(detail.case_results) == 2
    outcomes = {item.nodeid: item.outcome for item in detail.case_results}
    assert outcomes["tests/test_demo.py::test_ok"] == "passed"
    assert outcomes["tests/test_demo.py::test_skip"] == "skipped"
    assert detail.log_path is not None
    log_path = Path(detail.log_path)
    assert log_path.exists()
    log_text = log_path.read_text(encoding="utf-8")
    assert "任务结束: passed" in log_text


def test_get_run_parses_assertion_and_http_trace_models(project) -> None:
    conn, root, project_id, _db_path, _runs_dir = project
    _write_test_file(root, "tests/test_demo.py", "def test_ok():\n    assert True\n")
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_demo.py"],
    )
    conn.execute(
        """
        INSERT INTO run_case_results (
            run_id, nodeid, outcome, duration_ms, failure_kind,
            error_summary, assertions_log, http_trace_json
        ) VALUES (?, ?, 'failed', 12, 'assertion_fail', '断言失败', ?, ?)
        """,
        (
            run.id,
            "tests/test_demo.py::test_ok",
            json.dumps(
                [
                    {
                        "expr": "data.status == 2",
                        "passed": False,
                        "actual": "1",
                        "message": "状态必须为 2",
                    }
                ],
                ensure_ascii=False,
            ),
            json.dumps(
                [
                    {
                        "method": "POST",
                        "url": "/api/v1/order",
                        "status_code": 200,
                        "duration_ms": 12,
                        "req_preview": "{}",
                        "resp_preview": "{}",
                    }
                ],
                ensure_ascii=False,
            ),
        ),
    )
    conn.commit()
    detail = runner_service.get_run(conn, run.id)
    assert len(detail.case_results) == 1
    assert detail.case_results[0].assertions_log[0].expr == "data.status == 2"
    assert detail.case_results[0].assertions_log[0].passed is False
    assert detail.case_results[0].http_trace[0].method == "POST"
    assert detail.case_results[0].http_trace[0].status_code == 200


def test_recipe_execution_extracts_output_json(project, monkeypatch: pytest.MonkeyPatch) -> None:
    conn, root, project_id, db_path, runs_dir = project
    _write_test_file(
        root,
        "scripts/emit_recipe.py",
        (
            "import json\n"
            "import sys\n\n"
            "amount, channels, dry_run = sys.argv[1], sys.argv[2], sys.argv[3]\n"
            "print('[recipe] 准备数据')\n"
            "print(json.dumps({\n"
            "    'order_id': 'ORD-001',\n"
            "    'amount': float(amount),\n"
            "    'channels': channels.split(','),\n"
            "    'dry_run': dry_run == 'true',\n"
            "    'access_token': 'secret-token',\n"
            "}, ensure_ascii=False))\n"
        ),
    )
    _insert_recipe(
        conn,
        project_id,
        recipe_id="lane-b-seed",
        entrypoint="scripts/emit_recipe.py",
        params_schema=[
            {"name": "amount", "label": "金额", "type": "number", "default": 100, "required": True},
            {"name": "channels", "label": "渠道", "type": "array", "default": ["vx", "zfb"]},
            {"name": "dry_run", "label": "试运行", "type": "boolean", "default": False},
        ],
        output_spec={
            "format": "json_stdout_last_line",
            "expose_fields": [
                {"key": "order_id", "label": "订单号"},
                {"key": "amount", "label": "金额"},
            ],
        },
    )
    monkeypatch.setattr(recipe_service, "validate_recipe_params", _fake_validate_recipe_params)

    run = runner_service.enqueue_recipe_run(
        conn,
        project_id,
        recipe_id="lane-b-seed",
        env="test",
        params={"amount": 88},
        operator="qa-user",
    )
    assert run.status == "queued"
    assert run.lock_key == f"{project_id}:test:write"
    queued = runner_service.get_run(conn, run.id)
    assert queued.params["params"] == {
        "amount": 88,
        "channels": ["vx", "zfb"],
        "dry_run": False,
    }

    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    try:
        assert worker.run_once() is True
    finally:
        worker.close()

    detail = runner_service.get_run(conn, run.id)
    assert detail.status == "passed"
    assert detail.summary.total == 1
    assert detail.summary.passed == 1
    fields = {item.key: item.value for item in detail.output.fields}
    assert fields["order_id"] == "ORD-001"
    assert fields["amount"] == 88.0
    assert detail.output.raw["channels"] == ["vx", "zfb"]
    assert detail.output.raw["dry_run"] is False
    assert detail.output.raw["access_token"] == "***REDACTED***"
    assert detail.log_path is not None
    assert "准备数据" in Path(detail.log_path).read_text(encoding="utf-8")


def test_recipe_env_whitelist_write_guard_and_danger_confirmation(
    project,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn, _root, project_id, _db_path, _runs_dir = project
    _insert_recipe(
        conn,
        project_id,
        recipe_id="lane-b-env",
        entrypoint="scripts/not_run.py",
        params_schema=[{"name": "user_id", "label": "用户 ID", "type": "string", "required": True}],
        allowed_envs=["test"],
    )
    _insert_recipe(
        conn,
        project_id,
        recipe_id="lane-b-staging-write",
        entrypoint="scripts/not_run.py",
        params_schema=[],
        allowed_envs=["test", "staging"],
    )
    _insert_recipe(
        conn,
        project_id,
        recipe_id="lane-b-danger",
        entrypoint="scripts/not_run.py",
        params_schema=[],
        allowed_envs=["test"],
        is_dangerous=True,
    )
    monkeypatch.setattr(recipe_service, "validate_recipe_params", _fake_validate_recipe_params)

    with pytest.raises(QawError) as env_denied:
        runner_service.enqueue_recipe_run(
            conn,
            project_id,
            recipe_id="lane-b-env",
            env="staging",
            params={"user_id": "u1"},
        )
    assert env_denied.value.code == ENV_FORBIDDEN

    with pytest.raises(QawError) as staging_write:
        runner_service.enqueue_recipe_run(
            conn,
            project_id,
            recipe_id="lane-b-staging-write",
            env="staging",
            params={},
        )
    assert staging_write.value.code == ENV_FORBIDDEN

    with pytest.raises(QawError) as missing_param:
        runner_service.enqueue_recipe_run(
            conn,
            project_id,
            recipe_id="lane-b-env",
            env="test",
            params={},
        )
    assert missing_param.value.code == VALIDATION_ERROR

    with pytest.raises(QawError) as danger_unconfirmed:
        runner_service.enqueue_recipe_run(
            conn,
            project_id,
            recipe_id="lane-b-danger",
            env="test",
            params={},
        )
    assert danger_unconfirmed.value.code == VALIDATION_ERROR

    danger_run = runner_service.enqueue_recipe_run(
        conn,
        project_id,
        recipe_id="lane-b-danger",
        env="test",
        params={},
        confirmed=True,
    )
    assert danger_run.status == "queued"
    runner_service.cancel_run(conn, danger_run.id)


def test_worker_cancel_running_pytest(project) -> None:
    conn, root, project_id, db_path, runs_dir = project
    _write_test_file(
        root,
        "tests/test_slow.py",
        "import time\n\ndef test_slow():\n    time.sleep(30)\n    assert True\n",
    )
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_slow.py"],
        operator="qa-user",
    )
    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    thread = threading.Thread(target=worker.run_once)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        status = "queued"
        while time.monotonic() < deadline:
            row = conn.execute("SELECT status FROM runs WHERE id = ?", (run.id,)).fetchone()
            status = row["status"]
            if status == "running":
                break
            time.sleep(0.05)
        assert status == "running"

        cancelled = runner_service.cancel_run(conn, run.id)
        assert cancelled.status == "cancelled"
        thread.join(timeout=15)
        assert not thread.is_alive()
    finally:
        if thread.is_alive():
            thread.join(timeout=5)
        worker.close()

    detail = runner_service.get_run(conn, run.id)
    assert detail.status == "cancelled"
    assert detail.log_path is not None
    log_text = Path(detail.log_path).read_text(encoding="utf-8")
    assert "收到取消请求" in log_text
    assert "任务结束: cancelled" in log_text


def test_worker_background_processes_queue_and_stops(project) -> None:
    conn, root, project_id, db_path, runs_dir = project
    _write_test_file(root, "tests/test_background.py", "def test_background():\n    assert True\n")
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_background.py"],
    )
    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    worker.start_background()
    try:
        deadline = time.monotonic() + 10
        status = "queued"
        while time.monotonic() < deadline:
            row = conn.execute("SELECT status FROM runs WHERE id = ?", (run.id,)).fetchone()
            status = row["status"]
            if status in {"passed", "failed", "error", "cancelled"}:
                break
            time.sleep(0.05)
        assert status == "passed"
    finally:
        worker.stop()
        worker.close()


def test_worker_waits_when_same_write_lock_is_running(project) -> None:
    conn, _root, project_id, db_path, runs_dir = project
    now = _now()
    conn.execute(
        """
        INSERT INTO runs (
            id, project_id, run_type, target_ref, environment, operator, lock_key,
            params_json, command_text, status, summary_json, output_json, created_at, started_at
        ) VALUES (?, ?, 'pytest', 'busy', 'test', 'qa-user', ?, '{}', '', 'running', '{}', '{}', ?, ?)
        """,
        (
            "busy-write-run",
            project_id,
            f"{project_id}:test:write",
            now,
            now,
        ),
    )
    conn.commit()
    queued = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=["tests/test_demo.py"],
        markers="stateful",
    )
    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    try:
        assert worker.run_once() is False
    finally:
        worker.close()
    assert runner_service.get_run(conn, queued.id).status == "queued"
