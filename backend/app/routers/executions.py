"""执行 API（M3+M5）：单条执行、批量并发 execution_batches、报告、AI 失败分析、函数清单。

单条同步跑完返回；批量按 ac_ids/fc_ids/tags 筛选、并发数可配，后台线程池执行，
批次进度/汇总 API 供前端轮询。报告写 data/reports/ 不进 Git，内容已脱敏。
账号池正式租约保证并发不串号（functions.pick_account）。
"""
import copy
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import SessionLocal, get_db
from ..services import (ai, audit, backup, cases, executor, functions, mask,
                        report as report_svc)

router = APIRouter(prefix="/api", tags=["executions"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def execution_out(db: Session, e: models.Execution, with_report=False) -> dict:
    out = {"id": e.id, "project_id": e.project_id, "batch_id": e.batch_id,
           "environment_id": e.environment_id,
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
def list_functions(project_id: int | None = None, db: Session = Depends(get_db)):
    """函数清单（内置+项目 functions/，重名项目优先标注；list_functions 工具同源）。"""
    repo = Path(_project(db, project_id).asset_repo_path) if project_id else None
    return functions.list_functions(repo)


@router.get("/projects/{pid}/functions")
def list_project_functions(pid: int, db: Session = Depends(get_db)):
    return functions.list_functions(Path(_project(db, pid).asset_repo_path))


@router.get("/backups")
def list_backups():
    """SQLite 每日自动备份清单（data/backups/）。"""
    return backup.list_backups()


@router.post("/backups")
def create_backup():
    return backup.run_backup(force=True)


def _run_execution(db: Session, project, env, case: dict, execution: models.Execution) -> dict:
    """跑一条用例并落报告/executions/audit（单条与批量共用，db 会话由调用方持有）。"""
    repo = Path(project.asset_repo_path)
    execution.status = "running"
    execution.started_at = datetime.now(timezone.utc)
    db.commit()
    env_cfg = executor.env_config(env)
    try:
        report = executor.run_case(repo, env_cfg, copy.deepcopy(case), execution.id)
    except Exception as e:  # 引擎异常也要落报告，不留 running 僵尸记录
        report = {"execution_id": execution.id, "api_case_id": execution.api_case_id,
                  "title": case.get("title", ""), "environment_id": env.id,
                  "environment_name": env.name, "status": "error", "failure_phase": None,
                  "message": f"执行引擎异常: {type(e).__name__} {e}", "steps": [],
                  "summary": {}, "duration_ms": 0}
    report["project_id"] = project.id
    report["batch_id"] = execution.batch_id
    folder = report_svc.write_report(project.id, execution.api_case_id, execution.id, report)
    execution.status = report["status"]
    execution.failure_phase = report.get("failure_phase")
    execution.finished_at = datetime.now(timezone.utc)
    execution.report_path = str(folder)
    execution.summary_json = json.dumps(
        {**report.get("summary", {}), "message": report.get("message"),
         "duration_ms": report.get("duration_ms"),
         "picked_accounts": report.get("picked_accounts") or {}},
        ensure_ascii=False)
    audit.add(db, project.id, "execute", "api_case", execution.api_case_id,
              file_path=str(folder),
              detail={"execution_id": execution.id, "batch_id": execution.batch_id,
                      "environment_id": env.id, "status": report["status"],
                      "picked_accounts": report.get("picked_accounts") or {}})
    db.commit()
    _send_webhook(env_cfg, execution, report)
    return report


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
    _run_execution(db, project, env, case, execution)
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


# ---------- M5 批量并发 ----------
def select_batch_cases(repo: Path, body: schemas.ExecutionBatchCreate) -> list[dict]:
    """按 ac_ids / fc_ids（覆盖该功能用例验证点的接口用例）/ tags（接口或功能用例标签）
    筛选，取并集去重；都不填则全部 active 接口用例。deprecated 不执行。"""
    acs = [a for a in cases.scan_api_cases(repo) if a.get("status") != "deprecated"]
    if not (body.ac_ids or body.fc_ids or body.tags):
        return acs
    known = {a["id"] for a in cases.scan_api_cases(repo)}
    unknown = [x for x in body.ac_ids if x not in known]
    if unknown:
        raise HTTPException(400, f"接口用例不存在: {', '.join(unknown)}")
    fcs = cases.scan_functional_cases(repo)
    known_fc = {f["id"] for f in fcs}
    unknown_fc = [x for x in body.fc_ids if x not in known_fc]
    if unknown_fc:
        raise HTTPException(400, f"功能用例不存在: {', '.join(unknown_fc)}")
    fc_by_tag = {f["id"] for f in fcs if set(f.get("tags") or []) & set(body.tags)}
    wanted_fc = set(body.fc_ids) | fc_by_tag
    selected = []
    for ac in acs:
        covers_fc = {str(c.get("point", "")).rsplit("-V", 1)[0]
                     for c in ac.get("covers") or []}
        if ac["id"] in body.ac_ids or covers_fc & wanted_fc \
                or set(ac.get("tags") or []) & set(body.tags):
            selected.append(ac)
    return selected


def batch_out(db: Session, batch: models.ExecutionBatch, with_executions=True) -> dict:
    executions = (db.query(models.Execution).filter_by(batch_id=batch.id)
                  .order_by(models.Execution.id).all())
    counts = {s: sum(e.status == s for e in executions)
              for s in ("passed", "failed", "error", "skipped", "running", "queued")}
    finished = counts["passed"] + counts["failed"] + counts["error"] + counts["skipped"]
    out = {"id": batch.id, "project_id": batch.project_id,
           "environment_id": batch.environment_id, "status": batch.status,
           "trigger_type": batch.trigger_type,
           "filter": json.loads(batch.filter_json or "{}"),
           "total_count": batch.total_count, "finished_count": finished,
           "progress_percent": round(finished * 100 / batch.total_count) if batch.total_count else 100,
           "counts": counts,
           "passed_count": counts["passed"],
           "failed_count": counts["failed"] + counts["error"],
           "skipped_count": counts["skipped"],
           "started_at": batch.started_at.isoformat() if batch.started_at else None,
           "finished_at": batch.finished_at.isoformat() if batch.finished_at else None}
    if with_executions:
        out["executions"] = [execution_out(db, e) for e in executions]
        # 按功能用例聚合汇总（covers 验证点 -> FC）
        project = db.get(models.Project, batch.project_id)
        ac_map = {a["id"]: a for a in cases.scan_api_cases(Path(project.asset_repo_path))} \
            if project else {}
        by_fc: dict[str, dict] = {}
        for e in executions:
            ac = ac_map.get(e.api_case_id) or {}
            fc_ids = sorted({str(c.get("point", "")).rsplit("-V", 1)[0]
                             for c in ac.get("covers") or []}) or ["（无覆盖声明）"]
            for fc_id in fc_ids:
                item = by_fc.setdefault(fc_id, {"fc_id": fc_id, "total": 0, "passed": 0,
                                                "failed": 0, "skipped": 0, "running": 0})
                item["total"] += 1
                if e.status == "passed":
                    item["passed"] += 1
                elif e.status in ("failed", "error"):
                    item["failed"] += 1
                elif e.status == "skipped":
                    item["skipped"] += 1
                else:
                    item["running"] += 1
        for item in by_fc.values():
            item["status"] = "failed" if item["failed"] else \
                "running" if item["running"] else "passed"
        out["by_functional_case"] = sorted(by_fc.values(), key=lambda x: x["fc_id"])
    return mask.mask_value(out)


def _run_batch(batch_id: int, case_ids: list[str], concurrency: int):
    """后台线程池并发执行；每条用例独立 DB 会话，账号租约保证不串号。"""
    def worker(execution_id: int, ac_id: str):
        db = SessionLocal()
        try:
            execution = db.get(models.Execution, execution_id)
            project = db.get(models.Project, execution.project_id)
            env = db.get(models.Environment, execution.environment_id)
            repo = Path(project.asset_repo_path)
            case = next(c for c in cases.scan_api_cases(repo) if c["id"] == ac_id)
            case.pop("raw_yaml", None)
            _run_execution(db, project, env, case, execution)
        except Exception as e:
            try:
                execution = db.get(models.Execution, execution_id)
                if execution and execution.status in ("queued", "running"):
                    execution.status = "error"
                    execution.finished_at = datetime.now(timezone.utc)
                    execution.summary_json = json.dumps(
                        {"message": f"批量执行异常: {type(e).__name__} {e}"}, ensure_ascii=False)
                    db.commit()
            except Exception:
                db.rollback()
        finally:
            db.close()

    db = SessionLocal()
    try:
        execution_ids = [e.id for e in db.query(models.Execution)
                         .filter_by(batch_id=batch_id).order_by(models.Execution.id)]
    finally:
        db.close()
    with ThreadPoolExecutor(max_workers=concurrency,
                            thread_name_prefix=f"qa-batch-{batch_id}") as pool:
        list(pool.map(lambda pair: worker(*pair), zip(execution_ids, case_ids)))
    db = SessionLocal()
    try:
        batch = db.get(models.ExecutionBatch, batch_id)
        executions = db.query(models.Execution).filter_by(batch_id=batch_id).all()
        batch.passed_count = sum(e.status == "passed" for e in executions)
        batch.failed_count = sum(e.status in ("failed", "error") for e in executions)
        batch.skipped_count = sum(e.status == "skipped" for e in executions)
        batch.status = "completed"
        batch.finished_at = datetime.now(timezone.utc)
        audit.add(db, batch.project_id, "execution_batch_complete", "execution_batch",
                  batch.id, detail={"total": batch.total_count,
                                    "passed": batch.passed_count,
                                    "failed": batch.failed_count,
                                    "skipped": batch.skipped_count})
        db.commit()
    finally:
        db.close()


@router.post("/projects/{pid}/execution-batches", status_code=202)
def create_batch(pid: int, body: schemas.ExecutionBatchCreate, db: Session = Depends(get_db)):
    """创建批量执行：立即返回批次（202），后台并发跑，GET 批次查进度/汇总。"""
    project = _project(db, pid)
    env = db.get(models.Environment, body.environment_id)
    if not env or env.project_id != pid:
        raise HTTPException(404, "环境不存在")
    if not 1 <= body.concurrency <= 20:
        raise HTTPException(422, "concurrency 必须在 1-20 之间")
    selected = select_batch_cases(Path(project.asset_repo_path), body)
    if not selected:
        raise HTTPException(400, "筛选结果为空，没有可执行的接口用例")
    batch = models.ExecutionBatch(
        project_id=pid, environment_id=env.id, trigger_type="manual",
        filter_json=json.dumps({"ac_ids": body.ac_ids, "fc_ids": body.fc_ids,
                                "tags": body.tags, "concurrency": body.concurrency,
                                "selected_ac_ids": [a["id"] for a in selected]},
                               ensure_ascii=False),
        total_count=len(selected), status="running")
    db.add(batch)
    db.commit()
    db.refresh(batch)
    for ac in selected:
        db.add(models.Execution(project_id=pid, batch_id=batch.id, environment_id=env.id,
                                api_case_id=ac["id"], status="queued",
                                trigger_type="batch"))
    audit.add(db, pid, "execution_batch_create", "execution_batch", batch.id,
              detail={"environment_id": env.id, "concurrency": body.concurrency,
                      "ac_ids": [a["id"] for a in selected]})
    db.commit()
    threading.Thread(target=_run_batch,
                     args=(batch.id, [a["id"] for a in selected], body.concurrency),
                     daemon=True, name=f"qa-batch-{batch.id}").start()
    db.refresh(batch)
    return batch_out(db, batch)


@router.get("/projects/{pid}/execution-batches")
def list_batches(pid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    rows = (db.query(models.ExecutionBatch).filter_by(project_id=pid)
            .order_by(models.ExecutionBatch.id.desc()).limit(50))
    return [batch_out(db, b, with_executions=False) for b in rows]


@router.get("/projects/{pid}/execution-batches/{bid}")
def get_batch(pid: int, bid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    batch = db.get(models.ExecutionBatch, bid)
    if not batch or batch.project_id != pid:
        raise HTTPException(404, "批次不存在")
    return batch_out(db, batch)


@router.get("/execution-batches/{bid}")
def get_batch_global(bid: int, db: Session = Depends(get_db)):
    batch = db.get(models.ExecutionBatch, bid)
    if not batch:
        raise HTTPException(404, "批次不存在")
    return batch_out(db, batch)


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
    audit.add(db, e.project_id, "analyze_execution", "execution", e.id,
              detail={"category": analysis.get("category")})
    db.commit()
    return {**analysis, "tool_calls": tool_calls}
