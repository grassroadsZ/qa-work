from __future__ import annotations
"""功能用例（Markdown+frontmatter）与接口用例（YAML）解析、渲染、覆盖率。"""
import hashlib
import re
import threading
from pathlib import Path

import yaml

# CSafeLoader（libyaml）比纯 Python SafeLoader 快约 7 倍，安全语义相同；
# 冷启动/文件变更后重解析时差距明显。无 libyaml 的环境退回 SafeLoader。
_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def yaml_load(text: str):
    return yaml.load(text, Loader=_YAML_LOADER)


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
    data = yaml_load(fm) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: frontmatter 不是对象")
    data["file"] = path.name
    for vp in data.get("verification_points") or []:
        vp["point_hash"] = point_hash(vp.get("expect", ""))
    return data


def render_functional_case(data: dict) -> str:
    fm = {k: v for k, v in data.items() if k != "file"}
    for vp in fm.get("verification_points") or []:
        vp.pop("point_hash", None)
    lines = ["---", yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip(), "---", "",
             f"# {data.get('id', '')} {data.get('title', '')}", "", "## 前置条件"]
    lines += [f"{i}. {p}" for i, p in enumerate(data.get("preconditions") or [], 1)]
    lines += ["", "## 操作步骤"]
    lines += [f"{i}. {s}" for i, s in enumerate(data.get("steps") or [], 1)]
    lines += ["", "## 验证点"]
    lines += [f"- **{vp.get('id', '')}**" + (f"（{vp['requirement_point']}）" if vp.get("requirement_point") else "")
              + f"：{vp.get('expect', '')}" for vp in data.get("verification_points") or []]
    if data.get("requirement_points"):
        lines += ["", "## 所属需求点", "、".join(data["requirement_points"])]
    return "\n".join(lines) + "\n"


def parse_api_case(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    data = yaml_load(text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: 用例 YAML 顶层不是对象")
    data["file"] = path.name
    data["raw_yaml"] = text
    return data


# ---------- 资产文件解析缓存 ----------
# 每请求对目录内文件做 stat 指纹校验（300 文件约 1ms），只重解析
# mtime/size 变了的文件：外部编辑、草案采纳落盘、同步写文件后下一次
# 请求必然拿到新数据；新增/删除文件由 glob 结果变化自然反映。
# 缓存对象永不直接外发：返回深拷贝（调用方会 pop raw_yaml、加
# coverage_status 等 enrich 字段，直接共享会污染缓存）。
# 并发：锁只护缓存字典读写，解析在锁外；竞态下至多多解析一次，
# 因为复用前必比对当前指纹，旧条目覆盖新条目也只会触发重解析，
# 不会把过期数据发出去。

_scan_cache: dict[tuple[str, str], dict[str, tuple[int, int, dict]]] = {}
_scan_lock = threading.Lock()
_SCAN_CACHE_MAX_DIRS = 64  # 项目数远小于此；超了整清防无界增长


def _plain_copy(obj):
    """YAML 解析结果只有 dict/list/不可变标量（str/int/date 等），
    递归拷贝容器即可，比 copy.deepcopy 快约 3 倍。"""
    if isinstance(obj, dict):
        return {k: _plain_copy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_plain_copy(v) for v in obj]
    return obj


def scan_cached(directory: Path, pattern: str, parse) -> list[dict]:
    """扫描 directory/pattern 并逐文件缓存解析结果，返回深拷贝列表。"""
    if not directory.exists():
        return []
    try:
        files = [(p, p.stat()) for p in sorted(directory.glob(pattern))]
    except OSError:  # glob 与 stat 之间文件被删：退回无缓存直读，与原行为一致
        return [parse(p) for p in sorted(directory.glob(pattern))]
    key = (str(directory.resolve()), pattern)
    with _scan_lock:
        entries = dict(_scan_cache.get(key) or {})
    out: list[dict] = []
    fresh: dict[str, tuple[int, int, dict]] = {}
    for path, st in files:
        hit = entries.get(path.name)
        if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
            out.append(hit[2])
        else:
            try:
                parsed = parse(path)
            except Exception as e:  # 单个坏文件不拖垮全项目：占位条目带文件名+原因
                parsed = {"id": path.stem, "title": f"（文件解析失败）{path.name}",
                          "file": path.name, "status": "broken",
                          "parse_error": f"{path.name}: {type(e).__name__} {e}",
                          "verification_points": [], "steps": [], "covers": []}
            fresh[path.name] = (st.st_mtime_ns, st.st_size, parsed)
            out.append(parsed)
    with _scan_lock:
        if len(_scan_cache) >= _SCAN_CACHE_MAX_DIRS and key not in _scan_cache:
            _scan_cache.clear()
        current = _scan_cache.setdefault(key, {})
        current.update(fresh)
        alive = {p.name for p, _ in files}
        for name in [n for n in current if n not in alive]:
            del current[name]  # 已删除文件的条目清掉，防同名文件重建误命中旧指纹
    return _plain_copy(out)


def scan_functional_cases(asset_repo: Path) -> list[dict]:
    return scan_cached(asset_repo / "functional-cases", "FC-*.md", parse_functional_case)


def scan_api_cases(asset_repo: Path) -> list[dict]:
    return scan_cached(asset_repo / "api-cases", "AC-*.yaml", parse_api_case)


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
