"""缺陷归因、回归清单与测试报告导出服务。"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.redact import redact_dict, redact_text
from qaw.models import AssertionTraceItem, DefectOut, HttpTraceItem, RunCaseResultOut, RunSummary

_ENV_BLOCK_KEYWORDS = ("env_block", "timeout", "timed out", "connection", "connect", "econnrefused")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


def _load_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _get_run_row(conn: sqlite3.Connection, run_id: str) -> Any:
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"执行记录不存在: {run_id}", {"run_id": run_id})
    return row


def _parse_case_result(row: Any) -> RunCaseResultOut:
    raw_assertions = _load_json(row["assertions_log"], [])
    if not isinstance(raw_assertions, list):
        raw_assertions = []
    raw_http_trace = _load_json(row["http_trace_json"], [])
    if not isinstance(raw_http_trace, list):
        raw_http_trace = []
    assertions = [
        AssertionTraceItem.model_validate(item)
        for item in raw_assertions
        if isinstance(item, dict)
    ]
    http_trace = [
        HttpTraceItem.model_validate(item)
        for item in raw_http_trace
        if isinstance(item, dict)
    ]
    return RunCaseResultOut(
        nodeid=row["nodeid"],
        outcome=row["outcome"],
        duration_ms=row["duration_ms"],
        failure_kind=row["failure_kind"],
        error_summary=row["error_summary"],
        assertions_log=assertions,
        http_trace=http_trace,
    )


def _markdown_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def _file_path_of(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def _default_regression_list(conn: sqlite3.Connection, project_id: str, run_id: str, nodeid: str) -> list[str]:
    file_path = _file_path_of(nodeid)
    rows = conn.execute(
        """
        SELECT nodeid
        FROM case_items
        WHERE project_id = ? AND file_path = ? AND nodeid <> ?
        ORDER BY line_no ASC, nodeid ASC
        """,
        (project_id, file_path, nodeid),
    ).fetchall()
    if rows:
        return [nodeid, *[row["nodeid"] for row in rows]]
    rows = conn.execute(
        """
        SELECT nodeid
        FROM run_case_results
        WHERE run_id = ? AND nodeid <> ?
          AND substr(nodeid, 1, instr(nodeid, '::') - 1) = ?
        ORDER BY id ASC
        """,
        (run_id, nodeid, file_path),
    ).fetchall()
    return list(dict.fromkeys([nodeid, *[row["nodeid"] for row in rows]]))


def _infer_category(case_result: RunCaseResultOut) -> str:
    # 环境阻塞关键词只看异常消息首行：error_summary 后半段是用例源码，
    # 源码里的 timeout=15 这类写法会被子串匹配误判为环境阻塞。
    summary = case_result.error_summary or ""
    first_line = summary.strip().splitlines()[0] if summary.strip() else ""
    haystack = " ".join(
        [
            case_result.failure_kind or "",
            first_line,
            *[item.message for item in case_result.assertions_log],
        ]
    ).lower()
    return "env_block" if any(keyword in haystack for keyword in _ENV_BLOCK_KEYWORDS) else "bug"


def _assertions_table(assertions: list[AssertionTraceItem]) -> str:
    if not assertions:
        return "未采集到结构化断言轨迹。"
    lines = ["| 断言 | 结果 | 实际值 | 提示 |", "| --- | --- | --- | --- |"]
    for item in assertions:
        lines.append(
            f"| `{_markdown_cell(item.expr)}` | {'通过' if item.passed else '失败'} | "
            f"{_markdown_cell(item.actual)} | {_markdown_cell(item.message)} |"
        )
    return "\n".join(lines)


def _http_trace_table(http_trace: list[HttpTraceItem]) -> str:
    if not http_trace:
        return "未采集到 HTTP 轨迹。"
    lines = [
        "| 方法 | URL | 状态码 | 耗时(ms) | 请求预览 | 响应预览 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in http_trace:
        safe = HttpTraceItem.model_validate(redact_dict(item.model_dump()))
        lines.append(
            f"| {_markdown_cell(safe.method)} | {_markdown_cell(safe.url)} | "
            f"{safe.status_code} | {safe.duration_ms} | {_markdown_cell(safe.req_preview)} | "
            f"{_markdown_cell(safe.resp_preview)} |"
        )
    return "\n".join(lines)


def _evidence_md(
    run_row: Any,
    project_name: str,
    case_result: RunCaseResultOut,
) -> str:
    summary_data = _load_json(run_row["summary_json"], {})
    summary = RunSummary.model_validate(summary_data if isinstance(summary_data, dict) else {})
    http_trace = [
        HttpTraceItem.model_validate(redact_dict(item.model_dump()))
        for item in case_result.http_trace
    ]
    lines = [
        "## 执行摘要",
        f"- 项目：{project_name}",
        f"- 运行 ID：`{run_row['id']}`",
        f"- 执行类型：{run_row['run_type']}",
        f"- 环境：{run_row['environment']}",
        f"- 状态：{run_row['status']}",
        f"- 操作人：{run_row['operator']}",
        f"- 创建时间：{run_row['created_at']}",
        f"- 开始时间：{run_row['started_at'] or '-'}",
        f"- 结束时间：{run_row['finished_at'] or '-'}",
        (
            f"- 执行汇总：总计 {summary.total}，通过 {summary.passed}，失败 {summary.failed}，"
            f"跳过 {summary.skipped}，错误 {summary.error}，耗时 {summary.duration_ms}ms"
        ),
        "",
        f"## 失败用例 `{case_result.nodeid}`",
        f"- 结果：{case_result.outcome}",
        f"- 耗时：{case_result.duration_ms}ms",
        f"- 失败类型：{case_result.failure_kind or '-'}",
        "",
        "## 失败断言",
        _assertions_table(case_result.assertions_log),
        "",
        "## HTTP 轨迹（已脱敏）",
        _http_trace_table(http_trace),
        "",
        "## 错误摘要",
        "```text",
        redact_text(case_result.error_summary or "无"),
        "```",
    ]
    return "\n".join(lines)


def create_defect_from_run(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    run_id: str,
    nodeid: str,
    title: str = "",
    operator: str = "local",
) -> DefectOut:
    """基于失败的 run_id 与 nodeid 自动组装带断言和脱敏 HTTP 证据的缺陷草稿。"""
    run_row = _get_run_row(conn, run_id)
    if run_row["project_id"] != project_id:
        raise QawError(
            NOT_FOUND,
            f"执行记录不属于项目 {project_id}: {run_id}",
            {"run_id": run_id, "project_id": project_id},
        )
    case_row = conn.execute(
        "SELECT * FROM run_case_results WHERE run_id = ? AND nodeid = ? ORDER BY id ASC LIMIT 1",
        (run_id, nodeid),
    ).fetchone()
    if case_row is None:
        raise QawError(
            NOT_FOUND,
            f"执行记录 {run_id} 中不存在用例结果: {nodeid}",
            {"run_id": run_id, "nodeid": nodeid},
        )
    case_result = _parse_case_result(case_row)
    if case_result.outcome not in {"failed", "error"}:
        raise QawError(
            VALIDATION_ERROR,
            "只有失败或错误的用例结果才能生成缺陷草稿",
            {"run_id": run_id, "nodeid": nodeid, "outcome": case_result.outcome},
        )
    project_row = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
    project_name = project_row["name"] if project_row is not None else project_id
    defect_title = title.strip() or f"{project_name} 用例执行失败：{nodeid}"
    evidence = _evidence_md(run_row, project_name, case_result)
    regression_list = _default_regression_list(conn, project_id, run_id, nodeid)
    now = _now()
    defect_id = _new_id()
    with conn:
        conn.execute(
            """
            INSERT INTO defects (
                id, project_id, run_id, nodeid, title, severity, category, status,
                evidence_md, root_cause, regression_list, owner, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'P2', ?, 'open', ?, '', ?, ?, ?, ?)
            """,
            (
                defect_id,
                project_id,
                run_id,
                nodeid,
                defect_title,
                _infer_category(case_result),
                evidence,
                json.dumps(regression_list, ensure_ascii=False),
                operator,
                now,
                now,
            ),
        )
    row = conn.execute("SELECT * FROM defects WHERE id = ?", (defect_id,)).fetchone()
    return _defect_out_from_row(row)


def _defect_out_from_row(row: Any) -> DefectOut:
    regression_data = _load_json(row["regression_list"], [])
    if not isinstance(regression_data, list):
        regression_data = []
    if row["nodeid"]:
        regression_data = list(dict.fromkeys([row["nodeid"], *regression_data]))
    return DefectOut(
        id=row["id"],
        project_id=row["project_id"],
        run_id=row["run_id"],
        nodeid=row["nodeid"],
        title=row["title"],
        severity=row["severity"],
        category=row["category"],
        status=row["status"],
        evidence_md=row["evidence_md"],
        root_cause=row["root_cause"],
        regression_list=regression_data,
        owner=row["owner"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


_DEFECT_CATEGORIES = ("bug", "env_block", "flaky", "spec_gap")
_DEFECT_STATUSES = ("open", "confirmed", "fixed", "closed")


def list_defects(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    category: str = "",
    status: str = "",
) -> list[DefectOut]:
    """列出指定项目的缺陷（最新在前），供 /defects 页面按分类/状态过滤。

    纯读查询：不改写任何记录；非法过滤值以中文错误返回。
    """
    if category and category not in _DEFECT_CATEGORIES:
        raise QawError(
            VALIDATION_ERROR,
            f"缺陷分类必须是以下值之一: {', '.join(_DEFECT_CATEGORIES)}",
            {"category": category},
        )
    if status and status not in _DEFECT_STATUSES:
        raise QawError(
            VALIDATION_ERROR,
            f"缺陷状态必须是以下值之一: {', '.join(_DEFECT_STATUSES)}",
            {"status": status},
        )
    sql = "SELECT * FROM defects WHERE project_id = ?"
    params: list[str] = [project_id]
    if category:
        sql += " AND category = ?"
        params.append(category)
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY updated_at DESC, rowid DESC"
    rows = conn.execute(sql, params).fetchall()
    return [_defect_out_from_row(row) for row in rows]


def get_defect(conn: sqlite3.Connection, defect_id: str) -> DefectOut:
    """按 ID 读取单条缺陷，不存在时抛 NOT_FOUND。"""
    row = conn.execute("SELECT * FROM defects WHERE id = ?", (defect_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"缺陷不存在: {defect_id}", {"defect_id": defect_id})
    return _defect_out_from_row(row)


def export_run_report_md(conn: sqlite3.Connection, run_id: str) -> str:
    """导出指定执行记录的 Markdown 格式测试报告。"""
    run_row = _get_run_row(conn, run_id)
    project_row = conn.execute(
        "SELECT name FROM projects WHERE id = ?",
        (run_row["project_id"],),
    ).fetchone()
    project_name = project_row["name"] if project_row is not None else run_row["project_id"]
    summary_data = _load_json(run_row["summary_json"], {})
    summary = RunSummary.model_validate(summary_data if isinstance(summary_data, dict) else {})
    case_rows = conn.execute(
        "SELECT * FROM run_case_results WHERE run_id = ? ORDER BY id ASC",
        (run_id,),
    ).fetchall()
    lines = [
        f"# 测试报告：{run_row['id']}",
        "",
        "## 基本信息",
        f"- 项目：{project_name}",
        f"- 执行类型：{run_row['run_type']}",
        f"- 环境：{run_row['environment']}",
        f"- 操作人：{run_row['operator']}",
        f"- 状态：{run_row['status']}",
        f"- 创建时间：{run_row['created_at']}",
        f"- 开始时间：{run_row['started_at'] or '-'}",
        f"- 结束时间：{run_row['finished_at'] or '-'}",
        f"- 命令：`{redact_text(run_row['command_text'] or '-')}`",
        "",
        "## 执行汇总",
        "| 总数 | 通过 | 失败 | 跳过 | 错误 | 耗时(ms) |",
        "| --- | --- | --- | --- | --- | --- |",
        (
            f"| {summary.total} | {summary.passed} | {summary.failed} | {summary.skipped} | "
            f"{summary.error} | {summary.duration_ms} |"
        ),
        "",
        "## 逐条结果",
    ]
    if not case_rows:
        lines.append("无逐条用例结果。")
    for index, case_row in enumerate(case_rows, start=1):
        case_result = _parse_case_result(case_row)
        lines.extend(
            [
                f"### {index}. `{case_result.nodeid}`",
                f"- 结果：{case_result.outcome}",
                f"- 耗时：{case_result.duration_ms}ms",
                f"- 失败类型：{case_result.failure_kind or '-'}",
                f"- 错误摘要：{redact_text(case_result.error_summary or '-')}",
                "",
                "#### 断言证据",
                _assertions_table(case_result.assertions_log),
                "",
                "#### HTTP 证据（已脱敏）",
                _http_trace_table(case_result.http_trace),
                "",
            ]
        )
    output = _load_json(run_row["output_json"], {})
    if isinstance(output, dict) and (output.get("fields") or output.get("raw")):
        lines.extend(["## Recipe 输出", "```json", json.dumps(output, ensure_ascii=False, indent=2), "```", ""])
    return redact_text("\n".join(lines).rstrip() + "\n")
