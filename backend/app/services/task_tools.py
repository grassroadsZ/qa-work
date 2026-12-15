from __future__ import annotations
"""通用任务 Agent 只读工具实现（方案 §3.1）：查资产/覆盖/环境/执行/影响。

全部只读、列表强制分页（上限 50）并带总数；出参给模型前脱敏。
执行/生成类工具在 services/tasks.py 调度器里，规划阶段物理上拿不到。
"""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .. import models
from . import cases, contract, functions, impacts as impact_svc, knowledge, mask
from . import report as report_svc
from . import requirement_points as rp_svc

PAGE_MAX = 50


def _page(rows: list, page: int = 1, page_size: int = PAGE_MAX) -> dict:
    page = max(1, int(page or 1))
    size = max(1, min(int(page_size or PAGE_MAX), PAGE_MAX))
    return {"total": len(rows), "page": page, "page_size": size,
            "items": rows[(page - 1) * size: page * size]}


def filter_ops(ops: list[dict], service: str = "", module: str = "",
               method: str = "", keyword: str = "") -> list[dict]:
    methods = {m.strip().upper() for m in str(method or "").replace(",", "/").split("/") if m.strip()}
    kw = (keyword or "").strip().lower()
    out = []
    for op in ops:
        if service and op["service"] != service:
            continue
        if module and not ((op.get("module") or "") == module
                           or (op.get("module") or "").startswith(module + "/")):
            continue
        if methods and op["method"] not in methods:
            continue
        if kw and kw not in (op["api_key"] + " " + (op.get("summary") or "")
                             + " " + (op.get("module") or "")).lower():
            continue
        out.append(op)
    return out


def _op_row(op: dict) -> dict:
    return {"api_key": op["api_key"], "service": op["service"], "method": op["method"],
            "path": op["path"], "module": op.get("module") or "未分组",
            "summary": op.get("summary") or ""}


def list_contracts(repo: Path, keyword: str = "", service: str = "", module: str = "",
                   method: str = "", page: int = 1) -> dict:
    ops = filter_ops(contract.scan_contracts(repo), service, module, method, keyword)
    return _page([_op_row(o) for o in ops], page)


def count_contracts(repo: Path, service: str = "", module: str = "", method: str = "") -> dict:
    ops = filter_ops(contract.scan_contracts(repo), service, module, method)
    return {"total": len(ops),
            "by_service": dict(Counter(o["service"] for o in ops)),
            "by_method": dict(Counter(o["method"] for o in ops)),
            "by_module": dict(Counter(f"{o['service']} / {o.get('module') or '未分组'}"
                                      for o in ops))}


def get_contract(repo: Path, api_key: str) -> dict | str:
    for op in contract.scan_contracts(repo):
        if op["api_key"] == api_key:
            return {k: v for k, v in op.items() if k != "source_file"}
    return f"接口 {api_key} 不存在（先用 list_contracts/count_contracts 确认 api_key）"


def list_functional_cases(repo: Path, keyword: str = "", page: int = 1) -> dict:
    rows = [{"id": f["id"], "title": f.get("title", ""), "status": f.get("status", "active"),
             "version": f.get("version", 1),
             "verification_points": len(f.get("verification_points") or []),
             "requirement_points": f.get("requirement_points") or []}
            for f in cases.scan_functional_cases(repo)
            if not keyword or keyword in f["id"] or keyword in (f.get("title") or "")]
    return _page(rows, page)


def get_functional_case(repo: Path, fc_id: str) -> dict | str:
    for f in cases.scan_functional_cases(repo):
        if f["id"] == fc_id:
            return f
    return f"功能用例 {fc_id} 不存在"


def list_api_cases(repo: Path, keyword: str = "", tag: str = "", page: int = 1) -> dict:
    rows = []
    for a in cases.scan_api_cases(repo):
        if keyword and keyword not in a["id"] and keyword not in (a.get("title") or ""):
            continue
        if tag and tag not in (a.get("tags") or []):
            continue
        rows.append({"id": a["id"], "title": a.get("title", ""),
                     "status": a.get("status", "active"), "tags": a.get("tags") or [],
                     "covers": [c.get("point") for c in a.get("covers") or []],
                     "apis": sorted({s.get("api") for s in (a.get("steps") or [])
                                     if isinstance(s, dict) and s.get("api")})})
    return _page(rows, page)


def get_api_case(repo: Path, ac_id: str) -> dict | str:
    for a in cases.scan_api_cases(repo):
        if a["id"] == ac_id:
            return {"id": a["id"], "title": a.get("title", ""), "yaml": a.get("raw_yaml", "")}
    return f"接口用例 {ac_id} 不存在"


def coverage_report(repo: Path, service: str = "", module: str = "", page: int = 1) -> dict:
    """验证点覆盖状态 + 未被任何接口用例引用的接口清单（补覆盖任务核心）。"""
    fcs, acs = cases.scan_functional_cases(repo), cases.scan_api_cases(repo)
    cov = cases.compute_coverage(fcs, acs)
    referenced = set()
    for a in acs:
        if a.get("status") == "deprecated":
            continue
        for section in ("setup", "steps", "teardown"):
            for s in a.get(section) or []:
                if isinstance(s, dict) and s.get("api"):
                    referenced.add(s["api"])
    ops = filter_ops(contract.scan_contracts(repo), service, module)
    uncovered_apis = [_op_row(o) for o in ops if o["api_key"] not in referenced]
    uncovered_points = [p for p in cov["points"] if p["status"] != "synced"]
    return {"verification_points": cov["summary"],
            "contracts_total": len(ops),
            "contracts_referenced": len(ops) - len(uncovered_apis),
            "uncovered_apis": _page(uncovered_apis, page),
            "uncovered_points": _page(uncovered_points, page)}


def list_requirement_points(repo: Path, status: str = "", page: int = 1) -> dict:
    trace = rp_svc.trace(repo)
    rows = [{"id": p["id"], "title": p.get("title", ""), "status": p.get("status", "active"),
             "coverage_status": p["coverage_status"],
             "functional_cases": [f["id"] for f in p["functional_cases"]],
             "api_cases": p["api_cases"]}
            for p in trace["points"]
            if not status or status in (p.get("status", "active"), p["coverage_status"])]
    return {"summary": trace["summary"], **_page(rows, page)}


def list_environments(db, project_id: int) -> dict:
    rows = []
    for e in db.query(models.Environment).filter_by(project_id=project_id) \
            .order_by(models.Environment.id):
        rows.append({"id": e.id, "name": e.name,
                     "base_urls": json.loads(e.base_urls_json or "{}"),
                     "has_login_config": bool(e.login_config_json),
                     "is_production": is_production_env(e.name)})
    return {"total": len(rows), "items": rows}


def is_production_env(name: str) -> bool:
    n = (name or "").lower()
    return "prod" in n or "生产" in n or "正式" in n


def _parse_since(since: str):
    if not since:
        return None
    try:
        dt = datetime.fromisoformat(str(since).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def list_executions(db, project_id: int, status: str = "", since: str = "",
                    page: int = 1) -> dict:
    q = db.query(models.Execution).filter_by(project_id=project_id)
    if status:
        q = q.filter(models.Execution.status.in_(
            ["failed", "error"] if status == "failed" else [status]))
    since_dt = _parse_since(since)
    if since_dt:
        q = q.filter(models.Execution.started_at >= since_dt.replace(tzinfo=None))
    total = q.count()
    size = PAGE_MAX
    page = max(1, int(page or 1))
    rows = q.order_by(models.Execution.id.desc()) \
        .offset((page - 1) * size).limit(size).all()
    return {"total": total, "page": page, "page_size": size, "items": [
        {"id": e.id, "api_case_id": e.api_case_id, "status": e.status,
         "environment_id": e.environment_id, "batch_id": e.batch_id,
         "failure_phase": e.failure_phase,
         "started_at": e.started_at.isoformat() if e.started_at else None,
         "summary": json.loads(e.summary_json) if e.summary_json else None}
        for e in rows]}


def get_report(db, project_id: int, execution_id: int) -> dict | str:
    e = db.get(models.Execution, int(execution_id))
    if not e or e.project_id != project_id:
        return f"执行 {execution_id} 不存在或不属于当前项目"
    report = report_svc.load_report(e.report_path)
    if not report:
        return f"执行 {execution_id} 报告文件不存在"
    steps = [{"name": s.get("name"), "api": s.get("api"), "status": s.get("status"),
              "phase": s.get("phase"), "error": s.get("error"),
              "status_code": (s.get("response") or {}).get("status_code"),
              "failed_assertions": [a for a in s.get("assertions") or []
                                    if not a.get("passed")][:10]}
             for s in report.get("steps") or []]
    return mask.mask_value({
        "execution_id": e.id, "api_case_id": e.api_case_id, "status": e.status,
        "failure_phase": e.failure_phase, "message": report.get("message"),
        "summary": report.get("summary"), "steps": steps[:50]})


def list_impacts(db, project_id: int, status: str = "pending", page: int = 1) -> dict:
    q = db.query(models.Impact).filter_by(project_id=project_id)
    if status:
        q = q.filter_by(status=status)
    rows = [impact_svc.impact_out(i) for i in q.order_by(models.Impact.id.desc())]
    return _page(rows, page)


def search_knowledge(repo: Path, keyword: str) -> list:
    return knowledge.search_knowledge(repo, keyword)


def search_requirements(repo: Path, keyword: str) -> list:
    return knowledge.search_requirements(repo, keyword)


def list_functions(repo: Path) -> list:
    return functions.list_functions(repo)
