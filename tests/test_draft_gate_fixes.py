"""草案门禁两处 Demo 修复的回归测试。

1. ``_unregistered_import_errors`` 只拦截相对目标文件已存在内容新增的
   导入：往早就 ``import httpx`` 的既有用例文件里追加用例，不应被门禁挡住。
2. ``_resolve_executable`` 不得把 ``.venv/bin/python`` 这样的符号链接
   解析成系统 Python（会丢 venv 上下文，导致 pytest 找不到）。
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from qaw.adapters.generic_pytest import _resolve_executable
from qaw.core import draft_service
from qaw.core.draft_service import (
    _import_roots,
    _unregistered_import_errors,
)
from qaw.db import connect, init_db

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def test_import_roots_extracts_top_level_names():
    assert _import_roots("import httpx\nfrom services.foo import bar\n") == {"httpx", "services"}
    assert _import_roots("import os, sys\n") == {"os", "sys"}
    assert _import_roots("not valid python ((((") == set()


def test_unregistered_import_flags_new_third_party_import():
    errors = _unregistered_import_errors("import httpx\n", "tests/a.py", set())
    assert [e.rule for e in errors] == ["unregistered_import"]


def test_unregistered_import_ignores_pre_existing_import():
    errors = _unregistered_import_errors(
        "import httpx\n", "tests/a.py", set(), existing_roots={"httpx"}
    )
    assert errors == []


def test_unregistered_import_still_flags_new_import_when_others_pre_exist():
    errors = _unregistered_import_errors(
        "import httpx\nimport requests\n",
        "tests/a.py",
        set(),
        existing_roots={"httpx"},
    )
    assert [e.message for e in errors] == [
        "导入 requests 未登记在能力目录中，请先通过 list_capabilities 确认已登记的能力或改用标准库/pytest"
    ]


def test_resolve_executable_keeps_venv_symlink(tmp_path: Path):
    """venv 的 python 是指向系统 Python 的符号链接，必须原样返回。"""
    venv_bin = tmp_path / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    link = venv_bin / "python"
    link.symlink_to(sys.executable)
    resolved = _resolve_executable(tmp_path, str(link))
    assert resolved == str(link)
    assert Path(resolved).is_symlink()
    # 解析后指向系统 Python 本体，但返回的路径必须是 venv 里的符号链接本身
    assert Path(resolved).resolve() == Path(sys.executable).resolve()


@pytest.fixture()
def project_env(tmp_path: Path):
    """复制 sample_repo，并在既有用例文件顶部加一行 import httpx。"""
    root = tmp_path / "proj"
    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
    target = root / "tests" / "api" / "order" / "test_order_create.py"
    text = target.read_text(encoding="utf-8")
    # 插在 from __future__ 之后、其他 import 之前，保持导入顺序合法
    marker = "from __future__ import annotations\n"
    assert marker in text
    old_block = marker + "\nimport pytest\n"
    assert old_block in text
    target.write_text(
        text.replace(old_block, marker + "\nimport httpx  # noqa: F401\nimport pytest\n", 1),
        encoding="utf-8",
    )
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


def test_smoke_gate_runs_only_new_case_not_whole_file(project_env) -> None:
    """试跑门禁只跑本次草案新增的用例：文件里其他旧用例失败也不应连带判失败。"""
    conn, project_id, root = project_env
    target = root / "tests" / "api" / "order" / "test_order_create.py"
    text = target.read_text(encoding="utf-8")
    target.write_text(
        text
        + '\n\ndef test_old_broken() -> None:\n    """旧的失败用例。"""\n    assert False, "故意失败"\n',
        encoding="utf-8",
    )
    spec = {
        "target_file": "tests/api/order/test_order_create.py",
        "function_name": "test_tmp_path_exists",
        "title": "临时目录应存在",
        "expected": "data 应为 True",
        "markers": ["rest"],
        "fixtures": ["tmp_path"],
        "setup_calls": [],
        "action_call": {"assign_to": "data", "capability": "tmp_path.exists", "args": {}, "expect_mode": "ok"},
        "assertions": [{"expr": "data is True", "message": "临时目录应存在"}],
    }
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec)
    draft_service.confirm_draft(conn, draft.id)
    checked = draft_service.render_and_check_draft(conn, draft.id, run_smoke=True)
    gates = {gate.name: gate for gate in checked.gate_report.gates}
    assert gates["smoke_run"].passed is True, gates["smoke_run"].errors
    assert checked.status == "gate_passed"


def test_draft_into_file_with_pre_existing_httpx_import_passes_gates(project_env) -> None:
    conn, project_id, _ = project_env
    spec = {
        "target_file": "tests/api/order/test_order_create.py",
        "function_name": "test_tmp_path_exists",
        "title": "临时目录应存在",
        "expected": "data 应为 True",
        "markers": ["rest"],
        "fixtures": ["tmp_path"],
        "setup_calls": [],
        "action_call": {"assign_to": "data", "capability": "tmp_path.exists", "args": {}, "expect_mode": "ok"},
        "assertions": [{"expr": "data is True", "message": "临时目录应存在"}],
    }
    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec)
    draft_service.confirm_draft(conn, draft.id)
    checked = draft_service.render_and_check_draft(conn, draft.id, run_smoke=False)
    gates = {gate.name: gate for gate in checked.gate_report.gates}
    assert gates["ast_guard"].passed is True, gates["ast_guard"].errors
    assert gates["pytest_collect"].passed is True, gates["pytest_collect"].errors
    assert checked.status == "gate_passed"
