from __future__ import annotations
"""执行 API（M3+M5）：单条执行、批量并发 execution_batches、报告、AI 失败分析、函数清单。

单条同步跑完返回；批量按 ac_ids/fc_ids/tags 筛选、并发数可配，后台线程池执行，
批次进度/汇总 API 供前端轮询。报告写 data/reports/ 不进 Git，内容已脱敏。
账号池正式租约保证并发不串号（functions.pick_account）。
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import SessionLocal, get_db
from ..services import (ai, audit, backup, batches, cases, executor, functions, mask,
                        notify, report as report_svc, scheduler)
from ..services.batches import _run_batch, _run_execution, select_batch_cases, start_batch  # noqa: F401 兼容旧引用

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


@router.post("/backups/{filename}/restore")
def restore_backup(filename: str, body: dict):
    """恢复备份（须 confirm=true）：恢复前自动快照当前库。"""
    if not (body or {}).get("confirm"):
        raise HTTPException(400, "恢复备份会覆盖当前运行时数据，需 confirm=true 确认")
    try:
        return backup.restore_backup(filename)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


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
    if case.get("parse_error"):
        raise HTTPException(400, f"接口用例文件解析失败，先修文件: {case['parse_error']}")
    if case.get("status") == "deprecated":
        raise HTTPException(
            400, f"接口用例 {body.api_case_id} 已 deprecated，不能执行"
                 "（如需执行先把 status 改回 active）")
    case.pop("raw_yaml", None)
    execution = models.Execution(project_id=pid, environment_id=env.id,
                                 api_case_id=body.api_case_id, status="running")
    db.add(execution)
    db.commit()
    db.refresh(execution)
    _run_execution(db, project, env, case, execution)
    db.refresh(execution)
    return execution_out(db, execution, with_report=True)



# ---------- M5 批量并发 / M6 CI·定时·通知 ----------
def batch_out(db: Session, batch: models.ExecutionBatch, with_executions=True) -> dict:
    executions = (db.query(models.Execution).filter_by(batch_id=batch.id)
                  .order_by(models.Execution.id).all())
    counts = {s: sum(e.status == s for e in executions)
              for s in ("passed", "failed", "error", "skipped", "running", "queued")}
    finished = counts["passed"] + counts["failed"] + counts["error"] + counts["skipped"]
    out = {"id": batch.id, "project_id": batch.project_id,
           "environment_id": batch.environment_id, "status": batch.status,
           "trigger_type": batch.trigger_type, "schedule_id": batch.schedule_id,
           "callback_url": mask.mask_url(batch.callback_url) if batch.callback_url else None,
           "callback_status": batch.callback_status, "callback_error": batch.callback_error,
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


@router.post("/projects/{pid}/execution-batches", status_code=202)
def create_batch(pid: int, body: schemas.ExecutionBatchCreate, db: Session = Depends(get_db)):
    """创建批量执行（手动/CI）：trigger_type=ci + callback_url 时完成后回调结果摘要。"""
    project = _project(db, pid)
    env = db.get(models.Environment, body.environment_id)
    if not env or env.project_id != pid:
        raise HTTPException(404, "环境不存在")
    trigger = body.trigger_type if body.trigger_type in ("manual", "ci") else "manual"
    batch = start_batch(db, project, env, body, trigger_type=trigger)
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


@router.post("/execution-batches/{bid}/cancel")
def cancel_batch(bid: int, db: Session = Depends(get_db)):
    """取消批次：未开始的用例标 cancelled，运行中的在步骤检查点停（teardown 照跑）。"""
    batch = db.get(models.ExecutionBatch, bid)
    if not batch:
        raise HTTPException(404, "批次不存在")
    if batch.status != "running":
        raise HTTPException(409, f"批次状态 {batch.status}，不可取消")
    if not batches.cancel_batch(bid):
        raise HTTPException(409, "批次不在本进程运行中（可能已结束或后端重启过）")
    return {"batch_id": bid, "cancelling": True}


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


# ---------- M6 定时回归 / 通知记录 ----------
def schedule_out(sch: models.Schedule) -> dict:
    f = json.loads(sch.filter_json or "{}")
    return {"id": sch.id, "project_id": sch.project_id,
            "environment_id": sch.environment_id, "name": sch.name,
            "cron_expr": sch.cron_expr, "interval_seconds": sch.interval_seconds,
            "enabled": bool(sch.enabled), **{k: f.get(k) for k in
                                             ("ac_ids", "fc_ids", "tags", "concurrency")},
            "last_run_at": sch.last_run_at.isoformat() if sch.last_run_at else None,
            "next_run_at": sch.next_run_at.isoformat() if sch.next_run_at else None,
            "last_batch_id": sch.last_batch_id}


def _validate_schedule(body):
    if bool(body.cron_expr) == bool(body.interval_seconds):
        raise HTTPException(422, "cron_expr 与 interval_seconds 二选一")
    if body.cron_expr:
        try:
            scheduler.validate_cron(body.cron_expr)
        except ValueError as e:
            raise HTTPException(422, str(e))
    if body.interval_seconds and body.interval_seconds < 3:
        raise HTTPException(422, "interval_seconds 最小 3 秒")


@router.get("/projects/{pid}/schedules")
def list_schedules(pid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    return [schedule_out(s) for s in db.query(models.Schedule)
            .filter_by(project_id=pid).order_by(models.Schedule.id.desc())]


@router.post("/projects/{pid}/schedules")
def create_schedule(pid: int, body: schemas.ScheduleCreate, db: Session = Depends(get_db)):
    """定时回归配置：环境/项目级，cron 或 interval，后台调度线程到点触发批次。"""
    _project(db, pid)
    env = db.get(models.Environment, body.environment_id)
    if not env or env.project_id != pid:
        raise HTTPException(404, "环境不存在")
    _validate_schedule(body)
    sch = models.Schedule(
        project_id=pid, environment_id=env.id, name=body.name,
        cron_expr=body.cron_expr, interval_seconds=body.interval_seconds,
        enabled=body.enabled,
        filter_json=json.dumps({"ac_ids": body.ac_ids, "fc_ids": body.fc_ids,
                                "tags": body.tags, "concurrency": body.concurrency},
                               ensure_ascii=False))
    sch.next_run_at = scheduler.compute_next(sch).replace(tzinfo=None) if body.enabled else None
    db.add(sch)
    db.commit()
    db.refresh(sch)
    audit.add(db, pid, "create_schedule", "schedule", sch.id,
              detail={"cron_expr": body.cron_expr, "interval_seconds": body.interval_seconds})
    db.commit()
    return schedule_out(sch)


def _schedule(db, pid, sid):
    sch = db.get(models.Schedule, sid)
    if not sch or sch.project_id != pid:
        raise HTTPException(404, "定时任务不存在")
    return sch


@router.put("/projects/{pid}/schedules/{sid}")
def update_schedule(pid: int, sid: int, body: schemas.ScheduleUpdate,
                    db: Session = Depends(get_db)):
    sch = _schedule(db, pid, sid)
    if body.enabled:
        env = db.get(models.Environment, sch.environment_id)
        if not env or env.project_id != pid:
            raise HTTPException(409, "该定时任务引用的环境已被删除，不能启用；"
                                     "请删除此定时任务或新建引用现存环境的定时任务")
    if body.name is not None:
        sch.name = body.name
    if body.cron_expr is not None or body.interval_seconds is not None:
        sch.cron_expr, sch.interval_seconds = body.cron_expr, body.interval_seconds
        _validate_schedule(sch)
    f = json.loads(sch.filter_json or "{}")
    for k in ("ac_ids", "fc_ids", "tags", "concurrency"):
        if getattr(body, k) is not None:
            f[k] = getattr(body, k)
    sch.filter_json = json.dumps(f, ensure_ascii=False)
    if body.enabled is not None:
        sch.enabled = body.enabled
    sch.next_run_at = scheduler.compute_next(sch).replace(tzinfo=None) if sch.enabled else None
    db.commit()
    db.refresh(sch)
    return schedule_out(sch)


@router.delete("/projects/{pid}/schedules/{sid}")
def delete_schedule(pid: int, sid: int, db: Session = Depends(get_db)):
    sch = _schedule(db, pid, sid)
    db.delete(sch)
    audit.add(db, pid, "delete_schedule", "schedule", sid)
    db.commit()
    return {"ok": True}


@router.post("/projects/{pid}/schedules/{sid}/run-now", status_code=202)
def run_schedule_now(pid: int, sid: int, db: Session = Depends(get_db)):
    """立即触发一次定时回归（trigger_type=schedule）。"""
    project = _project(db, pid)
    sch = _schedule(db, pid, sid)
    env = db.get(models.Environment, sch.environment_id)
    if not env or env.project_id != pid:
        raise HTTPException(409, "该定时任务引用的环境已被删除，不能触发；"
                                 "请删除此定时任务或新建引用现存环境的定时任务")
    f = json.loads(sch.filter_json or "{}")
    body = schemas.ExecutionBatchCreate(
        environment_id=env.id, concurrency=f.get("concurrency", 2),
        ac_ids=f.get("ac_ids", []), fc_ids=f.get("fc_ids", []), tags=f.get("tags", []),
        trigger_type="schedule")
    batch = start_batch(db, project, env, body, trigger_type="schedule", schedule_id=sch.id)
    sch.last_batch_id = batch.id
    sch.last_run_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return batch_out(db, batch)


@router.get("/projects/{pid}/notifications")
def list_notifications(pid: int, db: Session = Depends(get_db)):
    """Webhook/回调发送记录（失败原因可查，不含敏感数据）。"""
    _project(db, pid)
    rows = (db.query(models.NotificationLog).filter_by(project_id=pid)
            .order_by(models.NotificationLog.id.desc()).limit(100))
    return [notify.log_out(r) for r in rows]
