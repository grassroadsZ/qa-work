from __future__ import annotations
"""需求点路由：追溯视图、途中补充（手动/AI 补点）、改规则传导需复查、一键生成/修订草案。"""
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
    return point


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
    return {**data, "file": rel, "coverage_status": "uncovered", "commit_hash": commit}


@router.put("/projects/{pid}/requirement-points/{rp_id}")
async def update_point(pid: int, rp_id: str, body: schemas.RequirementPointUpdate,
                       db: Session = Depends(get_db)):
    """改需求点：规则/边界变化时关联功能用例标记需复查（pending impact）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    if body.status is not None and body.status not in ("active", "deprecated"):
        raise HTTPException(422, f"status 只能是 active/deprecated，当前 {body.status}")
    old = rp_svc.get_requirement_point(repo, rp_id)
    if not old:
        raise HTTPException(404, "需求点不存在")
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
    async with git_repo.repo_lock(str(repo)):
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
    return {**point, "commit_hash": commit, "created_impacts": created}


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


@router.post("/projects/{pid}/requirement-points/{rp_id}/generate-draft")
async def generate_draft(pid: int, rp_id: str, db: Session = Depends(get_db)):
    """一键对话生成/修订：未覆盖生成新功能用例草案，需复查修订关联功能用例草案。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    point = next((r for r in rp_svc.trace(repo, _pending_review_fcs(db, pid))["points"]
                  if r["id"] == rp_id), None)
    if not point:
        raise HTTPException(404, "需求点不存在")
    conv = models.Conversation(project_id=pid, title=f"需求点 {rp_id} {point['title']}")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    linked = point["functional_cases"]
    if linked and point["coverage_status"] == "needs_review":
        # 关联多条 FC 时逐条生成修订草案，全部采纳后需复查才关闭
        drafts = []
        for row in [r for r in linked if r["needs_review"]]:
            fc = next(f for f in cases.scan_functional_cases(repo) if f["id"] == row["id"])
            payload, _ = await ai.revise_payload(
                repo, "functional_case", fc,
                f"需求点 {rp_id}《{point['title']}》规则已变更：{point.get('rule', '')}；"
                f"边界/异常：{point.get('boundary', '')}。请同步修订本用例的步骤与验证点预期。",
                [], [])
            payload["requirement_points"] = sorted(
                set(payload.get("requirement_points") or []) | {rp_id})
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
        audit.add(db, pid, "rp_generate_draft", "requirement_point", rp_id,
                  detail={"draft_ids": [d.id for d in drafts], "action": "修订"})
        db.commit()
        return {"conversation_id": conv.id, "draft": draft_svc.draft_out(db, drafts[0]),
                "drafts": [draft_svc.draft_out(db, d) for d in drafts], "action": "修订"}
    else:
        plan = {"intent": "functional_case", "items": [point["title"]],
                "requirement_file": point.get("requirement") or "",
                "requirement_points": [point], "clarification_conclusions": []}
        payloads, _ = await ai.generate_payloads(repo, plan)
        payload = next((p for p in payloads if rp_id in (p.get("requirement_points") or [])),
                       payloads[0])
        payload["requirement_points"] = sorted(
            set(payload.get("requirement_points") or []) | {rp_id})
        action = "生成"
    draft = await draft_svc.create_draft(db, project, "functional_case", payload,
                                         conversation_id=conv.id, heal=True)
    conv.stage, conv.active_draft_id = "reviewing_draft", draft.id
    db.add(models.Message(
        conversation_id=conv.id, role="assistant",
        content=f"已为需求点 {rp_id}《{point['title']}》{action}功能用例草案 "
                f"{draft.target_asset_id}，请在草案卡采纳/弃用/继续对话修改。",
        draft_id=draft.id, referenced_files_json=json.dumps([point["file"]], ensure_ascii=False)))
    audit.add(db, pid, "rp_generate_draft", "requirement_point", rp_id,
              detail={"draft_id": draft.id, "action": action})
    db.commit()
    return {"conversation_id": conv.id, "draft": draft_svc.draft_out(db, draft),
            "action": action}
