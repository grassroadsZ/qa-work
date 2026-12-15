from __future__ import annotations
"""接口库同步与变更传导 API（M4）：Apifox 配置、同步、本地变更检测、impacts 处理。"""
import json
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import models
from ..db import get_db
from ..services import ai, apifox, audit, cases, contract, drafts as draft_svc, git_repo, impacts as impact_svc
from .knowledge import maybe_contract_extract

router = APIRouter(prefix="/api", tags=["contracts"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


class ApifoxServicesIn(BaseModel):
    services: dict = {}


class SyncIn(BaseModel):
    service: str | None = None  # 旧单服务参数，兼容保留
    services: list[str] | None = None  # 勾选子集；不填（且无 service）同步全部，兼容 MCP/CI


# ---------- Apifox 服务配置（密码脱敏） ----------
@router.get("/projects/{pid}/apifox-services")
def get_apifox_services(pid: int, db: Session = Depends(get_db)):
    project = _project(db, pid)
    out = apifox.services_out(project)
    # 附每服务接口数与上次同步时间，供同步选择弹窗展示
    counts: dict[str, int] = {}
    for op in contract.scan_contracts(Path(project.asset_repo_path)):
        counts[op["service"]] = counts.get(op["service"], 0) + 1
    last: dict[str, str] = {}
    for s in (db.query(models.ContractSync).filter_by(project_id=pid)
              .order_by(models.ContractSync.id.desc())):
        last.setdefault(s.service_name,
                        s.created_at.isoformat() if s.created_at else "")
    for name, cfg in out["services"].items():
        cfg["api_count"] = counts.get(name, 0)
        cfg["last_synced_at"] = last.get(name) or None
    return out


@router.put("/projects/{pid}/apifox-services")
def put_apifox_services(pid: int, body: ApifoxServicesIn, db: Session = Depends(get_db)):
    project = _project(db, pid)
    try:
        apifox.save_services(project, body.services)
    except ValueError as e:
        raise HTTPException(422, str(e))
    db.add(models.AuditLog(project_id=pid, action="update_apifox_services", target_type="project",
                           target_id=str(pid),
                           detail_json=json.dumps({"services": list(body.services)}, ensure_ascii=False)))
    db.commit()
    return apifox.services_out(project)


# ---------- 同步 / 检测 ----------
async def _finish_sync(db, project, repo, service, old_ops, new_ops, commit_msg):
    """diff → commit → contract_syncs 落库 → impacts。返回变更清单。"""
    changes = impact_svc.diff_contracts(old_ops, new_ops)
    commit = git_repo.commit_all(repo, commit_msg)
    sync = models.ContractSync(
        project_id=project.id, service_name=service, commit_hash=commit,
        diff_summary_json=json.dumps(
            {"changes": changes, "change_texts": [impact_svc.change_text(c) for c in changes],
             "added": sum(c["change_type"] == "api_added" for c in changes),
             "removed": sum(c["change_type"] == "api_removed" for c in changes),
             "modified_apis": len({c["api_key"] for c in changes
                                   if c["change_type"] not in ("api_added", "api_removed")}),
             "breaking": sum(bool(c["is_breaking"]) for c in changes)}, ensure_ascii=False))
    db.add(sync)
    db.commit()
    db.refresh(sync)
    created = impact_svc.create_contract_impacts(db, project, repo, changes, sync_id=sync.id)
    db.add(models.AuditLog(project_id=project.id, action="contract_sync", target_type="contract",
                           target_id=service, commit_hash=commit,
                           detail_json=json.dumps({"sync_id": sync.id, "changes": len(changes),
                                                   "impacts": [i.id for i in created]},
                                                  ensure_ascii=False)))
    db.commit()
    # M6 接口库提取：同步后自动生成码值字典知识草案（去重，人工采纳落 Git）
    kb_draft = await maybe_contract_extract(db, project, service)
    return {"sync_id": sync.id, "service": service, "commit_hash": commit,
            "changes": changes, "change_texts": [impact_svc.change_text(c) for c in changes],
            "impacts": [impact_svc.impact_out(i) for i in created],
            "knowledge_draft_id": kb_draft.id if kb_draft else None}


@router.post("/projects/{pid}/contracts/sync")
async def sync_contracts(pid: int, body: SyncIn | None = None, db: Session = Depends(get_db)):
    """跑 Apifox 同步：只同步勾选的服务（services 子集，未传全量兼容 MCP/CI）；
    工作区有未提交变更先自动提交（不阻断）；逐服务替换 contracts/<服务> 后 diff+commit+impacts，
    单个服务失败只记在该服务结果里，不阻断其他服务。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    services = apifox.load_services(project)
    if body and body.services is not None:
        targets = list(dict.fromkeys(s.strip() for s in body.services if s and s.strip()))
        if not targets:
            raise HTTPException(400, "未选择要同步的服务，勾选至少一个再同步")
    elif body and body.service:
        targets = [body.service]
    else:
        targets = list(services)
    if not targets:
        raise HTTPException(400, "未配置 Apifox 服务，先在接口库页配置分享链接（或用本地变更检测）")
    for t in targets:
        if t not in services:
            raise HTTPException(404, f"服务 {t} 未配置 Apifox 分享链接")
    async with git_repo.repo_lock(str(repo)):
        dirty = git_repo.dirty_files(repo)
        auto_committed = []
        if dirty:
            git_repo.commit_all(repo, "chore: Apifox 同步前自动提交工作区变更")
            auto_committed = dirty
        results = []
        for service in targets:
            cfg = services[service]
            old_ops = [o for o in contract.scan_contracts(repo) if o["service"] == service]
            try:
                password = apifox.decrypt_password(cfg.get("password_enc") or cfg.get("password") or "")
                fetched = await apifox.fetch_service(service, cfg.get("share_url", ""), password,
                                                     repo / "contracts" / service)
                new_ops = [o for o in contract.scan_contracts(repo) if o["service"] == service]
                r = await _finish_sync(db, project, repo, service, old_ops, new_ops,
                                 f"sync: Apifox 接口库同步 {service}")
                r.update(fetched)
                r["ok"] = True
            except Exception as e:  # 失败隔离：记原因继续下一个服务
                db.rollback()
                msg = str(e) if isinstance(e, ValueError) else f"{type(e).__name__}: {e}"
                r = {"service": service, "ok": False, "error": msg,
                     "changes": [], "change_texts": [], "impacts": []}
            results.append(r)
    return {"ok": all(r["ok"] for r in results), "results": results,
            "auto_committed_files": auto_committed,
            "warning": apifox.services_out(project)["warning"]}


def _head_contract_ops(repo: Path) -> list[dict]:
    """从 git HEAD 读旧接口库（本地直接改接口库文件时与工作区对比）。"""
    r = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD", "contracts"],
                       capture_output=True, text=True)
    ops = []
    with tempfile.TemporaryDirectory() as td:
        for rel in r.stdout.splitlines():
            parts = rel.split("/")
            if len(parts) != 4 or parts[2] != "openapi" or not rel.endswith((".yaml", ".yml")):
                continue
            content = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                                     capture_output=True, text=True).stdout
            f = Path(td) / parts[3]
            f.write_text(content, encoding="utf-8")
            ops.extend(contract.parse_openapi_file(f, parts[1]))
    return ops


@router.post("/projects/{pid}/contracts/detect")
async def detect_contract_changes(pid: int, db: Session = Depends(get_db)):
    """本地变更检测：直接改了 contracts/（或被 references 引用的需求/知识、功能用例）文件时，
    对比 HEAD 做结构化 diff、commit 并生成 impacts（无真实 Apifox 链接时的模拟同步路径）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    async with git_repo.repo_lock(str(repo)):
        if git_repo.is_clean(repo):
            return {"ok": True, "results": [], "message": "工作区干净，无变更"}
        dirty = git_repo.dirty_files(repo)
        allowed = ("contracts/", "requirements/", "knowledge/", "functional-cases/",
                   "api-cases/", "functions/")
        other = [f for f in dirty if not f.startswith(allowed)]
        auto_committed = []
        if other:
            git_repo.commit_paths(repo, "chore: 本地变更检测前自动提交其他文件", other)
            auto_committed = other
            dirty = [f for f in dirty if f not in other]
        contract_dirty = [f for f in dirty if f.startswith("contracts/")]
        ref_dirty = [f for f in dirty if f.startswith(("requirements/", "knowledge/"))]
        fc_dirty = [f for f in dirty if f.startswith("functional-cases/")]
        ac_dirty = [f for f in dirty if f.startswith("api-cases/") and f.endswith(".yaml")]
        # commit 前先取 HEAD 旧版功能用例，commit 后做验证点对比
        old_fcs = {}
        for rel in fc_dirty:
            content = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                                     capture_output=True, text=True).stdout
            if content:
                with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                                 encoding="utf-8") as tf:
                    tf.write(content)
                old_fcs[rel] = cases.parse_functional_case(Path(tf.name))
        # commit 前取 HEAD 旧版接口用例，commit 后做 include 依赖传导
        old_acs = {}
        for rel in ac_dirty:
            content = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                                     capture_output=True, text=True).stdout
            if content:
                import yaml as _yaml
                old = _yaml.safe_load(content) or {}
                if old.get("id"):
                    old_acs[old["id"]] = old
        results = []
        if contract_dirty:
            old_ops, new_ops = _head_contract_ops(repo), contract.scan_contracts(repo)
            services = sorted({f.split("/")[1] for f in contract_dirty if len(f.split("/")) > 1})
            for service in services or ["local"]:
                results.append(await _finish_sync(
                    db, project, repo, service,
                    [o for o in old_ops if o["service"] == service],
                    [o for o in new_ops if o["service"] == service],
                    f"sync: 本地接口库变更检测 {service}"))
                old_ops = new_ops  # 已 commit，后续服务以新版为基线避免重复 diff
        elif dirty:
            commit = git_repo.commit_all(repo, "sync: 本地变更检测（需求/知识/功能用例）")
            results.append({"service": "local", "commit_hash": commit, "changes": [],
                            "change_texts": [f"本地文件变更：{f}" for f in dirty], "impacts": []})
        extra = []
        if ref_dirty:
            extra += impact_svc.create_reference_impacts(
                db, project, repo, ref_dirty, reason=f"引用文件变更：{'、'.join(ref_dirty)}")
        for ac_id, old_ac in old_acs.items():
            new_ac = next((a for a in cases.scan_api_cases(repo) if a["id"] == ac_id), None)
            if new_ac is None or {k: v for k, v in new_ac.items()
                                  if k not in ("file", "raw_yaml")} != old_ac:
                extra += impact_svc.create_include_impacts(
                    db, project, repo, ac_id, old_ac,
                    {k: v for k, v in new_ac.items() if k not in ("file", "raw_yaml")}
                    if new_ac else None)
        for rel, old_fc in old_fcs.items():
            new_fc = next((f for f in cases.scan_functional_cases(repo)
                           if f["id"] == old_fc["id"]), None)
            if new_fc:
                extra += impact_svc.create_fc_impacts(db, project, repo, old_fc, new_fc)
        if extra and results:
            results[-1]["impacts"] += [impact_svc.impact_out(i) for i in extra]
        audit.add(db, pid, "detect_local_changes", "project", pid,
                  detail={"dirty_files": dirty, "impacts": [i.id for i in extra]})
        db.commit()
    return {"ok": True, "results": results, "auto_committed_files": auto_committed}


@router.get("/projects/{pid}/contract-syncs")
def list_syncs(pid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    rows = (db.query(models.ContractSync).filter_by(project_id=pid)
            .order_by(models.ContractSync.id.desc()).limit(20))
    return [{"id": s.id, "service": s.service_name, "commit_hash": s.commit_hash,
             "diff": json.loads(s.diff_summary_json or "{}"),
             "created_at": s.created_at.isoformat() if s.created_at else None} for s in rows]


# ---------- impacts ----------
@router.get("/projects/{pid}/impacts")
def list_impacts(pid: int, status: str = "", page: int = 1, page_size: int = 20,
                 db: Session = Depends(get_db)):
    """影响清单分页：首次导入可能上千条，不再全量返回。带待处理/全部计数供徽标。"""
    _project(db, pid)
    base = db.query(models.Impact).filter_by(project_id=pid)
    q = base.filter_by(status=status) if status else base
    page_size = max(1, min(page_size, 200))
    page = max(1, page)
    total = q.count()
    rows = q.order_by(models.Impact.id.desc()).offset((page - 1) * page_size).limit(page_size)
    return {"items": [impact_svc.impact_out(i) for i in rows], "total": total,
            "page": page, "page_size": page_size,
            "pending_total": base.filter_by(status="pending").count(),
            "all_total": base.count()}


def _impact(db: Session, pid: int, iid: int) -> models.Impact:
    imp = db.get(models.Impact, iid)
    if not imp or imp.project_id != pid:
        raise HTTPException(404, "impact 不存在")
    return imp


@router.post("/projects/{pid}/impacts/{iid}/sync-draft")
async def impact_sync_draft(pid: int, iid: int, db: Session = Depends(get_db)):
    """AI 同步：变更同步 Agent 生成修订草案，走草案门禁，采纳后 impact resolved。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    imp = _impact(db, pid, iid)
    if imp.status != "pending":
        raise HTTPException(409, f"impact 已{imp.status}，不能再生成同步草案")
    detail = json.loads(imp.change_detail_json or "{}")
    if any(c.get("change_type") == "api_removed" for c in detail.get("changes") or []):
        raise HTTPException(409, "接口已被删除（破坏性变更），只提示不生成草案，等人工处理")
    if imp.affected_asset_type == "api_case":
        current = next((a for a in cases.scan_api_cases(repo)
                        if a["id"] == imp.affected_asset_id), None)
        if not current:
            raise HTTPException(404, f"接口用例 {imp.affected_asset_id} 不存在")
        payload, tool_calls = await ai.sync_payload(repo, current, detail,
                                                    imp.source_type, imp.source_id)
        kind = "api_case"
    else:
        current = next((f for f in cases.scan_functional_cases(repo)
                        if f["id"] == imp.affected_asset_id), None)
        if not current:
            raise HTTPException(404, f"功能用例 {imp.affected_asset_id} 不存在")
        payload, tool_calls = {k: v for k, v in current.items() if k != "file"}, \
            [{"tool": "change_sync", "output": "引用文件变更，复核后采纳刷版本"}]
        kind = "functional_case"
    draft = await draft_svc.create_draft(db, project, kind, payload, heal=True)
    draft.diff_json = draft_svc._diff_json(kind, {k: v for k, v in current.items()
                                                  if k not in ("file", "raw_yaml")},
                                           json.loads(draft.payload_json))
    draft.references_json = json.dumps({"impact_id": imp.id}, ensure_ascii=False)
    audit.add(db, pid, "impact_sync_draft", imp.affected_asset_type,
              imp.affected_asset_id, detail={"impact_id": imp.id, "draft_id": draft.id})
    db.commit()
    return {"ok": True, "impact_id": imp.id, "tool_calls": tool_calls,
            "draft": draft_svc.draft_out(db, draft)}


@router.post("/projects/{pid}/impacts/{iid}/ack")
async def impact_ack(pid: int, iid: int, db: Session = Depends(get_db)):
    """ack-sync：确认无需修改，刷齐 covers fc_version+point_hash 并 commit，关闭 impact。"""
    project = _project(db, pid)
    imp = _impact(db, pid, iid)
    if imp.status != "pending":
        raise HTTPException(409, f"impact 已{imp.status}")
    try:
        return await impact_svc.ack_impact(db, project, Path(project.asset_repo_path), imp)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.post("/projects/{pid}/impacts/{iid}/ignore")
def impact_ignore(pid: int, iid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    imp = _impact(db, pid, iid)
    if imp.status != "pending":
        raise HTTPException(409, f"impact 已{imp.status}")
    imp.status = "ignored"
    db.add(models.AuditLog(project_id=pid, action="ignore_impact", target_type=imp.affected_asset_type,
                           target_id=imp.affected_asset_id,
                           detail_json=json.dumps({"impact_id": imp.id}, ensure_ascii=False)))
    db.commit()
    return {"ok": True, "impact": impact_svc.impact_out(imp)}
