"""通用工作台第 2 步测试：需求文档 -> 可执行测试用例 + 导出 + 提交为草案。

覆盖：每规则至少 1 条正向用例、生成确定性（同一文档两次生成完全一致）、
边界信号触发边界用例、非法 expr 不生成（生成期即过 draft 校验）、
批量提交幂等与 draft_id、Markdown/JSON/CSV 三种导出、CLI 与 Web、MCP 注册。

需求解析直接用第 1 步已落地的 ``qaw/core/requirement_service.py``
真实实现：测试在 /tmp 临时项目目录写一份需求 index.md 再测
生成/提交/导出（提交草案那部分用内存 SQLite + drafts 表，不依赖网络）。
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError, draft_service, requirement_case_service
from qaw.core.errors import VALIDATION_ERROR
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as cli_app
from qaw.interfaces.mcp.requirement_case_tools import (
    REQUIREMENT_CASE_TOOL_NAMES,
    register_requirement_case_tools,
)
from qaw.interfaces.web.common import STATIC_DIR
from qaw.interfaces.web.routes import requirement_cases as requirement_cases_routes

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


TAG_SLUG = "req-find-pets-by-tag"

TAG_INDEX_MD = """\
---
id: req-find-pets-by-tag
title: 按标签与状态查询宠物
status: draft
version: "1"
owner: tester
linked_endpoints:
  - GET /v2/pet/findByTags
  - GET /v2/pet/findByStatus
  - GET /v2/pet/{petId}
---

# 按标签与状态查询宠物

## 背景

Petstore 对外提供宠物查询接口。

## 业务规则

| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 传入已存在的标签，如 friendly | 返回带有该标签的宠物列表，列表非空 | high | GET /v2/pet/findByTags | 正向查询 | 标签不存在时返回空列表 |
| R2 | 传入 status=available | 返回在售宠物列表，列表非空 | high | GET /v2/pet/findByStatus | 正向查询 | status 为非法值时返回空列表 |
| R3 | 传入已存在的宠物 ID | 返回该宠物详情，id 与传入一致 | medium | GET /v2/pet/{petId} | 正向查询 | 不存在的 ID 返回 404 |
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
    """临时挂载项目 + 需求文档（解析用第 1 步的真实 requirement_service）。"""
    root = tmp_path / "pet-shop"
    doc_dir = root / ".qaw" / "requirements" / SLUG
    doc_dir.mkdir(parents=True)
    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    init_db(conn)
    _seed_project_row(conn, root)
    try:
        yield {"conn": conn, "root": root, "db_path": db_path}
    finally:
        conn.close()


@pytest.fixture()
def memory_env(req_env):
    """内存 SQLite 版环境：提交草案用，不依赖磁盘库。"""
    conn = connect(":memory:")
    init_db(conn)
    _seed_project_row(conn, req_env["root"])
    try:
        yield {"conn": conn, "root": req_env["root"]}
    finally:
        conn.close()


def _seed_capability(
    conn: Any,
    project_id: str,
    module_name: str,
    symbol_name: str,
    signature: str,
) -> None:
    """往 capabilities 表插一条已登记能力（能力目录的真实行）。"""
    conn.execute(
        """
        INSERT INTO capabilities
            (id, project_id, kind, module_name, symbol_name, signature,
             summary, file_path, line_no, is_write_op, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"cap-{symbol_name}",
            project_id,
            "service_method",
            module_name,
            symbol_name,
            signature,
            "",
            f"{module_name.replace('.', '/')}.py",
            1,
            0,
            _now(),
        ),
    )
    conn.commit()


def _make_tag_project(tmp_path: Path, *, with_import: bool) -> tuple[Path, Any]:
    """搭一个 Petstore Demo 风格的临时项目：需求文档 + 能力目录。

    with_import 为 True 时 tests/test_petstore.py 已
    ``from services.petstore_api import find_pets_by_tag, get_pet_by_id``。
    """
    root = tmp_path / "petstore-demo"
    doc_dir = root / ".qaw" / "requirements" / TAG_SLUG
    doc_dir.mkdir(parents=True)
    (doc_dir / "index.md").write_text(TAG_INDEX_MD, encoding="utf-8")
    if with_import:
        tests_dir = root / "tests"
        tests_dir.mkdir(parents=True)
        (tests_dir / "test_petstore.py").write_text(
            '"""Petstore Demo 用例。"""\n\nfrom services.petstore_api import find_pets_by_tag, get_pet_by_id\n',
            encoding="utf-8",
        )
    db_path = tmp_path / "tag-qaw.sqlite"
    conn = connect(db_path)
    init_db(conn)
    _seed_project_row(conn, root)
    _seed_capability(conn, PROJECT_ID, "services.petstore_api", "find_pets_by_tag", "(tag: str)")
    _seed_capability(conn, PROJECT_ID, "services.petstore_api", "get_pet_by_id", "(pet_id: int)")
    return root, conn


@pytest.fixture()
def tag_env(tmp_path: Path):
    """带已导入能力符号的用例文件的临时项目 + 能力目录。"""
    root, conn = _make_tag_project(tmp_path, with_import=True)
    try:
        yield {"conn": conn, "root": root}
    finally:
        conn.close()


def test_generate_one_positive_case_per_rule_and_deterministic(req_env) -> None:
    first = requirement_case_service.generate_cases(req_env["root"], SLUG)
    second = requirement_case_service.generate_cases(req_env["root"], SLUG)
    # 4 条规则 -> 每规则至少 1 条正向；同一文档两次生成完全一致。
    positives = [case for case in first if case.kind == "positive"]
    assert len(positives) == 4
    assert [case.id for case in first] == [case.id for case in second]
    assert [case.spec for case in first] == [case.spec for case in second]
    assert [case.id for case in positives] == [
        f"{SLUG}-r1-1",
        f"{SLUG}-r2-1",
        f"{SLUG}-r3-1",
        f"{SLUG}-r4-1",
    ]
    for case in first:
        assert case.spec["function_name"].startswith("test_")
        assert re.fullmatch(r"test_[a-z0-9_]+", case.spec["function_name"])


def test_token_match_scores() -> None:
    """词元归一化匹配：拆 camelCase、去尾部复数 s，全小写比较。"""
    assert requirement_case_service._match_tokens("findByTags") == {"find", "by", "tag"}
    assert requirement_case_service._match_tokens("find_pets_by_tag") == {"find", "pet", "by", "tag"}
    assert requirement_case_service._match_tokens("findByStatus") == {"find", "by", "status"}
    assert requirement_case_service._match_tokens("pets") == {"pet"}
    assert requirement_case_service._match_tokens("status") == {"status"}
    assert requirement_case_service._match_tokens("{petId}") == {"pet", "id"}

    path_tokens = requirement_case_service._match_tokens("findByTags")
    cap_tokens = requirement_case_service._match_tokens("find_pets_by_tag")
    # findByTags 的词元全部落在 find_pets_by_tag 的词元集合里：满分。
    assert requirement_case_service._token_match_score(path_tokens, cap_tokens) == 1.0
    # findByStatus 的 status 不在 find_pets_by_tag 的词元里：不满分。
    status_tokens = requirement_case_service._match_tokens("findByStatus")
    assert requirement_case_service._token_match_score(status_tokens, cap_tokens) == pytest.approx(2 / 3)
    # 路径参数 {petId} 的词元参与匹配：pet+id 命中 get_pet_by_id。
    pet_id_tokens = requirement_case_service._endpoint_path_tokens("GET /v2/pet/{petId}")
    assert pet_id_tokens == {"pet", "id"}
    assert (
        requirement_case_service._token_match_score(
            pet_id_tokens, requirement_case_service._match_tokens("get_pet_by_id")
        )
        == 1.0
    )
    assert (
        requirement_case_service._token_match_score(
            pet_id_tokens, requirement_case_service._match_tokens("find_pets_by_tag")
        )
        < 1.0
    )


def test_capability_token_match_uses_bare_symbol_and_named_args(tag_env) -> None:
    cases = requirement_case_service.generate_cases(
        tag_env["root"], TAG_SLUG, conn=tag_env["conn"], project_id=PROJECT_ID
    )
    by_id = {case.id: case for case in cases}
    assert len(cases) == 6

    # R1：findByTags 匹配 find_pets_by_tag，capability 为裸名，args 按签名参数名填值。
    r1 = by_id[f"{TAG_SLUG}-r1-1"]
    assert r1.spec["action_call"]["capability"] == "find_pets_by_tag"
    assert r1.spec["action_call"]["args"] == {"tag": "friendly"}
    assert r1.spec["target_file"] == "tests/test_petstore.py"
    assert "services.petstore_api.find_pets_by_tag" in r1.spec["notes"]
    assert "占位调用" not in r1.spec["notes"]
    # 渲染出的调用是裸名 + 关键字参数，目标文件已有该导入。
    existing = (tag_env["root"] / "tests" / "test_petstore.py").read_text(encoding="utf-8")
    rendered = draft_service._render_code("pytest_case", r1.spec, existing)
    assert "data = find_pets_by_tag(tag='friendly')" in rendered

    # R1 边界用例：“不存在”优先于“空列表”（后者说的是预期结果而非输入），
    # 不存在哨兵填到同一个参数名 tag 上。
    r1_edge = by_id[f"{TAG_SLUG}-r1-2"]
    assert r1_edge.spec["action_call"]["capability"] == "find_pets_by_tag"
    assert r1_edge.spec["action_call"]["args"] == {"tag": "nonexistent"}

    # R3：/v2/pet/{petId} 匹配 get_pet_by_id，int 参数取默认值 1。
    r3 = by_id[f"{TAG_SLUG}-r3-1"]
    assert r3.spec["action_call"]["capability"] == "get_pet_by_id"
    assert r3.spec["action_call"]["args"] == {"pet_id": 1}
    assert r3.spec["target_file"] == "tests/test_petstore.py"
    assert "services.petstore_api.get_pet_by_id" in r3.spec["notes"]

    # R3 边界用例：不存在哨兵填到同一个参数名 pet_id 上。
    r3_edge = by_id[f"{TAG_SLUG}-r3-2"]
    assert r3_edge.spec["action_call"]["capability"] == "get_pet_by_id"
    assert r3_edge.spec["action_call"]["args"] == {"pet_id": "nonexistent"}

    # R2：findByStatus 不匹配 find_pets_by_tag，不产生不可运行的占位调用：
    # 改生成 pytest.skip（门禁可过），跳过原因与 notes 写明缺失的能力，
    # 目标文件仍为默认文件。用例总数不变（仍为 6 条）。
    r2 = by_id[f"{TAG_SLUG}-r2-1"]
    assert r2.spec["action_call"]["capability"] == "pytest.skip"
    assert (
        "services.v2.V2Service.find_by_status" in r2.spec["action_call"]["args"]["reason"]
    )
    assert "占位调用" in r2.spec["notes"]
    assert "services.v2.V2Service.find_by_status" in r2.spec["notes"]
    assert r2.spec["target_file"] == requirement_case_service._target_file(TAG_SLUG)


def test_matched_capability_without_importing_file_falls_back(tmp_path: Path) -> None:
    """匹配成功但没有任何用例文件引入该符号：回退到默认目标文件 + 注明需人工确认。"""
    root, conn = _make_tag_project(tmp_path, with_import=False)
    try:
        cases = requirement_case_service.generate_cases(root, TAG_SLUG, conn=conn, project_id=PROJECT_ID)
    finally:
        conn.close()
    by_id = {case.id: case for case in cases}
    r1 = by_id[f"{TAG_SLUG}-r1-1"]
    assert r1.spec["action_call"]["capability"] == "find_pets_by_tag"
    assert r1.spec["action_call"]["args"] == {"tag": "friendly"}
    assert r1.spec["target_file"] == requirement_case_service._target_file(TAG_SLUG)
    assert "services.petstore_api.find_pets_by_tag" in r1.spec["notes"]
    assert "需人工确认调用方式" in r1.spec["notes"]
    assert "占位调用" not in r1.spec["notes"]


def test_boundary_signals_trigger_boundary_cases(req_env) -> None:
    cases = requirement_case_service.generate_cases(req_env["root"], SLUG)
    boundaries = {case.rule_no: case for case in cases if case.kind == "boundary"}
    # 规则 R1：关联接口含查询参数；规则 R2：为空；规则 R3：非法；规则 R4：查询参数。
    assert set(boundaries) == {"R1", "R2", "R3", "R4"}
    assert boundaries["R2"].id == f"{SLUG}-r2-2"
    assert boundaries["R2"].spec["assertions"][0]["expr"] == "data is None or data == [] or data == {}"
    assert boundaries["R3"].spec["assertions"][0]["expr"] == "data is None or data == [] or data == {}"
    # 无能力登记时边界用例不再打哨兵参数：调用改为 pytest.skip，跳过原因
    # 写明缺失的能力（哨兵参数只对已匹配能力的用例有意义，见
    # test_capability_token_match_uses_bare_symbol_and_named_args）。
    for rule_no in ("R2", "R3"):
        action = boundaries[rule_no].spec["action_call"]
        assert action["capability"] == "pytest.skip"
        assert "需人工确认调用方式" in action["args"]["reason"]


def test_generated_specs_always_pass_draft_validation(req_env) -> None:
    """非法 expr 不生成：全部生成 spec 都过 submit_draft 的校验。

    规则 R4 的条件含引号与反斜杠（ hostile 文本）也必须生成合法 spec；
    另直接验证一条非法 expr 的 spec 会被 draft 校验拦住。
    """
    cases = requirement_case_service.generate_cases(req_env["root"], SLUG)
    assert len(cases) == 8
    for case in cases:
        draft_service._validate_spec("pytest_case", case.spec)
        for assertion in case.spec["assertions"]:
            import ast

            ast.parse(assertion["expr"], mode="eval")
    bad_spec = dict(cases[0].spec)
    bad_spec["assertions"] = [{"expr": "data is", "message": "非法表达式"}]
    with pytest.raises(QawError):
        draft_service._validate_spec("pytest_case", bad_spec)


def test_submit_is_idempotent_and_returns_draft_ids(memory_env) -> None:
    conn, root = memory_env["conn"], memory_env["root"]
    cases = requirement_case_service.generate_cases(root, SLUG)
    wanted = [cases[0].id, cases[1].id]
    first = requirement_case_service.submit_cases_as_drafts(
        conn, PROJECT_ID, root, SLUG, wanted, operator="tester"
    )
    assert len(first) == 2
    assert all(draft_id.startswith("draft-") for draft_id in first)
    assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 2
    draft = draft_service.get_draft(conn, first[0])
    assert draft.status == "editing"
    assert draft.draft_type == "pytest_case"
    assert draft.spec["function_name"] == cases[0].spec["function_name"]
    # 第二次提交同一批用例：返回原 draft_id，不新增草案。
    second = requirement_case_service.submit_cases_as_drafts(
        conn, PROJECT_ID, root, SLUG, wanted, operator="tester"
    )
    assert second == first
    assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 2
    # 不存在的用例 id 报错。
    with pytest.raises(QawError):
        requirement_case_service.submit_cases_as_drafts(
            conn, PROJECT_ID, root, SLUG, ["no-such-case"], operator="tester"
        )


def test_export_markdown_json_csv(req_env) -> None:
    root = req_env["root"]
    md_name, md_text = requirement_case_service.export_cases(root, SLUG, "markdown")
    assert md_name == f"requirement_{SLUG}_cases.md"
    assert "# 按状态查询宠物" in md_text
    assert "## 用例清单" in md_text
    assert "data is not None" in md_text
    assert "data is None or data == [] or data == {}" in md_text

    json_name, json_text = requirement_case_service.export_cases(root, SLUG, "json")
    assert json_name == f"requirement_{SLUG}_cases.json"
    payload = json.loads(json_text)
    assert payload["requirement"]["slug"] == SLUG
    assert payload["requirement"]["title"] == "按状态查询宠物"
    assert len(payload["cases"]) == 8
    assert payload["cases"][0]["spec"]["function_name"].startswith("test_")

    csv_name, csv_text = requirement_case_service.export_cases(root, SLUG, "csv")
    assert csv_name == f"requirement_{SLUG}_cases.csv"
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0] == ["用例 id", "标题", "规则", "关联接口", "断言", "状态"]
    assert len(rows) == 9
    assert all(len(row) == 6 for row in rows)
    assert rows[1][0].endswith("-r1-1")
    assert rows[1][5] == "正向"
    assert rows[2][5] == "边界"
    assert "GET /pet/findByStatus?status=available" in csv_text

    with pytest.raises(QawError) as excinfo:
        requirement_case_service.export_cases(root, SLUG, "xml")
    assert excinfo.value.code == VALIDATION_ERROR


def test_missing_requirement_service_reports_not_implemented(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(requirement_case_service, "_REQUIREMENT_SERVICE", False)
    with pytest.raises(QawError) as excinfo:
        requirement_case_service.generate_cases(tmp_path, SLUG)
    assert excinfo.value.code == "NOT_IMPLEMENTED"


def test_generate_cases_rejects_drifted_requirement(tmp_path: Path) -> None:
    """生成入口先严格校验需求文档格式：格式漂移时直接拒绝并返回中文错误。"""
    root = tmp_path / "pet-shop"
    doc_dir = root / ".qaw" / "requirements" / SLUG
    doc_dir.mkdir(parents=True)
    # 漂移：丢了 frontmatter（解析仍能读标题，但严格校验不通过）。
    (doc_dir / "index.md").write_text(
        "# 按状态查询宠物\n\n## 业务规则\n\n| 编号 | 条件/输入 | 预期行为/输出 |\n| --- | --- | --- |\n| R1 | 状态为 available 时查询 | 返回宠物列表 |\n",
        encoding="utf-8",
    )
    with pytest.raises(QawError) as excinfo:
        requirement_case_service.generate_cases(root, SLUG)
    assert excinfo.value.code == VALIDATION_ERROR
    assert "需求文档格式校验未通过" in excinfo.value.message


def test_cli_generate_list_export_submit(req_env, tmp_path: Path) -> None:
    env = {"QAW_DATA_DIR": str(tmp_path / "cli-data")}
    runner = CliRunner()
    root = req_env["root"]
    added = runner.invoke(cli_app, ["project", "add", str(root), "--json"], env=env)
    assert added.exit_code == 0, added.output

    generated = runner.invoke(cli_app, ["requirement-case", "generate", PROJECT_ID, SLUG, "--json"], env=env)
    assert generated.exit_code == 0, generated.output
    cases = json.loads(generated.output)
    assert len(cases) == 8

    exported = runner.invoke(
        cli_app, ["requirement-case", "export", PROJECT_ID, SLUG, "--fmt", "json"], env=env
    )
    assert exported.exit_code == 0, exported.output
    assert json.loads(exported.output)["requirement"]["slug"] == SLUG

    submitted = runner.invoke(
        cli_app,
        ["requirement-case", "submit", PROJECT_ID, SLUG, "--all", "--json"],
        env=env,
    )
    assert submitted.exit_code == 0, submitted.output
    draft_ids = json.loads(submitted.output)["draft_ids"]
    assert len(draft_ids) == 8
    again = runner.invoke(
        cli_app,
        ["requirement-case", "submit", PROJECT_ID, SLUG, "--all", "--json"],
        env=env,
    )
    assert again.exit_code == 0, again.output
    assert json.loads(again.output)["draft_ids"] == draft_ids


def test_web_cases_page_generate_submit_export(req_env, tmp_path: Path) -> None:
    cfg = WorkbenchConfig.from_env(tmp_path / "web-data")
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, req_env["root"])
    finally:
        conn.close()
    app = FastAPI()
    app.state.config = cfg
    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(requirement_cases_routes.router)
    with TestClient(app) as client:
        page = client.get(f"/requirements/{SLUG}/cases")
        assert page.status_code == 200
        assert "按状态查询宠物" in page.text
        assert f"{SLUG}-r1-1" in page.text
        assert "导出 Markdown" in page.text

        submitted = client.post(
            f"/requirements/{SLUG}/cases/submit",
            data={"case_ids": [f"{SLUG}-r1-1", f"{SLUG}-r2-2"]},
            follow_redirects=False,
        )
        assert submitted.status_code == 303

        md = client.get(f"/requirements/{SLUG}/cases/export/markdown")
        assert md.status_code == 200
        assert f"requirement_{SLUG}_cases.md" in md.headers["content-disposition"]
        assert "# 按状态查询宠物" in md.text

        js = client.get(f"/requirements/{SLUG}/cases/export/json")
        assert js.status_code == 200
        assert len(json.loads(js.text)["cases"]) == 8

        csv_resp = client.get(f"/requirements/{SLUG}/cases/export/csv")
        assert csv_resp.status_code == 200
        assert csv_resp.text.startswith("用例 id,标题,规则,关联接口,断言,状态")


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

    mcp = FastMCP("test-requirement-cases")
    register_requirement_case_tools(mcp)
    assert set(REQUIREMENT_CASE_TOOL_NAMES) == {
        "generate_requirement_cases",
        "list_requirement_cases",
        "export_requirement_cases",
        "submit_requirement_cases_as_drafts",
    }
    tools = asyncio.run(mcp.list_tools())
    assert set(REQUIREMENT_CASE_TOOL_NAMES) <= {tool.name for tool in tools}

    def _payload(result: Any) -> dict[str, Any]:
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
        return json.loads(getattr(blocks[0], "text", ""))

    listed = _payload(
        asyncio.run(mcp.call_tool("list_requirement_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
    )
    assert listed["ok"] is True
    assert len(listed["data"]) == 8

    exported = _payload(
        asyncio.run(
            mcp.call_tool(
                "export_requirement_cases",
                {"project_id": PROJECT_ID, "slug": SLUG, "fmt": "csv"},
            )
        )
    )
    assert exported["ok"] is True
    assert exported["data"]["filename"] == f"requirement_{SLUG}_cases.csv"

    submitted = _payload(
        asyncio.run(
            mcp.call_tool(
                "submit_requirement_cases_as_drafts",
                {
                    "project_id": PROJECT_ID,
                    "slug": SLUG,
                    "case_ids": [f"{SLUG}-r1-1"],
                    "operator": "mcp",
                },
            )
        )
    )
    assert submitted["ok"] is True
    assert len(submitted["data"]["draft_ids"]) == 1

def test_not_found_assertion_accepts_error_envelope(tag_env) -> None:
    """不存在信号的断言：空结果或带 message/error 的错误体都算“未找到提示”。"""
    cases = requirement_case_service.generate_cases(tag_env["root"], TAG_SLUG)
    by_id = {case.id: case for case in cases}
    expr = by_id[f"{TAG_SLUG}-r3-2"].spec["assertions"][0]["expr"]
    assert 'data.get("message")' in expr
    assert "data == []" in expr

def test_boundary_args_uses_first_param_when_no_args() -> None:
    """正向无参数时，边界哨兵打到接口的第一个查询参数上；无哨兵定义的信号不打。"""
    from qaw.core.requirement_case_service import _boundary_args

    assert _boundary_args({}, "invalid", first_param="status") == {"status": "invalid"}
    assert _boundary_args({}, "empty", first_param="status") == {"status": ""}
    assert _boundary_args({}, "exceed", first_param="status") == {}
    assert _boundary_args({}, "invalid") == {}


def test_placeholder_boundary_case_skips_instead_of_sentinel_args(tag_env) -> None:
    """无能力登记的规则，边界用例同样跳过：不打哨兵参数，不产占位调用。

    旧行为是边界哨兵打到接口快照的 query 参数上，但调用本身是派生的
    占位调用，渲染后无 import、ruff F821，草案永远过不了门禁；现改为
    pytest.skip，跳过原因写明缺失的能力。
    """
    cases = requirement_case_service.generate_cases(
        tag_env["root"], TAG_SLUG, conn=tag_env["conn"], project_id=PROJECT_ID
    )
    by_id = {case.id: case for case in cases}
    r2_edge = by_id[f"{TAG_SLUG}-r2-2"]
    assert r2_edge.spec["action_call"]["capability"] == "pytest.skip"
    assert (
        "services.v2.V2Service.find_by_status" in r2_edge.spec["action_call"]["args"]["reason"]
    )
    assert "缺失能力" in r2_edge.spec["notes"]
