from __future__ import annotations
"""批量执行服务：单条执行落报告、选集、后台并发批次（路由/定时/任务 Agent 共用）。"""
import copy
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import SessionLocal
from . import audit, cases, executor, notify, report as report_svc


_cancel_events: dict[int, threading.Event] = {}


def cancel_batch(batch_id: int) -> bool:
    ev = _cancel_events.get(batch_id)
    if ev is None:
        return False
    ev.set()
    return True


def _run_execution(db: Session, project, env, case: dict, execution: models.Execution,
                   notify_single: bool = True, login_cache=None, cancel_event=None) -> dict:
    """跑一条用例并落报告/executions/audit（单条与批量共用，db 会话由调用方持有）。"""
    repo = Path(project.asset_repo_path)
    execution.status = "running"
    execution.started_at = datetime.now(timezone.utc)
    db.commit()
    env_cfg = executor.env_config(env)
    try:
        report = executor.run_case(repo, env_cfg, copy.deepcopy(case), execution.id,
                                   login_cache=login_cache, cancel_event=cancel_event)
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
    if notify_single:
        notify.notify_execution(db, execution, env, report)
    return report



def select_batch_cases(repo: Path, body: schemas.ExecutionBatchCreate,
                       excluded_out: list | None = None) -> list[dict]:
    """按 ac_ids / fc_ids（覆盖该功能用例验证点的接口用例）/ tags（接口或功能用例标签）
    筛选，取并集去重；都不填则全部 active 接口用例。

    deprecated 不执行：ac_ids 显式点名的直接报错（不静默丢弃，让调用方知道没跑）；
    tags/fc/全量筛选时排除，并把被排除的 id 写入 excluded_out 供批次记录可见。"""
    all_acs = cases.scan_api_cases(repo)
    acs = [a for a in all_acs if a.get("status") != "deprecated"]
    deprecated_ids = {a["id"] for a in all_acs if a.get("status") == "deprecated"}
    if not (body.ac_ids or body.fc_ids or body.tags):
        if excluded_out is not None:
            excluded_out.extend(sorted(deprecated_ids))
        return acs
    known = {a["id"] for a in all_acs}
    unknown = [x for x in body.ac_ids if x not in known]
    if unknown:
        raise HTTPException(400, f"接口用例不存在: {', '.join(unknown)}")
    named_deprecated = [x for x in body.ac_ids if x in deprecated_ids]
    if named_deprecated:
        raise HTTPException(
            400, f"接口用例已 deprecated，不能执行: {', '.join(named_deprecated)}"
                 "（如需执行先把 status 改回 active，或从 ac_ids 中移除）")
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
    if excluded_out is not None and deprecated_ids:
        # 本会被 tags/fc 筛中、但因 deprecated 排除的，记录下来批次里可见
        for ac in all_acs:
            if ac["id"] not in deprecated_ids:
                continue
            covers_fc = {str(c.get("point", "")).rsplit("-V", 1)[0]
                         for c in ac.get("covers") or []}
            if covers_fc & wanted_fc or set(ac.get("tags") or []) & set(body.tags):
                excluded_out.append(ac["id"])
    return selected



def _run_batch(batch_id: int, case_ids: list[str], concurrency: int):
    """后台线程池并发执行；每条用例独立 DB 会话，账号租约保证不串号。"""
    login_cache = executor.LoginCache()  # 整批共享：同账号登录前置只登一次
    cancel_event = threading.Event()
    _cancel_events[batch_id] = cancel_event
    def worker(execution_id: int, ac_id: str):
        db = SessionLocal()
        try:
            execution = db.get(models.Execution, execution_id)
            project = db.get(models.Project, execution.project_id)
            env = db.get(models.Environment, execution.environment_id)
            repo = Path(project.asset_repo_path)
            case = next(c for c in cases.scan_api_cases(repo) if c["id"] == ac_id)
            case.pop("raw_yaml", None)
            if cancel_event.is_set():
                execution.status = "cancelled"
                execution.finished_at = datetime.now(timezone.utc)
                execution.summary_json = json.dumps({"message": "批次已取消，未执行"},
                                                    ensure_ascii=False)
                db.commit()
                return
            _run_execution(db, project, env, case, execution, notify_single=False,
                           login_cache=login_cache, cancel_event=cancel_event)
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
        batch.skipped_count = sum(e.status in ("skipped", "cancelled") for e in executions)
        batch.status = "cancelled" if cancel_event.is_set() else "completed"
        batch.finished_at = datetime.now(timezone.utc)
        audit.add(db, batch.project_id, "execution_batch_complete", "execution_batch",
                  batch.id, detail={"total": batch.total_count,
                                    "passed": batch.passed_count,
                                    "failed": batch.failed_count,
                                    "skipped": batch.skipped_count})
        db.commit()
        # M6：CI callback 回调 + 批次失败企微/飞书 Webhook 摘要（失败记录不阻塞）
        env = db.get(models.Environment, batch.environment_id)
        if batch.callback_url:
            result = notify.send(
                db, batch.project_id, batch.callback_url,
                f"qa-work 批次 #{batch.id} 完成", [],
                summary=notify.batch_summary(batch, executions),
                batch_id=batch.id, channel="callback")
            batch.callback_status = result["status"]
            batch.callback_error = result["error"]
            db.commit()
        notify.notify_batch(db, batch, env)
    finally:
        db.close()
        _cancel_events.pop(batch_id, None)


def start_batch(db: Session, project, env, body: schemas.ExecutionBatchCreate,
                trigger_type: str = "manual", schedule_id: int | None = None):
    """创建并启动批次（手动/CI/定时共用）：202 后台并发，完成后 callback+Webhook。"""
    pid = project.id
    if not 1 <= body.concurrency <= 20:
        raise HTTPException(422, "concurrency 必须在 1-20 之间")
    excluded_deprecated: list[str] = []
    selected = select_batch_cases(Path(project.asset_repo_path), body,
                                  excluded_out=excluded_deprecated)
    if not selected:
        hint = (f"（{', '.join(excluded_deprecated)} 已 deprecated 被排除）"
                if excluded_deprecated else "")
        raise HTTPException(400, f"筛选结果为空，没有可执行的接口用例{hint}")
    batch = models.ExecutionBatch(
        project_id=pid, environment_id=env.id, trigger_type=trigger_type,
        callback_url=body.callback_url, schedule_id=schedule_id,
        filter_json=json.dumps({"ac_ids": body.ac_ids, "fc_ids": body.fc_ids,
                                "tags": body.tags, "concurrency": body.concurrency,
                                "selected_ac_ids": [a["id"] for a in selected],
                                "excluded_deprecated_ac_ids": excluded_deprecated},
                               ensure_ascii=False),
        total_count=len(selected), status="running")
    db.add(batch)
    db.commit()
    db.refresh(batch)
    for ac in selected:
        db.add(models.Execution(project_id=pid, batch_id=batch.id, environment_id=env.id,
                                api_case_id=ac["id"], status="queued",
                                trigger_type=trigger_type))
    audit.add(db, pid, "execution_batch_create", "execution_batch", batch.id,
              detail={"environment_id": env.id, "concurrency": body.concurrency,
                      "trigger_type": trigger_type, "schedule_id": schedule_id,
                      "callback": bool(body.callback_url),
                      "ac_ids": [a["id"] for a in selected]})
    db.commit()
    threading.Thread(target=_run_batch,
                     args=(batch.id, [a["id"] for a in selected], body.concurrency),
                     daemon=True, name=f"qa-batch-{batch.id}").start()
    db.refresh(batch)
    return batch


