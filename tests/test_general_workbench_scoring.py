"""通用工作台第 4 步测试：用例打分入口（只做第 4 步）。

覆盖：rubric 与 yaml 一致、context 三部分齐全且覆盖关系正确、提交分数
落盘 json+md 正确且可读回、非法 payload 被拒（缺字段/分数越界/未知
case_id）、API 六个端点 200 与 POST 后落盘、MCP 六个工具注册与调用。

用确定性假打分器（按 rubric 写死的打分函数，不调真实模型）走完整闭环：
取需求文档 → 取用例 → 提交分数 → 落盘文件正确 → API 能读回。

一期工作台不提供内置 AI 打分：本文件不调任何模型，只测入口。
"""

from __future__ import annotations

import asyncio
import copy
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core import QawError, case_scoring_service, draft_service, requirement_case_service
from qaw.core.errors import VALIDATION_ERROR
from qaw.db import connect, init_db
from qaw.interfaces.mcp.scoring_tools import SCORING_TOOL_NAMES, register_scoring_tools
from qaw.interfaces.web.common import render_error
from qaw.interfaces.web.routes import scoring_api as scoring_api_routes

SLUG = "pet-find-status"
PROJECT_ID = "pet-shop"

INDEX_MD = """\
---
id: pet-find-status
title: 按状态查询宠物
status: draft
version: "1"
owner: tester
linked_endpoints:
  - GET /pet/findByStatus?status=available
---

# 按状态查询宠物

## 背景

宠物店需要按状态查询宠物列表。

## 业务目标

支持按状态筛选宠物。

## 适用范围

宠物查询接口。

## 业务规则

| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 状态为 available 时查询 | 返回状态为 available 的宠物列表 | high | GET /pet/findByStatus?status=available | 用 available 状态查询 | status 取值为 available、pending、sold |
| R2 | 状态参数为空时查询 | 返回空列表 | medium | GET /pet/findByStatus?status= | status 传空字符串 | 状态为空 |
| R3 | 状态为非法值时查询 | 返回空结果 | medium | GET /pet/findByStatus?status=zzz | 用非法状态查询 | 状态为非法值 |
| R4 | 名称含引号 "test" 与反斜杠 \\ 时查询 | 返回匹配的宠物 | low | GET /pet/findByName?name=test | 名称含特殊字符 |  |
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_config(project_id: str) -> dict[str, Any]:
    return {
        "project": {
            "id": project_id,
            "name": "宠物店示例",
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


def _seed_project_row(conn: Any, root: Path, project_id: str = PROJECT_ID) -> None:
    config = _project_config(project_id)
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


def _seed_case_item(
    conn: Any,
    *,
    case_id: str,
    title: str,
    notes: str,
    file_path: str = "tests/test_old.py",
) -> None:
    """往 case_items 表插一条既有用例（真实行，供关联匹配测试）。"""
    conn.execute(
        """
        INSERT INTO case_items (
            id, project_id, nodeid, file_path, line_no, module_path, module_label,
            title, expected, notes, markers_json, fixtures_json, called_methods,
            assertions_json, linked_endpoints, file_sha256, last_status,
            flaky_score, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            case_id,
            PROJECT_ID,
            case_id,
            file_path,
            1,
            file_path,
            "",
            title,
            "",
            notes,
            "[]",
            "[]",
            "[]",
            "[]",
            "[]",
            "deadbeef",
            "unrun",
            0.0,
            _now(),
        ),
    )
    conn.commit()


@pytest.fixture()
def req_env(tmp_path: Path):
    """临时挂载项目 + 需求文档 + 内存 SQLite（草案与用例索引用）。"""
    root = tmp_path / "pet-shop"
    doc_dir = root / ".qaw" / "requirements" / SLUG
    doc_dir.mkdir(parents=True)
    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
    conn = connect(":memory:")
    init_db(conn)
    _seed_project_row(conn, root)
    try:
        yield {"conn": conn, "root": root}
    finally:
        conn.close()


def _fake_score(context: dict[str, Any]) -> dict[str, Any]:
    """确定性假打分器：按 rubric 写死的打分函数，不调真实模型。

    夹具文档的 4 条规则全被生成用例覆盖、每条用例都有断言、每条规则
    都有边界用例、标题无重复，因此五项基础分全是 20；唯一扣分是
    R4 的 boundary 字段为空（边界用例仅由查询参数触发），在
    boundary_coverage 上扣 2 分、总体 98，并记一条缺口。
    """
    generated = context["generated_cases"]
    rules = context["requirement"]["rules"]
    coverage = {item["rule_no"]: item for item in context["coverage"]}
    covered = [rule for rule in rules if coverage[rule["no"]]["generated_case_ids"]]
    rule_coverage = 20 if len(covered) == len(rules) else round(20 * len(covered) / len(rules))
    with_assert = [case for case in generated if case["assertions"]]
    assertion = 20 if len(with_assert) == len(generated) else round(20 * len(with_assert) / len(generated))
    boundary_rules = {case["rule_no"] for case in generated if case["kind"] == "boundary"}
    boundary = 20 if len(boundary_rules) == len(rules) else round(20 * len(boundary_rules) / len(rules))
    mapping = 20 if all(case["rule_no"] in {rule["no"] for rule in rules} for case in generated) else 10
    titles = [case["title"] for case in generated]
    duplication = max(0, 20 - 5 * (len(titles) - len(set(titles))))
    boundary -= 2  # R4 边界说明为空：边界用例仅由查询参数触发
    dimension_scores = {
        "rule_coverage": rule_coverage,
        "assertion_sufficiency": assertion,
        "boundary_coverage": boundary,
        "rule_mapping_accuracy": mapping,
        "duplication": duplication,
    }
    case_scores = []
    for case in generated:
        entry: dict[str, Any] = {"case_id": case["id"], "score": 100, "deductions": []}
        if case["id"] == f"{SLUG}-r4-1":
            entry["score"] = 90
            entry["deductions"] = [
                {
                    "dimension": "boundary_coverage",
                    "points": 2,
                    "reason": "规则 R4 边界说明为空，边界用例仅由查询参数触发",
                }
            ]
        case_scores.append(entry)
    return {
        "total_score": sum(dimension_scores.values()),
        "dimension_scores": dimension_scores,
        "case_scores": case_scores,
        "gaps": [
            {"rule_no": "R4", "description": "规则 R4 的边界说明为空", "severity": "low"},
        ],
        "scorer": "fake-scorer",
        "notes": "确定性假打分器输出。",
    }


def _rubric_yaml() -> dict[str, Any]:
    path = Path(case_scoring_service.__file__).resolve().parent.parent / "skills" / "case_scoring" / "rubric.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_rubric_matches_yaml() -> None:
    rubric = case_scoring_service.get_scoring_rubric()
    assert rubric == _rubric_yaml()
    assert rubric["total_max"] == 100
    assert [item["id"] for item in rubric["dimensions"]] == [
        "rule_coverage",
        "assertion_sufficiency",
        "boundary_coverage",
        "rule_mapping_accuracy",
        "duplication",
    ]
    assert all(item["max_score"] == 20 for item in rubric["dimensions"])
    assert sum(item["max_score"] for item in rubric["dimensions"]) == 100
    for item in rubric["dimensions"]:
        assert item["name"] and item.get("criteria") and item.get("deduction_examples")


def test_scoring_context_complete_and_coverage(req_env) -> None:
    conn, root = req_env["conn"], req_env["root"]
    # 已有用例：1 条草案（来源标记指向 r1-1）、1 条 case_item（来源标记指向 r2-1）、
    # 1 条无标记 case_item（unmatched）、1 条无标记草案（unmatched）。
    draft_ids = requirement_case_service.submit_cases_as_drafts(
        conn, PROJECT_ID, root, SLUG, [f"{SLUG}-r1-1"], operator="tester"
    )
    _seed_case_item(
        conn,
        case_id="tests/test_old.py::test_old_status",
        title="旧用例：按状态查询",
        notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r2-1",
    )
    _seed_case_item(
        conn,
        case_id="tests/test_old.py::test_unrelated",
        title="无关旧用例",
        notes="人工编写，无来源标记",
    )
    generated = requirement_case_service.generate_cases(root, SLUG)
    orphan_spec = dict(generated[2].spec)
    orphan_spec["title"] = "人工旧用例：按状态查询"
    orphan_spec["notes"] = "人工编写，无来源标记"
    orphan = draft_service.submit_draft(
        conn, PROJECT_ID, draft_type="pytest_case", spec=orphan_spec, created_by="tester"
    )

    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
    # 三部分齐全：需求文档、生成用例、已有用例 + 覆盖关系 + rubric。
    assert context["requirement"]["slug"] == SLUG
    assert context["requirement"]["title"] == "按状态查询宠物"
    assert [rule["no"] for rule in context["requirement"]["rules"]] == ["R1", "R2", "R3", "R4"]
    assert len(context["generated_cases"]) == 8
    assert {case["id"] for case in context["generated_cases"]} == {
        f"{SLUG}-r{n}-{seq}" for n in (1, 2, 3, 4) for seq in (1, 2)
    }
    assert context["rubric"]["total_max"] == 100

    by_id = {item["id"]: item for item in context["existing_cases"]}
    assert by_id[draft_ids[0]]["matched"] is True
    assert by_id[draft_ids[0]]["case_id"] == f"{SLUG}-r1-1"
    assert by_id[draft_ids[0]]["rule_no"] == "R1"
    assert by_id[draft_ids[0]]["match_reason"] == "source_marker"
    assert by_id["tests/test_old.py::test_old_status"]["matched"] is True
    assert by_id["tests/test_old.py::test_old_status"]["rule_no"] == "R2"
    unmatched = [item for item in context["existing_cases"] if not item["matched"]]
    assert {item["id"] for item in unmatched} == {
        "tests/test_old.py::test_unrelated",
        orphan.id,
    }
    assert all(item["match_reason"] == "unmatched" for item in unmatched)

    coverage = {item["rule_no"]: item for item in context["coverage"]}
    assert coverage["R1"]["generated_case_ids"] == [f"{SLUG}-r1-1", f"{SLUG}-r1-2"]
    assert coverage["R1"]["existing_case_ids"] == [draft_ids[0]]
    assert coverage["R2"]["existing_case_ids"] == ["tests/test_old.py::test_old_status"]
    assert coverage["R3"]["existing_case_ids"] == []
    assert coverage["R4"]["existing_case_ids"] == []
    # unmatched 的条目不进入任何一条规则的覆盖关系。
    assert orphan.id not in [
        case_id for item in context["coverage"] for case_id in item["existing_case_ids"]
    ]


def test_scoring_context_without_conn(req_env) -> None:
    context = case_scoring_service.get_scoring_context(None, PROJECT_ID, req_env["root"], SLUG)
    assert len(context["generated_cases"]) == 8
    assert context["existing_cases"] == []
    assert all(item["existing_case_ids"] == [] for item in context["coverage"])


def test_submit_scores_roundtrip_and_list(req_env) -> None:
    conn, root = req_env["conn"], req_env["root"]
    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
    payload = _fake_score(context)
    assert payload["total_score"] == 98

    result = case_scoring_service.submit_case_scores(root, SLUG, payload)
    json_path = Path(result["json_path"])
    md_path = Path(result["md_path"])
    assert json_path.is_file() and md_path.is_file()
    assert json_path.parent == root / ".qaw" / "requirements" / SLUG / "scores"
    assert md_path.parent == json_path.parent
    assert md_path.stem == json_path.stem
    assert result["summary"]["total_score"] == 98
    assert result["summary"]["case_count"] == 8
    assert result["summary"]["gaps_count"] == 1

    record = json.loads(json_path.read_text(encoding="utf-8"))
    assert record["slug"] == SLUG
    assert record["total_score"] == 98
    assert record["dimension_scores"]["boundary_coverage"] == 18
    assert len(record["case_scores"]) == 8
    r4 = next(item for item in record["case_scores"] if item["case_id"] == f"{SLUG}-r4-1")
    assert r4["score"] == 90
    assert r4["deductions"][0]["reason"] == "规则 R4 边界说明为空，边界用例仅由查询参数触发"
    assert record["gaps"][0]["rule_no"] == "R4"

    md_text = md_path.read_text(encoding="utf-8")
    assert "总体分：98 / 100" in md_text
    assert "边界/异常覆盖" in md_text
    assert f"{SLUG}-r4-1" in md_text
    assert "规则 R4 边界说明为空" in md_text

    reports = case_scoring_service.list_score_reports(root, SLUG)
    assert len(reports) == 1
    assert reports[0]["total_score"] == 98
    assert reports[0]["json_path"] == str(json_path)
    assert reports[0]["md_path"] == str(md_path)

    # 第二次提交（不同打分方）：历史记录按时间戳倒序，最新在前。
    second = copy.deepcopy(payload)
    second["scorer"] = "fake-scorer-2"
    case_scoring_service.submit_case_scores(root, SLUG, second)
    reports = case_scoring_service.list_score_reports(root, SLUG)
    assert len(reports) == 2
    assert reports[0]["scorer"] == "fake-scorer-2"
    assert reports[1]["scorer"] == "fake-scorer"


def test_submit_rejects_invalid_payloads(req_env) -> None:
    conn, root = req_env["conn"], req_env["root"]
    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
    good = _fake_score(context)
    scores_dir = root / ".qaw" / "requirements" / SLUG / "scores"

    def _bad(mutate) -> dict[str, Any]:
        payload = copy.deepcopy(good)
        mutate(payload)
        return payload

    invalid = [
        _bad(lambda p: p.pop("total_score")),
        _bad(lambda p: p.pop("gaps")),
        _bad(lambda p: p.update(total_score=101)),
        _bad(lambda p: p.update(total_score=99)),  # 维度之和 98，与总体分不一致
        _bad(lambda p: p["dimension_scores"].update(boundary_coverage=21)),
        _bad(lambda p: p["dimension_scores"].update(no_such_dim=10)),
        _bad(lambda p: p["dimension_scores"].pop("duplication")),
        _bad(lambda p: p["case_scores"].append({"case_id": "no-such-case", "score": 50, "deductions": []})),
        _bad(lambda p: p["case_scores"].pop()),
        _bad(lambda p: p["case_scores"][0].update(score=-1)),
        _bad(lambda p: p["case_scores"][0]["deductions"].append({"dimension": "nope", "points": 1, "reason": "x"})),
        _bad(lambda p: p["case_scores"][0]["deductions"].append({"dimension": "duplication", "points": 1, "reason": ""})),
        _bad(lambda p: p["gaps"].append({"rule_no": "R9", "description": "未知规则"})),
        _bad(lambda p: p["gaps"].append({"rule_no": "R1"})),
    ]
    for payload in invalid:
        with pytest.raises(QawError) as excinfo:
            case_scoring_service.submit_case_scores(root, SLUG, payload)
        assert excinfo.value.code == VALIDATION_ERROR
    with pytest.raises(QawError) as excinfo:
        case_scoring_service.submit_case_scores(root, SLUG, ["not-a-dict"])
    assert excinfo.value.code == VALIDATION_ERROR
    # 非法提交一律不落盘。
    assert not scores_dir.exists() or not list(scores_dir.iterdir())


def test_submit_missing_requirement(req_env) -> None:
    with pytest.raises(QawError) as excinfo:
        case_scoring_service.submit_case_scores(req_env["root"], "no-such-req", _fake_score(
            case_scoring_service.get_scoring_context(
                req_env["conn"], PROJECT_ID, req_env["root"], SLUG
            )
        ))
    assert excinfo.value.code == "NOT_FOUND"
    assert case_scoring_service.list_score_reports(req_env["root"], SLUG) == []


def _make_api_app(cfg: WorkbenchConfig) -> FastAPI:
    app = FastAPI()
    app.state.config = cfg

    @app.exception_handler(QawError)
    async def _handle_qaw_error(request: Request, exc: QawError) -> Response:
        return render_error(request, exc)

    app.include_router(scoring_api_routes.router)
    return app


def test_api_six_endpoints_and_post_roundtrip(req_env, tmp_path: Path) -> None:
    cfg = WorkbenchConfig.from_env(tmp_path / "api-data")
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, req_env["root"])
        requirement_case_service.submit_cases_as_drafts(
            conn, PROJECT_ID, req_env["root"], SLUG, [f"{SLUG}-r1-1"], operator="tester"
        )
    finally:
        conn.close()
    app = _make_api_app(cfg)
    # 对照用的 context 必须从 API 用的同一个库（cfg.db_path，含已提交的草案）取，
    # 否则覆盖关系里的 existing_case_ids 会对不上。
    api_conn = connect(cfg.db_path)
    try:
        context = case_scoring_service.get_scoring_context(
            api_conn, PROJECT_ID, req_env["root"], SLUG
        )
    finally:
        api_conn.close()
    with TestClient(app) as client:
        doc = client.get(f"/api/scoring/requirements/{SLUG}/doc", params={"project_id": PROJECT_ID})
        assert doc.status_code == 200
        assert doc.json()["data"]["title"] == "按状态查询宠物"
        assert doc.json()["data"] == context["requirement"]

        generated = client.get(
            f"/api/scoring/requirements/{SLUG}/cases/generated", params={"project_id": PROJECT_ID}
        )
        assert generated.status_code == 200
        assert generated.json()["data"] == context["generated_cases"]
        assert len(generated.json()["data"]) == 8

        existing = client.get(
            f"/api/scoring/requirements/{SLUG}/cases/existing", params={"project_id": PROJECT_ID}
        )
        assert existing.status_code == 200
        assert existing.json()["data"]["coverage"] == context["coverage"]
        assert len(existing.json()["data"]["existing_cases"]) == 1
        assert existing.json()["data"]["existing_cases"][0]["rule_no"] == "R1"

        rubric = client.get("/api/scoring/rubric")
        assert rubric.status_code == 200
        assert rubric.json()["data"] == case_scoring_service.get_scoring_rubric()

        empty = client.get(f"/api/scoring/requirements/{SLUG}/scores", params={"project_id": PROJECT_ID})
        assert empty.status_code == 200
        assert empty.json()["data"] == []

        posted = client.post(
            f"/api/scoring/requirements/{SLUG}/scores",
            params={"project_id": PROJECT_ID},
            json=_fake_score(context),
        )
        assert posted.status_code == 200
        assert posted.json()["ok"] is True
        assert Path(posted.json()["data"]["json_path"]).is_file()

        listed = client.get(f"/api/scoring/requirements/{SLUG}/scores", params={"project_id": PROJECT_ID})
        assert listed.status_code == 200
        assert len(listed.json()["data"]) == 1
        assert listed.json()["data"][0]["total_score"] == 98

        bad = client.post(
            f"/api/scoring/requirements/{SLUG}/scores",
            params={"project_id": PROJECT_ID},
            json={"total_score": 101},
        )
        assert bad.status_code == 400
        assert bad.json()["ok"] is False

        missing = client.get("/api/scoring/requirements/no-such-req/doc", params={"project_id": PROJECT_ID})
        assert missing.status_code == 404


def test_mcp_tools_register_and_call(req_env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("mcp")
    from mcp.server.fastmcp import FastMCP

    data_dir = tmp_path / "mcp-data"
    db_path = data_dir / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, req_env["root"])
    finally:
        conn.close()
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))

    mcp = FastMCP("test-scoring")
    register_scoring_tools(mcp)
    assert set(SCORING_TOOL_NAMES) == {
        "get_requirement_doc",
        "list_generated_cases",
        "list_existing_cases",
        "get_scoring_rubric",
        "submit_case_scores",
        "list_score_reports",
    }
    tools = asyncio.run(mcp.list_tools())
    assert set(SCORING_TOOL_NAMES) <= {tool.name for tool in tools}

    def _payload(result: Any) -> dict[str, Any]:
        if isinstance(result, dict):
            return result
        if isinstance(result, tuple):
            for item in result:
                if isinstance(item, dict):
                    return item
            result = result[0]
        blocks = list(result)
        assert blocks, "MCP 工具返回为空"
        return json.loads(getattr(blocks[0], "text", ""))

    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )
    rubric = _payload(asyncio.run(mcp.call_tool("get_scoring_rubric", {})))
    assert rubric["ok"] is True
    assert rubric["data"] == case_scoring_service.get_scoring_rubric()

    doc = _payload(
        asyncio.run(mcp.call_tool("get_requirement_doc", {"project_id": PROJECT_ID, "slug": SLUG}))
    )
    assert doc["ok"] is True
    assert doc["data"] == context["requirement"]

    generated = _payload(
        asyncio.run(mcp.call_tool("list_generated_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
    )
    assert generated["ok"] is True
    assert generated["data"] == context["generated_cases"]

    existing = _payload(
        asyncio.run(mcp.call_tool("list_existing_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
    )
    assert existing["ok"] is True
    assert existing["data"]["coverage"] == context["coverage"]

    submitted = _payload(
        asyncio.run(
            mcp.call_tool(
                "submit_case_scores",
                {"project_id": PROJECT_ID, "slug": SLUG, "payload": _fake_score(context)},
            )
        )
    )
    assert submitted["ok"] is True
    assert Path(submitted["data"]["json_path"]).is_file()

    reports = _payload(
        asyncio.run(mcp.call_tool("list_score_reports", {"project_id": PROJECT_ID, "slug": SLUG}))
    )
    assert reports["ok"] is True
    assert len(reports["data"]) == 1
    assert reports["data"][0]["total_score"] == 98

    failed = _payload(
        asyncio.run(
            mcp.call_tool(
                "submit_case_scores",
                {"project_id": PROJECT_ID, "slug": SLUG, "payload": {"total_score": 101}},
            )
        )
    )
    assert failed["ok"] is False
    assert failed["error"]["code"] == VALIDATION_ERROR


def test_fake_scorer_end_to_end(req_env) -> None:
    """完整闭环：取需求文档 → 取用例 → 假打分器打分 → 提交 → 落盘正确 → API 能读回。"""
    conn, root = req_env["conn"], req_env["root"]
    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
    assert context["requirement"]["slug"] == SLUG
    assert len(context["generated_cases"]) == 8
    payload = _fake_score(context)
    result = case_scoring_service.submit_case_scores(root, SLUG, payload)
    assert json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))["total_score"] == 98
    reports = case_scoring_service.list_score_reports(root, SLUG)
    assert len(reports) == 1 and reports[0]["total_score"] == 98
