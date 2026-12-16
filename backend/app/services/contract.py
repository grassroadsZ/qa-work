from __future__ import annotations
"""OpenAPI 3.x 接口库解析：展开同文件 $ref / allOf / oneOf，提取字段路径树。"""
import json
import re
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
    required = {str(r).strip() for r in schema.get("required") or []}
    for name, sub in props.items():
        name = str(name).strip()  # 真实 Apifox 文档里有带空格的字段名
        path = f"{prefix}.{name}" if prefix else name
        sub = sub if isinstance(sub, dict) else {}
        field = {"path": path, "type": sub.get("type", "object"),
                 "required": name in required, "description": sub.get("description", "")}
        if sub.get("format"):  # format: binary = 文件字段，writer/巡检靠它识别
            field["format"] = sub["format"]
        for k in ("example", "default", "enum"):
            if sub.get(k) is not None:
                field[k] = sub[k]
        out.append(field)
        out.extend(_fields(sub, path))
    return out


def module_from_path(url_path: str) -> str:
    """无目录信息时按路径分段兜底分组：跳过 api/版本号，取前两段。
    /api/v1/app/orders -> app/orders；/trade/order/create -> trade/order。"""
    segs = [s for s in url_path.split("/") if s and not s.startswith("{")]
    segs = [s for s in segs if s.lower() != "api" and not re.fullmatch(r"v\d+", s.lower())]
    return "/".join(segs[:2]) if segs else "未分组"


def _op_module(op: dict, doc: dict, url_path: str) -> str:
    """模块来源优先级：Apifox 目录扩展字段 > OpenAPI tags（Apifox 文件夹常映射为 tag，
    可带 / 层级）> 路径分段兜底。同步时 llms.txt 目录层级更权威，在 scan 阶段覆盖。"""
    for key in ("x-apifox-folder", "x-folder", "x-module"):
        v = op.get(key) or doc.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip().strip("/")
        if isinstance(v, list) and v:
            return "/".join(str(x).strip() for x in v if str(x).strip())
    tags = [str(x).strip() for x in (op.get("tags") or []) if str(x).strip()]
    if tags:
        return tags[0].strip("/")
    return module_from_path(url_path)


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
                    schema = p.get("schema") or {}
                    param = {"path": str(p.get("name", "")).strip(), "type": schema.get("type", "string"),
                             "required": bool(p.get("required")), "description": p.get("description", "")}
                    if schema.get("format"):
                        param["format"] = schema["format"]
                    for k in ("example", "default", "enum"):
                        v = p.get(k) if p.get(k) is not None else schema.get(k)
                        if v is not None:
                            param[k] = v
                    params[loc].append(param)
            body_schema, body_content_type = {}, ""
            rb = op.get("requestBody") or {}
            for ctype, media in (rb.get("content") or {}).items():
                body_content_type = ctype
                body_schema = (media or {}).get("schema") or {}
                break
            resp_schema = {}
            for code in ("200", "201", "default"):
                resp = (op.get("responses") or {}).get(code) or {}
                for media in (resp.get("content") or {}).values():
                    resp_schema = media.get("schema") or {}
                    break
                if resp_schema:
                    break
            source = "manual" if path.parent.name == "manual" or doc.get("x-source") == "manual" else "apifox"
            ops.append({
                "api_key": f"{service} {method.upper()} {url_path}",
                "service": service, "method": method.upper(), "path": url_path,
                "summary": op.get("summary", ""), "source_file": str(path),
                "source": source, "manual": source == "manual", "source_conflict": False,
                "module": doc.get("x-module") or _op_module(op, doc, url_path),
                "path_params": params["path_params"], "query": params["query"],
                "headers": params["headers"], "body_fields": _fields(body_schema),
                "body_content_type": body_content_type,
                "response_fields": _fields(resp_schema),
            })
    return ops


FIELD_LOCATIONS = ("path_params", "query", "headers", "body_fields", "response_fields")


def _merge_fields(docs: list[dict], loc: str) -> list[dict]:
    """同接口多份文档的字段合并：并集；必填取交集——
    字段须在每份文档都出现且都必填才算必填（price 只在限价单文档必填，
    合并后非必填，市价单用例不传 price 不该被门禁拦）。"""
    order, by_path = [], {}
    for doc in docs:
        for f in doc.get(loc) or []:
            if f["path"] not in by_path:
                by_path[f["path"]] = dict(f)
                order.append(f["path"])
            else:
                cur = by_path[f["path"]]
                if not cur.get("description") and f.get("description"):
                    cur["description"] = f["description"]
                if not cur.get("format") and f.get("format"):
                    cur["format"] = f["format"]
                for k in ("example", "default", "enum"):
                    if cur.get(k) is None and f.get(k) is not None:
                        cur[k] = f[k]
    for path in order:
        by_path[path]["required"] = all(
            any(f["path"] == path and f.get("required") for f in doc.get(loc) or [])
            for doc in docs)
    return [by_path[path] for path in order]


def merge_ops(ops: list[dict]) -> list[dict]:
    """同 api_key 多份文档合并为一个接口。

    限价单/市价单是同一接口（同方法+路径）参数不同，Apifox 拆成两份文档；
    若按 api_key 建字典后者覆盖前者，字段集会丢失。合并后字段并集、
    必填交集、说明合并两份标题。无撞车的接口原样返回。"""
    groups: dict[str, list[dict]] = {}
    order = []
    for op in ops:
        if op["api_key"] not in groups:
            groups[op["api_key"]] = []
            order.append(op["api_key"])
        groups[op["api_key"]].append(op)
    out = []
    for key in order:
        docs = groups[key]
        manual = [d for d in docs if d.get("source") == "manual"]
        if manual and len(manual) < len(docs):
            # 手动接口与 Apifox 同键：默认保留手动，Apifox 版只标记冲突待用户选择，
            # 不合并字段，避免同步悄悄改变手动定义。
            kept = merge_ops(manual)[0]
            kept["source_conflict"] = True
            kept["conflicting_sources"] = ["manual", "apifox"]
            out.append(kept)
            continue
        if len(docs) == 1:
            out.append(docs[0])
            continue
        merged = dict(docs[0])
        summaries = []
        for d in docs:
            s = (d.get("summary") or "").strip()
            if s and s not in summaries:
                summaries.append(s)
        merged["summary"] = " / ".join(summaries)
        modules = []
        for d in docs:
            m = (d.get("module") or "").strip()
            if m and m not in modules:
                modules.append(m)
        merged["module"] = modules[0] if modules else "未分组"
        merged["source_files"] = [d.get("source_file", "") for d in docs]
        for loc in FIELD_LOCATIONS:
            merged[loc] = _merge_fields(docs, loc)
        out.append(merged)
    return out


_scan_cache: dict[str, tuple[tuple, list[dict]]] = {}


def scan_contracts(asset_repo: Path) -> list[dict]:
    """扫描 contracts/*/openapi/*.yaml。真实服务几百个接口时全量解析要数秒，
    按文件 (路径, mtime, 大小) 指纹缓存，文件没变直接返回。"""
    base = asset_repo / "contracts"
    if not base.exists():
        return []
    files, index_files = [], []
    for svc_dir in sorted(p for p in base.iterdir()
                          if p.is_dir() and not p.name.startswith(".")):  # 跳过同步临时目录
        for sub in ("openapi", "manual"):
            for f in sorted((svc_dir / sub).glob("*.yaml")) + sorted((svc_dir / sub).glob("*.yml")):
                files.append((f, svc_dir.name))
        idx = svc_dir / "api-index.json"
        if idx.exists():
            index_files.append(idx)
    fingerprint = tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size)
                        for f, _ in files) + tuple(
        (str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in index_files)
    key = str(base.resolve())
    cached = _scan_cache.get(key)
    if cached and cached[0] == fingerprint:
        return list(cached[1])
    # api-index.json 记录同步时从 Apifox 目录层级提取的模块（最权威），覆盖 tags/路径兜底；
    # 存量资产无 module 字段时自动退回 tags/路径分组，无需迁移。
    module_by_file = {}
    for idx in index_files:
        try:
            entries = json.loads(idx.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        for e in entries if isinstance(entries, list) else []:
            if e.get("module") and e.get("openapi_file"):
                module_by_file[str((idx.parent / e["openapi_file"]).resolve())] = e["module"]
    ops = []
    for f, service in files:
        try:
            parsed = parse_openapi_file(f, service)
        except Exception as e:  # 单个坏契约文件不拖垮接口库，占位标注
            ops.append({"api_key": f"{service} BROKEN {f.name}", "service": service,
                        "method": "BROKEN", "path": f.name, "module": "（文件解析失败）",
                        "summary": f"{f.name}: {type(e).__name__} {e}",
                        "parse_error": f"{f.name}: {type(e).__name__} {e}",
                        "path_params": [], "query": [], "headers": [], "body": []})
            continue
        override = module_by_file.get(str(f.resolve()))
        if override:
            for op in parsed:
                op["module"] = override
        ops.extend(parsed)
    ops = merge_ops(ops)
    _scan_cache[key] = (fingerprint, ops)
    return list(ops)


# ---------- 手动接口（不在 Apifox 里的自定义接口） ----------
FIELD_TYPES = {"string", "integer", "number", "boolean", "object", "array"}


def _schema_for(rows: list[dict]) -> dict:
    """字段行（支持 a.b 嵌套路径）→ JSON Schema。"""
    root: dict = {"type": "object", "properties": {}}
    for row in rows or []:
        name = str(row.get("name") or row.get("path") or "").strip()
        if not name:
            continue
        parts = [x for x in name.replace("[]", "").split(".") if x]
        cur = root
        for part in parts[:-1]:
            cur = cur["properties"].setdefault(part, {"type": "object", "properties": {}})
            cur.setdefault("properties", {})
        typ = str(row.get("type") or "string").lower()
        leaf = {"type": typ if typ in FIELD_TYPES else "string"}
        if typ == "file" or row.get("format"):  # 手动接口文件字段：type=file 落 format: binary
            leaf["format"] = str(row.get("format") or "binary")
        if row.get("description"):
            leaf["description"] = str(row["description"])
        if typ == "array":
            leaf["items"] = {"type": "string"}
        cur["properties"][parts[-1]] = leaf
        if row.get("required"):
            cur.setdefault("required", [])
            if parts[-1] not in cur["required"]:
                cur["required"].append(parts[-1])
    return root


def build_manual_doc(service: str, method: str, path: str, summary: str, module: str,
                     params: list[dict], response_fields: list[dict]) -> dict:
    op: dict = {"summary": summary, "x-source": "manual", "responses": {}}
    if module:
        op["tags"] = [module]
    parameters, body_rows, form_rows, multipart_rows = [], [], [], []
    for row in params or []:
        name = str(row.get("name") or row.get("path") or "").strip()
        if not name:
            continue
        loc = str(row.get("location") or "body").lower()
        if loc == "body":
            body_rows.append(row)
        elif loc == "form":
            form_rows.append(row)
        elif loc == "multipart":
            multipart_rows.append(row)
        elif loc in ("query", "header", "path"):
            typ = str(row.get("type") or "string").lower()
            parameters.append({
                "name": name, "in": loc,
                "required": True if loc == "path" else bool(row.get("required")),
                "description": str(row.get("description") or ""),
                "schema": {"type": typ if typ in FIELD_TYPES else "string"}})
        else:
            raise ValueError(f"参数 {name} 的位置 {loc} 不支持，只能是 query/header/path/body/form/multipart")
    if parameters:
        op["parameters"] = parameters
    if body_rows or form_rows or multipart_rows:
        # 有 multipart 行则整体 multipart/form-data（文件+普通字段同体）；
        # 纯 form 才 urlencoded；其余（body 或 body+form 混排）按原规则 JSON
        if multipart_rows:
            ctype = "multipart/form-data"
        elif form_rows and not body_rows:
            ctype = "application/x-www-form-urlencoded"
        else:
            ctype = "application/json"
        op["requestBody"] = {"required": True, "content": {
            ctype: {"schema": _schema_for(body_rows + form_rows + multipart_rows)}}}
    resp_schema = _schema_for(response_fields)
    op["responses"]["200"] = {"description": "成功", "content": {
        "application/json": {"schema": resp_schema}}}
    return {"openapi": "3.0.3",
            "info": {"title": summary or f"{service} 手动接口", "version": "manual"},
            "x-source": "manual", "x-module": module or "",
            "paths": {path: {method.lower(): op}}}


def manual_filename(method: str, path: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", path).strip("-") or "root"
    return f"{method.lower()}-{slug}.yaml"


def find_manual_file(repo: Path, api_key: str) -> Path | None:
    base = repo / "contracts"
    if not base.exists():
        return None
    for f in sorted(base.glob("*/manual/*.yaml")) + sorted(base.glob("*/manual/*.yml")):
        service = f.parent.parent.name
        if any(o["api_key"] == api_key for o in parse_openapi_file(f, service)):
            return f
    return None
