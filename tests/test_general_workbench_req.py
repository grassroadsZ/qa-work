"""通用工作台第 1 步：业务需求文档（文件式服务）测试。

覆盖：文档创建/解析往返一致、slug 派生、更新与状态流转非法值、
规则增删改与重编号、损坏文件中文错、导入幂等与计数、来源状态区分、
Web 列表与详情、CLI list/import、MCP 注册函数。

文件式服务用 /tmp 临时项目目录测读写；导入快照用内存 SQLite，
不依赖网络。需求文档的事实来源始终是 `.qaw/requirements/` 下的
Markdown，数据库只是导入快照。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError
from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR
from qaw.core.requirement_service import (
    add_rule,
    create_requirement,
    delete_rule,
    get_requirement,
    import_requirements,
    imported_ids,
    list_requirements,
    requirement_endpoints,
    set_requirement_status,
    update_requirement,
    update_rule,
)
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as main_app
from qaw.interfaces.mcp.requirement_tools import (
    REQUIREMENT_TOOL_NAMES,
    register_requirement_tools,
)
from qaw.interfaces.web.app import create_app
from qaw.models import EnvironmentConfig, ProjectConfig

PROJECT_ID = "demo"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sample_rules() -> list[dict[str, Any]]:
    return [
        {
            "condition": "传入有效标签",
            "expected": "返回 200 与宠物列表",
            "priority": "high",
            "linked_endpoints": ["GET /pet/findByTags"],
            "case_hint": "标签存在时返回多条",
            "boundary": "标签为空返回 400",
        },
        {
            "condition": "标签含竖线 | 与换行\n第二行",
            "expected": "正常转义后查询",
            "priority": "low",
            "linked_endpoints": [],
        },
    ]


def _seed_project_row(conn: Any, project_id: str, root_path: Path) -> None:
    config = ProjectConfig(
        id=project_id,
        name="演示项目",
        environments={"test": EnvironmentConfig()},
    )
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
    conn.commit()


def _memory_conn_with_project(root_path: Path) -> Any:
    conn = connect(":memory:")
    init_db(conn)
    _seed_project_row(conn, PROJECT_ID, root_path)
    return conn


# ---------------------------------------------------------------------------
# 服务：创建 / 解析往返 / slug
# ---------------------------------------------------------------------------


def test_create_writes_markdown_and_round_trips(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(
        repo,
        "Find Pets By Tag",
        background="用户按标签找宠物",
        goal="快速检索",
        scope="宠物查询接口",
        rules=_sample_rules(),
        owner="tester",
    )
    assert doc.slug == "req-find-pets-by-tag"
    assert doc.id == doc.slug
    assert doc.status == "draft"
    assert doc.version == 1
    assert doc.linked_endpoints == ["GET /pet/findByTags"]
    index_path = repo / ".qaw" / "requirements" / doc.slug / "index.md"
    assert index_path.is_file()
    text = index_path.read_text(encoding="utf-8")
    for section in ("## 背景", "## 业务目标", "## 适用范围", "## 业务规则"):
        assert section in text
    assert "id: req-find-pets-by-tag" in text
    assert "status: draft" in text
    # 含竖线与换行的单元格经转义后仍能完整读回。
    assert get_requirement(repo, doc.slug) == doc
    # 无改动重写后文件字节不变（渲染稳定）。
    update_requirement(repo, doc.slug, title=doc.title)
    assert index_path.read_text(encoding="utf-8") == text


def test_create_rejects_unknown_rule_keys_with_chinese_error(tmp_path: Path) -> None:
    """F5 回归：--rules 里的未知键（endpoint/hint）直接报错，不静默丢弃。

    正确键是 linked_endpoints（列表）/ case_hint，报错须列出正确键名。
    """
    bad_rules = [
        {
            "condition": "传入有效标签",
            "expected": "返回 200 与宠物列表",
            "endpoint": "GET /pet/findByTags",
            "hint": "标签存在时返回多条",
        }
    ]
    with pytest.raises(QawError) as excinfo:
        create_requirement(tmp_path, "未知键需求", rules=bad_rules)
    assert excinfo.value.code == VALIDATION_ERROR
    assert "不支持的字段" in excinfo.value.message
    assert "endpoint" in excinfo.value.message
    assert "hint" in excinfo.value.message
    assert "linked_endpoints" in excinfo.value.message
    assert "case_hint" in excinfo.value.message
    # 未落盘：报错后需求目录不应创建。
    assert not list(tmp_path.glob(".qaw/requirements/*"))


def test_create_slug_from_chinese_title_and_duplicates(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "宠物查询")
    assert doc.slug.startswith("req-")
    first = create_requirement(repo, "Find Pets By Tag")
    second = create_requirement(repo, "Find Pets By Tag")
    assert first.slug == "req-find-pets-by-tag"
    assert second.slug == "req-find-pets-by-tag-2"
    assert second.id == second.slug


def test_create_empty_title_and_invalid_priority(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    with pytest.raises(QawError) as exc:
        create_requirement(repo, "   ")
    assert exc.value.code == VALIDATION_ERROR
    with pytest.raises(QawError) as exc:
        create_requirement(repo, "Bad Priority", rules=[
            {"condition": "c", "expected": "e", "priority": "urgent"}
        ])
    assert exc.value.code == VALIDATION_ERROR
    with pytest.raises(QawError) as exc:
        create_requirement(repo, "Bad Endpoint", rules=[
            {"condition": "c", "expected": "e", "linked_endpoints": ["findByStatus"]}
        ])
    assert exc.value.code == VALIDATION_ERROR


def test_list_empty_and_get_not_found(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    assert list_requirements(repo) == []
    with pytest.raises(QawError) as exc:
        get_requirement(repo, "req-missing")
    assert exc.value.code == NOT_FOUND
    with pytest.raises(QawError) as exc:
        get_requirement(repo, "../escape")
    assert exc.value.code == VALIDATION_ERROR


def test_update_text_keeps_version_rules_replace_bumps(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets", rules=_sample_rules())
    renamed = update_requirement(repo, doc.slug, title="Find Pets v2")
    assert renamed.title == "Find Pets v2"
    assert renamed.version == 1
    replaced = update_requirement(
        repo,
        doc.slug,
        rules=[{"condition": "新条件", "expected": "新预期", "linked_endpoints": ["GET /pet/findByStatus"]}],
    )
    assert replaced.version == 2
    assert [rule.no for rule in replaced.rules] == ["R1"]
    assert replaced.linked_endpoints == ["GET /pet/findByStatus"]


def test_status_flow_and_invalid_status(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets")
    assert set_requirement_status(repo, doc.slug, "reviewing").status == "reviewing"
    assert set_requirement_status(repo, doc.slug, "approved").status == "approved"
    assert set_requirement_status(repo, doc.slug, "deprecated").status == "deprecated"
    with pytest.raises(QawError) as exc:
        set_requirement_status(repo, doc.slug, "done")
    assert exc.value.code == VALIDATION_ERROR
    assert "draft" in exc.value.message or "reviewing" in exc.value.message
    with pytest.raises(QawError) as exc:
        update_requirement(repo, doc.slug, status="bogus")
    assert exc.value.code == VALIDATION_ERROR


def test_rule_add_update_delete_and_renumber(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets", rules=_sample_rules())
    added = add_rule(repo, doc.slug, {"condition": "追加条件", "expected": "追加预期"})
    assert added.no == "R3"
    assert get_requirement(repo, doc.slug).version == 2
    updated = update_rule(repo, doc.slug, "R3", expected="追加预期改", priority="high")
    assert updated.expected == "追加预期改"
    assert updated.priority == "high"
    with pytest.raises(QawError) as exc:
        update_rule(repo, doc.slug, "R3", unknown_field="x")
    assert exc.value.code == VALIDATION_ERROR
    with pytest.raises(QawError) as exc:
        update_rule(repo, doc.slug, "R9", expected="x")
    assert exc.value.code == NOT_FOUND
    delete_rule(repo, doc.slug, "R1")
    remaining = get_requirement(repo, doc.slug)
    assert [rule.no for rule in remaining.rules] == ["R1", "R2"]
    assert remaining.rules[0].condition.startswith("标签含竖线")
    assert remaining.version == 4
    with pytest.raises(QawError) as exc:
        delete_rule(repo, doc.slug, "R9")
    assert exc.value.code == NOT_FOUND


def test_corrupt_file_raises_chinese_error(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bad_dir = repo / ".qaw" / "requirements" / "req-bad"
    bad_dir.mkdir(parents=True)
    (bad_dir / "index.md").write_text("---\nid: [unclosed\n---\n", encoding="utf-8")
    with pytest.raises(QawError) as exc:
        get_requirement(repo, "req-bad")
    assert exc.value.code == VALIDATION_ERROR
    no_fm_dir = repo / ".qaw" / "requirements" / "req-nofm"
    no_fm_dir.mkdir(parents=True)
    (no_fm_dir / "index.md").write_text("# 只有标题，没有 frontmatter\n", encoding="utf-8")
    with pytest.raises(QawError) as exc:
        get_requirement(repo, "req-nofm")
    assert exc.value.code == VALIDATION_ERROR


def test_missing_frontmatter_fields_get_defaults(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    minimal_dir = repo / ".qaw" / "requirements" / "req-minimal"
    minimal_dir.mkdir(parents=True)
    (minimal_dir / "index.md").write_text(
        "---\nid: req-minimal\ntitle: 最小需求\n---\n\n# 最小需求\n\n## 背景\n只有背景\n",
        encoding="utf-8",
    )
    doc = get_requirement(repo, "req-minimal")
    assert doc.status == "draft"
    assert doc.version == 1
    assert doc.owner == "local"
    assert doc.rules == []
    assert doc.background == "只有背景"
    assert doc.goal == ""


# ---------------------------------------------------------------------------
# 导入快照
# ---------------------------------------------------------------------------


def test_import_idempotent_counts_and_rows(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc_a = create_requirement(repo, "Find Pets", rules=_sample_rules())
    doc_b = create_requirement(repo, "Create Order", background="下单")
    conn = _memory_conn_with_project(repo)
    try:
        first = import_requirements(conn, PROJECT_ID, repo)
        assert first == {"imported": 2, "updated": 0, "skipped": 0}
        assert imported_ids(conn, PROJECT_ID) == {doc_a.id, doc_b.id}
        row = conn.execute(
            "SELECT title, goal, status, version FROM requirements WHERE id = ?",
            (doc_a.id,),
        ).fetchone()
        assert row["title"] == "Find Pets"
        assert row["version"] == 1
        rule_rows = conn.execute(
            "SELECT id, idx, condition, priority, case_hint FROM requirement_rules"
            " WHERE requirement_id = ? ORDER BY idx",
            (doc_a.id,),
        ).fetchall()
        assert [row["id"] for row in rule_rows] == [f"rule-{doc_a.id}-R1", f"rule-{doc_a.id}-R2"]
        assert rule_rows[0]["case_hint"] == "标签存在时返回多条"
        assert rule_rows[0]["priority"] == "high"
        # 第二次导入：全部 updated，不新增。
        second = import_requirements(conn, PROJECT_ID, repo)
        assert second == {"imported": 0, "updated": 2, "skipped": 0}
        # 改一份文档后只更新这一份。
        update_requirement(repo, doc_b.slug, title="Create Order v2")
        third = import_requirements(conn, PROJECT_ID, repo)
        assert third == {"imported": 0, "updated": 2, "skipped": 0}
        row = conn.execute(
            "SELECT title FROM requirements WHERE id = ?", (doc_b.id,)
        ).fetchone()
        assert row["title"] == "Create Order v2"
        # 损坏的文档计 skipped，不中断整批导入。
        bad_dir = repo / ".qaw" / "requirements" / "req-bad"
        bad_dir.mkdir(parents=True)
        (bad_dir / "index.md").write_text("---\nid: [unclosed\n---\n", encoding="utf-8")
        fourth = import_requirements(conn, PROJECT_ID, repo)
        assert fourth == {"imported": 0, "updated": 2, "skipped": 1}
        # 导入建的表不在 schema.sql 基线里（schema.sql 未动）。
        schema_text = (Path(__file__).resolve().parent.parent / "qaw" / "db" / "schema.sql").read_text(
            encoding="utf-8"
        )
        assert "CREATE TABLE IF NOT EXISTS requirements" not in schema_text
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"requirements", "requirement_rules", "requirement_cases"} <= tables
    finally:
        conn.close()


def test_import_missing_project_and_empty_dir(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    conn = connect(":memory:")
    init_db(conn)
    try:
        with pytest.raises(QawError) as exc:
            import_requirements(conn, PROJECT_ID, repo)
        assert exc.value.code == NOT_FOUND
        _seed_project_row(conn, PROJECT_ID, repo)
        assert import_requirements(conn, PROJECT_ID, repo) == {
            "imported": 0,
            "updated": 0,
            "skipped": 0,
        }
        assert imported_ids(conn, PROJECT_ID) == set()
    finally:
        conn.close()


def test_requirement_endpoints_present_and_missing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    conn = _memory_conn_with_project(repo)
    try:
        conn.execute(
            """
            INSERT INTO api_snapshots (
                id, project_id, source_type, version_label, raw_sha256, endpoint_count, created_at
            ) VALUES ('snap-1', ?, 'openapi', 'v1', 'sha', 1, ?)
            """,
            (PROJECT_ID, _now()),
        )
        conn.execute(
            """
            INSERT INTO endpoints (
                id, project_id, snapshot_id, method, path, summary, change_status
            ) VALUES ('ep-1', ?, 'snap-1', 'GET', '/pet/findByStatus', '按状态查询宠物', 'added')
            """,
            (PROJECT_ID,),
        )
        conn.commit()
        endpoints = requirement_endpoints(
            conn, PROJECT_ID, ["GET /pet/findByStatus", "POST /pet", "GET /pet/findByStatus"]
        )
        assert len(endpoints) == 2  # 去重
        assert endpoints[0] == {
            "method": "GET",
            "path": "/pet/findByStatus",
            "change_status": "added",
            "title": "按状态查询宠物",
        }
        assert endpoints[1]["change_status"] == "missing"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Web
# ---------------------------------------------------------------------------


def _seed_project_db(db_path: Path, root_path: Path) -> None:
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, root_path)
    finally:
        conn.close()


def test_web_list_detail_and_import(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets By Tag", background="用户按标签找宠物", rules=_sample_rules())
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    _seed_project_db(cfg.db_path, repo)
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        resp = client.get("/requirements")
        assert resp.status_code == 200
        assert "Find Pets By Tag" in resp.text
        assert "文档" in resp.text  # 尚未导入，来源为“文档”
        detail = client.get(f"/requirements/{doc.slug}")
        assert detail.status_code == 200
        assert "传入有效标签" in detail.text
        assert "GET /pet/findByTags" in detail.text
        assert "缺失" in detail.text  # 未导入接口快照，关联接口显示缺失
        assert "生成用例" in detail.text and "/cases" in detail.text
        created = client.post(
            "/requirements",
            data={
                "title": "Web New Req",
                "background": "web 背景",
                "rules[0][condition]": "web 条件",
                "rules[0][expected]": "web 预期",
                "rules[0][priority]": "high",
            },
            follow_redirects=False,
        )
        assert created.status_code == 303
        assert (repo / ".qaw" / "requirements" / "req-web-new-req" / "index.md").is_file()
        imported = client.post("/requirements/import", follow_redirects=False)
        assert imported.status_code == 303
        again = client.get("/requirements")
        assert again.status_code == 200
        assert "已导入" in again.text


def test_endpoint_detail_shows_linked_requirements(tmp_path: Path) -> None:
    """接口详情页薄层展示关联需求：需求文档规则里写了 GET /pet/findByTags。"""
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets By Tag", background="用户按标签找宠物", rules=_sample_rules())
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, repo)
        conn.execute(
            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
            "VALUES ('snap-1', ?, 'openapi', 'v1', 'x', ?)",
            (PROJECT_ID, _now()),
        )
        conn.execute(
            "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
            "VALUES ('ep-1', ?, 'snap-1', 'GET', '/pet/findByTags', '{}', '[]')",
            (PROJECT_ID,),
        )
        conn.commit()
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        detail = client.get("/endpoints/detail", params={"endpoint_id": "ep-1"})
        assert detail.status_code == 200, detail.text[:500]
        assert "Find Pets By Tag" in detail.text
        assert doc.slug in detail.text
        assert "关联需求" in detail.text


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_list_create_import_status(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    runner = CliRunner()
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    added = runner.invoke(main_app, ["project", "add", str(repo), "--json"], env=env)
    assert added.exit_code == 0, added.output
    project_id = json.loads(added.output)["id"]
    created = runner.invoke(
        main_app,
        ["requirement", "create", project_id, "--title", "Find Pets By Tag", "--json"],
        env=env,
    )
    assert created.exit_code == 0, created.output
    assert json.loads(created.output)["slug"] == "req-find-pets-by-tag"
    listed = runner.invoke(main_app, ["requirement", "list", project_id, "--json"], env=env)
    assert listed.exit_code == 0, listed.output
    docs = json.loads(listed.output)
    assert [doc["slug"] for doc in docs] == ["req-find-pets-by-tag"]
    imported = runner.invoke(main_app, ["requirement", "import", project_id, "--json"], env=env)
    assert imported.exit_code == 0, imported.output
    assert json.loads(imported.output) == {"imported": 1, "updated": 0, "skipped": 0}
    again = runner.invoke(main_app, ["requirement", "import", project_id, "--json"], env=env)
    assert json.loads(again.output) == {"imported": 0, "updated": 1, "skipped": 0}
    status = runner.invoke(
        main_app,
        ["requirement", "status", project_id, "req-find-pets-by-tag", "approved", "--json"],
        env=env,
    )
    assert status.exit_code == 0, status.output
    assert json.loads(status.output)["status"] == "approved"


# ---------------------------------------------------------------------------
# MCP
# ---------------------------------------------------------------------------


class _FakeMcp:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self) -> Any:
        def decorator(fn: Any) -> Any:
            self.tools[fn.__name__] = fn
            return fn

        return decorator


def test_mcp_register_and_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    create_requirement(repo, "Find Pets By Tag", rules=_sample_rules())
    data_dir = tmp_path / "data"
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
    db_path = data_dir / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, repo)
    finally:
        conn.close()
    fake = _FakeMcp()
    register_requirement_tools(fake)
    assert set(fake.tools) == set(REQUIREMENT_TOOL_NAMES)
    listed = fake.tools["list_requirements"](project_id=PROJECT_ID)
    assert listed["ok"] is True
    assert [doc["slug"] for doc in listed["data"]] == ["req-find-pets-by-tag"]
    got = fake.tools["get_requirement"](project_id=PROJECT_ID, slug="req-find-pets-by-tag")
    assert got["ok"] is True
    assert got["data"]["title"] == "Find Pets By Tag"
    imported = fake.tools["import_requirements"](project_id=PROJECT_ID)
    assert imported["ok"] is True
    assert imported["data"] == {"imported": 1, "updated": 0, "skipped": 0}
    missing = fake.tools["get_requirement"](project_id=PROJECT_ID, slug="req-nope")
    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"
