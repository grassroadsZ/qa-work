"""泳道 C Web 入口测试：页面、HTMX 搜索、表单、SSE 与报告下载。"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.db import connect, init_db
from qaw.interfaces.web.app import create_app
from qaw.models import EnvironmentConfig, ProjectConfig

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _seed_project(db_path: Path, root_path: Path) -> None:
    config = ProjectConfig(
        id="demo",
        name="演示项目",
        environments={"test": EnvironmentConfig()},
    )
    conn = connect(db_path)
    try:
        init_db(conn)
        with conn:
            conn.execute(
                """
                INSERT INTO projects (
                    id, name, root_path, adapter_type, config_json, last_synced_at, created_at
                ) VALUES (?, ?, ?, ?, ?, NULL, ?)
                """,
                (
                    config.id,
                    config.name,
                    str(root_path),
                    "generic_pytest",
                    config.model_dump_json(),
                    _now(),
                ),
            )
    finally:
        conn.close()


def _seed_recipe(db_path: Path) -> str:
    params = [
        {
            "name": "amount",
            "label": "订单金额",
            "type": "number",
            "default": 100,
            "required": True,
            "min": 1,
        },
        {"name": "note", "label": "备注", "type": "string", "required": False},
    ]
    conn = connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO recipes (
                    id, project_id, name, category, description, exec_type, entrypoint,
                    allowed_envs, params_schema, output_spec, is_dangerous, source_file, updated_at
                ) VALUES (?, 'demo', ?, 'seed', ?, 'python_script', 'scripts/seed.py',
                          ?, ?, '{}', 0, '.qaw/recipes/seed.yaml', ?)
                """,
                (
                    "demo-seed",
                    "演示造数",
                    "演示 Recipe",
                    json.dumps(["test"]),
                    json.dumps(params, ensure_ascii=False),
                    _now(),
                ),
            )
    finally:
        conn.close()
    return "demo-seed"


def _seed_finished_run(db_path: Path, log_path: Path) -> str:
    log_path.write_text("收集 1 个用例\n1 passed in 0.01s\n", encoding="utf-8")
    run_id = "run-finished"
    conn = connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO runs (
                    id, project_id, run_type, target_ref, environment, operator, lock_key,
                    params_json, command_text, status, summary_json, output_json, log_path,
                    created_at, started_at, finished_at
                ) VALUES (?, 'demo', 'pytest', 'tests/api', 'test', 'local', NULL,
                          '{}', 'python -m pytest tests/api', 'passed',
                          ?, '{}', ?, ?, ?, ?)
                """,
                (
                    run_id,
                    json.dumps(
                        {"total": 1, "passed": 1, "failed": 0, "skipped": 0, "error": 0,
                         "duration_ms": 10}
                    ),
                    str(log_path),
                    _now(),
                    _now(),
                    _now(),
                ),
            )
            conn.execute(
                """
                INSERT INTO run_case_results (
                    run_id, nodeid, outcome, duration_ms, failure_kind, error_summary,
                    assertions_log, http_trace_json
                ) VALUES (?, 'tests/api/test_order.py::test_create', 'passed', 10, NULL, '', '[]', '[]')
                """,
                (run_id,),
            )
    finally:
        conn.close()
    return run_id


def _seed_endpoint_and_case(db_path: Path, root_path: Path) -> tuple[str, str]:
    conn = connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO api_snapshots (
                    id, project_id, source_type, version_label, raw_sha256,
                    endpoint_count, diff_summary, created_at
                ) VALUES ('snap-demo', 'demo', 'openapi_file', 'v1', 'sha', 1, '{}', ?)
                """,
                (_now(),),
            )
            conn.execute(
                """
                INSERT INTO endpoints (
                    id, project_id, snapshot_id, method, path, folder, summary,
                    request_schema, response_schema, required_fields, tags_json, change_status
                ) VALUES (?, 'demo', 'snap-demo', 'POST', '/api/v1/orders', '订单', '创建订单',
                          ?, '{"type": "object"}', '["amount"]', '[]', 'added')
                """,
                (
                    "ep-demo",
                    json.dumps(
                        {"type": "object", "properties": {"amount": {"type": "number"}}}
                    ),
                ),
            )
            conn.execute(
                """
                INSERT INTO case_items (
                    id, project_id, nodeid, file_path, line_no, module_path, module_label,
                    title, expected, notes, markers_json, fixtures_json, called_methods,
                    assertions_json, linked_endpoints, file_sha256, last_status, flaky_score,
                    updated_at
                ) VALUES ('case-demo', 'demo', 'tests/api/test_order.py::test_create',
                          'tests/api/test_order.py', 1, 'tests/api', '订单', '创建订单成功',
                          '订单状态为 CREATED', '', '["smoke"]', '["client"]',
                          '["order_service.create"]',
                          '[{"expr": "data.status == 2", "message": "状态必须为 2"}]',
                          '["/api/v1/orders"]', 'sha', 'passed', 0.0, ?)
                """,
                (_now(),),
            )
    finally:
        conn.close()
    target = root_path / "tests" / "api" / "test_order.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "def test_create():\n    assert True\n",
        encoding="utf-8",
    )
    return "ep-demo", "case-demo"


@pytest.fixture()
def client(tmp_path: Path):
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    _seed_project(cfg.db_path, tmp_path)
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as test_client:
        yield test_client, cfg


def test_five_pages_return_200(client) -> None:
    test_client, _ = client
    expected = {
        "/": "仪表盘",
        "/endpoints": "接口契约与覆盖",
        "/cases": "用例语义树",
        "/recipes": "造数与工具中心",
        "/runs": "执行台与报告",
    }
    for path, marker in expected.items():
        response = test_client.get(path)
        assert response.status_code == 200, path
        assert marker in response.text


def test_case_module_tree_filters_htmx_and_sync_button(client) -> None:
    test_client, cfg = client
    _seed_endpoint_and_case(cfg.db_path, cfg.data_dir.parent)

    response = test_client.get("/cases")
    assert response.status_code == 200
    assert 'module=tests/api' in response.text
    assert 'name="module" value="tests/api"' not in response.text
    assert "同步索引" in response.text

    response = test_client.get(
        "/cases",
        params={"module": "tests/api"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert 'data-module="tests/api"' in response.text
    assert "创建订单成功" in response.text
    assert "同步索引" not in response.text
    assert 'title="tests/api/test_order.py::test_create">test_create</code>' in response.text
    assert "订单 · 第 1 行" in response.text

    response = test_client.get(
        "/cases",
        headers={"HX-Request": "true", "HX-History-Restore-Request": "true"},
    )
    assert "<html" in response.text
    assert "同步索引" in response.text

    target = cfg.data_dir.parent / "tests" / "api" / "test_order.py"
    target.write_text(
        'def test_create():\n    """同步后的订单标题。"""\n    assert True\n',
        encoding="utf-8",
    )

    response = test_client.post(
        "/index/sync",
        data={"next": "/cases"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"].startswith("/cases?synced=")
    listing = test_client.get(response.headers["location"])
    assert "索引同步完成" in listing.text
    assert "同步后的订单标题。" in listing.text

    response = test_client.get("/")
    assert "同步索引" in response.text
    response = test_client.post("/index/sync", data={"next": "/"})
    assert response.url.path == "/"
    assert "索引同步完成" in response.text


def test_case_pagination_preserves_filters_and_returns_from_last_page(client) -> None:
    test_client, cfg = client
    _seed_endpoint_and_case(cfg.db_path, cfg.data_dir.parent)
    conn = connect(cfg.db_path)
    try:
        original = conn.execute("SELECT * FROM case_items WHERE id = 'case-demo'").fetchone()
        with conn:
            conn.execute(
                f"INSERT INTO case_items VALUES ({', '.join('?' for _ in original)})",
                ("case-second", *tuple(original)[1:]),
            )
    finally:
        conn.close()

    response = test_client.get(
        "/cases",
        params={"q": "订单", "module": "tests/api", "marker": "smoke", "status": "passed",
                "limit": 1, "offset": 1},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert "← 上一页" in response.text
    assert "下一页 →" not in response.text
    assert "module=tests/api&amp;marker=smoke&amp;status=passed&amp;limit=1&amp;offset=0" in response.text
    assert 'hx-target="#case-workspace"' in response.text


def test_project_and_operator_cookie_switch(client) -> None:
    test_client, _ = client
    response = test_client.post(
        "/project/switch",
        data={"project_id": "demo", "next": "/"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.cookies.get("qaw_project") == "demo"

    response = test_client.post(
        "/operator",
        data={"operator": "alice", "next": "/"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.cookies.get("qaw_operator") == "alice"
    assert 'value="alice"' in test_client.get("/").text


def test_htmx_search_returns_partial(client) -> None:
    test_client, _ = client
    response = test_client.get(
        "/cases",
        params={"q": "order"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert "用例卡片" in response.text
    assert "<html" not in response.text

    response = test_client.get(
        "/endpoints",
        params={"q": "orders"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert "接口列表" in response.text
    assert "<html" not in response.text


def test_case_selection_targets_prefill_runs_form(client) -> None:
    test_client, _ = client
    response = test_client.get(
        "/runs",
        params={"targets": ["tests/api/test_a.py::test_a", "tests/api/test_b.py::test_b"], "new": "1"},
    )
    assert response.status_code == 200
    assert "tests/api/test_a.py::test_a" in response.text
    assert "tests/api/test_b.py::test_b" in response.text
    assert "来自用例选择" in response.text


def test_upload_import_endpoint_and_search(client) -> None:
    test_client, _ = client
    fixture = FIXTURE_DIR / "sample_apifox_openapi.json"
    response = test_client.post(
        "/endpoints/import",
        data={"version_label": "v1.0.0", "file_path": ""},
        files={"file": ("openapi.json", fixture.read_bytes(), "application/json")},
        follow_redirects=False,
    )
    assert response.status_code == 303
    listing = test_client.get("/endpoints", params={"q": "orders"})
    assert listing.status_code == 200
    assert "/api/v1/orders" in listing.text


def test_endpoint_and_case_detail_pages(client) -> None:
    test_client, cfg = client
    _seed_project_root = Path(cfg.db_path).parent.parent
    endpoint_id, case_id = _seed_endpoint_and_case(cfg.db_path, _seed_project_root)
    endpoint_page = test_client.get("/endpoints/detail", params={"endpoint_id": endpoint_id})
    assert endpoint_page.status_code == 200
    assert "/api/v1/orders" in endpoint_page.text
    assert "amount" in endpoint_page.text

    case_page = test_client.get(f"/cases/{case_id}")
    assert case_page.status_code == 200
    assert "创建订单成功" in case_page.text
    assert "def test_create()" in case_page.text


def test_recipe_param_form_and_submit(client) -> None:
    test_client, cfg = client
    recipe_id = _seed_recipe(cfg.db_path)
    page = test_client.get(f"/recipes/{recipe_id}")
    assert page.status_code == 200
    assert 'name="amount"' in page.text
    assert 'name="note"' in page.text

    response = test_client.post(
        f"/recipes/{recipe_id}/run",
        data={"env": "test", "amount": "188", "note": "hello"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/runs/")
    detail = test_client.get(location)
    assert detail.status_code == 200
    assert "排队中" in detail.text


def test_recipe_category_headings_match_chinese_filter_labels(client) -> None:
    test_client, cfg = client
    recipe_id = _seed_recipe(cfg.db_path)
    conn = connect(cfg.db_path)
    try:
        for category, label in {"seed": "造数", "cleanup": "清理", "probe": "探测", "flow": "流程"}.items():
            with conn:
                conn.execute("UPDATE recipes SET category = ? WHERE id = ?", (category, recipe_id))
            response = test_client.get("/recipes", params={"category": category})
            assert response.status_code == 200
            assert f"<h2>{label}</h2>" in response.text
            assert f"<h2>{category}</h2>" not in response.text
    finally:
        conn.close()


def test_recipe_registry_sync_button(client) -> None:
    test_client, _ = client
    response = test_client.post("/recipes/sync", follow_redirects=False)
    assert response.status_code == 303
    page = test_client.get(response.headers["location"])
    assert page.status_code == 200
    assert "Recipe 同步完成" in page.text


def test_sse_stream_headers_and_terminal_run(client) -> None:
    test_client, cfg = client
    run_id = _seed_finished_run(cfg.db_path, cfg.runs_dir / "run-finished.log")
    response = test_client.get(f"/runs/{run_id}/events")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "1 passed in 0.01s" in response.text
    assert "event: done" in response.text


def test_markdown_report_download(client) -> None:
    test_client, cfg = client
    run_id = _seed_finished_run(cfg.db_path, cfg.runs_dir / "run-finished.log")
    response = test_client.get(f"/runs/{run_id}/report.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "attachment" in response.headers["content-disposition"]
    assert "# 测试报告" in response.text
