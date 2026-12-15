from __future__ import annotations
"""功能用例（Markdown+frontmatter）与接口用例（YAML）解析、渲染、覆盖率。"""
import hashlib
import re
from pathlib import Path

import yaml


def point_hash(expect: str) -> str:
    s = re.sub(r"\s+", " ", (expect or "").strip())
    for a, b in [("，", ","), ("：", ":"), ("；", ";"), ("。", ".")]:
        s = s.replace(a, b)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:8]


def parse_functional_case(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path.name}: 缺少 frontmatter")
    _, fm, _body = text.split("---", 2)
    data = yaml.safe_load(fm) or {}
    data["file"] = path.name
    for vp in data.get("verification_points") or []:
        vp["point_hash"] = point_hash(vp.get("expect", ""))
    return data


def render_functional_case(data: dict) -> str:
    fm = {k: v for k, v in data.items() if k != "file"}
    for vp in fm.get("verification_points") or []:
        vp.pop("point_hash", None)
    lines = ["---", yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip(), "---", "",
             f"# {data['id']} {data['title']}", "", "## 前置条件"]
    lines += [f"{i}. {p}" for i, p in enumerate(data.get("preconditions") or [], 1)]
    lines += ["", "## 操作步骤"]
    lines += [f"{i}. {s}" for i, s in enumerate(data.get("steps") or [], 1)]
    lines += ["", "## 验证点"]
    lines += [f"- **{vp['id']}**" + (f"（{vp['requirement_point']}）" if vp.get("requirement_point") else "")
              + f"：{vp['expect']}" for vp in data.get("verification_points") or []]
    if data.get("requirement_points"):
        lines += ["", "## 所属需求点", "、".join(data["requirement_points"])]
    return "\n".join(lines) + "\n"


def parse_api_case(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data["file"] = path.name
    data["raw_yaml"] = path.read_text(encoding="utf-8")
    return data


def scan_functional_cases(asset_repo: Path) -> list[dict]:
    d = asset_repo / "functional-cases"
    return [parse_functional_case(p) for p in sorted(d.glob("FC-*.md"))] if d.exists() else []


def scan_api_cases(asset_repo: Path) -> list[dict]:
    d = asset_repo / "api-cases"
    return [parse_api_case(p) for p in sorted(d.glob("AC-*.yaml"))] if d.exists() else []


def compute_coverage(fcs: list[dict], acs: list[dict]) -> dict:
    """覆盖状态实时计算：synced / stale / uncovered。impacts 表只存事件，不参与判定。"""
    covers_by_point: dict[str, list[dict]] = {}
    for ac in acs:
        if ac.get("status") == "deprecated":
            continue
        for c in ac.get("covers") or []:
            covers_by_point.setdefault(c["point"], []).append({**c, "api_case_id": ac["id"]})
    points, summary = [], {"synced": 0, "stale": 0, "uncovered": 0}
    for fc in fcs:
        if fc.get("status") == "deprecated":
            continue
        for vp in fc.get("verification_points") or []:
            covers = covers_by_point.get(vp["id"], [])
            if not covers:
                status = "uncovered"
            elif any(c.get("point_hash") == vp["point_hash"] and c.get("fc_version") == fc.get("version")
                     for c in covers):
                status = "synced"
            else:
                status = "stale"
            summary[status] += 1
            points.append({"point": vp["id"], "fc_id": fc["id"], "expect": vp.get("expect", ""),
                           "status": status, "covered_by": [c["api_case_id"] for c in covers]})
    return {"summary": summary, "points": points}
