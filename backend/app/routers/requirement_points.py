from __future__ import annotations
"""需求点路由：追溯视图、途中补充（手动/AI 补点）、改规则传导需复查、一键生成/修订草案。"""
import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..services import ai, audit, cases, drafts as draft_svc, git_repo, mask, paging
from ..services import impacts as impact_svc
from ..services import requirement_points as rp_svc

router = APIRouter(prefix="/api", tags=["requirement-points"])


def _project(db, pid):
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def _content_hash(repo: Path, point: dict) -> str:
    """需求点文件哈希作乐观锁版本：打开编辑时带回，保存时对不上即冲突。"""
    f = repo / (point.get("file") or "")
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""


def _pending_review_fcs(db, pid) -> set[str]:
    return {i.affected_asset_id for i in db.query(models.Impact).filter_by(
        project_id=pid, source_type="requirement_point",
        affected_asset_type="functional_case", status="pending")}


@router.get("/projects/{pid}/requirement-points")
def list_points(pid: int, keyword: str = "", page: int = 1, page_size: int = 50,
                db: Session = Depends(get_db)):
    """追溯列表：服务端分页+搜索；summary 始终全量口径，不受分页/搜索影响。"""
    repo = Path(_project(db, pid).asset_repo_path)
    traced = rp_svc.trace(repo, _pending_review_fcs(db, pid))

    def search_values(rp):
        return [rp.get("id"), rp.get("title"), rp.get("rule"), rp.get("boundary"),
                rp.get("requirement"), rp.get("coverage_status"),
                *[fc["id"] for fc in rp.get("functional_cases") or []],
                *(rp.get("api_cases") or [])]

    for pt in traced["points"]:
        pt["content_hash"] = _content_hash(repo, pt)
    out = paging.paginate(traced["points"], keyword, search_values, page, page_size)
    out["points"] = out.pop("items")  # 保持原字段名 points
    out["summary"] = traced["summary"]
    return out


@router.get("/projects/{pid}/requirement-points/{rp_id}")
def get_point(pid: int, rp_id: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    point = next((r for r in rp_svc.trace(repo, _pending_review_fcs(db, pid))["points"]
                  if r["id"] == rp_id), None)
    if not point:
        raise HTTPException(404, "需求点不存在")
    return {**point, "content_hash": _content_hash(repo, point)}


@router.post("/projects/{pid}/requirement-points")
async def create_point(pid: int, body: schemas.RequirementPointCreate,
                       db: Session = Depends(get_db)):
    """途中补充新需求点：落盘 commit，初始未覆盖。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    if not body.title.strip():
        raise HTTPException(422, "需求点标题不能为空")
    async with git_repo.repo_lock(str(repo)):
        data = {"id": rp_svc.next_id(repo), "title": body.title.strip(),
                "requirement": body.requirement or "", "status": "active", "version": 1,
                "knowledge": body.knowledge or [], "source_excerpt": body.source_excerpt or "",
                "rule": body.rule or "", "boundary": body.boundary or "",
                "clarifications": body.clarifications or ""}
        rel = rp_svc.write_point(repo, data)
        commit = git_repo.commit_paths(repo, f"feat: 新增需求点 {data['id']} {data['title']}", [rel])
    audit.add(db, pid, "create_requirement_point", "requirement_point", data["id"],
              detail={"title": data["title"]}, commit_hash=commit)
    db.commit()
    return {**data, "file": rel, "coverage_status": "uncovered", "commit_hash": commit,
            "content_hash": _content_hash(repo, {"file": rel})}


@router.put("/projects/{pid}/requirement-points/{rp_id}")
async def update_point(pid: int, rp_id: str, body: schemas.RequirementPointUpdate,
                       db: Session = Depends(get_db)):
    """改需求点：规则/边界变化时关联功能用例标记需复查（pending impact）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    if body.status is not None and body.status not in ("active", "deprecated"):
        raise HTTPException(422, f"status 只能是 active/deprecated，当前 {body.status}")
    async with git_repo.repo_lock(str(repo)):
        return await _update_point_locked(db, pid, project, repo, rp_id, body)


async def _update_point_locked(db, pid, project, repo, rp_id, body):
    # 读旧值/冲突校验/落盘全在 repo_lock 内，两个并发编辑不会都基于旧值后写覆盖先写
    old = rp_svc.get_requirement_point(repo, rp_id)
    if not old:
        raise HTTPException(404, "需求点不存在")
    if body.base_hash is not None and body.base_hash != _content_hash(repo, old):
        raise HTTPException(409, f"需求点 {rp_id} 已被他人修改，请刷新后重新编辑，"
                                 "避免覆盖他人的修改")
    data = dict(old)
    for field in ("title", "rule", "boundary", "requirement", "status",
                  "source_excerpt", "clarifications"):
        value = getattr(body, field)
        if value is not None:
            data[field] = value.strip() if isinstance(value, str) else value
    if body.knowledge is not None:
        data["knowledge"] = body.knowledge
    if not data["title"]:
        raise HTTPException(422, "需求点标题不能为空")
    rule_changed = (data.get("rule") or "") != (old.get("rule") or "") or \
        (data.get("boundary") or "") != (old.get("boundary") or "")
    if rule_changed:
        data["version"] = int(old.get("version") or 1) + 1
    rel = rp_svc.write_point(repo, data)
    commit = git_repo.commit_paths(repo, f"feat: 更新需求点 {rp_id} {data['title']}", [rel])
    created = []
    if rule_changed:
        created = [i.id for i in impact_svc.create_rp_impacts(db, project, repo, old, data)]
    audit.add(db, pid, "update_requirement_point", "requirement_point", rp_id,
              detail={"rule_changed": rule_changed, "impacts": created}, commit_hash=commit)
    db.commit()
    point = next(r for r in rp_svc.trace(repo, _pending_review_fcs(db, pid))["points"]
                 if r["id"] == rp_id)
    return {**point, "commit_hash": commit, "created_impacts": created,
            "content_hash": _content_hash(repo, point)}


@router.post("/projects/{pid}/requirement-points/suggest")
async def suggest_points(pid: int, body: schemas.RequirementPointSuggest,
                         db: Session = Depends(get_db)):
    """AI 补点建议（不落盘）：给一段补充需求文字，拆成候选需求点供逐条确认创建。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    if not body.text.strip():
        raise HTTPException(422, "补充需求文字不能为空")
    ctx = {"requirement_text": body.text, "requirement_file": body.requirement or ""}
    # 失败绝不静默：统一 detail={message, code, retryable}，前端提示+可重试
    try:
        if ai.ai_mode() == "real":
            plan, _ = await ai.make_plan(repo, "functional_case", ctx)
            points = plan.get("requirement_points") or []
        else:
            points = ai._mock_split_points(body.text, ctx)
    except ai.ModelTimeoutError as exc:
        raise HTTPException(504, {"message": f"AI 补点失败：{exc}",
                                  "code": "model_timeout", "retryable": True})
    except ai.ModelGatewayError as exc:
        raise HTTPException(429 if exc.status_code == 429 else 502,
                            {"message": f"AI 补点失败：{exc}",
                             "code": "model_gateway_error", "retryable": True,
                             "gateway_status": exc.status_code})
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, {
            "message": "AI 补点失败："
                       f"{mask.mask_text(f'{type(exc).__name__}: {exc}')[:300]}"
                       "。请检查设置页网关地址、API Key 与模型名（可用测试连接验证），修正后重试",
            "code": "ai_suggest_failed", "retryable": True})
    if not points:
        raise HTTPException(502, {
            "message": "AI 补点未拆出候选需求点：补充文字可能太短或模型未返回结果，"
                       "请补充业务规则后重试，或改用手动新增需求点",
            "code": "ai_suggest_empty", "retryable": True})
    existing = {r["title"] for r in rp_svc.scan_requirement_points(repo)}
    for r in points:
        r["duplicate"] = r["title"] in existing
    return {"ai_mode": ai.ai_mode(), "points": points}


async def execute_rp_generate_draft(db: Session, conv: models.Conversation, rp_id: str,
                                    progress_cb=None):
    """后台 job 实际执行：为指定需求点生成/修订功能用例草案，避免长耗时阻塞 HTTP 触发 502。"""
    project = _project(db, conv.project_id)
    repo = Path(project.asset_repo_path)
    if progress_cb:
        progress_cb(0, f"正在加载需求点 {rp_id} 上下文与关联用例…")
    point = next((r for r in rp_svc.trace(repo, _pending_review_fcs(db, project.id))["points"]
                  if r["id"] == rp_id), None)
    if not point:
        raise ValueError(f"需求点 {rp_id} 不存在或已被删除")
    linked = point["functional_cases"]
    if linked and point["coverage_status"] == "needs_review":
        review_rows = [r for r in linked if r["needs_review"]]
        drafts = []
        for idx, row in enumerate(review_rows, 1):
            if progress_cb:
                progress_cb(1, f"正在调用模型修订关联功能用例 {row['id']}（{idx}/{len(review_rows)}）…")
            fc = next(f for f in cases.scan_functional_cases(repo) if f["id"] == row["id"])
            payload, _ = await ai.revise_payload(
                repo, "functional_case", fc,
                f"需求点 {rp_id}《{point['title']}》规则已变更：{point.get('rule', '')}；"
                f"边界/异常：{point.get('boundary', '')}。请同步修订本用例的步骤与验证点预期。",
                [], [])
            payload["requirement_points"] = sorted(
                set(payload.get("requirement_points") or []) | {rp_id})
            if progress_cb:
                progress_cb(2, f"正在对修订草案执行门禁校验与审稿（{idx}/{len(review_rows)}）…")
            drafts.append(await draft_svc.create_draft(
                db, project, "functional_case", payload, conversation_id=conv.id, heal=True))
        conv.stage, conv.active_draft_id = "reviewing_draft", drafts[0].id
        for d in drafts:
            db.add(models.Message(
                conversation_id=conv.id, role="assistant",
                content=f"已为需求点 {rp_id}《{point['title']}》修订功能用例草案 "
                        f"{d.target_asset_id}，请在草案卡采纳/弃用/继续对话修改。",
                draft_id=d.id,
                referenced_files_json=json.dumps([point["file"]], ensure_ascii=False)))
        audit.add(db, project.id, "rp_generate_draft", "requirement_point", rp_id,
                  detail={"draft_ids": [d.id for d in drafts], "action": "修订"})
        db.commit()
        if progress_cb:
            progress_cb(3, "功能用例修订草案已生成，等待采纳")
        return drafts
    if progress_cb:
        progress_cb(1, f"正在调用模型为 {rp_id} 生成功能用例草案…")
    plan = {"intent": "functional_case", "items": [point["title"]],
            "requirement_file": point.get("requirement") or "",
            "requirement_points": [point], "clarification_conclusions": []}
    payloads, _ = await ai.generate_payloads(repo, plan)
    payload = next((p for p in payloads if rp_id in (p.get("requirement_points") or [])),
                   payloads[0])
    payload["requirement_points"] = sorted(
        set(payload.get("requirement_points") or []) | {rp_id})
    if progress_cb:
        progress_cb(2, f"正在对 {rp_id} 功能用例草案执行门禁校验与审稿…")
    draft = await draft_svc.create_draft(db, project, "functional_case", payload,
                                         conversation_id=conv.id, heal=True)
    conv.stage, conv.active_draft_id = "reviewing_draft", draft.id
    db.add(models.Message(
        conversation_id=conv.id, role="assistant",
        content=f"已为需求点 {rp_id}《{point['title']}》生成功能用例草案 "
                f"{draft.target_asset_id}，请在草案卡采纳/弃用/继续对话修改。",
        draft_id=draft.id, referenced_files_json=json.dumps([point["file"]], ensure_ascii=False)))
    audit.add(db, project.id, "rp_generate_draft", "requirement_point", rp_id,
              detail={"draft_id": draft.id, "action": "生成"})
    db.commit()
    if progress_cb:
        progress_cb(3, "功能用例草案已生成，等待采纳")
    return [draft]


@router.post("/projects/{pid}/requirement-points/{rp_id}/generate-draft", status_code=202)
async def generate_draft(pid: int, rp_id: str, db: Session = Depends(get_db)):
    """一键对话生成/修订（异步 job，立即返回 202）：避免长耗时阻塞触发网关 502，防重复建空会话。"""
    from . import conversations as conv_router

    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    point = next((r for r in rp_svc.trace(repo, _pending_review_fcs(db, pid))["points"]
                  if r["id"] == rp_id), None)
    if not point:
        raise HTTPException(404, "需求点不存在")
    action = "修订" if (point["functional_cases"] and point["coverage_status"] == "needs_review") else "生成"

    # 防重：同一需求点已有正在运行的生成任务时直接复用会话与 job，避免重复点击产生多个空会话
    existing_convs = (db.query(models.Conversation)
                      .filter(models.Conversation.project_id == pid,
                              models.Conversation.title.like(f"需求点 {rp_id} %"))
                      .order_by(models.Conversation.id.desc()).all())
    for ec in existing_convs:
        running = (db.query(models.ConversationJob)
                   .filter_by(conversation_id=ec.id, status="running").first())
        if running:
            return {"conversation_id": ec.id, "job": conv_router._job_out(running),
                    "action": action, "async": True, "reused": True}

    conv = models.Conversation(project_id=pid, title=f"需求点 {rp_id} {point['title']}")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    db.add(models.Message(
        conversation_id=conv.id, role="user",
        content=f"请为需求点 {rp_id}《{point['title']}》{action}功能用例草案。",
        referenced_files_json=json.dumps([point["file"]], ensure_ascii=False)))
    db.commit()
    job = conv_router._create_job(db, conv, "rp_generate_draft", {"rp_id": rp_id})
    return {"conversation_id": conv.id, "job": conv_router._job_out(job),
            "action": action, "async": True}
