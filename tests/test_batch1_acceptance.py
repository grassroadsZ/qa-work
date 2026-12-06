"""第一批交付验收：真实服务串起项目、索引、接口、执行、缺陷与 Web 页面。"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from qaw.config import WorkbenchConfig
from qaw.core.apifox_service import get_coverage_gaps, import_openapi_file, search_endpoints
from qaw.core.catalog_service import search_cases, sync_project_index
from qaw.core.defect_service import create_defect_from_run, export_run_report_md
from qaw.core.knowledge_service import query_knowledge, save_knowledge
from qaw.core.project_service import register_project
from qaw.core.recipe_service import list_recipes, sync_recipes
from qaw.core.runner_service import enqueue_pytest_run, enqueue_recipe_run, get_run
from qaw.core.worker import Worker
from qaw.db import connect, init_db
from qaw.interfaces.web.app import create_app

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture()
def workbench(tmp_path: Path) -> Iterator[tuple[WorkbenchConfig, Path, str]]:
    repo = tmp_path / "sample_repo"
    shutil.copytree(FIXTURES / "sample_repo", repo)
    project_file = repo / ".qaw" / "project.yaml"
    project_file.write_text(
        project_file.read_text(encoding="utf-8").replace(
            "python_bin: python3", f"python_bin: {sys.executable}"
        ),
        encoding="utf-8",
    )
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        project = register_project(conn, str(repo))
        sync_project_index(conn, project.id)
        sync_recipes(conn, project.id)
        import_openapi_file(
            conn,
            project.id,
            str(FIXTURES / "sample_apifox_openapi.json"),
            "2026-12-06-v1",
        )
    finally:
        conn.close()
    yield cfg, repo, project.id


def test_batch1_backend_chain(workbench: tuple[WorkbenchConfig, Path, str]) -> None:
    cfg, repo, project_id = workbench
    conn = connect(cfg.db_path)
    try:
        cases = search_cases(conn, project_id)
        assert cases.total == 1
        assert cases.items[0].title == "创建合法订单应返回已创建状态。"
        assert cases.items[0].markers == ["rest", "readonly"]
        assert len(cases.items[0].assertions) == 2

        assert [recipe.id for recipe in list_recipes(conn, project_id)] == ["sample-seed-order"]
        endpoints = search_endpoints(conn, project_id)
        assert {(item.method, item.path) for item in endpoints} == {
            ("POST", "/api/v1/orders"),
            ("POST", "/api/v1/wallet/recharge"),
        }
        assert {gap.path for gap in get_coverage_gaps(conn, project_id)} == {
            "/api/v1/orders",
            "/api/v1/wallet/recharge",
        }

        worker = Worker(cfg.db_path, runs_dir=cfg.runs_dir)
        pytest_run = enqueue_pytest_run(
            conn,
            project_id,
            env="test",
            targets=["tests/api/order/test_order_create.py"],
        )
        assert worker.run_once() is True
        pytest_detail = get_run(conn, pytest_run.id)
        assert pytest_detail.status == "passed"
        assert pytest_detail.summary.passed == 1
        assert pytest_detail.case_results[0].outcome == "passed"
        assert Path(pytest_detail.log_path or "").is_file()
        assert search_cases(conn, project_id, status="passed").total == 1

        recipe_run = enqueue_recipe_run(
            conn,
            project_id,
            recipe_id="sample-seed-order",
            env="test",
            params={"amount": 250, "channel_order": ["vx"]},
        )
        assert worker.run_once() is True
        recipe_detail = get_run(conn, recipe_run.id)
        assert recipe_detail.status == "passed"
        assert recipe_detail.output.raw["actual_channel"] == "vx"
        assert {field.key for field in recipe_detail.output.fields} == {
            "order_id",
            "actual_channel",
        }

        failing_file = repo / "tests" / "api" / "order" / "test_order_create.py"
        failing_file.write_text(
            failing_file.read_text(encoding="utf-8")
            + "\n\ndef test_order_status_must_be_paid() -> None:\n"
            '    """订单状态必须为已支付。\n\n    预期结果：状态为 PAID。\n    """\n'
            '    data = {"status": "CREATED"}\n'
            '    assert data["status"] == "PAID", "状态必须为 PAID"\n',
            encoding="utf-8",
        )
        sync_project_index(conn, project_id)
        failed_run = enqueue_pytest_run(
            conn,
            project_id,
            env="test",
            targets=["tests/api/order/test_order_create.py::test_order_status_must_be_paid"],
        )
        assert worker.run_once() is True
        failed_detail = get_run(conn, failed_run.id)
        assert failed_detail.status == "failed"
        assert failed_detail.case_results[0].failure_kind == "assertion_fail"
        assert search_cases(conn, project_id, status="failed").total == 1

        defect = create_defect_from_run(
            conn,
            project_id,
            run_id=failed_detail.id,
            nodeid=failed_detail.case_results[0].nodeid,
        )
        assert "状态必须为 PAID" in defect.evidence_md
        report = export_run_report_md(conn, failed_detail.id)
        assert "PAID" in report and "断言" in report

        save_knowledge(
            conn,
            project_id,
            topic="env_quirk",
            title="测试环境充值",
            content_md="充值到账偶发延迟",
            tags=["wallet"],
            verified_by="qa",
        )
        assert query_knowledge(conn, project_id, q="充值")[0].title == "测试环境充值"
        worker.close()
    finally:
        conn.close()


def test_batch1_web_pages_and_case_detail(workbench: tuple[WorkbenchConfig, Path, str]) -> None:
    cfg, _repo, project_id = workbench
    app = create_app(cfg, start_worker=False)
    with TestClient(app) as client:
        client.cookies.set("qaw_project", project_id)
        for path, marker in [
            ("/", "仪表盘"),
            ("/endpoints", "接口契约与覆盖"),
            ("/cases", "用例语义树"),
            ("/recipes", "造数与工具中心"),
            ("/runs", "执行台与报告"),
        ]:
            response = client.get(path)
            assert response.status_code == 200, path
            assert marker in response.text

        conn = connect(cfg.db_path)
        try:
            case = search_cases(conn, project_id).items[0]
            endpoint = search_endpoints(conn, project_id)[0]
        finally:
            conn.close()

        case_response = client.get(f"/cases/{case.id}")
        assert case_response.status_code == 200
        assert case.title in case_response.text
        assert "源码片段" in case_response.text

        endpoint_response = client.get("/endpoints/detail", params={"endpoint_id": endpoint.id})
        assert endpoint_response.status_code == 200
        assert endpoint.path in endpoint_response.text

        recipe_response = client.get("/recipes/sample-seed-order")
        assert recipe_response.status_code == 200
        assert "订单金额" in recipe_response.text
