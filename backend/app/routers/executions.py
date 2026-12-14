"""执行 API（M3）：POST 执行接口用例、报告查询/HTML、AI 失败分析、内置函数清单。

执行同步跑完返回（单条用例秒级）；报告写 data/reports/ 不进 Git，
executions 落库，报告内容与返回均已脱敏。
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..services import ai, cases, executor, functions, mask, report as report_svc

router = APIRouter(prefix="/api", tags=["executions"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def execution_out(db: Session, e: models.Execution, with_report=False) -> dict:
    out = {"id": e.id, "project_id": e.project_id, "environment_id": e.environment_id,
           "api_case_id": e.api_case_id, "status": e.status,
           "failure_phase": e.failure_phase, "trigger_type": e.trigger_type,
           "started_at": e.started_at.isoformat() if e.started_at else None,
           "finished_at": e.finished_at.isoformat() if e.finished_at else None,
           "report_path": e.report_path,
           "summary": json.loads(e.summary_json) if e.summary_json else None,
           "report_html_url": f"/api/executions/{e.id}/report.html",
           "report_url": f"/reports/{e.id}"}
    if with_report:
        out["report"] = report_svc.load_report(e.report_path)
    return mask.mask_value(out)


@router.get("/functions")
def list_functions():
    """内置函数清单（AI 生成用例前先查，list_functions 工具同源）。"""
    return functions.list_functions()


@router.post("/projects/{pid}/executions")
def create_execution(pid: int, body: schemas.ExecutionCreate, db: Session = Depends(get_db)):
    project = _project(db, pid)
    env = db.get(models.Environment, body.environment_id)
    if not env or env.project_id != pid:
        raise HTTPException(404, "环境不存在")
    repo = Path(project.asset_repo_path)
    case = next((c for c in cases.scan_api_cases(repo) if c["id"] == body.api_case_id), None)
    if not case:
        raise HTTPException(404, f"接口用例 {body.api_case_id} 不存在")
    case.pop("raw_yaml", None)
    execution = models.Execution(project_id=pid, environment_id=env.id,
                                 api_case_id=body.api_case_id, status="running")
    db.add(execution)
    db.commit()
    db.refresh(execution)

    env_cfg = executor.env_config(env)
    try:
        report = executor.run_case(repo, env_cfg, case, execution.id)
    except Exception as e:  # 引擎异常也要落报告，不留 running 僵尸记录
        report = {"execution_id": execution.id, "api_case_id": body.api_case_id,
                  "title": case.get("title", ""), "environment_id": env.id,
                  "environment_name": env.name, "status": "error", "failure_phase": None,
                  "message": f"执行引擎异常: {type(e).__name__} {e}", "steps": [],
                  "summary": {}, "duration_ms": 0}
    report["project_id"] = pid
    folder = report_svc.write_report(pid, body.api_case_id, execution.id, report)
    execution.status = report["status"]
    execution.failure_phase = report.get("failure_phase")
    execution.finished_at = datetime.now(timezone.utc)
    execution.report_path = str(folder)
    execution.summary_json = json.dumps(
        {**report.get("summary", {}), "message": report.get("message"),
         "duration_ms": report.get("duration_ms")}, ensure_ascii=False)
    db.add(models.AuditLog(project_id=pid, action="execute", target_type="api_case",
                           target_id=body.api_case_id, file_path=str(folder),
                           detail_json=json.dumps({"execution_id": execution.id,
                                                   "environment_id": env.id,
                                                   "status": report["status"]},
                                                  ensure_ascii=False)))
    db.commit()
    _send_webhook(env_cfg, execution, report)
    db.refresh(execution)
    return execution_out(db, execution, with_report=True)


def _send_webhook(env_cfg: dict, execution: models.Execution, report: dict):
    """执行结果回调：只含摘要与报告链接，不含敏感数据；失败不影响执行结论。"""
    url = env_cfg.get("webhook_url")
    if not url:
        return
    try:
        url = executor.expand_env(url)
        httpx.Client(trust_env=False).post(url, json={"execution_id": execution.id,
                              "api_case_id": execution.api_case_id,
                              "status": report["status"],
                              "failure_phase": report.get("failure_phase"),
                              "summary": report.get("summary"),
                              "report_url": f"/reports/{execution.id}"}, timeout=5)
    except Exception:
        pass


@router.get("/projects/{pid}/executions")
def list_executions(pid: int, api_case_id: str = "", db: Session = Depends(get_db)):
    _project(db, pid)
    q = db.query(models.Execution).filter_by(project_id=pid)
    if api_case_id:
        q = q.filter_by(api_case_id=api_case_id)
    rows = q.order_by(models.Execution.id.desc()).limit(100)
    return [execution_out(db, e) for e in rows]


@router.get("/executions/{eid}")
def get_execution(eid: int, db: Session = Depends(get_db)):
    e = db.get(models.Execution, eid)
    if not e:
        raise HTTPException(404, "执行记录不存在")
    return execution_out(db, e, with_report=True)


@router.get("/executions/{eid}/report.html")
def get_report_html(eid: int, db: Session = Depends(get_db)):
    e = db.get(models.Execution, eid)
    if not e or not e.report_path:
        raise HTTPException(404, "报告不存在")
    f = Path(e.report_path) / "report.html"
    if not f.exists():
        raise HTTPException(404, "报告文件不存在")
    return FileResponse(f, media_type="text/html")


@router.get("/executions/{eid}/report.json")
def get_report_json(eid: int, db: Session = Depends(get_db)):
    e = db.get(models.Execution, eid)
    report = report_svc.load_report(e.report_path) if e else None
    if not report:
        raise HTTPException(404, "报告不存在")
    return mask.mask_value(report)


@router.post("/executions/{eid}/analyze")
async def analyze_execution(eid: int, db: Session = Depends(get_db)):
    """AI 失败分流（缺陷/用例问题/环境问题）；结果回写报告与 summary。"""
    e = db.get(models.Execution, eid)
    if not e:
        raise HTTPException(404, "执行记录不存在")
    report = report_svc.load_report(e.report_path)
    if not report:
        raise HTTPException(404, "报告不存在，无法分析")
    project = _project(db, e.project_id)
    analysis, tool_calls = await ai.analyze_failure(Path(project.asset_repo_path), report)
    report["analysis"] = analysis
    folder = Path(e.report_path)
    (folder / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (folder / "report.html").write_text(report_svc.render_html(report), encoding="utf-8")
    summary = json.loads(e.summary_json or "{}")
    summary["analysis"] = analysis
    e.summary_json = json.dumps(summary, ensure_ascii=False)
    db.commit()
    return {**analysis, "tool_calls": tool_calls}
