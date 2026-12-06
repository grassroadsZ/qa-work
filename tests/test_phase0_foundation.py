"""Phase 0 共享底座校验测试：建表、WAL、模型、脱敏与适配器契约。"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from qaw.adapters import FakeProjectAdapter, ProjectAdapter
from qaw.core import REDACTED, VALIDATION_ERROR, QawError, redact_dict, redact_text
from qaw.db import SCHEMA_VERSION, connect, init_db
from qaw.models import CaseDraftSpec, ProjectConfig, PytestRunRequest, RecipeOut

EXPECTED_TABLES = {
    "schema_version",
    "projects",
    "api_snapshots",
    "endpoints",
    "case_items",
    "capabilities",
    "recipes",
    "runs",
    "run_case_results",
    "suites",
    "drafts",
    "defects",
    "knowledge_entries",
}


def test_init_db_creates_all_tables_and_wal(tmp_path: Path) -> None:
    db_file = tmp_path / "qaw.sqlite"
    conn = connect(db_file)
    try:
        init_db(conn)
        # 幂等再次执行不应报错
        init_db(conn)

        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert EXPECTED_TABLES.issubset(tables)

        version_row = conn.execute("SELECT version FROM schema_version").fetchone()
        assert version_row["version"] == SCHEMA_VERSION

        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(journal_mode).lower() == "wal"
    finally:
        conn.close()


def test_sample_repo_configs_match_pydantic_models() -> None:
    sample_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
    raw_project = yaml.safe_load((sample_root / ".qaw" / "project.yaml").read_text(encoding="utf-8"))
    cfg = ProjectConfig.model_validate(
        {
            **raw_project["project"],
            "discovery": raw_project["discovery"],
            "environments": raw_project["environments"],
            "gates": raw_project["gates"],
        }
    )
    assert cfg.id == "sample-shop"
    assert cfg.environments["staging"].allow_write is False

    raw_recipe = yaml.safe_load(
        (sample_root / ".qaw" / "recipes" / "seed_order.yaml").read_text(encoding="utf-8")
    )
    recipe = RecipeOut.model_validate({**raw_recipe, "project_id": cfg.id})
    assert recipe.id == "sample-seed-order"
    assert len(recipe.params) == 2


def test_case_draft_spec_validation() -> None:
    spec = CaseDraftSpec.model_validate(
        {
            "target_file": "tests/api/order/test_order_create.py",
            "function_name": "test_create_order_ok",
            "title": "创建订单成功。",
            "action_call": {"capability": "order_service.create_order", "args": {"sku_id": "S1"}},
            "assertions": [{"expr": "data['status'] == 'CREATED'", "message": "状态应为 CREATED"}],
        }
    )
    assert spec.function_name == "test_create_order_ok"

    with pytest.raises(ValidationError):
        CaseDraftSpec.model_validate(
            {
                "target_file": "a.py",
                "function_name": "invalid_name",
                "title": "缺少 test_ 前缀",
                "action_call": {"capability": "svc.run"},
                "assertions": [],
            }
        )


def test_fake_adapter_satisfies_protocol(tmp_path: Path) -> None:
    adapter = FakeProjectAdapter()
    assert isinstance(adapter, ProjectAdapter)
    cfg = ProjectConfig(id="demo", name="Demo")
    assert adapter.validate_project(tmp_path, cfg) == []
    cmd = adapter.build_pytest_command(tmp_path, cfg, PytestRunRequest(env="test", targets=["tests"]))
    assert "-m" in cmd and "pytest" in cmd


def test_redaction_masks_tokens_and_sensitive_keys() -> None:
    raw = "Authorization: Bearer abc.def.ghi mysql://user:s3cr3t@127.0.0.1:3306/db"
    masked = redact_text(raw)
    assert "abc.def.ghi" not in masked
    assert "s3cr3t" not in masked
    assert REDACTED in masked

    payload = redact_dict({"token": "123", "nested": {"Password": "pwd", "ok": "yes"}})
    assert payload["token"] == REDACTED
    assert payload["nested"]["Password"] == REDACTED
    assert payload["nested"]["ok"] == "yes"


def test_qaw_error_serialization() -> None:
    err = QawError(VALIDATION_ERROR, "缺少必填参数", {"field": "amount"})
    assert err.to_dict() == {
        "code": VALIDATION_ERROR,
        "message": "缺少必填参数",
        "details": {"field": "amount"},
    }
