"""追溯矩阵 + 需求升版影响分析（读侧聚合，不新建表）。

事实来源（全部已有，不新增数据库表、不改 ``qaw/db/schema.sql``）：

- 需求：挂载项目下 ``.qaw/requirements/<slug>/index.md``（``requirement_service``）。
- 用例数：按当前需求文档确定性生成的用例（``requirement_case_service.generate_cases``，
  每条规则 ≥1 正向，带边界信号时另有 1 条边界用例）。
- 已生成代码数：已采纳落盘的用例，即 ``case_items`` 表里与该需求关联的行——
  关联判定与打分服务同一口径：用例 notes 里有来源标记
  ``来源：需求 <slug> / 用例 <case_id>`` 时只认标记（两需求共用同一目标文件
  时不因文件匹配重复归属），无标记的才回退到生成用例的 ``target_file``
  （如 ``tests/requirements/test_<slug>.py``）。
- 缺陷数：``defects`` 表里 ``nodeid`` 属于该需求已采纳用例的缺陷；
  无需求关联的缺陷（nodeid 既无来源标记、文件也不属于任一需求的目标文件）
  列为“孤儿缺陷”，只读提示补链，不改缺陷数据。
- 最近执行结果：``run_case_results`` + ``runs`` 里关联 nodeid 的最新一条
  （按 runs.created_at 倒序）；nodeid 除索引里的已采纳用例外，还含已采纳
  草案的 nodeid（由草案 spec 的目标文件 + 函数名拼出），因此不依赖手动
  ``qaw index sync`` 才刷新；无执行记录时退化为 ``case_items.last_status``
  的汇总（有失败即失败、全通过即通过、否则未执行）。

覆盖状态（按以下优先级判定，见 ``_coverage_status``）：

- ``需复核``：该需求存在待处理（pending）的升版影响分析；
- ``未覆盖``：生成用例数为 0（无规则或生成失败）；
- ``待采纳``：有生成用例但无已采纳代码；
- ``执行失败``：最近执行结果为 failed / error；
- ``已覆盖``：最近执行结果为 passed；
- ``待执行``：其余（有已采纳代码但尚未执行出结果）。

需求升版影响分析（流程 C）：需求文档 ``version`` 升版后由人触发
（页面按钮 / ``POST /requirements/{slug}/impact`` / CLI），沿追溯链扩散：

- 关联用例标 ``needs_review``、已生成代码标 ``stale``、受影响套件列出，
  输出影响清单落到需求文件夹下 ``impact/v<版本>.md``（可进 Git）；
- 状态标记不建表：与清单同名的 ``impact/v<版本>.json`` 存机器可读状态
  （``status: pending / resolved``），复核通过后由 ``resolve_impact``
  改为 resolved（清单追加复核记录，不删除历史）；
- 旧版需求文档不保留，无法逐条 diff 规则变更：清单按当前版本全量关联列出，
  并在清单里写明这一点，不假装算出了精确 diff。
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from qaw.core import (
    NOT_FOUND,
    VALIDATION_ERROR,
    QawError,
    catalog_service,
    defect_service,
    requirement_case_service,
    requirement_service,
    suite_service,
)

_MARKER_RE = re.compile(r"来源：需求\s+(\S+)\s*/\s*用例\s+(\S+)")
_IMPACT_DIRNAME = "impact"


# ---------------------------------------------------------------------------
# 出参模型
# ---------------------------------------------------------------------------


class TraceabilitySuiteRef(BaseModel):
    """追溯行里的套件引用：只展示归属，不在这里改套件。"""

    id: str
    name: str


class TraceabilityRow(BaseModel):
    """追溯矩阵的一行（一个需求）。"""

    slug: str
    title: str
    status: str
    version: int
    rule_count: int = 0
    case_count: int = 0
    case_ids: list[str] = Field(default_factory=list)
    adopted_code_count: int = 0
    code_files: list[str] = Field(default_factory=list)
    defect_count: int = 0
    defect_ids: list[str] = Field(default_factory=list)
    suites: list[TraceabilitySuiteRef] = Field(default_factory=list)
    latest_result: str = "none"
    latest_result_label: str = "未执行"
    latest_run_id: str = ""
    latest_run_at: str = ""
    coverage_status: str = "未覆盖"
    needs_review: bool = False
    pending_impact_version: int | None = None
    stale_files: list[str] = Field(default_factory=list)
    load_error: str = ""


class OrphanDefect(BaseModel):
    """无需求关联的缺陷（孤儿缺陷）：只读展示，提示补链，不改缺陷数据。"""

    id: str
    title: str
    nodeid: str = ""
    category: str = ""
    status: str = ""
    hint: str = ""


class TraceabilityMatrix(BaseModel):
    """追溯矩阵整体：行 + 孤儿缺陷 + 未归属需求的套件 + 汇总 + 解析错误。"""

    rows: list[TraceabilityRow] = Field(default_factory=list)
    orphan_defects: list[OrphanDefect] = Field(default_factory=list)
    unassigned_suites: list[TraceabilitySuiteRef] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    total_requirements: int = 0
    uncovered_count: int = 0
    needs_review_count: int = 0
    orphan_defect_count: int = 0


class ImpactReport(BaseModel):
    """一次升版影响分析的结果：清单文件位置与受影响对象。"""

    slug: str
    title: str
    version: int
    from_version: int | None = None
    status: str = "pending"
    case_count: int = 0
    needs_review_case_ids: list[str] = Field(default_factory=list)
    stale_files: list[str] = Field(default_factory=list)
    suite_ids: list[str] = Field(default_factory=list)
    suite_names: list[str] = Field(default_factory=list)
    defect_count: int = 0
    md_path: str = ""
    json_path: str = ""
    generated_at: str = ""


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _impact_dir(project_root: Path | str, slug: str) -> Path:
    return requirement_service.requirements_dir(project_root) / slug / _IMPACT_DIRNAME


def _impact_label(version: int) -> str:
    return f"v{version}"


def _parse_impact_version(stem: str) -> int | None:
    match = re.fullmatch(r"v(\d+)", stem)
    return int(match.group(1)) if match else None


def _list_docs_safe(project_root: Path | str) -> tuple[list[Any], list[str]]:
    """逐份解析需求文档：损坏的文档不中断整张矩阵，记入 errors 后跳过。"""
    base = requirement_service.requirements_dir(project_root)
    docs: list[Any] = []
    errors: list[str] = []
    if not base.is_dir():
        return docs, errors
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        if not child.is_dir():
            continue
        index_path = child / "index.md"
        if not index_path.is_file():
            continue
        try:
            docs.append(
                requirement_service.get_requirement(project_root, child.name)
            )
        except (QawError, OSError, UnicodeDecodeError) as exc:
            errors.append(f"需求文档解析失败，已跳过: {child.name}（{exc}）")
    return docs, errors


def _generated_cases_for(
    project_root: Path | str,
    slug: str,
    *,
    conn: sqlite3.Connection | None,
    project_id: str | None,
) -> tuple[list[Any], str]:
    """按当前文档生成用例；生成失败返回空列表与错误说明（矩阵不中断）。"""
    try:
        cases = requirement_case_service.generate_cases(
            project_root, slug, conn=conn, project_id=project_id
        )
    except QawError as exc:
        return [], exc.message
    except (OSError, ValueError) as exc:
        return [], str(exc)
    return cases, ""


def _all_case_items(
    conn: sqlite3.Connection | None, project_id: str
) -> list[Any]:
    """分页取全部 case_items；表不存在时返回空列表（矩阵不中断）。"""
    if conn is None:
        return []
    items: list[Any] = []
    try:
        offset = 0
        while True:
            page = catalog_service.search_cases(conn, project_id, limit=200, offset=offset)
            items.extend(page.items)
            offset += len(page.items)
            if offset >= page.total or not page.items:
                break
    except (QawError, sqlite3.OperationalError):
        return []
    return items


def _linked_case_items(
    items: list[Any], slug: str, target_files: set[str]
) -> list[Any]:
    """已采纳用例里属于该需求的行：来源标记优先，无标记才回退到目标文件。

    两需求共用同一目标文件时，带另一需求标记的行不得因文件匹配被重复
    归属到本需求（否则代码数重复、缺陷错归属）；只有无来源标记的行才按
    目标文件归属。
    """
    linked: list[Any] = []
    for item in items:
        notes = getattr(item, "notes", "") or ""
        match = _MARKER_RE.search(notes)
        if match is not None:
            if match.group(1) == slug:
                linked.append(item)
        elif getattr(item, "file_path", "") in target_files:
            linked.append(item)
    return linked


def _applied_draft_nodeids(
    conn: sqlite3.Connection | None, project_id: str, slug: str
) -> list[str]:
    """已采纳草案的 nodeid（不依赖用例索引同步）。

    最近执行结果只认运行记录：已采纳即已落盘的用例，即使 ``qaw index sync``
    尚未跑过，也应能从 run_case_results 里读到它的最新结果；nodeid 由草案
    spec 的目标文件 + 函数名拼出，与执行记录的 nodeid 同格式。
    """
    if conn is None:
        return []
    nodeids: list[str] = []
    try:
        rows = conn.execute(
            """
            SELECT spec_json FROM drafts
            WHERE project_id = ? AND status = 'applied'
              AND draft_type IN ('pytest_case', 'refactor_case')
            """,
            (project_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    for row in rows:
        try:
            spec = json.loads(row["spec_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if not isinstance(spec, dict):
            continue
        match = _MARKER_RE.search(str(spec.get("notes") or ""))
        if match is None or match.group(1) != slug:
            continue
        target_file = str(spec.get("target_file") or "").strip()
        function_name = str(spec.get("function_name") or "").strip()
        if target_file and function_name:
            nodeids.append(f"{target_file}::{function_name}")
    return nodeids


def _latest_result_for_nodeids(
    conn: sqlite3.Connection | None,
    project_id: str,
    nodeids: list[str],
    fallback_statuses: list[str],
) -> tuple[str, str, str, str]:
    """最新执行结果 (result, label, run_id, run_at)。

    先查 run_case_results + runs 的最新一条；无执行记录时用
    case_items.last_status 汇总：有 failed/error 即失败，全 passed 即通过，
    有 passed 以外已跑出的状态即待执行，否则未执行。
    """
    if conn is not None and nodeids:
        try:
            placeholders = ", ".join("?" for _ in nodeids)
            row = conn.execute(
                f"""
                SELECT rcr.outcome, rcr.run_id, r.created_at
                FROM run_case_results rcr
                JOIN runs r ON r.id = rcr.run_id
                WHERE r.project_id = ? AND rcr.nodeid IN ({placeholders})
                ORDER BY r.created_at DESC, rcr.id DESC
                LIMIT 1
                """,
                [project_id, *nodeids],
            ).fetchone()
        except sqlite3.OperationalError:
            row = None
        if row is not None:
            outcome = str(row["outcome"] or "")
            label = {
                "passed": "通过",
                "failed": "失败",
                "error": "错误",
                "skipped": "跳过",
            }.get(outcome, outcome or "未知")
            return outcome or "none", label, str(row["run_id"] or ""), str(row["created_at"] or "")
    statuses = [status for status in fallback_statuses if status]
    if not statuses:
        return "none", "未执行", "", ""
    if any(status in {"failed", "error"} for status in statuses):
        return "failed", "失败", "", ""
    if all(status == "passed" for status in statuses):
        return "passed", "通过", "", ""
    if any(status == "passed" for status in statuses):
        return "passed", "部分通过", "", ""
    if any(status not in {"unrun", "none", ""} for status in statuses):
        return "unrun", "待执行", "", ""
    return "none", "未执行", "", ""


def _coverage_status(
    *,
    needs_review: bool,
    case_count: int,
    adopted_code_count: int,
    latest_result: str,
) -> str:
    if needs_review:
        return "需复核"
    if case_count == 0:
        return "未覆盖"
    if adopted_code_count == 0:
        return "待采纳"
    if latest_result in {"failed", "error"}:
        return "执行失败"
    if latest_result == "passed":
        return "已覆盖"
    return "待执行"


# ---------------------------------------------------------------------------
# 影响清单状态（需求文件夹下的 impact/，不建表）
# ---------------------------------------------------------------------------


def list_impacts(project_root: Path | str, slug: str) -> list[dict[str, Any]]:
    """读回该需求的全部影响清单状态，按版本倒序；无清单返回空列表。"""
    impact_dir = _impact_dir(project_root, slug)
    if not impact_dir.is_dir():
        return []
    reports: list[dict[str, Any]] = []
    for json_path in sorted(impact_dir.glob("v*.json")):
        version = _parse_impact_version(json_path.stem)
        if version is None:
            continue
        try:
            record = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(record, dict):
            continue
        record.setdefault("version", version)
        record.setdefault("json_path", str(json_path))
        md_path = json_path.with_suffix(".md")
        record.setdefault("md_path", str(md_path) if md_path.is_file() else "")
        reports.append(record)
    reports.sort(key=lambda item: int(item.get("version") or 0), reverse=True)
    return reports


def get_impact_state(project_root: Path | str, slug: str) -> dict[str, Any] | None:
    """最新一份影响清单的状态；无清单返回 None。"""
    reports = list_impacts(project_root, slug)
    return reports[0] if reports else None


def _pending_impact(project_root: Path | str, slug: str) -> dict[str, Any] | None:
    state = get_impact_state(project_root, slug)
    if state is not None and state.get("status") == "pending":
        return state
    return None


# ---------------------------------------------------------------------------
# 追溯矩阵
# ---------------------------------------------------------------------------


def build_matrix(
    conn: sqlite3.Connection | None,
    project_id: str,
    project_root: Path | str,
) -> TraceabilityMatrix:
    """构建追溯矩阵：行 = 需求，列 = 用例/代码/缺陷/最近结果/覆盖状态/套件。

    纯读聚合：除读已有文档与运行记录外不写任何数据；单份文档损坏、
    索引表缺失时只影响对应行/列，不中断整张矩阵。
    """
    docs, errors = _list_docs_safe(project_root)
    items = _all_case_items(conn, project_id) if conn is not None else []
    try:
        defects = defect_service.list_defects(conn, project_id) if conn is not None else []
    except (QawError, sqlite3.OperationalError):
        defects = []
    try:
        suites = suite_service.list_suites(conn, project_id) if conn is not None else []
    except (QawError, sqlite3.OperationalError):
        suites = []

    suites_by_slug: dict[str, list[Any]] = {}
    unassigned_suites: list[TraceabilitySuiteRef] = []
    known_slugs = {doc.slug for doc in docs}
    for suite in suites:
        slug = getattr(suite, "requirement_slug", "") or ""
        if slug and slug in known_slugs:
            suites_by_slug.setdefault(slug, []).append(suite)
        else:
            unassigned_suites.append(
                TraceabilitySuiteRef(id=suite.id, name=suite.name)
            )

    # 缺陷按 nodeid 归属需求：nodeid 属于某需求已采纳用例的，归该需求。
    nodeid_to_slug: dict[str, str] = {}
    for doc in docs:
        cases, _ = _generated_cases_for(
            project_root, doc.slug, conn=conn, project_id=project_id
        )
        target_files = {
            str(case.spec.get("target_file", ""))
            for case in cases
            if isinstance(getattr(case, "spec", None), dict)
        }
        for item in _linked_case_items(items, doc.slug, target_files):
            nodeid_to_slug.setdefault(str(item.nodeid), doc.slug)

    rows: list[TraceabilityRow] = []
    orphan_defects: list[OrphanDefect] = []
    defects_by_slug: dict[str, list[Any]] = {}
    for defect in defects:
        nodeid = getattr(defect, "nodeid", "") or ""
        slug = nodeid_to_slug.get(nodeid)
        if slug:
            defects_by_slug.setdefault(slug, []).append(defect)
        else:
            orphan_defects.append(
                OrphanDefect(
                    id=defect.id,
                    title=defect.title,
                    nodeid=nodeid,
                    category=getattr(defect, "category", "") or "",
                    status=getattr(defect, "status", "") or "",
                    hint=(
                        "孤儿缺陷：未关联任何需求。请确认缺陷所属需求，"
                        "在对应需求文档中补关联接口/规则，或把用例文件归入"
                        "该需求的 tests/requirements/test_<slug>.py 后重新同步索引。"
                        if nodeid
                        else "孤儿缺陷：未记录触发用例（nodeid 为空），请确认缺陷所属需求后补链。"
                    ),
                )
            )

    for doc in docs:
        cases, load_error = _generated_cases_for(
            project_root, doc.slug, conn=conn, project_id=project_id
        )
        target_files = {
            str(case.spec.get("target_file", ""))
            for case in cases
            if isinstance(getattr(case, "spec", None), dict)
        }
        linked_items = _linked_case_items(items, doc.slug, target_files)
        linked_nodeids = [str(item.nodeid) for item in linked_items]
        # 最近结果不依赖索引同步：已采纳草案的 nodeid 也参与运行记录查询，
        # 即使 case_items 里还没有它（index sync 尚未跑过）。
        seen_nodeids = set(linked_nodeids)
        for nodeid in _applied_draft_nodeids(conn, project_id, doc.slug):
            if nodeid not in seen_nodeids:
                seen_nodeids.add(nodeid)
                linked_nodeids.append(nodeid)
        code_files = sorted({str(item.file_path) for item in linked_items})
        latest, label, run_id, run_at = _latest_result_for_nodeids(
            conn,
            project_id,
            linked_nodeids,
            [str(getattr(item, "last_status", "") or "") for item in linked_items],
        )
        pending = _pending_impact(project_root, doc.slug)
        stale_files: list[str] = []
        pending_version: int | None = None
        if pending is not None:
            pending_version = int(pending.get("version") or 0) or None
            stale_files = [str(path) for path in pending.get("stale_files", [])]
        row_defects = defects_by_slug.get(doc.slug, [])
        rows.append(
            TraceabilityRow(
                slug=doc.slug,
                title=doc.title,
                status=doc.status,
                version=doc.version,
                rule_count=len(doc.rules),
                case_count=len(cases),
                case_ids=[case.id for case in cases],
                adopted_code_count=len(linked_items),
                code_files=code_files,
                defect_count=len(row_defects),
                defect_ids=[defect.id for defect in row_defects],
                suites=[
                    TraceabilitySuiteRef(id=suite.id, name=suite.name)
                    for suite in suites_by_slug.get(doc.slug, [])
                ],
                latest_result=latest,
                latest_result_label=label,
                latest_run_id=run_id,
                latest_run_at=run_at,
                coverage_status=_coverage_status(
                    needs_review=pending is not None,
                    case_count=len(cases),
                    adopted_code_count=len(linked_items),
                    latest_result=latest,
                ),
                needs_review=pending is not None,
                pending_impact_version=pending_version,
                stale_files=stale_files,
                load_error=load_error,
            )
        )

    return TraceabilityMatrix(
        rows=rows,
        orphan_defects=orphan_defects,
        unassigned_suites=unassigned_suites,
        errors=errors,
        total_requirements=len(rows),
        uncovered_count=sum(1 for row in rows if row.coverage_status == "未覆盖"),
        needs_review_count=sum(1 for row in rows if row.needs_review),
        orphan_defect_count=len(orphan_defects),
    )


# ---------------------------------------------------------------------------
# 需求升版影响分析
# ---------------------------------------------------------------------------


def _render_impact_markdown(
    *,
    doc: Any,
    from_version: int | None,
    generated_at: str,
    operator: str,
    case_ids: list[dict[str, str]],
    stale_files: list[str],
    suites: list[Any],
    defect_count: int,
) -> str:
    label = _impact_label(doc.version)
    lines = [
        f"# 需求升版影响清单：{doc.title}（{label}）",
        "",
        f"- 需求：`{doc.slug}`",
        f"- 当前版本：{label}",
        f"- 起始版本：{f'v{from_version}' if from_version is not None else '未指定（按当前版本全量关联列出）'}",
        f"- 生成时间（UTC）：{generated_at}",
        f"- 操作人：{operator}",
        "",
        (
            "> 说明：旧版需求文档不保留，无法逐条 diff 规则变更；本清单按当前版本"
            "全量关联列出受影响对象，不自动重生成用例。复核通过后请在页面点"
            "“清除复核标记”，或调 `qaw requirement impact-resolve`。"
        ),
        "",
        "## 受影响用例（标 needs_review）",
        "",
    ]
    if not case_ids:
        lines.append("无生成用例。")
    else:
        lines.append("| 用例 | 规则 | 标题 | 状态 |")
        lines.append("| --- | --- | --- | --- |")
        for case in case_ids:
            lines.append(
                f"| `{case['case_id']}` | {case['rule_no']} | {case['title']} | needs_review |"
            )
    lines.extend(["", "## 已生成代码（标 stale）", ""])
    if not stale_files:
        lines.append("无已采纳代码文件。")
    else:
        for path in stale_files:
            lines.append(f"- `{path}`（stale：需求已升版，请复核后重生成或确认沿用）")
    lines.extend(["", "## 受影响套件", ""])
    if not suites:
        lines.append("无归属该需求的套件。")
    else:
        for suite in suites:
            lines.append(f"- {suite.name}（`{suite.id}`）")
    lines.extend(
        [
            "",
            "## 关联缺陷",
            "",
            f"关联缺陷 {defect_count} 个（按触发用例归属；孤儿缺陷不在此列，见追溯矩阵）。",
            "",
        ]
    )
    return "\n".join(lines)


def analyze_impact(
    conn: sqlite3.Connection | None,
    project_id: str,
    project_root: Path | str,
    slug: str,
    *,
    from_version: int | None = None,
    operator: str = "local",
) -> ImpactReport:
    """需求升版影响分析：沿追溯链扩散，写影响清单（md + json）。

    只写需求文件夹下的 ``impact/v<版本>.md`` 与同名 ``.json``（可进 Git），
    不写仓库代码、不改用例/缺陷/套件数据；``needs_review`` / ``stale``
    标记只存在清单 JSON 里，追溯矩阵读它展示。同版本重复分析会覆盖
    同名清单（幂等，生成时间更新）。
    """
    doc = requirement_service.get_requirement(project_root, slug)
    if from_version is not None and from_version >= doc.version:
        raise QawError(
            VALIDATION_ERROR,
            f"起始版本 v{from_version} 须小于当前版本 v{doc.version}",
            {"slug": slug, "from_version": from_version, "version": doc.version},
        )
    matrix = build_matrix(conn, project_id, project_root)
    row = next((item for item in matrix.rows if item.slug == slug), None)
    if row is None:
        raise QawError(NOT_FOUND, f"需求不存在: {slug}", {"slug": slug})
    cases, _ = _generated_cases_for(
        project_root, slug, conn=conn, project_id=project_id
    )
    case_entries = [
        {"case_id": case.id, "rule_no": case.rule_no, "title": case.title}
        for case in cases
    ]
    stale_files = list(row.code_files)
    target_files = {
        str(case.spec.get("target_file", ""))
        for case in cases
        if isinstance(getattr(case, "spec", None), dict)
    }
    for path in sorted(target_files):
        full = Path(project_root) / path
        if full.is_file() and path not in stale_files:
            stale_files.append(path)
    stale_files.sort()
    suites = []
    if conn is not None:
        try:
            suites = suite_service.list_suites(
                conn, project_id, requirement_slug=slug
            )
        except (QawError, sqlite3.OperationalError):
            suites = []
    generated_at = _now()
    label = _impact_label(doc.version)
    impact_dir = _impact_dir(project_root, slug)
    impact_dir.mkdir(parents=True, exist_ok=True)
    md_path = impact_dir / f"{label}.md"
    json_path = impact_dir / f"{label}.json"
    md_text = _render_impact_markdown(
        doc=doc,
        from_version=from_version,
        generated_at=generated_at,
        operator=operator,
        case_ids=case_entries,
        stale_files=stale_files,
        suites=suites,
        defect_count=row.defect_count,
    )
    record = {
        "slug": slug,
        "title": doc.title,
        "version": doc.version,
        "from_version": from_version,
        "status": "pending",
        "generated_at_utc": generated_at,
        "operator": operator,
        "cases": [
            {**entry, "status": "needs_review"} for entry in case_entries
        ],
        "stale_files": stale_files,
        "suites": [
            {"id": suite.id, "name": suite.name} for suite in suites
        ],
        "defect_count": row.defect_count,
        "md_path": str(md_path),
        "json_path": str(json_path),
    }
    tmp_md = md_path.with_suffix(".md.tmp")
    tmp_md.write_text(md_text, encoding="utf-8")
    tmp_md.replace(md_path)
    tmp_json = json_path.with_suffix(".json.tmp")
    tmp_json.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_json.replace(json_path)
    return ImpactReport(
        slug=slug,
        title=doc.title,
        version=doc.version,
        from_version=from_version,
        status="pending",
        case_count=len(case_entries),
        needs_review_case_ids=[entry["case_id"] for entry in case_entries],
        stale_files=stale_files,
        suite_ids=[suite.id for suite in suites],
        suite_names=[suite.name for suite in suites],
        defect_count=row.defect_count,
        md_path=str(md_path),
        json_path=str(json_path),
        generated_at=generated_at,
    )


def resolve_impact(
    project_root: Path | str,
    slug: str,
    version: int | None = None,
    *,
    operator: str = "local",
) -> dict[str, Any]:
    """复核通过，清掉 needs_review 标记：把清单 JSON 置为 resolved。

    默认清最新一份清单；指定 version 时清对应版本。不删除清单文件，
    清单 md 末尾追加一条复核记录，保留 Git 可追溯历史。
    """
    requirement_service.get_requirement(project_root, slug)
    reports = list_impacts(project_root, slug)
    if not reports:
        raise QawError(
            NOT_FOUND,
            f"需求 {slug} 暂无影响清单，请先做升版影响分析",
            {"slug": slug},
        )
    target = None
    if version is None:
        target = reports[0]
    else:
        target = next(
            (item for item in reports if int(item.get("version") or 0) == version), None
        )
        if target is None:
            raise QawError(
                NOT_FOUND,
                f"需求 {slug} 不存在 v{version} 的影响清单",
                {"slug": slug, "version": version},
            )
    json_path = Path(str(target["json_path"]))
    record = dict(target)
    record["status"] = "resolved"
    record["resolved_at_utc"] = _now()
    record["resolved_by"] = operator
    for entry in record.get("cases", []):
        if isinstance(entry, dict):
            entry["status"] = "reviewed"
    tmp_json = json_path.with_suffix(".json.tmp")
    tmp_json.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_json.replace(json_path)
    md_path = Path(str(target.get("md_path") or ""))
    if md_path.is_file():
        text = md_path.read_text(encoding="utf-8")
        note = (
            f"\n## 复核记录\n\n- {record['resolved_at_utc']} 由 {operator} "
            "确认复核通过，needs_review 标记已清除。\n"
        )
        if "## 复核记录" not in text:
            tmp_md = md_path.with_suffix(".md.tmp")
            tmp_md.write_text(text.rstrip("\n") + "\n" + note, encoding="utf-8")
            tmp_md.replace(md_path)
    return record
