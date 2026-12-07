"""已批准修订冻结 + 执行快照（通用工作台最终方案 §4.3-3.4 / §4.5-5.4）。

冻结：已采纳（applied）的用例视为已冻结修订，``pytest_case`` 原地改
spec 再提交/确认/采纳一律拒绝，调整必须走 ``refactor_case`` 新草案。
快照：每次执行在运行记录的 ``params.snapshot`` 里记下执行时的需求
版本与用例文件内容哈希（sha256），后续改版不回溯篡改历史记录；
读回走 ``GET /api/agent/runs/{run_id}``。
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core.worker import Worker
from qaw.db import connect, init_db
from qaw.interfaces.web.app import create_app

PROJECT_ID = "freeze-demo"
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

from services.demo_api import get_item, list_items
'''


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_config(project_id: str) -> dict[str, Any]:
    return {
        "project": {
            "id": project_id,
            "name": "冻结示例",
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


@pytest.fixture()
def freeze_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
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
                "冻结示例",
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


def _generated_r1_spec(env: dict[str, Any]) -> dict[str, Any]:
    """按需求生成用例，取 R1 正向用例的 spec（目标为已导入能力的既有文件）。"""
    cases = _post(
        env["client"],
        f"/api/agent/requirements/{SLUG}/cases/generate",
        {"project_id": PROJECT_ID},
    )
    case = next(item for item in cases if item["id"] == f"{SLUG}-r1-1")
    return case["spec"]


def _submit(env: dict[str, Any], spec: dict[str, Any], draft_type: str = "pytest_case") -> dict[str, Any]:
    return _post(
        env["client"],
        "/api/agent/drafts",
        {"project_id": PROJECT_ID, "draft_type": draft_type, "spec": spec},
    )


def _adopt(env: dict[str, Any], spec: dict[str, Any], draft_type: str = "pytest_case") -> str:
    """提交 → 确认 → 渲染过门禁 → 显式批准采纳，返回 draft_id。"""
    client = env["client"]
    draft = _submit(env, spec, draft_type)
    assert draft["status"] == "editing"
    draft_id = draft["id"]
    confirmed = _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})
    assert confirmed["status"] == "confirmed"
    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
    assert rendered["status"] == "gate_passed", rendered["gate_report"]
    applied = _post(client, f"/api/agent/drafts/{draft_id}/apply", {"approved": True})
    assert applied["status"] == "applied"
    return draft_id


def _run_to_completion(env: dict[str, Any], nodeid: str) -> dict[str, Any]:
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


def _with_assertions(spec: dict[str, Any], expr: str, message: str) -> dict[str, Any]:
    changed = dict(spec)
    changed["assertions"] = [{"expr": expr, "message": message}]
    return changed


def test_frozen_case_rejects_inplace_pytest_case_at_submit_confirm_apply(
    freeze_env: dict[str, Any],
) -> None:
    """已采纳用例原地改 spec：提交、确认、采纳三处均被冻结校验拒绝。"""
    client = freeze_env["client"]
    spec = _generated_r1_spec(freeze_env)
    target = spec["target_file"]
    nodeid = f"{target}::{spec['function_name']}"

    # 冻结前先备好三条同目标的 pytest_case 草案：A 采纳用，B 测确认拦截，C 测采纳拦截。
    spec_a = spec
    spec_b = _with_assertions(spec, "data == []", "改坏的断言")
    spec_c = _with_assertions(spec, "len(data) == 2", "换一条断言")
    draft_a = _submit(freeze_env, spec_a)
    draft_b = _submit(freeze_env, spec_b)
    draft_c = _submit(freeze_env, spec_c)

    # A、 C 先走完确认 + 渲染（此时尚未采纳，冻结未生效）。
    for draft_id in (draft_a["id"], draft_c["id"]):
        assert _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})["status"] == "confirmed"
        rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
        assert rendered["status"] == "gate_passed", rendered["gate_report"]

    # A 采纳落盘：该用例即进入冻结态；新用例首次采纳不受影响。
    applied = _post(client, f"/api/agent/drafts/{draft_a['id']}/apply", {"approved": True})
    assert applied["status"] == "applied"
    assert target in applied["written_files"]
    assert "def test_" in (freeze_env["root"] / target).read_text(encoding="utf-8")

    # 1. 提交时拦截：再以 pytest_case 提交同目标用例。
    denied = client.post(
        "/api/agent/drafts",
        json={
            "project_id": PROJECT_ID,
            "draft_type": "pytest_case",
            "spec": _with_assertions(spec, "len(data) == 1", "又一条断言"),
        },
    )
    assert denied.status_code == 400
    assert "冻结" in denied.text
    assert "refactor_case" in denied.text

    # 2. 确认时拦截：冻结前已提交、仍在 editing 的 B 草案，冻结后确认被拒。
    denied = client.post(f"/api/agent/drafts/{draft_b['id']}/confirm", json={})
    assert denied.status_code == 400
    assert "冻结" in denied.text

    # 3. 采纳时拦截：冻结前已确认 + 渲染通过的 C 草案，冻结后采纳被拒，
    # 且落盘文件仍是 A 的版本（未被 C 覆盖）。
    denied = client.post(f"/api/agent/drafts/{draft_c['id']}/apply", json={"approved": True})
    assert denied.status_code == 400
    assert "冻结" in denied.text
    content = (freeze_env["root"] / target).read_text(encoding="utf-8")
    assert "data is not None" in content
    assert "len(data) == 2" not in content

    # 同一文件里的其他函数不受冻结影响：新函数仍可走 pytest_case 采纳。
    other = dict(spec)
    other["function_name"] = spec["function_name"] + "_extra"
    other["title"] = "另一个新用例"
    _adopt(freeze_env, other, "pytest_case")
    assert _run_to_completion(freeze_env, f"{target}::{other['function_name']}")["status"] == "passed"
    assert _run_to_completion(freeze_env, nodeid)["status"] == "passed"


def test_refactor_case_allowed_after_freeze_and_applies(
    freeze_env: dict[str, Any],
) -> None:
    """已冻结用例走 refactor_case 新草案放行，可确认、过门禁、采纳、执行。"""
    client = freeze_env["client"]
    spec = _generated_r1_spec(freeze_env)
    target = spec["target_file"]
    nodeid = f"{target}::{spec['function_name']}"

    _adopt(freeze_env, spec, "pytest_case")
    assert _run_to_completion(freeze_env, nodeid)["status"] == "passed"

    # 调整走 refactor_case：提交不再被冻结拦截。
    fixed = _with_assertions(spec, "len(data) == 2", "调整后的断言")
    draft = _submit(freeze_env, fixed, "refactor_case")
    assert draft["status"] == "editing"
    assert _post(client, f"/api/agent/drafts/{draft['id']}/confirm", {})["status"] == "confirmed"
    rendered = _post(client, f"/api/agent/drafts/{draft['id']}/render", {})
    assert rendered["status"] == "gate_passed", rendered["gate_report"]
    applied = _post(client, f"/api/agent/drafts/{draft['id']}/apply", {"approved": True})
    assert applied["status"] == "applied"
    assert "len(data) == 2" in (freeze_env["root"] / target).read_text(encoding="utf-8")
    assert _run_to_completion(freeze_env, nodeid)["status"] == "passed"

    # refactor 采纳后用例仍处冻结态：pytest_case 原地改仍被拒，
    # 再走一次 refactor_case 仍放行（调整回路可反复走新草案）。
    denied = client.post(
        "/api/agent/drafts",
        json={"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": spec},
    )
    assert denied.status_code == 400
    assert "冻结" in denied.text
    _adopt(freeze_env, _with_assertions(spec, "data is not None", "调回原断言"), "refactor_case")


def test_execution_snapshot_contains_requirement_and_file_hash(
    freeze_env: dict[str, Any],
) -> None:
    """执行快照：需求 slug + version、用例文件内容哈希，经 /runs/{id} 读回一致。"""
    spec = _generated_r1_spec(freeze_env)
    target = spec["target_file"]
    nodeid = f"{target}::{spec['function_name']}"
    _adopt(freeze_env, spec, "pytest_case")

    result = _run_to_completion(freeze_env, nodeid)
    assert result["status"] == "passed"
    snapshot = result["params"]["snapshot"]
    assert snapshot["requirement"] == {"slug": SLUG, "version": 1}
    assert snapshot["requirements"] == [{"slug": SLUG, "version": 1}]
    assert snapshot["captured_at"]
    expected_hash = hashlib.sha256(
        (freeze_env["root"] / target).read_bytes()
    ).hexdigest()
    assert snapshot["case_files"] == [{"file": target, "sha256": expected_hash}]

    # 读回一致：再 GET 一次，同一份快照。
    again = _get(freeze_env["client"], f"/api/agent/runs/{result['id']}")
    assert again["params"]["snapshot"] == snapshot


def test_snapshot_immutable_after_revision_and_requirement_bump(
    freeze_env: dict[str, Any],
) -> None:
    """历史快照在用例改版、需求升版后不变；新执行记新版本与新哈希。"""
    spec = _generated_r1_spec(freeze_env)
    target = spec["target_file"]
    nodeid = f"{target}::{spec['function_name']}"
    _adopt(freeze_env, spec, "pytest_case")
    first = _run_to_completion(freeze_env, nodeid)
    assert first["status"] == "passed"
    first_snapshot = first["params"]["snapshot"]
    first_hash = first_snapshot["case_files"][0]["sha256"]
    assert first_snapshot["requirement"] == {"slug": SLUG, "version": 1}

    # 用例改版：走 refactor_case 换断言并采纳；需求升版：文档 version 1 -> 2。
    _adopt(freeze_env, _with_assertions(spec, "len(data) == 2", "调整后的断言"), "refactor_case")
    doc_path = freeze_env["root"] / ".qaw" / "requirements" / SLUG / "index.md"
    doc_path.write_text(
        doc_path.read_text(encoding="utf-8").replace('version: "1"', 'version: "2"'),
        encoding="utf-8",
    )

    second = _run_to_completion(freeze_env, nodeid)
    assert second["status"] == "passed"
    second_snapshot = second["params"]["snapshot"]
    second_hash = second_snapshot["case_files"][0]["sha256"]
    assert second_hash != first_hash
    assert second_hash == hashlib.sha256(
        (freeze_env["root"] / target).read_bytes()
    ).hexdigest()
    assert second_snapshot["requirement"] == {"slug": SLUG, "version": 2}

    # 历史记录不回溯篡改：第一次执行的快照仍是旧哈希与旧需求版本。
    again = _get(freeze_env["client"], f"/api/agent/runs/{first['id']}")
    assert again["params"]["snapshot"] == first_snapshot
    assert again["params"]["snapshot"]["case_files"][0]["sha256"] == first_hash
    assert again["params"]["snapshot"]["requirement"] == {"slug": SLUG, "version": 1}
