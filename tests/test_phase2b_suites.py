"""Phase 2B 2.4 无代码编排套件（suites）测试。

覆盖：套件 CRUD 与步骤校验正反例、按序执行（真实 Worker 驱动，
样本仓库一律用 tests/fixtures/sample_repo 的副本，绝不写夹具本身）、
失败步骤中断与 stop_on_fail=False 继续、等待超时、Web 页面与
“存为套件”、CLI 子应用与 MCP 注册函数。全部测试只用 /tmp 下的
临时数据目录。
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError, recipe_service, runner_service, suite_service
from qaw.core.project_service import register_project
from qaw.core.worker import Worker
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as main_app
from qaw.interfaces.cli.suite_cli import suite_app
from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
from qaw.interfaces.web.app import create_app

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
SAMPLE_REPO = FIXTURE_DIR / "sample_repo"
PROJECT_ID = "sample-shop"
PASS_NODEID = "tests/api/order/test_order_create.py::test_create_order_returns_created_status"
FAIL_NODEID = "tests/api/order/test_tmp_fail.py::test_tmp_fail"


def _copy_sample_repo(tmp_path: Path, dirname: str = "repo") -> Path:
    """复制样本仓库夹具并把 python_bin 指到当前解释器（系统 python3 无 pytest）。"""
    repo_copy = tmp_path / dirname
    shutil.copytree(SAMPLE_REPO, repo_copy)
    config_path = repo_copy / ".qaw" / "project.yaml"
    text = config_path.read_text(encoding="utf-8")
    assert "python_bin: python3" in text
    config_path.write_text(
        text.replace("python_bin: python3", f"python_bin: {sys.executable}"),
        encoding="utf-8",
    )
    return repo_copy


def _seed_project(db_path: Path, repo_copy: Path) -> Any:
    """在临时库中挂载样本项目并同步 Recipe，返回已打开的连接。"""
    conn = connect(db_path)
    init_db(conn)
    register_project(conn, str(repo_copy))
    assert recipe_service.sync_recipes(conn, PROJECT_ID) == 1
    return conn


@pytest.fixture()
def env(tmp_path: Path):
    repo_copy = _copy_sample_repo(tmp_path)
    db_path = tmp_path / "data" / "qaw.sqlite"
    conn = _seed_project(db_path, repo_copy)
    runs_dir = tmp_path / "runs"
    try:
        yield {"conn": conn, "repo": repo_copy, "db_path": db_path, "runs_dir": runs_dir}
    finally:
        conn.close()


def _steps_recipe_pytest() -> list[dict[str, Any]]:
    return [
        {"kind": "recipe", "recipe_id": "sample-seed-order", "params": {"amount": 100}},
        {"kind": "pytest", "target": PASS_NODEID, "name": "创建订单"},
    ]


def _create_suite(env, steps: list[dict[str, Any]] | None = None, **kwargs: Any):
    return suite_service.create_suite(
        env["conn"],
        PROJECT_ID,
        name=kwargs.pop("name", "下单全流程"),
        description=kwargs.pop("description", ""),
        environment=kwargs.pop("environment", "test"),
        steps=steps if steps is not None else _steps_recipe_pytest(),
        created_by=kwargs.pop("created_by", "tester"),
    )


def _run_with_worker(env, suite_id: str, **kwargs: Any):
    worker = Worker(env["db_path"], poll_interval=0.01, runs_dir=env["runs_dir"])
    try:
        return suite_service.run_suite(
            env["conn"],
            suite_id,
            operator="tester",
            timeout_seconds=kwargs.pop("timeout_seconds", 120.0),
            drive=worker.run_once,
            **kwargs,
        )
    finally:
        worker.close()


def test_create_list_get_update_delete(env) -> None:
    conn = env["conn"]
    # DESIGN §11.4 旧写法（type/ref/order）入库时归一化为 kind 写法。
    suite = _create_suite(
        env,
        steps=[
            {"order": 1, "type": "recipe", "ref": "sample-seed-order",
             "params": {"amount": 100}, "stop_on_fail": True},
            {"order": 2, "type": "pytest", "ref": PASS_NODEID,
             "params": {}, "stop_on_fail": False},
        ],
    )
    assert suite.id.startswith("suite-")
    assert suite.steps[0] == {
        "kind": "recipe",
        "recipe_id": "sample-seed-order",
        "params": {"amount": 100, "channel_order": ["vx", "zfb"]},
        "name": "sample-seed-order",
        "stop_on_fail": True,
    }
    assert suite.steps[1]["kind"] == "pytest"
    assert suite.steps[1]["target"] == PASS_NODEID
    assert suite.steps[1]["stop_on_fail"] is False

    listed = suite_service.list_suites(conn, PROJECT_ID)
    assert [item.id for item in listed] == [suite.id]

    fetched = suite_service.get_suite(conn, suite.id)
    assert fetched.name == "下单全流程"
    assert fetched.environment == "test"

    updated = suite_service.update_suite(
        conn,
        suite.id,
        name="改名后的套件",
        steps=[{"kind": "pytest", "target": PASS_NODEID}],
    )
    assert updated.name == "改名后的套件"
    assert len(updated.steps) == 1
    assert updated.steps[0]["kind"] == "pytest"

    suite_service.delete_suite(conn, suite.id)
    assert suite_service.list_suites(conn, PROJECT_ID) == []
    with pytest.raises(QawError) as excinfo:
        suite_service.get_suite(conn, suite.id)
    assert excinfo.value.code == "NOT_FOUND"


def test_create_validation_failures(env) -> None:
    conn = env["conn"]
    with pytest.raises(QawError) as excinfo:
        _create_suite(env, steps=[])
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, steps=[{"kind": "recipe", "recipe_id": "missing-recipe"}])
    assert excinfo.value.code == "NOT_FOUND"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, steps=[{"kind": "pytest", "target": "  "}])
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, steps=[{"kind": "unknown", "target": PASS_NODEID}])
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, steps=[{"kind": "pytest"}])
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        _create_suite(
            env,
            steps=[{"kind": "recipe", "recipe_id": "sample-seed-order",
                    "params": {"amount": "not-a-number"}}],
        )
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, environment="prod")
    assert excinfo.value.code == "ENV_FORBIDDEN"

    with pytest.raises(QawError) as excinfo:
        _create_suite(env, name="   ")
    assert excinfo.value.code == "VALIDATION_ERROR"

    with pytest.raises(QawError) as excinfo:
        suite_service.update_suite(conn, "missing", name="x")
    assert excinfo.value.code == "NOT_FOUND"


def test_run_suite_passes_in_order(env) -> None:
    suite = _create_suite(env)
    result = _run_with_worker(env, suite.id)
    assert result.status == "passed"
    assert result.total_steps == 2
    assert result.passed_steps == 2
    assert result.failed_step_index is None
    assert [step.kind for step in result.steps] == ["recipe", "pytest"]
    assert all(step.run_id for step in result.steps)
    assert all(step.status == "passed" for step in result.steps)

    # 顺序保证：第一步的结束时间不晚于第二步的创建时间。
    first = runner_service.get_run(env["conn"], result.steps[0].run_id)
    second = runner_service.get_run(env["conn"], result.steps[1].run_id)
    assert first.finished_at is not None and second.created_at is not None
    assert first.finished_at <= second.created_at
    assert first.output.raw["order_id"] == "ORD-20261206-0001"
    assert second.summary.passed == 1


def _write_failing_test(repo: Path) -> None:
    path = repo / "tests" / "api" / "order" / "test_tmp_fail.py"
    path.write_text("def test_tmp_fail():\n    assert 1 == 2\n", encoding="utf-8")


def test_run_suite_stops_on_failed_step(env) -> None:
    _write_failing_test(env["repo"])
    suite = _create_suite(
        env,
        steps=[
            {"kind": "pytest", "target": FAIL_NODEID},
            {"kind": "pytest", "target": PASS_NODEID},
        ],
    )
    result = _run_with_worker(env, suite.id)
    assert result.status == "failed"
    assert result.failed_step_index == 0
    assert len(result.steps) == 1
    assert result.steps[0].status == "failed"
    assert result.steps[0].run_id is not None
    # 第二步未入队：整库只有失败那一步的一条 run。
    assert len(runner_service.list_runs(env["conn"], PROJECT_ID)) == 1


def test_run_suite_stop_on_fail_false_continues(env) -> None:
    _write_failing_test(env["repo"])
    suite = _create_suite(
        env,
        steps=[
            {"kind": "pytest", "target": FAIL_NODEID, "stop_on_fail": False},
            {"kind": "pytest", "target": PASS_NODEID},
        ],
    )
    result = _run_with_worker(env, suite.id)
    assert result.status == "failed"
    assert result.failed_step_index == 0
    assert len(result.steps) == 2
    assert result.steps[0].status == "failed"
    assert result.steps[1].status == "passed"


def test_run_suite_timeout_without_worker(env) -> None:
    suite = _create_suite(env, steps=[{"kind": "pytest", "target": PASS_NODEID}])
    result = suite_service.run_suite(
        env["conn"], suite.id, operator="tester", timeout_seconds=0.5
    )
    assert result.status == "failed"
    assert result.steps[0].status == "error"
    assert "超时" in result.steps[0].error
    assert result.steps[0].run_id is not None
    assert runner_service.get_run(env["conn"], result.steps[0].run_id).status == "cancelled"
    worker = Worker(env["db_path"], runs_dir=env["runs_dir"])
    try:
        assert worker.run_once() is False
    finally:
        worker.close()


def test_update_environment_revalidates_existing_recipe_steps(env) -> None:
    suite = _create_suite(env)
    with pytest.raises(QawError) as excinfo:
        suite_service.update_suite(env["conn"], suite.id, environment="staging")
    assert excinfo.value.code == "ENV_FORBIDDEN"
    assert suite_service.get_suite(env["conn"], suite.id).environment == "test"


def test_timeout_stops_before_next_step_even_when_continue_is_selected(env) -> None:
    suite = _create_suite(
        env,
        steps=[
            {"kind": "pytest", "target": PASS_NODEID, "stop_on_fail": False},
            {"kind": "pytest", "target": PASS_NODEID},
        ],
    )
    result = suite_service.run_suite(env["conn"], suite.id, timeout_seconds=0.01)
    assert result.status == "failed"
    assert len(result.steps) == 1
    assert len(runner_service.list_runs(env["conn"], PROJECT_ID)) == 1


def test_invalid_pytest_step_is_rejected_before_recipe_runs(env) -> None:
    with pytest.raises(QawError) as excinfo:
        _create_suite(
            env,
            steps=[
                {"kind": "recipe", "recipe_id": "sample-seed-order"},
                {"kind": "pytest", "target": PASS_NODEID, "params": {"markers": ["write"]}},
            ],
        )
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert runner_service.list_runs(env["conn"], PROJECT_ID) == []


@pytest.fixture()
def client(tmp_path: Path):
    repo_copy = _copy_sample_repo(tmp_path)
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    conn = _seed_project(cfg.db_path, repo_copy)
    conn.close()
    app = create_app(cfg, start_worker=False)
    # app.py 的路由接线由总协调人统一完成；测试在此手动挂载套件路由
    # 以验证 suites.py 本身（与接线无关）。
    from qaw.interfaces.web.routes import suites as suites_routes

    app.include_router(suites_routes.router)
    with TestClient(app) as test_client:
        yield test_client, cfg, repo_copy


def _seed_case_row(db_path: Path) -> None:
    conn = connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO case_items (
                    id, project_id, nodeid, file_path, line_no, module_path, module_label,
                    title, expected, notes, markers_json, fixtures_json, called_methods,
                    assertions_json, linked_endpoints, file_sha256, last_status, flaky_score,
                    updated_at
                ) VALUES ('case-demo', 'sample-shop', ?, 'tests/api/order/test_order_create.py',
                          1, 'tests/api/order', '订单', '创建订单成功', '', '', '[]', '[]', '[]',
                          '[]', '[]', 'sha', 'unrun', 0.0, '2026-12-06T00:00:00+00:00')
                """,
                (PASS_NODEID,),
            )
    finally:
        conn.close()


def _seed_suite_via_db(db_path: Path) -> str:
    conn = connect(db_path)
    try:
        suite = suite_service.create_suite(
            conn,
            PROJECT_ID,
            name="Web 套件",
            environment="test",
            steps=_steps_recipe_pytest(),
            created_by="tester",
        )
        return suite.id
    finally:
        conn.close()


def test_web_suites_pages_and_create(client) -> None:
    test_client, _cfg, _repo = client
    response = test_client.get("/suites")
    assert response.status_code == 200
    assert "无代码编排套件" in response.text

    response = test_client.post(
        "/suites",
        data={
            "name": "页面新建套件",
            "environment": "test",
            "description": "页面创建",
            "steps_json": json.dumps(_steps_recipe_pytest(), ensure_ascii=False),
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = test_client.get(response.headers["location"])
    assert detail.status_code == 200
    assert "页面新建套件" in detail.text
    assert "sample-seed-order" in detail.text
    assert PASS_NODEID in detail.text


def test_web_save_cases_as_suite(client) -> None:
    test_client, cfg, _repo = client
    _seed_case_row(cfg.db_path)
    page = test_client.get("/cases")
    assert page.status_code == 200
    assert "存为套件" in page.text

    response = test_client.post(
        "/suites/new",
        data={"targets": [PASS_NODEID], "suite_name": "勾选套件", "environment": "test"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = test_client.get(response.headers["location"])
    assert detail.status_code == 200
    assert "勾选套件" in detail.text
    assert PASS_NODEID in detail.text


def test_web_run_suite_shows_results(client) -> None:
    test_client, cfg, _repo = client
    suite_id = _seed_suite_via_db(cfg.db_path)
    worker = Worker(cfg.db_path, poll_interval=0.01, runs_dir=cfg.runs_dir)
    worker.start_background()
    try:
        response = test_client.post(f"/suites/{suite_id}/run", data={}, follow_redirects=False)
        assert response.status_code == 303
        location = response.headers["location"]
        assert "run_ids=" in location
        detail = test_client.get(location)
        assert detail.status_code == 200
        assert "/runs/" in detail.text
        assert "通过" in detail.text
    finally:
        worker.stop()
        worker.close()


def test_web_suite_wait_keeps_other_requests_responsive(client, monkeypatch) -> None:
    test_client, cfg, _repo = client
    suite_id = _seed_suite_via_db(cfg.db_path)
    entered = threading.Event()
    release = threading.Event()

    def waiting_run(*args, **kwargs):
        entered.set()
        release.wait(1)
        return suite_service.SuiteRunResult(suite_id=suite_id, project_id=PROJECT_ID)

    monkeypatch.setattr(suite_service, "run_suite", waiting_run)

    async def scenario():
        import httpx

        transport = httpx.ASGITransport(app=test_client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as session:
            operation = asyncio.create_task(session.post(f"/suites/{suite_id}/run"))
            try:
                while not entered.is_set():
                    await asyncio.sleep(0.001)
                response = await session.get("/static/app.css")
                assert response.status_code == 200
                assert not operation.done()
            finally:
                release.set()
                await operation

    asyncio.run(scenario())


def test_cli_suite_commands(tmp_path: Path) -> None:
    repo_copy = _copy_sample_repo(tmp_path)
    data_dir = tmp_path / "cli-data"
    env_vars = {"QAW_DATA_DIR": str(data_dir)}
    runner = CliRunner()
    added = runner.invoke(main_app, ["project", "add", str(repo_copy), "--json"], env=env_vars)
    assert added.exit_code == 0, added.output
    synced = runner.invoke(
        main_app, ["recipe", "sync", PROJECT_ID, "--json"], env=env_vars
    )
    assert synced.exit_code == 0

    steps_json = json.dumps(_steps_recipe_pytest(), ensure_ascii=False)
    created = runner.invoke(
        suite_app,
        ["create", PROJECT_ID, "--name", "CLI 套件", "--env", "test",
         "--steps", steps_json, "--json"],
        env=env_vars,
    )
    assert created.exit_code == 0, created.output
    suite_id = json.loads(created.output)["id"]

    listed = runner.invoke(suite_app, ["list", PROJECT_ID, "--json"], env=env_vars)
    assert listed.exit_code == 0
    assert [item["id"] for item in json.loads(listed.output)] == [suite_id]

    shown = runner.invoke(suite_app, ["show", suite_id], env=env_vars)
    assert shown.exit_code == 0
    assert "CLI 套件" in shown.output

    run = runner.invoke(suite_app, ["run", suite_id, "--json"], env=env_vars)
    assert run.exit_code == 0, run.output
    assert json.loads(run.output)["status"] == "passed"

    bad = runner.invoke(
        suite_app,
        ["create", PROJECT_ID, "--name", "坏套件", "--env", "test",
         "--steps", '[{"kind": "recipe", "recipe_id": "missing"}]', "--json"],
        env=env_vars,
    )
    assert bad.exit_code == 1
    assert json.loads(bad.output)["error"]["code"] == "NOT_FOUND"

    deleted = runner.invoke(suite_app, ["delete", suite_id, "--json"], env=env_vars)
    assert deleted.exit_code == 0
    assert json.loads(deleted.output)["deleted"] is True


def _tool_payload(result: Any) -> dict[str, Any]:
    """FastMCP call_tool 可能直接返回 dict，也可能返回
    (内容块列表, 结构化 dict) 元组或内容块列表。"""
    if isinstance(result, dict):
        return result
    if isinstance(result, tuple):
        for item in result:
            if isinstance(item, dict):
                return item
        result = result[0]
    blocks = list(result)
    assert blocks, "MCP 工具返回为空"
    text = getattr(blocks[0], "text", "")
    return json.loads(text)


def test_mcp_suite_tools_register_and_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("mcp")
    from mcp.server.fastmcp import FastMCP

    repo_copy = _copy_sample_repo(tmp_path)
    data_dir = tmp_path / "mcp-data"
    db_path = data_dir / "qaw.sqlite"
    conn = _seed_project(db_path, repo_copy)
    suite = suite_service.create_suite(
        conn,
        PROJECT_ID,
        name="MCP 套件",
        environment="test",
        steps=_steps_recipe_pytest(),
        created_by="tester",
    )
    conn.close()
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))

    mcp = FastMCP("test-suites")
    register_suite_tools(mcp)
    assert set(SUITE_TOOL_NAMES) == {"list_suites", "run_suite"}
    tools = asyncio.run(mcp.list_tools())
    assert set(SUITE_TOOL_NAMES) <= {tool.name for tool in tools}

    listed = _tool_payload(
        asyncio.run(mcp.call_tool("list_suites", {"project_id": PROJECT_ID}))
    )
    assert listed["ok"] is True
    assert [item["id"] for item in listed["data"]] == [suite.id]

    worker = Worker(db_path, poll_interval=0.01, runs_dir=data_dir / "runs")
    worker.start_background()
    try:
        run_result = _tool_payload(
            asyncio.run(
                mcp.call_tool("run_suite", {"suite_id": suite.id, "operator": "mcp"})
            )
        )
    finally:
        worker.stop()
        worker.close()
    assert run_result["ok"] is True
    assert run_result["data"]["status"] == "passed"
    assert run_result["data"]["total_steps"] == 2
