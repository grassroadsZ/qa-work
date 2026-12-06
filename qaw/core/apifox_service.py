"""Apifox / OpenAPI 接口解析、版本 Diff 与覆盖率服务。

在线同步（Phase 2B）接口依据——任务初稿写的是 GET，但以 Apifox 官方
OpenAPI 文档为准后纠正为 POST：

- 官方文档：https://apifox-openapi.apifox.cn/（Apifox OpenAPI 参考，
  dltHub 亦引其为权威来源；基础地址 https://api.apifox.com）。
- 导出接口：POST /v1/projects/{projectId}/export-openapi，
  请求头 Authorization: Bearer <Access Token> 与
  X-Apifox-Api-Version: 2024-03-28，请求体为
  {"scope": {"type": "ALL"}, "oasVersion": "3.0",
   "exportFormat": "JSON",
   "options": {"includeApifoxExtensionProperties": true,
               "addFoldersToTags": false}}。
  多个独立实现（Apifox MCP Server、apifox-mcp-server、ApidogFetcher）
  均使用同一 POST 路径/请求头/请求体结构；GET 无请求体，无法表达
  scope/oasVersion/exportFormat，故不采用。
- 本模块只做只读拉取（export-openapi），不做任何写回 Apifox 的操作；
  Token 只读权限假设，由调用方保证。
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import yaml
from pydantic import BaseModel, Field

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import get_project
from qaw.core.redact import redact_text
from qaw.models import CoverageGap, EndpointDetail, EndpointSummary, SnapshotDiffOut

logger = logging.getLogger(__name__)

APIFOX_DEFAULT_BASE_URL = "https://api.apifox.com"
APIFOX_API_VERSION = "2024-03-28"
APIFOX_EXPORT_PATH_TEMPLATE = "/v1/projects/{project_id}/export-openapi"

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")

_HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "trace"})


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _json_load(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def _load_document(path: Path) -> tuple[dict[str, Any], bytes]:
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"OpenAPI 文件读取失败: {path}",
            {"error": str(exc)},
        ) from exc
    try:
        text = raw_bytes.decode("utf-8")
        suffix = path.suffix.lower()
        if suffix in {".yaml", ".yml"}:
            loaded = yaml.safe_load(text)
        else:
            loaded = json.loads(text)
    except (UnicodeDecodeError, yaml.YAMLError, json.JSONDecodeError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"OpenAPI 文件解析失败: {path}",
            {"error": str(exc)},
        ) from exc
    if not isinstance(loaded, dict):
        raise QawError(VALIDATION_ERROR, f"OpenAPI 根节点必须为对象: {path}")
    return loaded, raw_bytes


def _lookup_ref(document: dict[str, Any], ref: str) -> Any:
    if not ref.startswith("#/"):
        raise QawError(
            VALIDATION_ERROR,
            f"不支持外部 $ref: {ref}",
        )
    current: Any = document
    for raw_part in ref[2:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            raise QawError(
                VALIDATION_ERROR,
                f"$ref 无法解析: {ref}",
                {"ref": ref},
            )
    return current


def _merge_dicts(target: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    merged = dict(target)
    for key, value in source.items():
        if (
            key in {"properties", "$defs", "definitions"}
            and isinstance(merged.get(key), dict)
            and isinstance(value, dict)
        ):
            merged[key] = {**merged[key], **value}
        elif key == "required" and isinstance(merged.get(key), list) and isinstance(value, list):
            merged[key] = list(dict.fromkeys([*merged[key], *value]))
        else:
            merged[key] = value
    return merged


def _resolve(value: Any, document: dict[str, Any], seen: frozenset[str] = frozenset()) -> Any:
    if isinstance(value, list):
        return [_resolve(item, document, seen) for item in value]
    if not isinstance(value, dict):
        return value
    resolved: dict[str, Any] = {}
    ref = value.get("$ref")
    if isinstance(ref, str):
        if ref in seen:
            return {"$ref": ref}
        target = _resolve(_lookup_ref(document, ref), document, seen | {ref})
        if isinstance(target, dict):
            resolved = _merge_dicts(resolved, target)
    all_of = value.get("allOf")
    if isinstance(all_of, list):
        for item in all_of:
            part = _resolve(item, document, seen)
            if isinstance(part, dict):
                resolved = _merge_dicts(resolved, part)
    for key, item in value.items():
        if key in {"$ref", "allOf"}:
            continue
        resolved[key] = _resolve(item, document, seen)
    return resolved


def _type_signature(schema: Any) -> str:
    if not isinstance(schema, dict):
        return "{}"
    schema_type = schema.get("type")
    if schema_type is None and isinstance(schema.get("properties"), dict):
        schema_type = "object"
    if schema_type is None and "items" in schema:
        schema_type = "array"
    enum = schema.get("enum")
    payload = {
        "type": schema_type,
        "enum": sorted(enum, key=str) if isinstance(enum, list) else None,
    }
    if isinstance(schema.get("items"), dict):
        payload["items"] = _json_load(_type_signature(schema["items"]), {})
    return _json_dumps(payload)


def _field_entries(schema: Any, prefix: str = "") -> dict[str, str]:
    if not isinstance(schema, dict):
        return {}
    items = schema.get("items")
    if isinstance(items, dict):
        return _field_entries(items, f"{prefix}[]")
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return {}
    entries: dict[str, str] = {}
    for name, child in properties.items():
        field = f"{prefix}.{name}" if prefix else str(name)
        entries[field] = _type_signature(child)
        entries.update(_field_entries(child, field))
    return entries


def _required_paths(schema: Any, prefix: str = "") -> list[str]:
    if not isinstance(schema, dict):
        return []
    required = schema.get("required")
    properties = schema.get("properties")
    if not isinstance(required, list) or not isinstance(properties, dict):
        return []
    paths: list[str] = []
    for raw_name in required:
        name = str(raw_name)
        field = f"{prefix}{name}"
        paths.append(field)
        child = properties.get(name)
        if isinstance(child, dict):
            if isinstance(child.get("items"), dict):
                paths.extend(_required_paths(child["items"], f"{field}[]."))
            elif isinstance(child.get("properties"), dict):
                paths.extend(_required_paths(child, f"{field}."))
    return paths


def _parameters(path_item: dict[str, Any], operation: dict[str, Any]) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for source in (path_item.get("parameters"), operation.get("parameters")):
        if not isinstance(source, list):
            continue
        for item in source:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", ""))
            location = str(item.get("in", ""))
            if name and location:
                merged[(location, name)] = item
    return list(merged.values())


def _parameter_schema(parameter: dict[str, Any]) -> dict[str, Any]:
    schema = parameter.get("schema")
    if isinstance(schema, dict):
        return schema
    ignored = {"name", "in", "required", "description"}
    return {key: value for key, value in parameter.items() if key not in ignored}


def _parameter_object_schema(parameters: list[dict[str, Any]], location: str) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    for parameter in parameters:
        if str(parameter.get("in")) != location:
            continue
        name = str(parameter.get("name", ""))
        if not name:
            continue
        definition = dict(_parameter_schema(parameter))
        description = parameter.get("description")
        if description and "description" not in definition:
            definition["description"] = description
        properties[name] = definition
        if parameter.get("required") is True:
            required.append(name)
    return {"type": "object", "properties": properties, "required": required}


def _request_body(
    operation: dict[str, Any],
    parameters: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    request_body = operation.get("requestBody")
    if isinstance(request_body, dict):
        content = request_body.get("content")
        if isinstance(content, dict) and content:
            content_type = "application/json" if "application/json" in content else next(iter(content))
            media = content.get(content_type)
            if isinstance(media, dict) and isinstance(media.get("schema"), dict):
                return media["schema"], str(content_type)
    for parameter in parameters:
        if str(parameter.get("in")) != "body":
            continue
        schema = parameter.get("schema")
        if isinstance(schema, dict):
            content_type = parameter.get("x-qaw-content-type", "application/json")
            return schema, str(content_type)
    return {}, ""


def _response_schema(operation: dict[str, Any]) -> dict[str, Any]:
    responses = operation.get("responses")
    if not isinstance(responses, dict):
        return {"responses": {}}
    normalized: dict[str, Any] = {}
    for status, raw_response in responses.items():
        if not isinstance(raw_response, dict):
            continue
        schema: dict[str, Any] | None = None
        content_type = ""
        content = raw_response.get("content")
        if isinstance(content, dict) and content:
            content_type = "application/json" if "application/json" in content else next(iter(content))
            media = content.get(content_type)
            if isinstance(media, dict) and isinstance(media.get("schema"), dict):
                schema = media["schema"]
        if schema is None and isinstance(raw_response.get("schema"), dict):
            schema = raw_response["schema"]
        normalized[str(status)] = {
            "description": str(raw_response.get("description", "")),
            "content_type": str(content_type),
            "schema": schema or {},
        }
    return {"responses": normalized}


def _endpoint_payload(
    document: dict[str, Any],
    method: str,
    path: str,
    path_item: dict[str, Any],
    operation: dict[str, Any],
) -> dict[str, Any]:
    parameters = [_resolve(parameter, document) for parameter in _parameters(path_item, operation)]
    query_schema = _resolve(_parameter_object_schema(parameters, "query"), document)
    path_schema = _resolve(_parameter_object_schema(parameters, "path"), document)
    body_raw, content_type = _request_body(operation, parameters)
    body_schema = _resolve(body_raw, document)
    tags = operation.get("tags") if isinstance(operation.get("tags"), list) else []
    folder = operation.get("x-apifox-folder")
    if folder is None:
        folder = tags[0] if tags else ""
    required_fields: list[str] = []
    required_fields.extend(query_schema.get("required", []))
    required_fields.extend(path_schema.get("required", []))
    required_fields.extend(_required_paths(body_schema))
    normalized_parameters = [
        {
            "name": str(parameter.get("name", "")),
            "in": str(parameter.get("in", "")),
            "required": parameter.get("required") is True,
            "schema": _resolve(_parameter_schema(parameter), document),
        }
        for parameter in parameters
        if parameter.get("name") and parameter.get("in") in {"query", "path", "header", "cookie"}
    ]
    request_schema = {
        "query": query_schema,
        "path": path_schema,
        "body": body_schema if isinstance(body_schema, dict) else {},
        "content_type": content_type,
        "parameters": normalized_parameters,
    }
    return {
        "method": method.upper(),
        "path": path,
        "folder": str(folder or ""),
        "summary": str(operation.get("summary") or operation.get("description") or ""),
        "request_schema": request_schema,
        "response_schema": _response_schema(operation),
        "required_fields": list(dict.fromkeys(str(field) for field in required_fields)),
        "tags": [str(tag) for tag in tags],
    }


def _extract_endpoints(
    document: dict[str, Any],
) -> list[dict[str, Any]]:
    paths = document.get("paths")
    if not isinstance(paths, dict):
        raise QawError(VALIDATION_ERROR, "OpenAPI 文档缺少 paths 对象")
    is_swagger_two = str(document.get("swagger", "")) == "2.0"
    base_path = str(document.get("basePath", "")).rstrip("/") if is_swagger_two else ""
    endpoints: list[dict[str, Any]] = []
    for raw_path, raw_item in paths.items():
        if not isinstance(raw_item, dict):
            continue
        path = str(raw_path)
        if base_path and not path.startswith(base_path):
            path = f"{base_path}/{path.lstrip('/')}"
        path_item = _resolve(raw_item, document)
        if not isinstance(path_item, dict):
            continue
        for method in sorted(_HTTP_METHODS):
            operation = path_item.get(method)
            if not isinstance(operation, dict):
                continue
            endpoints.append(_endpoint_payload(document, method, path, path_item, operation))
    return sorted(endpoints, key=lambda item: (item["path"], item["method"]))


def _endpoint_contract(
    endpoint: dict[str, Any],
) -> tuple[set[str], dict[str, str]]:
    request_schema = endpoint.get("request_schema", {})
    fields: dict[str, str] = {}
    for section in ("query", "path", "body"):
        schema = request_schema.get(section, {})
        for field, signature in _field_entries(schema).items():
            fields[f"{section}.{field}"] = signature
    required = {str(field) for field in endpoint.get("required_fields", [])}
    return required, fields


def _contract_modified(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    previous_required, previous_fields = _endpoint_contract(previous)
    current_required, current_fields = _endpoint_contract(current)
    if previous_required != current_required:
        return True
    for field in previous_fields.keys() & current_fields.keys():
        if previous_fields[field] != current_fields[field]:
            return True
    return False


def _latest_snapshot(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT * FROM api_snapshots
        WHERE project_id = ?
        ORDER BY created_at DESC, rowid DESC
        LIMIT 1
        """,
        (project_id,),
    ).fetchone()


def _summary_from_row(row: sqlite3.Row) -> EndpointSummary:
    return EndpointSummary(
        id=row["id"],
        project_id=row["project_id"],
        snapshot_id=row["snapshot_id"],
        method=row["method"],
        path=row["path"],
        folder=row["folder"],
        summary=row["summary"],
        required_fields=_json_load(row["required_fields"], []),
        tags=_json_load(row["tags_json"], []),
        change_status=row["change_status"],
    )


def _import_document(
    conn: sqlite3.Connection,
    project_id: str,
    document: dict[str, Any],
    raw_bytes: bytes,
    version_label: str,
    *,
    source_type: str | None = None,
) -> SnapshotDiffOut:
    """把已解析的 OpenAPI 文档按快照增量 Diff 落库（复用点：在线同步与文件导入共用）。

    只新增一个快照行与该快照下的接口行，旧快照与旧接口行全部保留；
    本函数内无任何 DELETE / TRUNCATE / 清空重插。变更分类只用
    _contract_modified 与上一快照逐项对比（added/modified/removed）。
    """
    get_project(conn, project_id)
    if not version_label.strip():
        raise QawError(VALIDATION_ERROR, "版本标签不能为空", {"field": "version_label"})
    endpoints = _extract_endpoints(document)
    previous_snapshot = _latest_snapshot(conn, project_id)
    previous_by_key: dict[tuple[str, str], sqlite3.Row] = {}
    if previous_snapshot is not None:
        previous_by_key = {
            (row["method"], row["path"]): row
            for row in conn.execute(
                "SELECT * FROM endpoints WHERE snapshot_id = ?",
                (previous_snapshot["id"],),
            ).fetchall()
        }

    added: list[str] = []
    modified: list[str] = []
    unchanged = 0
    current_keys: set[tuple[str, str]] = set()
    for endpoint in endpoints:
        key = (endpoint["method"], endpoint["path"])
        current_keys.add(key)
        previous = previous_by_key.get(key)
        if previous is None:
            endpoint["change_status"] = "added"
            added.append(f"{key[0]} {key[1]}")
            continue
        previous_payload = {
            "required_fields": _json_load(previous["required_fields"], []),
            "request_schema": _json_load(previous["request_schema"], {}),
        }
        if _contract_modified(previous_payload, endpoint):
            endpoint["change_status"] = "modified"
            modified.append(f"{key[0]} {key[1]}")
        else:
            endpoint["change_status"] = "unchanged"
            unchanged += 1
    removed = [
        f"{method} {path_value}"
        for method, path_value in sorted(set(previous_by_key) - current_keys)
    ]

    snapshot_id = f"snap-{uuid.uuid4().hex}"
    created_at = _now()
    diff_summary = {
        "added": added,
        "modified": modified,
        "removed": removed,
        "unchanged": unchanged,
    }
    if source_type is None:
        source_type = (
            "apifox_file"
            if "x-apifox" in raw_bytes.decode("utf-8", errors="ignore")
            else "openapi_file"
        )
    with conn:
        conn.execute(
            """
            INSERT INTO api_snapshots (
                id, project_id, source_type, version_label, raw_sha256,
                endpoint_count, diff_summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot_id,
                project_id,
                source_type,
                version_label.strip(),
                hashlib.sha256(raw_bytes).hexdigest(),
                len(endpoints),
                _json_dumps(diff_summary),
                created_at,
            ),
        )
        for endpoint in endpoints:
            endpoint_id = f"{snapshot_id}:{endpoint['method']}:{endpoint['path']}"
            conn.execute(
                """
                INSERT INTO endpoints (
                    id, project_id, snapshot_id, method, path, folder, summary,
                    request_schema, response_schema, required_fields, tags_json, change_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    endpoint_id,
                    project_id,
                    snapshot_id,
                    endpoint["method"],
                    endpoint["path"],
                    endpoint["folder"],
                    endpoint["summary"],
                    _json_dumps(endpoint["request_schema"]),
                    _json_dumps(endpoint["response_schema"]),
                    _json_dumps(endpoint["required_fields"]),
                    _json_dumps(endpoint["tags"]),
                    endpoint["change_status"],
                ),
            )
    return SnapshotDiffOut(
        snapshot_id=snapshot_id,
        project_id=project_id,
        version_label=version_label.strip(),
        endpoint_count=len(endpoints),
        added=added,
        modified=modified,
        removed=removed,
    )


def import_openapi_file(
    conn: sqlite3.Connection,
    project_id: str,
    file_path: str,
    version_label: str,
) -> SnapshotDiffOut:
    """导入 OpenAPI/Apifox JSON 或 YAML，展开必填字段并与上一快照计算 Diff。"""
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise QawError(VALIDATION_ERROR, f"OpenAPI 文件不存在: {path}")
    document, raw_bytes = _load_document(path)
    return _import_document(conn, project_id, document, raw_bytes, version_label)


# ---------------------------------------------------------------------------
# Apifox 在线同步配置（Phase 2B）：Token 只存 instance/keys/，库里只存掩码
# ---------------------------------------------------------------------------


def mask_apifox_token(token: str) -> str:
    """Token 掩码预览（如 test...3456），绝不返回明文 Token 本身。"""
    if not token:
        return ""
    if len(token) <= 8:
        return "****"
    return f"{token[:4]}...{token[-4:]}"


class ApifoxConfigOut(BaseModel):
    """Apifox 配置的对外视图：只含掩码，永不含 Token 明文。"""

    project_id: str
    apifox_project_id: str
    base_url: str = APIFOX_DEFAULT_BASE_URL
    token_masked: str = ""
    has_token: bool = False


class ApifoxSyncResult(BaseModel):
    """在线同步结果摘要：快照 Diff + 本次覆盖率缺口联动结果。"""

    snapshot_id: str
    project_id: str
    apifox_project_id: str
    version_label: str
    source_type: str = "apifox_url"
    endpoint_count: int = 0
    added: list[str] = Field(default_factory=list)
    modified: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    coverage_gaps: list[CoverageGap] = Field(default_factory=list)

    @property
    def added_count(self) -> int:
        return len(self.added)

    @property
    def modified_count(self) -> int:
        return len(self.modified)

    @property
    def removed_count(self) -> int:
        return len(self.removed)

    @property
    def coverage_gap_count(self) -> int:
        return len(self.coverage_gaps)


def _apifox_config_path(keys_dir: Path | str, project_id: str) -> Path:
    if not _PROJECT_ID_RE.match(project_id or ""):
        raise QawError(VALIDATION_ERROR, f"项目 ID 非法: {project_id}")
    return Path(keys_dir) / f"apifox-{project_id}.json"


def save_apifox_config(
    keys_dir: Path | str,
    project_id: str,
    *,
    project_id_apifox: str,
    token: str | None = None,
    base_url: str = APIFOX_DEFAULT_BASE_URL,
) -> ApifoxConfigOut:
    """保存 Apifox 项目 ID + 只读 Access Token 到 instance/keys/ 下文件（0600）。

    Token 不写入数据库、不写入日志；返回的视图只含掩码。
    token 为空时复用已保存的 Token（用于只改项目 ID 的场景）；
    从未保存过 Token 时空 token 仍报中文错。
    """
    apifox_project_id = (project_id_apifox or "").strip()
    if not apifox_project_id:
        raise QawError(VALIDATION_ERROR, "Apifox 项目 ID 不能为空", {"field": "project_id_apifox"})
    resolved_token = (token or "").strip()
    if not resolved_token:
        existing = get_apifox_config(keys_dir, project_id)
        if existing is not None and existing.has_token:
            _saved_id, saved_token, _saved_base = _load_apifox_credentials(keys_dir, project_id)
            resolved_token = saved_token
    if not resolved_token:
        raise QawError(VALIDATION_ERROR, "Apifox Access Token 不能为空", {"field": "token"})
    base = (base_url or APIFOX_DEFAULT_BASE_URL).strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise QawError(VALIDATION_ERROR, "Apifox 服务地址必须是 http(s) URL", {"field": "base_url"})
    keys_path = Path(keys_dir)
    keys_path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(keys_path, 0o700)
    except OSError:
        pass
    target = _apifox_config_path(keys_path, project_id)
    payload = {
        "project_id_apifox": apifox_project_id,
        "access_token": resolved_token,
        "base_url": base,
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, raw)
    finally:
        os.close(fd)
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
    logger.info("Apifox 配置已保存: project_id=%s apifox_project_id=%s", project_id, apifox_project_id)
    return ApifoxConfigOut(
        project_id=project_id,
        apifox_project_id=apifox_project_id,
        base_url=base,
        token_masked=mask_apifox_token(resolved_token),
        has_token=True,
    )


def get_apifox_config(keys_dir: Path | str, project_id: str) -> ApifoxConfigOut | None:
    """读取 Apifox 配置的掩码视图；未配置返回 None，文件损坏报中文错。"""
    target = _apifox_config_path(keys_dir, project_id)
    if not target.is_file():
        return None
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 配置文件损坏，请重新保存 Apifox 配置",
            {"error": redact_text(str(exc))},
        ) from exc
    if not isinstance(payload, dict) or not payload.get("project_id_apifox"):
        raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
    token = str(payload.get("access_token") or "")
    return ApifoxConfigOut(
        project_id=project_id,
        apifox_project_id=str(payload["project_id_apifox"]),
        base_url=str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL),
        token_masked=mask_apifox_token(token),
        has_token=bool(token),
    )


def _load_apifox_credentials(
    keys_dir: Path | str, project_id: str
) -> tuple[str, str, str]:
    """从 instance/keys/ 文件读回 (Apifox 项目 ID, Token 明文, base_url)，仅供同步内部使用。"""
    target = _apifox_config_path(keys_dir, project_id)
    if not target.is_file():
        raise QawError(
            VALIDATION_ERROR,
            "尚未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token",
        )
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 配置文件损坏，请重新保存 Apifox 配置",
            {"error": redact_text(str(exc))},
        ) from exc
    if not isinstance(payload, dict):
        raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
    apifox_project_id = str(payload.get("project_id_apifox") or "").strip()
    token = str(payload.get("access_token") or "").strip()
    if not apifox_project_id or not token:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 配置不完整，请重新保存 Apifox 项目 ID 与 Access Token",
        )
    return apifox_project_id, token, str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL)


def _resolve_http_client(
    http_client: httpx.Client | httpx.BaseTransport | None,
    timeout: float,
) -> tuple[httpx.Client, bool]:
    """解析调用方传入的 HTTP 客户端；返回 (client, 是否由本函数创建并负责关闭)。"""
    # trust_env=False：不读取环境代理变量。某些沙箱/企业环境的 NO_PROXY
    # 含 httpx 无法解析的写法（如 [::1]），默认 Client 构造即抛 InvalidURL，
    # 会导致同步直接 500；直连 Apifox 不需要走环境代理。
    if http_client is None:
        return httpx.Client(timeout=timeout, trust_env=False), True
    if isinstance(http_client, httpx.Client):
        return http_client, False
    if isinstance(http_client, httpx.BaseTransport):
        return httpx.Client(transport=http_client, timeout=timeout, trust_env=False), True
    raise QawError(VALIDATION_ERROR, "http_client 必须是 httpx.Client 或 httpx.MockTransport")


def _fetch_openapi_document(
    project_id_apifox: str,
    token: str,
    *,
    base_url: str,
    timeout: float,
    http_client: httpx.Client | httpx.BaseTransport | None,
) -> dict[str, Any]:
    """POST Apifox 导出接口拉取 OpenAPI JSON；失败一律返回中文 QawError（不含 Token）。"""
    url = f"{base_url.rstrip('/')}{APIFOX_EXPORT_PATH_TEMPLATE.format(project_id=project_id_apifox)}"
    payload = {
        "scope": {"type": "ALL"},
        "oasVersion": "3.0",
        "exportFormat": "JSON",
        "options": {
            "includeApifoxExtensionProperties": True,
            "addFoldersToTags": False,
        },
    }
    headers = {
        "Authorization": "Bearer <redacted>",
        "X-Apifox-Api-Version": APIFOX_API_VERSION,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    # 真实请求头只在发请求的一刻组装，不进入任何日志/错误详情。
    request_headers = {**headers, "Authorization": f"Bearer {token}"}
    client, owned = _resolve_http_client(http_client, timeout)
    try:
        try:
            response = client.post(url, json=payload, headers=request_headers, timeout=timeout)
        except httpx.TimeoutException as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"Apifox 同步超时（{timeout:g} 秒），请检查网络后重试",
                {"error": redact_text(str(exc))},
            ) from exc
        except httpx.HTTPError as exc:
            raise QawError(
                VALIDATION_ERROR,
                "Apifox 同步失败：网络错误，请检查网络或 Apifox 服务地址后重试",
                {"error": redact_text(str(exc))},
            ) from exc
    finally:
        if owned:
            client.close()
    if response.status_code == 401:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 同步失败：未授权（401），请检查 Access Token 是否有效、是否具有该项目的只读权限",
            {"status_code": 401},
        )
    if response.status_code == 403:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 同步失败：权限不足（403），该 Token 无权访问此项目",
            {"status_code": 403},
        )
    if response.status_code == 404:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 同步失败：项目不存在（404），请检查 Apifox 项目 ID",
            {"status_code": 404},
        )
    if response.status_code == 429:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 同步失败：请求过于频繁（429），请稍后重试",
            {"status_code": 429},
        )
    if response.status_code != 200:
        raise QawError(
            VALIDATION_ERROR,
            f"Apifox 同步失败：HTTP {response.status_code}，请稍后重试",
            {"status_code": response.status_code},
        )
    try:
        document = response.json()
    except ValueError as exc:
        raise QawError(
            VALIDATION_ERROR,
            "Apifox 同步失败：返回的 OpenAPI 文档不是有效的 JSON",
        ) from exc
    if not isinstance(document, dict):
        raise QawError(VALIDATION_ERROR, "Apifox 同步失败：返回的 OpenAPI 文档无效，根节点必须为对象")
    if not isinstance(document.get("paths"), dict):
        raise QawError(VALIDATION_ERROR, "Apifox 同步失败：返回的 OpenAPI 文档无效，缺少 paths 对象")
    return document


def sync_from_apifox(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    project_id_apifox: str | None = None,
    token: str | None = None,
    base_url: str = APIFOX_DEFAULT_BASE_URL,
    timeout: float = 30,
    http_client: httpx.Client | httpx.BaseTransport | None = None,
    keys_dir: Path | str | None = None,
    version_label: str | None = None,
) -> ApifoxSyncResult:
    """从 Apifox 在线拉取 OpenAPI JSON 并增量同步（只读，不写回 Apifox）。

    未传 project_id_apifox/token 时从 keys_dir 下的已保存配置读取；
    拿到文档后复用 _import_document（与文件导入同一 Diff 流程：
    _contract_modified + 上一快照比较，只新增/更新变化的端点），
    再用 get_coverage_gaps 计算本次同步的覆盖率缺口。
    """
    resolved_apifox_id = (project_id_apifox or "").strip()
    resolved_token = (token or "").strip()
    resolved_base_url = (base_url or APIFOX_DEFAULT_BASE_URL).strip().rstrip("/")
    if (not resolved_apifox_id or not resolved_token) and keys_dir is not None:
        saved_id, saved_token, saved_base_url = _load_apifox_credentials(keys_dir, project_id)
        resolved_apifox_id = resolved_apifox_id or saved_id
        resolved_token = resolved_token or saved_token
        if base_url == APIFOX_DEFAULT_BASE_URL and saved_base_url:
            resolved_base_url = saved_base_url.rstrip("/")
    if not resolved_apifox_id:
        raise QawError(
            VALIDATION_ERROR,
            "尚未配置 Apifox 项目 ID，请先保存 Apifox 配置",
            {"field": "project_id_apifox"},
        )
    if not resolved_token:
        raise QawError(
            VALIDATION_ERROR,
            "尚未配置 Apifox Access Token，请先保存 Apifox 配置",
            {"field": "token"},
        )
    label = (version_label or "").strip() or datetime.now(UTC).strftime("apifox-%Y%m%d-%H%M%S")
    document = _fetch_openapi_document(
        resolved_apifox_id,
        resolved_token,
        base_url=resolved_base_url,
        timeout=timeout,
        http_client=http_client,
    )
    raw_bytes = _json_dumps(document).encode("utf-8")
    diff = _import_document(
        conn,
        project_id,
        document,
        raw_bytes,
        label,
        source_type="apifox_url",
    )
    gaps = get_coverage_gaps(conn, project_id, diff.snapshot_id)
    logger.info(
        "Apifox 同步完成: project_id=%s apifox_project_id=%s snapshot_id=%s "
        "added=%d modified=%d removed=%d gaps=%d",
        project_id,
        redact_text(resolved_apifox_id),
        diff.snapshot_id,
        len(diff.added),
        len(diff.modified),
        len(diff.removed),
        len(gaps),
    )
    return ApifoxSyncResult(
        snapshot_id=diff.snapshot_id,
        project_id=project_id,
        apifox_project_id=resolved_apifox_id,
        version_label=diff.version_label,
        source_type="apifox_url",
        endpoint_count=diff.endpoint_count,
        added=diff.added,
        modified=diff.modified,
        removed=diff.removed,
        coverage_gaps=gaps,
    )


def search_endpoints(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    q: str = "",
    folder: str = "",
    change_status: str = "",
) -> list[EndpointSummary]:
    """按关键词、目录或变更状态检索最新快照下的接口列表。"""
    get_project(conn, project_id)
    snapshot = _latest_snapshot(conn, project_id)
    if snapshot is None:
        return []
    clauses = ["project_id = ?", "snapshot_id = ?"]
    values: list[Any] = [project_id, snapshot["id"]]
    if q.strip():
        pattern = f"%{q.strip()}%"
        clauses.append("(path LIKE ? OR summary LIKE ? OR folder LIKE ? OR method LIKE ?)")
        values.extend([pattern] * 4)
    if folder.strip():
        clauses.append("(folder = ? OR folder LIKE ?)")
        values.extend([folder.strip(), f"{folder.strip()}/%"])
    if change_status.strip():
        clauses.append("change_status = ?")
        values.append(change_status.strip())
    rows = conn.execute(
        f"""
        SELECT * FROM endpoints
        WHERE {' AND '.join(clauses)}
        ORDER BY path, method, id
        """,
        values,
    ).fetchall()
    return [_summary_from_row(row) for row in rows]


def get_endpoint_schema(
    conn: sqlite3.Connection,
    project_id: str,
    endpoint_id: str,
) -> EndpointDetail:
    """获取单个接口展开 $ref 后的完整请求/响应 Schema。"""
    get_project(conn, project_id)
    row = conn.execute(
        "SELECT * FROM endpoints WHERE project_id = ? AND id = ?",
        (project_id, endpoint_id),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"接口不存在: {endpoint_id}",
            {"project_id": project_id, "endpoint_id": endpoint_id},
        )
    summary = _summary_from_row(row)
    return EndpointDetail(
        **summary.model_dump(),
        request_schema=_json_load(row["request_schema"], {}),
        response_schema=_json_load(row["response_schema"], {}),
    )


def get_coverage_gaps(
    conn: sqlite3.Connection,
    project_id: str,
    snapshot_id: str | None = None,
) -> list[CoverageGap]:
    """计算未覆盖或本次变更待补测的接口清单。"""
    get_project(conn, project_id)
    if snapshot_id is None:
        snapshot = _latest_snapshot(conn, project_id)
        if snapshot is None:
            return []
        snapshot_id = snapshot["id"]
    else:
        exists = conn.execute(
            "SELECT 1 FROM api_snapshots WHERE project_id = ? AND id = ?",
            (project_id, snapshot_id),
        ).fetchone()
        if exists is None:
            raise QawError(
                NOT_FOUND,
                f"接口快照不存在: {snapshot_id}",
                {"project_id": project_id, "snapshot_id": snapshot_id},
            )
    rows = conn.execute(
        """
        SELECT * FROM endpoints
        WHERE project_id = ? AND snapshot_id = ? AND change_status IN ('added', 'modified')
        ORDER BY path, method, id
        """,
        (project_id, snapshot_id),
    ).fetchall()
    linked_counts: dict[str, int] = {}
    case_rows = conn.execute(
        "SELECT linked_endpoints FROM case_items WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    for case_row in case_rows:
        for path in set(_json_load(case_row["linked_endpoints"], [])):
            linked_counts[str(path)] = linked_counts.get(str(path), 0) + 1
    gaps: list[CoverageGap] = []
    for row in rows:
        linked_case_count = linked_counts.get(row["path"], 0)
        if linked_case_count:
            continue
        gaps.append(
            CoverageGap(
                endpoint_id=row["id"],
                method=row["method"],
                path=row["path"],
                folder=row["folder"],
                summary=row["summary"],
                change_status=row["change_status"],
                linked_case_count=linked_case_count,
            )
        )
    return gaps
