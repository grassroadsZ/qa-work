from __future__ import annotations
"""接口库 diff 与变更传导（§11/§16）：impacts 表只存变更事件，
覆盖状态（synced/stale/uncovered）永远实时计算，不靠 impacts 判定。"""
import difflib
import json
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from .. import models
from . import cases, contract, dependencies, gates, git_repo, requirement_points as rp_svc

LOCATIONS = ("path_params", "query", "headers", "body_fields", "response_fields")
LOC_LABEL = {"path_params": "路径参数", "query": "Query 参数", "headers": "请求头",
             "body_fields": "请求体", "response_fields": "响应"}


# ---------- 结构化 OpenAPI diff ----------
def _field_map(op: dict, loc: str) -> dict:
    return {f["path"]: f for f in op.get(loc) or []}


def _name_similarity(old_path: str, new_path: str) -> float:
    """字段改名相似度：叶子名包含关系/共同词段优先，其次 difflib 比例。

    entrust_price 与 price（包含）应远高于与 channel，避免多候选时误配。
    """
    old_leaf = old_path.rsplit(".", 1)[-1].lower()
    new_leaf = new_path.rsplit(".", 1)[-1].lower()
    if old_leaf == new_leaf:
        return 1.0
    score = difflib.SequenceMatcher(None, old_leaf, new_leaf).ratio()
    if old_leaf in new_leaf or new_leaf in old_leaf:
        score += 0.6
    old_tokens = {t for t in old_leaf.split("_") if t}
    new_tokens = {t for t in new_leaf.split("_") if t}
    if old_tokens & new_tokens:
        score += 0.4 * len(old_tokens & new_tokens) / max(len(old_tokens), len(new_tokens))
    return score


def diff_contracts(old_ops: list[dict], new_ops: list[dict]) -> list[dict]:
    """接口新增/删除 + 字段新增/删除/类型变化/必填变化；删除接口标 breaking。

    同位置一删一增且类型相同 → 疑似改名（renames），给 AI 同步做字段映射。
    """
    # 同接口多份文档（限价/市价）先合并，diff 以合并结果为准
    old = {o["api_key"]: o for o in contract.merge_ops(old_ops)}
    new = {o["api_key"]: o for o in contract.merge_ops(new_ops)}
    changes = []
    for key in sorted(new.keys() - old.keys()):
        changes.append({"api_key": key, "change_type": "api_added", "is_breaking": False,
                        "module": new[key].get("module", ""),
                        "summary": new[key].get("summary", "")})
    for key in sorted(old.keys() - new.keys()):
        changes.append({"api_key": key, "change_type": "api_removed", "is_breaking": True,
                        "module": old[key].get("module", ""),
                        "summary": old[key].get("summary", "")})
    for key in sorted(old.keys() & new.keys()):
        for loc in LOCATIONS:
            of, nf = _field_map(old[key], loc), _field_map(new[key], loc)
            removed, added = sorted(of.keys() - nf.keys()), sorted(nf.keys() - of.keys())
            renames = []
            for r in list(removed):
                parent = r.rsplit(".", 1)[0] if "." in r else ""
                candidates = [a for a in added
                              if nf[a].get("type") == of[r].get("type")
                              and (a.rsplit(".", 1)[0] if "." in a else "") == parent]
                # 同类型多候选选名称最相似的；太不像（<0.35）不硬配改名，
                # 按删除+新增报，避免 entrust_price→channel 这类误判
                match = max(candidates, key=lambda a: _name_similarity(r, a), default=None)
                if match and _name_similarity(r, match) < 0.35:
                    match = None
                if match:
                    renames.append({"location": loc, "from": r, "to": match})
                    removed.remove(r)
                    added.remove(match)
            for rn in renames:
                changes.append({"api_key": key, "module": new[key].get("module", ""), "change_type": "field_renamed", "location": loc,
                                "field": rn["from"], "renamed_to": rn["to"], "is_breaking": True,
                                "before": of[rn["from"]], "after": nf[rn["to"]]})
            for f in removed:
                changes.append({"api_key": key, "module": new[key].get("module", ""), "change_type": "field_removed", "location": loc,
                                "field": f, "is_breaking": True, "before": of[f]})
            for f in added:
                req = bool(nf[f].get("required")) and loc != "response_fields"
                changes.append({"api_key": key, "module": new[key].get("module", ""), "change_type": "field_added", "location": loc,
                                "field": f, "is_breaking": req, "after": nf[f]})
            for f in sorted(of.keys() & nf.keys()):
                if of[f].get("type") != nf[f].get("type"):
                    changes.append({"api_key": key, "module": new[key].get("module", ""), "change_type": "field_type_changed", "location": loc,
                                    "field": f, "is_breaking": True,
                                    "before": of[f], "after": nf[f]})
                if bool(of[f].get("required")) != bool(nf[f].get("required")):
                    tightened = bool(nf[f].get("required")) and loc != "response_fields"
                    changes.append({"api_key": key, "module": new[key].get("module", ""), "change_type": "field_required_changed",
                                    "location": loc, "field": f, "is_breaking": tightened,
                                    "before": of[f], "after": nf[f]})
    return changes


def change_text(c: dict) -> str:
    t, loc = c["change_type"], LOC_LABEL.get(c.get("location"), "")
    if t == "api_added":
        return f"新增接口 {c['api_key']}"
    if t == "api_removed":
        return f"删除接口 {c['api_key']}（破坏性变更）"
    if t == "field_renamed":
        return f"{c['api_key']} {loc}字段改名 {c['field']} → {c['renamed_to']}"
    if t == "field_removed":
        return f"{c['api_key']} {loc}字段删除 {c['field']}"
    if t == "field_added":
        req = "（必填）" if (c.get("after") or {}).get("required") else ""
        return f"{c['api_key']} {loc}字段新增 {c['field']}{req}"
    if t == "field_type_changed":
        return (f"{c['api_key']} {loc}字段 {c['field']} 类型 "
                f"{c['before'].get('type')} → {c['after'].get('type')}")
    if t == "field_required_changed":
        return (f"{c['api_key']} {loc}字段 {c['field']} 必填 "
                f"{bool(c['before'].get('required'))} → {bool(c['after'].get('required'))}")
    return f"{c['api_key']} {t} {c.get('field', '')}"


# ---------- impacts 落库（只存事件，pending 同源同资产合并更新） ----------
def _upsert(db: Session, project_id: int, source_type: str, source_id: str,
            affected_type: str, affected_id: str, is_breaking: bool, detail: dict) -> models.Impact:
    imp = (db.query(models.Impact)
           .filter_by(project_id=project_id, source_type=source_type, source_id=source_id,
                      affected_asset_type=affected_type, affected_asset_id=affected_id,
                      status="pending").first())
    if imp:
        imp.is_breaking = imp.is_breaking or is_breaking
        imp.change_detail_json = json.dumps(detail, ensure_ascii=False)
        return imp
    imp = models.Impact(project_id=project_id, source_type=source_type, source_id=source_id,
                        affected_asset_type=affected_type, affected_asset_id=affected_id,
                        is_breaking=is_breaking,
                        change_detail_json=json.dumps(detail, ensure_ascii=False), status="pending")
    db.add(imp)
    db.flush()
    return imp


def ac_referenced_apis(ac: dict) -> set[str]:
    return {s.get("api") for _, s in gates.all_steps(ac) if s.get("api")}


def create_contract_impacts(db: Session, project, repo: Path, changes: list[dict],
                            sync_id: int | None = None) -> list[models.Impact]:
    """接口库变更引用用例：凡步骤引用了变更接口的接口用例生成 impact（新增接口不影响存量）。"""
    by_api: dict[str, list[dict]] = {}
    for c in changes:
        if c["change_type"] != "api_added":
            by_api.setdefault(c["api_key"], []).append(c)
    if not by_api:
        return []
    out = []
    for ac in cases.scan_api_cases(repo):
        if ac.get("status") == "deprecated":
            continue
        for api_key in sorted(ac_referenced_apis(ac) & by_api.keys()):
            cs = by_api[api_key]
            out.append(_upsert(db, project.id, "contract", api_key, "api_case", ac["id"],
                               any(c["is_breaking"] for c in cs),
                               {"sync_id": sync_id, "changes": cs,
                                "summary": "；".join(change_text(c) for c in cs)}))
    db.commit()
    return out


def create_fc_impacts(db: Session, project, repo: Path, old_fc: dict | None,
                      new_fc: dict) -> list[models.Impact]:
    """功能用例修订采纳时：验证点变更（point_hash 对比）波及覆盖它的接口用例；
    references 引用了本 FC 文件的其他功能用例一并进影响清单。"""
    if not old_fc:
        return []
    old_vps = {vp["id"]: vp for vp in old_fc.get("verification_points") or []}
    new_vps = {vp["id"]: vp for vp in new_fc.get("verification_points") or []}
    changed = []
    for pid in sorted(old_vps.keys() | new_vps.keys()):
        o, n = old_vps.get(pid), new_vps.get(pid)
        if o and n and cases.point_hash(o.get("expect", "")) == cases.point_hash(n.get("expect", "")):
            continue
        changed.append({"point": pid,
                        "change": "removed" if not n else "added" if not o else "modified",
                        "before_expect": (o or {}).get("expect", ""),
                        "after_expect": (n or {}).get("expect", "")})
    out = []
    if changed:
        changed_ids = {c["point"] for c in changed}
        for ac in cases.scan_api_cases(repo):
            if ac.get("status") == "deprecated":
                continue
            hit = [c for c in changed if any(cv.get("point") == c["point"]
                                             for cv in ac.get("covers") or [])]
            if hit:
                out.append(_upsert(db, project.id, "functional_case", new_fc["id"],
                                   "api_case", ac["id"],
                                   any(c["change"] == "removed" for c in hit),
                                   {"fc_id": new_fc["id"],
                                    "fc_version_before": old_fc.get("version"),
                                    "fc_version_after": new_fc.get("version"),
                                    "changed_points": hit,
                                    "summary": f"{new_fc['id']} 验证点变更："
                                               + "、".join(c["point"] for c in hit)}))
    out += create_reference_impacts(db, project, repo,
                                    [f"functional-cases/{new_fc['id']}.md", new_fc["id"]],
                                    exclude_fc=new_fc["id"],
                                    reason=f"引用的 {new_fc['id']} 已修订（v{new_fc.get('version')}）")
    db.commit()
    return out


def create_reference_impacts(db: Session, project, repo: Path, changed_files: list[str],
                             exclude_fc: str | None = None, reason: str = "") -> list[models.Impact]:
    """references 文件变更：功能用例 references 引用的需求/知识/功能用例文件变了，进影响清单。"""
    out = []
    for fc in cases.scan_functional_cases(repo):
        if fc.get("status") == "deprecated" or fc["id"] == exclude_fc:
            continue
        refs = fc.get("references") or []
        hit = [r for r in refs if r in changed_files]
        if hit:
            out.append(_upsert(db, project.id, "reference", hit[0], "functional_case", fc["id"],
                               False, {"changed_files": hit, "summary": reason or
                                       f"引用文件变更：{'、'.join(hit)}"}))
    db.commit()
    return out


def create_include_impacts(db: Session, project, repo: Path, child_id: str,
                           old_child: dict | None, new_child: dict | None) -> list[models.Impact]:
    """子用例变更/deprecated/删除传导：所有（传递）include 它的父用例进影响清单。"""
    deprecated = bool(new_child and new_child.get("status") == "deprecated")
    removed = new_child is None
    out = []
    for parent_id in dependencies.dependents(repo, child_id):
        parent = next((a for a in cases.scan_api_cases(repo) if a["id"] == parent_id), None)
        if parent and parent.get("status") == "deprecated":
            continue
        summary = (f"子用例 {child_id} 已删除，include 它的 {parent_id} 无法执行" if removed else
                   f"子用例 {child_id} 已 deprecated，include 它的 {parent_id} 需改引用或恢复子用例"
                   if deprecated else
                   f"子用例 {child_id} 已修订（v{(old_child or {}).get('version')} -> "
                   f"v{(new_child or {}).get('version')}），include 它的 {parent_id} 需复核")
        out.append(_upsert(db, project.id, "api_case_include", child_id,
                           "api_case", parent_id, deprecated or removed,
                           {"child_id": child_id,
                            "child_version_before": (old_child or {}).get("version"),
                            "child_version_after": (new_child or {}).get("version"),
                            "child_status": (new_child or {}).get("status", "removed"),
                            "summary": summary}))
    db.commit()
    return out


def create_rp_impacts(db: Session, project, repo: Path, old_rp: dict,
                      new_rp: dict) -> list[models.Impact]:
    """需求点规则变更：关联功能用例标记需复查（pending impact，采纳修订后关闭）。"""
    out = []
    for fc in rp_svc.linked_fcs(new_rp["id"], cases.scan_functional_cases(repo)):
        out.append(_upsert(db, project.id, "requirement_point", new_rp["id"],
                           "functional_case", fc["id"], False,
                           {"rp_id": new_rp["id"],
                            "rp_version_before": old_rp.get("version"),
                            "rp_version_after": new_rp.get("version"),
                            "before_rule": old_rp.get("rule", ""),
                            "after_rule": new_rp.get("rule", ""),
                            "summary": f"需求点 {new_rp['id']}《{new_rp['title']}》规则已变更，"
                                       f"{fc['id']} 需复查"}))
    db.commit()
    return out


def impact_out(imp: models.Impact) -> dict:
    detail = json.loads(imp.change_detail_json or "{}")
    return {"id": imp.id, "project_id": imp.project_id, "source_type": imp.source_type,
            "source_id": imp.source_id, "affected_asset_type": imp.affected_asset_type,
            "affected_asset_id": imp.affected_asset_id, "is_breaking": bool(imp.is_breaking),
            "status": imp.status, "detail": detail, "summary": detail.get("summary", ""),
            "resolved_by_commit": imp.resolved_by_commit,
            "created_at": imp.created_at.isoformat() if imp.created_at else None}


# ---------- ack-sync / 采纳后关闭 ----------
async def ack_impact(db: Session, project, repo: Path, imp: models.Impact) -> dict:
    """确认无需修改：接口用例刷齐 covers 的 fc_version+point_hash 并 commit，关闭 impact。"""
    commit = None
    if imp.affected_asset_type == "api_case":
        ac = next((a for a in cases.scan_api_cases(repo) if a["id"] == imp.affected_asset_id), None)
        if not ac:
            raise ValueError(f"接口用例 {imp.affected_asset_id} 不存在")
        fcs = {vp["id"]: (fc, vp) for fc in cases.scan_functional_cases(repo)
               for vp in fc.get("verification_points") or []}
        payload = {k: v for k, v in ac.items() if k not in ("file", "raw_yaml")}
        for c in payload.get("covers") or []:
            if c["point"] in fcs:
                c["fc_version"] = fcs[c["point"]][0].get("version", 1)
                c["point_hash"] = fcs[c["point"]][1]["point_hash"]
        rel = f"api-cases/{payload['id']}.yaml"
        async with git_repo.repo_lock(str(repo)):
            (repo / rel).write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
                                    encoding="utf-8")
            commit = git_repo.commit_paths(repo, f"chore: ack-sync {payload['id']} 确认无需修改（impact #{imp.id}）", [rel])
    imp.status = "resolved"
    imp.resolved_by_commit = commit
    db.add(models.AuditLog(project_id=project.id, action="ack_impact", target_type=imp.affected_asset_type,
                           target_id=imp.affected_asset_id, commit_hash=commit,
                           detail_json=json.dumps({"impact_id": imp.id, "source": imp.source_id},
                                                  ensure_ascii=False)))
    db.commit()
    return {"ok": True, "commit_hash": commit, "impact": impact_out(imp)}


def resolve_after_adopt(db: Session, project, repo: Path, kind: str, asset_id: str,
                        commit: str) -> list[int]:
    """草案采纳后关闭对应 impact：接口用例采纳时已按当前接口库重跑门禁且 covers 已刷齐，
    其 pending 接口库/功能用例 impact 视为已同步；功能用例采纳关闭引用类 impact。"""
    source_types = ("contract", "functional_case", "api_case_include") if kind == "api_case" else ("reference", "requirement_point")
    rows = (db.query(models.Impact)
            .filter_by(project_id=project.id, affected_asset_id=asset_id, status="pending")
            .filter(models.Impact.source_type.in_(source_types)).all())
    for imp in rows:
        imp.status = "resolved"
        imp.resolved_by_commit = commit
    if rows:
        db.commit()
    return [i.id for i in rows]
