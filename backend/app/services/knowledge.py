from __future__ import annotations
"""知识库（M6，方案 §12 知识库数据来源）：KB 文件解析/渲染、带出处检索、冲突检测、六来源蒸馏。

KB 文件：knowledge/KB-0001.md，frontmatter（id/title/source_type/source_ref/
effective_date/status/supersedes）+ 正文。status: active/conflict/deprecated；
search_knowledge 只返回 active 并带出处；正文 CONFLICT: 行聚合展示。
六种来源全部走草案→人工采纳→落 Git，AI 不直接写：
requirement_distill / conflict_ruling / chat_note / contract_extract /
failure_lesson / manual。
"""
import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

SOURCE_TYPES = ("requirement_distill", "conflict_ruling", "chat_note",
                "contract_extract", "failure_lesson", "manual")
SOURCE_LABELS = {"requirement_distill": "需求蒸馏", "conflict_ruling": "冲突裁决",
                 "chat_note": "对话沉淀", "contract_extract": "接口库提取",
                 "failure_lesson": "失败教训", "manual": "人工编写"}
STATUSES = ("active", "conflict", "deprecated")

# 领域词表：检索/冲突检测的主题词（命中即作为关键词参与打分）
DOMAIN_TERMS = ["资金不足", "余额不足", "部分冻结", "冻结资金", "冻结金额", "可用余额",
                "限价", "市价", "委托", "撤单", "下单", "买入", "卖出", "已报", "已撤",
                "已成", "部成", "废单", "状态", "码值", "买卖方向", "股东代码", "客户号",
                "交易时段", "涨跌停", "最小数量", "手续费", "保证金", "风控", "拒绝",
                "延迟", "重试", "轮询", "登录", "token", "渠道", "证券代码",
                "金额", "上限", "价格", "数量", "比例"]


# ---------- KB 文件解析 / 渲染 / 扫描 ----------
def parse_kb(path: Path, repo: Path | None = None) -> dict:
    text = path.read_text(encoding="utf-8", errors="ignore")
    data, body = {}, text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            data = yaml.safe_load(parts[1]) or {}
            if not isinstance(data, dict):
                data = {}
            body = parts[2].strip()
    rel = str(path.relative_to(repo)) if repo else f"knowledge/{path.name}"
    data.setdefault("id", path.stem)
    data.setdefault("title", _first_heading(body) or path.stem)
    data.setdefault("source_type", "manual")
    data.setdefault("source_ref", rel)
    data.setdefault("effective_date", "")
    data.setdefault("status", "active")
    sup = data.get("supersedes") or []
    data["supersedes"] = sup if isinstance(sup, list) else [sup]
    data["file"] = rel
    data["content"] = body
    data["conflict_lines"] = [ln.strip() for ln in body.splitlines()
                              if ln.strip().startswith("CONFLICT")]
    return data


def render_kb(data: dict) -> str:
    fm = {k: data.get(k) for k in
          ("id", "title", "source_type", "source_ref", "effective_date", "status", "supersedes")}
    fm["supersedes"] = fm["supersedes"] or []
    body = str(data.get("content") or data.get("body") or "").strip()
    if not body.startswith("#"):
        body = f"# {data['id']} {data.get('title', '')}\n\n{body}"
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip() + \
        "\n---\n\n" + body + "\n"


def scan_knowledge(repo: Path) -> list[dict]:
    base = repo / "knowledge"
    if not base.exists():
        return []
    out = []
    for f in sorted(base.glob("*.md")):  # knowledge/raw/ 是待蒸馏原文，不算正式条目
        try:
            out.append(parse_kb(f, repo))
        except Exception:
            continue
    return out


def get_kb(repo: Path, kb_id: str) -> dict | None:
    return next((k for k in scan_knowledge(repo) if k["id"] == kb_id), None)


def _first_heading(text: str) -> str:
    for ln in text.splitlines():
        if ln.strip().startswith("#"):
            return ln.strip().lstrip("# ").strip()
    return ""


# ---------- 关键词与段落检索（search_knowledge / search_requirements 真实现） ----------
def extract_terms(text: str, limit: int = 12) -> list[str]:
    """从问题/需求里抽检索词：领域词优先，其次英文词与中文短语切分。"""
    text = text or ""
    terms = [t for t in DOMAIN_TERMS if t in text]
    terms += re.findall(r"[A-Za-z][A-Za-z0-9_]{2,}", text)
    if not terms:
        terms = [t for t in re.split(r"[\s，。；：、,.!?？/]+", text) if 2 <= len(t) <= 8]
    seen, out = set(), []
    for t in terms:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:limit]


def _query_terms(keyword: str) -> list[str]:
    kw = (keyword or "").strip()
    if not kw:
        return []
    parts = [p for p in re.split(r"[\s,，、;；]+", kw) if p]
    if len(parts) > 1:
        return parts
    if len(kw) <= 8:
        return [kw]
    return extract_terms(kw) or [kw]


def _paragraphs(text: str) -> list[str]:
    paras = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block or block.startswith("---"):
            continue
        # 长段落再按行拆，避免整段命中太粗
        if len(block) > 300:
            paras += [ln.strip() for ln in block.splitlines() if ln.strip()]
        else:
            paras.append(block.replace("\n", " "))
    return paras


def _search_paragraphs(text: str, terms: list[str], limit: int = 5) -> list[dict]:
    scored = []
    for para in _paragraphs(text):
        # 以 # 开头的短段落多是「标题+正文」挤在一个段落里（短文档整篇 <40 字），
        # 不能整段跳过：去掉标题标记后照常检索，标题本身命中也算命中
        if para.startswith("#"):
            para = para.lstrip("#").strip()
            if not para:
                continue
        hits = [t for t in terms if t.lower() in para.lower()]
        if hits:
            scored.append({"paragraph": para[:400], "matched_terms": hits,
                           "score": sum(para.lower().count(t.lower()) for t in hits)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:limit]


def search_knowledge(repo: Path, keyword: str, limit: int = 10) -> list[dict]:
    """只返回 active 条目，带出处文件/来源/生效日期。"""
    terms = _query_terms(keyword)
    if not terms:
        return []
    out = []
    for kb in scan_knowledge(repo):
        if kb.get("status") != "active":
            continue
        for hit in _search_paragraphs(kb["content"], terms, limit=3):
            out.append({"kb_id": kb["id"], "title": kb["title"], "file": kb["file"],
                        "source_type": kb["source_type"], "source_ref": kb["source_ref"],
                        "effective_date": str(kb.get("effective_date") or ""),
                        "paragraph": hit["paragraph"], "line": hit["paragraph"],
                        "matched_terms": hit["matched_terms"], "score": hit["score"]})
    out.sort(key=lambda x: -x["score"])
    return out[:limit]


def _req_date(path: Path, text: str) -> str:
    m = re.match(r"(\d{4}-\d{2}-\d{2})", path.name)
    if m:
        return m.group(1)
    m = re.search(r"(20\d{2}-\d{2}-\d{2})", text[:500])
    return m.group(1) if m else date.fromtimestamp(path.stat().st_mtime).isoformat()


def list_requirements(repo: Path) -> list[dict]:
    base = repo / "requirements"
    out = []
    if base.exists():
        for f in sorted(base.glob("*.md")):
            text = f.read_text(encoding="utf-8", errors="ignore")
            out.append({"file": f"requirements/{f.name}", "file_path": f"requirements/{f.name}",
                        "title": _first_heading(text) or f.stem,
                        "date": _req_date(f, text)})
    return out


def search_requirements(repo: Path, keyword: str, limit: int = 10,
                        exclude_file: str = "") -> list[dict]:
    """历史需求检索：关键词命中段落 + 出处文件 + 日期。"""
    terms = _query_terms(keyword)
    if not terms:
        return []
    base = repo / "requirements"
    out = []
    if base.exists():
        for f in sorted(base.glob("*.md")):
            rel = f"requirements/{f.name}"
            if rel == exclude_file:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            for hit in _search_paragraphs(text, terms, limit=3):
                out.append({"file": rel, "title": _first_heading(text) or f.stem,
                            "date": _req_date(f, text), "paragraph": hit["paragraph"],
                            "line": hit["paragraph"], "matched_terms": hit["matched_terms"],
                            "score": hit["score"]})
    out.sort(key=lambda x: (-x["score"], x["date"]))
    return out[:limit]


# ---------- 冲突检测：新口径 vs 知识/历史口径 ----------
_NEG = ["拒绝", "不允许", "禁止", "不支持", "不做", "不冻结", "未冻结", "不得", "不能", "不予"]
_POS = ["允许", "支持", "可以", "部分冻结", "先冻结", "冻结后", "正常下单", "照常"]
_STATUS_WORDS = ["已报", "已撤", "已成", "部成", "废单", "已拒绝"]


def _sentences(text: str) -> list[str]:
    # CONFLICT 标注行整行剔除，避免切句后后半句被当独立规则重复检出冲突
    text = "\n".join(ln for ln in (text or "").splitlines()
                     if not ln.strip().startswith("CONFLICT"))
    parts = re.split(r"[。；;\n]", text)
    return [p.strip(" -#*0123456789.、") for p in parts if len(p.strip()) >= 6]


def _polarity(s: str) -> str:
    neg = any(w in s for w in _NEG)
    # 「不允许/不支持」里的允许/支持不算正极性，先剔除否定短语再判
    s_pos = s
    for w in _NEG:
        s_pos = s_pos.replace(w, "")
    pos = any(w in s_pos for w in _POS
              if not (w == "部分冻结" and ("不" in s_pos.split("部分冻结")[0][-3:])))
    if neg and not pos:
        return "neg"
    if pos and not neg:
        return "pos"
    return ""


def _shared_terms(a: str, b: str) -> list[str]:
    return [t for t in DOMAIN_TERMS if t in a and t in b]


# 条件对立词：两句前提条件相反时极性相反是正常分工，不是冲突
# （如「资金不足时拒绝下单」vs「资金充足时允许下单」）
_CONDITION_PAIRS = [("不足", "充足"), ("成功", "失败"), ("交易时间内", "非交易时间"),
                    ("交易时段内", "非交易时段"), ("已成交", "未成交"),
                    ("涨停", "跌停"), ("买入", "卖出"), ("限价", "市价"),
                    ("正常", "异常"), ("冻结后", "冻结前"), ("撤单成功", "撤单失败")]


def _conditions_differ(a: str, b: str) -> bool:
    return any((x in a and y in b) or (y in a and x in b) for x, y in _CONDITION_PAIRS)


def _conflict_reason(new_s: str, old_s: str) -> str:
    shared = _shared_terms(new_s, old_s)
    if len(shared) < 2:
        return ""
    # 同主题新旧需求误报治理：前提条件对立 → 分工不同，不判冲突；
    # 近重复句（一方包含另一方主体）→ 同一口径复述，不判冲突
    if _conditions_differ(new_s, old_s):
        return ""
    na = re.sub(r"[^\w]", "", new_s)
    nb = re.sub(r"[^\w]", "", old_s)
    if na and nb and (na in nb or nb in na):
        return ""
    pn, po = _polarity(new_s), _polarity(old_s)
    if pn and po and pn != po:
        return f"口径相反（{'、'.join(shared[:4])}）：一方允许/支持，另一方拒绝/禁止"
    # 同主题不同数值（金额/比例/时长）
    nums = lambda s: set(re.findall(r"\d+(?:\.\d+)?\s*(?:万元|元|%|天|秒|分钟|倍|股|手)", s))
    nn, no = nums(new_s), nums(old_s)
    if nn and no and nn != no and len(shared) >= 2:
        return f"数值口径不同（{'、'.join(shared[:4])}）：{sorted(nn)} vs {sorted(no)}"
    sn = [w for w in _STATUS_WORDS if w in new_s]
    so = [w for w in _STATUS_WORDS if w in old_s]
    if sn and so and not set(sn) & set(so) and len(shared) >= 3:
        return f"状态口径不同（{'、'.join(shared[:4])}）：{sn} vs {so}"
    return ""


def detect_conflicts(repo: Path, new_text: str, new_source: str) -> list[dict]:
    """新需求文本 vs active 知识 + 历史需求，返回冲突待确认项（双方口径+出处）。

    规则检测（mock/无网关也可用）：同主题词≥2 且极性相反/数值不同/状态词不同。
    AI 不许自行选边，冲突列待确认，用户裁决后生成 conflict_ruling 知识草案。
    """
    new_sentences = _sentences(new_text)
    existing = []
    for kb in scan_knowledge(repo):
        if kb.get("status") == "active":
            existing.append((kb["content"], kb["file"], kb["id"]))
    for req in list_requirements(repo):
        if req["file"] == new_source:
            continue
        text = (repo / req["file"]).read_text(encoding="utf-8", errors="ignore")
        existing.append((text, f"{req['file']}（{req['date']}）", None))
    conflicts, seen = [], set()
    for old_text, old_source, kb_id in existing:
        for old_s in _sentences(old_text):
            if old_s.startswith("CONFLICT"):
                continue
            for new_s in new_sentences:
                reason = _conflict_reason(new_s, old_s)
                if not reason:
                    continue
                key = (new_s[:60], old_s[:60])
                if key in seen:
                    continue
                seen.add(key)
                shared = _shared_terms(new_s, old_s)
                conflicts.append({
                    "topic": "、".join(shared[:3]) or "业务规则",
                    "new_claim": new_s, "new_source": new_source,
                    "existing_claim": old_s, "existing_source": old_source,
                    "existing_kb_id": kb_id, "reason": reason})
    return conflicts[:10]


def conflict_lines(repo: Path, rows: list[dict] | None = None) -> list[dict]:
    """聚合所有 KB 正文里的 CONFLICT: 标注，供前端冲突清单展示。
    rows 已扫描时传入，避免列表接口把知识库文件再扫一遍。"""
    out = []
    for kb in (rows if rows is not None else scan_knowledge(repo)):
        for ln in kb["conflict_lines"]:
            out.append({"kb_id": kb["id"], "title": kb["title"], "file": kb["file"],
                        "status": kb["status"], "line": ln})
    return out


# ---------- 六来源蒸馏（生成知识草案 payload，不落盘） ----------
def _payload(title, content, source_type, source_ref, supersedes=None):
    return {"title": title, "content": content, "source_type": source_type,
            "source_ref": source_ref, "effective_date": date.today().isoformat(),
            "status": "active", "supersedes": supersedes or []}


def distill_requirement(req_text: str, req_file: str) -> dict | None:
    """需求蒸馏：提取业务规则句（必须/拒绝/状态/冻结/码值等）成知识草案。"""
    rule_words = ["必须", "拒绝", "允许", "禁止", "状态", "冻结", "不支持", "支持",
                  "不得", "校验", "规则", "码值", "方向", "时段"]
    rules = [s for s in _sentences(req_text)
             if any(w in s for w in rule_words) and not s.startswith("CONFLICT")]
    if not rules:
        rules = _sentences(req_text)[:3]
    if not rules:
        return None
    title = _first_heading(req_text) or Path(req_file).stem
    content = (f"## 业务规则（蒸馏自 {req_file}）\n\n" +
               "\n".join(f"- {r}。" for r in rules[:12]) +
               f"\n\n出处：{req_file}，蒸馏日期 {date.today().isoformat()}。")
    return _payload(f"{title}业务规则", content, "requirement_distill", req_file)


def extract_contract_knowledge(ops: list[dict], service: str = "") -> dict | None:
    """接口库提取：字段说明里的码值字典/业务规则（如 entrust_bs：1买 2卖）。"""
    lines, seen = [], set()
    code_pat = re.compile(r"(\d+\s*[:=]?\s*[\u4e00-\u9fa5]{1,6})")
    for op in ops:
        if service and op.get("service") != service:
            continue
        for loc in ("body_fields", "query", "path_params", "headers", "response_fields"):
            for f in op.get(loc) or []:
                desc = str(f.get("description") or "").strip()
                if not desc or desc == "ok":
                    continue
                has_code = bool(re.search(r"\d+\s*[\u4e00-\u9fa5]|\d+\s*[:=]", desc))
                if not (has_code or len(desc) >= 12):
                    continue
                key = (f["path"].rsplit(".", 1)[-1], desc)
                if key in seen:
                    continue
                seen.add(key)
                lines.append(f"- `{key[0]}`（{op['api_key']}）：{desc}")
    if not lines:
        return None
    digest = hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()[:8]
    svc = service or "全部服务"
    content = (f"## 码值与字段规则（提取自接口库 {svc}）\n\n" + "\n".join(lines) +
               f"\n\n出处：contracts/ 接口库字段说明，提取日期 {date.today().isoformat()}。")
    return _payload(f"接口库码值字典（{svc}）", content, "contract_extract",
                    f"contracts:{svc}:{digest}")


def failure_lesson_payload(execution_id, api_case_id, analysis: dict, report: dict) -> dict:
    lines = [f"## 失败教训（执行 #{execution_id} {api_case_id}）", "",
             f"- 分流结论：{analysis.get('category_label', '')}"
             f"（置信度 {analysis.get('confidence', '')}，用户已确认）",
             f"- 原因：{analysis.get('reason', '')}"]
    for e in analysis.get("evidence") or []:
        lines.append(f"- 证据：{e}")
    for s in analysis.get("suggestions") or []:
        lines.append(f"- 处理方式：{s}")
    if report.get("failure_phase"):
        lines.append(f"- 失败阶段：{report['failure_phase']}")
    lines.append(f"\n出处：执行报告 /reports/{execution_id}，"
                 f"沉淀日期 {date.today().isoformat()}。")
    return _payload(f"失败教训：{api_case_id} {analysis.get('category_label', '')}",
                    "\n".join(lines), "failure_lesson", f"execution:{execution_id}")


def ruling_payload(conflict: dict, ruling: str) -> dict:
    """冲突裁决草案：写明裁决结论、被否决口径与双方出处，supersedes 旧条目。"""
    content = (
        f"## 裁决结论（{date.today().isoformat()}）\n\n{ruling}\n\n"
        f"## 冲突双方口径\n\n"
        f"- 新口径：{conflict['new_claim']}（出处：{conflict['new_source']}）\n"
        f"- 旧口径：{conflict['existing_claim']}（出处：{conflict['existing_source']}）\n\n"
        f"后续生成以本裁决为准；旧条目"
        f"{conflict.get('existing_kb_id') or '（历史需求）'} 已废弃保留历史。")
    sup = [conflict["existing_kb_id"]] if conflict.get("existing_kb_id") else []
    return _payload(f"裁决：{conflict.get('topic') or '业务规则'}", content,
                    "conflict_ruling", conflict.get("new_source") or "", supersedes=sup)
