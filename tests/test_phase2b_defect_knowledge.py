"""Phase 2B 2.5 线：缺陷归因与知识库 Web 页面、回归重跑、Bug 草稿与 Playbooks 测试。

只用 /tmp 下的临时数据目录与 tests/fixtures/sample_repo 的副本，绝不写夹具本身。
app.py 的统一接线由总协调人负责，本文件测试内显式挂载 defects / knowledge 路由。
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core.defect_service import create_defect_from_run
from qaw.core.knowledge_service import save_knowledge
from qaw.db import connect, init_db
from qaw.interfaces.web.app import create_app
from qaw.interfaces.web.routes import defects as defects_routes
from qaw.interfaces.web.routes import knowledge as knowledge_routes
from qaw.models import EnvironmentConfig, ProjectConfig

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parent.parent
PLAYBOOKS = [
    "triage_failure.md",
    "create_case_from_endpoint.md",
    "sync_apifox_and_fill_gaps.md",
]

CONN_NODEID = "tests/test_fail.py::test_connection_error"
OTHER_NODEID = "tests/test_fail.py::test_other"
ASSERT_NODEID = "tests/test_fail.py::test_bad_assert"
LONE_NODEID = "tests/test_lone.py::test_lone"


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


def _insert_run_case(conn, run_id: str, nodeid: str, outcome: str, failure_kind, error: str) -> None:
    conn.execute(
        """
        INSERT INTO run_case_results (
            run_id, nodeid, outcome, duration_ms, failure_kind, error_summary,
            assertions_log, http_trace_json
        ) VALUES (?, ?, ?, 10, ?, ?, '[]', '[]')
        """,
        (run_id, nodeid, outcome, failure_kind, error),
    )


def _insert_case_item(conn, nodeid: str, line_no: int) -> None:
    conn.execute(
        """
        INSERT INTO case_items (
            id, project_id, nodeid, file_path, line_no, module_path, title, file_sha256, updated_at
        ) VALUES (?, 'demo', ?, 'tests/test_fail.py', ?, 'tests', ?, 'sha', ?)
        """,
        (f"demo::{nodeid}", nodeid, line_no, f"用例 {nodeid}", _now()),
    )


def _seed_runs_defects_knowledge(db_path: Path) -> dict[str, str]:
    conn = connect(db_path)
    try:
        summary = json.dumps(
            {"total": 3, "passed": 1, "failed": 2, "skipped": 0, "error": 0, "duration_ms": 10}
        )
        with conn:
            conn.execute(
                """
                INSERT INTO runs (
                    id, project_id, run_type, target_ref, environment, operator, lock_key,
                    params_json, command_text, status, summary_json, output_json, log_path,
                    created_at, started_at, finished_at
                ) VALUES ('run-failed', 'demo', 'pytest', 'tests/test_fail.py', 'test', 'local',
                          NULL, '{}', 'python -m pytest tests/test_fail.py', 'failed',
                          ?, '{}', NULL, ?, ?, ?)
                """,
                (summary, _now(), _now(), _now()),
            )
            conn.execute(
                """
                INSERT INTO runs (
                    id, project_id, run_type, target_ref, environment, operator, lock_key,
                    params_json, command_text, status, summary_json, output_json, log_path,
                    created_at, started_at, finished_at
                ) VALUES ('run-lone', 'demo', 'pytest', 'tests/test_lone.py', 'test', 'local',
                          NULL, '{}', 'python -m pytest tests/test_lone.py', 'failed',
                          ?, '{}', NULL, ?, ?, ?)
                """,
                (
                    json.dumps(
                        {"total": 1, "passed": 0, "failed": 1, "skipped": 0,
                         "error": 0, "duration_ms": 5}
                    ),
                    _now(),
                    _now(),
                    _now(),
                ),
            )
        _insert_run_case(
            conn, "run-failed", CONN_NODEID, "failed", "env_block", "connection refused"
        )
        _insert_run_case(conn, "run-failed", OTHER_NODEID, "passed", None, "")
        _insert_run_case(
            conn, "run-failed", ASSERT_NODEID, "failed", "assertion_fail", "assert 1 == 2"
        )
        _insert_run_case(conn, "run-lone", LONE_NODEID, "failed", "assertion_fail", "assert 1 == 2")
        _insert_case_item(conn, CONN_NODEID, 1)
        _insert_case_item(conn, OTHER_NODEID, 4)
        _insert_case_item(conn, ASSERT_NODEID, 7)
        conn.commit()

        env_defect = create_defect_from_run(
            conn, "demo", run_id="run-failed", nodeid=CONN_NODEID, operator="qa-user"
        )
        bug_defect = create_defect_from_run(
            conn, "demo", run_id="run-failed", nodeid=ASSERT_NODEID, operator="qa-user"
        )
        lone_defect = create_defect_from_run(
            conn, "demo", run_id="run-lone", nodeid=LONE_NODEID, operator="qa-user"
        )
        assert env_defect.category == "env_block"
        assert bug_defect.category == "bug"
        save_knowledge(
            conn,
            "demo",
            topic="env_quirk",
            title="测试环境偶发连接超时",
            content_md="首次连接 staging 网关可能超时，重试一次即可。",
            tags=["env", "timeout"],
            verified_by="qa-user",
        )
        save_knowledge(
            conn,
            "demo",
            topic="business_rule",
            title="订单金额必须大于零",
            content_md="创建订单前校验 amount > 0。",
            tags=["order"],
            verified_by="qa-user",
        )
        return {
            "env_defect_id": env_defect.id,
            "bug_defect_id": bug_defect.id,
            "lone_defect_id": lone_defect.id,
        }
    finally:
        conn.close()


@pytest.fixture()
def web_client(tmp_path: Path):
    # 用 sample_repo 的副本做项目根目录，绝不写夹具本身。
    repo_copy = tmp_path / "sample_repo"
    shutil.copytree(FIXTURE_DIR / "sample_repo", repo_copy)
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    _seed_project(cfg.db_path, repo_copy)
    app = create_app(cfg, start_worker=False)
    app.include_router(defects_routes.router)
    app.include_router(knowledge_routes.router)
    with TestClient(app) as test_client:
        ids = _seed_runs_defects_knowledge(cfg.db_path)
        yield test_client, cfg, ids


def test_defects_and_knowledge_pages_return_200(web_client) -> None:
    test_client, _cfg, _ids = web_client
    defects = test_client.get("/defects")
    assert defects.status_code == 200
    assert "缺陷归因" in defects.text
    assert "生成 Bug 草稿" in defects.text
    assert CONN_NODEID in defects.text
    assert ASSERT_NODEID in defects.text

    knowledge = test_client.get("/knowledge")
    assert knowledge.status_code == 200
    assert "知识库" in knowledge.text
    assert "测试环境偶发连接超时" in knowledge.text
    assert "订单金额必须大于零" in knowledge.text


def test_defects_filter_by_category_and_status(web_client) -> None:
    test_client, _cfg, _ids = web_client
    response = test_client.get("/defects", params={"category": "env_block"})
    assert response.status_code == 200
    assert CONN_NODEID in response.text
    assert ASSERT_NODEID not in response.text

    response = test_client.get("/defects", params={"category": "bug"})
    assert response.status_code == 200
    assert ASSERT_NODEID in response.text
    assert CONN_NODEID not in response.text

    response = test_client.get("/defects", params={"status": "open"})
    assert response.status_code == 200
    assert CONN_NODEID in response.text

    response = test_client.get("/defects", params={"status": "fixed"})
    assert response.status_code == 200
    assert CONN_NODEID not in response.text
    assert ASSERT_NODEID not in response.text


def test_defect_detail_shows_evidence_root_cause_regression_and_report_link(web_client) -> None:
    test_client, _cfg, ids = web_client
    response = test_client.get(f"/defects/{ids['env_defect_id']}")
    assert response.status_code == 200
    assert "环境阻塞" in response.text
    assert "执行摘要" in response.text
    assert "回归清单" in response.text
    assert OTHER_NODEID in response.text
    assert "暂未填写根因分析" in response.text
    assert "/runs/run-failed/report.md" in response.text
    assert "一键重跑回归清单" in response.text


@pytest.mark.parametrize(
    ("defect_key", "targets"),
    [
        ("env_defect_id", [CONN_NODEID, OTHER_NODEID, ASSERT_NODEID]),
        ("lone_defect_id", [LONE_NODEID]),
    ],
)
def test_regression_rerun_enqueues_run_only(web_client, defect_key, targets) -> None:
    test_client, cfg, ids = web_client
    response = test_client.post(
        f"/defects/{ids[defect_key]}/rerun",
        data={"env": "test"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"].startswith("/runs/")
    run_id = response.headers["location"].removeprefix("/runs/")
    detail = test_client.get(response.headers["location"])
    assert detail.status_code == 200
    conn = connect(cfg.db_path)
    try:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["status"] == "queued"
    assert row["run_type"] == "pytest"
    assert json.loads(row["params_json"])["targets"] == targets


@pytest.mark.parametrize("stored_targets", [[], [OTHER_NODEID, ASSERT_NODEID]])
def test_regression_rerun_includes_original_for_legacy_defects(web_client, stored_targets) -> None:
    test_client, cfg, ids = web_client
    conn = connect(cfg.db_path)
    try:
        with conn:
            conn.execute(
                "UPDATE defects SET regression_list = ? WHERE id = ?",
                (json.dumps(stored_targets), ids["env_defect_id"]),
            )
        page = test_client.get(f"/defects/{ids['env_defect_id']}")
        assert page.status_code == 200
        assert "一键重跑回归清单" in page.text
        response = test_client.post(
            f"/defects/{ids['env_defect_id']}/rerun",
            data={"env": "test"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        run_id = response.headers["location"].removeprefix("/runs/")
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        assert row["status"] == "queued"
        assert json.loads(row["params_json"])["targets"] == [CONN_NODEID, *stored_targets]
    finally:
        conn.close()


@pytest.mark.parametrize("outcome", ["passed", "skipped"])
def test_create_defect_rejects_non_failed_outcomes(web_client, outcome) -> None:
    test_client, cfg, _ids = web_client
    conn = connect(cfg.db_path)
    try:
        with conn:
            conn.execute(
                "UPDATE run_case_results SET outcome = ? WHERE run_id = ? AND nodeid = ?",
                (outcome, "run-failed", OTHER_NODEID),
            )
        before = conn.execute("SELECT COUNT(*) FROM defects").fetchone()[0]
        response = test_client.post(
            "/defects/from-run",
            data={"run_id": "run-failed", "nodeid": OTHER_NODEID},
            follow_redirects=False,
        )
        assert response.status_code == 400
        assert "只有失败或错误的用例结果才能生成缺陷草稿" in response.text
        assert conn.execute("SELECT COUNT(*) FROM defects").fetchone()[0] == before
    finally:
        conn.close()


def test_create_defect_from_run_via_web(web_client) -> None:
    test_client, _cfg, _ids = web_client
    response = test_client.post(
        "/defects/from-run",
        data={"run_id": "run-lone", "nodeid": LONE_NODEID, "title": "孤例失败复核"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"].startswith("/defects/")
    detail = test_client.get(response.headers["location"])
    assert detail.status_code == 200
    assert "孤例失败复核" in detail.text
    assert "执行摘要" in detail.text
    assert "/runs/run-lone/report.md" in detail.text


def test_knowledge_search_by_keyword_and_topic(web_client) -> None:
    test_client, _cfg, _ids = web_client
    response = test_client.get("/knowledge", params={"q": "网关"})
    assert response.status_code == 200
    assert "测试环境偶发连接超时" in response.text
    assert "订单金额必须大于零" not in response.text

    response = test_client.get("/knowledge", params={"topic": "business_rule"})
    assert response.status_code == 200
    assert "订单金额必须大于零" in response.text
    assert "测试环境偶发连接超时" not in response.text


def test_knowledge_create_and_edit_via_web(web_client) -> None:
    test_client, _cfg, _ids = web_client
    response = test_client.post(
        "/knowledge",
        data={
            "topic": "defect_pattern",
            "title": "订单接口偶发 500",
            "content_md": "重试后恢复，疑似下游超时。",
            "tags": "order, flaky",
            "verified_by": "qa-user",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    listing = test_client.get("/knowledge", params={"q": "偶发 500"})
    assert listing.status_code == 200
    assert "订单接口偶发 500" in listing.text

    # 同主题同标题再次保存应更新原条目（服务层 upsert 语义）。
    response = test_client.post(
        "/knowledge",
        data={
            "topic": "defect_pattern",
            "title": "订单接口偶发 500",
            "content_md": "已确认是下游超时，重试两次可恢复。",
            "tags": "order",
            "verified_by": "qa-lead",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    listing = test_client.get("/knowledge", params={"q": "偶发 500"})
    assert "已确认是下游超时" in listing.text


def test_playbooks_exist_with_input_output_schema() -> None:
    playbooks_dir = REPO_ROOT / "qaw" / "playbooks"
    for name in PLAYBOOKS:
        path = playbooks_dir / name
        assert path.is_file(), name
        text = path.read_text(encoding="utf-8")
        assert "## Input Schema" in text, name
        assert "## Output Schema" in text, name


def test_invalid_inputs_return_chinese_errors(web_client) -> None:
    test_client, _cfg, _ids = web_client
    cases = [
        ("get", "/defects?category=not_a_category", "缺陷分类必须是"),
        ("get", "/defects/defect-does-not-exist", "缺陷不存在"),
        ("get", "/knowledge?topic=not_a_topic", "topic 必须是"),
        ("get", "/knowledge?edit_id=entry-does-not-exist", "知识条目不存在"),
    ]
    for _method, path, marker in cases:
        response = test_client.get(path)
        assert response.status_code in {400, 404}, path
        assert marker in response.text, path

    response = test_client.post(
        "/defects/from-run", data={"run_id": "run-failed", "nodeid": ""}, follow_redirects=False
    )
    assert response.status_code == 400
    assert "nodeid" in response.text

    response = test_client.post(
        "/defects/from-run",
        data={"run_id": "run-does-not-exist", "nodeid": CONN_NODEID},
        follow_redirects=False,
    )
    assert response.status_code == 404
    assert "执行记录不存在" in response.text

    response = test_client.post(
        "/knowledge",
        data={"topic": "env_quirk", "title": "  ", "content_md": "空标题不应写入",
              "tags": "", "verified_by": "qa-user"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "标题不能为空" in response.text

    response = test_client.post(
        "/knowledge",
        data={"topic": "not_a_topic", "title": "非法主题", "content_md": "不应写入",
              "tags": "", "verified_by": "qa-user"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "topic 必须是" in response.text
