from __future__ import annotations
"""接口库同步/变更检测服务：Apifox 同步、本地变更检测、码值知识提取。

路由层与任务 Agent 工具（sync_apifox/detect_changes）共用；同步后 diff+commit+impacts。
"""
import json
import subprocess
import tempfile
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models
from . import apifox, audit, cases, contract, drafts as draft_svc, git_repo, knowledge
from . import impacts as impact_svc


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



async def sync_apifox(db, project, services: list[str] | None = None):
    """跑 Apifox 同步：只同步勾选的服务（services 子集，未传全量兼容 MCP/CI）；
    工作区有未提交变更先自动提交（不阻断）；逐服务替换 contracts/<服务> 后 diff+commit+impacts，
    单个服务失败只记在该服务结果里，不阻断其他服务。"""
    repo = Path(project.asset_repo_path)
    configured = apifox.load_services(project)
    if services is not None:
        targets = list(dict.fromkeys(s.strip() for s in services if s and s.strip()))
        if not targets:
            raise HTTPException(400, "未选择要同步的服务，勾选至少一个再同步")
    else:
        targets = list(configured)
    if not targets:
        raise HTTPException(400, "未配置 Apifox 服务，先在接口库页配置分享链接（或用本地变更检测）")
    for t in targets:
        if t not in configured:
            raise HTTPException(404, f"服务 {t} 未配置 Apifox 分享链接")
    async with git_repo.repo_lock(str(repo)):
        dirty = git_repo.dirty_files(repo)
        auto_committed = []
        if dirty:
            git_repo.commit_all(repo, "chore: Apifox 同步前自动提交工作区变更")
            auto_committed = dirty
        results = []
        for service in targets:
            cfg = configured[service]
            old_ops = [o for o in contract.scan_contracts(repo) if o["service"] == service]
            try:
                password = apifox.decrypt_password(cfg.get("password_enc") or cfg.get("password") or "")
                fetched = await apifox.fetch_service(service, cfg.get("share_url", ""), password,
                                                     repo / "contracts" / service)
                new_ops = [o for o in contract.scan_contracts(repo) if o["service"] == service]
                r = await _finish_sync(db, project, repo, service, old_ops, new_ops,
                                 f"sync: Apifox 接口库同步 {service}")
                r.update(fetched)
                r["manual_conflicts"] = [
                    {"api_key": o["api_key"], "summary": o.get("summary", "")}
                    for o in new_ops if o.get("source_conflict")]
                r["ok"] = True
            except Exception as e:  # 失败隔离：记原因继续下一个服务
                db.rollback()
                msg = str(e) if isinstance(e, ValueError) else f"{type(e).__name__}: {e}"
                r = {"service": service, "ok": False, "error": msg,
                     "changes": [], "change_texts": [], "impacts": [], "manual_conflicts": []}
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
            if len(parts) != 4 or parts[2] not in ("openapi", "manual") or not rel.endswith((".yaml", ".yml")):
                continue
            content = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                                     capture_output=True, text=True).stdout
            f = Path(td) / parts[3]
            f.write_text(content, encoding="utf-8")
            ops.extend(contract.parse_openapi_file(f, parts[1]))
    return ops



async def detect_changes(db, project):
    """本地变更检测：直接改了 contracts/（或被 references 引用的需求/知识、功能用例）文件时，
    对比 HEAD 做结构化 diff、commit 并生成 impacts（无真实 Apifox 链接时的模拟同步路径）。"""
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
        audit.add(db, project.id, "detect_local_changes", "project", project.id,
                  detail={"dirty_files": dirty, "impacts": [i.id for i in extra]})
        db.commit()
    return {"ok": True, "results": results, "auto_committed_files": auto_committed}


