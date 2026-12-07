"""`qaw requirement validate` + SSRF 白名单校验 + 变量作用域测试。

覆盖：
- validate 通过 / 各类格式错误（缺字段、规则表列不对、slug 非法、
  编号不连续、linked_endpoints 格式错、version 写 v2）；
- 生成入口先校验（格式漂移时 specs_from_requirement 直接拒绝）；
- SSRF 放行公网与 localhost（显式开关）、拒绝私网 / 169.254.169.254 /
  非 http(s) / 带用户名密码 / 解析到私网的主机名；
- 生成时与执行前各做一次 SSRF 校验；
- 变量覆盖顺序：环境变量 > 导出时传入 > 默认值。
"""

from __future__ import annotations

import importlib.util
import json
import socket
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError, api_test_gen_service
from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR
from qaw.core.requirement_service import (
    create_requirement,
    validate_requirement,
    validate_requirement_text,
    validate_requirements,
)
from qaw.core.ssrf import check_request_url
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as main_app
from qaw.interfaces.web.app import create_app

PROJECT_ID = "demo"
SLUG = "pet-find-status"


def _now() -> str:
    return datetime.now(UTC).isoformat()


VALID_MD = """\
---
id: pet-find-status
title: 按状态查询宠物
status: approved
version: 2
owner: tester
linked_endpoints:
  - GET /pet/findByStatus
---

# 按状态查询宠物

## 背景

背景文本。

## 业务目标

目标文本。

## 适用范围

范围文本。

## 业务规则

| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 状态为 available | 返回宠物列表 | high | GET /pet/findByStatus | 正向 | status 取值见枚举 |
| R2 | 状态为空 | 返回空列表 | medium | GET /pet/findByStatus | 边界 | 状态为空 |
"""


def _write_doc(root: Path, slug: str, text: str) -> Path:
    path = root / ".qaw" / "requirements" / slug / "index.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _seed_project_row(conn: Any, project_id: str, root_path: Path) -> None:
    from qaw.models import EnvironmentConfig, ProjectConfig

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


def _spec() -> dict[str, Any]:
    return {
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
            "args": {"method": "GET", "path": "/pet/findByStatus", "status": ["available"]},
            "expect_mode": "ok",
            "expected_code": 200,
        },
        "assertions": [
            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
        ],
    }


def _fake_getaddrinfo(monkeypatch: pytest.MonkeyPatch, ip: str) -> None:
    def _fake(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port or 443))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake)


# ---------------------------------------------------------------------------
# validate：通过
# ---------------------------------------------------------------------------


def test_validate_accepts_written_doc(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(
        repo,
        "Find Pets By Tag",
        background="背景",
        goal="目标",
        scope="范围",
        rules=[
            {
                "condition": "传入有效标签",
                "expected": "返回宠物列表",
                "priority": "high",
                "linked_endpoints": ["GET /pet/findByTags"],
            }
        ],
    )
    result = validate_requirement(repo, doc.slug)
    assert result.passed is True
    assert result.issues == []


def test_validate_accepts_handwritten_doc_with_string_version(tmp_path: Path) -> None:
    # version 写成 "1" 字符串、关联接口带查询串，都是既有解析器接受的写法。
    text = VALID_MD.replace("version: 2", 'version: "1"').replace(
        "GET /pet/findByStatus", "GET /pet/findByStatus?status=available"
    )
    repo = tmp_path / "repo"
    _write_doc(repo, SLUG, text)
    result = validate_requirement(repo, SLUG)
    assert result.passed is True, result.issues


def test_validate_text_reports_passed_for_valid_doc() -> None:
    result = validate_requirement_text(VALID_MD, SLUG)
    assert result.passed is True
    assert result.slug == SLUG


# ---------------------------------------------------------------------------
# validate：各类格式错误（行 + 字段）
# ---------------------------------------------------------------------------


def test_validate_missing_frontmatter_field() -> None:
    text = VALID_MD.replace("title: 按状态查询宠物\n", "")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "title" and "缺少必填字段" in issue.message for issue in result.issues)


def test_validate_missing_frontmatter() -> None:
    result = validate_requirement_text("# 只有标题，没有 frontmatter\n", SLUG)
    assert result.passed is False
    assert any(issue.field == "frontmatter" for issue in result.issues)


def test_validate_version_v2_rejected() -> None:
    text = VALID_MD.replace("version: 2", "version: v2")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    issue = next(item for item in result.issues if item.field == "version")
    assert "整数" in issue.message
    assert issue.line is not None and issue.line > 0


def test_validate_bad_status_and_id_mismatch() -> None:
    text = VALID_MD.replace("status: approved", "status: pending")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "status" for issue in result.issues)

    text = VALID_MD.replace("id: pet-find-status", "id: other-slug")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "id" and "不一致" in issue.message for issue in result.issues)


def test_validate_bad_linked_endpoint_format() -> None:
    text = VALID_MD.replace("  - GET /pet/findByStatus", "  - /pet/findByStatus")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "linked_endpoints" for issue in result.issues)


def test_validate_rule_table_header_missing_column() -> None:
    text = VALID_MD.replace(" | 边界/枚举说明 |", " |")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    issue = next(item for item in result.issues if item.field == "业务规则表头")
    assert issue.line is not None and issue.line > 0
    assert "边界/枚举说明" in issue.message


def test_validate_rule_row_wrong_column_count() -> None:
    text = VALID_MD.replace("| R2 | 状态为空 | 返回空列表 | medium | GET /pet/findByStatus | 边界 | 状态为空 |", "| R2 | 状态为空 | 返回空列表 | medium | GET /pet/findByStatus | 边界 |")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    issue = next(item for item in result.issues if item.field == "业务规则")
    assert issue.line is not None and "7 列" in issue.message


def test_validate_rule_numbers_must_be_continuous() -> None:
    text = VALID_MD.replace("| R2 |", "| R3 |")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    issue = next(item for item in result.issues if item.field == "业务规则.编号")
    assert "R2" in issue.message and "R3" in issue.message
    assert issue.line is not None and issue.line > 0


def test_validate_rule_bad_endpoint_and_priority() -> None:
    text = VALID_MD.replace("GET /pet/findByStatus | 正向", "findByStatus | 正向")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "业务规则.关联接口" for issue in result.issues)

    text = VALID_MD.replace("| high |", "| urgent |")
    result = validate_requirement_text(text, SLUG)
    assert result.passed is False
    assert any(issue.field == "业务规则.优先级" for issue in result.issues)


def test_validate_illegal_slug() -> None:
    result = validate_requirement_text(VALID_MD, "Bad_Slug")
    assert result.passed is False
    assert any(issue.field == "slug" for issue in result.issues)


def test_validate_missing_document_raises_not_found(tmp_path: Path) -> None:
    with pytest.raises(QawError) as exc_info:
        validate_requirement(tmp_path / "repo", "no-such-req")
    assert exc_info.value.code == NOT_FOUND


def test_validate_all_reports_each_doc(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write_doc(repo, SLUG, VALID_MD)
    _write_doc(repo, "bad-req", VALID_MD.replace("id: pet-find-status", "id: bad-req").replace("version: 2", "version: v2"))
    results = validate_requirements(repo)
    assert [item.slug for item in results] == ["bad-req", SLUG]
    assert results[0].passed is False
    assert results[1].passed is True


# ---------------------------------------------------------------------------
# 生成入口先校验
# ---------------------------------------------------------------------------


def test_specs_from_requirement_rejects_drifted_doc(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write_doc(repo, SLUG, VALID_MD.replace("| R2 |", "| R3 |"))
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.specs_from_requirement(repo, SLUG)
    assert exc_info.value.code == VALIDATION_ERROR
    assert "格式校验未通过" in exc_info.value.message
    assert "R2" in exc_info.value.message


def test_specs_from_requirement_accepts_valid_doc(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write_doc(repo, SLUG, VALID_MD)
    specs = api_test_gen_service.specs_from_requirement(repo, SLUG)
    assert len(specs) == 4


# ---------------------------------------------------------------------------
# SSRF：放行 / 拒绝
# ---------------------------------------------------------------------------


def test_ssrf_allows_public_ip_literal() -> None:
    assert check_request_url("https://8.8.8.8/dns-query") == "https://8.8.8.8/dns-query"


def test_ssrf_allows_public_hostname(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_getaddrinfo(monkeypatch, "93.184.216.34")
    assert check_request_url("https://petstore.swagger.io/v2") == "https://petstore.swagger.io/v2"


def test_ssrf_allows_benchmark_range_from_sandbox_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    # 本沙箱里 Petstore 解析到 198.18.191.74（基准测试段），不得误伤。
    _fake_getaddrinfo(monkeypatch, "198.18.191.74")
    assert check_request_url("https://petstore.swagger.io/v2")


@pytest.mark.parametrize(
    "url",
    [
        "http://10.0.0.5/admin",
        "https://192.168.1.1/",
        "http://172.16.0.9/api",
        "http://169.254.169.254/latest/meta-data/",
        "http://0.0.0.0/",
        "http://[::1]/",
        "http://100.64.0.1/",
    ],
)
def test_ssrf_rejects_private_and_metadata(url: str) -> None:
    with pytest.raises(QawError) as exc_info:
        check_request_url(url)
    assert exc_info.value.code == VALIDATION_ERROR
    assert "SSRF" in exc_info.value.message


@pytest.mark.parametrize("url", ["ftp://example.com/file", "gopher://example.com/", "example.com", ""])
def test_ssrf_rejects_non_http_scheme(url: str) -> None:
    with pytest.raises(QawError) as exc_info:
        check_request_url(url)
    assert exc_info.value.code == VALIDATION_ERROR


def test_ssrf_rejects_url_with_credentials() -> None:
    with pytest.raises(QawError) as exc_info:
        check_request_url("https://user:pass@example.com/")
    assert "用户名/密码" in exc_info.value.message


def test_ssrf_rejects_hostname_resolving_to_private(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_getaddrinfo(monkeypatch, "10.1.2.3")
    with pytest.raises(QawError) as exc_info:
        check_request_url("https://internal.example.com/api")
    assert "私网地址" in exc_info.value.message


def test_ssrf_rejects_unresolvable_hostname(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        raise socket.gaierror("Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", _fail)
    with pytest.raises(QawError) as exc_info:
        check_request_url("https://no-such-host.invalid/")
    assert "无法解析" in exc_info.value.message


def test_ssrf_localhost_denied_by_default() -> None:
    with pytest.raises(QawError) as exc_info:
        check_request_url("http://127.0.0.1:8000/api")
    assert "回环地址" in exc_info.value.message
    with pytest.raises(QawError):
        check_request_url("http://localhost:8000/api")


def test_ssrf_localhost_allowed_with_explicit_flag() -> None:
    assert check_request_url("http://127.0.0.1:8000/api", allow_localhost=True)
    assert check_request_url("http://localhost:8000/api", allow_localhost=True)


def test_ssrf_localhost_allowed_with_env_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QAW_ALLOW_LOCALHOST", "1")
    assert check_request_url("http://127.0.0.1:8000/api")
    monkeypatch.setenv("QAW_ALLOW_LOCALHOST", "0")
    with pytest.raises(QawError):
        check_request_url("http://127.0.0.1:8000/api")


# ---------------------------------------------------------------------------
# 生成时 SSRF 校验
# ---------------------------------------------------------------------------


def test_generate_rejects_private_base_url() -> None:
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.generate_api_test_project([_spec()], base_url="http://169.254.169.254")
    assert exc_info.value.code == VALIDATION_ERROR
    assert "SSRF" in exc_info.value.message


def test_generate_rejects_localhost_base_url_by_default() -> None:
    with pytest.raises(QawError) as exc_info:
        api_test_gen_service.generate_api_test_project([_spec()], base_url="http://127.0.0.1:8000")
    assert "回环地址" in exc_info.value.message


def test_generate_allows_localhost_base_url_with_env_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QAW_ALLOW_LOCALHOST", "1")
    files = api_test_gen_service.generate_api_test_project([_spec()], base_url="http://127.0.0.1:8000")
    assert "conftest.py" in files


def test_generate_allows_public_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_getaddrinfo(monkeypatch, "93.184.216.34")
    files = api_test_gen_service.generate_api_test_project([_spec()], base_url="https://petstore.swagger.io/v2")
    assert "conftest.py" in files


# ---------------------------------------------------------------------------
# 变量作用域：环境变量 > 导出时传入 > 默认值
# ---------------------------------------------------------------------------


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


def test_variable_scope_order_env_over_export_over_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = api_test_gen_service.generate_api_test_project(
        [_spec()], base_url="https://staging.example.com/v2"
    )
    conftest_path = tmp_path / "conftest.py"
    conftest_path.write_text(files["conftest.py"], encoding="utf-8")

    # 1. 环境变量最高：覆盖导出时传入的地址。
    monkeypatch.setenv("PETSTORE_BASE_URL", "https://dev.example.com")
    module = _load_conftest_module(conftest_path, "scope_conftest_env")
    assert module.BASE_URL == "https://dev.example.com"

    # 2. 不设环境变量：用导出时传入的地址。
    monkeypatch.delenv("PETSTORE_BASE_URL")
    module = _load_conftest_module(conftest_path, "scope_conftest_export")
    assert module.BASE_URL == "https://staging.example.com/v2"

    # 3. 导出时未传：用生成器默认值。
    default_files = api_test_gen_service.generate_api_test_project([_spec()])
    default_path = tmp_path / "conftest_default.py"
    default_path.write_text(default_files["conftest.py"], encoding="utf-8")
    module = _load_conftest_module(default_path, "scope_conftest_default")
    assert module.BASE_URL == api_test_gen_service.DEFAULT_BASE_URL


def test_variable_scope_documented_in_conftest_and_readme() -> None:
    files = api_test_gen_service.generate_api_test_project(
        [_spec()], base_url="https://staging.example.com/v2"
    )
    assert "环境变量 PETSTORE_BASE_URL > 导出时传入" in files["conftest.py"]
    readme = files["README.md"]
    assert "变量作用域与覆盖顺序" in readme
    assert "环境变量" in readme and "导出时传入" in readme and "默认值" in readme
    assert api_test_gen_service.DEFAULT_BASE_URL in readme


# ---------------------------------------------------------------------------
# CLI：qaw requirement validate
# ---------------------------------------------------------------------------


def test_cli_validate_pass_and_fail(tmp_path: Path) -> None:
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
            '[{"condition": "传入有效标签", "expected": "返回宠物列表", "priority": "high"}]',
            "--json",
        ],
        env=env,
    )
    assert created.exit_code == 0, created.output
    slug = json.loads(created.output)["slug"]

    passed = runner.invoke(main_app, ["requirement", "validate", project_id, slug], env=env)
    assert passed.exit_code == 0, passed.output
    assert "校验通过" in passed.output

    # 手写改坏规则编号，校验应失败并指明行与字段。
    doc_path = repo / ".qaw" / "requirements" / slug / "index.md"
    text = doc_path.read_text(encoding="utf-8")
    assert "| R1 |" in text
    doc_path.write_text(text.replace("| R1 |", "| R9 |"), encoding="utf-8")
    failed = runner.invoke(main_app, ["requirement", "validate", project_id, slug], env=env)
    assert failed.exit_code == 1
    assert "校验未通过" in failed.output
    assert "R9" in failed.output or "R1" in failed.output

    # 不带 slug 时校验全部需求。
    failed_all = runner.invoke(main_app, ["requirement", "validate", project_id], env=env)
    assert failed_all.exit_code == 1
    assert slug in failed_all.output


# ---------------------------------------------------------------------------
# Web：详情页校验按钮
# ---------------------------------------------------------------------------


def test_web_validate_button(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    doc = create_requirement(repo, "Find Pets By Tag", background="背景", rules=[
        {"condition": "传入有效标签", "expected": "返回宠物列表", "priority": "high"},
    ])
    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
    _seed_project_db(cfg.db_path, repo)
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        detail = client.get(f"/requirements/{doc.slug}")
        assert detail.status_code == 200
        assert "校验格式" in detail.text

        passed = client.post(f"/requirements/{doc.slug}/validate", follow_redirects=False)
        assert passed.status_code == 200
        assert "格式校验" in passed.text
        assert "校验通过" in passed.text

        doc_path = repo / ".qaw" / "requirements" / doc.slug / "index.md"
        text = doc_path.read_text(encoding="utf-8")
        # 规则编号漂移（宽容解析仍能读，严格校验应报错），按钮应展示问题。
        assert "| R1 |" in text
        doc_path.write_text(text.replace("| R1 |", "| R9 |"), encoding="utf-8")
        failed = client.post(f"/requirements/{doc.slug}/validate", follow_redirects=False)
        assert failed.status_code == 200
        assert "校验未通过" in failed.text
        assert "R9" in failed.text


def _seed_project_db(db_path: Path, repo: Path) -> None:
    conn = connect(db_path)
    try:
        init_db(conn)
        _seed_project_row(conn, PROJECT_ID, repo)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 执行前 SSRF 校验（Worker）
# ---------------------------------------------------------------------------


def _make_worker_project(tmp_path: Path) -> tuple[Any, Path, str, Path, Path]:
    import yaml

    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    init_db(conn)
    root = tmp_path / "repo"
    root.mkdir()
    (root / ".qaw").mkdir()
    (root / "tests").mkdir()
    config = {
        "project": {
            "id": PROJECT_ID,
            "name": "执行校验项目",
            "adapter": "generic_pytest",
            "python_bin": sys.executable,
        },
        "discovery": {"case_dirs": ["tests"], "capability_dirs": [], "recipe_dirs": [".qaw/recipes"], "catalog_file": None},
        "environments": {
            "test": {"pytest_args": [], "default_exclude_markers": [], "parallel_args": [], "allow_write": True}
        },
        "gates": {"ruff_enabled": False, "collect_only": False, "forbid_raw_sleep": False, "require_docstring_title": False, "require_assertion": False},
    }
    (root / ".qaw" / "project.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    conn.execute(
        """
        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (PROJECT_ID, config["project"]["name"], str(root), "generic_pytest", json.dumps(config, ensure_ascii=False), _now()),
    )
    conn.commit()
    return conn, root, PROJECT_ID, db_path, tmp_path / "runs"


def test_worker_refuses_generated_project_with_private_base_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from qaw.adapters.base import FakeProjectAdapter
    from qaw.core import runner_service
    from qaw.core.worker import Worker

    monkeypatch.setattr(runner_service, "_load_adapter", lambda row: FakeProjectAdapter())
    conn, root, project_id, db_path, runs_dir = _make_worker_project(tmp_path)
    try:
        files = api_test_gen_service.generate_api_test_project([_spec()])
        (root / "conftest.py").write_text(files["conftest.py"], encoding="utf-8")
        (root / "tests" / "test_pet_find_by_status.py").write_text(
            files["tests/test_pet_find_by_status.py"], encoding="utf-8"
        )
        run = runner_service.enqueue_pytest_run(
            conn, project_id, env="test", targets=["tests/test_pet_find_by_status.py"]
        )
        monkeypatch.setenv("PETSTORE_BASE_URL", "http://169.254.169.254")
        worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
        try:
            assert worker.run_once() is True
        finally:
            worker.close()
        detail = runner_service.get_run(conn, run.id)
        assert detail.status == "error"
        log_text = (runs_dir / f"{run.id}.log").read_text(encoding="utf-8")
        assert "SSRF" in log_text
        assert "未执行" in log_text
    finally:
        conn.close()


def test_worker_does_not_block_plain_project_with_private_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """普通 pytest 用例（无生成工程 conftest）不受执行前 SSRF 校验影响。"""
    from qaw.adapters.base import FakeProjectAdapter
    from qaw.core import runner_service
    from qaw.core.worker import Worker

    monkeypatch.setattr(runner_service, "_load_adapter", lambda row: FakeProjectAdapter())
    conn, root, project_id, db_path, runs_dir = _make_worker_project(tmp_path)
    try:
        (root / "tests" / "test_demo.py").write_text(
            "def test_ok():\n    assert True\n", encoding="utf-8"
        )
        run = runner_service.enqueue_pytest_run(
            conn, project_id, env="test", targets=["tests/test_demo.py"]
        )
        monkeypatch.setenv("PETSTORE_BASE_URL", "http://169.254.169.254")
        worker = Worker(db_path, poll_interval=0.01, runs_dir=runs_dir)
        try:
            assert worker.run_once() is True
        finally:
            worker.close()
        detail = runner_service.get_run(conn, run.id)
        assert detail.status == "passed", detail.summary
    finally:
        conn.close()
