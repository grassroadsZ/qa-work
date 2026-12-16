from __future__ import annotations
"""对话状态机（§6/§16）：idle→awaiting_plan_confirm（需求评审+计划确认）→reviewing_draft→idle。

计划段停下等确认（auto_confirm_plan 开关可跳过）；生成段 create_draft 跑门禁+审稿；
采纳段写文件+commit。草案不满意在同一会话继续改，版本链递增。
"""
import asyncio
import io
import json
import logging
import re
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import SessionLocal, get_db
from ..services import (ai, audit, cases, context as context_svc,
                        drafts as draft_svc, git_repo, knowledge,
                        report as report_svc, tasks as task_svc)
from ..services import requirement_points as rp_svc
from .knowledge import record_conflicts, conflict_out

logger = logging.getLogger(__name__)
CAT_ZH = {'completeness': '完整性', 'consistency': '一致性', 'testability': '可测性', 'risk': '风险'}
SEV_ZH = {'high': '高', 'medium': '中', 'low': '低'}
router = APIRouter(prefix="/api", tags=["conversations"])

# 正在生成的对话后台 job：cid -> (loop, task)。
# 前端「停止生成」走 cancel-generation 取消该 task；已落盘内容（用户消息/
# 需求文件/需求点）保留，未完成的计划保留可重试，不回滚资产。
_inflight: dict[int, tuple] = {}
_cancel_requested: set[int] = set()


async def _run_cancellable(cid: int, coro):
    """把生成协程跑成可取消 task；返回 (结果, 是否被用户停止)。"""
    task = asyncio.ensure_future(coro)
    _inflight[cid] = (asyncio.get_running_loop(), task)
    if cid in _cancel_requested:  # 停止请求先于 task 注册到达（竞态窗口）
        task.cancel()
    try:
        return await task, False
    except asyncio.CancelledError:
        if cid in _cancel_requested:
            return None, True
        raise  # 客户端断开等非用户停止：照常传播
    finally:
        _cancel_requested.discard(cid)
        if _inflight.get(cid, (None, None))[1] is task:
            _inflight.pop(cid, None)


def _project(db, pid):
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def _conv(db, cid):
    c = db.get(models.Conversation, cid)
    if not c:
        raise HTTPException(404, "对话不存在")
    return c


def _conv_out(c, db=None):
    task = task_svc.latest_task(db, c.id) if db is not None else None
    job = _latest_job(db, c.id) if db is not None else None
    return {"id": c.id, "project_id": c.project_id, "title": c.title, "stage": c.stage,
            "task": task_svc.task_out(db, task) if task else None,
            "job": _job_out(job) if job else None,
            "intent": c.intent, "pending_plan": json.loads(c.pending_plan_json) if c.pending_plan_json else None,
            "active_draft_id": c.active_draft_id, "auto_confirm_plan": bool(c.auto_confirm_plan),
            "ai_mode": ai.ai_mode(),
            "created_at": c.created_at.isoformat() if c.created_at else None}


def _msg_out(db, m):
    run = db.get(models.AgentRun, m.agent_run_id) if m.agent_run_id else None
    return {"id": m.id, "role": m.role, "content": m.content, "draft_id": m.draft_id,
            "task_id": m.task_id,
            "referenced_files": json.loads(m.referenced_files_json or "[]"),
            "tool_calls": json.loads(run.tool_calls_json or "[]") if run else [],
            "model_name": run.model_name if run else None,
            "created_at": m.created_at.isoformat() if m.created_at else None}


def _add_msg(db, conv, role, content, draft_id=None, agent_run_id=None, referenced_files=None, task_id=None):
    m = models.Message(conversation_id=conv.id, role=role, content=content,
                       draft_id=draft_id, agent_run_id=agent_run_id, task_id=task_id,
                       referenced_files_json=json.dumps(referenced_files or [], ensure_ascii=False))
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def _ai_error_msg(db, conv, exc):
    """后台 job 异常兜底：按异常类别（Git 落盘 / 模型超时 / 网关 / 其他）分流提示，不误导排查。"""
    logger.exception("对话后台处理失败 conversation=%s", conv.id)
    db.rollback()
    if isinstance(exc, git_repo.GitRepoError):
        return _add_msg(db, conv, "system",
                        f"资产落盘失败（Git 操作异常）：{str(exc)[:300]}\n"
                        "请检查资产仓库目录权限、磁盘空间或是否存在残留的 .git/index.lock，"
                        "排查后点「重试」即可（本次消息与计划已保留）。")
    if isinstance(exc, ai.ModelTimeoutError):
        return _add_msg(db, conv, "system",
                        f"模型响应超时：{exc}\n本次消息与已落盘内容已保留，点「重试」即可；"
                        "如频繁超时可在设置页切换更快的模型或检查网关网络。")
    if isinstance(exc, ai.ModelGatewayError):
        return _add_msg(db, conv, "system",
                        f"模型调用失败：{exc}\n本次消息已保留，点「重试」或重新发送即可。")
    detail = f"{type(exc).__name__}: {exc}"[:300]
    looks_like_model = any(k in detail.lower() for k in (
        "api", "openai", "model", "token", "connection", "timeout", "auth", "401", "403", "429", "502", "503"))
    if looks_like_model:
        return _add_msg(db, conv, "system",
                        f"模型调用失败：{detail}\n"
                        "请检查设置页的网关地址、API Key 与模型名是否可用（可用测试连接验证），"
                        "修正后点「重试」或重新发送即可；本次消息已保留，完整堆栈见后端日志。")
    return _add_msg(db, conv, "system",
                    f"处理失败：{detail}\n"
                    "本次消息与已落盘内容已保留，可点「重试」或查看后端日志定位原因。")


def _record_run(db, conv, agent_name, tool_calls, started):
    run = models.AgentRun(conversation_id=conv.id, agent_name=agent_name,
                          model_name=draft_svc.settings_model(), prompt_version=ai.PROMPT_VERSION,
                          tool_calls_json=json.dumps(tool_calls, ensure_ascii=False),
                          duration_ms=int((time.time() - started) * 1000))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


# ---------- 对话长任务异步 job（评审/生成不占 HTTP 连接，前端轮询） ----------
def _latest_job(db, cid):
    return (db.query(models.ConversationJob)
            .filter_by(conversation_id=cid)
            .order_by(models.ConversationJob.id.desc()).first())


_job_progress: dict[int, dict] = {}
_conv_active_job: dict[int, int] = {}


def _set_job_progress(job_id: int | None, step_index: int, detail: str):
    if job_id is not None:
        _job_progress[job_id] = {"step_index": step_index, "detail": detail}


def _set_conv_progress(cid: int, step_index: int, detail: str):
    jid = _conv_active_job.get(cid)
    if jid is not None:
        _set_job_progress(jid, step_index, detail)


def _strip_replacement_chars(obj):
    """清理模型偶发输出的 UTF-8 替换字符 \ufffd，避免计划卡与草案末尾出现乱码。"""
    if isinstance(obj, str):
        return obj.replace("�", "")
    if isinstance(obj, list):
        return [_strip_replacement_chars(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _strip_replacement_chars(v) for k, v in obj.items()}
    return obj


def _job_out(job):
    started = job.started_at or job.created_at
    finished = job.finished_at or datetime.now(timezone.utc)
    if started is not None and started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if finished.tzinfo is None:
        finished = finished.replace(tzinfo=timezone.utc)
    return {"id": job.id, "kind": job.kind, "status": job.status,
            "error": job.error or "", "retryable": job.status in ("failed", "cancelled"),
            "progress": _job_progress.get(job.id),
            "elapsed_ms": int((finished - started).total_seconds() * 1000) if started else 0,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "finished_at": job.finished_at.isoformat() if job.finished_at else None}


_running_jobs: set[int] = set()


async def _run_job(job_id: int):
    """后台执行一个对话 job（独立 DB session）；失败把人话错误写进对话+job。

    注册进 _inflight，cancel-generation 的「停止生成」可取消本 job；
    取消后 job=cancelled 可重试，已落盘内容保留。
    """
    if job_id in _running_jobs:
        return
    _running_jobs.add(job_id)
    active_cid = None
    try:
        with SessionLocal() as db:
            job = db.get(models.ConversationJob, job_id)
            if not job or job.status != "running":
                return
            conv = db.get(models.Conversation, job.conversation_id)
            active_cid = conv.id
            _conv_active_job[active_cid] = job_id
            payload = json.loads(job.payload_json or "{}")
            kind = job.kind

            async def work():
                if kind == "confirm_plan":
                    await _generate(db, conv, _project(db, conv.project_id))
                elif kind == "rp_generate_draft":
                    from . import requirement_points as rp_router
                    await rp_router.execute_rp_generate_draft(
                        db, conv, payload["rp_id"],
                        progress_cb=lambda idx, msg: _set_job_progress(job_id, idx, msg))
                else:
                    await _handle_message(
                        db, conv, payload.get("content", ""),
                        referenced_files=payload.get("referenced_files"),
                        context_budget=payload.get("context_budget"),
                        skip_user_msg=True)

            try:
                _, cancelled = await _run_cancellable(conv.id, work())
            except Exception as exc:  # 模型/网关/超时等：对话里回人话，job 标 failed 可重试
                msg = _ai_error_msg(db, conv, exc)
                job = db.get(models.ConversationJob, job_id)
                job.status, job.error = "failed", msg.content
            else:
                job = db.get(models.ConversationJob, job_id)
                if cancelled:
                    db.rollback()
                    job = db.get(models.ConversationJob, job_id)
                    job.status = "cancelled"
                    job.error = ("已停止生成。本次消息与已落盘的需求/计划保留，"
                                 "可点「重试」重新执行，或修改后重新发送。")
                    _add_msg(db, conv, "system", job.error)
                else:
                    job.status, job.error = "done", None
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
    except asyncio.CancelledError:
        # 启动前/外层被取消（停止生成抢在 _run_cancellable 注册前）：落 cancelled 可重试
        with SessionLocal() as db:
            job = db.get(models.ConversationJob, job_id)
            if job and job.status == "running":
                job.status = "cancelled"
                job.error = ("已停止生成。本次消息与已落盘的需求/计划保留，"
                             "可点「重试」重新执行，或修改后重新发送。")
                job.finished_at = datetime.now(timezone.utc)
                conv = db.get(models.Conversation, job.conversation_id)
                if conv:
                    _add_msg(db, conv, "system", job.error)
                db.commit()
        raise
    finally:
        _running_jobs.discard(job_id)
        _job_progress.pop(job_id, None)
        if active_cid is not None and _conv_active_job.get(active_cid) == job_id:
            _conv_active_job.pop(active_cid, None)


def _launch_job(job_id: int, cid: int | None = None):
    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(_run_job(job_id))
        if cid is not None:
            _inflight[cid] = (loop, task)  # 立即注册，停止生成不等 job 真正开跑
    except RuntimeError:  # 无事件循环（测试直调）退到线程
        threading.Thread(target=lambda: asyncio.run(_run_job(job_id)),
                         daemon=True, name=f"qa-conv-job-{job_id}").start()


def _create_job(db, conv, kind, payload):
    """建 job 并后台启动；同一对话已有 running job 时 409（不并发改同一状态机）。"""
    running = (db.query(models.ConversationJob)
               .filter_by(conversation_id=conv.id, status="running").first())
    if running:
        raise HTTPException(409, {"message": "上一条还在处理中（评审/生成进行中），"
                                  "请等它完成或失败后再发送",
                                  "code": "job_running", "job": _job_out(running)})
    job = models.ConversationJob(
        conversation_id=conv.id, kind=kind, status="running",
        payload_json=json.dumps(payload, ensure_ascii=False),
        started_at=datetime.now(timezone.utc))
    db.add(job)
    db.commit()
    db.refresh(job)
    _launch_job(job.id, conv.id)
    return job


def recover_jobs() -> int:
    """进程重启后 running job 标 failed（可重试），对话里留痕，不假装还在跑。"""
    with SessionLocal() as db:
        rows = db.query(models.ConversationJob).filter_by(status="running").all()
        for job in rows:
            job.status = "failed"
            job.error = "平台重启，处理中断；点「重试」可重新执行（消息与计划已保留）。"
            job.finished_at = datetime.now(timezone.utc)
            conv = db.get(models.Conversation, job.conversation_id)
            if conv:
                _add_msg(db, conv, "system", job.error)
        if rows:
            db.commit()
        return len(rows)


# ---------- 需求落盘 ----------
async def save_requirement(db, project, title, content):
    repo = Path(project.asset_repo_path)
    safe = re.sub(r"[\\/:*?\"<>|\s]+", "-", title.strip())[:40] or "需求"
    rel = f"requirements/{date.today():%Y-%m-%d}-{safe}.md"
    n = 2
    while (repo / rel).exists() and (repo / rel).read_text(encoding="utf-8") != f"# {title}\n\n{content}\n":
        rel = f"requirements/{date.today():%Y-%m-%d}-{safe}-{n}.md"
        n += 1
    async with git_repo.repo_lock(str(repo)):
        (repo / rel).write_text(f"# {title}\n\n{content}\n", encoding="utf-8")
        commit = git_repo.commit_paths(repo, f"docs: 需求落盘 {rel}", [rel])
    db.add(models.AuditLog(project_id=project.id, action="save_requirement", target_type="requirement",
                           target_id=rel, file_path=rel, commit_hash=commit))
    db.commit()
    return {"file_path": rel, "commit_hash": commit, "title": title}


# ---------- 指令 vs 需求录入判定 ----------
# 对话指令（「请基于已录入的需求文档《X》生成…」）不是需求本身，绝不落
# requirements/；只有明确录入/粘贴的需求文档内容才落盘。指令引用已录入
# 需求时按标题找回原文件走链路，找不到就提示先录入，不拿指令冒充需求。
_INSTRUCTION_PATTERNS = (
    r"已录入|已上传|已保存的需求|现有需求|需求文档《|需求文件",
    r"^\s*(请|帮我|麻烦|根据|基于|按照|把|为|给).{0,60}(生成|拆分|拆|评审|走|写|覆盖|检查)",
    r"(走完整链路|先出计划|等我确认|不要生成|本轮只|只到.{0,10}不要)",
    r"(请|帮我|要求[:：]|覆盖核心|关键动作).{0,80}(功能用例|需求点|需求评审)",
)
_REQUIREMENT_ENTRY = re.compile(
    r"^\s*(录入需求|保存需求|新增需求|这是(一)?(份|段)?需求|需求如下|【需求】|#\s*\S*需求)")


def _is_instruction(text: str) -> bool:
    if _REQUIREMENT_ENTRY.search(text):
        return False
    return any(re.search(p, text, re.S) for p in _INSTRUCTION_PATTERNS)


def _is_requirement_paste(text: str) -> bool:
    """明确的需求录入：显式录入标记，或结构化需求文档（多级标题/章节+业务规则）。"""
    if _is_instruction(text):
        return False
    if _REQUIREMENT_ENTRY.search(text):
        return True
    headings = len(re.findall(r"(?m)^#{1,4}\s+\S", text))
    sections = len(re.findall(r"(?m)^\s*\d+(\.\d+)*[.、]\s*\S", text))
    if (headings >= 2 or sections >= 3) and \
            re.search(r"需求|业务规则|验收|规则|流程|状态|金额|用户", text):
        return True
    # 长文本且不是指令：按粘贴需求处理（原有验收路径）；短句只在明说需求/规则时落盘
    return len(text) > 200 or (len(text) > 60 and bool(
        re.search(r"需求|业务规则|验收", text)))


def _find_requirement_by_title(repo: Path, text: str) -> str | None:
    """指令里《需求标题》→ requirements/ 原文件（标题与文件名/首行归一化比对）。"""
    m = re.search(r"《(.+?)》", text)
    if not m:
        return None
    norm = lambda s: re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", s or "")
    want = norm(m.group(1))
    if not want:
        return None
    for f in sorted((repo / "requirements").glob("*.md")):
        first = f.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
        if want in norm(f.stem) or want in norm(first[0] if first else "") or \
                norm(f.stem).endswith(want[-12:]):
            return f"requirements/{f.name}"
    return None


def _clarifications_by_point(points: list, conclusions: list) -> dict:
    """澄清结论只挂与之真正相关的需求点，不再无差别复制到每个 RP。

    每条结论按问题与各点标题/规则/边界的词组重叠打分，只挂得分接近
    最高分（≥最高分 75% 且 ≥6）的点；泛词（跟单/持仓）造成的低分不挂。
    全文仍在需求文档澄清记录与知识草案里，RP 里只是就近提示。
    """
    import math
    texts = [" ".join(str(p.get(k) or "") for k in
                      ("title", "rule", "boundary", "source_excerpt")) for p in points]
    out = {id(p): [] for p in points}
    for c in conclusions:
        scores = [ai._overlap_score(str(c).split("→")[0], t) for t in texts]
        best = max(scores or [0])
        if best < 6:
            continue
        floor = max(6, math.ceil(best * 0.75))
        for p, s in zip(points, scores):
            if s >= floor:
                out[id(p)].append(c)
    return out


@router.get("/projects/{pid}/requirements")
def list_requirements(pid: int, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    out = []
    for f in sorted((repo / "requirements").glob("*.md")):
        first = f.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
        st = f.stat()
        out.append({"file_path": f"requirements/{f.name}",
                    "title": first[0].lstrip("# ").strip() if first else f.name,
                    "size_bytes": st.st_size,
                    "updated_at": _iso_ts(st.st_mtime)})
    out.sort(key=lambda r: r["updated_at"] or "", reverse=True)
    return out


def _iso_ts(ts: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


@router.post("/projects/{pid}/requirements")
async def upload_requirement(pid: int, request: Request, db: Session = Depends(get_db)):
    """粘贴（JSON {title,content}）或上传文件（multipart，支持 .docx/.md/.txt）。"""
    project = _project(db, pid)
    if "multipart/form-data" in request.headers.get("content-type", ""):
        form = await request.form()
        upload = form.get("file")
        if upload is None:
            raise HTTPException(400, "缺少 file")
        raw = await upload.read()
        filename = upload.filename or ""
        suffix = Path(filename).suffix.lower()
        if suffix not in (".docx", ".md", ".txt"):
            raise HTTPException(
                400, f"不支持的需求文件格式「{suffix or filename}」，只支持 .docx / .md / .txt")
        if not raw:
            raise HTTPException(400, "上传的需求文件为空")
        title = str(form.get("title") or Path(filename).stem)
        if suffix == ".docx":
            import docx
            try:
                doc = docx.Document(io.BytesIO(raw))
            except Exception as e:
                raise HTTPException(
                    400, f"docx 解析失败，文件可能损坏或不是 Word 文档（{type(e).__name__}），"
                         "请在 Word 里另存为 .docx 后重试")
            lines = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                lines += [" | ".join(c.text for c in row.cells) for row in table.rows]
            content = "\n".join(lines)
        else:
            try:
                content = raw.decode("utf-8-sig")
            except UnicodeDecodeError:  # 中文 .txt 常见 GBK 编码
                content = raw.decode("gb18030", errors="ignore")
        if not content.strip():
            raise HTTPException(400, "需求文件没有可读文本内容（可能是空文档或只有图片）")
    else:
        body = await request.json()
        title, content = body.get("title") or "粘贴需求", body.get("content") or ""
        if not content.strip():
            raise HTTPException(400, "需求内容为空")
    return await save_requirement(db, project, title, content)


# ---------- 对话 ----------
@router.post("/conversations")
def create_conversation(body: schemas.ConversationCreate, db: Session = Depends(get_db)):
    _project(db, body.project_id)
    c = models.Conversation(project_id=body.project_id, title=body.title or "新对话",
                            auto_confirm_plan=body.auto_confirm_plan)
    db.add(c)
    db.commit()
    db.refresh(c)
    audit.add(db, body.project_id, "create_conversation", "conversation", c.id)
    db.commit()
    return _conv_out(c)


@router.get("/projects/{pid}/conversations")
def list_conversations(pid: int, db: Session = Depends(get_db)):
    """会话列表带消息数与主对话标记：主对话=消息最多的链路对话（并列取最早）；
    逐需求点补齐建的会话（标题「需求点 RP-xxxx …」）标 kind=rp，前端折叠分组，
    不再把主对话淹没在列表底部。排序：主对话置顶，其余按 id 倒序。"""
    _project(db, pid)
    from sqlalchemy import func as _func
    rows = (db.query(models.Conversation, _func.count(models.Message.id))
            .outerjoin(models.Message,
                       models.Message.conversation_id == models.Conversation.id)
            .filter(models.Conversation.project_id == pid)
            .group_by(models.Conversation.id)
            .order_by(models.Conversation.id.desc()).all())
    main_id = max(rows, key=lambda r: (r[1], -r[0].id))[0].id if rows else None
    out = []
    for c, count in rows:
        item = _conv_out(c)
        item["message_count"] = count
        item["is_main"] = c.id == main_id
        item["kind"] = "rp" if re.match(r"^需求点\s+RP-\d+", c.title or "") else "chat"
        item["updated_at"] = c.updated_at.isoformat() if c.updated_at else None
        out.append(item)
    out.sort(key=lambda x: (not x["is_main"], -x["id"]))
    return out


@router.get("/conversations/{cid}")
def get_conversation(cid: int, db: Session = Depends(get_db)):
    c = _conv(db, cid)
    msgs = db.query(models.Message).filter_by(conversation_id=cid).order_by(models.Message.id)
    return {**_conv_out(c, db), "messages": [_msg_out(db, m) for m in msgs]}


@router.patch("/conversations/{cid}")
def patch_conversation(cid: int, body: schemas.ConversationPatch, db: Session = Depends(get_db)):
    c = _conv(db, cid)
    if body.auto_confirm_plan is not None:
        c.auto_confirm_plan = body.auto_confirm_plan
    if body.title:
        c.title = body.title
    db.commit()
    return _conv_out(c)


async def _make_plan(db, conv, project, intent, ctx):
    started = time.time()
    _set_conv_progress(conv.id, 2, "正在调用大模型进行需求评审与拆点，请稍候…")
    plan, tool_calls = await ai.make_plan(Path(project.asset_repo_path), intent, ctx)
    plan = _strip_replacement_chars(plan)
    conv.intent, conv.pending_plan_json = intent, json.dumps(plan, ensure_ascii=False)
    conv.stage = "awaiting_plan_confirm"
    db.commit()
    run = _record_run(db, conv, "需求分析" if intent == "functional_case" else "接口规划", tool_calls, started)
    text = plan["summary"] + "\n" + "\n".join(f"- {i}" for i in plan["items"])
    if plan.get("referenced_files"):
        text += "\n引用文件：" + "、".join(plan["referenced_files"])
    if plan.get("knowledge_hits"):
        text += "\n知识出处：" + "、".join(
            f"{h['kb_id']}({h['file']})" for h in plan["knowledge_hits"][:3])
    if (plan.get("context") or {}).get("truncated"):
        text += "\n上下文超预算已截断：" + "；".join(plan["context"]["truncated"])
    review = plan.get("review") or {}
    if review.get("findings"):
        text += "\n需求评审：" + "；".join(
            f"[{CAT_ZH.get(f['category'], f['category'])}·{SEV_ZH.get(f['severity'], f['severity'])}] {f['title']}" for f in review["findings"])
    if plan.get("requirement_points"):
        text += "\n需求点（计划卡可增删改，确认后落盘）：" + "；".join(
            f"{r.get('id') or r.get('key')} {r['title']}" for r in plan["requirement_points"])
    if review.get("questions"):
        text += "\n疑问清单（计划卡逐条回答，高严重未答阻断生成）：" + "；".join(
            f"{q['id']}[{SEV_ZH.get(q['severity'], q['severity'])}] {q['question']}" for q in review["questions"])
    elif plan.get("clarifications"):
        text += "\n待确认：" + "；".join(plan["clarifications"])
    msgs = [_add_msg(db, conv, "assistant", text + "\n（确认后生成草案）", agent_run_id=run.id)]
    if conv.auto_confirm_plan and not ai.blocking_questions(plan):
        msgs += await _generate(db, conv, project)
    elif conv.auto_confirm_plan:
        msgs.append(_add_msg(db, conv, "assistant",
                             "计划自动确认已开启，但有高严重程度疑问未回答，已阻断生成，请在计划卡逐条回答或显式带疑问继续。"))
    return msgs



def _apply_answers(plan, answers):
    """把逐条回答合并进计划疑问清单。高严重项只接受人工回答（answered）或显式待确认（deferred），禁止 AI 默认口径绕过。"""
    by_id = {q["id"]: q for q in (plan.get("review") or {}).get("questions") or []}
    for a in answers or []:
        q = by_id.get(a.id if hasattr(a, "id") else a.get("id"))
        if not q:
            continue
        status = a.status if hasattr(a, "status") else a.get("status", "answered")
        answer = (a.answer if hasattr(a, "answer") else a.get("answer", "")).strip()
        if status == "deferred":
            q["status"], q["answer"] = "deferred", answer
        elif status == "default_accepted":
            # 高严重项不允许采纳默认口径；中/低严重项若已填入文本则作为参考填充，仍不自动进知识库
            if q.get("severity") != "high" and (answer or q.get("suggested_default", "")):
                q["status"], q["answer"] = "default_accepted", answer or q.get("suggested_default", "")
        elif answer:
            q["status"], q["answer"] = "answered", answer
    return plan


def _apply_points(plan, points):
    """计划卡增删改后的需求点合并进计划（None=未编辑，保持原拆点）。"""
    if points is None:
        return plan
    plan["requirement_points"] = [
        {"key": r.key or f"P{i}", "title": r.title.strip(), "rule": r.rule or "",
         "boundary": r.boundary or "", "source_excerpt": r.source_excerpt or "",
         "requirement": r.requirement or plan.get("requirement_file") or ""}
        for i, r in enumerate(points, 1) if r.title.strip()]
    return plan


async def _persist_requirement_points(db, conv, project, plan):
    """确认生成时需求点落盘 RP-xxxx 并 commit；澄清结论写入每点。已落盘不重复。"""
    points = plan.get("requirement_points") or []
    if plan.get("intent") != "functional_case" or not points or plan.get("points_persisted"):
        return []
    repo = Path(project.asset_repo_path)
    conclusions = plan.get("clarification_conclusions") or []
    by_point = _clarifications_by_point(points, conclusions)
    reserved, rels = set(), []
    _set_conv_progress(conv.id, 1, f"正在落盘 {len(points)} 个需求点到 Git 仓库…")
    async with git_repo.repo_lock(str(repo)):
        existing_by_key = {
            (ep.get("title", "").strip(), ep.get("requirement") or ""): ep["id"]
            for ep in rp_svc.scan_requirement_points(repo)
            if ep.get("status") != "deprecated"
        }
        for r in points:
            if r.get("id") and rp_svc.get_requirement_point(repo, r["id"]):
                continue
            req_ref = r.get("requirement") or plan.get("requirement_file") or ""
            matched_id = existing_by_key.get((r.get("title", "").strip(), req_ref))
            if matched_id:
                # 重试幂等：磁盘已有同名同源需求点（如上次 git commit 中断残留），直接复用编号不重复建档
                r["id"] = matched_id
                rels.append(f"{rp_svc.DIR}/{matched_id}.md")
                continue
            r["id"] = rp_svc.next_id(repo, reserved)
            reserved.add(r["id"])
            data = {**r, "status": "active", "version": 1, "knowledge": [],
                    "requirement": req_ref,
                    # 澄清结论全文已写回需求文档+知识草案，RP 只挂与本点相关的
                    "clarifications": "\n".join(
                        f"- {c}" for c in by_point.get(id(r), []))}
            rels.append(rp_svc.write_point(repo, data))
        commit = git_repo.commit_paths(
            repo, f"feat: 需求点落盘 {'、'.join(r['id'] for r in points)}", rels) if rels else ""
    plan["points_persisted"] = True
    audit.add(db, project.id, "persist_requirement_points", "requirement_point",
              ",".join(r["id"] for r in points),
              detail={"requirement_file": plan.get("requirement_file")}, commit_hash=commit)
    db.commit()
    return [_add_msg(db, conv, "system",
                     f"需求点已落盘 {'、'.join(r['id'] + ' ' + r['title'] for r in points)}"
                     + (f"，commit {commit[:8]}" if commit else ""))]


async def _writeback_clarifications(db, conv, project, plan, force):
    """确认生成时：回答写回需求文档「澄清记录」+ commit，并生成知识草案。返回提示消息列表。"""
    questions = (plan.get("review") or {}).get("questions") or []
    if plan.get("intent") != "functional_case" or not questions or plan.get("clarification_written"):
        return []
    plan["clarification_written"] = True
    conclusions, unresolved, lines = [], [], []
    for q in questions:
        if q["status"] == "answered" and (q.get("answer") or "").strip():
            # 只有人工明确回答的口径才作为正式澄清结论并沉淀知识草案
            conclusions.append(f"{q['question']} → {q['answer']}")
            lines.append(f"- {q['id']} [{q['severity']}] {q['question']}\n  - 人工确认：{q['answer']}")
        elif q["status"] == "default_accepted" and q.get("severity") != "high" and (q.get("answer") or "").strip():
            lines.append(f"- {q['id']} [{q['severity']}] {q['question']}\n  - 参考思路（未入知识库）：{q['answer']}")
            unresolved.append(f"{q['id']} {q['question']}（暂按参考：{q['answer']}，待确认）")
        elif q["status"] == "deferred":
            note = f"：{q['answer']}" if q.get("answer") else ""
            lines.append(f"- {q['id']} [{q['severity']}] {q['question']}\n  - 待业务确认（TBD，留痕）{note}")
            unresolved.append(f"{q['id']} {q['question']}（待业务确认）")
        elif force:
            lines.append(f"- {q['id']} [{q['severity']}] {q['question']}\n  - 待业务确认（带疑问继续，强制跳过留痕）")
            unresolved.append(f"{q['id']} {q['question']}（带疑问继续，待确认）")
        else:
            lines.append(f"- {q['id']} [{q['severity']}] {q['question']}\n  - 待业务确认（TBD，不阻断生成）")
            unresolved.append(f"{q['id']} {q['question']}（待确认）")
    plan["clarification_conclusions"] = conclusions
    plan["unresolved_questions"] = unresolved
    msgs = []
    req_file = plan.get("requirement_file")
    if req_file:
        repo = Path(project.asset_repo_path)
        path = repo / req_file
        if path.exists():
            stamp = date.today().isoformat()
            section = (f"\n\n## 澄清记录（{stamp}，对话 #{conv.id}）\n" + "\n".join(lines) + "\n")
            async with git_repo.repo_lock(str(repo)):
                path.write_text(path.read_text(encoding="utf-8").rstrip() + section, encoding="utf-8")
                commit = git_repo.commit_paths(repo, f"docs: 需求澄清记录 {req_file}", [req_file])
            audit.add(db, project.id, "requirement_clarification", "requirement", req_file,
                      detail={"force": force, "questions": len(questions),
                              "answered": len(conclusions)}, commit_hash=commit)
            db.commit()
            msgs.append(_add_msg(db, conv, "system",
                                 f"澄清记录已写回 {req_file} 并提交 {commit[:8]}"
                                 + ("（含带疑问继续留痕）" if force else "")))
    if conclusions:
        draft = await draft_svc.create_draft(
            db, project, "knowledge",
            {"title": f"需求澄清结论（{req_file or '对话需求'}）",
             "content": "需求评审疑问澄清结论：\n" + "\n".join(f"- {c}" for c in conclusions),
             "source_type": "chat_note", "source_ref": req_file or f"conversation:{conv.id}"},
            conversation_id=conv.id)
        msgs.append(_add_msg(db, conv, "assistant",
                             f"澄清结论已生成知识草案 {draft.target_asset_id}，采纳后落入知识库供后续生成引用。",
                             draft_id=draft.id))
    return msgs


async def _generate(db, conv, project):
    plan = json.loads(conv.pending_plan_json)
    _set_conv_progress(conv.id, 0, "正在将澄清记录写回需求文档并生成知识草案…")
    msgs = await _writeback_clarifications(db, conv, project, plan, bool(plan.get("force_continue")))
    msgs += await _persist_requirement_points(db, conv, project, plan)
    conv.pending_plan_json = json.dumps(plan, ensure_ascii=False)
    db.commit()
    started = time.time()
    total_items = len(plan.get("items") or [])
    _set_conv_progress(conv.id, 2, f"正在调用大模型生成功能用例草案（共 {total_items or '若干'} 项）…")
    payloads, tool_calls = await ai.generate_payloads(
        Path(project.asset_repo_path), plan,
        progress_cb=lambda idx, msg: _set_conv_progress(conv.id, idx, msg))
    payloads = _strip_replacement_chars(payloads)
    run = _record_run(db, conv, "writer", tool_calls, started)
    created = []
    for idx, payload in enumerate(payloads, 1):
        _set_conv_progress(conv.id, 3, f"正在执行门禁校验与审稿（第 {idx}/{len(payloads)} 条）…")
        draft = await draft_svc.create_draft(db, project, plan["intent"], payload,
                                             conversation_id=conv.id, heal=True)
        created.append(draft)
        gate = json.loads(draft.gate_result_json)
        heal_note = f"，自愈 {len(gate['heal_history'])} 次" if gate.get("heal_history") else ""
        msgs.append(_add_msg(
            db, conv, "assistant",
            f"草案 {draft.target_asset_id}《{payload.get('title')}》v{draft.version}："
            f"门禁{'通过' if gate['passed'] else '未过 ' + str(len(gate['errors'])) + ' 项 Error'}"
            f"{heal_note}，审稿 {draft.review_status}。请查看草案卡采纳/弃用/继续对话修改。",
            draft_id=draft.id, agent_run_id=run.id))
    conv.stage, conv.active_draft_id, conv.pending_plan_json = "reviewing_draft", created[0].id, None
    db.commit()
    return msgs


async def _handle_message(db, conv, text, referenced_files=None, context_budget=None,
                          skip_user_msg=False):
    project = _project(db, conv.project_id)
    repo = Path(project.asset_repo_path)
    referenced_files = list(dict.fromkeys(
        (referenced_files or []) + context_svc.parse_at_mentions(text)))
    referenced_files = [f for f in referenced_files if context_svc.read_asset(repo, f) is not None]
    # 异步 job 路径用户消息已在请求内落盘（立即可见），后台处理不再重复添加
    msgs = [] if skip_user_msg else [
        _add_msg(db, conv, "user", text, referenced_files=referenced_files)]

    # 任务运行中：取消/重试/跳过立即处理，其余消息排队，步骤间由汇总步骤读取（steering 一期）
    if conv.stage == "task_running":
        task = task_svc.latest_task(db, conv.id)
        if task and task.status in ("running", "failed"):
            if re.search(r"^\s*(取消|不要了|算了|停下?)\s*$", text) or "取消任务" in text:
                task_svc.cancel_task(db, task)
                msgs.append(_add_msg(db, conv, "assistant",
                                     f"任务 #{task.id} 已请求取消，当前步骤在检查点停下。",
                                     task_id=task.id))
                return msgs
            failed_step = next((st for st in task_svc._steps(db, task)
                                if st.status == "failed"), None)
            if task.status == "failed" and failed_step and re.search(r"重试|再试", text):
                task_svc.retry_step(db, task, failed_step.step_key)
                msgs.append(_add_msg(db, conv, "assistant",
                                     f"重试步骤 {failed_step.step_key}「{failed_step.title}」。",
                                     task_id=task.id))
                return msgs
            if task.status == "failed" and failed_step and re.search(r"跳过", text):
                task_svc.skip_step(db, task, failed_step.step_key)
                msgs.append(_add_msg(db, conv, "assistant",
                                     f"跳过步骤 {failed_step.step_key}，继续后续步骤。",
                                     task_id=task.id))
                return msgs
            task_svc.queue_message(db, task, text)
            msgs.append(_add_msg(db, conv, "assistant",
                                 f"任务 #{task.id} 运行中，消息已排队，步骤间会读取；"
                                 "要停下请回复「取消任务」。",
                                 task_id=task.id))
            return msgs
        conv.stage = "idle"  # 任务已结束但 stage 未同步时自愈
        db.commit()

    # 任务计划待确认：确认/取消/调整意见重新规划；显式新任务切出
    if conv.stage == "awaiting_task_confirm":
        task = task_svc.latest_task(db, conv.id)
        if task and task.status == "awaiting_confirm":
            explicit_new = bool(re.search(r"FC-\d{4}.*接口用例|生成.*功能用例", text)) \
                or len(text) > 200
            if explicit_new:
                task_svc.cancel_task(db, task)
                msgs.append(_add_msg(db, conv, "system",
                                     "已切换到新任务，之前的任务计划已取消（零执行）。"))
            elif re.search(r"^\s*(取消|不要了|算了|这不是我要的)\s*$", text) or "取消任务" in text:
                task_svc.cancel_task(db, task)
                msgs.append(_add_msg(db, conv, "assistant",
                                     f"任务计划 #{task.id} 已取消，未执行任何动作。",
                                     task_id=task.id))
                return msgs
            elif re.search(r"^\s*(确认|可以|好的|开始|执行|没问题)\s*[。！!]?\s*$", text):
                try:
                    task_svc.confirm_task(db, task, schemas.TaskConfirm())
                    msgs.append(_add_msg(db, conv, "assistant",
                                         f"任务 #{task.id} 开始执行，进度见任务卡。",
                                         task_id=task.id))
                except ValueError as e:
                    db.rollback()
                    msgs.append(_add_msg(db, conv, "assistant",
                                         f"还不能确认：{e}（在计划卡上选环境/勾选确认，或回复调整意见）",
                                         task_id=task.id))
                return msgs
            else:  # 调整意见：带原任务重新规划，旧计划取消
                if ai.ai_mode() != "real":
                    msgs.append(_add_msg(db, conv, "assistant",
                                         "当前 mock 模式，配置模型（deepseek 起步）后可处理任意任务。"))
                    return msgs
                started = time.time()
                plan, tool_calls = await ai.plan_task(repo, project.id, task.task_text,
                                                      adjustment=text)
                task_svc.cancel_task(db, task)
                new_task = task_svc.create_task(db, conv, project, task.task_text, plan)
                run = _record_run(db, conv, "通用任务", tool_calls, started)
                msgs.append(_add_msg(db, conv, "assistant",
                                     task_svc.plan_message_text(db, new_task),
                                     agent_run_id=run.id, task_id=new_task.id))
                return msgs
        else:
            conv.stage = "idle"
            db.commit()


    # 对话沉淀：「存入知识库：xxx」直接生成 chat_note 草案
    save_match = re.match(r"存入知识库[:：]?\s*(.+)", text, re.S)
    if save_match and conv.stage == "idle":
        content = save_match.group(1).strip()
        draft = await draft_svc.create_draft(
            db, project, "knowledge",
            {"title": content.splitlines()[0][:30], "content": content,
             "source_type": "chat_note", "source_ref": f"conversation:{conv.id}"},
            conversation_id=conv.id)
        msgs.append(_add_msg(db, conv, "assistant",
                             f"已生成知识草案 {draft.target_asset_id}（对话沉淀），采纳后落入知识库。",
                             draft_id=draft.id))
        return msgs

    # 知识问答：带出处回答（知识问答 Agent / mock 检索组装）
    if conv.stage == "idle" and re.search(r"知识库|查知识|规则是什么|什么是|为什么|问一下", text) \
            and not re.search(r"生成|巡检|补|重跑|同步|检查|执行|跑一|统计|覆盖|删除|采纳", text):
        started = time.time()
        result, tool_calls = await ai.answer_knowledge(repo, text)
        run = _record_run(db, conv, "知识问答", tool_calls, started)
        msgs.append(_add_msg(db, conv, "assistant", result["answer"], agent_run_id=run.id))
        return msgs

    # 失败分析联动：报告页「AI 分析失败」跳对话预填「分析执行报告 #<id> …」
    exec_match = re.search(r"(?:执行报告|执行|exec)\s*#?(\d+)", text)
    if exec_match and re.search(r"分析|分流|失败原因", text):
        eid = int(exec_match.group(1))
        execution = db.get(models.Execution, eid)
        report = report_svc.load_report(execution.report_path) if execution else None
        if not execution or execution.project_id != conv.project_id or not report:
            msgs.append(_add_msg(db, conv, "assistant", f"执行 #{eid} 报告不存在或不属于当前项目。"))
            return msgs
        started = time.time()
        analysis, tool_calls = await ai.analyze_failure(repo, report)
        run = _record_run(db, conv, "失败分析", tool_calls, started)
        lines = [f"执行 #{eid}（{execution.api_case_id}）失败分析：{analysis['category_label']}"
                 f"（置信度 {analysis['confidence']}，ai_mode={analysis['ai_mode']}）",
                 analysis["reason"]]
        if analysis.get("evidence"):
            lines.append("证据：\n" + "\n".join(f"- {e}" for e in analysis["evidence"]))
        if analysis.get("suggestions"):
            lines.append("建议：\n" + "\n".join(f"- {x}" for x in analysis["suggestions"]))
        lines.append(f"报告：/reports/{eid}")
        msgs.append(_add_msg(db, conv, "assistant", "\n".join(lines), agent_run_id=run.id))
        return msgs

    # 显式新任务优先于当前阶段：草案评审中说「为 FC-0001 生成接口用例」不能被当成修订草案
    explicit_new = bool(re.search(r"FC-\d{4}.*接口用例|生成接口用例|生成.*功能用例", text)) or len(text) > 200
    if explicit_new and conv.stage in ("reviewing_draft", "awaiting_plan_confirm"):
        conv.stage, conv.active_draft_id, conv.pending_plan_json = "idle", None, None
        db.commit()
        msgs.append(_add_msg(db, conv, "system", "已切换到新任务，之前的草案/计划保留在对话记录中。"))
    if conv.stage == "awaiting_plan_confirm":
        if re.search(r"^\s*(取消|不要了|算了|取消计划|不生成了)\s*[。！!]?\s*$", text):
            conv.stage, conv.pending_plan_json = "idle", None
            db.commit()
            msgs.append(_add_msg(db, conv, "assistant", "计划已取消。"))
        elif "带疑问继续" in text:
            plan = json.loads(conv.pending_plan_json)
            plan["force_continue"] = True
            conv.pending_plan_json = json.dumps(plan, ensure_ascii=False)
            db.commit()
            msgs.append(_add_msg(db, conv, "system", "用户显式带疑问继续，跳过高严重疑问阻断（留痕）。"))
            msgs += await _generate(db, conv, project)
        elif re.search(r"^\s*(确认|可以|好的|生成|开始|没问题|确认生成|就这样|行)\s*[。！!]?\s*$", text):
            plan = json.loads(conv.pending_plan_json)
            blocking = ai.blocking_questions(plan)
            if blocking:
                msgs.append(_add_msg(db, conv, "assistant",
                                     "有高严重程度疑问未回答，已阻断生成：" +
                                     "；".join(f"{q['id']} {q['question']}" for q in blocking) +
                                     "\n请在计划卡逐条回答/采纳建议默认/标记暂不处理，或回复「带疑问继续」强制跳过。"))
            else:
                msgs += await _generate(db, conv, project)
        else:  # 计划调整意见并入 instruction，重新出计划（保留需求/冲突/上下文）
            plan = json.loads(conv.pending_plan_json)
            plan["instruction"] = (plan.get("instruction") or "") + " " + text
            ctx = {"requirement_text": "", "instruction": plan["instruction"],
                   "requirement_file": plan.get("requirement_file"), "fc_id": plan.get("fc_id"),
                   "context": plan.get("context"), "conflicts": plan.get("conflicts"),
                   "references": plan.get("references"),
                   "referenced_files": plan.get("referenced_files"),
                   "knowledge_hits": plan.get("knowledge_hits"),
                   "requirement_points": plan.get("requirement_points"),
                   "fc": next((f for f in cases.scan_functional_cases(repo) if f["id"] == plan.get("fc_id")), {})}
            msgs += await _make_plan(db, conv, project, plan["intent"], ctx)
        return msgs

    if conv.stage == "reviewing_draft" and conv.active_draft_id:
        draft = db.get(models.Draft, conv.active_draft_id)
        if text.strip() in ("采纳", "确认采纳"):
            result = await draft_svc.adopt_draft(db, project, draft, confirm_warnings=True)
            msgs.append(_add_msg(db, conv, "assistant",
                                 f"已采纳 {draft.target_asset_id}，commit {result.get('commit_hash', '')[:8]}"
                                 if result["ok"] else "门禁未过，不能采纳，请先修改。", draft_id=draft.id))
            return msgs
        if text.strip() in ("弃用", "不要了"):
            draft_svc.discard_draft(db, project, draft)
            msgs.append(_add_msg(db, conv, "assistant", f"已弃用 {draft.target_asset_id}。", draft_id=draft.id))
            return msgs
        started = time.time()
        payload, tool_calls = await ai.revise_payload(
            repo, draft.kind, json.loads(draft.payload_json), text,
            json.loads(draft.gate_result_json).get("items", []),
            draft_svc.draft_out(db, draft, with_versions=False)["findings"])
        run = _record_run(db, conv, "writer-修订", tool_calls, started)
        new = await draft_svc.create_draft(db, project, draft.kind, payload, conversation_id=conv.id,
                                           parent=draft, heal=True)
        conv.active_draft_id = new.id
        db.commit()
        gate = json.loads(new.gate_result_json)
        msgs.append(_add_msg(db, conv, "assistant",
                             f"已生成 {new.target_asset_id} v{new.version}，门禁{'通过' if gate['passed'] else '未过'}，"
                             f"审稿{'完成' if new.review_status == 'done' else new.review_status}，diff 见草案卡。",
                             draft_id=new.id, agent_run_id=run.id))
        return msgs

    # idle：意图分流
    fc_match = re.search(r"FC-\d{4}", text)
    if "接口用例" in text and fc_match:
        fc = next((f for f in cases.scan_functional_cases(repo)
                   if f["id"] == fc_match.group()), None)
        if fc:
            msgs += await _make_plan(db, conv, project, "api_case",
                                     {"fc": fc, "fc_id": fc["id"], "instruction": text})
            return msgs
    req_file_match = re.search(r"requirements/[\w\-.]+\.md", text)
    referenced_req = next((f for f in referenced_files
                           if f.startswith("requirements/")), None)
    # 明确的任务指令（写接口用例/巡检/执行/跑通）走任务 Agent，不因篇幅长或含业务词误判为需求粘贴
    task_like = bool(re.search(r"接口用例|巡检|执行|跑通|补覆盖|重跑", text)) and "功能用例" not in text
    if not task_like and (req_file_match or referenced_req or len(text) > 200 \
            or ("功能用例" in text and "生成" in text) \
            or (len(text) > 60 and re.search(r"需求|业务规则|验收|委托|下单|资金", text))):
        if req_file_match and (repo / req_file_match.group()).exists():
            req_file = req_file_match.group()
            req_text = (repo / req_file).read_text(encoding="utf-8")
        elif referenced_req:
            req_file = referenced_req
            req_text = (repo / req_file).read_text(encoding="utf-8")
        elif _is_instruction(text):
            # 对话指令不落盘：引用已录入需求按标题找回原文件；没指明用最新需求；
            # 指明了却找不到/还没有需求时提示先录入，绝不把指令存成伪需求
            req_file = _find_requirement_by_title(repo, text)
            if not req_file and re.search(r"《.+?》", text):
                msgs.append(_add_msg(
                    db, conv, "assistant",
                    "没找到指令里引用的已录入需求文档，请先在需求页上传/录入该需求，"
                    "或用 @ 引用已录入的需求文件后重新发送（指令本身不会被存成需求）。"))
                return msgs
            if not req_file:
                files = sorted((repo / "requirements").glob("*.md"))
                if not files:
                    msgs.append(_add_msg(db, conv, "assistant",
                                         "还没有已录入需求，请先粘贴需求文字或上传需求文档，"
                                         "再发指令生成用例。"))
                    return msgs
                req_file = f"requirements/{files[-1].name}"
            req_text = (repo / req_file).read_text(encoding="utf-8")
        elif _is_requirement_paste(text):
            heading = re.search(r"(?m)^#\s+(.+)$", text)
            title = (heading.group(1).strip()[:40] if heading else
                     "委托下单需求" if "委托" in text else
                     (text.splitlines()[0][:20] or "粘贴需求"))
            saved = await save_requirement(db, project, title, text)
            req_file, req_text = saved["file_path"], text
            msgs.append(_add_msg(db, conv, "system", f"需求已落盘 {req_file}，commit {saved['commit_hash'][:8]}"))
        else:  # 短指令：用最新需求文件
            files = sorted((repo / "requirements").glob("*.md"))
            if not files:
                msgs.append(_add_msg(db, conv, "assistant", "还没有需求，请粘贴需求文字或上传需求文档。"))
                return msgs
            req_file = f"requirements/{files[-1].name}"
            req_text = files[-1].read_text(encoding="utf-8")
        assembled = context_svc.assemble(repo, req_text, referenced_files,
                                         requirement_file=req_file, budget=context_budget)
        conflicts = knowledge.detect_conflicts(repo, req_text, req_file or "本轮需求")
        conflict_rows = record_conflicts(db, project.id, conflicts, conversation_id=conv.id)
        msgs += await _make_plan(db, conv, project, "functional_case",
                                 {"requirement_text": req_text, "requirement_file": req_file,
                                  "instruction": text,
                                  "context": {k: assembled[k] for k in
                                              ("sections", "truncated", "budget", "total_chars", "text")},
                                  "conflicts": [conflict_out(c) for c in conflict_rows],
                                  "references": assembled["references"],
                                  "referenced_files": referenced_files,
                                  "knowledge_hits": assembled["knowledge_hits"]})
        return msgs
    # 其余全部 → 通用任务 Agent（巡检/补覆盖/重跑/统计/组合任务/模糊句）
    if ai.ai_mode() != "real":
        msgs.append(_add_msg(db, conv, "assistant",
                             "当前 mock 模式，配置模型（deepseek 起步）后可处理任意任务"
                             "（如「对所有 GET 接口做巡检」「把未覆盖接口补上用例」）。\n"
                             "mock 下仍可：粘贴需求生成功能用例、说「为 FC-0001 生成接口用例」、"
                             "问知识库规则、存入知识库。"))
        return msgs
    started = time.time()
    plan, tool_calls = await ai.plan_task(repo, project.id, text)
    task = task_svc.create_task(db, conv, project, text, plan)
    run = _record_run(db, conv, "通用任务", tool_calls, started)
    msgs.append(_add_msg(db, conv, "assistant", task_svc.plan_message_text(db, task),
                         agent_run_id=run.id, task_id=task.id))
    return msgs


@router.post("/conversations/{cid}/messages", status_code=202)
async def send_message(cid: int, body: schemas.MessageCreateV2, request: Request, db: Session = Depends(get_db)):
    """异步发送：用户消息立即落盘，评审/生成/任务规划转后台 job 立即返回 202。

    前端轮询 GET /conversations/{cid} 的 conversation.job
    （status=running/done/failed/cancelled，含 elapsed_ms/error/retryable）
    与 messages，直到 job 非 running；失败点重试走 POST .../retry-job。
    长需求不再占 HTTP 连接，隧道/代理超时不会 502 丢结果。
    """
    conv = _conv(db, cid)
    text = body.content.strip()
    if not text:
        raise HTTPException(422, "消息内容不能为空")
    running = (db.query(models.ConversationJob)
               .filter_by(conversation_id=cid, status="running").first())
    if running:
        raise HTTPException(409, {"message": "上一条还在处理中（评审/生成进行中），"
                                  "请等它完成或失败后再发送",
                                  "code": "job_running", "job": _job_out(running)})
    project = _project(db, conv.project_id)
    repo = Path(project.asset_repo_path)
    referenced = list(dict.fromkeys(
        (body.referenced_files or []) + context_svc.parse_at_mentions(text)))
    referenced = [f for f in referenced if context_svc.read_asset(repo, f) is not None]
    user_msg = _add_msg(db, conv, "user", text, referenced_files=referenced)
    job = _create_job(db, conv, "message",
                      {"content": text, "referenced_files": referenced,
                       "context_budget": body.context_budget})
    db.refresh(conv)
    return {"conversation": _conv_out(conv, db), "job": _job_out(job),
            "cancelled": False, "messages": [_msg_out(db, user_msg)]}


@router.post("/conversations/{cid}/retry-job", status_code=202)
def retry_job(cid: int, db: Session = Depends(get_db)):
    """重试最近一个 failed/cancelled 的对话 job（同 payload 重跑，不重复添加用户消息）。"""
    conv = _conv(db, cid)
    last = _latest_job(db, cid)
    if not last or last.status not in ("failed", "cancelled"):
        raise HTTPException(409, {"message": "当前没有可重试的失败处理",
                                  "code": "no_retryable_job",
                                  "job": _job_out(last) if last else None})
    if last.kind == "confirm_plan" and (
            conv.stage != "awaiting_plan_confirm" or not conv.pending_plan_json):
        raise HTTPException(409, {"message": "计划已不在待确认状态，无法重试生成；"
                                  "请重新发送需求或在对话中继续",
                                  "code": "plan_not_pending"})
    job = _create_job(db, conv, last.kind, json.loads(last.payload_json or "{}"))
    db.refresh(conv)
    return {"conversation": _conv_out(conv, db), "job": _job_out(job),
            "cancelled": False, "messages": []}


@router.put("/conversations/{cid}/plan-answers")
def save_plan_answers(cid: int, body: schemas.PlanConfirm, db: Session = Depends(get_db)):
    """逐条保存疑问回答（不生成），刷新页面不丢。"""
    conv = _conv(db, cid)
    if conv.stage != "awaiting_plan_confirm" or not conv.pending_plan_json:
        raise HTTPException(409, "当前没有待确认计划")
    plan = _apply_points(_apply_answers(json.loads(conv.pending_plan_json), body.answers),
                         body.requirement_points)
    conv.pending_plan_json = json.dumps(plan, ensure_ascii=False)
    db.commit()
    return _conv_out(conv)


@router.post("/conversations/{cid}/confirm-plan", status_code=202)
async def confirm_plan(cid: int, body: schemas.PlanConfirm | None = None,
                       db: Session = Depends(get_db)):
    """确认计划后生成转后台 job 立即返回 202（轮询/重试同 send_message）。

    高严重疑问阻断仍同步校验并 409 返回，不进后台。
    """
    conv = _conv(db, cid)
    if conv.stage != "awaiting_plan_confirm" or not conv.pending_plan_json:
        raise HTTPException(409, "当前没有待确认计划")
    body = body or schemas.PlanConfirm()
    plan = _apply_points(_apply_answers(json.loads(conv.pending_plan_json), body.answers),
                         body.requirement_points)
    blocking = ai.blocking_questions(plan)
    if blocking and not body.force:
        conv.pending_plan_json = json.dumps(plan, ensure_ascii=False)
        db.commit()
        raise HTTPException(409, {"message": "有高严重程度疑问未回答，已阻断生成；"
                                  "逐条回答/采纳建议默认/标记暂不处理，或带疑问继续",
                                  "blocking_questions": blocking})
    plan["force_continue"] = bool(body.force and blocking)
    conv.pending_plan_json = json.dumps(plan, ensure_ascii=False)
    db.commit()
    msgs = []
    if plan["force_continue"]:
        msgs.append(_add_msg(db, conv, "system", "用户显式带疑问继续，跳过高严重疑问阻断（留痕）。"))
    job = _create_job(db, conv, "confirm_plan", {"force": bool(body.force)})
    db.refresh(conv)
    return {"conversation": _conv_out(conv, db), "job": _job_out(job),
            "cancelled": False, "messages": [_msg_out(db, m) for m in msgs]}


@router.post("/conversations/{cid}/cancel-generation")
def cancel_generation(cid: int, db: Session = Depends(get_db)):
    """停止生成：取消正在跑的 send/confirm-plan 请求；通用任务走任务取消。"""
    conv = _conv(db, cid)
    entry = _inflight.get(cid)
    if entry and not entry[1].done():
        _cancel_requested.add(cid)
        entry[0].call_soon_threadsafe(entry[1].cancel)
        return {"cancelled": True, "mode": "generation",
                "message": "已请求停止生成"}
    job = _latest_job(db, cid)
    if job and job.status == "running":
        # job 已建但后台 task 尚未注册进 _inflight（或刚跑完待落状态）：
        # 短暂等待复查，注册了就取消、已结束就如实回报，不留残余停止意图
        _cancel_requested.add(cid)
        for _ in range(20):
            time.sleep(0.05)
            entry = _inflight.get(cid)
            if entry and not entry[1].done():
                entry[0].call_soon_threadsafe(entry[1].cancel)
                return {"cancelled": True, "mode": "generation", "job_id": job.id,
                        "message": "已请求停止生成"}
            db.expire_all()
            job = _latest_job(db, cid)
            if not job or job.status != "running":
                _cancel_requested.discard(cid)
                return {"cancelled": False,
                        "message": "生成刚完成，没有可停止的内容"}
        return {"cancelled": True, "mode": "generation", "job_id": job.id,
                "message": "已请求停止生成"}
    if conv.stage in ("task_running", "awaiting_task_confirm"):
        task = task_svc.latest_task(db, cid)
        if task and task.status in ("running", "awaiting_confirm", "failed"):
            task_svc.cancel_task(db, task)
            return {"cancelled": True, "mode": "task", "task_id": task.id,
                    "message": f"任务 #{task.id} 已请求取消，当前步骤在检查点停下"}
    return {"cancelled": False, "message": "当前没有正在生成的内容"}


@router.post("/conversations/{cid}/cancel-plan")
def cancel_plan(cid: int, db: Session = Depends(get_db)):
    conv = _conv(db, cid)
    pending = (db.query(models.Draft)
               .filter_by(conversation_id=cid, status="pending")
               .order_by(models.Draft.id).all())
    if conv.stage == "awaiting_task_confirm":
        task = task_svc.latest_task(db, cid)
        if task and task.status == "awaiting_confirm":
            task_svc.cancel_task(db, task)
    was_reviewing = conv.stage == "reviewing_draft"
    conv.stage, conv.pending_plan_json, conv.active_draft_id = "idle", None, None
    db.commit()
    out = _conv_out(conv)
    out["pending_draft_ids"] = [d.id for d in pending]
    if pending:
        # 取消计划/退出评审不删草案，明确提示仍保留，避免误以为已清理
        note = (f"已回到空闲；本会话仍有 {len(pending)} 条待处理草案保留"
                f"（{'、'.join(d.target_asset_id for d in pending)}），"
                "可在对话记录/草案列表中继续采纳或弃用。")
        _add_msg(db, conv, "system", note)
        out["message"] = note
    elif was_reviewing:
        out["message"] = "已退出草案评审，回到空闲。"
    return out


# ---------- 草案 ----------
@router.post("/projects/{pid}/drafts")
async def create_draft_direct(pid: int, body: schemas.DraftCreate, db: Session = Depends(get_db)):
    """人工/外部直接建草案：跑门禁+审稿，不自愈（人改的内容如实暴露门禁结果）。"""
    if body.kind not in draft_svc.DRAFT_KINDS:
        raise HTTPException(422, f"未知草案类型 {body.kind}（可选: {', '.join(draft_svc.DRAFT_KINDS)}）")
    if not body.payload:
        raise HTTPException(422, f"{body.kind} 草案 payload 不能为空")
    draft = await draft_svc.create_draft(db, _project(db, pid), body.kind, body.payload,
                                         conversation_id=body.conversation_id, heal=False)
    audit.add(db, pid, "create_draft", body.kind, draft.target_asset_id,
              detail={"draft_id": draft.id, "version": draft.version})
    db.commit()
    return draft_svc.draft_out(db, draft)


@router.get("/drafts/{did}")
def get_draft(did: int, db: Session = Depends(get_db)):
    draft = db.get(models.Draft, did)
    if not draft:
        raise HTTPException(404, "草案不存在")
    return draft_svc.draft_out(db, draft)


@router.put("/drafts/{did}")
async def edit_draft(did: int, body: schemas.DraftEdit, db: Session = Depends(get_db)):
    """手动编辑保存新版：功能用例表单 payload / 接口用例 YAML 文本，同样过门禁+审稿。"""
    draft = db.get(models.Draft, did)
    if not draft:
        raise HTTPException(404, "草案不存在")
    if draft.status != "pending":
        raise HTTPException(409, f"草案状态 {draft.status} 不可编辑")
    if body.yaml_text is not None and draft.kind == "custom_function":
        payload = {**json.loads(draft.payload_json), "code": body.yaml_text}
    elif body.yaml_text is not None and draft.kind == "knowledge":
        payload = {**json.loads(draft.payload_json), "content": body.yaml_text}
    elif body.yaml_text is not None:
        try:
            payload = yaml.safe_load(body.yaml_text)
        except yaml.YAMLError as e:
            raise HTTPException(400, f"YAML 解析失败: {e}")
    else:
        payload = body.payload or {}
    new = await draft_svc.create_draft(db, _project(db, draft.project_id), draft.kind, payload,
                                       conversation_id=draft.conversation_id, parent=draft, heal=False)
    audit.add(db, draft.project_id, "edit_draft", draft.kind, new.target_asset_id,
              detail={"draft_id": new.id, "version": new.version, "parent_draft_id": draft.id})
    db.commit()
    if draft.conversation_id:
        conv = db.get(models.Conversation, draft.conversation_id)
        if conv and conv.active_draft_id == draft.id:
            conv.active_draft_id = new.id
            db.commit()
        _add_msg(db, conv, "assistant", f"手动编辑保存为 {new.target_asset_id} v{new.version}。",
                 draft_id=new.id) if conv else None
    return draft_svc.draft_out(db, new)


@router.post("/drafts/{did}/adopt")
async def adopt(did: int, body: schemas.AdoptRequest, db: Session = Depends(get_db)):
    draft = db.get(models.Draft, did)
    if not draft:
        raise HTTPException(404, "草案不存在")
    if draft.status != "pending":
        raise HTTPException(409, f"草案状态 {draft.status} 不可采纳")
    result = await draft_svc.adopt_draft(db, _project(db, draft.project_id), draft, body.confirm_warnings)
    if not result["ok"]:
        return JSONResponse(status_code=result["code"], content=result)
    return result


@router.post("/conversations/{cid}/adopt-all-drafts")
async def adopt_all_drafts(cid: int, body: schemas.AdoptRequest, db: Session = Depends(get_db)):
    """一键全部采纳本对话待采纳草案：逐条重跑门禁，失败单独报不阻断其余。"""
    conv = db.get(models.Conversation, cid)
    if not conv:
        raise HTTPException(404, "对话不存在")
    project = _project(db, conv.project_id)
    drafts = (db.query(models.Draft)
              .filter_by(conversation_id=cid, status="pending")
              .order_by(models.Draft.id).all())
    adopted, failed = [], []
    for draft in drafts:
        try:
            result = await draft_svc.adopt_draft(db, project, draft, body.confirm_warnings)
        except Exception as e:
            db.rollback()
            failed.append({"draft_id": draft.id, "target_asset_id": draft.target_asset_id,
                           "message": f"{type(e).__name__}: {e}"})
            continue
        if result.get("ok"):
            adopted.append({"draft_id": draft.id, "target_asset_id": draft.target_asset_id,
                            "file_path": result.get("file_path"),
                            "commit_hash": result.get("commit_hash")})
        else:
            gate = result.get("gate_result") or {}
            msgs = [i["message"] for i in gate.get("items", []) if i.get("level") == "error"]
            failed.append({"draft_id": draft.id, "target_asset_id": draft.target_asset_id,
                           "message": result.get("message") or "；".join(msgs) or "门禁未通过"})
    if adopted and conv.active_draft_id in {a["draft_id"] for a in adopted}:
        conv.active_draft_id = None
        if conv.stage == "reviewing_draft":
            conv.stage = "idle"
        db.commit()
    _add_msg(db, conv, "system",
             f"全部采纳完成：成功 {len(adopted)} 条"
             + (f"，失败 {len(failed)} 条（" + "；".join(
                 f"{f['target_asset_id']}: {f['message']}" for f in failed) + "）" if failed else ""))
    return {"adopted": adopted, "failed": failed,
            "adopted_count": len(adopted), "failed_count": len(failed)}


@router.post("/drafts/{did}/discard")
def discard(did: int, db: Session = Depends(get_db)):
    draft = db.get(models.Draft, did)
    if not draft:
        raise HTTPException(404, "草案不存在")
    if draft.status != "pending":
        raise HTTPException(409, f"草案状态 {draft.status} 不可弃用")
    return draft_svc.discard_draft(db, _project(db, draft.project_id), draft)
