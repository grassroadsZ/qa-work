"""Apifox / OpenAPI 接口解析、版本 Diff 与覆盖率服务。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import get_project
from qaw.models import CoverageGap, EndpointDetail, EndpointSummary, SnapshotDiffOut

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


def import_openapi_file(
    conn: sqlite3.Connection,
    project_id: str,
    file_path: str,
    version_label: str,
) -> SnapshotDiffOut:
    """导入 OpenAPI/Apifox JSON 或 YAML，展开必填字段并与上一快照计算 Diff。"""
    get_project(conn, project_id)
    if not version_label.strip():
        raise QawError(VALIDATION_ERROR, "版本标签不能为空", {"field": "version_label"})
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise QawError(VALIDATION_ERROR, f"OpenAPI 文件不存在: {path}")
    document, raw_bytes = _load_document(path)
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
    source_type = "apifox_file" if "x-apifox" in raw_bytes.decode("utf-8", errors="ignore") else "openapi_file"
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
