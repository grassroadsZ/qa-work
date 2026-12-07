"""通用工作台第 3 步测试：可执行测试用例 -> 接口自动化测试工程。

覆盖：单条用例生成文件齐全且含真实 httpx 调用（无 NotImplementedError）、
conftest 的 base_url 可配、多用例分组与重名去重、门禁失败时不产出
zip/不写目录、zip 可解压且内含 pytest.ini 与 README、真实第 2 步服务
联调（需求文档 -> spec -> 工程 -> 门禁全绿）、草案 applied 状态校验、
CLI 与 Web 导出。

测试全部离线：门禁只跑 ruff + pytest --collect-only，不联网；
真实跑通由总协调人做 Demo 验证。
"""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError, api_test_gen_service
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as cli_app
from qaw.interfaces.web.app import create_app
from qaw.interfaces.web.routes import apitest as apitest_routes
from qaw.models import EnvironmentConfig, ProjectConfig

SLUG = "pet-find-status"
PROJECT_ID = "demo"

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
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _find_status_spec(**overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "target_file": "tests/test_pet.py",
        "function_name": "test_find_pets_by_status",
        "title": "按标签查询宠物",
        "expected": "返回状态为 available 的宠物列表",
        "markers": [],
        "fixtures": [],
        "setup_calls": [],
        "action_call": {
            "assign_to": "resp",
            "capability": "services.pet.PetService.find_by_status",
            "args": {
                "method": "GET",
                "path": "/pet/findByStatus",
                "status": ["available"],
            },
            "expect_mode": "ok",
            "expected_code": 200,
        },
        "assertions": [
            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
            {"expr": "len(resp.json()) > 0", "message": "应返回至少一只宠物"},
        ],
    }
    spec.update(overrides)
    return spec


def _add_pet_spec(**overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "target_file": "tests/test_pet.py",
        "function_name": "test_add_pet",
        "title": "新增宠物",
        "expected": "返回新增的宠物",
        "markers": [],
        "fixtures": [],
        "setup_calls": [],
        "action_call": {
            "assign_to": "resp",
            "capability": "services.pet.PetService.add_pet",
            "args": {"method": "POST", "path": "/pet", "name": "doggie", "status": "available"},
            "expect_mode": "ok",
            "expected_code": 200,
        },
        "assertions": [
            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
            {"expr": 'resp.json()["name"] == "doggie"', "message": "应返回新增的宠物"},
        ],
    }
    spec.update(overrides)
    return spec


def _get_pet_spec(**overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "target_file": "tests/test_pet.py",
        "function_name": "test_get_pet_by_id",
        "title": "按 ID 查询宠物",
        "expected": "返回该宠物",
        "markers": [],
        "fixtures": [],
        "setup_calls": [],
        "action_call": {
            "assign_to": "resp",
            "capability": "services.pet.PetService.get_pet",
            "args": {"method": "GET", "path": "/pet/{petId}", "petId": 1},
            "expect_mode": "ok",
        },
        "assertions": [
            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
        ],
    }
    spec.update(overrides)
    return spec


def _seed_project(conn: Any, root: Path, project_id: str = PROJECT_ID) -> None:
    config = ProjectConfig(
        id=project_id,
        name="演示项目",
        python_bin=sys.executable,
        environments={"test": EnvironmentConfig()},
    )
    conn.execute(
        """
        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (config.id, config.name, str(root), "generic_pytest", config.model_dump_json(), _now()),
    )
    conn.commit()


def _seed_draft(
    conn: Any,
    draft_id: str,
    spec: dict[str, Any],
    *,
    project_id: str = PROJECT_ID,
    status: str = "applied",
) -> None:
    conn.execute(
        """
        INSERT INTO drafts (
            id, project_id, draft_type, status, spec_json, rendered_files,
            diff_text, gate_report, created_by, updated_at
        ) VALUES (?, ?, 'pytest_case', ?, ?, '{}', '', '{}', 'local', ?)
        """,
        (draft_id, project_id, status, json.dumps(spec, ensure_ascii=False), _now()),
    )
    conn.commit()


def _make_project_with_requirement(tmp_path: Path) -> Path:
    root = tmp_path / "pet-shop"
    doc_dir = root / ".qaw" / "requirements" / SLUG
    doc_dir.mkdir(parents=True)
    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
    return root


def _load_conftest_module(path: Path, module_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(module_name, None)
    return module


# ---------------------------------------------------------------------------
# 生成
# ---------------------------------------------------------------------------


def test_generate_single_case_files_complete() -> None:
    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
    assert sorted(files) == [
        "README.md",
        "conftest.py",
        "pytest.ini",
        "requirements.txt",
        "tests/test_pet_find_by_status.py",
    ]
    test_src = files["tests/test_pet_find_by_status.py"]
    assert "NotImplementedError" not in test_src
    assert "raise NotImplementedError" not in test_src
    # 结果变量 resp 是解析后的响应体：先存 Response 再 .json() 绑定。
    assert (
        'response = client.get(f"{base_url}/pet/findByStatus", params={\'status\': [\'available\']})'
        in test_src
    )
    assert "resp = response.json()" in test_src
    assert "def test_find_pets_by_status(client, base_url)" in test_src
    assert 'assert response.status_code == 200, "状态码应为 200"' in test_src or (
        "assert response.status_code == 200, '状态码应为 200'" in test_src
    )
    # 断言里的 resp.json() 折叠为解析后的体 resp 本身。
    assert 'assert len(resp) > 0, "应返回至少一只宠物"' in test_src or (
        "assert len(resp) > 0, '应返回至少一只宠物'" in test_src
    )
    assert "pytest" in files["requirements.txt"]
    assert "httpx" in files["requirements.txt"]
    assert "testpaths = tests" in files["pytest.ini"]
    # F7：注册 generated mark，解压后跑 pytest 不再报 PytestUnknownMarkWarning。
    assert "generated" in files["pytest.ini"]
    assert "markers" in files["pytest.ini"]
    assert "pip install -r requirements.txt" in files["README.md"]
    assert "pytest -q" in files["README.md"]


def test_generate_post_and_path_param_calls() -> None:
    files = api_test_gen_service.generate_api_test_project([_add_pet_spec(), _get_pet_spec()])
    add_src = files["tests/test_pet.py"]
    assert (
        'response = client.post(f"{base_url}/pet", json={\'name\': \'doggie\', \'status\': \'available\'})'
        in add_src
    )
    get_src = files["tests/test_pet_pet_id.py"]
    assert 'response = client.get(f"{base_url}/pet/{1}")' in get_src


def test_generate_rejects_unlinked_case() -> None:
    spec = _find_status_spec()
    spec["action_call"] = {
        "assign_to": "resp",
        "capability": "services.pet.PetService.find_by_status",
        "args": {"status": ["available"]},
        "expect_mode": "ok",
    }
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.generate_api_test_project([spec])
    assert exc_info.value.code == "VALIDATION_ERROR"
    assert "未关联接口" in exc_info.value.message


def test_generate_rejects_empty_specs() -> None:
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.generate_api_test_project([])
    assert "至少一条用例" in exc_info.value.message


def test_grouping_and_duplicate_function_names() -> None:
    first = _find_status_spec()
    second = _find_status_spec(title="按标签查询宠物（再次）")
    third = _find_status_spec(title="按标签查询宠物（第三次）")
    files = api_test_gen_service.generate_api_test_project([first, second, third, _add_pet_spec()])
    assert "tests/test_pet_find_by_status.py" in files
    assert "tests/test_pet.py" in files
    grouped = files["tests/test_pet_find_by_status.py"]
    assert grouped.count("def test_find_pets_by_status(") == 1
    assert "def test_find_pets_by_status_2(client, base_url)" in grouped
    assert "def test_find_pets_by_status_3(client, base_url)" in grouped


def test_conftest_base_url_configurable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = api_test_gen_service.generate_api_test_project(
        [_find_status_spec()], base_url="https://petstore.swagger.io/v2"
    )
    conftest_path = tmp_path / "conftest.py"
    conftest_path.write_text(files["conftest.py"], encoding="utf-8")
    monkeypatch.setenv("PETSTORE_BASE_URL", "https://example.invalid")
    module = _load_conftest_module(conftest_path, "apitest_conftest_env")
    assert module.BASE_URL == "https://example.invalid"
    monkeypatch.delenv("PETSTORE_BASE_URL")
    module = _load_conftest_module(conftest_path, "apitest_conftest_default")
    assert module.BASE_URL == "https://petstore.swagger.io/v2"
    assert "PETSTORE_BASE_URL" in files["conftest.py"]
    assert "os.environ.get" in files["conftest.py"]


# ---------------------------------------------------------------------------
# 门禁与打包
# ---------------------------------------------------------------------------


def test_validate_generated_project_passes() -> None:
    files = api_test_gen_service.generate_api_test_project(
        [_find_status_spec(), _add_pet_spec()]
    )
    result = api_test_gen_service.validate_generated_project(files)
    assert result["passed"] is True
    assert result["errors"] == []
    assert {gate["name"] for gate in result["gates"]} == {
        "ruff",
        "ast_guard",
        "pytest_collect",
        "smoke_run",
    }


def test_validate_generated_project_fails_on_bad_code() -> None:
    files = {
        "conftest.py": "import os\n\nimport httpx\nimport pytest\n\n\n@pytest.fixture\ndef client():\n    yield None\n",
        "tests/test_broken.py": (
            '"""坏用例。"""\n\n\ndef test_broken(client, base_url) -> None:\n'
            '    """坏用例。"""\n    import os\n    assert os is not None, "x"\n'
        ),
    }
    result = api_test_gen_service.validate_generated_project(files)
    assert result["passed"] is False
    assert result["errors"], "门禁失败时应返回中文错误明细"
    assert any("ruff" in error for error in result["errors"])


def test_build_project_zip_contents(tmp_path: Path) -> None:
    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
    payload = api_test_gen_service.build_project_zip(files)
    archive = zipfile.ZipFile(io.BytesIO(payload))
    names = archive.namelist()
    assert names == sorted(files)
    assert "pytest.ini" in names
    assert "README.md" in names
    assert "conftest.py" in names
    assert not any(name.startswith("/") or "/../" in name for name in names)
    extract_dir = tmp_path / "unzipped"
    archive.extractall(extract_dir)
    assert (extract_dir / "pytest.ini").read_text(encoding="utf-8") == files["pytest.ini"]
    assert (extract_dir / "tests" / "test_pet_find_by_status.py").is_file()


# ---------------------------------------------------------------------------
# 第 2 步联调：需求文档 -> spec -> 工程
# ---------------------------------------------------------------------------


def test_specs_from_requirement_real_service(tmp_path: Path) -> None:
    root = _make_project_with_requirement(tmp_path)
    specs = api_test_gen_service.specs_from_requirement(root, SLUG)
    assert len(specs) == 4
    assert all(spec.get("endpoint", {}).get("path") == "/pet/findByStatus" for spec in specs)
    files = api_test_gen_service.generate_api_test_project(specs)
    result = api_test_gen_service.validate_generated_project(files)
    assert result["passed"] is True, result["errors"]


def test_specs_from_requirement_case_ids_filter(tmp_path: Path) -> None:
    root = _make_project_with_requirement(tmp_path)
    specs = api_test_gen_service.specs_from_requirement(
        root, SLUG, case_ids=[f"{SLUG}-r1-1"]
    )
    assert len(specs) == 1
    assert specs[0]["function_name"].endswith("_r1_ok")
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.specs_from_requirement(root, SLUG, case_ids=["no-such-case"])
    assert exc_info.value.code == "NOT_FOUND"
    assert "找不到用例" in exc_info.value.message


def test_specs_from_requirement_missing_document(tmp_path: Path) -> None:
    root = tmp_path / "empty-shop"
    root.mkdir()
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.specs_from_requirement(root, SLUG)
    assert "需求" in exc_info.value.message


def test_specs_from_drafts_requires_applied(tmp_path: Path) -> None:
    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project(conn, tmp_path)
        _seed_draft(conn, "draft-editing", _find_status_spec(), status="editing")
        with pytest.raises(QawError) as exc_info:
            api_test_gen_service.specs_from_drafts(conn, ["draft-editing"])
        assert "applied" in exc_info.value.message
        _seed_draft(conn, "draft-applied", _find_status_spec(), status="applied")
        specs = api_test_gen_service.specs_from_drafts(conn, ["draft-applied"])
        assert len(specs) == 1
        assert specs[0]["function_name"] == "test_find_pets_by_status"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _seed_cli_db(tmp_path: Path, *, draft_status: str = "applied") -> tuple[Path, str]:
    data_dir = tmp_path / "data"
    db_path = data_dir / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project(conn, tmp_path)
        spec = _find_status_spec()
        if draft_status == "gate-fail":
            spec["assertions"] = [{"expr": "unknown_var == 1", "message": "坏断言"}]
            draft_status = "applied"
        _seed_draft(conn, "draft-1", spec, status=draft_status)
    finally:
        conn.close()
    return data_dir, "draft-1"


def test_cli_export_cases_success(tmp_path: Path) -> None:
    data_dir, draft_id = _seed_cli_db(tmp_path)
    out_dir = tmp_path / "out"
    runner = CliRunner()
    result = runner.invoke(
        cli_app,
        ["apitest", "export", PROJECT_ID, "--cases", draft_id, "--out-dir", str(out_dir)],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 0, result.output
    assert (out_dir / "conftest.py").is_file()
    assert (out_dir / "pytest.ini").is_file()
    assert (out_dir / "README.md").is_file()
    assert (out_dir / "tests" / "test_pet_find_by_status.py").is_file()
    assert "接口测试工程已导出" in result.output


def test_cli_export_gate_failure_writes_nothing(tmp_path: Path) -> None:
    data_dir, draft_id = _seed_cli_db(tmp_path, draft_status="gate-fail")
    out_dir = tmp_path / "out"
    runner = CliRunner()
    result = runner.invoke(
        cli_app,
        ["apitest", "export", PROJECT_ID, "--cases", draft_id, "--out-dir", str(out_dir)],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 1
    assert "门禁" in result.output
    assert not out_dir.exists(), "门禁失败时不得写出任何文件"


def test_cli_export_requires_cases_or_requirement(tmp_path: Path) -> None:
    data_dir, _ = _seed_cli_db(tmp_path)
    runner = CliRunner()
    result = runner.invoke(
        cli_app,
        ["apitest", "export", PROJECT_ID, "--out-dir", str(tmp_path / "out")],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 1
    assert "二选一" in result.output


def test_cli_export_requirement(tmp_path: Path) -> None:
    root = _make_project_with_requirement(tmp_path)
    data_dir = tmp_path / "data"
    db_path = data_dir / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project(conn, root)
    finally:
        conn.close()
    out_dir = tmp_path / "out"
    runner = CliRunner()
    result = runner.invoke(
        cli_app,
        [
            "apitest",
            "export",
            PROJECT_ID,
            "--requirement",
            SLUG,
            "--out-dir",
            str(out_dir),
        ],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 0, result.output
    assert (out_dir / "tests" / "test_pet_find_by_status.py").is_file()


# ---------------------------------------------------------------------------
# Web
# ---------------------------------------------------------------------------


def _web_client(tmp_path: Path, root: Path, draft_spec: dict[str, Any] | None = None):
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        _seed_project(conn, root)
        if draft_spec is not None:
            _seed_draft(conn, "draft-1", draft_spec, status="applied")
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    app.include_router(apitest_routes.router)
    return TestClient(app)


def test_web_draft_zip_download(tmp_path: Path) -> None:
    with _web_client(tmp_path, tmp_path, _find_status_spec()) as client:
        response = client.post("/drafts/draft-1/apitest.zip", data={})
    assert response.status_code == 200, response.text[:500]
    assert "application/zip" in response.headers["content-type"]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert "pytest.ini" in archive.namelist()
    assert "README.md" in archive.namelist()
    assert "tests/test_pet_find_by_status.py" in archive.namelist()


def test_web_requirement_zip_download(tmp_path: Path) -> None:
    root = _make_project_with_requirement(tmp_path)
    with _web_client(tmp_path, root) as client:
        response = client.post(f"/requirements/{SLUG}/apitest.zip", data={})
    assert response.status_code == 200, response.text[:500]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert "tests/test_pet_find_by_status.py" in archive.namelist()


def test_web_draft_zip_gate_failure(tmp_path: Path) -> None:
    spec = _find_status_spec()
    spec["assertions"] = [{"expr": "unknown_var == 1", "message": "坏断言"}]
    with _web_client(tmp_path, tmp_path, spec) as client:
        response = client.post("/drafts/draft-1/apitest.zip", data={})
    assert response.status_code == 400
    assert "application/zip" not in response.headers.get("content-type", "")
    assert "门禁" in response.text


def test_path_param_matches_snake_case_arg() -> None:
    """路径参数 petId 应能匹配 snake_case 的 pet_id 参数。"""
    spec = _get_pet_spec(
        action_call={
            "assign_to": "resp",
            "capability": "services.pet.PetService.get_pet",
            "args": {"method": "GET", "path": "/v2/pet/{petId}", "pet_id": 1},
            "expect_mode": "ok",
        }
    )
    files = api_test_gen_service.generate_api_test_project([spec], base_url="https://petstore.swagger.io")
    assert "NotImplementedError" not in "\n".join(files.values())
    assert any('f"{base_url}/v2/pet/{1}"' in src for src in files.values())


def test_lookup_arg_name_variants() -> None:
    """参数名按原名/snake_case/camelCase/全小写等价匹配。"""
    from qaw.core.api_test_gen_service import _lookup_arg, _name_variants

    assert "pet_id" in _name_variants("petId")
    assert "petId" in _name_variants("pet_id")
    assert _lookup_arg({"pet_id": 1}, "petId") == (True, 1)
    assert _lookup_arg({"tag": "friendly"}, "tags") == (True, "friendly")
    assert _lookup_arg({"status": "available"}, "status") == (True, "available")
    assert _lookup_arg({}, "petId") == (False, None)

def test_generated_conftest_sanitizes_no_proxy() -> None:
    """生成的 conftest 应净化 NO_PROXY 里的方括号条目，避免 httpx 建 Client 报错。"""
    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
    conftest = files["conftest.py"]
    assert 'startswith("[")' in conftest
    assert "NO_PROXY" in conftest and "no_proxy" in conftest

def test_schema_enrichment_maps_query_param_names(tmp_path: Path) -> None:
    """有 conn 时按 (method, path) 查接口快照补参数 Schema：用例里的 tag 按接口定义映射为 tags。"""
    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project(conn, tmp_path)
        conn.execute(
            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
            "VALUES (?, ?, 'openapi', 'v1', 'x', ?)",
            ("snap-1", PROJECT_ID, _now()),
        )
        schema = {
            "query": {"properties": {"tags": {"type": "array", "items": {"type": "string"}}}, "required": []},
            "path": {"properties": {}, "required": []},
            "body": {"properties": {}, "required": []},
        }
        conn.execute(
            "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
            "VALUES (?, ?, ?, 'GET', '/v2/pet/findByTags', ?, '[]')",
            ("ep-1", PROJECT_ID, "snap-1", json.dumps(schema, ensure_ascii=False)),
        )
        conn.commit()
        spec = _find_status_spec(
            title="按标签查询宠物",
            action_call={
                "assign_to": "data",
                "capability": "find_pets_by_tag",
                "args": {"method": "GET", "path": "/v2/pet/findByTags", "tag": "friendly"},
                "expect_mode": "ok",
            },
            assertions=[{"expr": "data is not None", "message": "调用应返回非空结果"}],
        )
        files = api_test_gen_service.generate_api_test_project(
            [spec], conn=conn, project_id=PROJECT_ID
        )
        src = files["tests/test_v2_pet_find_by_tags.py"]
        assert "params={'tags': 'friendly'}" in src
        assert "resp = client.get" in src
        assert "data = resp.json()" in src
    finally:
        conn.close()


def test_rewrite_assertion_expr_response_attrs() -> None:
    """断言重写：.status_code 指 Response，.json() 折叠为体本身。"""
    from qaw.core.api_test_gen_service import _rewrite_assertion_expr

    assert _rewrite_assertion_expr("data.status_code == 200", "data", "resp") == "resp.status_code == 200"
    assert _rewrite_assertion_expr("len(data.json()) > 0", "data", "resp") == "len(data) > 0"
    assert _rewrite_assertion_expr("data == []", "data", "resp") == "data == []"
    assert _rewrite_assertion_expr("data['name'] == 'doggie'", "data", "resp") == "data['name'] == 'doggie'"
