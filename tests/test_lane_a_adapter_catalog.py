"""泳道 A 通用 pytest 适配器与目录服务测试。"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from qaw.adapters import GenericPytestAdapter, ProjectAdapter, generic_pytest
from qaw.core import ENV_FORBIDDEN, QawError
from qaw.core.catalog_service import (
    get_case_detail,
    get_case_module_tree,
    list_capabilities,
    search_cases,
    sync_project_index,
)
from qaw.core.project_service import register_project
from qaw.db import connect, init_db
from qaw.models import PytestRunRequest

SAMPLE_REPO = Path(__file__).resolve().parent / "fixtures" / "sample_repo"

PROJECT_YAML = """
project:
  id: lane-a-demo
  name: 泳道 A 临时仓库
  adapter: generic_pytest
  python_bin: python3
discovery:
  case_dirs: ["tests"]
  capability_dirs: ["services"]
  recipe_dirs: [".qaw/recipes"]
  catalog_file: ".qaw/catalog.yaml"
environments:
  test:
    pytest_args: ["--env", "test"]
    default_exclude_markers: ["ui", "defect"]
    parallel_args: ["-n", "2"]
    allow_write: true
gates:
  ruff_enabled: true
  collect_only: true
  forbid_raw_sleep: true
  require_docstring_title: true
  require_assertion: true
"""

CATALOG_YAML = "tests/nested: 嵌套订单流程\n"

TEST_FLOW = '''
"""嵌套订单流程用例。"""

from __future__ import annotations

import pytest

from services.order_flow import OrderFlow, build_user


@pytest.mark.smoke
@pytest.mark.regression
def test_nested_create_order(existing_user, client) -> None:
    """创建订单并核对完成状态。

    预期结果：订单状态为 CREATED，流程状态为 DONE。
    备注：只读复用已有用户。
    """
    helper = build_user("demo")
    flow = OrderFlow()
    response = client.post("/api/v1/orders", json={"user": helper})
    flow.confirm("/api/v1/payments")
    assert response["status"] == "CREATED", "订单应创建成功"
    assert flow.status == "DONE"
'''

ORDER_FLOW = '''
"""订单流程能力目录。"""

from __future__ import annotations

import pytest


class OrderFlow:
    """订单流程封装。"""

    def confirm(self, path: str) -> dict[str, object]:
        """确认订单支付并返回结果。"""
        return {"path": path}

    def _internal(self) -> None:
        """内部方法。"""


@pytest.fixture
def existing_user() -> dict[str, str]:
    """准备已有测试用户。"""
    return {"id": "U1"}


def build_user(name: str, *, amount: int = 0) -> dict[str, object]:
    """构造测试用户。"""
    return {"name": name, "amount": amount}
'''


def _make_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / ".qaw" / "recipes").mkdir(parents=True)
    (root / "tests" / "nested").mkdir(parents=True)
    (root / "services").mkdir()
    (root / ".qaw" / "project.yaml").write_text(PROJECT_YAML.strip(), encoding="utf-8")
    (root / ".qaw" / "catalog.yaml").write_text(CATALOG_YAML, encoding="utf-8")
    (root / "tests" / "nested" / "test_flow.py").write_text(
        textwrap.dedent(TEST_FLOW).strip(),
        encoding="utf-8",
    )
    (root / "services" / "order_flow.py").write_text(
        textwrap.dedent(ORDER_FLOW).strip(),
        encoding="utf-8",
    )
    return root


def _register(conn, root: Path):
    return register_project(conn, str(root))


def test_validate_project_and_build_command(tmp_path: Path) -> None:
    root = _make_repo(tmp_path)
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    try:
        project = _register(conn, root)
        adapter = GenericPytestAdapter()
        assert isinstance(adapter, ProjectAdapter)
        assert adapter.validate_project(root, project.config) == []
        sample_config = register_project(conn, str(SAMPLE_REPO)).config
        assert adapter.validate_project(SAMPLE_REPO, sample_config) == []

        broken_python = project.config.model_copy(update={"python_bin": "missing-python"})
        assert "Python 解释器不可用" in adapter.validate_project(root, broken_python)[0]

        command = adapter.build_pytest_command(
            root,
            project.config,
            PytestRunRequest(
                env="test",
                targets=["tests/nested/test_flow.py"],
                markers="smoke",
                extra_args=["-x"],
            ),
        )
        assert command[:4] == ["python3", "-m", "pytest", "tests/nested/test_flow.py"]
        assert "--env" in command and "test" in command
        marker_index = max(index for index, item in enumerate(command) if item == "-m")
        assert command[marker_index + 1] == "(smoke) and not ui and not defect"
        assert command[-3:] == ["-n", "2", "-x"]

        with pytest.raises(QawError) as exc_info:
            adapter.build_pytest_command(
                root,
                project.config,
                PytestRunRequest(env="prod", targets=["tests"]),
            )
        assert exc_info.value.code == ENV_FORBIDDEN
    finally:
        conn.close()


def test_ast_scan_extracts_title_expected_markers_fixtures_and_calls(tmp_path: Path) -> None:
    root = _make_repo(tmp_path)
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    try:
        project = _register(conn, root)
        adapter = GenericPytestAdapter()
        cases = adapter.scan_cases(root, project.config, {})
    finally:
        conn.close()
    assert len(cases) == 1
    case = cases[0]
    assert case.title == "创建订单并核对完成状态。"
    assert case.expected == "订单状态为 CREATED，流程状态为 DONE。"
    assert case.notes == "只读复用已有用户。"
    assert case.markers == ["smoke", "regression"]
    assert case.fixtures == ["existing_user", "client"]
    assert set(case.called_methods) == {
        "build_user",
        "OrderFlow",
        "client.post",
        "flow.confirm",
    }
    assert [assertion.expr for assertion in case.assertions] == [
        "response['status'] == 'CREATED'",
        "flow.status == 'DONE'",
    ]
    assert case.assertions[0].message == "订单应创建成功"
    assert set(case.linked_endpoints) == {"/api/v1/orders", "/api/v1/payments"}
    assert case.module_path == "tests/nested"
    assert case.module_label == "嵌套订单流程"
    assert len(case.file_sha256) == 64

    assert adapter.scan_cases(root, project.config, {case.file_path: case.file_sha256}) == []


@pytest.mark.parametrize(
    "module_marks",
    [
        "pytestmark = [pytest.mark.rest, pytest.mark.rest, pytest.mark.parametrize('value', [1])]",
        "pytestmark = pytest.mark.rest",
        "pytestmark: list = [pytest.mark.rest]",
    ],
)
def test_ast_scan_merges_module_class_and_function_business_markers(
    tmp_path: Path,
    module_marks: str,
) -> None:
    root = _make_repo(tmp_path)
    source = f'''
import pytest

{module_marks}

@pytest.mark.rest
@pytest.mark.skipif(False, reason="仅用于 AST 扫描")
def test_module_case():
    assert True

@pytest.mark.integration
@pytest.mark.usefixtures("client")
class TestOrders:
    pytestmark = [pytest.mark.orders, pytest.mark.rest]

    @pytest.mark.smoke
    @pytest.mark.integration
    @pytest.mark.parametrize("value", [1])
    @pytest.mark.filterwarnings("ignore")
    def test_order(self, value):
        pytestmark = pytest.mark.local_only
        assert value == 1

    @pytest.mark.regression
    class TestRefunds:
        @pytest.mark.xfail
        def test_refund(self):
            assert True
'''
    (root / "tests" / "nested" / "test_flow.py").write_text(source, encoding="utf-8")
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    try:
        project = _register(conn, root)
        sync_project_index(conn, project.id)
        cases = search_cases(conn, project.id).items
        assert [case.markers for case in cases] == [
            ["rest"],
            ["rest", "integration", "orders", "smoke"],
            ["rest", "integration", "orders", "regression"],
        ]
        assert search_cases(conn, project.id, marker="rest").total == 3
        assert search_cases(conn, project.id, marker="integration").total == 2
        assert search_cases(conn, project.id, marker="parametrize").total == 0
    finally:
        conn.close()


def test_catalog_incremental_sync_search_and_capabilities(tmp_path: Path) -> None:
    root = _make_repo(tmp_path)
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    try:
        project = _register(conn, root)
        first = sync_project_index(conn, project.id)
        assert first.scanned_files == 1
        assert first.upserted_cases == 1
        assert first.removed_cases == 0
        assert first.upserted_capabilities == 3

        second = sync_project_index(conn, project.id)
        assert second.upserted_cases == 0
        assert second.upserted_capabilities == 0
        assert second.removed_cases == 0

        page = search_cases(conn, project.id)
        assert page.total == 1
        tree = get_case_module_tree(conn, project.id)
        assert tree[0]["path"] == "tests"
        assert tree[0]["count"] == 1
        assert tree[0]["children"][0]["label"] == "嵌套订单流程"
        assert search_cases(conn, project.id, q="CREATED").total == 1
        assert search_cases(conn, project.id, module="tests/nested").total == 1
        assert search_cases(conn, project.id, marker="smoke").total == 1
        assert search_cases(conn, project.id, status="unrun").total == 1
        assert search_cases(conn, project.id, marker="ui").total == 0

        case = page.items[0]
        detail = get_case_detail(conn, project.id, case.id)
        assert 'assert response["status"]' in detail.source_snippet

        capabilities = list_capabilities(conn, project.id)
        assert {item.symbol_name for item in capabilities} == {
            "OrderFlow.confirm",
            "existing_user",
            "build_user",
        }
        confirm = next(item for item in capabilities if item.symbol_name == "OrderFlow.confirm")
        assert confirm.kind == "service_method"
        assert "(self, path: str)" in confirm.signature
        assert confirm.is_write_op is True
        assert len(list_capabilities(conn, project.id, kind="fixture")) == 1
        assert [item.symbol_name for item in list_capabilities(conn, project.id, q="build_user")] == [
            "build_user"
        ]

        test_file = root / "tests" / "nested" / "test_flow.py"
        original_test_source = test_file.read_text(encoding="utf-8")
        test_file.write_text(
            test_file.read_text(encoding="utf-8").replace(
                "创建订单并核对完成状态。",
                "创建订单并核对终态。",
            ),
            encoding="utf-8",
        )
        changed = sync_project_index(conn, project.id)
        assert changed.upserted_cases == 1
        assert search_cases(conn, project.id).items[0].title == "创建订单并核对终态。"

        test_file.write_text('"""暂时没有用例。"""\n', encoding="utf-8")
        emptied = sync_project_index(conn, project.id)
        assert emptied.scanned_files == 1
        assert emptied.removed_cases == 1
        assert search_cases(conn, project.id).total == 0

        test_file.write_text(original_test_source, encoding="utf-8")
        restored = sync_project_index(conn, project.id)
        assert restored.upserted_cases == 1

        test_file.unlink()
        removed = sync_project_index(conn, project.id)
        assert removed.scanned_files == 0
        assert removed.removed_cases == 1
        assert search_cases(conn, project.id).total == 0
    finally:
        conn.close()


def test_quality_gates_cover_good_and_bad_generated_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _make_repo(tmp_path)
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    try:
        project = _register(conn, root)
    finally:
        conn.close()
    adapter = GenericPytestAdapter()
    good = {
        "tests/test_generated_ok.py": '''
"""生成门禁正例。"""

from __future__ import annotations


def test_good() -> None:
    """生成用例可以通过门禁。"""
    value = 1
    assert value == 1, "应相等"
'''
    }
    report = adapter.run_quality_gates(root, project.config, good)
    assert report.passed is True
    assert [gate.name for gate in report.gates] == [
        "ruff",
        "ast_guard",
        "pytest_collect",
        "smoke_run",
    ]
    assert report.gates[-1].passed is None

    bad = {
        "tests/test_generated_bad.py": '''
"""生成门禁反例。"""

from __future__ import annotations

import time


def test_bad() -> None:
    time.sleep(0.01)
    try:
        pass
    except Exception:
        pass
'''
    }
    bad_report = adapter.run_quality_gates(root, project.config, bad)
    assert bad_report.passed is False
    ast_gate = next(gate for gate in bad_report.gates if gate.name == "ast_guard")
    rules = {error.rule for error in ast_gate.errors}
    assert {
        "forbid_raw_sleep",
        "forbid_empty_except",
        "require_docstring_title",
        "require_assertion",
    } <= rules

    monkeypatch.setattr(generic_pytest, "_ruff_executable", lambda _: None)
    unavailable = adapter.run_quality_gates(root, project.config, good)
    ruff_gate = next(gate for gate in unavailable.gates if gate.name == "ruff")
    assert ruff_gate.passed is False
    assert ruff_gate.errors[0].rule == "ruff_unavailable"

    result = adapter.sync_api_code(root, project.config, tmp_path / "openapi.json")
    assert result.status == "skipped"
