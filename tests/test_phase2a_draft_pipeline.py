"""Phase 2A 草案流水线测试：Spec 校验、确定性渲染、4 道门禁、状态机与采纳。

覆盖 DESIGN §10 2.2（模板与确定性渲染器）与 2.3（门禁与状态机），
以及 §11.4 的 gate_report 结构与 §7.1 的 Spec Schema。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from qaw.config import WorkbenchConfig
from qaw.core import QawError, catalog_service, draft_service
from qaw.core.draft_service import (
    _branch_assertion_errors,
    _render_code,
    _unregistered_import_errors,
)
from qaw.db import connect, init_db
from qaw.interfaces.cli.main import app as cli_app
from qaw.interfaces.mcp import server as mcp_server
from qaw.interfaces.web.app import create_app

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def _good_spec(target_file: str = "tests/api/test_draft_pipeline.py") -> dict:
    return {
        "target_file": target_file,
        "function_name": "test_tmp_path_exists",
        "title": "临时目录应存在",
        "expected": "data 应为 True",
        "notes": "",
        "markers": ["rest"],
        "fixtures": ["tmp_path"],
        "setup_calls": [],
        "action_call": {"assign_to": "data", "capability": "tmp_path.exists", "args": {}, "expect_mode": "ok"},
        "assertions": [{"expr": "data is True", "message": "临时目录应存在"}],
    }


@pytest.fixture()
def project_env(tmp_path: Path):
    """复制一份 sample_repo 作为可写目标项目，并注册到临时数据库。"""
    root = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
    db_path = tmp_path / "qaw.sqlite"
    conn = connect(db_path)
    try:
        init_db(conn)
        from qaw.core import project_service

        project = project_service.register_project(conn, str(root))
    finally:
        conn.close()
    conn = connect(db_path)
    yield conn, project.id, root
    conn.close()


def _submit_confirmed(conn, project_id: str, spec: dict | None = None):
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec or _good_spec())
    return draft_service.confirm_draft(conn, draft.id)


def test_submit_valid_spec_creates_editing_draft(project_env) -> None:
    conn, project_id, _ = project_env
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
    assert draft.status == "editing"
    assert draft.draft_type == "pytest_case"
    assert draft.spec["function_name"] == "test_tmp_path_exists"
    assert draft.rendered_files == {}
    assert draft.gate_report.gates == []


def test_submit_rejects_invalid_spec_with_chinese_errors(project_env) -> None:
    conn, project_id, _ = project_env
    bad_specs = [
        {**_good_spec(), "function_name": "badName"},  # 须以 test_ 开头
        {**_good_spec(), "assertions": []},  # 至少 1 条断言
        {k: v for k, v in _good_spec().items() if k != "title"},  # 缺标题
        {**_good_spec(), "action_call": {"assign_to": "data", "capability": "", "args": {}}},
    ]
    for spec in bad_specs:
        with pytest.raises(QawError) as excinfo:
            draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec)
        assert excinfo.value.code == "VALIDATION_ERROR"
        assert "草案校验失败" in excinfo.value.message
        assert excinfo.value.details


def test_submit_rejects_unknown_type_and_project(project_env) -> None:
    conn, project_id, _ = project_env
    with pytest.raises(QawError) as excinfo:
        draft_service.submit_draft(conn, project_id, draft_type="unknown", spec=_good_spec())
    assert excinfo.value.code == "VALIDATION_ERROR"
    with pytest.raises(QawError) as excinfo:
        draft_service.submit_draft(conn, "missing-project", draft_type="pytest_case", spec=_good_spec())
    assert excinfo.value.code == "NOT_FOUND"


def test_render_is_deterministic(project_env) -> None:
    conn, project_id, _ = project_env
    spec = _good_spec()
    first = _render_code("pytest_case", spec, "")
    second = _render_code("pytest_case", spec, "")
    assert first == second
    assert "def test_tmp_path_exists" in first
    assert "data = tmp_path.exists()" in first

    draft = _submit_confirmed(conn, project_id, spec)
    rendered_once = draft_service.render_and_check_draft(conn, draft.id)
    rendered_twice = draft_service.render_and_check_draft(conn, draft.id)
    assert rendered_once.rendered_files == rendered_twice.rendered_files
    assert rendered_once.diff_text == rendered_twice.diff_text


def test_refactor_case_replaces_old_function_instead_of_appending(project_env) -> None:
    """BUG-1 回归：refactor_case 渲染必须替换同名旧函数，不能追加重复定义。

    旧实现把 refactor_case 当 pytest_case 追加，渲染后同一函数定义两次，
    ruff 报 F811，调整回路永远过不了门禁。替换后文件里同名函数只能出现
    一次，旧断言消失、其余函数原样保留。
    """
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "test_draft_pipeline.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        '"""已有用例文件。"""\n\nimport pytest\n\n\n'
        "@pytest.mark.rest\n"
        "def test_tmp_path_exists(tmp_path) -> None:\n"
        '    """临时目录应存在。"""\n'
        "    data = tmp_path.exists()\n"
        "    assert data is True, '旧断言'\n"
        "\n\n"
        "def test_other_kept() -> None:\n"
        "    assert True\n",
        encoding="utf-8",
    )
    spec = _good_spec("tests/api/test_draft_pipeline.py")
    draft = draft_service.submit_draft(conn, project_id, draft_type="refactor_case", spec=spec)
    draft = draft_service.confirm_draft(conn, draft.id)
    rendered = draft_service.render_and_check_draft(conn, draft.id)
    content = rendered.rendered_files["tests/api/test_draft_pipeline.py"]
    assert content.count("def test_tmp_path_exists") == 1
    assert "旧断言" not in content
    assert "data = tmp_path.exists()" in content
    assert "def test_other_kept" in content
    assert "assert True" in content


def test_refactor_case_missing_function_reports_chinese_error(project_env) -> None:
    """BUG-1：目标文件里找不到同名旧函数时报中文错误，不追加重复定义。"""
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "test_draft_pipeline.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        '"""已有用例文件。"""\n\n\ndef test_other() -> None:\n    assert True\n',
        encoding="utf-8",
    )
    spec = _good_spec("tests/api/test_draft_pipeline.py")
    draft = draft_service.submit_draft(conn, project_id, draft_type="refactor_case", spec=spec)
    draft = draft_service.confirm_draft(conn, draft.id)
    with pytest.raises(QawError) as excinfo:
        draft_service.render_and_check_draft(conn, draft.id)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert "找不到用例函数 test_tmp_path_exists" in excinfo.value.message


def test_render_appends_pytest_import_when_missing() -> None:
    spec = _good_spec()
    existing = '"""已有用例文件。"""\n\nimport json\n\n\nimport pytest\n'
    # 上面 existing 自带 import pytest 时不重复；下面是不带的情况
    existing_without = '"""已有用例文件。"""\n\nimport json\n\n\ndef test_old() -> None:\n    assert True\n'
    rendered = _render_code("pytest_case", spec, existing_without)
    assert rendered.count("import pytest") == 1
    assert "import pytest" in rendered.split("def test_old")[0]
    assert "def test_tmp_path_exists" in rendered
    # 补的 import 应在模块 docstring 之后、原有 import 块末尾，不在文件第 1 行
    assert rendered.startswith('"""已有用例文件。"""')
    assert rendered.index("import json") < rendered.index("import pytest")
    # isort 段顺序：pytest（第三方）应在标准库之后、项目内模块之前
    existing_full = (
        '"""Petstore Demo 用例。"""\n\nimport json\nimport subprocess\n\n'
        "from services.petstore_api import find_pets_by_tag\n"
    )
    rendered_full = _render_code(
        "pytest_case", spec, existing_full, frozenset({"services"})
    )
    assert rendered_full.count("import pytest") == 1
    assert rendered_full.index("import subprocess") < rendered_full.index("import pytest")
    assert rendered_full.index("import pytest") < rendered_full.index("from services.petstore_api")
    rendered_with = _render_code("pytest_case", spec, existing)
    assert rendered_with.count("import pytest") == 1
    assert _render_code("pytest_case", spec, existing_without) == rendered


def test_gate_report_format_matches_design_11_4(project_env) -> None:
    conn, project_id, _ = project_env
    draft = _submit_confirmed(conn, project_id)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_passed"
    payload = draft.gate_report.model_dump(mode="json")
    assert set(payload) == {"passed", "gates"}
    assert payload["passed"] is True
    assert [gate["name"] for gate in payload["gates"]] == ["ruff", "ast_guard", "pytest_collect", "smoke_run"]
    for gate in payload["gates"]:
        assert set(gate) == {"name", "passed", "errors"}
        for error in gate["errors"]:
            assert set(error) == {"line", "rule", "message"}
    assert payload["gates"][3]["passed"] is None  # 未开试跑时 smoke 门禁为未执行


def test_happy_path_with_smoke_run(project_env) -> None:
    conn, project_id, _ = project_env
    draft = _submit_confirmed(conn, project_id)
    draft = draft_service.render_and_check_draft(conn, draft.id, run_smoke=True)
    assert draft.status == "gate_passed"
    smoke = next(gate for gate in draft.gate_report.gates if gate.name == "smoke_run")
    assert smoke.passed is True


def test_gate_blocks_raw_sleep(project_env) -> None:
    conn, project_id, _ = project_env
    spec = _good_spec()
    spec["assertions"] = [{"expr": "time.sleep(1) is None", "message": "不应睡眠"}]
    draft = _submit_confirmed(conn, project_id, spec)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_failed"
    assert draft.gate_report.passed is False
    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
    assert any(error.rule == "forbid_raw_sleep" for error in ast_gate.errors)


def test_gate_blocks_no_assert_in_existing_file(project_env) -> None:
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "test_legacy.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("def test_legacy_without_assert():\n    value = 1\n", encoding="utf-8")
    spec = _good_spec("tests/api/test_legacy.py")
    draft = _submit_confirmed(conn, project_id, spec)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_failed"
    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
    assert any(error.rule == "require_assertion" for error in ast_gate.errors)


def test_gate_ignores_pre_existing_unregistered_import_in_existing_file(project_env) -> None:
    """目标文件里本来就有的导入（如 import requests）不应由本次草案的门禁拦截；
    只有草案新引入的未登记导入才会被拦截（见 test_unregistered_import_guard_unit）。"""
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "test_imports.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "import requests  # noqa: F401\n\n\ndef test_old():\n    assert True\n",
        encoding="utf-8",
    )
    spec = _good_spec("tests/api/test_imports.py")
    draft = _submit_confirmed(conn, project_id, spec)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
    assert not any(error.rule == "unregistered_import" for error in ast_gate.errors)


def test_branch_assertion_guard_unit() -> None:
    code = (
        "def test_branch_only():\n"
        "    if True:\n"
        "        assert True\n"
    )
    errors = _branch_assertion_errors(code, "test_x.py")
    assert [error.rule for error in errors] == ["assertion_skipped_in_branch"]

    code_ok = "def test_main_flow():\n    assert True\n    if True:\n        assert True\n"
    assert _branch_assertion_errors(code_ok, "test_x.py") == []

    code_early_return = (
        "def test_early_return():\n"
        "    if True:\n"
        "        return\n"
        "    assert True\n"
    )
    assert _branch_assertion_errors(code_early_return, "test_x.py")


def test_unregistered_import_guard_unit() -> None:
    errors = _unregistered_import_errors("import requests\nimport pytest\n", "test_x.py", set())
    assert [error.rule for error in errors] == ["unregistered_import"]
    assert _unregistered_import_errors("import pytest\nfrom pathlib import Path\n", "test_x.py", set()) == []


def test_state_machine_illegal_transitions(project_env) -> None:
    conn, project_id, _ = project_env
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
    # 未确认不能渲染
    with pytest.raises(QawError) as excinfo:
        draft_service.render_and_check_draft(conn, draft.id)
    assert excinfo.value.code == "VALIDATION_ERROR"
    # 未确认不能采纳（先校验批准，再校验门禁）
    with pytest.raises(QawError) as excinfo:
        draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)
    assert excinfo.value.code == "GATE_FAILED"
    # 确认后不能再次确认
    draft_service.confirm_draft(conn, draft.id)
    with pytest.raises(QawError) as excinfo:
        draft_service.confirm_draft(conn, draft.id)
    assert excinfo.value.code == "VALIDATION_ERROR"


def test_gate_failed_can_be_fixed_and_reconfirmed(project_env) -> None:
    conn, project_id, _ = project_env
    spec = _good_spec()
    spec["assertions"] = [{"expr": "time.sleep(1) is None", "message": "不应睡眠"}]
    draft = _submit_confirmed(conn, project_id, spec)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_failed"
    draft = draft_service.confirm_draft(
        conn,
        draft.id,
        spec_patch={"assertions": [{"expr": "data is True", "message": "临时目录应存在"}]},
    )
    assert draft.status == "confirmed"
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_passed"


def test_apply_without_approval_rejected_and_file_not_written(project_env) -> None:
    conn, project_id, root = project_env
    draft = _submit_confirmed(conn, project_id)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_passed"
    assert "+def test_tmp_path_exists" in draft.diff_text
    with pytest.raises(QawError) as excinfo:
        draft_service.apply_draft(conn, draft.id, operator="tester", approved=False)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert not (root / "tests" / "api" / "test_draft_pipeline.py").exists()


def test_apply_writes_file_with_diff_preview(project_env) -> None:
    conn, project_id, root = project_env
    draft = _submit_confirmed(conn, project_id)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    result = draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)
    assert result.status == "applied"
    assert result.written_files == ["tests/api/test_draft_pipeline.py"]
    target = root / "tests" / "api" / "test_draft_pipeline.py"
    assert target.is_file()
    assert "def test_tmp_path_exists" in target.read_text(encoding="utf-8")
    assert draft_service.get_draft(conn, draft.id).status == "applied"
    with pytest.raises(QawError):
        draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)


def test_list_and_get_draft(project_env) -> None:
    conn, project_id, _ = project_env
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
    assert [item.id for item in draft_service.list_drafts(conn, project_id)] == [draft.id]
    assert draft_service.list_drafts(conn, project_id, status="gate_passed") == []
    assert draft_service.get_draft(conn, draft.id).id == draft.id
    with pytest.raises(QawError) as excinfo:
        draft_service.get_draft(conn, "missing-draft")
    assert excinfo.value.code == "NOT_FOUND"


def test_recipe_and_service_method_render_and_pass_gates(project_env) -> None:
    conn, project_id, _ = project_env
    recipe = draft_service.submit_draft(
        conn,
        project_id,
        draft_type="recipe",
        spec={
            "target_file": "scripts/seed_demo.py",
            "name": "造一条演示数据",
            "description": "演示造数脚本",
            "params": [{"name": "amount", "label": "金额", "type": "number", "default": 100, "required": True}],
        },
    )
    recipe = draft_service.confirm_draft(conn, recipe.id)
    recipe = draft_service.render_and_check_draft(conn, recipe.id)
    assert recipe.status == "gate_passed"
    assert "argparse" in recipe.rendered_files["scripts/seed_demo.py"]

    method = draft_service.submit_draft(
        conn,
        project_id,
        draft_type="service_method",
        spec={
            "target_file": "services/demo_service.py",
            "class_name": "DemoService",
            "function_name": "create_demo",
            "title": "创建演示数据",
            "params": [{"name": "amount", "annotation": "float"}],
            "return_type": "dict",
        },
    )
    method = draft_service.confirm_draft(conn, method.id)
    method = draft_service.render_and_check_draft(conn, method.id)
    assert method.status == "gate_passed"
    assert "class DemoService" in method.rendered_files["services/demo_service.py"]
    # 同一 Spec 两次渲染结果相同
    assert _render_code("service_method", method.spec, "") == method.rendered_files["services/demo_service.py"]


def test_phase_2_1_list_capabilities_still_works(project_env) -> None:
    conn, project_id, _ = project_env
    catalog_service.sync_project_index(conn, project_id, full=True)
    caps = catalog_service.list_capabilities(conn, project_id, q="OrderService")
    assert {cap.symbol_name for cap in caps} == {
        "OrderService.create_order",
        "OrderService.recharge_with_fallback",
    }


def test_cli_draft_full_pipeline(tmp_path: Path) -> None:
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    runner = CliRunner()
    sample_repo = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", sample_repo)
    assert runner.invoke(cli_app, ["project", "add", str(sample_repo), "--json"], env=env).exit_code == 0
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(_good_spec()), encoding="utf-8")
    submitted = runner.invoke(
        cli_app, ["draft", "submit", "sample-shop", "--spec-file", str(spec_path), "--json"], env=env
    )
    assert submitted.exit_code == 0, submitted.output
    draft_id = json.loads(submitted.output)["id"]
    assert runner.invoke(cli_app, ["draft", "confirm", draft_id, "--json"], env=env).exit_code == 0
    rendered = runner.invoke(cli_app, ["draft", "render", draft_id, "--json"], env=env)
    assert rendered.exit_code == 0, rendered.output
    assert json.loads(rendered.output)["status"] == "gate_passed"
    no_approve = runner.invoke(cli_app, ["draft", "apply", draft_id, "--json"], env=env)
    assert no_approve.exit_code == 1
    applied = runner.invoke(cli_app, ["draft", "apply", draft_id, "--approve", "--json"], env=env)
    assert applied.exit_code == 0, applied.output
    assert json.loads(applied.output)["status"] == "applied"


def test_web_drafts_pages_and_actions(tmp_path: Path) -> None:
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    root = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        from qaw.core import project_service

        project_service.register_project(conn, str(root))
        draft = draft_service.submit_draft(conn, "sample-shop", draft_type="pytest_case", spec=_good_spec())
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        listing = client.get("/drafts")
        assert listing.status_code == 200
        assert "草案工作台" in listing.text
        assert draft.id in listing.text

        detail = client.get(f"/drafts/{draft.id}")
        assert detail.status_code == 200
        assert "确认草案" in detail.text

        confirmed = client.post(f"/drafts/{draft.id}/confirm", follow_redirects=False)
        assert confirmed.status_code == 303
        rendered = client.post(f"/drafts/{draft.id}/render", data={}, follow_redirects=False)
        assert rendered.status_code == 303
        detail = client.get(f"/drafts/{draft.id}")
        assert detail.status_code == 200
        assert "门禁通过" in detail.text
        assert "Unified Diff 预览" in detail.text

        applied = client.post(f"/drafts/{draft.id}/apply", data={"approved": "1"}, follow_redirects=False)
        assert applied.status_code == 303
        assert (root / "tests" / "api" / "test_draft_pipeline.py").is_file()


def test_mcp_draft_tools_use_same_service(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path / "data"))
    root = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
    conn = connect(Path(str(tmp_path / "data")) / "qaw.sqlite")
    try:
        init_db(conn)
        from qaw.core import project_service

        project_service.register_project(conn, str(root))
    finally:
        conn.close()
    submitted = mcp_server.submit_draft(project_id="sample-shop", draft_type="pytest_case", spec=_good_spec())
    assert submitted["ok"] is True
    draft_id = submitted["data"]["id"]
    rendered = mcp_server.render_and_check_draft(draft_id=draft_id)
    # 未确认不能渲染：MCP 应返回结构化错误而非抛异常
    assert rendered["ok"] is False
    assert rendered["error"]["code"] == "VALIDATION_ERROR"


def test_builtin_scaffold_init_empty_dir_and_first_case_passes(tmp_path: Path) -> None:
    import subprocess
    import sys

    from qaw.core.project_service import init_scaffold_project

    root = tmp_path / "new-proj"
    conn = connect(tmp_path / "qaw.sqlite")
    try:
        init_db(conn)
        project = init_scaffold_project(conn, str(root))
        assert project.id == "new-proj"
        assert project.adapter_type == "builtin_scaffold"
        assert (root / ".qaw" / "project.yaml").is_file()
        assert (root / "tests" / "test_smoke.py").is_file()
        assert (root / "services" / "demo_service.py").is_file()
        # 二次初始化应拒绝，避免覆盖已有项目配置
        with pytest.raises(QawError):
            init_scaffold_project(conn, str(root))
        result = catalog_service.sync_project_index(conn, project.id, full=True)
        assert result.upserted_cases == 1
        caps = catalog_service.list_capabilities(conn, project.id, q="DemoService")
        assert [cap.symbol_name for cap in caps] == ["DemoService.greet"]
        assert caps[0].summary == "返回问候语。"
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_smoke.py", "-q"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert "1 passed" in completed.stdout
    finally:
        conn.close()


def test_builtin_scaffold_cli(tmp_path: Path) -> None:
    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
    runner = CliRunner()
    result = runner.invoke(
        cli_app, ["project", "scaffold", str(tmp_path / "proj"), "--json"], env=env
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["id"] == "proj"
    assert payload["adapter_type"] == "builtin_scaffold"
    assert (tmp_path / "proj" / "tests" / "test_smoke.py").is_file()


def test_capability_registry_skips_private_magic_and_local_functions(project_env) -> None:
    conn, project_id, root = project_env
    extra = root / "services" / "extra.py"
    extra.write_text(
        '"""能力过滤验证模块。"""\n\n\n'
        "def public_helper(name: str) -> str:\n"
        '    """公开辅助函数。"""\n'
        "    def _local_inner() -> None:\n"
        "        pass\n"
        "    return name\n\n\n"
        "def _private_helper() -> None:\n"
        "    pass\n\n\n"
        "class Extra:\n"
        '    """额外服务。"""\n\n'
        "    def public_method(self) -> None:\n"
        '        """公开方法。"""\n\n'
        "    def _private_method(self) -> None:\n"
        "        pass\n\n"
        "    def __magic__(self) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    catalog_service.sync_project_index(conn, project_id, full=True)
    caps = catalog_service.list_capabilities(conn, project_id, q="extra")
    symbols = {cap.symbol_name for cap in caps}
    assert symbols == {"public_helper", "Extra.public_method"}
    helper = next(cap for cap in caps if cap.symbol_name == "public_helper")
    assert helper.module_name == "services.extra"
    assert helper.signature == "(name: str)"
    assert helper.summary == "公开辅助函数。"
    # 按关键词/域过滤：模块名关键词应命中，私有符号查不到
    assert catalog_service.list_capabilities(conn, project_id, q="_private") == []
    assert catalog_service.list_capabilities(conn, project_id, q="services.extra")


def test_apifox_snapshot_is_incremental_and_never_wipes_old_rows(project_env) -> None:
    from qaw.core import apifox_service

    conn, project_id, _ = project_env
    fixture = FIXTURE_DIR / "sample_apifox_openapi.json"
    first = apifox_service.import_openapi_file(conn, project_id, str(fixture), "v1")
    assert first.endpoint_count >= 1
    # 同一份文档再导一版：旧快照与旧接口行必须保留，新版全部为 unchanged
    second = apifox_service.import_openapi_file(conn, project_id, str(fixture), "v2")
    assert second.added == [] and second.removed == [] and second.modified == []
    rows = conn.execute(
        "SELECT id, version_label FROM api_snapshots WHERE project_id = ? ORDER BY version_label",
        (project_id,),
    ).fetchall()
    assert [row["version_label"] for row in rows] == ["v1", "v2"]
    old_rows = conn.execute(
        "SELECT COUNT(*) FROM endpoints WHERE snapshot_id = ?", (first.snapshot_id,)
    ).fetchone()[0]
    assert old_rows == first.endpoint_count
    # 改一个接口路径再导一版：应出现 added/removed，旧快照仍可追溯
    doc = json.loads(fixture.read_text(encoding="utf-8"))
    paths = doc["paths"]
    old_path = next(iter(paths))
    paths["/api/v1/orders-v2"] = paths.pop(old_path)
    import tempfile

    changed_path = Path(tempfile.mkdtemp()) / "openapi-v3.json"
    changed_path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    third = apifox_service.import_openapi_file(conn, project_id, str(changed_path), "v3")
    assert third.added and third.removed
    assert (
        conn.execute("SELECT COUNT(*) FROM api_snapshots WHERE project_id = ?", (project_id,)).fetchone()[0]
        == 3
    )


def test_render_never_writes_target_repo_before_apply(project_env) -> None:
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "order" / "test_order_create.py"
    before = target.read_text(encoding="utf-8")
    draft = _submit_confirmed(conn, project_id)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_passed"
    assert target.read_text(encoding="utf-8") == before
    assert not (root / "tests" / "api" / "test_draft_pipeline.py").exists()


def test_render_escapes_triple_quotes_with_repr(project_env) -> None:
    import ast

    spec = _good_spec()
    spec["title"] = '标题含 """ 注入尝试'
    spec["assertions"] = [{"expr": "data is True", "message": '提示含 "双引号" 与 \'单引号\''}]
    rendered = _render_code("pytest_case", spec, "")
    tree = ast.parse(rendered)
    assert tree is not None
    # 标题里的三引号已被剥离：全文恰好只有文件头与函数 docstring 两组三引号
    assert rendered.count('"""') == 4
    assert "data is True" in rendered


# --- 高优修复项（合并前）：解释器、校验/转义、Web 页内修正 ---


def test_submit_rejects_bad_arg_key_and_bad_expr(project_env) -> None:
    conn, project_id, _ = project_env
    bad_key = _good_spec()
    bad_key["action_call"] = {**bad_key["action_call"], "args": {"bad-key": 1}}
    with pytest.raises(QawError) as excinfo:
        draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=bad_key)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert "参数名" in excinfo.value.message

    bad_expr = _good_spec()
    bad_expr["assertions"] = [{"expr": "data ===", "message": "坏表达式"}]
    with pytest.raises(QawError) as excinfo:
        draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=bad_expr)
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert "断言表达式" in excinfo.value.message


def test_gate_blocks_eval_exec_import(project_env) -> None:
    conn, project_id, _ = project_env
    spec = _good_spec()
    spec["assertions"] = [{"expr": "eval('1') == 1", "message": "不应动态执行"}]
    draft = _submit_confirmed(conn, project_id, spec)
    draft = draft_service.render_and_check_draft(conn, draft.id)
    assert draft.status == "gate_failed"
    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
    assert any(error.rule == "forbid_eval_exec_import" for error in ast_gate.errors)


def test_render_sanitizes_trailing_quote_backslash_and_newline() -> None:
    import ast

    spec = _good_spec()
    spec["title"] = '标题以引号结尾"\n第二行'
    spec["expected"] = "预期以反斜杠结尾\\"
    rendered = _render_code("pytest_case", spec, "")
    assert ast.parse(rendered) is not None
    # 单行标题里的换行已替换为空格，不会把 docstring 拆成多行结构
    assert "标题以引号结尾\" 第二行" in rendered


def test_smoke_gate_uses_project_python_not_workbench_python(tmp_path: Path) -> None:
    from qaw.core.draft_service import _run_smoke_gate

    root = tmp_path
    rendered = _render_code("pytest_case", _good_spec(), "")
    target_file = "tests/api/test_draft_pipeline.py"
    # 用一个假解释器证明 smoke 门禁确实调的是项目配置的 python_bin，
    # 而不是工作台自身的 sys.executable：假解释器被调用后会留标记文件。
    marker = tmp_path / "fake-python-called.txt"
    fake_python = tmp_path / "fake-python"
    fake_python.write_text(
        f"#!/bin/sh\n# fake project python\ntouch {marker}\nexit 0\n", encoding="utf-8"
    )
    fake_python.chmod(0o755)
    result = _run_smoke_gate(root, {target_file: rendered}, target_file, str(fake_python))
    assert result.passed is True
    assert marker.is_file()

    # 项目根目录下没有配置的解释器时，回退到工作台解释器，门禁仍可跑。
    fallback = _run_smoke_gate(root, {target_file: rendered}, target_file, "missing-python-xyz")
    assert fallback.passed is True


def test_collect_gate_uses_project_python(tmp_path: Path) -> None:
    from qaw.adapters.generic_pytest import GenericPytestAdapter
    from qaw.models.project import ProjectConfig

    rendered = _render_code("pytest_case", _good_spec(), "")
    marker = tmp_path / "fake-python-called.txt"
    fake_python = tmp_path / "fake-python"
    fake_python.write_text(
        f"#!/bin/sh\n# fake project python\ntouch {marker}\nexit 0\n", encoding="utf-8"
    )
    fake_python.chmod(0o755)
    config = ProjectConfig(id="x", name="x", python_bin=str(fake_python))
    report = GenericPytestAdapter().run_quality_gates(
        tmp_path, config, {"tests/api/test_draft_pipeline.py": rendered}
    )
    collect = next(gate for gate in report.gates if gate.name == "pytest_collect")
    assert collect.passed is True
    assert marker.is_file()


def test_web_confirm_with_spec_patch_after_gate_failed(tmp_path: Path) -> None:
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    root = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        from qaw.core import project_service

        project_service.register_project(conn, str(root))
        spec = _good_spec()
        spec["assertions"] = [{"expr": "time.sleep(1) is None", "message": "不应睡眠"}]
        draft = draft_service.submit_draft(conn, "sample-shop", draft_type="pytest_case", spec=spec)
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        assert client.post(f"/drafts/{draft.id}/confirm", follow_redirects=False).status_code == 303
        assert client.post(f"/drafts/{draft.id}/render", data={}, follow_redirects=False).status_code == 303
        detail = client.get(f"/drafts/{draft.id}")
        assert "门禁失败" in detail.text
        # 详情页在 gate_failed 时应有可编辑的 spec_json 文本框
        assert 'name="spec_json"' in detail.text
        fixed = _good_spec()
        fixed["assertions"] = [{"expr": "data is True", "message": "临时目录应存在"}]
        confirmed = client.post(
            f"/drafts/{draft.id}/confirm",
            data={"spec_json": json.dumps(fixed, ensure_ascii=False)},
            follow_redirects=False,
        )
        assert confirmed.status_code == 303
        rendered = client.post(f"/drafts/{draft.id}/render", data={}, follow_redirects=False)
        assert rendered.status_code == 303
        detail = client.get(f"/drafts/{draft.id}")
        assert "门禁通过" in detail.text
