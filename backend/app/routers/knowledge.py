from __future__ import annotations
"""知识库 API（M6）：KB 列表/详情/检索、冲突待确认与裁决、@ 资产联想、
六来源知识草案入口、Excel 存量导入、草案列表。

六来源：requirement_distill（需求采纳自动/手动蒸馏）、conflict_ruling（裁决）、
chat_note（对话存入）、contract_extract（接口库同步自动/手动）、
failure_lesson（失败分流确认）、manual（人工编辑）。全部走草案采纳落 Git。
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import models
from ..db import get_db
from ..services import (audit, context as context_svc, contract, drafts as draft_svc,
                        importer, knowledge, paging, report as report_svc)

router = APIRouter(prefix="/api", tags=["knowledge"])


def _project(db, pid):
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def _repo(db, pid) -> Path:
    return Path(_project(db, pid).asset_repo_path)


# ---------- @ 联想与检索 ----------
@router.get("/projects/{pid}/asset-suggest")
def asset_suggest(pid: int, q: str = "", db: Session = Depends(get_db)):
    """对话输入 @ 联想：requirements/functional-cases/knowledge 文件搜索。"""
    return context_svc.asset_suggest(_repo(db, pid), q)


@router.get("/projects/{pid}/knowledge/search")
def search_knowledge(pid: int, q: str, db: Session = Depends(get_db)):
    return knowledge.search_knowledge(_repo(db, pid), q)


@router.get("/projects/{pid}/requirements/search")
def search_requirements(pid: int, q: str, db: Session = Depends(get_db)):
    return knowledge.search_requirements(_repo(db, pid), q)


# ---------- KB 列表/详情/冲突清单 ----------
@router.get("/projects/{pid}/knowledge")
def list_knowledge(pid: int, status: str = "", keyword: str = "", page: int = 1,
                   page_size: int = 50, db: Session = Depends(get_db)):
    """知识列表：服务端分页+关键词筛选（编号/标题/来源/状态），与段落检索 /search 分开；
    conflict_lines 始终全量聚合，不受分页/筛选影响。"""
    repo = _repo(db, pid)
    rows = knowledge.scan_knowledge(repo)
    filtered = [r for r in rows if not status or r.get("status") == status]

    def search_values(r):
        return [r.get("id"), r.get("title"), r.get("source_ref"), r.get("status"),
                knowledge.SOURCE_LABELS.get(r.get("source_type"), r.get("source_type")),
                *(r.get("supersedes") or [])]

    out = paging.paginate(filtered, keyword, search_values, page, page_size)
    out["all_total"] = len(rows)
    out["items"] = [{k: r.get(k) for k in
                     ("id", "title", "source_type", "source_ref", "effective_date",
                      "status", "supersedes", "file", "conflict_lines")}
                    for r in out["items"]]
    out["conflict_lines"] = knowledge.conflict_lines(repo, rows)
    out["source_labels"] = knowledge.SOURCE_LABELS
    return out


@router.get("/projects/{pid}/knowledge/{kb_id}")
def get_knowledge(pid: int, kb_id: str, db: Session = Depends(get_db)):
    kb = knowledge.get_kb(_repo(db, pid), kb_id)
    if not kb:
        raise HTTPException(404, f"知识条目 {kb_id} 不存在")
    return kb


@router.get("/projects/{pid}/drafts")
def list_drafts(pid: int, kind: str = "", status: str = "pending",
                db: Session = Depends(get_db)):
    _project(db, pid)
    q = db.query(models.Draft).filter_by(project_id=pid)
    if kind:
        q = q.filter_by(kind=kind)
    if status:
        q = q.filter_by(status=status)
    return [draft_svc.draft_out(db, d, with_versions=False)
            for d in q.order_by(models.Draft.id.desc()).limit(100)]


# ---------- 六来源草案入口 ----------
class KnowledgeDraftIn(BaseModel):
    title: str
    content: str
    source_type: str = "manual"
    source_ref: str = ""
    effective_date: str = ""
    supersedes: list[str] = []
    kb_id: str | None = None  # 人工编辑已有条目时传，生成同编号修订草案
    conversation_id: int | None = None


@router.post("/projects/{pid}/knowledge/drafts")
async def create_knowledge_draft(pid: int, body: KnowledgeDraftIn,
                                 db: Session = Depends(get_db)):
    """人工编写/编辑（manual）及任意来源知识草案的通用入口，过门禁+审稿。"""
    project = _project(db, pid)
    payload = {"title": body.title, "content": body.content,
               "source_type": body.source_type, "source_ref": body.source_ref,
               "supersedes": body.supersedes}
    if body.effective_date:
        payload["effective_date"] = body.effective_date
    if body.kb_id:
        payload["id"] = body.kb_id
    draft = await draft_svc.create_draft(db, project, "knowledge", payload,
                                         conversation_id=body.conversation_id)
    audit.add(db, pid, "create_knowledge_draft", "knowledge", draft.target_asset_id,
              detail={"draft_id": draft.id, "source_type": body.source_type})
    db.commit()
    return draft_svc.draft_out(db, draft)


class DistillIn(BaseModel):
    requirement_file: str


@router.post("/projects/{pid}/knowledge/distill")
async def distill(pid: int, body: DistillIn, db: Session = Depends(get_db)):
    """需求蒸馏（手动触发；功能用例采纳时也会自动触发，去重）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    target = (repo / body.requirement_file).resolve()
    if repo.resolve() not in target.parents or not target.is_file():
        raise HTTPException(404, f"需求文件不存在: {body.requirement_file}")
    draft = await draft_svc.maybe_distill_requirement(db, project, body.requirement_file)
    if not draft:
        raise HTTPException(409, "该需求已蒸馏过或无可蒸馏规则（已有待采纳/已采纳草案不重复生成）")
    audit.add(db, pid, "knowledge_distill", "knowledge", draft.target_asset_id,
              detail={"draft_id": draft.id, "requirement_file": body.requirement_file})
    db.commit()
    return draft_svc.draft_out(db, draft)


class ContractExtractIn(BaseModel):
    service: str = ""


async def maybe_contract_extract(db, project, service: str = ""):
    """接口库码值提取草案（去重：同 source_ref 已有待采纳/已采纳则跳过）。"""
    repo = Path(project.asset_repo_path)
    payload = knowledge.extract_contract_knowledge(contract.scan_contracts(repo), service)
    if not payload:
        return None
    for d in db.query(models.Draft).filter_by(project_id=project.id, kind="knowledge"):
        if d.status in ("pending", "adopted"):
            pl = json.loads(d.payload_json)
            if pl.get("source_type") == "contract_extract" and \
                    pl.get("source_ref") == payload["source_ref"]:
                return None
    if any(kb.get("source_ref") == payload["source_ref"] and kb.get("status") == "active"
           for kb in knowledge.scan_knowledge(repo)):
        return None
    return await draft_svc.create_draft(db, project, "knowledge", payload)


@router.post("/projects/{pid}/knowledge/contract-extract")
async def contract_extract(pid: int, body: ContractExtractIn | None = None,
                           db: Session = Depends(get_db)):
    project = _project(db, pid)
    draft = await maybe_contract_extract(db, project, (body.service if body else ""))
    if not draft:
        raise HTTPException(409, "接口库无可提取码值，或已提取过（去重）")
    audit.add(db, pid, "knowledge_contract_extract", "knowledge", draft.target_asset_id,
              detail={"draft_id": draft.id})
    db.commit()
    return draft_svc.draft_out(db, draft)


class SaveKnowledgeIn(BaseModel):
    content: str = ""
    title: str = ""
    message_id: int | None = None


@router.post("/conversations/{cid}/save-knowledge")
async def save_knowledge_from_chat(cid: int, body: SaveKnowledgeIn,
                                   db: Session = Depends(get_db)):
    """对话沉淀：「存入知识库」按钮把一条消息/纠正生成 chat_note 知识草案。"""
    conv = db.get(models.Conversation, cid)
    if not conv:
        raise HTTPException(404, "对话不存在")
    content = body.content.strip()
    if not content and body.message_id:
        msg = db.get(models.Message, body.message_id)
        content = msg.content if msg else ""
    if not content:
        raise HTTPException(400, "要存入的内容为空")
    project = _project(db, conv.project_id)
    title = body.title or content.splitlines()[0][:30]
    payload = {"title": title, "content": content, "source_type": "chat_note",
               "source_ref": f"conversation:{cid}" + (f"/message:{body.message_id}"
                                                      if body.message_id else "")}
    draft = await draft_svc.create_draft(db, project, "knowledge", payload,
                                         conversation_id=cid)
    msg = models.Message(conversation_id=cid, role="assistant",
                         content=f"已生成知识草案 {draft.target_asset_id}《{title}》"
                                 "（对话沉淀），请在草案卡采纳后落入知识库。",
                         draft_id=draft.id)
    db.add(msg)
    audit.add(db, conv.project_id, "knowledge_chat_note", "knowledge",
              draft.target_asset_id, detail={"draft_id": draft.id, "conversation_id": cid})
    db.commit()
    db.refresh(msg)
    return {"draft": draft_svc.draft_out(db, draft), "message_id": msg.id}


class FailureLessonIn(BaseModel):
    confirm: bool = False
    note: str = ""


@router.post("/executions/{eid}/knowledge-lesson")
async def failure_lesson(eid: int, body: FailureLessonIn, db: Session = Depends(get_db)):
    """失败教训：分流确认后把根因/处理方式生成 failure_lesson 知识草案。"""
    execution = db.get(models.Execution, eid)
    if not execution:
        raise HTTPException(404, "执行记录不存在")
    summary = json.loads(execution.summary_json or "{}")
    analysis = summary.get("analysis")
    if not analysis:
        raise HTTPException(409, "先做 AI 失败分流（analyze）并确认结论，再沉淀教训")
    if not body.confirm:
        raise HTTPException(409, "需 confirm=true 确认分流结论后才生成教训草案")
    if body.note:
        analysis = {**analysis, "suggestions": (analysis.get("suggestions") or []) + [body.note]}
    project = _project(db, execution.project_id)
    for d in db.query(models.Draft).filter_by(project_id=project.id, kind="knowledge"):
        if d.status in ("pending", "adopted"):
            pl = json.loads(d.payload_json)
            if pl.get("source_type") == "failure_lesson" and \
                    pl.get("source_ref") == f"execution:{eid}":
                raise HTTPException(409, f"执行 #{eid} 已生成失败教训草案 {d.target_asset_id}"
                                         f"（{d.status}），不重复生成")
    report = report_svc.load_report(execution.report_path) or {}
    payload = knowledge.failure_lesson_payload(eid, execution.api_case_id, analysis, report)
    draft = await draft_svc.create_draft(db, project, "knowledge", payload)
    audit.add(db, execution.project_id, "knowledge_failure_lesson", "knowledge",
              draft.target_asset_id, detail={"draft_id": draft.id, "execution_id": eid})
    db.commit()
    return draft_svc.draft_out(db, draft)


# ---------- 冲突待确认与裁决 ----------
def conflict_out(c: models.Conflict) -> dict:
    return {"id": c.id, "project_id": c.project_id, "conversation_id": c.conversation_id,
            "topic": c.topic, "new_claim": c.new_claim, "new_source": c.new_source,
            "existing_claim": c.existing_claim, "existing_source": c.existing_source,
            "existing_kb_id": c.existing_kb_id, "status": c.status,
            "ruling": c.ruling, "ruling_draft_id": c.ruling_draft_id,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "ruled_at": c.ruled_at.isoformat() if c.ruled_at else None}


def record_conflicts(db, project_id, conflicts, conversation_id=None):
    """冲突落库（pending 去重：同双方口径不重复建）。"""
    rows = []
    for c in conflicts:
        dup = (db.query(models.Conflict)
               .filter_by(project_id=project_id, status="pending",
                          new_claim=c["new_claim"], existing_claim=c["existing_claim"])
               .first())
        if dup:
            rows.append(dup)
            continue
        row = models.Conflict(project_id=project_id, conversation_id=conversation_id,
                              topic=c.get("topic", ""), new_claim=c["new_claim"],
                              new_source=c.get("new_source", ""),
                              existing_claim=c["existing_claim"],
                              existing_source=c.get("existing_source", ""),
                              existing_kb_id=c.get("existing_kb_id"))
        db.add(row)
        db.commit()
        db.refresh(row)
        rows.append(row)
    return rows


@router.get("/projects/{pid}/conflicts")
def list_conflicts(pid: int, status: str = "", db: Session = Depends(get_db)):
    _project(db, pid)
    q = db.query(models.Conflict).filter_by(project_id=pid)
    if status:
        q = q.filter_by(status=status)
    return [conflict_out(c) for c in q.order_by(models.Conflict.id.desc()).limit(100)]


class DetectConflictIn(BaseModel):
    text: str
    source_ref: str = "手动检测"


@router.post("/projects/{pid}/conflicts/detect")
def detect_conflicts(pid: int, body: DetectConflictIn, db: Session = Depends(get_db)):
    """把一段新口径与知识/历史比对，冲突列待确认项落库。"""
    if not body.text.strip():
        raise HTTPException(422, "待检测文本不能为空")
    repo = _repo(db, pid)
    found = knowledge.detect_conflicts(repo, body.text, body.source_ref)
    rows = record_conflicts(db, pid, found)
    return {"conflicts": [conflict_out(r) for r in rows]}


class RuleIn(BaseModel):
    ruling: str


@router.post("/conflicts/{cid}/rule")
async def rule_conflict(cid: int, body: RuleIn, db: Session = Depends(get_db)):
    """用户裁决：生成 conflict_ruling 知识草案（supersedes 旧条目），采纳后旧条目 deprecated。"""
    conflict = db.get(models.Conflict, cid)
    if not conflict:
        raise HTTPException(404, "冲突项不存在")
    if conflict.status != "pending":
        raise HTTPException(409, f"冲突项已{conflict.status}，不能重复裁决")
    if conflict.ruling_draft_id:
        ruling_draft = db.get(models.Draft, conflict.ruling_draft_id)
        if ruling_draft and ruling_draft.status in ("pending", "adopted"):
            raise HTTPException(409, f"冲突项已生成裁决草案 {ruling_draft.target_asset_id}"
                                     f"（{ruling_draft.status}），不能重复裁决；"
                                     "先采纳或弃用该草案")
    if not body.ruling.strip():
        raise HTTPException(400, "裁决结论不能为空")
    project = _project(db, conflict.project_id)
    payload = knowledge.ruling_payload(conflict_out(conflict), body.ruling.strip())
    payload["conflict_id"] = conflict.id
    draft = await draft_svc.create_draft(db, project, "knowledge", payload,
                                         conversation_id=conflict.conversation_id)
    conflict.ruling = body.ruling.strip()
    conflict.ruling_draft_id = draft.id
    audit.add(db, conflict.project_id, "conflict_rule", "conflict", conflict.id,
              detail={"draft_id": draft.id, "existing_kb_id": conflict.existing_kb_id})
    db.commit()
    return {"conflict": conflict_out(conflict), "draft": draft_svc.draft_out(db, draft)}


@router.post("/conflicts/{cid}/dismiss")
def dismiss_conflict(cid: int, db: Session = Depends(get_db)):
    conflict = db.get(models.Conflict, cid)
    if not conflict:
        raise HTTPException(404, "冲突项不存在")
    if conflict.status != "pending":
        raise HTTPException(409, f"冲突项已{conflict.status}，不能再忽略")
    conflict.status = "dismissed"
    conflict.ruled_at = datetime.now(timezone.utc)
    db.commit()
    return conflict_out(conflict)


# ---------- Excel 存量导入 ----------
@router.post("/projects/{pid}/functional-cases/import-excel")
async def import_excel(pid: int, file: UploadFile = File(...),
                       db: Session = Depends(get_db)):
    """上传 Excel 功能用例：列映射容错解析，批量生成草案逐条采纳。"""
    project = _project(db, pid)
    raw = await file.read()
    try:
        payloads, mapping, skipped = importer.parse_excel(raw)
    except Exception as e:
        raise HTTPException(400, f"Excel 解析失败: {type(e).__name__} {e}")
    created = []
    for payload in payloads:
        source = payload.pop("_source", "")
        draft = await draft_svc.create_draft(db, project, "functional_case", payload)
        created.append({**draft_svc.draft_out(db, draft, with_versions=False),
                        "source": source})
    audit.add(db, pid, "import_excel", "functional_case", file.filename or "",
              detail={"created": len(created), "skipped": len(skipped)})
    db.commit()
    return {"total": len(payloads), "created": created, "skipped": skipped,
            "column_mapping": mapping}
