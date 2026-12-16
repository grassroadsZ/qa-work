from __future__ import annotations
"""项目概览聚合：产出全貌一次返回（需求原文/评审疑问/需求点/功能用例/验证点/
接口用例/接口库/知识库计数与覆盖），前端概览页不再多次请求拼。

评审疑问从需求文件末尾「澄清记录」段解析（计划确认时写回需求文档的 Q 条目），
这是评审结论的落盘形态；没有澄清记录的需求文件疑问数为 0，不编造。
"""
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models
from . import cases, contract, knowledge
from . import requirement_points as rp_svc

_SEV_ZH = {"high": "高", "medium": "中", "low": "低"}
_Q_RE = re.compile(r"^\s*[-*]\s*(Q\d+)\s*(?:\[(\w+)\])?\s*[.、:：]?\s*(.+?)\s*$")
_ASSET_GLOBS = ("requirements/*.md", "requirement-points/*.md",
                "functional-cases/*.md", "api-cases/*.yaml",
                "knowledge/*.md", "contracts/**/*.yaml")


def _ts(dt) -> float:
    if dt is None:
        return 0.0
    if isinstance(dt, (int, float)):
        return float(dt)
    if dt.tzinfo is None:  # DB 里存的是 UTC naive
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _iso(ts: float) -> str | None:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None


def last_activity_ts(db: Session, project: models.Project) -> float:
    """项目最近活动 = 最新会话消息 / 会话更新 / 资产文件修改 / 项目创建，取最大。"""
    last_msg = (db.query(func.max(models.Message.created_at))
                .join(models.Conversation,
                      models.Message.conversation_id == models.Conversation.id)
                .filter(models.Conversation.project_id == project.id).scalar())
    last_conv = (db.query(func.max(models.Conversation.updated_at))
                 .filter_by(project_id=project.id).scalar())
    repo = Path(project.asset_repo_path)
    asset_ts = 0.0
    for pattern in _ASSET_GLOBS:
        for f in repo.glob(pattern):
            try:
                asset_ts = max(asset_ts, f.stat().st_mtime)
            except OSError:
                continue
    return max(_ts(last_msg), _ts(last_conv), asset_ts, _ts(project.created_at))


def parse_clarifications(text: str) -> list[dict]:
    """解析需求文件「澄清记录」段的 Q 条目与处理状态。

    条目形如：
      - Q1 [high] 疑问？
        - 采纳建议默认：…… / 暂不处理（留痕）…… / 回答：……
    状态：含「暂不处理/待确认」→ pending（待业务确认）；
    含「采纳…默认」→ default_accepted；其余有结论行 → answered；无结论行 → pending。
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if ln.lstrip().startswith("#") and "澄清记录" in ln), None)
    if start is None:
        return []
    items: list[dict] = []
    for ln in lines[start + 1:]:
        if re.match(r"^#{1,2}\s", ln):  # 下一个同级/上级标题，澄清段结束
            break
        m = _Q_RE.match(ln)
        if m and not ln.startswith((" ", "\t")):
            items.append({"id": m.group(1), "severity": m.group(2) or "",
                          "severity_label": _SEV_ZH.get(m.group(2) or "", ""),
                          "question": m.group(3).strip(), "resolution": ""})
        elif items and ln.strip():
            extra = re.sub(r"^\s*[-*]\s*", "", ln).strip()
            items[-1]["resolution"] = (items[-1]["resolution"] + " " + extra).strip()
    for it in items:
        r = it["resolution"]
        if not r or "暂不处理" in r or "待确认" in r:
            it["status"], it["status_label"] = "pending", "待业务确认"
        elif "采纳" in r and "默认" in r:
            it["status"], it["status_label"] = "default_accepted", "已采纳默认"
        else:
            it["status"], it["status_label"] = "answered", "已回答"
    return items


def _clarification_summary(items: list[dict]) -> dict:
    out = {"total": len(items), "default_accepted": 0, "answered": 0, "pending": 0,
           "items": items}
    for it in items:
        out[it["status"]] += 1
    return out


def list_requirements(repo: Path) -> list[dict]:
    out = []
    for f in sorted((repo / "requirements").glob("*.md")):
        text = f.read_text(encoding="utf-8", errors="ignore")
        first = text.splitlines()[:1]
        out.append({
            "file_path": f"requirements/{f.name}",
            "title": first[0].lstrip("# ").strip() if first else f.name,
            "size_bytes": f.stat().st_size,
            "updated_at": _iso(f.stat().st_mtime),
            "clarifications": _clarification_summary(parse_clarifications(text)),
        })
    # 最近更新的需求在前（概览页先看到当前这份）
    out.sort(key=lambda r: r["updated_at"] or "", reverse=True)
    return out


def requirement_detail(repo: Path, file_path: str) -> dict | None:
    """读需求原文；只允许 requirements/ 下的 .md，防路径穿越。"""
    base = (repo / "requirements").resolve()
    target = (repo / file_path).resolve()
    if target.parent != base or target.suffix != ".md" or not target.is_file():
        return None
    text = target.read_text(encoding="utf-8", errors="ignore")
    first = text.splitlines()[:1]
    return {"file_path": f"requirements/{target.name}",
            "title": first[0].lstrip("# ").strip() if first else target.name,
            "size_bytes": target.stat().st_size,
            "updated_at": _iso(target.stat().st_mtime),
            "content": text,
            "clarifications": _clarification_summary(parse_clarifications(text))}


def main_conversation(db: Session, pid: int) -> dict | None:
    """主对话 = 消息最多的会话（链路对话），并列取最早；无消息时取最早会话。"""
    rows = (db.query(models.Conversation, func.count(models.Message.id))
            .outerjoin(models.Message,
                       models.Message.conversation_id == models.Conversation.id)
            .filter(models.Conversation.project_id == pid)
            .group_by(models.Conversation.id)
            .order_by(func.count(models.Message.id).desc(),
                      models.Conversation.id.asc()).all())
    if not rows:
        return None
    conv, count = rows[0]
    return {"id": conv.id, "title": conv.title, "message_count": count,
            "conversation_count": len(rows)}


def build_overview(db: Session, project: models.Project) -> dict:
    repo = Path(project.asset_repo_path)
    reqs = list_requirements(repo)
    rps = [r for r in rp_svc.scan_requirement_points(repo)
           if r.get("status") != "deprecated"]
    fcs = [f for f in cases.scan_functional_cases(repo)
           if f.get("status") != "deprecated"]
    acs = [a for a in cases.scan_api_cases(repo) if a.get("status") != "deprecated"]
    vp_total = sum(len(f.get("verification_points") or []) for f in fcs)
    cov = cases.compute_coverage(fcs, acs)["summary"]
    covered_rp = set()
    for fc in fcs:
        covered_rp.update(fc.get("requirement_points") or [])
        if fc.get("requirement_point_id"):
            covered_rp.add(fc["requirement_point_id"])
    uncovered_rps = [{"id": r["id"], "title": r.get("title", "")}
                     for r in rps if r["id"] not in covered_rp]
    clar = {"total": 0, "default_accepted": 0, "answered": 0, "pending": 0}
    for r in reqs:
        for k in clar:
            clar[k] += r["clarifications"][k]
    main_conv = main_conversation(db, project.id)
    return {
        "project": {"id": project.id, "name": project.name,
                    "asset_repo_path": project.asset_repo_path,
                    "last_activity_at": _iso(last_activity_ts(db, project))},
        "requirements": reqs,
        "clarifications": clar,
        "counts": {
            "requirements": len(reqs),
            "requirement_points": len(rps),
            "functional_cases": len(fcs),
            "verification_points": vp_total,
            "api_cases": len(acs),
            "contracts": len(contract.scan_contracts(repo)),
            "knowledge": len(knowledge.scan_knowledge(repo)),
            "conversations": main_conv["conversation_count"] if main_conv else 0,
        },
        "rp_coverage": {
            "covered": len(rps) - len(uncovered_rps), "total": len(rps),
            "percent": round(100 * (len(rps) - len(uncovered_rps)) / len(rps))
                       if rps else None,
            "uncovered": uncovered_rps,
        },
        "vp_coverage": {**cov, "total": vp_total,
                        "percent": round(100 * cov["synced"] / vp_total)
                                   if vp_total else None},
        "main_conversation": main_conv,
    }
