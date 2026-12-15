from __future__ import annotations
"""接口用例 include 依赖图（M5，§4.3/§16）。

依赖关系只从 Git 里的 api-cases/*.yaml 扫描，不落库：
- direct_includes：一条用例直接 include 的子用例
- dependents：子用例变更时受影响的父用例（传递闭包，供 impacts 传导）
- child_constant_names / child_extract_names：G9 校验 params 覆盖与 extract 映射
"""
from pathlib import Path

from . import cases

PARAM_CONTAINERS = ("body", "params", "query", "path_params", "headers")


def all_steps(case: dict):
    return [(phase, s) for phase in ("setup", "steps", "teardown")
            for s in case.get(phase) or [] if isinstance(s, dict)]


def direct_includes(case: dict) -> list[dict]:
    """[{section, step_name, child_id, step}]，按出现顺序。"""
    return [{"section": phase, "step_name": s.get("name", ""), "child_id": s["include"],
             "step": s}
            for phase, s in all_steps(case) if s.get("include")]


def case_map(repo: Path) -> dict[str, dict]:
    return {c["id"]: c for c in cases.scan_api_cases(repo) if c.get("id")}


def dependency_graph(repo: Path, extra: dict | None = None) -> dict[str, list[str]]:
    """id -> 直接 include 的子用例 id 列表。extra 为未落盘草案，覆盖同 id 正式文件。"""
    graph = {cid: [d["child_id"] for d in direct_includes(c)]
             for cid, c in case_map(repo).items()}
    if extra and extra.get("id"):
        graph[extra["id"]] = [d["child_id"] for d in direct_includes(extra)]
    return graph


def dependents(repo: Path, child_id: str) -> list[str]:
    """所有（直接+传递）include 了 child_id 的用例 id，不含 child_id 本身。"""
    graph = dependency_graph(repo)
    reverse: dict[str, list[str]] = {}
    for parent, children in graph.items():
        for child in children:
            reverse.setdefault(child, []).append(parent)
    seen, queue = [], list(reverse.get(child_id, []))
    while queue:
        cur = queue.pop(0)
        if cur == child_id or cur in seen:
            continue
        seen.append(cur)
        queue += reverse.get(cur, [])
    return sorted(seen)


def _walk_specs(node, prefix=""):
    if isinstance(node, dict):
        if "source" in node:
            yield prefix, node
            return
        for k, v in node.items():
            yield from _walk_specs(v, f"{prefix}.{k}" if prefix else str(k))


def declared_params(case: dict) -> dict:
    """子用例顶层 params/variables/defaults 声明的默认参数。"""
    out = {}
    for key in ("params", "variables", "defaults"):
        if isinstance(case.get(key), dict):
            out.update(case[key])
    return out


def child_constant_names(case: dict) -> set[str]:
    """可被 include params 覆盖的名字：顶层声明 + 各步骤 constant 参数的字段名。"""
    names = set(declared_params(case))
    for _phase, step in all_steps(case):
        if step.get("include"):
            for name, spec in (step.get("params") or {}).items():
                if isinstance(spec, dict) and spec.get("source") == "constant":
                    names.add(name)
            continue
        for container in PARAM_CONTAINERS:
            for path, spec in _walk_specs(step.get(container) or {}):
                if spec.get("source") == "constant" and path:
                    names.add(path.rsplit(".", 1)[-1])
    return names


def child_extract_names(case: dict) -> set[str]:
    """子用例可被映射出去的变量名：setup/steps 步骤 extract 键（teardown 延迟执行，不可映射）。"""
    names = set()
    for phase, step in all_steps(case):
        if phase != "teardown":
            names.update((step.get("extract") or {}).keys())
    return names


def child_extract_by_step(case: dict) -> dict[str, set[str]]:
    return {s.get("name", ""): set((s.get("extract") or {}).keys())
            for phase, s in all_steps(case) if phase != "teardown"}


def include_chain_errors(repo: Path, payload: dict) -> list[str]:
    """G9 链路检查：从草案出发的 include 深度 ≤3 且无环。返回错误文案列表。"""
    graph = dependency_graph(repo, extra=payload)
    errors = []

    def walk(cid: str, path: list[str], depth: int):
        for child in graph.get(cid, []):
            if child in path:
                errors.append("include 循环引用: " + " -> ".join(path + [child]))
                continue
            if depth + 1 > 3:
                errors.append(f"include 深度超过 3 层: {' -> '.join(path + [child])}"
                              "（流程拆得太碎，提示合并）")
                continue
            walk(child, path + [child], depth + 1)

    if payload.get("id"):
        walk(payload["id"], [payload["id"]], 0)
    return sorted(set(errors))
