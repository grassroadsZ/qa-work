"""Phase 2B Apifox 在线同步测试：Core 同步/Diff、配置存储、Web/CLI/MCP 薄层。

只用 /tmp 临时数据目录；HTTP 全部用 httpx.MockTransport 伪造，
不访问真实 Apifox；Token 全部为测试用假值。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sqlite3
import stat
from pathlib import Path

import httpx
import pytest

from qaw.core import QawError
from qaw.core.apifox_service import (
    get_apifox_config,
    save_apifox_config,
    sync_from_apifox,
)
from qaw.core.project_service import register_project
from qaw.db import connect, init_db

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLE_REPO = FIXTURES / "sample_repo"
EXPORT_FIXTURE = FIXTURES / "apifox_export.json"

FAKE_TOKEN = "apifox-test-token-abcdef123456"
FAKE_APIFOX_PROJECT_ID = "123"


def _connection(tmp_path: Path) -> tuple[sqlite3.Connection, str]:
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    project = register_project(conn, str(SAMPLE_REPO))
    return conn, project.id


def _export_document() -> dict:
    return json.loads(EXPORT_FIXTURE.read_text(encoding="utf-8"))


def _transport(document: dict | None = None, status: int = 200, **kwargs) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if "capture" in kwargs:
            kwargs["capture"].append(request)
        if document is None:
            return httpx.Response(status, json={"message": "error"})
        return httpx.Response(status, json=document)

    return httpx.MockTransport(handler)


def _sync(
    conn: sqlite3.Connection,
    project_id: str,
    transport: httpx.MockTransport,
    **kwargs,
) -> object:
    return sync_from_apifox(
        conn,
        project_id,
        project_id_apifox=FAKE_APIFOX_PROJECT_ID,
        token=FAKE_TOKEN,
        http_client=transport,
        version_label=kwargs.pop("version_label", None) or "sync-test",
        **kwargs,
    )


# ---------------------------------------------------------------------------
# 在线同步：成功、Diff 分类、增量（禁清空重插）
# ---------------------------------------------------------------------------


def test_sync_posts_export_openapi_and_first_sync_all_added(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    captured: list[httpx.Request] = []
    transport = _transport(_export_document(), capture=captured)
    try:
        result = _sync(conn, project_id, transport)
        assert len(captured) == 1
        request = captured[0]
        assert request.method == "POST"
        assert str(request.url) == (
            "https://api.apifox.com/v1/projects/123/export-openapi"
        )
        assert request.headers["authorization"] == f"Bearer {FAKE_TOKEN}"
        assert request.headers["x-apifox-api-version"] == "2024-03-28"
        body = json.loads(request.content.decode("utf-8"))
        assert body["scope"] == {"type": "ALL"}
        assert body["oasVersion"] == "3.0"
        assert body["exportFormat"] == "JSON"
        assert body["options"]["includeApifoxExtensionProperties"] is True

        assert result.endpoint_count == 3
        assert set(result.added) == {
            "POST /api/v1/orders",
            "GET /api/v1/orders/{orderId}",
            "POST /api/v1/wallet/recharge",
        }
        assert result.modified == []
        assert result.removed == []
        assert result.source_type == "apifox_url"
        assert result.version_label == "sync-test"
        # 覆盖率缺口联动：首版全部新增且无关联用例，缺口为 3 条。
        assert len(result.coverage_gaps) == 3
        assert {gap.path for gap in result.coverage_gaps} == {
            "/api/v1/orders",
            "/api/v1/orders/{orderId}",
            "/api/v1/wallet/recharge",
        }
        row = conn.execute(
            "SELECT source_type FROM api_snapshots WHERE id = ?",
            (result.snapshot_id,),
        ).fetchone()
        assert row["source_type"] == "apifox_url"
        assert FAKE_TOKEN not in json.dumps(result.model_dump(mode="json"))
    finally:
        conn.close()


def test_sync_second_time_keeps_uncovered_endpoints(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
        second = _sync(conn, project_id, _transport(_export_document()), version_label="v2")
        assert second.added == []
        assert second.modified == []
        assert second.removed == []
        assert len(second.coverage_gaps) == 3
        assert {gap.change_status for gap in second.coverage_gaps} == {"unchanged"}
        assert second.endpoint_count == 3
    finally:
        conn.close()


def test_sync_modified_when_field_type_or_enum_changes(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
        changed = _export_document()
        changed["components"]["schemas"]["CreateOrderReq"]["properties"]["amount"] = {
            "type": "integer"
        }
        changed["paths"]["/api/v1/wallet/recharge"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"]["properties"]["channel"]["enum"] = ["vx"]
        result = _sync(conn, project_id, _transport(changed), version_label="v2")
        assert result.added == []
        assert set(result.modified) == {
            "POST /api/v1/orders",
            "POST /api/v1/wallet/recharge",
        }
        assert result.removed == []
        assert len(result.coverage_gaps) == 3
    finally:
        conn.close()


def test_sync_removed_when_endpoint_disappears(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
        pruned = _export_document()
        del pruned["paths"]["/api/v1/wallet/recharge"]
        result = _sync(conn, project_id, _transport(pruned), version_label="v2")
        assert result.added == []
        assert result.modified == []
        assert result.removed == ["POST /api/v1/wallet/recharge"]
        assert {gap.path for gap in result.coverage_gaps} == {
            "/api/v1/orders",
            "/api/v1/orders/{orderId}",
        }
    finally:
        conn.close()


def test_sync_is_incremental_and_never_wipes_old_rows(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        first = _sync(conn, project_id, _transport(_export_document()), version_label="v1")
        _sync(conn, project_id, _transport(_export_document()), version_label="v2")
        pruned = _export_document()
        del pruned["paths"]["/api/v1/wallet/recharge"]
        _sync(conn, project_id, _transport(pruned), version_label="v3")
        assert conn.execute("SELECT COUNT(*) FROM api_snapshots").fetchone()[0] == 3
        # 3 + 3 + 2 行：旧快照的接口行全部保留，无清空重插。
        assert conn.execute("SELECT COUNT(*) FROM endpoints").fetchone()[0] == 8
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM endpoints WHERE snapshot_id = ?",
                (first.snapshot_id,),
            ).fetchone()[0]
            == 3
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 在线同步：失败一律中文错误
# ---------------------------------------------------------------------------


def test_sync_401_404_return_chinese_errors(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        with pytest.raises(QawError) as exc_401:
            _sync(conn, project_id, _transport(None, status=401))
        assert "未授权" in exc_401.value.message
        assert "401" in exc_401.value.message
        assert FAKE_TOKEN not in str(exc_401.value.message)
        assert FAKE_TOKEN not in json.dumps(exc_401.value.details)

        with pytest.raises(QawError) as exc_404:
            _sync(conn, project_id, _transport(None, status=404))
        assert "项目不存在" in exc_404.value.message
        assert "404" in exc_404.value.message
    finally:
        conn.close()


def test_sync_timeout_returns_chinese_error(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("连接超时", request=request)

    try:
        with pytest.raises(QawError) as exc_info:
            sync_from_apifox(
                conn,
                project_id,
                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
                token=FAKE_TOKEN,
                http_client=httpx.MockTransport(handler),
                timeout=5,
                version_label="timeout-test",
            )
        assert "超时" in exc_info.value.message
        assert "5" in exc_info.value.message
    finally:
        conn.close()


def test_sync_invalid_document_returns_chinese_error(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)

    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json", headers={"Content-Type": "application/json"})

    def no_paths_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"openapi": "3.0.3", "info": {"title": "x"}})

    try:
        with pytest.raises(QawError) as exc_bad:
            sync_from_apifox(
                conn,
                project_id,
                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
                token=FAKE_TOKEN,
                http_client=httpx.MockTransport(bad_json_handler),
                version_label="bad",
            )
        assert "不是有效的 JSON" in exc_bad.value.message
        with pytest.raises(QawError) as exc_paths:
            sync_from_apifox(
                conn,
                project_id,
                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
                token=FAKE_TOKEN,
                http_client=httpx.MockTransport(no_paths_handler),
                version_label="bad",
            )
        assert "缺少 paths" in exc_paths.value.message
    finally:
        conn.close()


def test_sync_without_config_or_credentials_errors_in_chinese(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        with pytest.raises(QawError) as exc_info:
            sync_from_apifox(
                conn,
                project_id,
                keys_dir=tmp_path / "keys",
                http_client=_transport(_export_document()),
            )
        assert "尚未配置 Apifox" in exc_info.value.message
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 配置存储：0600、只显掩码、Token 不落库、不进日志
# ---------------------------------------------------------------------------


def test_config_save_get_masked_0600_and_token_not_in_db(tmp_path: Path, caplog) -> None:
    keys_dir = tmp_path / "keys"
    with caplog.at_level(logging.INFO):
        saved = save_apifox_config(
            keys_dir,
            "sample-shop",
            project_id_apifox=FAKE_APIFOX_PROJECT_ID,
            token=FAKE_TOKEN,
        )
    target = keys_dir / "apifox-sample-shop.json"
    assert target.is_file()
    assert FAKE_TOKEN not in target.read_text(encoding="utf-8")
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
    assert saved.token_masked == "apif...3456"
    assert saved.has_token is True
    assert FAKE_TOKEN not in saved.token_masked

    loaded = get_apifox_config(keys_dir, "sample-shop")
    assert loaded is not None
    assert loaded.token_masked == "apif...3456"
    assert loaded.apifox_project_id == FAKE_APIFOX_PROJECT_ID
    assert FAKE_TOKEN not in json.dumps(loaded.model_dump(mode="json"))
    assert FAKE_TOKEN not in caplog.text

    assert get_apifox_config(keys_dir, "missing-project") is None

    conn, project_id = _connection(tmp_path)
    try:
        result = _sync(conn, project_id, _transport(_export_document()))
        assert result.endpoint_count == 3
        db_bytes = (tmp_path / "qaw.sqlite").read_bytes()
        assert FAKE_TOKEN.encode() not in db_bytes
    finally:
        conn.close()


def test_config_save_rejects_empty_token_and_bad_base_url(tmp_path: Path) -> None:
    keys_dir = tmp_path / "keys"
    with pytest.raises(QawError, match="Access Token 不能为空"):
        save_apifox_config(keys_dir, "sample-shop", project_id_apifox="123", token="  ")
    with pytest.raises(QawError, match="Apifox 项目 ID 不能为空"):
        save_apifox_config(keys_dir, "sample-shop", project_id_apifox=" ", token=FAKE_TOKEN)
    with pytest.raises(QawError, match="http"):
        save_apifox_config(
            keys_dir, "sample-shop", project_id_apifox="123", token=FAKE_TOKEN, base_url="ftp://x"
        )


def test_config_save_with_empty_token_reuses_saved_token(tmp_path: Path) -> None:
    keys_dir = tmp_path / "keys"
    save_apifox_config(keys_dir, "sample-shop", project_id_apifox="111", token=FAKE_TOKEN)
    saved = save_apifox_config(keys_dir, "sample-shop", project_id_apifox="222", token=None)
    assert saved.apifox_project_id == "222"
    assert saved.token_masked == "apif...3456"


def test_legacy_apifox_token_is_migrated(tmp_path: Path) -> None:
    keys_dir = tmp_path / "keys"
    keys_dir.mkdir()
    path = keys_dir / "apifox-sample-shop.json"
    path.write_text(json.dumps({
        "project_id_apifox": "123",
        "access_token": FAKE_TOKEN,
        "base_url": "https://api.apifox.com",
    }), encoding="utf-8")
    assert get_apifox_config(keys_dir, "sample-shop").token_masked == "apif...3456"
    assert FAKE_TOKEN not in path.read_text(encoding="utf-8")


def test_sync_uses_saved_config_when_no_token_passed(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    keys_dir = tmp_path / "keys"
    save_apifox_config(
        keys_dir, project_id, project_id_apifox=FAKE_APIFOX_PROJECT_ID, token=FAKE_TOKEN
    )
    try:
        result = sync_from_apifox(
            conn,
            project_id,
            keys_dir=keys_dir,
            http_client=_transport(_export_document()),
            version_label="from-config",
        )
        assert result.apifox_project_id == FAKE_APIFOX_PROJECT_ID
        assert result.endpoint_count == 3
        assert FAKE_TOKEN not in json.dumps(result.model_dump(mode="json"))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Web：/endpoints 页的在线同步按钮与 Token 配置表单
# ---------------------------------------------------------------------------


def _seed_web_client(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from qaw.config import WorkbenchConfig
    from qaw.interfaces.web.app import create_app

    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        register_project(conn, str(SAMPLE_REPO))
    finally:
        conn.close()
    app = create_app(cfg, start_worker=False)
    client = TestClient(app)
    return client, cfg


def test_web_endpoints_page_has_sync_button_and_config_form(tmp_path: Path, monkeypatch) -> None:
    client, _cfg = _seed_web_client(tmp_path, monkeypatch)
    with client:
        page = client.get("/endpoints")
        assert page.status_code == 200
        assert "在线同步" in page.text
        assert "/endpoints/apifox-sync" in page.text
        assert "/endpoints/apifox-config" in page.text
        assert "保存 Apifox 配置" in page.text
        assert FAKE_TOKEN not in page.text


def test_web_config_save_shows_only_mask_and_sync_route_200(
    tmp_path: Path, monkeypatch
) -> None:
    from qaw.core import apifox_service

    client, cfg = _seed_web_client(tmp_path, monkeypatch)
    real_sync = apifox_service.sync_from_apifox
    transport = _transport(_export_document())

    def fake_sync(conn, project_id, **kwargs):
        kwargs["http_client"] = transport
        return real_sync(conn, project_id, **kwargs)

    monkeypatch.setattr(apifox_service, "sync_from_apifox", fake_sync)
    with client:
        saved = client.post(
            "/endpoints/apifox-config",
            data={
                "apifox_project_id": FAKE_APIFOX_PROJECT_ID,
                "access_token": FAKE_TOKEN,
                "base_url": "https://api.apifox.com",
            },
            follow_redirects=False,
        )
        assert saved.status_code == 303
        assert saved.headers["location"] == "/endpoints?config_saved=1"
        config_file = cfg.keys_dir / "apifox-sample-shop.json"
        assert config_file.is_file()
        assert stat.S_IMODE(os.stat(config_file).st_mode) == 0o600
        page = client.get("/endpoints")
        assert page.status_code == 200
        assert "apif...3456" in page.text
        assert FAKE_TOKEN not in page.text

        synced = client.post("/endpoints/apifox-sync", data={}, follow_redirects=False)
        assert synced.status_code == 303
        assert "synced=" in synced.headers["location"]
        assert "sync_added=3" in synced.headers["location"]
        assert "sync_gaps=3" in synced.headers["location"]
        result_page = client.get(synced.headers["location"])
        assert result_page.status_code == 200
        assert "在线同步成功" in result_page.text
        assert "覆盖率缺口" in result_page.text
        assert "/api/v1/orders" in result_page.text


def test_web_sync_without_config_returns_chinese_error(tmp_path: Path, monkeypatch) -> None:
    client, _cfg = _seed_web_client(tmp_path, monkeypatch)
    with client:
        response = client.post("/endpoints/apifox-sync", data={}, follow_redirects=False)
        assert response.status_code == 400
        assert "尚未配置 Apifox" in response.text
        assert FAKE_TOKEN not in response.text


# ---------------------------------------------------------------------------
# CLI：qaw apifox sync / config-show（总协调人接线前直接测 apifox_app）
# ---------------------------------------------------------------------------


def _seed_cli_data(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    conn = connect(data_dir / "qaw.sqlite")
    try:
        init_db(conn)
        register_project(conn, str(SAMPLE_REPO))
    finally:
        conn.close()
    return data_dir


def test_cli_apifox_sync_json(tmp_path: Path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from qaw.core import apifox_service
    from qaw.interfaces.cli import apifox_cli

    data_dir = _seed_cli_data(tmp_path)
    real_sync = apifox_service.sync_from_apifox
    transport = _transport(_export_document())

    def fake_sync(conn, project_id, **kwargs):
        kwargs["http_client"] = transport
        return real_sync(conn, project_id, **kwargs)

    monkeypatch.setattr(apifox_cli, "sync_from_apifox", fake_sync)
    result = CliRunner().invoke(
        apifox_cli.apifox_app,
        [
            "sync",
            "sample-shop",
            "--apifox-project-id",
            FAKE_APIFOX_PROJECT_ID,
            "--token",
            FAKE_TOKEN,
            "--json",
        ],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["endpoint_count"] == 3
    assert len(payload["added"]) == 3
    assert len(payload["coverage_gaps"]) == 3
    assert FAKE_TOKEN not in result.output


def test_cli_apifox_config_show_masked(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from qaw.interfaces.cli import apifox_cli

    data_dir = _seed_cli_data(tmp_path)
    keys_dir = data_dir / "keys"
    save_apifox_config(
        keys_dir, "sample-shop", project_id_apifox=FAKE_APIFOX_PROJECT_ID, token=FAKE_TOKEN
    )
    result = CliRunner().invoke(
        apifox_cli.apifox_app,
        ["config-show", "sample-shop", "--json"],
        env={"QAW_DATA_DIR": str(data_dir)},
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["token_masked"] == "apif...3456"
    assert FAKE_TOKEN not in result.output


# ---------------------------------------------------------------------------
# MCP：register_apifox_tools 注册 sync_apifox
# ---------------------------------------------------------------------------


def test_mcp_register_apifox_tools_and_sync(tmp_path: Path, monkeypatch) -> None:
    pytest.importorskip("mcp")
    from mcp.server.fastmcp import FastMCP

    from qaw.core import apifox_service
    from qaw.interfaces.mcp import apifox_tools

    data_dir = _seed_cli_data(tmp_path)
    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
    mcp = FastMCP("test-apifox")
    apifox_tools.register_apifox_tools(mcp)
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert {"sync_apifox", "get_apifox_config_status"} <= names

    real_sync = apifox_service.sync_from_apifox
    transport = _transport(_export_document())

    def fake_sync(conn, project_id, **kwargs):
        kwargs["http_client"] = transport
        return real_sync(conn, project_id, **kwargs)

    monkeypatch.setattr(apifox_service, "sync_from_apifox", fake_sync)
    result = apifox_tools.sync_apifox(
        "sample-shop",
        apifox_project_id=FAKE_APIFOX_PROJECT_ID,
        token=FAKE_TOKEN,
    )
    assert result["ok"] is True
    assert result["data"]["endpoint_count"] == 3
    assert len(result["data"]["added"]) == 3
    assert FAKE_TOKEN not in json.dumps(result)

    status = apifox_tools.get_apifox_config_status("sample-shop")
    assert status["ok"] is True
    assert status["data"]["configured"] is False


def test_http_client_ignores_broken_proxy_env(tmp_path: Path, monkeypatch) -> None:
    """环境代理变量含 httpx 无法解析的 NO_PROXY（如 [::1]）时，同步客户端
    仍能构造，失败应为中文 QawError 而非 InvalidURL 导致的 500。"""
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1,[::1]")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    conn, project_id = _connection(tmp_path)
    with pytest.raises(QawError) as excinfo:
        sync_from_apifox(
            conn,
            project_id,
            project_id_apifox=FAKE_APIFOX_PROJECT_ID,
            token=FAKE_TOKEN,
            timeout=5,
        )
    assert "Apifox 同步失败" in str(excinfo.value) or "超时" in str(excinfo.value)
    assert FAKE_TOKEN not in str(excinfo.value)
