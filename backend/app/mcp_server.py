from __future__ import annotations
"""MCP Server（M6）：把平台工具暴露给外部 Agent（Claude Code 等），stdio 传输。

只读工具：list_projects/list_contracts/get_contract/list_functional_cases/
get_functional_case/list_api_cases/get_api_case/list_functions/
search_knowledge/search_requirements。
写工具只有 create_draft：强制跑门禁，Error 直接拦截不产草案；
通过也只能产草案（人工在平台采纳才写 Git），外部 Agent 不能直接写资产仓库。

启动：cd backend && .venv/bin/python -m app.mcp_server
环境变量：QA_WORK_DATA_DIR（平台数据目录）、QA_WORK_PROJECT_ID（默认项目，可选）。
协议：MCP JSON-RPC 2.0 over stdio（newline-delimited），最小实现无额外依赖。
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from . import models
from .db import SessionLocal, init_db
from .services import cases, contract, drafts as draft_svc, functions, gates, knowledge

TOOLS = [
    {"name": "list_projects", "description": "项目列表（拿到 project_id 后调其他工具）",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_contracts", "description": "接口接口库清单（api_key/名称/路径），可按关键词过滤",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "keyword": {"type": "string", "default": ""}},
         "required": ["project_id"]}},
    {"name": "get_contract", "description": "接口字段表全文，生成参数前必须看字段",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "api_key": {"type": "string"}},
         "required": ["project_id", "api_key"]}},
    {"name": "list_functional_cases", "description": "功能用例清单，可按 status 过滤",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "status": {"type": "string", "default": ""}},
         "required": ["project_id"]}},
    {"name": "get_functional_case", "description": "功能用例全文（含验证点与 references）",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "fc_id": {"type": "string"}},
         "required": ["project_id", "fc_id"]}},
    {"name": "list_api_cases", "description": "接口用例清单，可按 status 过滤",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "status": {"type": "string", "default": ""}},
         "required": ["project_id"]}},
    {"name": "get_api_case", "description": "接口用例 YAML 全文",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "ac_id": {"type": "string"}},
         "required": ["project_id", "ac_id"]}},
    {"name": "list_functions", "description": "可用参数函数清单（内置+项目 functions/）",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}}, "required": ["project_id"]}},
    {"name": "search_knowledge", "description": "检索知识库 active 条目，命中段落带出处",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "keyword": {"type": "string"}},
         "required": ["project_id", "keyword"]}},
    {"name": "search_requirements", "description": "检索历史需求，命中段落带出处文件和日期",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "keyword": {"type": "string"}},
         "required": ["project_id", "keyword"]}},
    {"name": "create_draft",
     "description": "提交草案（kind: functional_case/api_case/knowledge/custom_function）。"
                    "强制门禁：Error 拦截不产草案；通过也只是草案，人工采纳才写 Git。",
     "inputSchema": {"type": "object", "properties": {
         "project_id": {"type": "integer"}, "kind": {"type": "string"},
         "payload": {"type": "object"}},
         "required": ["project_id", "kind", "payload"]}},
]


def _project(db, args):
    pid = args.get("project_id") or os.environ.get("QA_WORK_PROJECT_ID")
    if not pid:
        raise ValueError("缺少 project_id（先调 list_projects，或设 QA_WORK_PROJECT_ID）")
    project = db.get(models.Project, int(pid))
    if not project:
        raise ValueError(f"项目 {pid} 不存在")
    return project


def call_tool(name: str, args: dict) -> tuple[object, bool]:
    """返回 (结果, is_error)。"""
    db = SessionLocal()
    try:
        if name == "list_projects":
            return [{"id": p.id, "name": p.name, "asset_repo_path": p.asset_repo_path}
                    for p in db.query(models.Project).order_by(models.Project.id)], False
        project = _project(db, args)
        repo = Path(project.asset_repo_path)
        if name == "list_contracts":
            kw = args.get("keyword") or ""
            return [{"api_key": o["api_key"], "summary": o["summary"],
                     "service": o["service"], "method": o["method"], "path": o["path"]}
                    for o in contract.scan_contracts(repo)
                    if not kw or kw in o["api_key"] or kw in o["summary"]], False
        if name == "get_contract":
            for o in contract.scan_contracts(repo):
                if o["api_key"] == args.get("api_key"):
                    return o, False
            return f"接口 {args.get('api_key')} 不存在", True
        if name == "list_functional_cases":
            status = args.get("status") or ""
            return [{"id": f["id"], "title": f["title"], "status": f.get("status"),
                     "version": f.get("version"),
                     "verification_points": f.get("verification_points")}
                    for f in cases.scan_functional_cases(repo)
                    if not status or f.get("status") == status], False
        if name == "get_functional_case":
            for f in cases.scan_functional_cases(repo):
                if f["id"] == args.get("fc_id"):
                    return f, False
            return f"功能用例 {args.get('fc_id')} 不存在", True
        if name == "list_api_cases":
            status = args.get("status") or ""
            return [{"id": a["id"], "title": a.get("title"), "status": a.get("status"),
                     "tags": a.get("tags"), "covers": a.get("covers")}
                    for a in cases.scan_api_cases(repo)
                    if not status or a.get("status") == status], False
        if name == "get_api_case":
            for a in cases.scan_api_cases(repo):
                if a["id"] == args.get("ac_id"):
                    return a, False
            return f"接口用例 {args.get('ac_id')} 不存在", True
        if name == "list_functions":
            return functions.list_functions(repo), False
        if name == "search_knowledge":
            return knowledge.search_knowledge(repo, args.get("keyword") or ""), False
        if name == "search_requirements":
            return knowledge.search_requirements(repo, args.get("keyword") or ""), False
        if name == "create_draft":
            kind, payload = args.get("kind"), args.get("payload") or {}
            if kind not in ("functional_case", "api_case", "knowledge", "custom_function"):
                return f"未知草案类型 {kind}", True
            # 强制门禁：先预检，Error 直接拦截（不产草案、不写 Git）
            normalized = draft_svc._normalize(db, repo, kind, payload)
            result = gates.run_gates(repo, kind, normalized)
            if result.errors:
                return {"blocked": True, "message": "门禁未过，草案被拦截，未写入任何文件",
                        "gate_result": result.to_dict()}, True
            draft = asyncio.run(draft_svc.create_draft(db, project, kind, payload))
            out = draft_svc.draft_out(db, draft, with_versions=False)
            return {"blocked": False, "draft_id": draft.id,
                    "target_asset_id": draft.target_asset_id, "kind": kind,
                    "status": draft.status, "gate_result": out["gate_result"],
                    "message": "草案已生成，人工在平台采纳后才写 Git"}, False
        return f"未知工具 {name}", True
    except Exception as e:
        return f"{type(e).__name__}: {e}", True
    finally:
        db.close()


def handle(req: dict) -> dict | None:
    method, rid = req.get("method"), req.get("id")
    if method == "initialize":
        params = req.get("params") or {}
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": params.get("protocolVersion") or "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "qa-work", "version": "m6"}}}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        result, is_error = call_tool(params.get("name", ""), params.get("arguments") or {})
        text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": text}], "isError": is_error}}
    if rid is None:
        return None
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": f"method not found: {method}"}}


def main():
    init_db()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
