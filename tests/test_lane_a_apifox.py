"""泳道 A OpenAPI / Apifox 解析与 Diff 测试。"""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from qaw.core import NOT_FOUND, QawError
from qaw.core.apifox_service import (
    get_coverage_gaps,
    get_endpoint_schema,
    import_openapi_file,
    search_endpoints,
)
from qaw.core.project_service import register_project
from qaw.db import connect, init_db

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLE_REPO = FIXTURES / "sample_repo"
SAMPLE_OPENAPI = FIXTURES / "sample_apifox_openapi.json"


def _connection(tmp_path: Path) -> tuple[sqlite3.Connection, str]:
    conn = connect(tmp_path / "qaw.sqlite")
    init_db(conn)
    project = register_project(conn, str(SAMPLE_REPO))
    return conn, project.id


def _sample_document() -> dict:
    return json.loads(SAMPLE_OPENAPI.read_text(encoding="utf-8"))


def test_import_sample_normalizes_folders_required_fields_and_refs(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        result = import_openapi_file(conn, project_id, str(SAMPLE_OPENAPI), "v1")
        assert result.endpoint_count == 2
        assert set(result.added) == {
            "POST /api/v1/orders",
            "POST /api/v1/wallet/recharge",
        }
        assert result.modified == []
        assert result.removed == []

        endpoints = search_endpoints(conn, project_id)
        by_path = {endpoint.path: endpoint for endpoint in endpoints}
        order = by_path["/api/v1/orders"]
        assert order.folder == "订单模块/下单"
        assert order.required_fields == ["sku_id", "amount"]
        assert order.change_status == "added"
        assert len(search_endpoints(conn, project_id, folder="钱包模块")) == 1
        assert search_endpoints(conn, project_id, q="充值")[0].path.endswith("/recharge")

        detail = get_endpoint_schema(conn, project_id, order.id)
        assert detail.request_schema["body"]["properties"]["sku_id"] == {"type": "string"}
        assert "$ref" not in json.dumps(detail.request_schema)
        assert detail.request_schema["body"]["required"] == ["sku_id", "amount"]

        with pytest.raises(QawError) as exc_info:
            get_endpoint_schema(conn, project_id, "missing-endpoint")
        assert exc_info.value.code == NOT_FOUND
    finally:
        conn.close()


def test_two_version_diff_detects_added_modified_and_removed(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    try:
        import_openapi_file(conn, project_id, str(SAMPLE_OPENAPI), "v1")
        document = _sample_document()
        order_schema = document["paths"]["/api/v1/orders"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"]
        document["components"]["schemas"]["CreateOrderReq"]["properties"]["amount"] = {
            "type": "integer",
        }
        document["components"]["schemas"]["CreateOrderReq"]["required"].append("remark")
        order_schema["$ref"] = "#/components/schemas/CreateOrderReq"
        document["paths"]["/api/v1/wallet/recharge"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"]["properties"]["channel"]["enum"] = ["vx"]
        document["paths"]["/api/v1/orders/{orderId}"] = {
            "get": {
                "summary": "查询订单详情",
                "tags": ["order"],
                "parameters": [
                    {
                        "name": "orderId",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string"},
                    }
                ],
                "responses": {"200": {"description": "OK"}},
            }
        }
        v2_path = tmp_path / "openapi-v2.json"
        v2_path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")

        v2 = import_openapi_file(conn, project_id, str(v2_path), "v2")
        assert v2.added == ["GET /api/v1/orders/{orderId}"]
        assert set(v2.modified) == {
            "POST /api/v1/orders",
            "POST /api/v1/wallet/recharge",
        }
        assert v2.removed == []
        modified_order = next(
            endpoint
            for endpoint in search_endpoints(conn, project_id)
            if endpoint.path == "/api/v1/orders"
        )
        assert modified_order.required_fields == ["sku_id", "amount", "remark"]
        modified = search_endpoints(conn, project_id, change_status="modified")
        assert [endpoint.path for endpoint in modified] == [
            "/api/v1/orders",
            "/api/v1/wallet/recharge",
        ]

        v3_document = copy.deepcopy(document)
        del v3_document["paths"]["/api/v1/wallet/recharge"]
        v3_path = tmp_path / "openapi-v3.yaml"
        v3_path.write_text(
            yaml.safe_dump(v3_document, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        v3 = import_openapi_file(conn, project_id, str(v3_path), "v3")
        assert v3.added == []
        assert v3.modified == []
        assert v3.removed == ["POST /api/v1/wallet/recharge"]
    finally:
        conn.close()


def test_nested_refs_allof_and_array_required_fields(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    document = """
openapi: 3.1.0
info:
  title: Nested API
  version: 1.0.0
paths:
  /api/v1/orders/{orderId}:
    post:
      summary: 提交嵌套订单
      tags: [order]
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
        - name: expand
          in: query
          required: false
          schema: {type: string}
        - name: locale
          in: query
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              allOf:
                - $ref: '#/components/schemas/BaseReq'
                - type: object
                  required: [items]
                  properties:
                    items:
                      type: array
                      items:
                        $ref: '#/components/schemas/ItemReq'
      responses:
        '200':
          description: OK
components:
  schemas:
    BaseReq:
      type: object
      required: [amount, page]
      properties:
        amount: {type: number}
        page:
          type: integer
          enum: [1, 2]
    ItemReq:
      type: object
      required: [skuId]
      properties:
        skuId: {type: string}
"""
    path = tmp_path / "nested.yaml"
    path.write_text(document.strip(), encoding="utf-8")
    try:
        result = import_openapi_file(conn, project_id, str(path), "nested")
        assert result.endpoint_count == 1
        endpoint = search_endpoints(conn, project_id)[0]
        assert endpoint.required_fields == [
            "locale",
            "orderId",
            "amount",
            "page",
            "items",
            "items[].skuId",
        ]
        detail = get_endpoint_schema(conn, project_id, endpoint.id)
        body = detail.request_schema["body"]
        assert body["type"] == "object"
        assert set(body["properties"]) == {"amount", "page", "items"}
        assert body["properties"]["items"]["items"]["properties"]["skuId"] == {"type": "string"}
        assert detail.request_schema["query"]["required"] == ["locale"]
        assert "$ref" not in json.dumps(detail.request_schema)
    finally:
        conn.close()


def test_swagger_20_basic_structure_and_coverage_gaps(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)
    swagger = """
swagger: '2.0'
info:
  title: Legacy Shop
  version: 1.0.0
basePath: /api
paths:
  /v1/orders:
    post:
      summary: 创建旧版订单
      tags: [order]
      parameters:
        - name: body
          in: body
          required: true
          schema:
            $ref: '#/definitions/CreateReq'
      responses:
        '200':
          description: OK
          schema:
            $ref: '#/definitions/Response'
definitions:
  CreateReq:
    type: object
    required: [skuId, quantity]
    properties:
      skuId: {type: string}
      quantity: {type: integer}
  Response:
    type: object
    properties:
      orderId: {type: string}
"""
    path = tmp_path / "swagger.yaml"
    path.write_text(swagger.strip(), encoding="utf-8")
    try:
        result = import_openapi_file(conn, project_id, str(path), "swagger")
        assert result.added == ["POST /api/v1/orders"]
        endpoint = search_endpoints(conn, project_id)[0]
        assert endpoint.path == "/api/v1/orders"
        assert endpoint.required_fields == ["skuId", "quantity"]
        assert endpoint.folder == "order"
        detail = get_endpoint_schema(conn, project_id, endpoint.id)
        assert detail.response_schema["responses"]["200"]["schema"]["properties"]["orderId"] == {
            "type": "string"
        }

        conn.execute(
            """
            INSERT INTO case_items (
                id, project_id, nodeid, file_path, line_no, module_path, title,
                linked_endpoints, file_sha256, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"{project_id}::tests/test_order.py::test_order",
                project_id,
                "tests/test_order.py::test_order",
                "tests/test_order.py",
                1,
                "tests",
                "旧版订单用例",
                '["/api/v1/orders"]',
                "a" * 64,
                "2026-12-06T00:00:00+00:00",
            ),
        )
        assert get_coverage_gaps(conn, project_id) == []
        import_openapi_file(conn, project_id, str(path), "swagger-v2")
        assert get_coverage_gaps(conn, project_id) == []

        conn.execute("UPDATE case_items SET linked_endpoints = '[]'")
        gaps = get_coverage_gaps(conn, project_id)
        assert len(gaps) == 1
        assert gaps[0].path == "/api/v1/orders"
        assert gaps[0].linked_case_count == 0

        with pytest.raises(QawError) as exc_info:
            get_coverage_gaps(conn, project_id, "missing-snapshot")
        assert exc_info.value.code == NOT_FOUND
    finally:
        conn.close()


def test_optional_field_addition_keeps_endpoint_unchanged(tmp_path: Path) -> None:
    conn, project_id = _connection(tmp_path)

    def document(properties: dict, required: list[str]) -> dict:
        return {
            "openapi": "3.0.3",
            "info": {"title": "Optional Diff", "version": "1.0.0"},
            "paths": {
                "/api/v1/items": {
                    "post": {
                        "summary": "创建条目",
                        "requestBody": {
                            "required": True,
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "required": required,
                                        "properties": properties,
                                    }
                                }
                            },
                        },
                        "responses": {"200": {"description": "OK"}},
                    }
                }
            },
        }

    try:
        v1 = document({"sku": {"type": "string"}}, ["sku"])
        v1_path = tmp_path / "optional-v1.json"
        v1_path.write_text(json.dumps(v1), encoding="utf-8")
        import_openapi_file(conn, project_id, str(v1_path), "v1")

        v2 = document(
            {
                "sku": {"type": "string"},
                "remark": {"type": "string"},
            },
            ["sku"],
        )
        v2_path = tmp_path / "optional-v2.json"
        v2_path.write_text(json.dumps(v2), encoding="utf-8")
        v2_result = import_openapi_file(conn, project_id, str(v2_path), "v2")
        assert v2_result.modified == []
        assert search_endpoints(conn, project_id)[0].change_status == "unchanged"

        v3 = document(
            {
                "sku": {"type": "string"},
                "remark": {"type": "string", "enum": ["a", "b"]},
            },
            ["sku"],
        )
        v3_path = tmp_path / "optional-v3.json"
        v3_path.write_text(json.dumps(v3), encoding="utf-8")
        v3_result = import_openapi_file(conn, project_id, str(v3_path), "v3")
        assert v3_result.modified == ["POST /api/v1/items"]
    finally:
        conn.close()
