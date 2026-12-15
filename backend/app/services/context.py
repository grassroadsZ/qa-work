from __future__ import annotations
"""上下文组装（M6）：资产联想/引用 + 优先级拼装 + 超限截断提示。

优先级（后端实现，不靠模型自觉）：本轮需求原文 > 引用文件全文 >
知识库检索命中 > 历史需求检索命中。超预算时先截历史需求、再截知识、
最后截引用尾部，本轮需求不截；截断了什么要提示并落计划。
"""
import re
from pathlib import Path

from ..config import settings
from . import cases, knowledge, requirement_points as rp_svc

ALLOWED_PREFIXES = ("requirements/", "requirement-points/", "functional-cases/", "knowledge/")


def asset_suggest(repo: Path, q: str = "", limit: int = 20) -> list[dict]:
    """对话输入联想：requirements / functional-cases / knowledge 文件搜索。"""
    q = (q or "").strip().lower()
    items = []
    for r in knowledge.list_requirements(repo):
        items.append({"type": "requirement", "file_path": r["file"],
                      "title": r["title"], "date": r["date"]})
    for fc in cases.scan_functional_cases(repo):
        items.append({"type": "functional_case",
                      "file_path": f"functional-cases/{fc['file']}",
                      "title": f"{fc['id']} {fc['title']}", "id": fc["id"]})
    for rp in rp_svc.scan_requirement_points(repo):
        if rp.get("status") == "deprecated":
            continue
        items.append({"type": "requirement_point", "file_path": rp["file"],
                      "title": f"{rp['id']} {rp['title']}", "id": rp["id"]})
    for kb in knowledge.scan_knowledge(repo):
        if kb.get("status") == "deprecated":
            continue
        items.append({"type": "knowledge", "file_path": kb["file"],
                      "title": f"{kb['id']} {kb['title']}", "id": kb["id"]})
    if q:
        items = [i for i in items
                 if q in i["file_path"].lower() or q in i["title"].lower()]
    return items[:limit]


def read_asset(repo: Path, file_path: str) -> str | None:
    """读引用文件全文；只允许资产仓库内 requirements/functional-cases/knowledge。"""
    rel = (file_path or "").strip().lstrip("@")
    if not rel.startswith(ALLOWED_PREFIXES) or ".." in rel:
        return None
    f = (repo / rel).resolve()
    if repo.resolve() not in f.parents or not f.is_file():
        return None
    return f.read_text(encoding="utf-8", errors="ignore")


def parse_at_mentions(text: str) -> list[str]:
    """从消息文本里解析显式引用路径。"""
    return re.findall(r"@((?:requirements|requirement-points|functional-cases|knowledge)/[\w\-./]+\.md)", text or "")


def assemble(repo: Path, requirement_text: str, referenced_files: list[str] | None = None,
             requirement_file: str = "", budget: int | None = None) -> dict:
    """按优先级组装上下文。返回 text/sections/truncated/references/命中清单。"""
    budget = budget or settings.context_budget_chars
    referenced_files = list(dict.fromkeys(referenced_files or []))
    terms = knowledge.extract_terms(requirement_text)
    query = " ".join(terms) if terms else requirement_text[:20]
    kb_hits = knowledge.search_knowledge(repo, query, limit=8)
    req_hits = knowledge.search_requirements(repo, query, limit=8,
                                             exclude_file=requirement_file)

    sections = []  # (kind, source, text) 按优先级从高到低
    if requirement_text:
        sections.append(("requirement", requirement_file or "本轮需求", requirement_text))
    for rel in referenced_files:
        text = read_asset(repo, rel)
        if text is not None:
            sections.append(("referenced", rel, text))
    for h in kb_hits:
        sections.append(("knowledge", h["file"],
                         f"[{h['kb_id']} {h['title']}] {h['paragraph']}（出处 {h['file']}）"))
    for h in req_hits:
        sections.append(("history", h["file"],
                         f"[{h['title']} {h['date']}] {h['paragraph']}（出处 {h['file']}）"))

    # 超限截断：按优先级保留，低优先级先被截；本轮需求不截
    total = sum(len(t) for _, _, t in sections)
    truncated, kept = [], []
    if total <= budget:
        kept = sections
    else:
        remaining = budget
        for kind, source, text in sections:
            if kind == "requirement":
                kept.append((kind, source, text))
                remaining -= len(text)
            elif remaining <= 0:
                truncated.append(f"{kind} {source}（{len(text)} 字，超预算已截断）")
            elif len(text) <= remaining:
                kept.append((kind, source, text))
                remaining -= len(text)
            else:
                kept.append((kind, source, text[:remaining] + "\n…（截断）"))
                truncated.append(f"{kind} {source}（{len(text)} 字截为 {remaining} 字）")
                remaining = 0
    text = "\n\n".join(f"【{kind} · {source}】\n{t}" for kind, source, t in kept)
    references = list(dict.fromkeys(
        ([requirement_file] if requirement_file else []) + referenced_files +
        [h["file"] for h in kb_hits] + [h["file"] for h in req_hits]))
    return {"text": text, "budget": budget, "total_chars": total,
            "sections": [{"kind": k, "source": s, "chars": len(t)} for k, s, t in kept],
            "truncated": truncated, "references": references,
            "referenced_files": referenced_files,
            "knowledge_hits": kb_hits, "requirement_hits": req_hits,
            "terms": terms}
