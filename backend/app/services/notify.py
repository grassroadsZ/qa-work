from __future__ import annotations
"""企微/飞书 Webhook 通知 + CI 回调（M6）：只发摘要，不含敏感数据。

webhook_url 按域名区分格式：qyapi.weixin.qq.com → 企业微信 markdown；
open.feishu.cn / larksuite → 飞书 interactive 卡片；其他 → 通用 JSON 摘要。
发送失败记 notification_logs，不阻塞执行/批次结论。
"""
import json
from datetime import datetime, timezone

import httpx

from .. import models
from . import mask


def channel_of(url: str) -> str:
    u = (url or "").lower()
    if "qyapi.weixin.qq.com" in u or "weixin" in u:
        return "wecom"
    if "feishu" in u or "larksuite" in u:
        return "feishu"
    return "generic"


def format_payload(channel: str, title: str, lines: list[str], summary: dict) -> dict:
    text = title + "\n" + "\n".join(lines)
    if channel == "wecom":
        return {"msgtype": "markdown",
                "markdown": {"content": f"## {title}\n" + "\n".join(f"> {ln}" for ln in lines)}}
    if channel == "feishu":
        return {"msg_type": "interactive",
                "card": {"header": {"title": {"tag": "plain_text", "content": title},
                                    "template": "red" if summary.get("failed_count") else "green"},
                         "elements": [{"tag": "markdown",
                                       "content": "\n".join(lines)}]}}
    return {"type": "qa-work-notification", "title": title, "text": text, **summary}


def _post(url: str, payload: dict) -> tuple[bool, str]:
    try:
        from .executor import expand_env
        r = httpx.Client(trust_env=False).post(
            expand_env(url), json=mask.mask_value(payload), timeout=5)
        if r.status_code >= 400:
            return False, f"HTTP {r.status_code}: {r.text[:200]}"
        return True, ""
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def send(db, project_id: int, url: str, title: str, lines: list[str],
         summary: dict | None = None, batch_id=None, execution_id=None,
         channel: str | None = None) -> dict:
    """发一条通知/回调并落记录；失败不抛异常。"""
    summary = summary or {}
    channel = channel or channel_of(url)
    if channel == "callback":
        payload = {"type": "qa-work-batch-callback", **summary}
    else:
        payload = format_payload(channel, title, lines, summary)
    ok, error = _post(url, payload)
    log = models.NotificationLog(
        project_id=project_id, batch_id=batch_id, execution_id=execution_id,
        channel=channel, url_masked=mask.mask_url(url),
        status="sent" if ok else "failed", error=error or None,
        summary=json.dumps(mask.mask_value(summary), ensure_ascii=False)[:1000])
    db.add(log)
    db.commit()
    return {"channel": channel, "status": log.status, "error": error or None,
            "log_id": log.id}


def batch_summary(batch, executions: list) -> dict:
    return {"batch_id": batch.id, "project_id": batch.project_id,
            "environment_id": batch.environment_id, "status": batch.status,
            "trigger_type": batch.trigger_type, "schedule_id": batch.schedule_id,
            "total_count": batch.total_count, "passed_count": batch.passed_count,
            "failed_count": batch.failed_count, "skipped_count": batch.skipped_count,
            "finished_at": batch.finished_at.isoformat() if batch.finished_at else
            datetime.now(timezone.utc).isoformat(),
            "executions": [{"id": e.id, "api_case_id": e.api_case_id, "status": e.status,
                            "failure_phase": e.failure_phase,
                            "report_url": f"/reports/{e.id}"} for e in executions]}


def notify_batch(db, batch, env) -> dict | None:
    """批次失败发 Webhook 摘要（环境 webhook_url）；全过不打扰。"""
    if not env or not env.webhook_url or not batch.failed_count:
        return None
    executions = db.query(models.Execution).filter_by(batch_id=batch.id).all()
    failed = [e for e in executions if e.status in ("failed", "error")]
    lines = [f"批次 #{batch.id}（{batch.trigger_type}）共 {batch.total_count} 条："
             f"通过 {batch.passed_count}，失败 {batch.failed_count}，跳过 {batch.skipped_count}",
             "失败用例：" + "、".join(f"{e.api_case_id}(#{e.id})" for e in failed[:10]),
             "报告：" + "、".join(f"/reports/{e.id}" for e in failed[:5])]
    return send(db, batch.project_id, env.webhook_url,
                f"qa-work 回归失败：批次 #{batch.id}", lines,
                summary=batch_summary(batch, executions), batch_id=batch.id)


def notify_execution(db, execution, env, report: dict) -> dict | None:
    """单条执行失败发 Webhook 摘要（不含请求/响应等敏感数据）。"""
    if not env or not env.webhook_url or execution.status not in ("failed", "error"):
        return None
    summary = {"execution_id": execution.id, "api_case_id": execution.api_case_id,
               "status": execution.status, "failure_phase": execution.failure_phase,
               "failed_count": 1, "report_url": f"/reports/{execution.id}"}
    lines = [f"用例 {execution.api_case_id} 执行 #{execution.id} {execution.status}"
             f"（失败阶段 {execution.failure_phase or '-'}）",
             f"报告：/reports/{execution.id}"]
    return send(db, execution.project_id, env.webhook_url,
                f"qa-work 用例失败：{execution.api_case_id}", lines,
                summary=summary, execution_id=execution.id)


def log_out(row: models.NotificationLog) -> dict:
    return {"id": row.id, "project_id": row.project_id, "batch_id": row.batch_id,
            "execution_id": row.execution_id, "channel": row.channel,
            "url_masked": row.url_masked, "status": row.status, "error": row.error,
            "summary": json.loads(row.summary or "{}"),
            "created_at": row.created_at.isoformat() if row.created_at else None}
