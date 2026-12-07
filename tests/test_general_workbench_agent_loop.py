"""通用工作台 AI 闭环验证：模拟外部 agent 全程无点击走完闭环。

确定性假 agent（不调真实模型），按 ``qaw/skills/api_case_authoring/SKILL.md``
走完整回路，全部经 REST API（TestClient）+ 同步 Worker：

    读需求文档 → 生成用例 → 提交草案 → 确认 → 渲染过 4 道门禁 →
    采纳落盘（显式 approved=True；先验缺省 approved 被拒）→ 执行通过 →
    故意改错一条用例 → 重新过门禁 → 重新执行失败 → 读失败归因 →
    调整用例回正确断言 → 重过门禁 → 重执行通过 → 导出自动化测试工程。

另覆盖 MCP 草案工具（get/confirm/apply）与“缺省 approved 拒绝落盘”。
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core.worker import Worker
from qaw.db import connect, init_db
from qaw.interfaces.web.app import create_app

PROJECT_ID = "agent-loop-demo"
SLUG = "demo-items"

INDEX_MD = """\
---
id: demo-items
title: 按状态查询商品
status: draft
version: "1"
owner: tester
linked_endpoints:
  - GET /items?status=available
related_requirements: []
---

# 按状态查询商品

## 背景

商品列表按状态筛选。

## 业务目标

合法状态返回非空列表，非法状态返回空列表。

## 适用范围

商品查询接口。

## 业务规则

| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 传入 status=available | 返回在售商品列表，列表非空 | high | GET /items?status=available | 正向查询 | 状态为非法值时返回空列表 |
| R2 | 传入已存在的商品 ID | 返回该商品详情，id 与传入一致 | medium | GET /items/{itemId} | 正向查询 | 不存在的 ID 返回 404 |
"""

DEMO_API = '''"""Demo 商品服务：确定性本地实现，不联网。"""

ITEMS = [
    {"id": 1, "name": "apple", "status": "available"},
    {"id": 2, "name": "banana", "status": "available"},
]


def list_items(status: str) -> list[dict]:
    """按状态查询商品，返回商品列表。"""
    return [item for item in ITEMS if item["status"] == status]


def get_item(item_id: int) -> dict:
    """按 ID 查询商品。"""
    for item in ITEMS:
        if item["id"] == item_id:
            return item
    raise KeyError(f"no such item: {item_id}")
'''

TEST_FILE = '''"""Demo 商品用例。"""

from services.demo_api import list_items
'''


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_config(project_id: str) -> dict[str, Any]:
    return {
        "project": {
            "id": project_id,
            "name": "Agent 闭环示例",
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
            # ruff 门禁必须打开：refactor_case 曾因重复定义（F811）导致调整回路
            # 永远过不了门禁，ruff 关着时该失败被掩盖（见 BUG-1 回归）。
            "ruff_enabled": True,
            "collect_only": False,
            "forbid_raw_sleep": False,
            "require_docstring_title": False,
            "require_assertion": False,
        },
    }


@pytest.fixture()
def loop_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """临时项目 + DB + Web 客户端 + 同步 Worker，全部本地确定性执行。"""
    root = tmp_path / "demo-shop"
    (root / "services").mkdir(parents=True)
    (root / "services" / "demo_api.py").write_text(DEMO_API, encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_demo.py").write_text(TEST_FILE, encoding="utf-8")
    doc_dir = root / ".qaw" / "requirements" / SLUG
    doc_dir.mkdir(parents=True)
    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
    data_dir = tmp_path / "data"
    cfg = WorkbenchConfig.from_env(data_dir=data_dir)
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        conn.execute(
            """
            INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                PROJECT_ID,
                "Agent 闭环示例",
                str(root),
                "generic_pytest",
                json.dumps(_project_config(PROJECT_ID), ensure_ascii=False),
                _now(),
            ),
        )
        conn.execute(
            """
            INSERT INTO capabilities
                (id, project_id, kind, module_name, symbol_name, signature,
                 summary, file_path, line_no, is_write_op, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "cap-list_items",
                PROJECT_ID,
                "service_method",
                "services.demo_api",
                "list_items",
                "(status: str)",
                "",
                "services/demo_api.py",
                1,
                0,
                _now(),
            ),
        )
        # 接口快照行：导出自动化测试工程时按 (method, path) 补参数 Schema，
        # 否则 /items/{itemId} 的路径参数无处可取，导出会报缺少路径参数。
        conn.execute(
            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
            "VALUES ('snap-1', ?, 'openapi', 'v1', 'x', ?)",
            (PROJECT_ID, _now()),
        )
        for endpoint_id, path, schema in (
            (
                "ep-items",
                "/items",
                {
                    "query": {"properties": {"status": {"type": "string"}}, "required": ["status"]},
                    "path": {"properties": {}, "required": []},
                    "body": {"properties": {}, "required": []},
                },
            ),
            (
                "ep-item",
                "/items/{itemId}",
                {
                    "query": {"properties": {}, "required": []},
                    "path": {"properties": {"itemId": {"type": "integer"}}, "required": ["itemId"]},
                    "body": {"properties": {}, "required": []},
                },
            ),
        ):
            conn.execute(
                "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
                "VALUES (?, ?, 'snap-1', 'GET', ?, ?, '[]')",
                (endpoint_id, PROJECT_ID, path, json.dumps(schema, ensure_ascii=False)),
            )
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
    app = create_app(cfg, start_worker=False)
    worker = Worker(cfg.db_path, poll_interval=0.01, runs_dir=tmp_path / "runs")
    try:
        with TestClient(app) as client:
            yield {"client": client, "root": root, "worker": worker, "data_dir": data_dir}
    finally:
        worker.close()


def _post(client: TestClient, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.post(path, json=payload)
    assert response.status_code == 200, response.text[:600]
    body = response.json()
    assert body["ok"] is True, body
    return body["data"]


def _get(client: TestClient, path: str) -> dict[str, Any]:
    response = client.get(path)
    assert response.status_code == 200, response.text[:600]
    body = response.json()
    assert body["ok"] is True, body
    return body["data"]


def _run_to_completion(env: dict[str, Any], nodeid: str) -> dict[str, Any]:
    """假 agent 的执行一步：入队 → Worker 同步跑完 → 读结果。"""
    client = env["client"]
    run = _post(
        client,
        "/api/agent/runs",
        {"project_id": PROJECT_ID, "env": "test", "targets": [nodeid]},
    )
    assert env["worker"].run_once() is True
    result = _get(client, f"/api/agent/runs/{run['id']}")
    assert result["status"] in {"passed", "failed", "error", "cancelled"}, result
    return result


def _adopt_case(env: dict[str, Any], spec: dict[str, Any], draft_type: str = "pytest_case") -> str:
    """假 agent 的采纳一步：提交 → 渲染过门禁 → 确认 → 显式批准落盘。"""
    client = env["client"]
    draft = _post(
        client,
        "/api/agent/drafts",
        {"project_id": PROJECT_ID, "draft_type": draft_type, "spec": spec},
    )
    assert draft["status"] == "editing"
    draft_id = draft["id"]
    confirmed = _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})
    assert confirmed["status"] == "confirmed"
    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
    assert rendered["status"] == "gate_passed", rendered["gate_report"]
    applied = _post(client, f"/api/agent/drafts/{draft_id}/apply", {"approved": True})
    assert applied["status"] == "applied"
    assert applied["written_files"], applied
    return draft_id


def test_fake_agent_full_loop_no_clicks(loop_env: dict[str, Any]) -> None:
    """读需求 → 生成 → 提交 → 门禁 → 采纳 → 执行 → 故意失败 → 归因 → 调整 → 重跑通过 → 导出。"""
    client = loop_env["client"]

    # 1. 读需求文档。
    doc = _get(client, f"/api/scoring/requirements/{SLUG}/doc?project_id={PROJECT_ID}")
    assert doc["id"] == SLUG
    assert len(doc["rules"]) == 2

    # 2. 生成用例：每条规则 1 正向 + 1 边界，共 4 条。
    cases = _post(
        client,
        f"/api/agent/requirements/{SLUG}/cases/generate",
        {"project_id": PROJECT_ID},
    )
    assert len(cases) == 4
    r1 = next(case for case in cases if case["id"] == f"{SLUG}-r1-1")
    spec = r1["spec"]
    nodeid = f"{spec['target_file']}::{spec['function_name']}"

    # 3–5. 提交草案 → 确认 → 渲染过门禁 → 缺省 approved 拒绝落盘（红线）→ 显式批准落盘。
    draft = _post(
        client,
        "/api/agent/drafts",
        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": spec},
    )
    draft_id = draft["id"]
    _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})
    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
    assert rendered["status"] == "gate_passed", rendered["gate_report"]
    denied = client.post(f"/api/agent/drafts/{draft_id}/apply", json={})
    assert denied.status_code == 400
    assert "approved" in denied.text
    applied = _post(client, f"/api/agent/drafts/{draft_id}/apply", {"approved": True})
    assert applied["status"] == "applied"
    assert spec["target_file"] in applied["written_files"]

    # 6. 执行通过。
    result = _run_to_completion(loop_env, nodeid)
    assert result["status"] == "passed", result
    assert result["summary"]["passed"] == 1

    # 7. 故意改错：把断言改成恒假的 data == []，重走提交 → 确认 → 门禁 → 采纳 → 执行失败。
    bad_spec = dict(spec)
    bad_spec["assertions"] = [{"expr": "data == []", "message": "故意写错的断言"}]
    _adopt_case(loop_env, bad_spec, draft_type="refactor_case")
    failed = _run_to_completion(loop_env, nodeid)
    assert failed["status"] == "failed", failed
    assert failed["summary"]["failed"] == 1

    # 8. 读失败归因：应为疑似缺陷（bug），证据含失败断言。
    defect = _post(
        client,
        "/api/agent/defects/from-run",
        {"project_id": PROJECT_ID, "run_id": failed["id"], "nodeid": nodeid},
    )
    assert defect["category"] == "bug", defect
    assert "data == []" in defect["evidence_md"]

    # 9. 调整回正确断言，重走提交 → 确认 → 门禁 → 采纳 → 执行通过。
    fixed_spec = dict(spec)
    fixed_spec["assertions"] = [{"expr": "data is not None", "message": "调用应返回非空结果"}]
    _adopt_case(loop_env, fixed_spec, draft_type="refactor_case")
    result = _run_to_completion(loop_env, nodeid)
    assert result["status"] == "passed", result

    # 10. 导出自动化测试工程（zip，门禁通过后才给下载）。
    response = client.post(f"/requirements/{SLUG}/apitest.zip", data={})
    assert response.status_code == 200, response.text[:500]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert "pytest.ini" in archive.namelist()
    assert "README.md" in archive.namelist()


def test_mcp_draft_tools_confirm_apply(loop_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """MCP 草案工具：get/confirm/apply 与缺省 approved 拒绝落盘。"""
    from qaw.interfaces.mcp import draft_tools

    client = loop_env["client"]
    cases = _post(
        client,
        f"/api/agent/requirements/{SLUG}/cases/generate",
        {"project_id": PROJECT_ID},
    )
    spec = cases[0]["spec"]
    draft = _post(
        client,
        "/api/agent/drafts",
        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": spec},
    )
    draft_id = draft["id"]

    got = draft_tools.get_draft(draft_id)
    assert got["ok"] is True
    assert got["data"]["status"] == "editing"

    # MCP apply 缺省 approved=False 时拒绝。
    denied = draft_tools.apply_draft(draft_id)
    assert denied["ok"] is False
    assert "批准" in denied["error"]["message"]

    # 经 MCP 确认，再渲染过门禁，最后显式批准采纳。
    confirmed = draft_tools.confirm_draft(draft_id)
    assert confirmed["ok"] is True
    assert confirmed["data"]["status"] == "confirmed"
    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
    assert rendered["status"] == "gate_passed"
    applied = draft_tools.apply_draft(draft_id, approved=True)
    assert applied["ok"] is True
    assert applied["data"]["status"] == "applied"


def test_agent_api_rejects_bad_spec(loop_env: dict[str, Any]) -> None:
    """API 提交非法 spec（无断言）被确定性校验拦住，不建草案。"""
    client = loop_env["client"]
    response = client.post(
        "/api/agent/drafts",
        json={
            "project_id": PROJECT_ID,
            "draft_type": "pytest_case",
            "spec": {
                "target_file": "tests/test_demo.py",
                "function_name": "test_bad",
                "title": "坏用例",
                "action_call": {"capability": "list_items", "args": {}},
                "assertions": [],
            },
        },
    )
    assert response.status_code == 400
    assert response.json()["ok"] is False

def test_agent_api_read_endpoints(loop_env: dict[str, Any]) -> None:
    """Agent API 的读端点：需求文档、生成用例列表、已有用例检索/详情、草案读取、未知运行 404。"""
    client = loop_env["client"]

    doc = _get(client, f"/api/agent/requirements/{SLUG}/doc?project_id={PROJECT_ID}")
    assert doc["id"] == SLUG
    assert doc["title"] == "按状态查询商品"

    cases = _get(client, f"/api/agent/requirements/{SLUG}/cases?project_id={PROJECT_ID}")
    assert len(cases) == 4
    assert {case["id"] for case in cases} == {
        f"{SLUG}-r1-1", f"{SLUG}-r1-2", f"{SLUG}-r2-1", f"{SLUG}-r2-2",
    }

    # 已有索引用例：采纳一条草案后才能检索到；先确认空检索不报错。
    page = _get(client, f"/api/agent/cases?project_id={PROJECT_ID}&q=list_items")
    assert page["total"] == 0

    draft = _post(
        client,
        "/api/agent/drafts",
        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": cases[0]["spec"]},
    )
    got = _get(client, f"/api/agent/drafts/{draft['id']}")
    assert got["status"] == "editing"
    assert got["spec"]["function_name"] == cases[0]["spec"]["function_name"]

    missing = client.get("/api/agent/runs/run-does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["ok"] is False
