from __future__ import annotations
"""需求点层：需求 → 需求点（RP-xxxx）→ 功能用例 → 接口用例 全链路追溯。

资产载体 requirement-points/RP-0001.md（frontmatter + 正文），Git 为唯一事实源；
覆盖状态实时计算：关联功能用例存在=已覆盖，无=未覆盖，有 pending impact=需复查。
"""
import re
from pathlib import Path

import yaml

from . import cases

DIR = "requirement-points"


def parse_requirement_point(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path.name}: 缺少 frontmatter")
    _, fm, body = text.split("---", 2)
    data = cases.yaml_load(fm) or {}
    data["file"] = f"{DIR}/{path.name}"
    data.setdefault("status", "active")
    data.setdefault("knowledge", [])
    data.setdefault("version", 1)
    # 正文小节回读（规则/边界/澄清），frontmatter 同名字段优先
    sections, current = {}, None
    for line in body.splitlines():
        m = re.match(r"##\s+(.+)", line)
        if m:
            current = m.group(1).strip()
            sections[current] = []
        elif current:
            sections[current].append(line)
    for key, title in (("rule", "业务规则"), ("boundary", "边界/异常"),
                       ("clarifications", "澄清结论")):
        if not data.get(key) and sections.get(title):
            data[key] = "\n".join(sections[title]).strip()
    data.setdefault("rule", "")
    data.setdefault("boundary", "")
    data.setdefault("clarifications", "")
    data.setdefault("source_excerpt", "")
    data.setdefault("requirement", "")
    return data


def render_requirement_point(data: dict) -> str:
    fm = {k: data.get(k) for k in
          ("id", "title", "requirement", "status", "version", "knowledge", "source_excerpt")}
    lines = ["---", yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip(), "---", "",
             f"# {data['id']} {data['title']}", "", "## 业务规则", data.get("rule") or "",
             "", "## 边界/异常", data.get("boundary") or ""]
    if data.get("clarifications"):
        lines += ["", "## 澄清结论", data["clarifications"]]
    return "\n".join(lines) + "\n"


def scan_requirement_points(repo: Path) -> list[dict]:
    # 与 FC/AC 共用逐文件指纹缓存（功能用例列表每请求都要扫需求点标题）
    return cases.scan_cached(repo / DIR, "RP-*.md", parse_requirement_point)


def get_requirement_point(repo: Path, rp_id: str) -> dict | None:
    return next((r for r in scan_requirement_points(repo) if r["id"] == rp_id), None)


def next_id(repo: Path, reserved: set[str] | None = None) -> str:
    nums = [int(m.group(1)) for r in scan_requirement_points(repo)
            if (m := re.match(r"RP-(\d+)", r["id"] or ""))]
    for rid in reserved or set():
        if m := re.match(r"RP-(\d+)", rid or ""):
            nums.append(int(m.group(1)))
    return f"RP-{(max(nums) + 1) if nums else 1:04d}"


def write_point(repo: Path, data: dict) -> str:
    """写 RP 文件（调用方持 repo_lock 并 commit）。返回相对路径。"""
    (repo / DIR).mkdir(parents=True, exist_ok=True)
    rel = f"{DIR}/{data['id']}.md"
    (repo / rel).write_text(render_requirement_point(data), encoding="utf-8")
    return rel


def linked_fcs(rp_id: str, fcs: list[dict]) -> list[dict]:
    """关联功能用例：frontmatter requirement_points 或验证点 requirement_point 命中。"""
    out = []
    for fc in fcs:
        if fc.get("status") == "deprecated":
            continue
        if rp_id in (fc.get("requirement_points") or []) or \
                any(vp.get("requirement_point") == rp_id
                    for vp in fc.get("verification_points") or []):
            out.append(fc)
    return out


def requirement_title(repo: Path, requirement: str) -> str:
    """来源需求显示名：读需求文件首行标题，前端不再展示文件路径。"""
    if not requirement:
        return ""
    f = repo / requirement
    if f.is_file():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip():
                return line.lstrip("# ").strip()
    # 文件不在了：文件名去掉日期前缀与扩展名兜底
    name = Path(requirement).stem
    return re.sub(r"^\d{4}-\d{2}-\d{2}-", "", name)


def trace(repo: Path, pending_review_fc_ids: set[str] | None = None) -> dict:
    """追溯视图：每点状态/覆盖状态 + 关联 FC/AC 链。存量 FC 无关联不报错、不计入。"""
    pending = pending_review_fc_ids or set()
    fcs, acs = cases.scan_functional_cases(repo), cases.scan_api_cases(repo)
    ac_by_vp: dict[str, list[str]] = {}
    for ac in acs:
        if ac.get("status") == "deprecated":
            continue
        for c in ac.get("covers") or []:
            ac_by_vp.setdefault(c["point"], []).append(ac["id"])
    points, summary = [], {"covered": 0, "uncovered": 0, "needs_review": 0, "deprecated": 0}
    req_titles: dict[str, str] = {}
    for rp in scan_requirement_points(repo):
        linked = linked_fcs(rp["id"], fcs)
        fc_rows = []
        for fc in linked:
            vp_ids = [vp["id"] for vp in fc.get("verification_points") or []]
            fc_rows.append({
                "id": fc["id"], "title": fc.get("title", ""), "version": fc.get("version", 1),
                "needs_review": fc["id"] in pending,
                "verification_points": vp_ids,
                "api_cases": sorted({ac for vp in vp_ids for ac in ac_by_vp.get(vp, [])})})
        if rp.get("status") == "deprecated":
            status = "deprecated"
        elif any(r["needs_review"] for r in fc_rows):
            status = "needs_review"
        elif fc_rows:
            status = "covered"
        else:
            status = "uncovered"
        summary[status] += 1
        req = rp.get("requirement") or ""
        if req not in req_titles:
            req_titles[req] = requirement_title(repo, req)
        points.append({**rp, "requirement_title": req_titles[req],
                       "coverage_status": status,
                       "functional_cases": fc_rows,
                       "functional_case_count": len(fc_rows),
                       "api_cases": sorted({ac for r in fc_rows for ac in r["api_cases"]})})
    return {"summary": summary, "points": points}
