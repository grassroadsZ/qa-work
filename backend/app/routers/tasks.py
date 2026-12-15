from __future__ import annotations
"""通用任务 API（方案 §6.2）：状态轮询/确认/取消/重试/跳过/报告。"""
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..services import tasks as task_svc

router = APIRouter(prefix="/api", tags=["tasks"])


def _task(db, tid):
    task = db.get(models.TaskRun, tid)
    if not task:
        raise HTTPException(404, "任务不存在")
    return task


@router.get("/projects/{pid}/tasks")
def list_tasks(pid: int, db: Session = Depends(get_db)):
    if not db.get(models.Project, pid):
        raise HTTPException(404, "项目不存在")
    rows = db.query(models.TaskRun).filter_by(project_id=pid) \
        .order_by(models.TaskRun.id.desc()).limit(50)
    return [task_svc.task_out(db, t) for t in rows]


@router.get("/conversations/{cid}/task")
def conversation_task(cid: int, db: Session = Depends(get_db)):
    task = task_svc.latest_task(db, cid)
    return task_svc.task_out(db, task) if task else None


@router.get("/tasks/{tid}")
def get_task(tid: int, db: Session = Depends(get_db)):
    return task_svc.task_out(db, _task(db, tid))


@router.post("/tasks/{tid}/confirm")
async def confirm_task(tid: int, body: schemas.TaskConfirm | None = None,
                       db: Session = Depends(get_db)):
    task = _task(db, tid)
    try:
        task_svc.confirm_task(db, task, body or schemas.TaskConfirm())
    except ValueError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return task_svc.task_out(db, task)


@router.post("/tasks/{tid}/cancel")
def cancel_task(tid: int, db: Session = Depends(get_db)):
    task = _task(db, tid)
    try:
        task_svc.cancel_task(db, task)
    except ValueError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return task_svc.task_out(db, task)


@router.post("/tasks/{tid}/steps/{step_key}/retry")
async def retry_step(tid: int, step_key: str, db: Session = Depends(get_db)):
    task = _task(db, tid)
    try:
        task_svc.retry_step(db, task, step_key)
    except ValueError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return task_svc.task_out(db, task)


@router.post("/tasks/{tid}/steps/{step_key}/skip")
async def skip_step(tid: int, step_key: str, db: Session = Depends(get_db)):
    task = _task(db, tid)
    try:
        task_svc.skip_step(db, task, step_key)
    except ValueError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return task_svc.task_out(db, task)


@router.get("/tasks/{tid}/report")
def task_report(tid: int, page: int = 1, page_size: int = 50,
                status: str = "", category: str = "", db: Session = Depends(get_db)):
    """巡检报告详情：失败清单分页（可按 status/category 过滤）；无巡检步骤回步骤结果。"""
    task = _task(db, tid)
    out = task_svc.task_out(db, task)
    for step in out["steps"]:
        report_path = (step.get("result") or {}).get("report_path")
        if step["tool"] == "inspect_apis" and report_path and Path(report_path).exists():
            report = json.loads(Path(report_path).read_text(encoding="utf-8"))
            results = report.get("results") or []
            if status:
                results = [r for r in results if r["status"] == status]
            if category:
                results = [r for r in results if r["category"] == category]
            size = max(1, min(page_size, 50))
            page = max(1, page)
            return {"task_id": tid, "kind": "inspection",
                    "total": report.get("total"), "passed": report.get("passed"),
                    "failed": report.get("failed"), "skipped": report.get("skipped"),
                    "by_category": report.get("by_category"),
                    "environment_name": report.get("environment_name"),
                    "report_path": report_path,
                    "items_total": len(results), "page": page, "page_size": size,
                    "items": results[(page - 1) * size: page * size]}
    return {"task_id": tid, "kind": "task", "status": task.status,
            "result_summary": task.result_summary, "steps": out["steps"]}
