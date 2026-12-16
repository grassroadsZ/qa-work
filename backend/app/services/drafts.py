from __future__ import annotations
"""草案服务：create_draft（门禁+自愈+审稿）、版本链、结构化 diff、采纳落盘/弃用。"""
import copy
import difflib
import hashlib
import json
import logging
import re
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from .. import models
from . import ai, cases, contract, gates, git_repo, impacts as impact_svc, knowledge

logger = logging.getLogger(__name__)


_KIND_DIR = {"functional_case": ("FC", "functional-cases"),
             "api_case": ("AC", "api-cases"), "knowledge": ("KB", "knowledge")}
DRAFT_KINDS = ("functional_case", "api_case", "knowledge", "custom_function")


def next_asset_id(db: Session, repo: Path, kind: str, project_id: int | None = None) -> str:
    prefix, dirname = _KIND_DIR.get(kind, ("AC", "api-cases"))
    nums = [int(m.group(1)) for f in (repo / dirname).glob(f"{prefix}-*")
            if (m := re.match(rf"{prefix}-(\d+)", f.name))]
    for d in db.query(models.Draft).filter(models.Draft.target_asset_id.like(f"{prefix}-%"),
            models.Draft.project_id == project_id):
        if m := re.match(rf"{prefix}-(\d+)", d.target_asset_id or ""):
            nums.append(int(m.group(1)))
    return f"{prefix}-{(max(nums) + 1) if nums else 1:04d}"


def _normalize(db, repo, kind, payload, parent=None, project_id=None):
    p = copy.deepcopy(payload)
    if kind == "custom_function":
        filename = str(p.get("filename") or p.get("file") or "project_funcs.py")
        p["filename"] = filename
        p["code"] = str(p.get("code") or p.get("source") or "")
        p.pop("source", None)
        p.setdefault("title", filename)
        p["id"] = parent.target_asset_id if parent is not None else filename
        return p
    p.pop("file", None)
    p.pop("raw_yaml", None)
    if parent is not None:  # 新版沿用编号
        p["id"] = parent.target_asset_id
    elif not p.get("id"):
        p["id"] = next_asset_id(db, repo, kind, project_id)
    _prefix = _KIND_DIR.get(kind, ("", ""))[0]
    if _prefix and not re.fullmatch(rf"{_prefix}-\d+", str(p["id"])):
        raise ValueError(f"草案 id 格式不合法: {p['id']!r}（应为 {_prefix}-数字，防路径穿越写仓外）")
    if kind == "knowledge":
        from datetime import date as _date
        p["content"] = str(p.get("content") or p.get("body") or "")
        p.pop("body", None)
        p.setdefault("source_type", "manual")
        p.setdefault("source_ref", "")
        p.setdefault("effective_date", _date.today().isoformat())
        p.setdefault("status", "active")
        sup = p.get("supersedes") or []
        p["supersedes"] = sup if isinstance(sup, list) else [sup]
        # 与已有 active 知识冲突时标 CONFLICT 并排呈现（不覆盖、不自行选边）
        conflicts = knowledge.detect_conflicts(repo, p["content"], p.get("source_ref") or "知识草案")
        own = [c for c in conflicts if c.get("existing_kb_id") != p.get("id")
               and c.get("existing_kb_id") not in p["supersedes"]
               and p.get("source_type") != "conflict_ruling"]
        if own and "CONFLICT" not in p["content"]:
            p["content"] += "\n\n" + "\n".join(
                f"CONFLICT: 与 {c['existing_source']} 口径冲突——旧：{c['existing_claim']}；"
                f"新：{c['new_claim']}（待裁决）" for c in own[:3])
        p["conflicts"] = own
    if kind == "functional_case":
        for i, vp in enumerate(p.get("verification_points") or [], 1):
            vp["id"] = f"{p['id']}-V{i}"
            vp.pop("point_hash", None)
            vp.pop("coverage_status", None)
        # steps 断言 verifies 的 VPn 占位同步改成正式验证点编号，
        # 免得下游 ac_writer 把 VPn 当 covers.point 照抄（M5 实测）
        for step in p.get("steps") or []:
            if not isinstance(step, dict):
                continue
            for a in step.get("assertions") or []:
                if isinstance(a, dict) and re.fullmatch(r"VP(\d+)", str(a.get("verifies") or "")):
                    a["verifies"] = f"{p['id']}-V{a['verifies'][2:]}"
        p.setdefault("references", [])
        p.setdefault("requirement_points", [])
        p.setdefault("status", "active")
        p.setdefault("version", 1)
    if kind == "api_case":
        p = _normalize_ac(repo, p)
    return p


_AC_TOP_KEYS = ("id", "title", "status", "version", "tags", "requires_trading_hours",
                "covers", "setup", "steps", "teardown")
_POINT_RE = re.compile(r"FC-\d+-V\d+$")
_AC_STEP_KEYS = ("name", "api", "include", "params", "body", "query", "path_params",
                 "headers", "extract", "assert", "poll", "on_failure", "body_type", "login",
                 "teardown_policy", "timeout", "form", "files", "follow_redirects")


def _wrap_param_specs(node: dict) -> dict:
    """裸值参数（cust_id: "100001"）包成 constant 规格；嵌套对象递归。"""
    out = {}
    for k, v in node.items():
        if isinstance(v, dict) and "source" not in v:
            out[k] = _wrap_param_specs(v)
        elif isinstance(v, dict):
            out[k] = v
        else:
            out[k] = {"source": "constant", "value": v}
    return out


def _normalize_ac(repo, p: dict) -> dict:
    """接口用例 payload 确定性纠偏（M5 真实模型实测的形态偏差）：
    covers.point 写成 VPn 占位/与 point_hash 互换、fc_version 写成 status 值、
    参数写成 params:{"query.x":...}、断言 expected/verifies 字符串形态、
    顶层混入计划字段（fc_id/intent/apis 等）落盘成垃圾 YAML。
    只做无歧义的形态修正，内容对错仍归门禁+审稿。"""
    # VPn 占位 -> 正式验证点编号（payload 自带 verification_points 时可映射）
    vp_map, vp_expect = {}, {}
    for vp in p.get("verification_points") or []:
        if not isinstance(vp, dict):
            continue
        vid, ph = str(vp.get("id") or ""), str(vp.get("point_hash") or "")
        if _POINT_RE.fullmatch(ph):
            vp_map[vid] = ph
            if vp.get("expect"):
                vp_expect[ph] = vp["expect"]
        elif _POINT_RE.fullmatch(vid) and vp.get("expect"):
            vp_expect[vid] = vp["expect"]
    fcs = {f["id"]: f for f in cases.scan_functional_cases(repo)}
    contract_ops = {o["api_key"]: o for o in contract.scan_contracts(repo)}
    repo_points = {vp["id"]: (fc, vp) for fc in fcs.values()
                   for vp in fc.get("verification_points") or []}

    def fix_point(point, point_hash=""):
        point, point_hash = str(point or ""), str(point_hash or "")
        if point in vp_map:
            point = vp_map[point]
        elif not _POINT_RE.fullmatch(point) and _POINT_RE.fullmatch(point_hash):
            point, point_hash = point_hash, ""
        return point, point_hash

    covers = []
    for c in p.get("covers") or []:
        if not isinstance(c, dict):
            continue
        point, ph = fix_point(c.get("point"), c.get("point_hash"))
        fc_id = point.rsplit("-V", 1)[0] if _POINT_RE.fullmatch(point) else ""
        version = c.get("fc_version")
        if not isinstance(version, int):
            version = (fcs.get(fc_id) or {}).get("version") or 1
        if not re.fullmatch(r"[0-9a-f]{8}", ph):
            expect = vp_expect.get(point) or (repo_points.get(point) or (None, {}))[1].get("expect")
            ph = cases.point_hash(expect) if expect else ph
        covers.append({"point": point, "fc_version": version, "point_hash": ph,
                       "type": c.get("type") if c.get("type") in ("full", "partial") else "full"})
    if covers:
        p["covers"] = covers
    for section in ("setup", "steps", "teardown"):
        for i, step in enumerate(p.get(section) or []):
            if not isinstance(step, dict):
                continue
            # request:{query/body/...} 包裹形态展开到步骤顶层
            request = step.pop("request", None)
            if isinstance(request, dict):
                for container in ("query", "body", "path_params", "headers", "params"):
                    if isinstance(request.get(container), dict):
                        step.setdefault(container, {}).update(request[container])
            step = {k: v for k, v in step.items() if k in _AC_STEP_KEYS}
            # 表单/上传接口自动补 body_type（writer 漏写/被剥字段时确定性纠偏）
            op = contract_ops.get(str(step.get("api") or ""))
            if op and "x-www-form-urlencoded" in (op.get("body_content_type") or ""):
                step["body_type"] = "form"
            elif op and "multipart/form-data" in (op.get("body_content_type") or ""):
                step["body_type"] = "multipart"
            p[section][i] = step
            params = step.get("params")
            if isinstance(params, dict) and not step.get("include"):
                rest = {}
                for k, v in params.items():
                    m = re.match(r"(query|body|path_params|headers)\.(.+)$", str(k))
                    if m:
                        step.setdefault(m.group(1), {})[m.group(2)] = v
                    else:
                        rest[k] = v
                if rest:
                    step["params"] = rest
                else:
                    step.pop("params", None)
            for container in ("body", "params", "query", "path_params", "headers"):
                if isinstance(step.get(container), dict):
                    step[container] = _wrap_param_specs(step[container])
            for a in step.get("assert") or []:
                if not isinstance(a, dict):
                    continue
                a["type"] = {"json_path": "jsonpath", "jsonpath_expr": "jsonpath",
                             "status": "status_code"}.get(a.get("type"), a.get("type"))
                if isinstance(a.get("path"), str) and a["path"].startswith("$."):
                    a["path"] = a["path"][2:]
                a["op"] = {"exists": "not_empty", "equals": "eq", "not_equals": "ne",
                           "greater_than": "gt", "less_than": "lt"}.get(
                               a.get("op"), a.get("op"))
                a.pop("target", None)
                if "value" not in a and "expected" in a:
                    a["value"] = a.pop("expected")
                else:
                    a.pop("expected", None)
                v = a.get("verifies")
                if isinstance(v, str):
                    v = [v]
                if isinstance(v, list):
                    a["verifies"] = [fix_point(x)[0] for x in v]
    if p.get("status") not in ("active", "deprecated"):
        p["status"] = "active"
    p.setdefault("version", 1)
    return {k: p[k] for k in _AC_TOP_KEYS if k in p}


def structured_diff(before, after, path="") -> list[dict]:
    items = []
    if isinstance(before, dict) and isinstance(after, dict):
        for k in sorted(set(before) | set(after), key=str):
            items += structured_diff(before.get(k), after.get(k), f"{path}.{k}" if path else str(k))
    elif isinstance(before, list) and isinstance(after, list):
        for i in range(max(len(before), len(after))):
            items += structured_diff(before[i] if i < len(before) else None,
                                     after[i] if i < len(after) else None, f"{path}[{i}]")
    elif before != after:
        kind = "added" if before is None else "removed" if after is None else "changed"
        items.append({"path": path, "type": kind, "before": before, "after": after})
    return items[:100]


def _render_text(kind, payload) -> str:
    if kind == "functional_case":
        p = copy.deepcopy(payload)
        p.setdefault("version", 1)
        return cases.render_functional_case(p)
    if kind == "custom_function":
        return str(payload.get("code") or "")
    if kind == "knowledge":
        return knowledge.render_kb(payload)
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def _diff_json(kind, parent_payload, payload):
    if parent_payload is None:
        return None
    text_diff = "\n".join(difflib.unified_diff(
        _render_text(kind, parent_payload).splitlines(), _render_text(kind, payload).splitlines(),
        fromfile="上一版", tofile="本版", lineterm=""))
    return json.dumps({"items": structured_diff(parent_payload, payload), "text_diff": text_diff},
                      ensure_ascii=False)


def _asset_rel(kind: str, payload: dict) -> str:
    if kind == "custom_function":
        return f"functions/{payload.get('filename') or 'project_funcs.py'}"
    dirname = _KIND_DIR.get(kind, ("AC", "api-cases"))[1]
    ext = "yaml" if kind == "api_case" else "md"
    return f"{dirname}/{payload.get('id')}.{ext}"


def _asset_hash(repo: Path, kind: str, payload: dict) -> str:
    f = repo / _asset_rel(kind, payload)
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""


async def create_draft(db: Session, project, kind: str, payload: dict, conversation_id=None,
                       parent: models.Draft | None = None, heal: bool = False) -> models.Draft:
    """AI 产出唯一入口：门禁 Error 时（AI 路径）自动自愈最多 2 次，再跑 reviewer 审稿。"""
    if kind not in DRAFT_KINDS:
        raise ValueError(f"未知草案类型 {kind}（可选: {', '.join(DRAFT_KINDS)}）")
    if not payload or not isinstance(payload, dict):
        raise ValueError(f"{kind} 草案 payload 必须是非空对象")
    for _field in ("steps", "setup", "teardown", "covers", "verification_points",
                   "preconditions", "requirement_points"):
        if _field in payload and payload[_field] is not None \
                and not isinstance(payload[_field], list):
            raise ValueError(f"{kind} 草案 {_field} 必须是列表，收到 {type(payload[_field]).__name__}")
    for _field in ("steps", "setup", "teardown") if kind == "api_case" else ():
        for _i, _st in enumerate(payload.get(_field) or []):
            if not isinstance(_st, dict):
                raise ValueError(f"{kind} 草案 {_field}[{_i}] 必须是对象")
            if isinstance(_st.get("assert"), str):
                raise ValueError(f"{kind} 草案 {_field}[{_i}].assert 必须是断言列表，不是字符串")
    repo = Path(project.asset_repo_path)
    payload = _normalize(db, repo, kind, payload, parent, project.id)
    heal_history, result = [], gates.run_gates(repo, kind, payload)
    attempt = 0
    # covers 验证点不存在多因功能用例草案尚未采纳，采纳后门禁重跑自愈；
    # 这类错误不喂自愈（免得 writer 编造验证点），其余错误照常自愈
    def _healable(errors):
        return [e for e in errors
                if not re.fullmatch(r"covers 验证点 \S+ 不存在", e["message"])]
    while heal and _healable(result.errors) and attempt < 2:
        attempt += 1
        errors_before = [e["message"] for e in result.errors]
        payload = _normalize(db, repo, kind, await ai.heal_payload(repo, kind, payload, _healable(result.errors), attempt), parent, project.id)
        result = gates.run_gates(repo, kind, payload)
        heal_history.append({"attempt": attempt, "errors_before": errors_before,
                             "errors_after": [e["message"] for e in result.errors]})
    if parent is not None and parent.status == "pending":
        parent.status = "superseded"
    draft = models.Draft(
        project_id=project.id, conversation_id=conversation_id, kind=kind,
        target_asset_id=payload["id"], payload_json=json.dumps(payload, ensure_ascii=False),
        gate_result_json=json.dumps(result.to_dict(heal_history), ensure_ascii=False),
        diff_json=_diff_json(kind, json.loads(parent.payload_json) if parent else None, payload),
        version=(parent.version + 1) if parent else 1,
        parent_draft_id=parent.id if parent else None,
        model_name=settings_model(), prompt_version=ai.PROMPT_VERSION,
        references_json=json.dumps(payload.get("references") or [], ensure_ascii=False),
        base_asset_hash=_asset_hash(repo, kind, payload))
    db.add(draft)
    db.commit()
    db.refresh(draft)
    await _run_review(db, repo, draft)
    return draft


def settings_model():
    return ai.current_config()["model"] if ai.ai_mode() == "real" else "mock"


async def _run_review(db, repo, draft):
    """reviewer 独立审稿：按设计方案仅对功能用例/接口用例调用对应 reviewer；知识/函数草案走门禁校验直接完成。"""
    if draft.kind not in ("functional_case", "api_case"):
        draft.review_status = "done"
        db.commit()
        return
    payload = json.loads(draft.payload_json)
    last_err = ""
    for attempt in (1, 2):
        try:
            findings = await ai.review_draft(repo, draft.kind, payload)
            for f in findings:
                db.add(models.ReviewFinding(draft_id=draft.id, category=f.get("category", "logic"),
                                            target=str(f.get("target", "")), action=f.get("action", ""),
                                            reason=f.get("reason", "")))
            draft.review_status = "done"
            db.commit()
            return
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"[:300]
            logger.warning("审稿失败 draft=%s attempt=%s: %s", draft.id, attempt, last_err)
            if attempt == 2:
                draft.review_status = "failed"
                gate = json.loads(draft.gate_result_json or "{}")
                gate["review_error"] = last_err
                draft.gate_result_json = json.dumps(gate, ensure_ascii=False)
                db.commit()


def _render_safe(draft) -> str:
    try:
        return _render_text(draft.kind, json.loads(draft.payload_json))
    except Exception as e:  # 坏草案不毒化列表：回退 YAML 原文并标注
        return f"# 渲染失败: {type(e).__name__} {e}\n" + yaml.safe_dump(
            json.loads(draft.payload_json), allow_unicode=True, sort_keys=False)


def draft_out(db: Session, draft: models.Draft, with_versions=True) -> dict:
    gate_data = json.loads(draft.gate_result_json or "{}")
    out = {"id": draft.id, "project_id": draft.project_id, "conversation_id": draft.conversation_id,
           "kind": draft.kind, "target_asset_id": draft.target_asset_id,
           "payload": json.loads(draft.payload_json),
           "payload_text": _render_safe(draft),
           "gate_result": gate_data,
           "diff": json.loads(draft.diff_json) if draft.diff_json else None,
           "review_status": draft.review_status,
           "review_error": gate_data.get("review_error") or "",
           "status": draft.status,
           "version": draft.version, "parent_draft_id": draft.parent_draft_id,
           "model_name": draft.model_name, "adopted_commit_hash": draft.adopted_commit_hash,
           "findings": [{"id": f.id, "category": f.category, "target": f.target,
                         "action": f.action, "reason": f.reason, "status": f.status}
                        for f in db.query(models.ReviewFinding).filter_by(draft_id=draft.id)],
           "created_at": draft.created_at.isoformat() if draft.created_at else None}
    if with_versions:  # 版本链：沿 parent 回溯到根，再收集整条链
        root = draft
        while root.parent_draft_id:
            root = db.get(models.Draft, root.parent_draft_id)
        chain, cur = [], root
        while cur:
            chain.append({"id": cur.id, "version": cur.version, "status": cur.status,
                          "review_status": cur.review_status})
            cur = db.query(models.Draft).filter_by(parent_draft_id=cur.id).first()
        out["versions"] = chain
    return out


async def adopt_draft(db: Session, project, draft: models.Draft, confirm_warnings=False) -> dict:
    """采纳：门禁 Error 拒绝；Warning 需确认；写文件 + git commit + audit_logs。"""
    repo = Path(project.asset_repo_path)
    payload = json.loads(draft.payload_json)
    result = gates.run_gates(repo, draft.kind, payload)  # 采纳时以当前接口库/用例重跑门禁
    if result.errors:
        return {"ok": False, "code": 422, "gate_result": result.to_dict()}
    if result.warnings and not confirm_warnings:
        return {"ok": False, "code": 409, "gate_result": result.to_dict(),
                "message": "有 Warning，确认后采纳"}
    old_fc = None
    old_ac = None
    commit_paths_list = []
    async with git_repo.repo_lock(str(repo)):
        db.refresh(draft)
        if draft.status != "pending":
            return {"ok": False, "code": 409, "message": f"草案状态 {draft.status} 不可采纳"}
        # 双草案先后采纳：本草案基于的资产版本已被其他采纳/编辑改过时拒绝，
        # 不静默覆盖先采纳的修改（append 型函数草案是追加，不覆盖，豁免；
        # 存量草案 base_asset_hash 为 NULL 未知，不校验）
        if draft.base_asset_hash is not None and not (
                draft.kind == "custom_function" and payload.get("append")):
            if _asset_hash(repo, draft.kind, payload) != draft.base_asset_hash:
                return {"ok": False, "code": 409,
                        "message": f"资产 {payload.get('id') or payload.get('filename')} "
                                   "在草案生成后已被其他采纳或编辑更新，本草案基于旧版本，"
                                   "采纳会覆盖先前的修改，已拒绝。请查看当前版本后"
                                   "手动编辑本草案合并，或弃用后基于最新版重新生成"}
        if draft.kind == "functional_case":
            rel = f"functional-cases/{payload['id']}.md"
            existing = next((f for f in cases.scan_functional_cases(repo) if f["id"] == payload["id"]), None)
            old_fc = copy.deepcopy(existing) if existing else None
            payload["version"] = (existing["version"] + 1) if existing else 1
            payload.setdefault("status", "active")
            (repo / rel).write_text(cases.render_functional_case(copy.deepcopy(payload)), encoding="utf-8")
        elif draft.kind == "knowledge":
            rel = f"knowledge/{payload['id']}.md"
            (repo / "knowledge").mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(knowledge.render_kb(payload), encoding="utf-8")
            # 裁决/修订采纳：被 supersedes 的旧条目标 deprecated 保留历史（同一 commit）
            for sup_id in payload.get("supersedes") or []:
                if sup_id == payload["id"]:
                    continue
                old = knowledge.get_kb(repo, sup_id)
                if old and old.get("status") != "deprecated":
                    old["status"] = "deprecated"
                    if "已被" not in old["content"]:
                        old["content"] += (f"\n\n> 已被 {payload['id']} 取代"
                                           f"（superseded，{payload.get('effective_date', '')}），"
                                           "保留历史不再参与检索。")
                    (repo / old["file"]).write_text(knowledge.render_kb(old), encoding="utf-8")
        elif draft.kind == "custom_function":
            rel = f"functions/{payload['filename']}"
            target = repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            code = str(payload.get("code") or "")
            if payload.get("append") and target.exists():
                existing_code = target.read_text(encoding="utf-8")
                code = existing_code.rstrip() + "\n\n\n" + code.lstrip()
            target.write_text(code if code.endswith("\n") else code + "\n", encoding="utf-8")
        else:
            rel = f"api-cases/{payload['id']}.yaml"
            existing = next((a for a in cases.scan_api_cases(repo) if a["id"] == payload["id"]), None)
            old_ac = copy.deepcopy(existing) if existing else None
            payload["version"] = (existing["version"] + 1) if existing else 1
            payload.setdefault("status", "active")
            fcs = {vp["id"]: (fc, vp) for fc in cases.scan_functional_cases(repo)
                   for vp in fc.get("verification_points") or []}
            for c in payload.get("covers") or []:  # 采纳时刷新 fc_version+point_hash
                if c["point"] in fcs:
                    c["fc_version"] = fcs[c["point"]][0].get("version", 1)
                    c["point_hash"] = fcs[c["point"]][1]["point_hash"]
            (repo / rel).write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
        label = {"functional_case": "功能用例", "custom_function": "自定义函数",
                 "knowledge": "知识条目"}.get(
            draft.kind, "接口用例")
        _target = (repo / rel).resolve()
        if repo.resolve() not in _target.parents:
            raise ValueError(f"采纳目标越界: {rel}")
        commit = git_repo.commit_paths(repo, f"feat: 采纳{label} {payload['id']} {payload.get('title', '')}", commit_paths_list or [rel])
    draft.status = "adopted"
    draft.payload_json = json.dumps(payload, ensure_ascii=False)
    draft.adopted_commit_hash = commit
    draft.gate_result_json = json.dumps(result.to_dict(
        json.loads(draft.gate_result_json or "{}").get("heal_history")), ensure_ascii=False)
    db.add(models.AuditLog(project_id=project.id, action="adopt_draft", target_type=draft.kind,
                           target_id=payload["id"], file_path=rel, commit_hash=commit,
                           detail_json=json.dumps({"draft_id": draft.id, "version": draft.version},
                                                  ensure_ascii=False)))
    db.commit()
    # M4 变更传导：功能用例修订生成 impacts；采纳关闭受影响资产的 pending impact
    created_impacts = []
    if draft.kind == "functional_case" and old_fc:
        created_impacts = [i.id for i in impact_svc.create_fc_impacts(db, project, repo, old_fc, payload)]
    if draft.kind == "api_case" and old_ac:
        # M5 子用例变更/deprecated 传导到 include 它的父用例
        created_impacts += [i.id for i in impact_svc.create_include_impacts(
            db, project, repo, payload["id"], old_ac, payload)]
    resolved_impacts = impact_svc.resolve_after_adopt(db, project, repo, draft.kind, payload["id"], commit)
    extra = {}
    if draft.kind == "knowledge" and payload.get("conflict_id"):
        conflict = db.get(models.Conflict, payload["conflict_id"])
        if conflict and conflict.status == "pending":
            from datetime import datetime, timezone
            conflict.status, conflict.ruled_at = "ruled", datetime.now(timezone.utc)
            db.commit()
            extra["ruled_conflict_id"] = conflict.id
    if draft.kind == "functional_case" and payload.get("requirement"):
        # M6 需求蒸馏：功能用例采纳时自动生成知识草案（去重：同需求已有待采纳/已采纳则不重复）
        kd = await maybe_distill_requirement(db, project, payload["requirement"],
                                             conversation_id=draft.conversation_id)
        if kd:
            extra["knowledge_draft_id"] = kd.id
            extra["knowledge_draft"] = draft_out(db, kd)
    _advance_conversation(db, draft)
    return {"ok": True, "file_path": rel, "commit_hash": commit, "draft": draft_out(db, draft),
            "created_impacts": created_impacts, "resolved_impacts": resolved_impacts, **extra}


async def maybe_distill_requirement(db, project, req_file, conversation_id=None):
    """需求蒸馏草案（去重）。返回新建草案或 None。"""
    repo = Path(project.asset_repo_path)
    if not req_file or not (repo / req_file).exists():
        return None
    for d in db.query(models.Draft).filter_by(project_id=project.id, kind="knowledge"):
        if d.status in ("pending", "adopted"):
            pl = json.loads(d.payload_json)
            if pl.get("source_type") == "requirement_distill" and pl.get("source_ref") == req_file:
                return None
    payload = knowledge.distill_requirement(
        (repo / req_file).read_text(encoding="utf-8", errors="ignore"), req_file)
    if not payload:
        return None
    return await create_draft(db, project, "knowledge", payload,
                              conversation_id=conversation_id, heal=False)


def discard_draft(db: Session, project, draft: models.Draft) -> dict:
    db.refresh(draft)
    if draft.status != "pending":
        return {"ok": False, "code": 409, "message": f"草案状态 {draft.status} 不可弃用",
                "draft": draft_out(db, draft)}
    draft.status = "discarded"
    db.add(models.AuditLog(project_id=project.id, action="discard_draft", target_type=draft.kind,
                           target_id=draft.target_asset_id,
                           detail_json=json.dumps({"draft_id": draft.id}, ensure_ascii=False)))
    db.commit()
    _advance_conversation(db, draft)
    return {"ok": True, "draft": draft_out(db, draft)}


def _advance_conversation(db, draft):
    """采纳/弃用后：同会话还有 pending 草案则切到下一条继续 reviewing，否则回 idle。"""
    if not draft.conversation_id:
        return
    conv = db.get(models.Conversation, draft.conversation_id)
    if not conv or conv.stage != "reviewing_draft":
        return  # 知识草案等旁支采纳不打断待确认计划/空闲对话
    nxt = db.query(models.Draft).filter_by(conversation_id=conv.id, status="pending") \
        .order_by(models.Draft.id).first()
    conv.active_draft_id = nxt.id if nxt else None
    conv.stage = "reviewing_draft" if nxt else "idle"
    if not nxt:
        conv.pending_plan_json = None
    db.commit()
