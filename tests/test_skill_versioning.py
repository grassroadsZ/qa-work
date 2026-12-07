"""Skill 版本化 + 服务端版本校验 + 知识库优先 + 套件场景化测试。

覆盖（V12 / V13 / V14 对应项）：
- 版本号返回：rubric / schema.json / SKILL.md / GET /api/agent/skill-versions
  均带版本；打分落盘记录带 skill_version。
- 声明不支持版本被中文错误拒绝：打分提交、agent 生成入口、MCP 工具。
- 缺省版本正常处理：不传 skill_version 时按当前版本处理并记录。
- 知识库优先步骤的 API 可达性：确定性假 agent 流程（不调真实模型）
  先调 GET /api/agent/knowledge 再打分；无相关条目时在缺口里注明。
- 套件场景化：agent 创建套件并关联需求（REST + MCP 同一份结构）。

一期工作台不提供内置 AI 能力：本文件只用确定性假打分器，不调模型。
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core import QawError, case_scoring_service, knowledge_service, skill_versions
from qaw.core.errors import VALIDATION_ERROR
from qaw.db import connect, init_db
from qaw.interfaces.mcp.requirement_case_tools import register_requirement_case_tools
from qaw.interfaces.mcp.scoring_tools import register_scoring_tools
from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
from qaw.interfaces.web.common import render_error
from qaw.interfaces.web.routes import agent_api as agent_api_routes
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


@pytest.fixture()
def req_env(tmp_path: Path):
    """临时挂载项目 + 需求文档 + 内存 SQLite。"""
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
    """确定性假打分器：与 test_general_workbench_scoring.py 同一份口径。"""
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


def _make_api_app(cfg: WorkbenchConfig) -> FastAPI:
    app = FastAPI()
    app.state.config = cfg

    @app.exception_handler(QawError)
    async def _handle_qaw_error(request: Request, exc: QawError) -> Response:
        return render_error(request, exc)

    app.include_router(scoring_api_routes.router)
    app.include_router(agent_api_routes.router)
    app.include_router(agent_api_routes.knowledge_alias_router)
    return app


@pytest.fixture()
def api_client(req_env, tmp_path: Path):
    """TestClient + 已挂载项目的 API 库（scoring_api 与 agent_api 共用）。"""
    cfg = WorkbenchConfig.from_env(tmp_path / "api-data")
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, req_env["root"])
    finally:
        conn.close()
    app = _make_api_app(cfg)
    with TestClient(app) as client:
        yield {"client": client, "cfg": cfg, "root": req_env["root"]}


# ---------------------------------------------------------------------------
# 版本注册表（REST 与 MCP 共用的唯一事实来源）
# ---------------------------------------------------------------------------


def test_skill_versions_registry() -> None:
    assert skill_versions.current_version("case_scoring") == "1.0.0"
    assert skill_versions.current_version("api_case_authoring") == "1.0.0"
    assert skill_versions.skill_version_id("case_scoring") == "case_scoring@1.0.0"
    assert skill_versions.supported_versions("case_scoring") == ["1.0.0"]
    overview = skill_versions.list_skill_versions()
    assert overview["case_scoring"]["current"] == "1.0.0"
    assert overview["api_case_authoring"]["skill_version"] == "api_case_authoring@1.0.0"
    assert overview["case_scoring"]["platform_version"] == "0.1.0"
    assert overview["case_scoring"]["revisions"]

    # 缺省按当前版本处理。
    assert (
        skill_versions.resolve_skill_version("case_scoring", None) == "case_scoring@1.0.0"
    )
    assert skill_versions.resolve_skill_version("case_scoring", "") == "case_scoring@1.0.0"
    # 两种写法都接受。
    assert (
        skill_versions.resolve_skill_version("case_scoring", "1.0.0") == "case_scoring@1.0.0"
    )
    assert (
        skill_versions.resolve_skill_version("case_scoring", "case_scoring@1.0.0")
        == "case_scoring@1.0.0"
    )

    # 不支持的版本：中文错误，不静默按新版执行。
    with pytest.raises(QawError) as excinfo:
        skill_versions.resolve_skill_version("case_scoring", "case_scoring@9.9.9")
    assert excinfo.value.code == VALIDATION_ERROR
    assert "不支持的 skill 版本" in excinfo.value.message
    assert "9.9.9" in excinfo.value.message
    with pytest.raises(QawError) as excinfo:
        skill_versions.resolve_skill_version("case_scoring", "0.9.0")
    assert excinfo.value.code == VALIDATION_ERROR
    # 与入口不符的 skill 名同样拒绝。
    with pytest.raises(QawError) as excinfo:
        skill_versions.resolve_skill_version("case_scoring", "api_case_authoring@1.0.0")
    assert excinfo.value.code == VALIDATION_ERROR


def test_rubric_and_schemas_carry_version() -> None:
    rubric = case_scoring_service.get_scoring_rubric()
    assert rubric["version"] == "1.0.0"
    assert rubric["skill"] == "case_scoring@1.0.0"
    assert rubric["total_max"] == 100

    skills_dir = Path(case_scoring_service.__file__).resolve().parent.parent / "skills"
    scoring_schema = json.loads(
        (skills_dir / "case_scoring" / "schema.json").read_text(encoding="utf-8")
    )
    authoring_schema = json.loads(
        (skills_dir / "api_case_authoring" / "schema.json").read_text(encoding="utf-8")
    )
    assert scoring_schema["version"] == "1.0.0"
    assert authoring_schema["version"] == "1.0.0"

    scoring_skill = (skills_dir / "case_scoring" / "SKILL.md").read_text(encoding="utf-8")
    authoring_skill = (skills_dir / "api_case_authoring" / "SKILL.md").read_text(encoding="utf-8")
    assert "case_scoring@1.0.0" in scoring_skill
    assert "api_case_authoring@1.0.0" in authoring_skill
    # 两份 skill 都写明了知识库优先与版本声明要求。
    assert "query_knowledge" in scoring_skill
    assert "query_knowledge" in authoring_skill
    assert "skill_version" in scoring_skill
    assert "skill_version" in authoring_skill
    # 套件场景化写进编写 skill；知识库写入口与需求文档写入口的区分写明。
    assert "create_suite" in authoring_skill
    assert "需求文档写入口" in authoring_skill


def test_api_version_endpoints(api_client) -> None:
    client = api_client["client"]

    versions = client.get("/api/agent/skill-versions")
    assert versions.status_code == 200
    data = versions.json()["data"]
    assert data["case_scoring"]["current"] == "1.0.0"
    assert data["case_scoring"]["skill_version"] == "case_scoring@1.0.0"
    assert data["api_case_authoring"]["supported"] == ["1.0.0"]

    rubric = client.get("/api/scoring/rubric")
    assert rubric.status_code == 200
    assert rubric.json()["data"]["version"] == "1.0.0"

    scoring_schema = client.get("/api/scoring/schema")
    assert scoring_schema.status_code == 200
    assert scoring_schema.json()["data"]["version"] == "1.0.0"

    authoring_schema = client.get("/api/agent/schema")
    assert authoring_schema.status_code == 200
    assert authoring_schema.json()["data"]["version"] == "1.0.0"


# ---------------------------------------------------------------------------
# 打分提交：缺省版本正常处理，不支持版本被中文错误拒绝
# ---------------------------------------------------------------------------


def test_scores_submit_default_skill_version(req_env, api_client) -> None:
    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )
    payload = _fake_score(context)  # 不带 skill_version
    posted = api_client["client"].post(
        f"/api/scoring/requirements/{SLUG}/scores",
        params={"project_id": PROJECT_ID},
        json=payload,
    )
    assert posted.status_code == 200
    assert posted.json()["ok"] is True
    assert posted.json()["data"]["summary"]["skill_version"] == "case_scoring@1.0.0"
    record = json.loads(Path(posted.json()["data"]["json_path"]).read_text(encoding="utf-8"))
    assert record["skill_version"] == "case_scoring@1.0.0"
    assert record["rubric_version"] == "1.0.0"
    md_text = Path(posted.json()["data"]["md_path"]).read_text(encoding="utf-8")
    assert "case_scoring@1.0.0" in md_text
    # 历史记录读回时同样带绑定版本。
    listed = api_client["client"].get(
        f"/api/scoring/requirements/{SLUG}/scores", params={"project_id": PROJECT_ID}
    )
    assert listed.json()["data"][0]["skill_version"] == "case_scoring@1.0.0"


def test_scores_submit_rejects_unsupported_version(req_env, api_client) -> None:
    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )
    payload = _fake_score(context)
    payload["skill_version"] = "case_scoring@9.9.9"
    posted = api_client["client"].post(
        f"/api/scoring/requirements/{SLUG}/scores",
        params={"project_id": PROJECT_ID},
        json=payload,
    )
    assert posted.status_code == 400
    assert posted.json()["ok"] is False
    assert "不支持的 skill 版本" in posted.json()["error"]["message"]
    assert "9.9.9" in posted.json()["error"]["message"]
    # 被拒绝的提交不落盘。
    scores_dir = req_env["root"] / ".qaw" / "requirements" / SLUG / "scores"
    assert not scores_dir.exists() or not list(scores_dir.iterdir())


def test_scores_submit_accepts_declared_versions(req_env) -> None:
    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )
    for declared in ("1.0.0", "case_scoring@1.0.0"):
        payload = _fake_score(context)
        payload["skill_version"] = declared
        result = case_scoring_service.submit_case_scores(req_env["root"], SLUG, payload)
        record = json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))
        assert record["skill_version"] == "case_scoring@1.0.0"
    # 升级不改已落盘结果：两条记录都沿用提交时绑定的版本。
    reports = case_scoring_service.list_score_reports(req_env["root"], SLUG)
    assert len(reports) == 2
    assert all(item["skill_version"] == "case_scoring@1.0.0" for item in reports)


# ---------------------------------------------------------------------------
# agent 生成入口：任务开始时声明版本
# ---------------------------------------------------------------------------


def test_agent_generate_validates_skill_version(api_client) -> None:
    client = api_client["client"]
    body = {"project_id": PROJECT_ID}

    # 缺省版本：正常处理，响应返回本次任务绑定的版本。
    default = client.post(f"/api/agent/requirements/{SLUG}/cases/generate", json=body)
    assert default.status_code == 200
    assert default.json()["skill_version"] == "api_case_authoring@1.0.0"
    assert len(default.json()["data"]) == 8

    declared = client.post(
        f"/api/agent/requirements/{SLUG}/cases/generate",
        json={**body, "skill_version": "1.0.0"},
    )
    assert declared.status_code == 200
    assert declared.json()["skill_version"] == "api_case_authoring@1.0.0"

    bad = client.post(
        f"/api/agent/requirements/{SLUG}/cases/generate",
        json={**body, "skill_version": "api_case_authoring@9.9.9"},
    )
    assert bad.status_code == 400
    assert bad.json()["ok"] is False
    assert "不支持的 skill 版本" in bad.json()["error"]["message"]

    wrong_skill = client.post(
        f"/api/agent/requirements/{SLUG}/cases/generate",
        json={**body, "skill_version": "case_scoring@1.0.0"},
    )
    assert wrong_skill.status_code == 400
    assert wrong_skill.json()["ok"] is False


# ---------------------------------------------------------------------------
# 知识库优先：确定性假 agent 流程（不调真实模型）
# ---------------------------------------------------------------------------


def test_knowledge_read_endpoint_reachable(api_client) -> None:
    client = api_client["client"]
    # 知识库为空时：可达，返回空列表。
    empty = client.get(
        "/api/agent/knowledge", params={"project_id": PROJECT_ID, "q": "宠物"}
    )
    assert empty.status_code == 200
    assert empty.json()["data"] == []

    # 写一条知识（经服务层，模拟人或 agent 事先写回的业务知识）。
    conn = connect(api_client["cfg"].db_path)
    try:
        knowledge_service.save_knowledge(
            conn,
            PROJECT_ID,
            topic="business_rule",
            title="状态非法时返回空列表",
            content_md="按状态查询宠物时，status 传非法值返回空列表，不报错。",
            tags=["宠物", "状态查询"],
            verified_by="tester",
        )
    finally:
        conn.close()

    found = client.get(
        "/api/agent/knowledge", params={"project_id": PROJECT_ID, "q": "状态"}
    )
    assert found.status_code == 200
    assert len(found.json()["data"]) == 1
    assert found.json()["data"][0]["title"] == "状态非法时返回空列表"
    assert found.json()["data"][0]["topic"] == "business_rule"

    # 按主题过滤：不匹配的主题查不到。
    by_topic = client.get(
        "/api/agent/knowledge",
        params={"project_id": PROJECT_ID, "topic": "flaky_verdict"},
    )
    assert by_topic.status_code == 200
    assert by_topic.json()["data"] == []

    # 非法主题返回中文错误。
    bad_topic = client.get(
        "/api/agent/knowledge",
        params={"project_id": PROJECT_ID, "topic": "no-such-topic"},
    )
    assert bad_topic.status_code == 400
    assert bad_topic.json()["ok"] is False

    # 兼容别名 GET /api/knowledge：与 /api/agent/knowledge 同一只读 handler，
    # 查询与主题过滤行为一致。
    alias_found = client.get(
        "/api/knowledge", params={"project_id": PROJECT_ID, "q": "状态"}
    )
    assert alias_found.status_code == 200
    assert alias_found.json()["data"] == found.json()["data"]
    alias_empty = client.get(
        "/api/knowledge",
        params={"project_id": PROJECT_ID, "topic": "flaky_verdict"},
    )
    assert alias_empty.status_code == 200
    assert alias_empty.json()["data"] == []


def test_fake_agent_flow_queries_knowledge_before_scoring(req_env, api_client) -> None:
    """假 agent 打分流程：先查知识库 → 取 rubric → 打分 → 提交。

    知识库为空时，假打分器在缺口里注明“无相关知识条目”，再提交；
    提交的打分结果落盘正确，且带 skill_version。
    """
    client = api_client["client"]
    knowledge = client.get(
        "/api/agent/knowledge", params={"project_id": PROJECT_ID, "q": "按状态查询宠物"}
    )
    assert knowledge.status_code == 200
    assert knowledge.json()["data"] == []

    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )
    payload = _fake_score(context)
    payload["gaps"].append(
        {
            "rule_no": "R2",
            "description": "知识库中无 R2 边界情形的相关条目，边界判定仅依据需求文档",
            "severity": "low",
        }
    )
    posted = client.post(
        f"/api/scoring/requirements/{SLUG}/scores",
        params={"project_id": PROJECT_ID},
        json=payload,
    )
    assert posted.status_code == 200
    record = json.loads(Path(posted.json()["data"]["json_path"]).read_text(encoding="utf-8"))
    assert record["skill_version"] == "case_scoring@1.0.0"
    assert any("知识库中无" in gap["description"] for gap in record["gaps"])


# ---------------------------------------------------------------------------
# 套件场景化：agent 创建套件并关联需求（REST）
# ---------------------------------------------------------------------------


def test_agent_create_suite_with_requirement(api_client) -> None:
    client = api_client["client"]
    steps = [{"kind": "pytest", "target": "tests/test_pet.py::test_find_by_status"}]
    created = client.post(
        "/api/agent/suites",
        json={
            "project_id": PROJECT_ID,
            "name": "宠物医院-全部读接口",
            "environment": "test",
            "steps": steps,
            "requirement_slug": SLUG,
        },
    )
    assert created.status_code == 200
    data = created.json()["data"]
    assert data["name"] == "宠物医院-全部读接口"
    assert data["requirement_slug"] == SLUG
    # 列式落列：关联不再写进 description，description 保持调用方原样。
    assert f"关联需求：{SLUG}" not in (data["description"] or "")
    assert created.json()["skill_version"] == "api_case_authoring@1.0.0"

    listed = client.get("/api/agent/suites", params={"project_id": PROJECT_ID})
    assert listed.status_code == 200
    assert len(listed.json()["data"]) == 1
    assert listed.json()["data"][0]["requirement_slug"] == SLUG
    assert listed.json()["data"][0]["steps"][0]["target"] == (
        "tests/test_pet.py::test_find_by_status"
    )

    # 按归属过滤：只返回归属该需求的套件。
    filtered = client.get(
        "/api/agent/suites",
        params={"project_id": PROJECT_ID, "requirement_slug": SLUG},
    )
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()["data"]] == [data["id"]]
    filtered_empty = client.get(
        "/api/agent/suites",
        params={"project_id": PROJECT_ID, "requirement_slug": "no-such-req"},
    )
    assert filtered_empty.status_code == 200
    assert filtered_empty.json()["data"] == []

    # 不关联需求也能创建（requirement_slug 为空）。
    plain = client.post(
        "/api/agent/suites",
        json={
            "project_id": PROJECT_ID,
            "name": "未关联套件",
            "environment": "test",
            "steps": steps,
        },
    )
    assert plain.status_code == 200
    assert plain.json()["data"]["requirement_slug"] == ""

    # 关联不存在的需求：直接拒绝。
    missing = client.post(
        "/api/agent/suites",
        json={
            "project_id": PROJECT_ID,
            "name": "坏套件",
            "environment": "test",
            "steps": steps,
            "requirement_slug": "no-such-req",
        },
    )
    assert missing.status_code == 404

    # 不支持的 skill 版本：中文错误拒绝。
    bad_version = client.post(
        "/api/agent/suites",
        json={
            "project_id": PROJECT_ID,
            "name": "坏套件",
            "environment": "test",
            "steps": steps,
            "skill_version": "api_case_authoring@2.0.0",
        },
    )
    assert bad_version.status_code == 400
    assert "不支持的 skill 版本" in bad_version.json()["error"]["message"]

    # 空步骤同样被套件校验拒绝。
    empty_steps = client.post(
        "/api/agent/suites",
        json={
            "project_id": PROJECT_ID,
            "name": "空套件",
            "environment": "test",
            "steps": [],
        },
    )
    assert empty_steps.status_code == 400


# ---------------------------------------------------------------------------
# MCP：版本校验与套件创建工具
# ---------------------------------------------------------------------------


def _tool_payload(result: Any) -> dict[str, Any]:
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


def test_mcp_version_validation_and_create_suite(
    req_env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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

    mcp = FastMCP("test-skill-versioning")
    register_scoring_tools(mcp)
    register_requirement_case_tools(mcp)
    register_suite_tools(mcp)
    assert set(SUITE_TOOL_NAMES) == {"list_suites", "run_suite", "create_suite"}
    tools = asyncio.run(mcp.list_tools())
    assert {"create_suite", "submit_case_scores", "generate_requirement_cases"} <= {
        tool.name for tool in tools
    }

    context = case_scoring_service.get_scoring_context(
        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
    )

    # 打分提交：不支持的版本返回中文错误，不落盘。
    bad_score = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "submit_case_scores",
                {
                    "project_id": PROJECT_ID,
                    "slug": SLUG,
                    "payload": {**_fake_score(context), "skill_version": "case_scoring@0.1.0"},
                },
            )
        )
    )
    assert bad_score["ok"] is False
    assert "不支持的 skill 版本" in bad_score["error"]["message"]

    # 打分提交：缺省版本正常处理，落盘记录带版本。
    submitted = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "submit_case_scores",
                {"project_id": PROJECT_ID, "slug": SLUG, "payload": _fake_score(context)},
            )
        )
    )
    assert submitted["ok"] is True
    record = json.loads(Path(submitted["data"]["json_path"]).read_text(encoding="utf-8"))
    assert record["skill_version"] == "case_scoring@1.0.0"

    # 生成入口：不支持的版本返回中文错误。
    bad_generate = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "generate_requirement_cases",
                {
                    "project_id": PROJECT_ID,
                    "slug": SLUG,
                    "skill_version": "api_case_authoring@2.0.0",
                },
            )
        )
    )
    assert bad_generate["ok"] is False
    assert "不支持的 skill 版本" in bad_generate["error"]["message"]

    # 生成入口：缺省版本正常处理，返回绑定版本。
    generated = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "generate_requirement_cases",
                {"project_id": PROJECT_ID, "slug": SLUG},
            )
        )
    )
    assert generated["ok"] is True
    assert generated["data"]["skill_version"] == "api_case_authoring@1.0.0"
    assert len(generated["data"]["cases"]) == 8

    # 套件创建：关联需求，同一份结构。
    created = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "create_suite",
                {
                    "project_id": PROJECT_ID,
                    "name": "宠物医院-就诊业务流程",
                    "environment": "test",
                    "steps": [
                        {"kind": "pytest", "target": "tests/test_pet.py::test_find_by_status"}
                    ],
                    "requirement_slug": SLUG,
                },
            )
        )
    )
    assert created["ok"] is True
    assert created["data"]["requirement_slug"] == SLUG
    # 列式落列：关联不再写进 description。
    assert f"关联需求：{SLUG}" not in (created["data"]["description"] or "")
    assert created["data"]["skill_version"] == "api_case_authoring@1.0.0"

    listed = _tool_payload(
        asyncio.run(mcp.call_tool("list_suites", {"project_id": PROJECT_ID}))
    )
    assert listed["ok"] is True
    assert [item["id"] for item in listed["data"]] == [created["data"]["id"]]
    assert listed["data"][0]["requirement_slug"] == SLUG

    # MCP list_suites 按归属过滤：只返回归属该需求的套件。
    listed_filtered = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "list_suites",
                {"project_id": PROJECT_ID, "requirement_slug": SLUG},
            )
        )
    )
    assert listed_filtered["ok"] is True
    assert [item["id"] for item in listed_filtered["data"]] == [created["data"]["id"]]

    # 套件创建：关联不存在的需求被拒绝。
    missing = _tool_payload(
        asyncio.run(
            mcp.call_tool(
                "create_suite",
                {
                    "project_id": PROJECT_ID,
                    "name": "坏套件",
                    "environment": "test",
                    "steps": [
                        {"kind": "pytest", "target": "tests/test_pet.py::test_find_by_status"}
                    ],
                    "requirement_slug": "no-such-req",
                },
            )
        )
    )
    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"
