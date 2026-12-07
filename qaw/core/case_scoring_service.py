"""用例打分入口（第 4 步）：只提供打分所需的数据与结果落盘，不提供 AI 打分。

一期工作台自身不内置任何模型调用，也不复用 /chat 助手做打分：
打分由外部 agent 执行，本模块只做三件事——

1. ``get_scoring_rubric``：读 ``qaw/skills/case_scoring/rubric.yaml``
   返回评分维度的机器可读结构（唯一口径，不另写一份）；
2. ``get_scoring_context``：把打分所需的同一份数据拼好（需求文档、
   本次生成用例、已有用例、覆盖关系），API 与 MCP 共用，不另写序列化；
3. ``submit_case_scores`` / ``list_score_reports``：打分结果只写需求
   文件夹下的 ``scores/``（``<时间戳>.json`` + 同名 ``.md``），不写数据库、
   不写仓库其他位置。

已有用例的关联：优先认草案 / 用例 spec notes 里的来源标记
``来源：需求 <slug> / 用例 <case_id>``，其次按标题与生成用例匹配；
关联不上的也列出并标 ``matched: false``（``match_reason: unmatched``）。
"""

from __future__ import annotations

import json
import re
import sqlite3
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from qaw.core import (
    VALIDATION_ERROR,
    QawError,
    catalog_service,
    draft_service,
    requirement_case_service,
    requirement_service,
    skill_versions,
)

_RUBRIC_PATH = Path(__file__).resolve().parent.parent / "skills" / "case_scoring" / "rubric.yaml"
_SCORES_DIRNAME = "scores"
_MARKER_RE = re.compile(r"来源：需求\s+(\S+)\s*/\s*用例\s+(\S+)")
_TIMESTAMP_FMT = "%Y%m%d-%H%M%S"


# ---------------------------------------------------------------------------
# Rubric：唯一口径在 qaw/skills/case_scoring/rubric.yaml
# ---------------------------------------------------------------------------


def get_scoring_rubric() -> dict[str, Any]:
    """返回 rubric 的机器可读结构，与 rubric.yaml 内容一致。"""
    try:
        raw = yaml.safe_load(_RUBRIC_PATH.read_text(encoding="utf-8"))
    except OSError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"评分 rubric 文件读取失败: {_RUBRIC_PATH}（{exc}）",
        ) from exc
    except yaml.YAMLError as exc:
        raise QawError(VALIDATION_ERROR, f"评分 rubric 文件解析失败: {exc}") from exc
    if not isinstance(raw, dict):
        raise QawError(VALIDATION_ERROR, "评分 rubric 必须是 YAML 对象")
    dimensions = raw.get("dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        raise QawError(VALIDATION_ERROR, "评分 rubric 缺少 dimensions 列表")
    total = 0
    for dimension in dimensions:
        if not isinstance(dimension, dict):
            raise QawError(VALIDATION_ERROR, "评分 rubric 的维度必须是对象")
        for field in ("id", "name", "max_score"):
            if field not in dimension:
                raise QawError(
                    VALIDATION_ERROR,
                    f"评分 rubric 的维度缺少字段: {field}",
                    {"dimension": dimension.get("id", "")},
                )
        max_score = dimension["max_score"]
        if isinstance(max_score, bool) or not isinstance(max_score, int) or max_score <= 0:
            raise QawError(
                VALIDATION_ERROR,
                f"评分 rubric 的维度满分必须是正整数: {dimension['id']}",
                {"dimension": dimension["id"]},
            )
        total += max_score
    total_max = raw.get("total_max")
    if total_max != total:
        raise QawError(
            VALIDATION_ERROR,
            f"评分 rubric 的 total_max（{total_max}）与各维度满分之和（{total}）不一致",
        )
    return deepcopy(raw)


def _rubric_dimensions(rubric: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item["id"]): item for item in rubric["dimensions"]}


# ---------------------------------------------------------------------------
# 打分上下文：需求文档 + 生成用例 + 已有用例 + 覆盖关系
# ---------------------------------------------------------------------------


def _generated_case_dict(case: Any) -> dict[str, Any]:
    """生成用例的统一序列化：API 与 MCP 共用同一份结构。"""
    spec = case.spec or {}
    action = spec.get("action_call") or {}
    return {
        "id": case.id,
        "slug": case.slug,
        "rule_no": case.rule_no,
        "kind": case.kind,
        "title": case.title,
        "preconditions": case.preconditions,
        "steps": list(case.steps or []),
        "linked_endpoints": list(case.linked_endpoints or []),
        "assertions": [
            {"expr": str(item.get("expr", "")), "message": str(item.get("message", ""))}
            for item in spec.get("assertions", [])
            if isinstance(item, dict)
        ],
        "action_call": {
            "capability": str(action.get("capability", "")),
            "args": dict(action.get("args") or {}),
        },
        "target_file": str(spec.get("target_file", "")),
        "function_name": str(spec.get("function_name", "")),
    }


def _match_existing(
    slug: str,
    title: str,
    notes: str,
    generated_by_id: dict[str, dict[str, Any]],
    generated_by_title: dict[str, dict[str, Any]],
) -> tuple[str | None, str | None, bool, str]:
    """关联已有用例与生成用例，返回 (case_id, rule_no, matched, match_reason)。"""
    match = _MARKER_RE.search(notes or "")
    if match and match.group(1) == slug:
        case_id = match.group(2)
        generated = generated_by_id.get(case_id)
        if generated is not None:
            return case_id, str(generated["rule_no"]), True, "source_marker"
        return case_id, None, True, "source_marker_stale"
    generated = generated_by_title.get(title or "")
    if generated is not None:
        return str(generated["id"]), str(generated["rule_no"]), True, "title"
    return None, None, False, "unmatched"


def _list_existing_cases(
    conn: sqlite3.Connection | None,
    project_id: str,
    slug: str,
    generated: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """已有用例：drafts 表 + case_items 表，关联不上的也列出并标 unmatched。"""
    if conn is None:
        return []
    generated_by_id = {item["id"]: item for item in generated}
    generated_by_title = {item["title"]: item for item in generated}
    existing: list[dict[str, Any]] = []

    try:
        drafts = draft_service.list_drafts(conn, project_id)
    except sqlite3.OperationalError:
        drafts = []
    for draft in drafts:
        if draft.draft_type != "pytest_case":
            continue
        spec = draft.spec if isinstance(draft.spec, dict) else {}
        title = str(spec.get("title", ""))
        notes = str(spec.get("notes", ""))
        case_id, rule_no, matched, reason = _match_existing(
            slug, title, notes, generated_by_id, generated_by_title
        )
        existing.append(
            {
                "source": "draft",
                "id": draft.id,
                "case_id": case_id,
                "title": title,
                "rule_no": rule_no,
                "target_file": str(spec.get("target_file", "")),
                "status": draft.status,
                "matched": matched,
                "match_reason": reason,
            }
        )

    try:
        offset = 0
        items: list[Any] = []
        while True:
            page = catalog_service.search_cases(conn, project_id, limit=200, offset=offset)
            items.extend(page.items)
            offset += len(page.items)
            if offset >= page.total or not page.items:
                break
    except sqlite3.OperationalError:
        items = []
    for item in items:
        case_id, rule_no, matched, reason = _match_existing(
            slug, item.title, item.notes, generated_by_id, generated_by_title
        )
        existing.append(
            {
                "source": "case_item",
                "id": item.id,
                "case_id": case_id,
                "title": item.title,
                "rule_no": rule_no,
                "target_file": item.file_path,
                "status": item.last_status,
                "matched": matched,
                "match_reason": reason,
            }
        )
    return existing


def get_scoring_context(
    conn: sqlite3.Connection | None,
    project_id: str,
    project_root: str | Path,
    slug: str,
) -> dict[str, Any]:
    """打分所需的同一份数据：需求文档、生成用例、已有用例、覆盖关系、rubric。"""
    doc = requirement_service.get_requirement(project_root, slug)
    cases = requirement_case_service.generate_cases(
        project_root, slug, conn=conn, project_id=project_id
    )
    generated = [_generated_case_dict(case) for case in cases]
    existing = _list_existing_cases(conn, project_id, slug, generated)
    coverage: list[dict[str, Any]] = []
    for rule in doc.rules:
        coverage.append(
            {
                "rule_no": rule.no,
                "condition": rule.condition,
                "generated_case_ids": [
                    item["id"] for item in generated if item["rule_no"] == rule.no
                ],
                "existing_case_ids": [
                    item["id"] for item in existing if item["rule_no"] == rule.no
                ],
            }
        )
    return {
        "requirement": doc.model_dump(mode="json"),
        "generated_cases": generated,
        "existing_cases": existing,
        "coverage": coverage,
        "rubric": get_scoring_rubric(),
    }


# ---------------------------------------------------------------------------
# 提交打分：只写需求文件夹下的 scores/，不写数据库
# ---------------------------------------------------------------------------


def _require_int(
    value: Any, field: str, *, minimum: int, maximum: int
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise QawError(VALIDATION_ERROR, f"{field} 必须是整数", {"field": field})
    if value < minimum or value > maximum:
        raise QawError(
            VALIDATION_ERROR,
            f"{field} 越界：须在 {minimum} 到 {maximum} 之间，实际为 {value}",
            {"field": field, "value": value},
        )
    return value


def _validate_scores_payload(
    payload: Any,
    *,
    generated_ids: list[str],
    rule_nos: list[str],
    rubric: dict[str, Any],
) -> dict[str, Any]:
    """按 rubric 校验打分 payload，返回清洗后的结构（不改原始 payload）。"""
    if not isinstance(payload, dict):
        raise QawError(VALIDATION_ERROR, "打分结果必须是 JSON 对象")
    for field in ("total_score", "dimension_scores", "case_scores", "gaps"):
        if field not in payload:
            raise QawError(VALIDATION_ERROR, f"打分结果缺少字段: {field}", {"field": field})
    total_score = _require_int(payload["total_score"], "total_score", minimum=0, maximum=100)

    dimensions = _rubric_dimensions(rubric)
    raw_dimensions = payload["dimension_scores"]
    if not isinstance(raw_dimensions, dict):
        raise QawError(VALIDATION_ERROR, "dimension_scores 必须是对象")
    unknown_dims = sorted(set(raw_dimensions) - set(dimensions))
    if unknown_dims:
        raise QawError(
            VALIDATION_ERROR,
            f"dimension_scores 含未知维度: {', '.join(unknown_dims)}",
            {"dimensions": unknown_dims},
        )
    missing_dims = sorted(set(dimensions) - set(raw_dimensions))
    if missing_dims:
        raise QawError(
            VALIDATION_ERROR,
            f"dimension_scores 缺少维度: {', '.join(missing_dims)}",
            {"dimensions": missing_dims},
        )
    dimension_scores: dict[str, int] = {}
    for dim_id, dim in dimensions.items():
        dimension_scores[dim_id] = _require_int(
            raw_dimensions[dim_id],
            f"dimension_scores.{dim_id}",
            minimum=0,
            maximum=int(dim["max_score"]),
        )
    if sum(dimension_scores.values()) != total_score:
        raise QawError(
            VALIDATION_ERROR,
            f"各维度分数之和（{sum(dimension_scores.values())}）与总体分（{total_score}）不一致",
            {"total_score": total_score, "dimension_sum": sum(dimension_scores.values())},
        )

    raw_cases = payload["case_scores"]
    if not isinstance(raw_cases, list):
        raise QawError(VALIDATION_ERROR, "case_scores 必须是列表")
    case_scores: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw_cases:
        if not isinstance(entry, dict):
            raise QawError(VALIDATION_ERROR, "case_scores 的每项必须是对象")
        for field in ("case_id", "score"):
            if field not in entry:
                raise QawError(
                    VALIDATION_ERROR, f"case_scores 的每项缺少字段: {field}", {"field": field}
                )
        case_id = str(entry["case_id"])
        if case_id not in generated_ids:
            raise QawError(
                VALIDATION_ERROR, f"case_scores 含未知用例: {case_id}", {"case_id": case_id}
            )
        if case_id in seen:
            raise QawError(
                VALIDATION_ERROR, f"case_scores 重复打分同一用例: {case_id}", {"case_id": case_id}
            )
        seen.add(case_id)
        score = _require_int(entry["score"], f"case_scores.{case_id}.score", minimum=0, maximum=100)
        deductions: list[dict[str, Any]] = []
        raw_deductions = entry.get("deductions", [])
        if not isinstance(raw_deductions, list):
            raise QawError(
                VALIDATION_ERROR,
                f"case_scores.{case_id}.deductions 必须是列表",
                {"case_id": case_id},
            )
        for deduction in raw_deductions:
            if not isinstance(deduction, dict):
                raise QawError(
                    VALIDATION_ERROR,
                    f"case_scores.{case_id}.deductions 的每项必须是对象",
                    {"case_id": case_id},
                )
            for field in ("dimension", "points", "reason"):
                if field not in deduction:
                    raise QawError(
                        VALIDATION_ERROR,
                        f"case_scores.{case_id}.deductions 缺少字段: {field}",
                        {"case_id": case_id, "field": field},
                    )
            dim_id = str(deduction["dimension"])
            if dim_id not in dimensions:
                raise QawError(
                    VALIDATION_ERROR,
                    f"case_scores.{case_id}.deductions 含未知维度: {dim_id}",
                    {"case_id": case_id, "dimension": dim_id},
                )
            points = _require_int(
                deduction["points"],
                f"case_scores.{case_id}.deductions.points",
                minimum=0,
                maximum=int(dimensions[dim_id]["max_score"]),
            )
            reason = str(deduction["reason"] or "").strip()
            if not reason:
                raise QawError(
                    VALIDATION_ERROR,
                    f"case_scores.{case_id}.deductions 的扣分原因不能为空",
                    {"case_id": case_id},
                )
            deductions.append({"dimension": dim_id, "points": points, "reason": reason})
        case_scores.append({"case_id": case_id, "score": score, "deductions": deductions})
    missing_cases = sorted(set(generated_ids) - seen)
    if missing_cases:
        raise QawError(
            VALIDATION_ERROR,
            f"case_scores 缺少用例的打分: {', '.join(missing_cases)}",
            {"missing": missing_cases},
        )

    raw_gaps = payload["gaps"]
    if not isinstance(raw_gaps, list):
        raise QawError(VALIDATION_ERROR, "gaps 必须是列表")
    gaps: list[dict[str, Any]] = []
    for gap in raw_gaps:
        if not isinstance(gap, dict):
            raise QawError(VALIDATION_ERROR, "gaps 的每项必须是对象")
        description = str(gap.get("description") or "").strip()
        if not description:
            raise QawError(VALIDATION_ERROR, "gaps 的每项缺少缺口描述: description")
        rule_no = gap.get("rule_no")
        if rule_no is not None:
            rule_no = str(rule_no)
            if rule_no not in rule_nos:
                raise QawError(
                    VALIDATION_ERROR, f"gaps 含未知规则编号: {rule_no}", {"rule_no": rule_no}
                )
        severity = gap.get("severity", "")
        if severity not in ("", "high", "medium", "low"):
            raise QawError(
                VALIDATION_ERROR,
                f"gaps.severity 取值无效: {severity}，合法值: high / medium / low",
                {"severity": severity},
            )
        gaps.append(
            {
                "rule_no": rule_no,
                "description": description,
                "severity": str(severity or ""),
            }
        )

    scorer = str(payload.get("scorer") or "").strip()
    notes = str(payload.get("notes") or "").strip()
    return {
        "total_score": total_score,
        "dimension_scores": dimension_scores,
        "case_scores": case_scores,
        "gaps": gaps,
        "scorer": scorer,
        "notes": notes,
    }


def _report_sort_key(json_path: Path) -> tuple[str, int]:
    """历史记录排序键：时间戳 + 同秒重提的 -2/-3 后缀（数字越大越新）。"""
    match = re.fullmatch(r"(\d{8}-\d{6})(?:-(\d+))?", json_path.stem)
    if match is None:
        return json_path.stem, 0
    return match.group(1), int(match.group(2) or 1)


def _scores_dir(project_root: str | Path, slug: str) -> Path:
    return requirement_service.requirements_dir(project_root) / slug / _SCORES_DIRNAME


def _render_markdown_report(
    *,
    slug: str,
    title: str,
    timestamp: str,
    rubric: dict[str, Any],
    cleaned: dict[str, Any],
    generated_by_id: dict[str, dict[str, Any]],
) -> str:
    lines = [
        f"# 用例打分报告：{title}",
        "",
        f"- 需求：{slug}",
        f"- 打分时间（UTC）：{timestamp}",
        f"- Skill 版本：{cleaned['skill_version']}",
        f"- 总体分：{cleaned['total_score']} / 100",
    ]
    if cleaned["scorer"]:
        lines.append(f"- 打分方：{cleaned['scorer']}")
    lines.append("")
    lines.append("## 各维度小结")
    lines.append("")
    lines.append("| 维度 | 分数 | 满分 |")
    lines.append("| --- | --- | --- |")
    for dimension in rubric["dimensions"]:
        dim_id = str(dimension["id"])
        lines.append(
            f"| {dimension['name']} | {cleaned['dimension_scores'][dim_id]} "
            f"| {dimension['max_score']} |"
        )
    lines.append("")
    lines.append("## 每条用例分数")
    lines.append("")
    for entry in cleaned["case_scores"]:
        case = generated_by_id.get(entry["case_id"], {})
        lines.append(f"### {entry['case_id']}（{entry['score']} / 100）")
        lines.append("")
        if case.get("title"):
            lines.append(f"- 用例标题：{case['title']}")
        if case.get("rule_no"):
            lines.append(f"- 对应规则：{case['rule_no']}")
        if entry["deductions"]:
            lines.append("- 扣分原因：")
            for deduction in entry["deductions"]:
                dim_name = next(
                    (
                        str(item["name"])
                        for item in rubric["dimensions"]
                        if str(item["id"]) == deduction["dimension"]
                    ),
                    deduction["dimension"],
                )
                lines.append(
                    f"  - {dim_name}：扣 {deduction['points']} 分——{deduction['reason']}"
                )
        else:
            lines.append("- 扣分原因：无")
        lines.append("")
    lines.append("## 缺口清单")
    lines.append("")
    if cleaned["gaps"]:
        for gap in cleaned["gaps"]:
            prefix = f"规则 {gap['rule_no']}： " if gap["rule_no"] else ""
            severity = f"（{gap['severity']}）" if gap["severity"] else ""
            lines.append(f"- {prefix}{gap['description']}{severity}")
    else:
        lines.append("无缺口。")
    if cleaned["notes"]:
        lines.append("")
        lines.append("## 备注")
        lines.append("")
        lines.append(cleaned["notes"])
    lines.append("")
    return "\n".join(lines)


def submit_case_scores(
    project_root: str | Path,
    slug: str,
    payload: dict[str, Any],
    skill_version: str | None = None,
) -> dict[str, Any]:
    """校验打分 payload 并落盘到 ``.qaw/requirements/<slug>/scores/``。

    只写需求文件夹：``<时间戳>.json``（机器可读全量）+ 同名 ``.md``
    （人类可读摘要）；不写数据库、不写仓库其他位置。

    ``skill_version`` 是 agent 声明的打分 skill 版本（可缺省，缺省按
    当前版本处理并记录在落盘记录与返回摘要里；明确传入不支持的版本
    时直接抛中文错误，不静默按新版执行）。skill 升级不改已落盘的
    打分结果：历史记录沿用提交时绑定的版本。
    """
    doc = requirement_service.get_requirement(project_root, slug)
    rubric = get_scoring_rubric()
    cases = requirement_case_service.generate_cases(project_root, slug)
    generated = [_generated_case_dict(case) for case in cases]
    generated_by_id = {item["id"]: item for item in generated}
    declared = skill_version
    if declared is None and isinstance(payload, dict):
        declared = payload.get("skill_version")
    resolved_skill_version = skill_versions.resolve_skill_version(
        skill_versions.CASE_SCORING, declared
    )
    cleaned = _validate_scores_payload(
        payload,
        generated_ids=[item["id"] for item in generated],
        rule_nos=[rule.no for rule in doc.rules],
        rubric=rubric,
    )
    cleaned["skill_version"] = resolved_skill_version
    timestamp = datetime.now(UTC).strftime(_TIMESTAMP_FMT)
    scores_dir = _scores_dir(project_root, slug)
    scores_dir.mkdir(parents=True, exist_ok=True)
    stem = timestamp
    suffix = 2
    while (scores_dir / f"{stem}.json").exists():
        stem = f"{timestamp}-{suffix}"
        suffix += 1
    json_path = scores_dir / f"{stem}.json"
    md_path = scores_dir / f"{stem}.md"
    record = {
        "slug": slug,
        "requirement_id": doc.id,
        "requirement_title": doc.title,
        "requirement_version": doc.version,
        "timestamp": stem,
        "scored_at_utc": datetime.now(UTC).isoformat(),
        "skill_version": resolved_skill_version,
        "rubric_version": rubric.get("version"),
        "total_score": cleaned["total_score"],
        "dimension_scores": cleaned["dimension_scores"],
        "case_scores": cleaned["case_scores"],
        "gaps": cleaned["gaps"],
        "scorer": cleaned["scorer"],
        "notes": cleaned["notes"],
    }
    md_text = _render_markdown_report(
        slug=slug,
        title=doc.title,
        timestamp=stem,
        rubric=rubric,
        cleaned=cleaned,
        generated_by_id=generated_by_id,
    )
    tmp_json = json_path.with_suffix(".json.tmp")
    tmp_json.write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp_json.replace(json_path)
    tmp_md = md_path.with_suffix(".md.tmp")
    tmp_md.write_text(md_text, encoding="utf-8")
    tmp_md.replace(md_path)
    return {
        "json_path": str(json_path),
        "md_path": str(md_path),
        "summary": {
            "slug": slug,
            "timestamp": stem,
            "skill_version": resolved_skill_version,
            "total_score": cleaned["total_score"],
            "dimension_scores": cleaned["dimension_scores"],
            "case_count": len(cleaned["case_scores"]),
            "gaps_count": len(cleaned["gaps"]),
            "scorer": cleaned["scorer"],
        },
    }


def list_score_reports(project_root: str | Path, slug: str) -> list[dict[str, Any]]:
    """读回历史打分记录，按时间戳倒序（含总体分、时间、文件路径）。"""
    requirement_service.get_requirement(project_root, slug)
    scores_dir = _scores_dir(project_root, slug)
    if not scores_dir.is_dir():
        return []
    reports: list[dict[str, Any]] = []
    json_paths = sorted(scores_dir.glob("*.json"), key=_report_sort_key, reverse=True)
    for json_path in json_paths:
        try:
            record = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(record, dict) or "total_score" not in record:
            continue
        md_path = json_path.with_suffix(".md")
        reports.append(
            {
                "timestamp": str(record.get("timestamp") or json_path.stem),
                "skill_version": str(record.get("skill_version") or ""),
                "total_score": record["total_score"],
                "dimension_scores": record.get("dimension_scores") or {},
                "case_count": len(record.get("case_scores") or []),
                "gaps_count": len(record.get("gaps") or []),
                "scorer": str(record.get("scorer") or ""),
                "json_path": str(json_path),
                "md_path": str(md_path) if md_path.is_file() else "",
            }
        )
    return reports
