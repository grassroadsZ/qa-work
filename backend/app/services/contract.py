from __future__ import annotations
"""OpenAPI 3.x 接口库解析：展开同文件 $ref / allOf / oneOf，提取字段路径树。"""
from pathlib import Path

import yaml

METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


def _resolve(node, root, seen=None):
    seen = seen or set()
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str) and node["$ref"].startswith("#/"):
            ref = node["$ref"]
            if ref in seen:
                return {}
            cur = root
            for part in ref[2:].split("/"):
                cur = cur.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(cur, dict) else {}
            merged = {**_resolve(cur, root, seen | {ref}),
                      **{k: _resolve(v, root, seen) for k, v in node.items() if k != "$ref"}}
            return merged
        if "allOf" in node:
            merged: dict = {}
            for sub in node["allOf"]:
                sub = _resolve(sub, root, seen)
                for k, v in sub.items():
                    if k == "properties" and isinstance(v, dict):
                        merged.setdefault("properties", {}).update(v)
                    elif k == "required" and isinstance(v, list):
                        merged["required"] = sorted(set(merged.get("required", [])) | set(v))
                    else:
                        merged[k] = v
            for k, v in node.items():
                if k != "allOf":
                    merged[k] = _resolve(v, root, seen)
            return merged
        if "oneOf" in node or "anyOf" in node:
            # 取并集可选字段
            merged = {}
            for sub in node.get("oneOf") or node.get("anyOf"):
                sub = _resolve(sub, root, seen)
                if isinstance(sub.get("properties"), dict):
                    merged.setdefault("properties", {}).update(sub["properties"])
                merged.setdefault("type", sub.get("type", "object"))
            for k, v in node.items():
                if k not in ("oneOf", "anyOf"):
                    merged[k] = _resolve(v, root, seen)
            return merged
        return {k: _resolve(v, root, seen) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve(v, root, seen) for v in node]
    return node


def _fields(schema, prefix=""):
    """展开 schema 为字段路径列表 [{path,type,required,description}]。"""
    out = []
    if not isinstance(schema, dict):
        return out
    if schema.get("type") == "array" or "items" in schema:
        return _fields(schema.get("items", {}), prefix + "[]")
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    for name, sub in props.items():
        path = f"{prefix}.{name}" if prefix else name
        sub = sub if isinstance(sub, dict) else {}
        out.append({"path": path, "type": sub.get("type", "object"),
                    "required": name in required, "description": sub.get("description", "")})
        out.extend(_fields(sub, path))
    return out


def parse_openapi_file(path: Path, service: str) -> list[dict]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    ops = []
    for url_path, item in (doc.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        shared_params = item.get("parameters") or []
        for method, op in item.items():
            if method.lower() not in METHODS or not isinstance(op, dict):
                continue
            op = _resolve(op, doc)
            params = {"path_params": [], "query": [], "headers": []}
            loc_map = {"path": "path_params", "query": "query", "header": "headers"}
            for p in shared_params + (op.get("parameters") or []):
                p = _resolve(p, doc)
                loc = loc_map.get(p.get("in"))
                if loc:
                    params[loc].append({"path": p.get("name", ""), "type": (p.get("schema") or {}).get("type", "string"),
                                        "required": bool(p.get("required")), "description": p.get("description", "")})
            body_schema = {}
            rb = op.get("requestBody") or {}
            for media in (rb.get("content") or {}).values():
                body_schema = media.get("schema") or {}
                break
            resp_schema = {}
            for code in ("200", "201", "default"):
                resp = (op.get("responses") or {}).get(code) or {}
                for media in (resp.get("content") or {}).values():
                    resp_schema = media.get("schema") or {}
                    break
                if resp_schema:
                    break
            ops.append({
                "api_key": f"{service} {method.upper()} {url_path}",
                "service": service, "method": method.upper(), "path": url_path,
                "summary": op.get("summary", ""), "source_file": str(path),
                "path_params": params["path_params"], "query": params["query"],
                "headers": params["headers"], "body_fields": _fields(body_schema),
                "response_fields": _fields(resp_schema),
            })
    return ops


def scan_contracts(asset_repo: Path) -> list[dict]:
    base = asset_repo / "contracts"
    ops = []
    if not base.exists():
        return ops
    for svc_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        for f in sorted((svc_dir / "openapi").glob("*.yaml")) + sorted((svc_dir / "openapi").glob("*.yml")):
            ops.extend(parse_openapi_file(f, svc_dir.name))
    return ops
