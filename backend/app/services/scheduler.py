from __future__ import annotations
"""定时回归调度（M6）：后台线程每 2 秒扫 schedules，到点触发 execution_batches。

支持 interval_seconds（短间隔验收可用）与 5 段 cron（分 时 日 月 周，
支持 *、*/n、a-b、a,b）。上一批还在跑则跳过本轮，避免堆积。
"""
import json
import threading
import time
from datetime import datetime, timedelta, timezone

from .. import models, schemas
from ..db import SessionLocal

_started = False


def _field_values(expr: str, lo: int, hi: int) -> set[int]:
    out = set()
    for part in expr.split(","):
        part = part.strip()
        if "/" in part:
            base, step = part.split("/", 1)
            step = int(step)
        else:
            base, step = part, 1
        if base in ("*", ""):
            start, end = lo, hi
        elif "-" in base:
            a, b = base.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = end = int(base)
        out.update(range(start, end + 1, step))
    return {v for v in out if lo <= v <= hi}


def validate_cron(expr: str) -> None:
    parts = (expr or "").split()
    if len(parts) != 5:
        raise ValueError("cron 必须是 5 段：分 时 日 月 周（如 0 2 * * * 每天凌晨2点）")
    for part, lo, hi in zip(parts, (0, 0, 1, 1, 0), (59, 23, 31, 12, 7)):
        if not _field_values(part, lo, hi):
            raise ValueError(f"cron 字段不合法: {part}")


def next_cron(expr: str, after: datetime) -> datetime:
    validate_cron(expr)
    minute, hour, dom, month, dow = expr.split()
    minutes = _field_values(minute, 0, 59)
    hours = _field_values(hour, 0, 23)
    doms = _field_values(dom, 1, 31)
    months = _field_values(month, 1, 12)
    dows = {0 if d == 7 else d for d in _field_values(dow, 0, 7)}  # cron 周日 0/7
    t = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
    for _ in range(366 * 24 * 60):
        cron_dow = (t.weekday() + 1) % 7  # Mon=1 ... Sun=0
        if (t.minute in minutes and t.hour in hours and t.day in doms
                and t.month in months and cron_dow in dows):
            return t
        t += timedelta(minutes=1)
    raise ValueError(f"cron 一年内无触发时间: {expr}")


def compute_next(schedule, after: datetime | None = None) -> datetime:
    after = after or datetime.now(timezone.utc)
    if schedule.cron_expr:
        # cron 按本地时间语义计算（容器/用户时区），存 UTC naive 与其他表一致用 aware
        local = after.astimezone()
        nxt_local = next_cron(schedule.cron_expr, local.replace(tzinfo=None))
        return nxt_local.replace(tzinfo=local.tzinfo).astimezone(timezone.utc)
    return after + timedelta(seconds=max(3, schedule.interval_seconds or 3600))


def _tick():
    from .batches import start_batch
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        due = (db.query(models.Schedule)
               .filter(models.Schedule.enabled.is_(True),
                       models.Schedule.next_run_at.isnot(None),
                       models.Schedule.next_run_at <= now.replace(tzinfo=None))
               .all())
        for sch in due:
            last = db.get(models.ExecutionBatch, sch.last_batch_id) if sch.last_batch_id else None
            sch.next_run_at = compute_next(sch, now).replace(tzinfo=None)
            if last and last.status == "running":
                db.commit()
                continue  # 上一批未跑完，跳过本轮
            project = db.get(models.Project, sch.project_id)
            env = db.get(models.Environment, sch.environment_id)
            if not project or not env:
                # 环境/项目已删：停用并留审计，不静默消失、不换环境执行
                sch.enabled = False
                sch.next_run_at = None
                from . import audit
                audit.add(db, sch.project_id, "schedule_disabled_missing_env",
                          "schedule", sch.id,
                          detail={"name": sch.name, "environment_id": sch.environment_id})
                db.commit()
                continue
            f = json.loads(sch.filter_json or "{}")
            body = schemas.ExecutionBatchCreate(
                environment_id=env.id, concurrency=f.get("concurrency", 2),
                ac_ids=f.get("ac_ids", []), fc_ids=f.get("fc_ids", []),
                tags=f.get("tags", []), trigger_type="schedule")
            try:
                batch = start_batch(db, project, env, body, trigger_type="schedule",
                                    schedule_id=sch.id)
                sch.last_batch_id = batch.id
            except Exception:
                pass  # 筛选为空等：本轮跳过，next_run 已推进
            sch.last_run_at = now.replace(tzinfo=None)
            db.commit()
    finally:
        db.close()


def start_scheduler():
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            try:
                _tick()
            except Exception:
                pass
            time.sleep(2)

    threading.Thread(target=loop, daemon=True, name="qa-scheduler").start()
