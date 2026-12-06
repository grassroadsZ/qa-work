"""泳道 B 缺陷归因、报告导出与知识库测试。"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from qaw.adapters.base import FakeProjectAdapter
from qaw.core import runner_service
from qaw.core.defect_service import create_defect_from_run, export_run_report_md
from qaw.core.errors import VALIDATION_ERROR, QawError
from qaw.core.knowledge_service import query_knowledge, save_knowledge
from qaw.core.worker import Worker
from qaw.db import connect, init_db


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_config(project_id: str) -> dict[str, Any]:
    return {
        "project": {
            "id": project_id,
            "name": "泳道B缺陷示例",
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
            }
        },
        "gates": {
            "ruff_enabled": False,
            "collect_only": False,
            "forbid_raw_sleep": False,
            "require_docstring_title": False,
            "require_assertion": False,
        },
    }


def _make_project(tmp_path: Path, *, project_id: str = "lane-b-defect-demo") -> tuple[Any, Path, str, Path, Path]:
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


def _insert_case_item(
    conn: Any,
    project_id: str,
    *,
    nodeid: str,
    file_path: str,
    line_no: int,
) -> None:
    conn.execute(
        """
        INSERT INTO case_items (
            id, project_id, nodeid, file_path, line_no, module_path, title, file_sha256, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"{project_id}::{nodeid}",
            project_id,
            nodeid,
            file_path,
            line_no,
            "tests",
            f"用例 {nodeid}",
            "test-sha",
            _now(),
        ),
    )
    conn.commit()


def _run_pytest_file(
    conn: Any,
    project_id: str,
    db_path: Path,
    runs_dir: Path,
    target: str,
) -> tuple[str, Any]:
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env="test",
        targets=[target],
        operator="qa-user",
    )
    worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
    try:
        assert worker.run_once() is True
    finally:
        worker.close()
    return run.id, runner_service.get_run(conn, run.id)


@pytest.fixture(autouse=True)
def fake_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_service, "_load_adapter", lambda row: FakeProjectAdapter())


def test_create_defect_and_export_report_with_redacted_evidence(tmp_path: Path) -> None:
    conn, root, project_id, db_path, runs_dir = _make_project(tmp_path)
    try:
        _write_test_file(
            root,
            "tests/test_fail.py",
            (
                "def test_connection_error():\n"
                "    raise ConnectionError('connection refused')\n\n"
                "def test_other():\n"
                "    assert True\n"
            ),
        )
        run_id, detail = _run_pytest_file(
            conn,
            project_id,
            db_path,
            runs_dir,
            "tests/test_fail.py",
        )
        assert detail.status == "failed"
        failed = next(item for item in detail.case_results if item.outcome == "failed")
        assert failed.nodeid == "tests/test_fail.py::test_connection_error"
        other = next(item for item in detail.case_results if item.outcome == "passed")

        http_trace = [
            {
                "method": "POST",
                "url": "/api/v1/login",
                "status_code": 200,
                "duration_ms": 12,
                "req_preview": "Authorization: Bearer secret-token-123",
                "resp_preview": '{"ok": true}',
            }
        ]
        conn.execute(
            """
            UPDATE run_case_results
            SET http_trace_json = ?, assertions_log = ?
            WHERE run_id = ? AND nodeid = ?
            """,
            (
                json.dumps(http_trace, ensure_ascii=False),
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
                run_id,
                failed.nodeid,
            ),
        )
        conn.commit()
        _insert_case_item(
            conn,
            project_id,
            nodeid=failed.nodeid,
            file_path="tests/test_fail.py",
            line_no=1,
        )
        _insert_case_item(
            conn,
            project_id,
            nodeid=other.nodeid,
            file_path="tests/test_fail.py",
            line_no=4,
        )

        defect = create_defect_from_run(
            conn,
            project_id,
            run_id=run_id,
            nodeid=failed.nodeid,
            operator="qa-user",
        )
        assert defect.category == "env_block"
        assert defect.run_id == run_id
        assert defect.nodeid == failed.nodeid
        assert "用例执行失败" in defect.title
        assert defect.regression_list == [failed.nodeid, other.nodeid]
        assert "## 执行摘要" in defect.evidence_md
        assert "## 失败断言" in defect.evidence_md
        assert "## HTTP 轨迹（已脱敏）" in defect.evidence_md
        assert "## 错误摘要" in defect.evidence_md
        assert "| `data.status == 2` | 失败 | 1 | 状态必须为 2 |" in defect.evidence_md
        assert "***REDACTED***" in defect.evidence_md
        assert "secret-token-123" not in defect.evidence_md

        report = export_run_report_md(conn, run_id)
        assert report.startswith("# 测试报告：")
        assert "- 环境：test" in report
        assert "- 操作人：qa-user" in report
        assert "## 执行汇总" in report
        assert "| 总数 | 通过 | 失败 | 跳过 | 错误 | 耗时(ms) |" in report
        assert failed.nodeid in report
        assert "#### 断言证据" in report
        assert "#### HTTP 证据（已脱敏）" in report
        assert "***REDACTED***" in report
        assert "secret-token-123" not in report
    finally:
        conn.close()


def test_create_defect_uses_bug_category_for_assertion_failure(tmp_path: Path) -> None:
    conn, root, project_id, db_path, runs_dir = _make_project(
        tmp_path,
        project_id="lane-b-bug-demo",
    )
    try:
        _write_test_file(
            root,
            "tests/test_assert.py",
            "def test_bad_assert():\n    assert 1 == 2, '必须相等'\n",
        )
        run_id, detail = _run_pytest_file(
            conn,
            project_id,
            db_path,
            runs_dir,
            "tests/test_assert.py",
        )
        failed = detail.case_results[0]
        defect = create_defect_from_run(
            conn,
            project_id,
            run_id=run_id,
            nodeid=failed.nodeid,
        )
        assert defect.category == "bug"
        assert defect.regression_list == [failed.nodeid]
        assert defect.evidence_md
    finally:
        conn.close()


def test_knowledge_save_update_query_and_topic_validation(tmp_path: Path) -> None:
    conn, _root, project_id, _db_path, _runs_dir = _make_project(
        tmp_path,
        project_id="lane-b-knowledge-demo",
    )
    try:
        created = save_knowledge(
            conn,
            project_id,
            topic="env_quirk",
            title="测试环境偶发连接超时",
            content_md="首次连接 staging 网关可能超时，重试一次即可。",
            tags=["env", "timeout"],
            verified_by="qa-user",
        )
        assert created.project_id == project_id
        assert created.tags == ["env", "timeout"]

        updated = save_knowledge(
            conn,
            project_id,
            topic="env_quirk",
            title="测试环境偶发连接超时",
            content_md="已确认需等待网关热启动 3 秒。",
            tags=["env", "gateway"],
            verified_by="qa-lead",
        )
        assert updated.id == created.id
        assert updated.content_md == "已确认需等待网关热启动 3 秒。"
        assert updated.verified_by == "qa-lead"

        save_knowledge(
            conn,
            project_id,
            topic="business_rule",
            title="订单金额必须大于零",
            content_md="创建订单前校验 amount > 0。",
            tags=["order"],
            verified_by="qa-user",
        )
        by_keyword = query_knowledge(conn, project_id, q="网关")
        assert [item.id for item in by_keyword] == [updated.id]
        by_topic = query_knowledge(conn, project_id, topic="business_rule")
        assert len(by_topic) == 1
        assert by_topic[0].title == "订单金额必须大于零"
        assert len(query_knowledge(conn, project_id)) == 2

        with pytest.raises(QawError) as bad_topic:
            save_knowledge(
                conn,
                project_id,
                topic="unknown_topic",
                title="非法主题",
                content_md="不应写入",
                tags=[],
                verified_by="qa-user",
            )
        assert bad_topic.value.code == VALIDATION_ERROR

        with pytest.raises(QawError) as bad_query_topic:
            query_knowledge(conn, project_id, topic="unknown_topic")
        assert bad_query_topic.value.code == VALIDATION_ERROR
    finally:
        conn.close()
