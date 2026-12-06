"""用例语义索引与项目能力目录服务。"""

from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from qaw.adapters.generic_pytest import GenericPytestAdapter, iter_case_files, load_module_catalog
from qaw.core.errors import ADAPTER_ERROR, NOT_FOUND, QawError
from qaw.core.project_service import get_project
from qaw.models import (
    CapabilityOut,
    CaseAssertion,
    CaseDetail,
    CaseItem,
    PagedCases,
    ProjectConfig,
    SyncIndexResult,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _json_list(value: str | None) -> list[Any]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return parsed if isinstance(parsed, list) else []


def _case_from_row(row: sqlite3.Row) -> CaseItem:
    assertions = []
    for item in _json_list(row["assertions_json"]):
        if isinstance(item, dict) and "expr" in item:
            assertions.append(
                CaseAssertion(
                    expr=str(item["expr"]),
                    message=str(item.get("message", "")),
                )
            )
    return CaseItem(
        id=row["id"],
        project_id=row["project_id"],
        nodeid=row["nodeid"],
        file_path=row["file_path"],
        line_no=row["line_no"],
        module_path=row["module_path"],
        module_label=row["module_label"],
        title=row["title"],
        expected=row["expected"],
        notes=row["notes"],
        markers=_json_list(row["markers_json"]),
        fixtures=_json_list(row["fixtures_json"]),
        called_methods=_json_list(row["called_methods"]),
        assertions=assertions,
        linked_endpoints=_json_list(row["linked_endpoints"]),
        file_sha256=row["file_sha256"],
        last_status=row["last_status"],
        flaky_score=row["flaky_score"],
        updated_at=row["updated_at"],
    )


def _capability_from_row(row: sqlite3.Row) -> CapabilityOut:
    return CapabilityOut(
        id=row["id"],
        project_id=row["project_id"],
        kind=row["kind"],
        module_name=row["module_name"],
        symbol_name=row["symbol_name"],
        signature=row["signature"],
        summary=row["summary"],
        file_path=row["file_path"],
        line_no=row["line_no"],
        is_write_op=bool(row["is_write_op"]),
        updated_at=row["updated_at"],
    )


def _pick_adapter(config: ProjectConfig):
    if config.adapter == "generic_pytest":
        return GenericPytestAdapter()
    if config.adapter == "builtin_scaffold":
        from qaw.adapters.builtin_scaffold import BuiltinScaffoldAdapter

        return BuiltinScaffoldAdapter()
    if config.adapter == "testframework":
        from qaw.adapters.plugins.testframework import TestFrameworkAdapter

        return TestFrameworkAdapter()
    raise QawError(
        ADAPTER_ERROR,
        f"适配器尚未实现: {config.adapter}",
        {"adapter": config.adapter},
    )


def _upsert_case(conn: sqlite3.Connection, item: CaseItem) -> None:
    conn.execute(
        """
        INSERT INTO case_items (
            id, project_id, nodeid, file_path, line_no, module_path, module_label,
            title, expected, notes, markers_json, fixtures_json, called_methods,
            assertions_json, linked_endpoints, file_sha256, last_status, flaky_score, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nodeid = excluded.nodeid,
            file_path = excluded.file_path,
            line_no = excluded.line_no,
            module_path = excluded.module_path,
            module_label = excluded.module_label,
            title = excluded.title,
            expected = excluded.expected,
            notes = excluded.notes,
            markers_json = excluded.markers_json,
            fixtures_json = excluded.fixtures_json,
            called_methods = excluded.called_methods,
            assertions_json = excluded.assertions_json,
            linked_endpoints = excluded.linked_endpoints,
            file_sha256 = excluded.file_sha256,
            updated_at = excluded.updated_at
        """,
        (
            item.id,
            item.project_id,
            item.nodeid,
            item.file_path,
            item.line_no,
            item.module_path,
            item.module_label,
            item.title,
            item.expected,
            item.notes,
            json.dumps(item.markers, ensure_ascii=False),
            json.dumps(item.fixtures, ensure_ascii=False),
            json.dumps(item.called_methods, ensure_ascii=False),
            json.dumps(
                [assertion.model_dump(mode="json") for assertion in item.assertions],
                ensure_ascii=False,
            ),
            json.dumps(item.linked_endpoints, ensure_ascii=False),
            item.file_sha256,
            item.last_status,
            item.flaky_score,
            item.updated_at,
        ),
    )


def _capability_values(item: CapabilityOut) -> tuple[Any, ...]:
    return (
        item.id,
        item.project_id,
        item.kind,
        item.module_name,
        item.symbol_name,
        item.signature,
        item.summary,
        item.file_path,
        item.line_no,
        int(item.is_write_op),
    )


def _upsert_capability(conn: sqlite3.Connection, item: CapabilityOut) -> None:
    conn.execute(
        """
        INSERT INTO capabilities (
            id, project_id, kind, module_name, symbol_name, signature,
            summary, file_path, line_no, is_write_op, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            kind = excluded.kind,
            module_name = excluded.module_name,
            symbol_name = excluded.symbol_name,
            signature = excluded.signature,
            summary = excluded.summary,
            file_path = excluded.file_path,
            line_no = excluded.line_no,
            is_write_op = excluded.is_write_op,
            updated_at = excluded.updated_at
        """,
        (*_capability_values(item), item.updated_at),
    )


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prepare_case_sync(
    conn: sqlite3.Connection,
    project_id: str,
    root: Path,
    config: ProjectConfig,
    *,
    full: bool,
    adapter: GenericPytestAdapter,
) -> tuple[int, dict[str, list[CaseItem]], dict[str, dict[str, str]], set[str]]:
    rows = conn.execute(
        "SELECT id, file_path, file_sha256 FROM case_items WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    existing_by_file: dict[str, dict[str, str]] = {}
    for row in rows:
        existing_by_file.setdefault(row["file_path"], {})[row["id"]] = row["file_sha256"]

    known_hashes = {} if full else {
        file_path: next(iter(hashes.values()))
        for file_path, hashes in existing_by_file.items()
        if hashes
    }
    current_files = {
        path.resolve().relative_to(root.resolve()).as_posix()
        for path in iter_case_files(root, config)
    }
    scanned_files = len(current_files)
    parsed_cases = adapter.scan_cases(root, config, known_hashes)
    parsed_by_file: dict[str, list[CaseItem]] = {}
    for item in parsed_cases:
        parsed_by_file.setdefault(item.file_path, []).append(item)
    for file_path in current_files:
        if file_path in parsed_by_file:
            continue
        current_hash = _file_sha256(root / file_path)
        if known_hashes.get(file_path) != current_hash:
            parsed_by_file[file_path] = []

    removed_files = set(existing_by_file) - current_files
    return scanned_files, parsed_by_file, existing_by_file, removed_files


def _apply_case_sync(
    conn: sqlite3.Connection,
    project_id: str,
    parsed_by_file: dict[str, list[CaseItem]],
    existing_by_file: dict[str, dict[str, str]],
    removed_files: set[str],
) -> tuple[int, int]:
    removed_cases = 0
    for file_path in sorted(removed_files):
        cursor = conn.execute(
            "DELETE FROM case_items WHERE project_id = ? AND file_path = ?",
            (project_id, file_path),
        )
        removed_cases += cursor.rowcount

    for file_path, items in parsed_by_file.items():
        current_ids = {item.id for item in items}
        stale_ids = set(existing_by_file.get(file_path, {})) - current_ids
        for case_id in stale_ids:
            cursor = conn.execute(
                "DELETE FROM case_items WHERE project_id = ? AND id = ?",
                (project_id, case_id),
            )
            removed_cases += cursor.rowcount
        for item in items:
            _upsert_case(conn, item)

    upserted_cases = sum(len(items) for items in parsed_by_file.values())
    return upserted_cases, removed_cases


def _sync_capabilities(
    conn: sqlite3.Connection,
    project_id: str,
    capabilities: list[CapabilityOut],
) -> int:
    rows = conn.execute(
        """
        SELECT id, project_id, kind, module_name, symbol_name, signature,
               summary, file_path, line_no, is_write_op, updated_at
        FROM capabilities WHERE project_id = ?
        """,
        (project_id,),
    ).fetchall()
    existing = {row["id"]: _capability_values(_capability_from_row(row)) for row in rows}
    upserted = 0
    for item in capabilities:
        values = _capability_values(item)
        if existing.get(item.id) == values:
            continue
        _upsert_capability(conn, item)
        upserted += 1
    return upserted


def sync_project_index(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    full: bool = False,
) -> SyncIndexResult:
    """触发 AST 增量（或全量）扫描用例与能力目录并更新 SQLite。"""
    project = get_project(conn, project_id)
    config = project.config
    root = Path(project.root_path).expanduser().resolve()
    if not root.is_dir():
        raise QawError(
            ADAPTER_ERROR,
            f"项目路径不存在: {root}",
            {"project_id": project_id},
        )
    adapter = _pick_adapter(config)
    started = time.monotonic()
    capabilities = adapter.scan_capabilities(root, config)
    scanned_files, parsed_by_file, existing_by_file, removed_files = _prepare_case_sync(
        conn,
        project_id,
        root,
        config,
        full=full,
        adapter=adapter,
    )
    with conn:
        upserted_cases, removed_cases = _apply_case_sync(
            conn,
            project_id,
            parsed_by_file,
            existing_by_file,
            removed_files,
        )
        upserted_capabilities = _sync_capabilities(conn, project_id, capabilities)
        conn.execute(
            "UPDATE projects SET last_synced_at = ? WHERE id = ?",
            (_now(), project_id),
        )
    return SyncIndexResult(
        project_id=project_id,
        scanned_files=scanned_files,
        upserted_cases=upserted_cases,
        removed_cases=removed_cases,
        upserted_capabilities=upserted_capabilities,
        duration_ms=int((time.monotonic() - started) * 1000),
    )


def get_case_module_tree(conn: sqlite3.Connection, project_id: str) -> list[dict[str, Any]]:
    """按完整项目索引汇总目录树与子树用例数，并复用中文目录映射。"""
    project = get_project(conn, project_id)
    catalog = load_module_catalog(Path(project.root_path), project.config)
    rows = conn.execute(
        """
        SELECT module_path, MAX(module_label) AS module_label, COUNT(*) AS case_count
        FROM case_items WHERE project_id = ? GROUP BY module_path ORDER BY module_path
        """,
        (project_id,),
    ).fetchall()
    tree: list[dict[str, Any]] = []
    nodes: dict[str, dict[str, Any]] = {}
    for row in rows:
        parts = PurePosixPath(row["module_path"]).parts
        children = tree
        for depth in range(1, len(parts) + 1):
            path = "/".join(parts[:depth])
            if path not in nodes:
                label = catalog.get(path) or (
                    row["module_label"] if path == row["module_path"] else ""
                ) or parts[depth - 1]
                nodes[path] = {"path": path, "label": label, "count": 0, "children": []}
                children.append(nodes[path])
            node = nodes[path]
            node["count"] += row["case_count"]
            children = node["children"]
    return tree


def search_cases(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    q: str = "",
    module: str = "",
    marker: str = "",
    status: str = "",
    limit: int = 50,
    offset: int = 0,
) -> PagedCases:
    """按语义关键词、模块、marker 和执行状态分页检索用例卡片。"""
    if limit < 1 or offset < 0:
        raise QawError(
            "VALIDATION_ERROR",
            "分页参数无效",
            {"limit": limit, "offset": offset},
        )
    clauses = ["project_id = ?"]
    values: list[Any] = [project_id]
    if q.strip():
        pattern = f"%{q.strip()}%"
        clauses.append(
            """
            (
                title LIKE ? OR expected LIKE ? OR notes LIKE ? OR nodeid LIKE ?
                OR module_label LIKE ? OR called_methods LIKE ?
            )
            """
        )
        values.extend([pattern] * 6)
    if module.strip():
        clauses.append("(module_path = ? OR module_path LIKE ?)")
        values.extend([module.strip(), f"{module.strip()}/%"])
    if marker.strip():
        clauses.append("markers_json LIKE ?")
        values.append(f'%"{marker.strip()}"%')
    if status.strip():
        clauses.append("last_status = ?")
        values.append(status.strip())
    where = " AND ".join(f"({clause.strip()})" for clause in clauses)
    total = conn.execute(
        f"SELECT COUNT(*) FROM case_items WHERE {where}",
        values,
    ).fetchone()[0]
    rows = conn.execute(
        f"""
        SELECT * FROM case_items
        WHERE {where}
        ORDER BY file_path, line_no, id
        LIMIT ? OFFSET ?
        """,
        [*values, limit, offset],
    ).fetchall()
    return PagedCases(total=total, items=[_case_from_row(row) for row in rows])


def _source_snippet(root: Path, file_path: str, line_no: int) -> str:
    path = root / file_path
    if not path.is_file():
        return ""
    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=file_path)
    except SyntaxError:
        return "\n".join(source.splitlines()[max(0, line_no - 1) : line_no + 20])
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno == line_no:
            start = min(
                [node.lineno, *[decorator.lineno for decorator in node.decorator_list]],
            )
            end = getattr(node, "end_lineno", None) or node.lineno
            return "\n".join(source.splitlines()[start - 1 : end])
    return "\n".join(source.splitlines()[max(0, line_no - 1) : line_no + 20])


def get_case_detail(
    conn: sqlite3.Connection,
    project_id: str,
    case_id: str,
) -> CaseDetail:
    """获取单条用例语义卡片与源码片段。"""
    row = conn.execute(
        "SELECT * FROM case_items WHERE project_id = ? AND id = ?",
        (project_id, case_id),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"用例不存在: {case_id}",
            {"project_id": project_id, "case_id": case_id},
        )
    project = conn.execute(
        "SELECT root_path FROM projects WHERE id = ?",
        (project_id,),
    ).fetchone()
    snippet = ""
    if project is not None:
        snippet = _source_snippet(
            Path(project["root_path"]).expanduser().resolve(),
            row["file_path"],
            row["line_no"],
        )
    item = _case_from_row(row)
    return CaseDetail(**item.model_dump(), source_snippet=snippet)


def list_capabilities(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    q: str = "",
    kind: str = "",
) -> list[CapabilityOut]:
    """查询项目已有的 service/api/helper/fixture 能力目录。"""
    clauses = ["project_id = ?"]
    values: list[Any] = [project_id]
    if q.strip():
        pattern = f"%{q.strip()}%"
        clauses.append(
            "(symbol_name LIKE ? OR module_name LIKE ? OR signature LIKE ? OR summary LIKE ?)"
        )
        values.extend([pattern] * 4)
    if kind.strip():
        clauses.append("kind = ?")
        values.append(kind.strip())
    rows = conn.execute(
        f"""
        SELECT * FROM capabilities
        WHERE {' AND '.join(clauses)}
        ORDER BY module_name, symbol_name, id
        """,
        values,
    ).fetchall()
    return [_capability_from_row(row) for row in rows]
