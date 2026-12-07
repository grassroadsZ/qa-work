"""追溯矩阵 + 需求升版影响分析 + 套件归属需求 测试。

覆盖：矩阵聚合（未覆盖/待采纳/已覆盖/孤儿缺陷提示）、升版影响扩散
（needs_review/stale 标记 + 影响清单落盘 + 复核清除）、套件归属需求
与按需求过滤（服务/CLI/MCP/Web）。

不新建表、不改 schema.sql：影响状态只写需求文件夹下的 impact/，
套件归属列由服务运行期补列（ALTER TABLE ADD COLUMN）。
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
    create_requirement,
    update_requirement,
)
from qaw.core.suite_service import (
    create_suite,
    get_suite,
    list_suites,
    update_suite,
)
from qaw.core.traceability_service import (
    analyze_impact,
    build_matrix,
    get_impact_state,
    resolve_impact,
)
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as main_app
from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
from qaw.interfaces.web.app import create_app
from qaw.models import EnvironmentConfig, ProjectConfig

PROJECT_ID = "demo"
SLUG = "req-find-pets-by-tag"
EMPTY_SLUG = "req-empty-req"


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
            "condition": "标签含竖线",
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


def _seed_case_item(
    conn: Any, *, nodeid: str, title: str, notes: str, file_path: str, last_status: str = "unrun"
) -> None:
    conn.execute(
        """
        INSERT INTO case_items (
            id, project_id, nodeid, file_path, line_no, module_path, module_label,
            title, expected, notes, markers_json, fixtures_json, called_methods,
            assertions_json, linked_endpoints, file_sha256, last_status,
            flaky_score, updated_at
        ) VALUES (?, ?, ?, ?, 1, ?, '', ?, '', ?, '[]', '[]', '[]', '[]', '[]',
                  'deadbeef', ?, 0.0, ?)
        """,
        (
            nodeid,
            PROJECT_ID,
            nodeid,
            file_path,
            file_path,
            title,
            notes,
            last_status,
            _now(),
        ),
    )
    conn.commit()


def _seed_defect(conn: Any, *, defect_id: str, nodeid: str, title: str) -> None:
    conn.execute(
        """
        INSERT INTO defects (
            id, project_id, run_id, nodeid, title, severity, category, status,
            evidence_md, root_cause, regression_list, owner, created_at, updated_at
        ) VALUES (?, ?, NULL, ?, ?, 'P2', 'bug', 'open', '', '', '[]', '', ?, ?)
        """,
        (defect_id, PROJECT_ID, nodeid, title, _now(), _now()),
    )
    conn.commit()


def _seed_passed_run(conn: Any, *, run_id: str, nodeid: str) -> None:
    conn.execute(
        """
        INSERT INTO runs (
            id, project_id, run_type, target_ref, environment, operator,
            params_json, command_text, status, summary_json, output_json, created_at
        ) VALUES (?, ?, 'pytest', ?, 'test', 'local', '{}', '', 'passed',
                  '{"total": 1, "passed": 1, "failed": 0, "skipped": 0, "error": 0}',
                  '{}', ?)
        """,
        (run_id, PROJECT_ID, nodeid, _now()),
    )
    conn.execute(
        """
        INSERT INTO run_case_results (
            run_id, nodeid, outcome, duration_ms, error_summary, assertions_log, http_trace_json
        ) VALUES (?, ?, 'passed', 10, '', '[]', '[]')
        """,
        (run_id, nodeid),
    )
    conn.commit()


@pytest.fixture()
def env(tmp_path: Path):
    """临时挂载项目 + 两份需求文档 + 内存 SQLite。"""
    root = tmp_path / "repo"
    create_requirement(root, "Find Pets By Tag", rules=_sample_rules())
    create_requirement(root, "Empty Req", rules=[])
    conn = connect(":memory:")
    init_db(conn)
    _seed_project_row(conn, PROJECT_ID, root)
    try:
        yield {"conn": conn, "root": root}
    finally:
        conn.close()


def _adopted_nodeid() -> str:
    return "tests/requirements/test_req_find_pets_by_tag.py::test_pets_by_tag_r1_ok"


# ---------------------------------------------------------------------------
# 追溯矩阵
# ---------------------------------------------------------------------------


def test_linked_case_items_marker_wins_over_shared_file() -> None:
    """F3 回归：两需求共用同一目标文件时，来源标记优先于文件匹配。

    带另一需求标记的行不得因文件匹配被重复归属（否则代码数重复、缺陷
    错归属）；只有无来源标记的行才回退到文件匹配。
    """
    from types import SimpleNamespace

    from qaw.core.traceability_service import _linked_case_items

    shared = "tests/test_petstore.py"
    items = [
        SimpleNamespace(notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1", file_path=shared),
        SimpleNamespace(notes=f"来源：需求 {EMPTY_SLUG} / 用例 {EMPTY_SLUG}-r1-1", file_path=shared),
        SimpleNamespace(notes="无来源标记的旧用例", file_path=shared),
        SimpleNamespace(notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-2", file_path="tests/other.py"),
    ]
    linked = _linked_case_items(items, SLUG, {shared})
    assert [item.notes for item in linked] == [
        f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1",
        "无来源标记的旧用例",
        f"来源：需求 {SLUG} / 用例 {SLUG}-r1-2",
    ]
    other = _linked_case_items(items, EMPTY_SLUG, {shared})
    assert [item.notes for item in other] == [
        f"来源：需求 {EMPTY_SLUG} / 用例 {EMPTY_SLUG}-r1-1",
        "无来源标记的旧用例",
    ]


def _seed_applied_draft(conn: Any, *, draft_id: str, slug: str, nodeid: str) -> None:
    target_file, _, function_name = nodeid.partition("::")
    spec = {
        "target_file": target_file,
        "function_name": function_name,
        "title": "已采纳用例",
        "expected": "通过",
        "notes": f"来源：需求 {slug} / 用例 {slug}-r1-1",
        "markers": ["generated"],
        "fixtures": [],
        "setup_calls": [],
        "action_call": {"assign_to": "data", "capability": "find_pets_by_tag", "args": {}, "expect_mode": "ok"},
        "assertions": [{"expr": "data is not None", "message": "非空"}],
    }
    conn.execute(
        """
        INSERT INTO drafts (
            id, project_id, draft_type, status, spec_json, rendered_files,
            diff_text, gate_report, created_by, updated_at
        ) VALUES (?, ?, 'pytest_case', 'applied', ?, '{}', '', '{}', 'local', ?)
        """,
        (draft_id, PROJECT_ID, json.dumps(spec, ensure_ascii=False), _now()),
    )
    conn.commit()


def test_matrix_latest_result_without_index_sync(env) -> None:
    """F3 回归：最近结果不依赖手动 index sync。

    已采纳草案的用例尚未进 case_items 索引时，矩阵仍应从运行记录读到
    它的最新结果（nodeid 由草案 spec 拼出）。
    """
    conn, root = env["conn"], env["root"]
    nodeid = _adopted_nodeid()
    _seed_applied_draft(conn, draft_id="draft-applied-1", slug=SLUG, nodeid=nodeid)
    _seed_passed_run(conn, run_id="run-9", nodeid=nodeid)

    matrix = build_matrix(conn, PROJECT_ID, root)
    row = next(item for item in matrix.rows if item.slug == SLUG)
    assert row.adopted_code_count == 0  # 索引未同步，代码数仍按索引口径计
    assert row.latest_result == "passed"
    assert row.latest_result_label == "通过"
    assert row.latest_run_id == "run-9"


def test_matrix_uncovered_and_pending_adoption(env) -> None:
    conn, root = env["conn"], env["root"]
    matrix = build_matrix(conn, PROJECT_ID, root)
    assert matrix.total_requirements == 2
    by_slug = {row.slug: row for row in matrix.rows}
    # 无规则的需求：无生成用例，标“未覆盖”。
    empty = by_slug[EMPTY_SLUG]
    assert empty.case_count == 0
    assert empty.coverage_status == "未覆盖"
    assert empty.adopted_code_count == 0
    # 有规则、无已采纳代码的需求：有生成用例（R1 正向+边界、R2 正向 = 3 条），待采纳。
    row = by_slug[SLUG]
    assert row.case_count == 3
    assert [case_id for case_id in row.case_ids] == [
        f"{SLUG}-r1-1",
        f"{SLUG}-r1-2",
        f"{SLUG}-r2-1",
    ]
    assert row.adopted_code_count == 0
    assert row.coverage_status == "待采纳"
    assert row.latest_result_label == "未执行"
    assert matrix.uncovered_count == 1
    assert matrix.orphan_defect_count == 0


def test_matrix_adopted_code_defects_latest_run_and_orphan(env) -> None:
    conn, root = env["conn"], env["root"]
    nodeid = _adopted_nodeid()
    _seed_case_item(
        conn,
        nodeid=nodeid,
        title="传入有效标签应符合预期",
        notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1",
        file_path="tests/requirements/test_req_find_pets_by_tag.py",
        last_status="passed",
    )
    _seed_defect(conn, defect_id="defect-linked", nodeid=nodeid, title="关联缺陷")
    _seed_defect(
        conn,
        defect_id="defect-orphan",
        nodeid="tests/test_other.py::test_other",
        title="孤儿缺陷",
    )
    _seed_defect(conn, defect_id="defect-nonode", nodeid="", title="无用例缺陷")
    _seed_passed_run(conn, run_id="run-1", nodeid=nodeid)

    matrix = build_matrix(conn, PROJECT_ID, root)
    by_slug = {row.slug: row for row in matrix.rows}
    row = by_slug[SLUG]
    assert row.adopted_code_count == 1
    assert row.code_files == ["tests/requirements/test_req_find_pets_by_tag.py"]
    assert row.defect_count == 1
    assert row.defect_ids == ["defect-linked"]
    assert row.latest_result == "passed"
    assert row.latest_result_label == "通过"
    assert row.latest_run_id == "run-1"
    assert row.coverage_status == "已覆盖"
    # 孤儿缺陷：nodeid 不属于任何需求的缺陷 + 无 nodeid 的缺陷，均只读提示补链。
    assert matrix.orphan_defect_count == 2
    orphan_titles = {item.title for item in matrix.orphan_defects}
    assert orphan_titles == {"孤儿缺陷", "无用例缺陷"}
    for item in matrix.orphan_defects:
        assert "孤儿缺陷" in item.hint
        assert "补" in item.hint
    # 孤儿提示不改缺陷数据。
    stored = conn.execute(
        "SELECT title, nodeid FROM defects WHERE id = 'defect-orphan'"
    ).fetchone()
    assert stored["title"] == "孤儿缺陷"
    assert stored["nodeid"] == "tests/test_other.py::test_other"


def test_matrix_failed_latest_run_marks_failed(env) -> None:
    conn, root = env["conn"], env["root"]
    nodeid = _adopted_nodeid()
    _seed_case_item(
        conn,
        nodeid=nodeid,
        title="传入有效标签应符合预期",
        notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1",
        file_path="tests/requirements/test_req_find_pets_by_tag.py",
        last_status="failed",
    )
    matrix = build_matrix(conn, PROJECT_ID, root)
    row = next(item for item in matrix.rows if item.slug == SLUG)
    assert row.latest_result == "failed"
    assert row.coverage_status == "执行失败"


def test_matrix_skips_corrupt_doc(env) -> None:
    conn, root = env["conn"], env["root"]
    bad_dir = root / ".qaw" / "requirements" / "req-bad"
    bad_dir.mkdir(parents=True)
    (bad_dir / "index.md").write_text("---\nid: [unclosed\n---\n", encoding="utf-8")
    matrix = build_matrix(conn, PROJECT_ID, root)
    assert matrix.total_requirements == 2
    assert len(matrix.errors) == 1
    assert "req-bad" in matrix.errors[0]


# ---------------------------------------------------------------------------
# 升版影响分析
# ---------------------------------------------------------------------------


def test_impact_marks_needs_review_and_stale_and_writes_files(env) -> None:
    conn, root = env["conn"], env["root"]
    nodeid = _adopted_nodeid()
    _seed_case_item(
        conn,
        nodeid=nodeid,
        title="传入有效标签应符合预期",
        notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1",
        file_path="tests/requirements/test_req_find_pets_by_tag.py",
        last_status="passed",
    )
    suite = create_suite(
        conn,
        PROJECT_ID,
        name="宠物医院-全部读接口",
        environment="test",
        steps=[{"kind": "pytest", "target": nodeid}],
        requirement_slug=SLUG,
    )
    # 规则整组替换 -> version 升到 2，再做影响分析。
    update_requirement(
        root,
        SLUG,
        rules=[
            {
                "condition": "传入有效标签",
                "expected": "返回 200 与宠物列表",
                "boundary": "标签为空返回 400",
            }
        ],
    )
    report = analyze_impact(conn, PROJECT_ID, root, SLUG, from_version=1)
    assert report.version == 2
    assert report.from_version == 1
    assert report.status == "pending"
    assert report.needs_review_case_ids == [f"{SLUG}-r1-1", f"{SLUG}-r1-2"]
    assert report.stale_files == ["tests/requirements/test_req_find_pets_by_tag.py"]
    assert report.suite_ids == [suite.id]
    assert report.suite_names == ["宠物医院-全部读接口"]
    md_path = root / ".qaw" / "requirements" / SLUG / "impact" / "v2.md"
    json_path = root / ".qaw" / "requirements" / SLUG / "impact" / "v2.json"
    assert md_path.is_file()
    assert json_path.is_file()
    assert report.md_path == str(md_path)
    md_text = md_path.read_text(encoding="utf-8")
    assert "needs_review" in md_text
    assert "stale" in md_text
    assert "宠物医院-全部读接口" in md_text
    record = json.loads(json_path.read_text(encoding="utf-8"))
    assert record["status"] == "pending"
    assert [entry["status"] for entry in record["cases"]] == ["needs_review"] * 2
    # 矩阵随即标“需复核”，且 stale 文件可见。
    matrix = build_matrix(conn, PROJECT_ID, root)
    row = next(item for item in matrix.rows if item.slug == SLUG)
    assert row.needs_review is True
    assert row.coverage_status == "需复核"
    assert row.pending_impact_version == 2
    assert row.stale_files == ["tests/requirements/test_req_find_pets_by_tag.py"]
    assert matrix.needs_review_count == 1
    # 同版本重复分析幂等：覆盖同名清单，不新增文件。
    again = analyze_impact(conn, PROJECT_ID, root, SLUG, from_version=1)
    assert again.md_path == report.md_path
    assert sorted(p.name for p in (root / ".qaw" / "requirements" / SLUG / "impact").iterdir()) == [
        "v2.json",
        "v2.md",
    ]


def test_impact_resolve_clears_review(env) -> None:
    conn, root = env["conn"], env["root"]
    update_requirement(
        root,
        SLUG,
        rules=[
            {
                "condition": "传入有效标签",
                "expected": "返回 200 与宠物列表",
                "boundary": "标签为空返回 400",
            }
        ],
    )
    analyze_impact(conn, PROJECT_ID, root, SLUG)
    assert get_impact_state(root, SLUG)["status"] == "pending"
    resolved = resolve_impact(root, SLUG, 2, operator="tester")
    assert resolved["status"] == "resolved"
    assert resolved["resolved_by"] == "tester"
    assert [entry["status"] for entry in resolved["cases"]] == ["reviewed"] * 2
    md_text = (
        root / ".qaw" / "requirements" / SLUG / "impact" / "v2.md"
    ).read_text(encoding="utf-8")
    assert "复核记录" in md_text
    matrix = build_matrix(conn, PROJECT_ID, root)
    row = next(item for item in matrix.rows if item.slug == SLUG)
    assert row.needs_review is False
    assert row.coverage_status == "待采纳"


def test_impact_errors(env) -> None:
    conn, root = env["conn"], env["root"]
    with pytest.raises(QawError) as exc:
        analyze_impact(conn, PROJECT_ID, root, "req-nope")
    assert exc.value.code == NOT_FOUND
    with pytest.raises(QawError) as exc:
        analyze_impact(conn, PROJECT_ID, root, SLUG, from_version=1)
    assert exc.value.code == VALIDATION_ERROR  # 当前 v1，起始版本须小于当前版本
    with pytest.raises(QawError) as exc:
        resolve_impact(root, SLUG)
    assert exc.value.code == NOT_FOUND


# ---------------------------------------------------------------------------
# 套件归属需求
# ---------------------------------------------------------------------------


def _steps() -> list[dict[str, Any]]:
    return [{"kind": "pytest", "target": "tests/test_x.py::test_y"}]


def test_suite_requirement_slug_crud_and_filter(env) -> None:
    conn = env["conn"]
    suite = create_suite(
        conn,
        PROJECT_ID,
        name="宠物医院-就诊业务流程",
        environment="test",
        steps=_steps(),
        requirement_slug=SLUG,
    )
    assert suite.requirement_slug == SLUG
    other = create_suite(
        conn, PROJECT_ID, name="未归属套件", environment="test", steps=_steps()
    )
    assert other.requirement_slug == ""
    assert [item.id for item in list_suites(conn, PROJECT_ID, requirement_slug=SLUG)] == [
        suite.id
    ]
    assert len(list_suites(conn, PROJECT_ID)) == 2
    # 读回旧库（无归属列的表）不报错：建一张无列的 suites 表再读。
    legacy = connect(":memory:")
    try:
        legacy.execute(
            """
            CREATE TABLE suites (
                id TEXT PRIMARY KEY, project_id TEXT, name TEXT,
                description TEXT DEFAULT '', environment TEXT, steps_json TEXT,
                created_by TEXT DEFAULT 'local', updated_at TEXT
            )
            """
        )
        legacy.execute(
            "INSERT INTO suites (id, project_id, name, environment, steps_json, updated_at)"
            " VALUES ('suite-old', ?, '旧套件', 'test', '[]', ?)",
            (PROJECT_ID, _now()),
        )
        legacy.commit()
        # get_suite 会先补列再读，旧行归属为空。
        assert get_suite(legacy, "suite-old").requirement_slug == ""
    finally:
        legacy.close()
    # 改归属与清除归属。
    updated = update_suite(conn, suite.id, requirement_slug=EMPTY_SLUG)
    assert updated.requirement_slug == EMPTY_SLUG
    assert list_suites(conn, PROJECT_ID, requirement_slug=SLUG) == []
    cleared = update_suite(conn, suite.id, requirement_slug="")
    assert cleared.requirement_slug == ""
    with pytest.raises(QawError) as exc:
        create_suite(
            conn,
            PROJECT_ID,
            name="坏 slug",
            environment="test",
            steps=_steps(),
            requirement_slug="Bad_Slug!",
        )
    assert exc.value.code == VALIDATION_ERROR


def test_matrix_shows_suites_and_unassigned(env) -> None:
    conn, root = env["conn"], env["root"]
    suite = create_suite(
        conn,
        PROJECT_ID,
        name="宠物医院-全部读接口",
        environment="test",
        steps=_steps(),
        requirement_slug=SLUG,
    )
    create_suite(
        conn, PROJECT_ID, name="野套件", environment="test", steps=_steps()
    )
    create_suite(
        conn,
        PROJECT_ID,
        name="归属不存在需求的套件",
        environment="test",
        steps=_steps(),
        requirement_slug="req-ghost",
    )
    matrix = build_matrix(conn, PROJECT_ID, root)
    row = next(item for item in matrix.rows if item.slug == SLUG)
    assert [(item.id, item.name) for item in row.suites] == [
        (suite.id, "宠物医院-全部读接口")
    ]
    assert {item.name for item in matrix.unassigned_suites} == {
        "野套件",
        "归属不存在需求的套件",
    }


# ---------------------------------------------------------------------------
# Web / CLI / MCP
# ---------------------------------------------------------------------------


def _seed_project_db(db_path: Path, root_path: Path) -> None:
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, root_path)
    finally:
        conn.close()


def test_web_traceability_and_impact(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    create_requirement(repo, "Find Pets By Tag", rules=_sample_rules())
    create_requirement(repo, "Empty Req", rules=[])
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    _seed_project_db(cfg.db_path, repo)
    conn = connect(cfg.db_path)
    try:
        _seed_defect(
            conn,
            defect_id="defect-orphan",
            nodeid="tests/test_other.py::test_other",
            title="孤儿缺陷",
        )
        _seed_case_item(
            conn,
            nodeid=_adopted_nodeid(),
            title="传入有效标签应符合预期",
            notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r1-1",
            file_path="tests/requirements/test_req_find_pets_by_tag.py",
            last_status="passed",
        )
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        resp = client.get("/requirements/traceability")
        assert resp.status_code == 200
        assert "追溯矩阵" in resp.text
        assert "未覆盖" in resp.text
        assert "孤儿缺陷" in resp.text
        assert "补" in resp.text
        # 导航与需求列表均有追溯矩阵入口。
        assert "/requirements/traceability" in resp.text
        listed = client.get("/requirements")
        assert listed.status_code == 200
        assert "/requirements/traceability" in listed.text
        # 需求详情页有影响分析按钮与待复核区入口。
        detail = client.get(f"/requirements/{SLUG}")
        assert detail.status_code == 200
        assert "影响分析" in detail.text
        # 升版后 POST 影响分析 -> 跳回矩阵页，矩阵标需复核。
        update_requirement(
            repo,
            SLUG,
            rules=[
                {
                    "condition": "传入有效标签",
                    "expected": "返回 200 与宠物列表",
                    "boundary": "标签为空返回 400",
                }
            ],
        )
        posted = client.post(f"/requirements/{SLUG}/impact", follow_redirects=False)
        assert posted.status_code == 303
        assert posted.headers["location"] == "/requirements/traceability"
        after = client.get("/requirements/traceability")
        assert "<strong>需复核</strong>" in after.text
        assert (repo / ".qaw" / "requirements" / SLUG / "impact" / "v2.md").is_file()
        resolved = client.post(
            f"/requirements/{SLUG}/impact/2/resolve", follow_redirects=False
        )
        assert resolved.status_code == 303
        cleared = client.get("/requirements/traceability")
        assert "<strong>需复核</strong>" not in cleared.text


def test_web_suites_filter_and_requirement_field(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    create_requirement(repo, "Find Pets By Tag", rules=_sample_rules())
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    _seed_project_db(cfg.db_path, repo)
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        created = client.post(
            "/suites",
            data={
                "name": "宠物医院-全部读接口",
                "environment": "test",
                "description": "读接口全量",
                "steps_json": json.dumps(_steps(), ensure_ascii=False),
                "requirement_slug": SLUG,
            },
            follow_redirects=False,
        )
        assert created.status_code == 303
        suite_id = created.headers["location"].split("/")[-1]
        detail = client.get(f"/suites/{suite_id}")
        assert detail.status_code == 200
        assert SLUG in detail.text
        assert "归属需求" in detail.text
        filtered = client.get("/suites", params={"requirement_slug": SLUG})
        assert filtered.status_code == 200
        assert "宠物医院-全部读接口" in filtered.text
        other = client.get("/suites", params={"requirement_slug": "req-ghost"})
        assert other.status_code == 200
        assert "宠物医院-全部读接口" not in other.text
        edited = client.post(
            f"/suites/{suite_id}/edit",
            data={
                "name": "宠物医院-全部读接口",
                "environment": "test",
                "description": "读接口全量",
                "steps_json": json.dumps(_steps(), ensure_ascii=False),
                "requirement_slug": "",
            },
            follow_redirects=False,
        )
        assert edited.status_code == 303
        cleared = client.get(f"/suites/{suite_id}")
        assert "未归属需求" in cleared.text


def test_cli_impact_traceability_and_suite_filter(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    runner = CliRunner()
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    added = runner.invoke(main_app, ["project", "add", str(repo), "--json"], env=env)
    assert added.exit_code == 0, added.output
    project_id = json.loads(added.output)["id"]
    created = runner.invoke(
        main_app,
        [
            "requirement",
            "create",
            project_id,
            "--title",
            "Find Pets By Tag",
            "--rules",
            json.dumps(_sample_rules(), ensure_ascii=False),
            "--json",
        ],
        env=env,
    )
    assert created.exit_code == 0, created.output
    assert json.loads(created.output)["slug"] == SLUG
    # v1 时做影响分析应被拒绝（起始版本须小于当前版本）；先升版再分析。
    early = runner.invoke(
        main_app, ["requirement", "impact", project_id, SLUG, "--json"], env=env
    )
    assert early.exit_code == 0, early.output  # v1 全量分析也允许（from_version 未传）
    assert json.loads(early.output)["version"] == 1
    suite = runner.invoke(
        main_app,
        [
            "suite",
            "create",
            project_id,
            "--name",
            "宠物医院-就诊业务流程",
            "--env",
            "test",
            "--steps",
            json.dumps(_steps(), ensure_ascii=False),
            "--requirement-slug",
            SLUG,
            "--json",
        ],
        env=env,
    )
    assert suite.exit_code == 0, suite.output
    assert json.loads(suite.output)["requirement_slug"] == SLUG
    filtered = runner.invoke(
        main_app,
        ["suite", "list", project_id, "--requirement-slug", SLUG, "--json"],
        env=env,
    )
    assert filtered.exit_code == 0, filtered.output
    assert [item["name"] for item in json.loads(filtered.output)] == [
        "宠物医院-就诊业务流程"
    ]
    none = runner.invoke(
        main_app,
        ["suite", "list", project_id, "--requirement-slug", "req-ghost", "--json"],
        env=env,
    )
    assert json.loads(none.output) == []
    matrix = runner.invoke(
        main_app, ["requirement", "traceability", project_id, "--json"], env=env
    )
    assert matrix.exit_code == 0, matrix.output
    payload = json.loads(matrix.output)
    assert payload["total_requirements"] == 1
    assert payload["rows"][0]["coverage_status"] == "需复核"  # v1 已做过影响分析
    resolved = runner.invoke(
        main_app, ["requirement", "impact-resolve", project_id, SLUG, "--json"], env=env
    )
    assert resolved.exit_code == 0, resolved.output
    assert json.loads(resolved.output)["status"] == "resolved"


class _FakeMcp:
    def __init__(self) -> None:
        self.tools: dict[str, Any] = {}

    def tool(self) -> Any:
        def decorator(fn: Any) -> Any:
            self.tools[fn.__name__] = fn
            return fn

        return decorator


def test_mcp_list_suites_filter_and_run_result_slug(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    create_requirement(repo, "Find Pets By Tag", rules=_sample_rules())
    data_dir = tmp_path / "data"
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
    db_path = data_dir / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, repo)
        create_suite(
            conn,
            PROJECT_ID,
            name="宠物医院-全部读接口",
            environment="test",
            steps=_steps(),
            requirement_slug=SLUG,
        )
        create_suite(
            conn, PROJECT_ID, name="野套件", environment="test", steps=_steps()
        )
    finally:
        conn.close()
    fake = _FakeMcp()
    register_suite_tools(fake)
    assert set(fake.tools) == set(SUITE_TOOL_NAMES)
    listed = fake.tools["list_suites"](project_id=PROJECT_ID)
    assert listed["ok"] is True
    assert len(listed["data"]) == 2
    filtered = fake.tools["list_suites"](
        project_id=PROJECT_ID, requirement_slug=SLUG
    )
    assert filtered["ok"] is True
    assert [item["name"] for item in filtered["data"]] == ["宠物医院-全部读接口"]
    assert filtered["data"][0]["requirement_slug"] == SLUG
