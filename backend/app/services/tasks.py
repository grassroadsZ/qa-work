from __future__ import annotations
"""通用任务 Agent 调度器（方案 §2.3/§4/§5）：计划落库 → 确认 → 后台协程逐步执行。

确定性步骤平台直接跑工具函数，模型步骤（summarize）才调任务 Agent；
生成类步骤内部复用专职 writer 链路产草案。删除/采纳/改配置无工具，
落盘只走草案。执行范围由平台展开计数，计划卡与确认门禁以平台计数为准。
"""
import asyncio
import json
import logging
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .. import models, schemas
from ..db import SessionLocal
from . import ai, audit, batches, cases, contract, contract_sync, executor
from . import drafts as draft_svc
from . import git_repo, inspection, mask, task_tools
from . import requirement_points as rp_svc

logger = logging.getLogger(__name__)

TOOL_KIND = {name: "readonly" for name in ai.READONLY_TOOLS}
TOOL_KIND.update({
    "inspect_apis": "execute", "run_api_cases": "execute", "rerun_failed": "execute",
    "sync_apifox": "execute", "detect_changes": "execute",
    "generate_functional_cases": "draft", "generate_api_cases": "draft",
    "generate_case_for_api": "draft", "summarize": "model",
})
# 步骤 args 白名单：模型不能注入确认标志等计划外字段
ALLOWED_ARGS = {
    "list_contracts": {"keyword", "service", "module", "method", "page"},
    "get_contract": {"api_key"}, "count_contracts": {"service", "module", "method"},
    "list_functional_cases": {"keyword", "page"}, "get_functional_case": {"fc_id"},
    "list_api_cases": {"keyword", "tag", "page"}, "get_api_case": {"ac_id"},
    "coverage_report": {"service", "module", "page"},
    "list_requirement_points": {"status", "page"},
    "search_knowledge": {"keyword"}, "search_requirements": {"keyword"},
    "list_environments": set(), "list_executions": {"status", "since", "page"},
    "get_report": {"execution_id"}, "list_impacts": {"status", "page"},
    "list_functions": set(),
    "inspect_apis": {"service", "module", "method", "methods", "keyword", "api_keys",
                     "environment_id", "concurrency", "login_case_id", "auth_headers"},
    "run_api_cases": {"ac_ids", "fc_ids", "tags", "environment_id", "concurrency"},
    "rerun_failed": {"since", "environment_id", "concurrency"},
    "sync_apifox": {"services"}, "detect_changes": set(),
    "generate_functional_cases": {"requirement_file", "requirement_text", "instruction"},
    "generate_api_cases": {"fc_ids", "fc_id", "instruction"},
    "generate_case_for_api": {"api_keys", "api_key", "failed_from_step", "instruction"},
    "summarize": {"instruction"},
}
ENV_TOOLS = {"inspect_apis", "run_api_cases", "rerun_failed"}
MAX_STEPS = 8
MAX_MODEL_CALLS = 20
MAX_TASK_SECONDS = 30 * 60
_cancel_events: dict[int, threading.Event] = {}
_running: set[int] = set()


def _now():
    return datetime.now(timezone.utc)


def _envs(db, project_id):
    return db.query(models.Environment).filter_by(project_id=project_id) \
        .order_by(models.Environment.id).all()


def _resolve_env(db, project, args):
    """环境解析：args 指定 > 唯一环境自动用 > None（多环境必须提问/确认时选）。"""
    env_id = args.get("environment_id")
    if env_id:
        env = db.get(models.Environment, int(env_id))
        if env and env.project_id == project.id:
            # 环境删后新建会复用 id：确认时存了名字快照则必须一致，防静默换环境
            snap = args.get("environment_name")
            if snap and env.name != snap:
                return None
            return env
        return None
    envs = _envs(db, project.id)
    return envs[0] if len(envs) == 1 else None


def _step_scope(db, project, tool, args) -> dict:
    """平台展开执行范围并计数（计划卡/确认门禁/预估都以此为准，不靠模型估）。"""
    repo = Path(project.asset_repo_path)
    scope: dict = {}
    if tool == "inspect_apis":
        ops = inspection.filter_ops(contract.scan_contracts(repo), args)
        scope = {"total": len(ops),
                 "missing_required": sum(1 for o in ops if inspection.missing_required(o)),
                 "write_methods": sorted({o["method"] for o in ops
                                          if o["method"] not in ("GET", "HEAD")}),
                 "by_service": {}}
        for o in ops:
            scope["by_service"][o["service"]] = scope["by_service"].get(o["service"], 0) + 1
    elif tool == "run_api_cases":
        body = schemas.ExecutionBatchCreate(
            environment_id=int(args.get("environment_id") or 0),
            ac_ids=args.get("ac_ids") or [], fc_ids=args.get("fc_ids") or [],
            tags=args.get("tags") or [])
        try:
            selected = batches.select_batch_cases(repo, body)
            scope = {"total": len(selected), "ac_ids": [a["id"] for a in selected][:50]}
        except Exception as e:
            scope = {"total": 0, "error": str(getattr(e, "detail", e))}
    elif tool == "rerun_failed":
        rows = task_tools.list_executions(db, project.id, "failed", args.get("since") or "")
        scope = {"total": len({r["api_case_id"] for r in rows["items"]}),
                 "failed_records": rows["total"]}
    elif tool == "generate_api_cases":
        fc_ids = args.get("fc_ids") or ([args["fc_id"]] if args.get("fc_id") else [])
        scope = {"total": len(fc_ids), "fc_ids": fc_ids}
    elif tool == "generate_case_for_api":
        keys = args.get("api_keys") or ([args["api_key"]] if args.get("api_key") else [])
        scope = {"total": len(keys), "api_keys": keys[:50]}
        if args.get("failed_from_step"):
            # 巡检失败清单执行后才知道，计划卡明示动态范围
            scope["failed_from_step"] = args["failed_from_step"]
    elif tool == "sync_apifox":
        scope = {"services": args.get("services") or []}
    if tool in ENV_TOOLS:
        env = _resolve_env(db, project, args)
        scope["environment_id"] = env.id if env else None
        scope["environment_name"] = env.name if env else None
        scope["is_production"] = bool(env and task_tools.is_production_env(env.name))
        scope["environment_count"] = len(_envs(db, project.id))
    return scope


def _estimate(tool, scope) -> str:
    total = scope.get("total", 0)
    env = scope.get("environment_name") or "待选环境"
    return {
        "inspect_apis": f"约 {total} 次请求，环境 {env}"
                        + (f"，{scope['missing_required']} 个必填无值将跳过"
                           if scope.get("missing_required") else ""),
        "run_api_cases": f"执行 {total} 条接口用例，环境 {env}",
        "rerun_failed": f"重跑 {total} 条失败用例，环境 {env}",
        "sync_apifox": f"同步服务 {'、'.join(scope.get('services') or []) or '全部已配置服务'}，"
                       "接口库变更生成影响清单",
        "detect_changes": "对比本地接口库变更，生成影响清单",
        "generate_functional_cases": "约 2 次模型调用 + 审稿，产出功能用例草案待采纳",
        "generate_api_cases": f"{total} 个功能用例，约 {total * 3} 次模型调用"
                              "（规划+生成+审稿），产出草案待采纳",
        "generate_case_for_api": (f"巡检步骤 {scope['failed_from_step']} 失败的接口"
                                  "（数量执行后确定），逐个产出功能+接口用例草案待采纳"
                                  if scope.get("failed_from_step") else
                                  f"{total} 个接口，约 {total * 4} 次模型调用，"
                                  "产出功能+接口用例草案待采纳（先采纳功能用例）"),
        "summarize": "模型调用 1 次",
    }.get(tool, "只读查询")


def normalize_plan(db, project, plan: dict) -> dict:
    """计划规范化：工具白名单、kind 强制、args 白名单、平台计数/预估/风险/环境提问。"""
    steps = plan.get("steps") or []
    if len(steps) > MAX_STEPS:
        raise ValueError(f"计划步骤 {len(steps)} 步超过上限 {MAX_STEPS}，请合并批量步骤后重试")
    risks = list(plan.get("risks") or [])
    questions = []
    for i, q in enumerate(plan.get("questions") or [], 1):
        q = {"question": q} if isinstance(q, str) else dict(q)
        q.setdefault("id", f"q{i}")
        q.setdefault("category", "completeness")
        q.setdefault("severity", "medium")
        q.setdefault("why", "")
        q.setdefault("suggested_default", "")
        q.setdefault("answer", "")
        questions.append(q)
    out_steps = []
    id_map = {}
    for i, step in enumerate(steps, 1):
        if step.get("id"):
            id_map[str(step["id"])] = f"s{i}"
        tool = step.get("tool") or ""
        if tool not in TOOL_KIND:
            raise ValueError(f"计划包含未知工具 {tool}，已拒绝（删除/采纳/改配置类动作不在工具集内）")
        args = {k: v for k, v in (step.get("args") or {}).items()
                if k in ALLOWED_ARGS[tool] and v not in (None, "")}
        if tool == "generate_case_for_api":
            if args.get("failed_from_step"):
                args["failed_from_step"] = id_map.get(str(args["failed_from_step"]),
                                                      args["failed_from_step"])
            elif not (args.get("api_keys") or args.get("api_key")):
                # 「巡检失败的生成草案」：失败清单计划时未知，模型只能给空 api_keys；
                # 平台自动链到前面最近的巡检步骤，执行时取其失败清单（M5 实测）
                prev = next((o for o in reversed(out_steps)
                             if o["tool"] == "inspect_apis"), None)
                if prev:
                    args["failed_from_step"] = prev["id"]
        scope = _step_scope(db, project, tool, args)
        if tool in ENV_TOOLS:
            if scope.get("environment_id"):
                args["environment_id"] = scope["environment_id"]
            elif scope.get("environment_count", 0) > 1:
                if not any(q["category"] == "environment" for q in questions):
                    questions.append({
                        "id": f"q{len(questions) + 1}", "category": "environment",
                        "severity": "high", "question": "在哪个环境执行？",
                        "why": "多个环境可选，执行目标不能猜",
                        "suggested_default": "", "answer": ""})
            elif scope.get("environment_count", 0) == 0:
                risks.append("项目还没有环境，执行类步骤需先在环境页创建环境")
            if scope.get("is_production"):
                risks.append(f"目标环境「{scope['environment_name']}」是生产环境，确认时需二次勾选")
        if tool == "inspect_apis":
            if scope.get("write_methods"):
                risks.append(f"巡检包含写接口（{'/'.join(scope['write_methods'])}），"
                             "确认时需单独勾选；必填参数无示例值的写接口会跳过")
            risks.append(f"将对环境「{scope.get('environment_name') or '待选'}」"
                         f"发出约 {scope.get('total', 0)} 次真实请求")
        out_steps.append({"id": f"s{i}", "title": step.get("title") or tool,
                          "tool": tool, "args": args, "kind": TOOL_KIND[tool],
                          "estimate": _estimate(tool, scope), "scope": scope})
    return {"task_summary": plan.get("task_summary") or "通用任务",
            "understanding": plan.get("understanding") or "",
            "steps": out_steps, "risks": list(dict.fromkeys(risks)),
            "questions": questions}


def create_task(db, conv, project, task_text, plan: dict, model_calls: int = 1):
    plan = normalize_plan(db, project, plan)
    task = models.TaskRun(conversation_id=conv.id, project_id=project.id,
                          task_text=task_text,
                          plan_json=json.dumps(plan, ensure_ascii=False),
                          status="awaiting_confirm", model_calls=model_calls)
    db.add(task)
    db.commit()
    db.refresh(task)
    for step in plan["steps"]:
        db.add(models.TaskStep(task_run_id=task.id, step_key=step["id"],
                               title=step["title"], tool=step["tool"],
                               args_json=json.dumps(step["args"], ensure_ascii=False),
                               kind=step["kind"], status="pending",
                               progress_total=(step.get("scope") or {}).get("total", 0)))
    conv.stage = "awaiting_task_confirm"
    audit.add(db, project.id, "task_plan", "task", task.id,
              detail={"task_text": task_text[:200],
                      "steps": [{"tool": s["tool"], "args": s["args"],
                                 "scope": s.get("scope")} for s in plan["steps"]]})
    db.commit()
    db.refresh(task)
    return task


def _steps(db, task):
    return db.query(models.TaskStep).filter_by(task_run_id=task.id) \
        .order_by(models.TaskStep.id).all()


def latest_task(db, conversation_id):
    return db.query(models.TaskRun).filter_by(conversation_id=conversation_id) \
        .order_by(models.TaskRun.id.desc()).first()


def task_out(db, task) -> dict:
    plan = json.loads(task.plan_json or "{}")
    plan_steps = {s["id"]: s for s in plan.get("steps") or []}
    steps = []
    for s in _steps(db, task):
        steps.append({
            "id": s.step_key, "title": s.title, "tool": s.tool, "kind": s.kind,
            "args": json.loads(s.args_json or "{}"), "status": s.status,
            "estimate": (plan_steps.get(s.step_key) or {}).get("estimate", ""),
            "scope": (plan_steps.get(s.step_key) or {}).get("scope", {}),
            "progress_current": s.progress_current, "progress_total": s.progress_total,
            "result": json.loads(s.result_json) if s.result_json else None,
            "error": s.error,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "finished_at": s.finished_at.isoformat() if s.finished_at else None})
    project = db.get(models.Project, task.project_id)
    write_required = any((s["scope"].get("write_methods") for s in steps
                          if s["tool"] == "inspect_apis"))
    prod_required = any(s["scope"].get("is_production") for s in steps)
    return {"id": task.id, "conversation_id": task.conversation_id,
            "project_id": task.project_id, "task_text": task.task_text,
            "status": task.status, "current_step": task.current_step,
            "plan": plan, "steps": steps,
            "result_summary": task.result_summary,
            "model_calls": task.model_calls, "max_model_calls": MAX_MODEL_CALLS,
            "cancel_requested": bool(task.cancel_requested),
            "queued_messages": json.loads(task.queued_messages_json or "[]"),
            "requires_write_confirm": bool(write_required),
            "requires_production_confirm": bool(prod_required),
            "environments": task_tools.list_environments(db, task.project_id)["items"]
            if project else [],
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "finished_at": task.finished_at.isoformat() if task.finished_at else None}


def plan_message_text(db, task) -> str:
    out = task_out(db, task)
    plan = out["plan"]
    lines = [f"任务计划 #{task.id}：{plan['task_summary']}"]
    if plan.get("understanding"):
        lines.append(plan["understanding"])
    for s in out["steps"]:
        lines.append(f"- {s['id']} {s['title']}（{s['tool']}，{s['estimate']}）")
    if plan.get("risks"):
        lines.append("风险：" + "；".join(plan["risks"]))
    if plan.get("questions"):
        lines.append("待确认：" + "；".join(q["question"] for q in plan["questions"]))
    lines.append("确认后开始执行；也可以回复调整意见重新规划，或取消。")
    return "\n".join(lines)


def _add_msg(db, task, content, draft_id=None):
    m = models.Message(conversation_id=task.conversation_id, role="assistant",
                       content=content, draft_id=draft_id, task_id=task.id)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def confirm_task(db, task, body: schemas.TaskConfirm):
    """确认门禁：问题未答/环境未选/写接口未勾/生产未勾一律拒绝，不靠模型自觉。"""
    if task.status != "awaiting_confirm":
        raise ValueError(f"任务状态 {task.status} 不能确认")
    plan = json.loads(task.plan_json or "{}")
    if not plan.get("steps"):
        raise ValueError("计划没有可执行步骤（删除/采纳/改配置请去对应页面操作）")
    project = db.get(models.Project, task.project_id)
    answers = {a.id: a.answer.strip() for a in body.answers if a.answer.strip()}
    for q in plan.get("questions") or []:
        if answers.get(q["id"]):
            q["answer"] = answers[q["id"]]
    steps = _steps(db, task)
    # 环境覆盖 + 平台重算范围（确认时以最新计数为准）
    for step in steps:
        args = json.loads(step.args_json or "{}")
        if step.tool in ENV_TOOLS and body.environment_id:
            args["environment_id"] = body.environment_id
        scope = _step_scope(db, project, step.tool, args)
        if step.tool in ENV_TOOLS:
            env = _resolve_env(db, project, args)
            if not env:
                raise ValueError("执行环境未选定：请在计划卡选择环境后再确认"
                                 if scope.get("environment_count") else
                                 "项目还没有环境，先在环境页创建")
            args["environment_id"] = env.id
            args["environment_name"] = env.name
            if scope.get("is_production") and not body.confirm_production:
                raise ValueError(f"目标环境「{env.name}」是生产环境，需二次确认勾选")
        if step.tool == "inspect_apis" and scope.get("write_methods") \
                and not body.confirm_write_methods:
            raise ValueError(f"巡检包含写接口（{'/'.join(scope['write_methods'])}），"
                             "需单独勾选确认")
        step.args_json = json.dumps(args, ensure_ascii=False)
        step.progress_total = scope.get("total", step.progress_total)
        for ps in plan["steps"]:
            if ps["id"] == step.step_key:
                ps["args"], ps["scope"] = args, scope
                ps["estimate"] = _estimate(step.tool, scope)
    unanswered = [q for q in plan.get("questions") or []
                  if not q.get("answer") and not (
                      q["category"] == "environment" and body.environment_id)]
    if unanswered:
        raise ValueError("有待确认问题未回答：" +
                         "；".join(q["question"] for q in unanswered))
    task.plan_json = json.dumps(plan, ensure_ascii=False)
    task.confirm_json = json.dumps(body.model_dump(), ensure_ascii=False)
    task.status = "running"
    task.started_at = _now()
    conv = db.get(models.Conversation, task.conversation_id)
    if conv:
        conv.stage = "task_running"
    audit.add(db, task.project_id, "task_confirm", "task", task.id,
              detail={"confirm": body.model_dump(),
                      "steps": [{"tool": s.tool,
                                 "args": json.loads(s.args_json or "{}")} for s in steps]})
    db.commit()
    launch(task.id)
    return task


def cancel_task(db, task):
    if task.status == "awaiting_confirm":
        task.status = "cancelled"
        task.finished_at = _now()
        conv = db.get(models.Conversation, task.conversation_id)
        if conv and conv.stage == "awaiting_task_confirm":
            conv.stage = "idle"
        audit.add(db, task.project_id, "task_cancel", "task", task.id,
                  detail={"phase": "awaiting_confirm"})
        db.commit()
        return task
    if task.status in ("running", "failed"):
        task.cancel_requested = True
        ev = _cancel_events.get(task.id)
        if ev:
            ev.set()
        inspection.cancel_inspection(task.id)
        audit.add(db, task.project_id, "task_cancel", "task", task.id,
                  detail={"phase": task.status})
        if task.status == "failed":  # 停在失败步骤等处理时可直接取消收尾
            task.status = "cancelled"
            task.finished_at = _now()
            conv = db.get(models.Conversation, task.conversation_id)
            if conv and conv.stage == "task_running":
                conv.stage = "idle"
        db.commit()
        return task
    raise ValueError(f"任务状态 {task.status} 不能取消")


def retry_step(db, task, step_key):
    step = next((s for s in _steps(db, task) if s.step_key == step_key), None)
    if not step or step.status != "failed" or task.status != "failed":
        raise ValueError("只有失败步骤可以重试")
    step.status, step.error, step.progress_current = "pending", None, 0
    task.status, task.cancel_requested = "running", False
    audit.add(db, task.project_id, "task_step_retry", "task", task.id,
              detail={"step": step_key, "tool": step.tool})
    db.commit()
    launch(task.id)
    return task


def skip_step(db, task, step_key):
    step = next((s for s in _steps(db, task) if s.step_key == step_key), None)
    if not step or step.status != "failed" or task.status != "failed":
        raise ValueError("只有失败步骤可以跳过")
    step.status = "skipped"
    step.finished_at = _now()
    task.status, task.cancel_requested = "running", False
    audit.add(db, task.project_id, "task_step_skip", "task", task.id,
              detail={"step": step_key, "tool": step.tool, "error": step.error})
    db.commit()
    launch(task.id)
    return task


def queue_message(db, task, text):
    queued = json.loads(task.queued_messages_json or "[]")
    queued.append(text)
    task.queued_messages_json = json.dumps(queued, ensure_ascii=False)
    db.commit()
    return queued


def launch(task_id: int):
    """后台协程执行；无事件循环时（测试直调）退到线程跑 asyncio.run。"""
    if task_id in _running:
        return
    try:
        asyncio.get_running_loop().create_task(run_task(task_id))
    except RuntimeError:
        threading.Thread(target=lambda: asyncio.run(run_task(task_id)),
                         daemon=True, name=f"qa-task-{task_id}").start()


def recover_running():
    """进程重启后 running 任务标 failed 提示重跑（不做断点续跑）。"""
    with SessionLocal() as db:
        rows = db.query(models.TaskRun).filter_by(status="running").all()
        for task in rows:
            task.status = "failed"
            for step in _steps(db, task):
                if step.status == "running":
                    step.status = "failed"
                    step.error = "平台重启，任务中断，可重试本步"
            conv = db.get(models.Conversation, task.conversation_id)
            if conv and conv.stage == "task_running":
                conv.stage = "idle"
        if rows:
            db.commit()
        return len(rows)


# ---------- 步骤执行 ----------
async def _run_cases(db, task, step, project, env, ac_ids, fc_ids, tags, concurrency):
    body = schemas.ExecutionBatchCreate(
        environment_id=env.id, concurrency=max(1, min(int(concurrency or 2), 20)),
        ac_ids=ac_ids or [], fc_ids=fc_ids or [], tags=tags or [])
    batch = batches.start_batch(db, project, env, body, trigger_type="task")
    step.progress_total = batch.total_count
    db.commit()
    while True:
        await asyncio.sleep(0.5)
        db.expire_all()
        batch = db.get(models.ExecutionBatch, batch.id)
        done = db.query(models.Execution).filter_by(batch_id=batch.id) \
            .filter(models.Execution.status.in_(
                ["passed", "failed", "error", "skipped"])).count()
        step = db.get(models.TaskStep, step.id)
        step.progress_current = done
        db.commit()
        if batch.status == "completed":
            break
    executions = db.query(models.Execution).filter_by(batch_id=batch.id) \
        .order_by(models.Execution.id).all()
    failed = [{"execution_id": e.id, "api_case_id": e.api_case_id, "status": e.status}
              for e in executions if e.status in ("failed", "error")]
    return {"batch_id": batch.id, "total": batch.total_count,
            "passed": batch.passed_count, "failed": batch.failed_count,
            "skipped": batch.skipped_count, "failed_cases": failed[:50],
            "message": f"批次 #{batch.id}：通过 {batch.passed_count}/{batch.total_count}，"
                       f"失败 {batch.failed_count}，跳过 {batch.skipped_count}"}


async def _generate_drafts(db, task, project, kind, payloads, heal=True):
    created = []
    for payload in payloads:
        draft = await draft_svc.create_draft(db, project, kind, payload,
                                             conversation_id=task.conversation_id,
                                             heal=heal)
        created.append(draft)
        gate = json.loads(draft.gate_result_json)
        _add_msg(db, task,
                 f"任务 #{task.id} 产出草案 {draft.target_asset_id}"
                 f"《{payload.get('title', '')}》：门禁"
                 f"{'通过' if gate['passed'] else '未过 ' + str(len(gate['errors'])) + ' 项 Error'}"
                 "，请在草案卡采纳/弃用（落盘须采纳）。",
                 draft_id=draft.id)
    return created


def _prev_draft_assets(db, task, step, prefix: str) -> list[str]:
    """前置已完成步骤产出的草案资产 id（如 FC-0002/AC-0003），供链式步骤引用。"""
    out = []
    for s in _steps(db, task):
        if s.id == step.id or s.status != "done" or not s.result_json:
            continue
        result = json.loads(s.result_json)
        out += [a for a in result.get("draft_assets") or [] if a.startswith(prefix)]
    return out


def _resolve_id_placeholders(ids, fallback: list[str]) -> list[str]:
    """模型计划里 {步骤s1产出的…id} / $ref:s1.xxx 占位符展开为前置步骤真实产出。"""
    out = []
    for i in ids or []:
        if isinstance(i, str) and ("{" in i or i.startswith("$ref:")):
            out += fallback
        elif i:
            out.append(i)
    return list(dict.fromkeys(out))

def _fix_covers(payload: dict, fc_payload: dict):
    """covers 兜底：writer 把验证点写成名称/写错时，平台按配对功能用例确定性补齐。"""
    fc_points = [vp["id"] for vp in fc_payload.get("verification_points") or []]
    if not fc_points:
        return
    covered = [c.get("point") for c in payload.get("covers") or []
               if isinstance(c, dict)]
    if not set(covered) & set(fc_points):
        payload["covers"] = [
            {"point": vp["id"], "fc_version": fc_payload.get("version") or 1,
             "point_hash": cases.point_hash(vp.get("expect", "")), "type": "full"}
            for vp in fc_payload.get("verification_points") or []]
    steps = [st for st in (payload.get("setup") or []) + (payload.get("steps") or [])
             if isinstance(st, dict) and st.get("assert")]
    verified = {v for st in steps for a in st["assert"] if isinstance(a, dict)
                for v in (a.get("verifies") or []
                          if isinstance(a.get("verifies"), list)
                          else [a.get("verifies")])}
    for i, point in enumerate(fc_points):
        if point not in verified and steps:
            first = steps[min(i, len(steps) - 1)]["assert"][0]
            v = first.get("verifies")
            v = v if isinstance(v, list) else ([v] if v else [])
            first["verifies"] = [x for x in v if isinstance(x, str)
                                 and x in fc_points] + [point]

async def _execute_step(db, task, step, project) -> dict:
    repo = Path(project.asset_repo_path)
    args = json.loads(step.args_json or "{}")
    tool = step.tool
    if tool in ai.READONLY_TOOLS:
        fn = getattr(task_tools, tool)
        if tool in ("list_environments", "list_executions", "list_impacts", "get_report"):
            result = fn(db, project.id, **args) if tool != "list_environments" \
                else fn(db, project.id)
        else:
            result = fn(repo, **args)
        return result if isinstance(result, dict) else {"items": result}
    if tool == "inspect_apis":
        env = _resolve_env(db, project, args)
        if not env:
            raise ValueError("巡检环境未选定或不存在")
        cancel = _cancel_events.setdefault(task.id, threading.Event())
        step_id = step.id

        def on_progress(done, total, counts):
            if done % 5 and done != total:
                return
            with SessionLocal() as pdb:
                row = pdb.get(models.TaskStep, step_id)
                if row:
                    row.progress_current, row.progress_total = done, total
                    pdb.commit()

        login_case = None
        if args.get("login_case_id"):
            from . import cases as cases_svc
            login_case = next((c for c in cases_svc.scan_api_cases(repo)
                               if c["id"] == args["login_case_id"]), None)
            if not login_case:
                raise ValueError(f"登录前置用例 {args['login_case_id']} 不存在")
            login_case.pop("raw_yaml", None)
        summary = await asyncio.to_thread(
            inspection.run_inspection, task.id, repo, executor.env_config(env), args,
            max(1, min(int(args.get("concurrency") or 5), 10)), 10.0,
            on_progress, cancel, login_case, args.get("auth_headers"))
        report_path = inspection.write_report_file(
            task.id, {"environment_id": env.id, "environment_name": env.name,
                      "scope": args, "status": "cancelled" if summary["cancelled"] else "done",
                      "scope_label": json.dumps(args, ensure_ascii=False)}, summary)
        failures = [r for r in summary["results"] if r["status"] == "failed"][:50]
        skipped_items = [r for r in summary["results"] if r["status"] == "skipped"][:50]
        return {"total": summary["total"], "passed": summary["passed"],
                "failed": summary["failed"], "skipped": summary["skipped"],
                "by_category": summary["by_category"], "cancelled": summary["cancelled"],
                "duration_ms": summary["duration_ms"], "report_path": report_path,
                "failures": [{k: r[k] for k in ("api_key", "module", "category",
                                                "status_code", "message")}
                             for r in failures],
                "skipped_items": [{k: r[k] for k in ("api_key", "module", "category",
                                                     "message")}
                                  for r in skipped_items],
                "message": f"巡检 {summary['total']} 个接口：通过 {summary['passed']}，"
                           f"失败 {summary['failed']}，跳过 {summary['skipped']}"}
    if tool == "run_api_cases":
        env = _resolve_env(db, project, args)
        if not env:
            raise ValueError("执行环境未选定或不存在")
        return await _run_cases(
            db, task, step, project, env,
            _resolve_id_placeholders(args.get("ac_ids"),
                                     _prev_draft_assets(db, task, step, "AC-")),
                                args.get("fc_ids"), args.get("tags"),
                                args.get("concurrency"))
    if tool == "rerun_failed":
        rows = task_tools.list_executions(db, project.id, "failed", args.get("since") or "")
        ac_ids = list(dict.fromkeys(r["api_case_id"] for r in rows["items"]))
        if not ac_ids:
            return {"total": 0, "passed": 0, "failed": 0,
                    "message": "没有失败用例可重跑"}
        env = _resolve_env(db, project, args)
        if not env and rows["items"]:
            env = db.get(models.Environment, rows["items"][0]["environment_id"])
        if not env:
            raise ValueError("重跑环境未选定或不存在")
        result = await _run_cases(db, task, step, project, env, ac_ids, [], [],
                                  args.get("concurrency"))
        result["rerun_of"] = ac_ids
        return result
    if tool == "sync_apifox":
        result = await contract_sync.sync_apifox(db, project, args.get("services"))
        summary = [{"service": r["service"], "ok": r["ok"],
                    "changes": len(r.get("changes") or []),
                    "impacts": len(r.get("impacts") or []),
                    "error": r.get("error")} for r in result["results"]]
        if summary and not any(r["ok"] for r in summary):
            raise ValueError("Apifox 同步全部失败：" +
                             "；".join(f"{r['service']}: {r['error']}" for r in summary))
        return {"services": summary, "auto_committed_files": result["auto_committed_files"],
                "message": "同步完成：" + "；".join(
                    f"{r['service']} 变更 {r['changes']}、影响 {r['impacts']}"
                    if r["ok"] else f"{r['service']} 失败 {r['error']}" for r in summary)}
    if tool == "detect_changes":
        result = await contract_sync.detect_changes(db, project)
        changes = sum(len(r.get("changes") or []) for r in result["results"])
        impacts = sum(len(r.get("impacts") or []) for r in result["results"])
        return {"changes": changes, "impacts": impacts,
                "message": result.get("message") or
                f"变更检测完成：变更 {changes} 处，生成影响 {impacts} 条"}
    if tool == "generate_functional_cases":
        req_file, req_text = args.get("requirement_file"), args.get("requirement_text") or ""
        if req_file and (repo / req_file).exists():
            req_text = (repo / req_file).read_text(encoding="utf-8")
        if not req_text.strip():
            raise ValueError("generate_functional_cases 需要 requirement_file 或 requirement_text")
        plan, _ = await ai.make_plan(repo, "functional_case",
                                     {"requirement_text": req_text,
                                      "requirement_file": req_file,
                                      "instruction": args.get("instruction") or task.task_text})
        points = plan.get("requirement_points") or []
        if points:  # 需求点落盘（与专职链路确认生成一致，任务计划确认即授权）
            reserved, rels = set(), []
            async with git_repo.repo_lock(str(repo)):
                for r in points:
                    if r.get("id") and rp_svc.get_requirement_point(repo, r["id"]):
                        continue
                    r["id"] = rp_svc.next_id(repo, reserved)
                    reserved.add(r["id"])
                    rels.append(rp_svc.write_point(repo, {
                        **r, "status": "active", "version": 1, "knowledge": [],
                        "requirement": r.get("requirement") or req_file or "",
                        "clarifications": ""}))
                if rels:
                    git_repo.commit_paths(repo, "feat: 任务生成需求点落盘", rels)
        payloads, _ = await ai.generate_payloads(repo, plan)
        drafts = await _generate_drafts(db, task, project, "functional_case", payloads)
        return {"draft_ids": [d.id for d in drafts],
                "draft_assets": [d.target_asset_id for d in drafts],
                "requirement_points": [r.get("id") for r in points],
                "message": f"产出 {len(drafts)} 条功能用例草案，采纳后落盘"}
    if tool == "generate_api_cases":
        fc_ids = args.get("fc_ids") or ([args["fc_id"]] if args.get("fc_id") else [])
        fc_ids = _resolve_id_placeholders(
            fc_ids, _prev_draft_assets(db, task, step, "FC-"))
        if not fc_ids:
            raise ValueError("generate_api_cases 需要 fc_ids")
        fcs = {f["id"]: f for f in cases.scan_functional_cases(repo)}
        draft_ids, draft_assets, failures = [], [], []
        for fc_id in fc_ids:
            try:
                fc = fcs.get(fc_id)
                if not fc:
                    # 前置步骤刚产出的功能用例草案未采纳不在资产库，用草案 payload
                    draft = (db.query(models.Draft)
                             .filter_by(project_id=project.id, kind="functional_case",
                                        target_asset_id=fc_id, status="pending")
                             .order_by(models.Draft.id.desc()).first())
                    if draft:
                        fc = json.loads(draft.payload_json)
                if not fc:
                    raise ValueError(f"功能用例 {fc_id} 不存在")
                plan, _ = await ai.make_plan(repo, "api_case",
                                             {"fc": fc, "fc_id": fc_id,
                                              "instruction": args.get("instruction") or task.task_text})
                payloads, _ = await ai.generate_payloads(repo, plan)
                for payload in payloads:
                    _fix_covers(payload, fc)
                drafts = await _generate_drafts(db, task, project, "api_case", payloads)
                draft_ids += [d.id for d in drafts]
                draft_assets += [d.target_asset_id for d in drafts]
            except Exception as e:  # 单条失败不阻断其余
                db.rollback()
                failures.append({"fc_id": fc_id, "error": f"{type(e).__name__}: {e}"[:300]})
        if failures and not draft_ids:
            raise ValueError("接口用例生成全部失败：" +
                             "；".join(f"{f['fc_id']}: {f['error']}" for f in failures))
        return {"draft_ids": draft_ids, "draft_assets": draft_assets,
                "failures": failures,
                "message": f"产出 {len(draft_ids)} 条接口用例草案"
                           + (f"，{len(failures)} 条失败" if failures else "") + "，采纳后落盘"}
    if tool == "generate_case_for_api":
        keys = args.get("api_keys") or ([args["api_key"]] if args.get("api_key") else [])
        if not keys:
            # 动态范围：取前置巡检步骤的失败清单（failed_from_step 指定，
            # 没指定时退到最近一个已完成的巡检步骤）
            prev_steps = [s for s in _steps(db, task) if s.id != step.id
                          and s.tool == "inspect_apis" and s.status == "done"]
            if args.get("failed_from_step"):
                src = next((s for s in prev_steps
                            if s.step_key == args["failed_from_step"]), None)
                if src is None:
                    raise ValueError(f"依赖的巡检步骤 {args['failed_from_step']} 未完成"
                                     "（失败/跳过/不存在），不能用其他巡检的失败清单替代")
            else:
                src = prev_steps[-1] if prev_steps else None
            if src and src.result_json:
                keys = [f["api_key"] for f in
                        (json.loads(src.result_json).get("failures") or [])]
            if src and not keys:
                return {"draft_ids": [], "failures": [],
                        "message": "巡检无失败接口，不生成草案"}
        if not keys:
            raise ValueError("generate_case_for_api 需要 api_keys 或前置巡检步骤")
        ops = {o["api_key"]: o for o in contract.scan_contracts(repo)}
        draft_ids, failures = [], []
        # 流程型指令（完整流程/一条串联多接口）只产一对 FC+AC 多步骤用例，
        # 不逐接口拆成多对（真实 mall 自测发现：9 接口被拆 9 对、约 36 次模型调用）
        instruction = args.get("instruction") or task.task_text
        flow = len(keys) > 1 and bool(re.search(
            r"完整流程|业务流程|端到端|串联|一条.*用例|1\s*条.*用例|多步骤", instruction))
        groups = [keys] if flow else [[k] for k in keys]
        step.progress_total = len(groups)
        db.commit()
        for group in groups:
            db.refresh(task)
            if task.cancel_requested:
                raise ValueError("任务已取消")
            api_key = "、".join(group)
            try:
                missing = [k for k in group if k not in ops]
                if missing:
                    raise ValueError(f"接口 {missing[0]} 不存在")
                op = ops[group[0]]
                # 先产功能用例草案（最小上下文），再产接口用例草案引用其验证点；
                # 采纳顺序功能→接口（全部采纳按创建顺序），接口草案门禁在采纳时重跑
                fc_plan = {"intent": "functional_case",
                           "summary": f"为接口 {api_key} 补功能用例",
                           "items": [f"覆盖接口 {api_key}（{op.get('summary') or ''}）"],
                           "requirement_text": f"接口 {api_key} {op.get('summary') or ''}，"
                                               f"模块 {op.get('module') or ''}。"
                                               + (args.get("instruction") or ""),
                           "instruction": args.get("instruction") or task.task_text}
                fc_payloads, _ = await ai.generate_payloads(repo, fc_plan)
                fc_drafts = await _generate_drafts(db, task, project,
                                                   "functional_case", fc_payloads)
                fc_payload = json.loads(fc_drafts[0].payload_json)
                ac_plan = {"intent": "api_case", "summary": f"为 {api_key} 生成接口用例",
                           "items": [f"按顺序调用 {api_key} 并逐步断言响应"] if flow
                                    else [f"调用 {api_key} 并断言响应"],
                           "apis": group, "fc": fc_payload, "fc_id": fc_payload["id"],
                           "instruction": args.get("instruction") or task.task_text}
                ac_payloads, _ = await ai.generate_payloads(repo, ac_plan)
                # covers 平台兜底：writer/自愈可能把 covers 写空或写错验证点，
                # 平台已知配对功能用例的验证点，确定性补齐 covers 与 verifies
                fc_points = [vp["id"] for vp in fc_payload.get("verification_points") or []]
                for payload in ac_payloads:
                    covered = [c.get("point") for c in payload.get("covers") or []
                               if isinstance(c, dict)]
                    if fc_points and not set(covered) & set(fc_points):
                        payload["covers"] = [
                            {"point": vp["id"],
                             "fc_version": fc_payload.get("version") or 1,
                             "point_hash": cases.point_hash(vp.get("expect", "")),
                             "type": "full"}
                            for vp in fc_payload.get("verification_points") or []]
                    steps = [st for st in payload.get("steps") or []
                             if isinstance(st, dict) and st.get("assert")]
                    verified = {v for st in steps for a in st["assert"]
                                if isinstance(a, dict)
                                for v in (a.get("verifies") or []
                                          if isinstance(a.get("verifies"), list)
                                          else [a.get("verifies")])}
                    for i, point in enumerate(fc_points):
                        if point not in verified and steps:
                            first = steps[min(i, len(steps) - 1)]["assert"][0]
                            v = first.get("verifies")
                            v = v if isinstance(v, list) else ([v] if v else [])
                            first["verifies"] = [x for x in v
                                                 if isinstance(x, str)
                                                 and x.startswith("FC-")] + [point]
                # heal 开：create_draft 自愈时剔除「验证点不存在」（功能草案
                # 采纳后自愈），空步骤/形态错误等其余门禁错误照常自愈
                ac_drafts = await _generate_drafts(db, task, project, "api_case",
                                                   ac_payloads)
                draft_ids += [d.id for d in fc_drafts + ac_drafts]
                step.progress_current = (step.progress_current or 0) + 1
                db.commit()
            except Exception as e:
                db.rollback()
                failures.append({"api_key": api_key,
                                 "error": f"{type(e).__name__}: {e}"[:300]})
        if failures and not draft_ids:
            raise ValueError("补用例生成全部失败：" +
                             "；".join(f"{f['api_key']}: {f['error']}" for f in failures))
        return {"draft_ids": draft_ids, "failures": failures,
                "message": f"产出 {len(draft_ids)} 条草案（功能+接口成对，先采纳功能用例）"
                           + (f"，{len(failures)} 个接口失败" if failures else "")}
    if tool == "summarize":
        if ai.ai_mode() == "real":
            if task.model_calls >= MAX_MODEL_CALLS:
                raise ValueError(f"任务模型调用已达上限 {MAX_MODEL_CALLS}，停下汇报")
            task.model_calls += 1
            db.commit()
        payload = {"task_text": task.task_text,
                   "queued_messages": json.loads(task.queued_messages_json or "[]"),
                   "steps": [{"title": s.title, "tool": s.tool, "status": s.status,
                              "result": json.loads(s.result_json) if s.result_json else None,
                              "error": s.error}
                             for s in _steps(db, task) if s.id != step.id]}
        result, tool_calls = await ai.summarize_task(repo, project.id, payload)
        return {**result, "message": result.get("summary", "")}
    raise ValueError(f"未知工具 {tool}")


async def run_task(task_id: int):
    if task_id in _running:
        return
    _running.add(task_id)
    started = time.time()
    try:
        with SessionLocal() as db:
            task = db.get(models.TaskRun, task_id)
            if not task or task.status != "running":
                return
            project = db.get(models.Project, task.project_id)
            _cancel_events.setdefault(task_id, threading.Event())
            for step in _steps(db, task):
                db.refresh(task)
                if task.cancel_requested:
                    return _finish_cancelled(db, task)
                if step.status in ("done", "skipped"):
                    continue
                if step.status == "failed":
                    return  # 等用户重试/跳过/取消
                if time.time() - started > MAX_TASK_SECONDS:
                    step.status, step.error = "failed", "任务总时长超过 30 分钟上限"
                    return _finish_failed(db, task, step)
                queued = json.loads(task.queued_messages_json or "[]")
                step.status, step.started_at = "running", _now()
                step.progress_current = 0
                task.current_step = step.step_key
                audit.add(db, task.project_id, "task_step_start", "task", task.id,
                          detail={"step": step.step_key, "tool": step.tool,
                                  "args": json.loads(step.args_json or "{}"),
                                  "queued_messages": queued})
                db.commit()
                try:
                    result = await _execute_step(db, task, step, project)
                except Exception as e:
                    logger.exception("任务步骤失败 task=%s step=%s", task.id, step.step_key)
                    db.rollback()
                    step = db.get(models.TaskStep, step.id)
                    task = db.get(models.TaskRun, task.id)
                    step.status, step.finished_at = "failed", _now()
                    step.error = mask.mask_text(
                        str(getattr(e, "detail", e)) or f"{type(e).__name__}: {e}")[:500]
                    return _finish_failed(db, task, step)
                db.refresh(task)
                step = db.get(models.TaskStep, step.id)
                step.result_json = json.dumps(mask.mask_value(result),
                                              ensure_ascii=False, default=str)
                step.finished_at = _now()
                if result.get("cancelled") or task.cancel_requested:
                    step.status = "skipped"
                    step.error = "任务已取消"
                    db.commit()
                    return _finish_cancelled(db, task)
                step.status = "done"
                if not step.progress_total:
                    step.progress_total = result.get("total") or 1
                step.progress_current = step.progress_total
                audit.add(db, task.project_id, "task_step_done", "task", task.id,
                          detail={"step": step.step_key, "tool": step.tool,
                                  "result": {k: result.get(k) for k in
                                             ("total", "passed", "failed", "skipped",
                                              "batch_id", "draft_ids", "message")
                                             if result.get(k) is not None}})
                db.commit()
            _finish_done(db, task)
    finally:
        _running.discard(task_id)
        _cancel_events.pop(task_id, None)


def _set_stage_idle(db, task):
    conv = db.get(models.Conversation, task.conversation_id)
    if conv and conv.stage in ("task_running", "awaiting_task_confirm"):
        conv.stage = "idle"


def _finish_done(db, task):
    steps = _steps(db, task)
    partial = any(s.status == "skipped" for s in steps)
    task.status = "partial" if partial else "done"
    task.current_step = None
    task.finished_at = _now()
    summary = ""
    for s in reversed(steps):
        result = json.loads(s.result_json) if s.result_json else {}
        if s.tool == "summarize" and result.get("summary"):
            summary = result["summary"]
            break
        if result.get("message"):
            summary = result["message"]
    task.result_summary = summary or "任务已完成"
    _set_stage_idle(db, task)
    audit.add(db, task.project_id, "task_done", "task", task.id,
              detail={"status": task.status, "summary": task.result_summary[:300]})
    db.commit()
    _add_msg(db, task, f"任务 #{task.id} {'部分完成' if partial else '完成'}："
                       f"{task.result_summary}")


def _finish_failed(db, task, step):
    task.status = "failed"
    task.current_step = step.step_key
    audit.add(db, task.project_id, "task_step_failed", "task", task.id,
              detail={"step": step.step_key, "tool": step.tool, "error": step.error})
    db.commit()
    _add_msg(db, task, f"任务 #{task.id} 步骤 {step.step_key}「{step.title}」失败："
                       f"{step.error}\n可重试本步、跳过继续，或取消任务。")


def _finish_cancelled(db, task):
    task.status = "cancelled"
    task.current_step = None
    task.finished_at = _now()
    _set_stage_idle(db, task)
    audit.add(db, task.project_id, "task_cancelled", "task", task.id, detail={})
    db.commit()
    _add_msg(db, task, f"任务 #{task.id} 已取消，已完成步骤结果保留。")
