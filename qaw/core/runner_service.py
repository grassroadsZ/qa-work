"""统一执行队列服务：pytest 与 Recipe 任务入队、查询与取消。"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qaw.core import recipe_service
from qaw.core.errors import ADAPTER_ERROR, ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import project_config_from_row
from qaw.core.redact import redact_text
from qaw.models import (
    AssertionTraceItem,
    HttpTraceItem,
    ProjectConfig,
    PytestRunRequest,
    RunCaseResultOut,
    RunDetail,
    RunOut,
    RunOutputPayload,
    RunSummary,
)

_WRITE_MARKERS = frozenset({"write", "stateful"})


def utc_now() -> str:
    """返回统一的 UTC ISO 时间戳。"""
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


def _get_project_row(conn: sqlite3.Connection, project_id: str) -> Any:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"项目不存在: {project_id}", {"project_id": project_id})
    return row


def _get_recipe_row(conn: sqlite3.Connection, project_id: str, recipe_id: str) -> Any:
    row = conn.execute(
        "SELECT * FROM recipes WHERE id = ? AND project_id = ?",
        (recipe_id, project_id),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"Recipe 不存在: {recipe_id}",
            {"project_id": project_id, "recipe_id": recipe_id},
        )
    return row


def _load_adapter(project_row: Any) -> Any:
    """按项目适配器类型延迟加载实现，避免泳道并行时循环导入。"""
    adapter_type = project_row["adapter_type"] or "generic_pytest"
    try:
        if adapter_type == "generic_pytest":
            from qaw.adapters.generic_pytest import GenericPytestAdapter

            return GenericPytestAdapter()
        if adapter_type == "builtin_scaffold":
            from qaw.adapters.builtin_scaffold import BuiltinScaffoldAdapter

            return BuiltinScaffoldAdapter()
        if adapter_type == "testframework":
            from qaw.adapters.plugins.testframework import TestFrameworkAdapter

            return TestFrameworkAdapter()
    except ImportError as exc:
        raise QawError(
            ADAPTER_ERROR,
            f"项目适配器 {adapter_type} 尚未就绪",
            {"adapter_type": adapter_type},
        ) from exc
    raise QawError(
        ADAPTER_ERROR,
        f"未知的项目适配器类型: {adapter_type}",
        {"adapter_type": adapter_type},
    )


def _require_env(config: ProjectConfig, project_id: str, env: str) -> None:
    if env not in config.environments:
        available = "、".join(sorted(config.environments)) or "（未配置）"
        raise QawError(
            ENV_FORBIDDEN,
            f"环境 {env} 未在项目 {project_id} 中声明，可用环境: {available}",
            {"project_id": project_id, "env": env, "available_envs": sorted(config.environments)},
        )


def _has_write_marker(markers: str) -> bool:
    lowered = (markers or "").lower()
    return any(marker in lowered for marker in _WRITE_MARKERS)


def build_pytest_argv(
    project_row: Any,
    *,
    env: str,
    targets: list[str],
    markers: str = "",
) -> list[str]:
    """调用项目适配器构建 pytest argv，供入队审计与 Worker 执行共用。"""
    config = project_config_from_row(project_row)
    adapter = _load_adapter(project_row)
    request = PytestRunRequest(env=env, targets=targets, markers=markers)
    try:
        argv = adapter.build_pytest_command(Path(project_row["root_path"]), config, request)
    except QawError:
        raise
    except Exception as exc:
        raise QawError(
            ADAPTER_ERROR,
            "生成 pytest 命令失败",
            {"project_id": project_row["id"], "error": str(exc)},
        ) from exc
    if not isinstance(argv, list) or not argv:
        raise QawError(
            ADAPTER_ERROR,
            "项目适配器返回了空的 pytest 命令",
            {"project_id": project_row["id"]},
        )
    return [str(part) for part in argv]


def _recipe_param_specs(recipe_row: Any) -> list[dict[str, Any]]:
    try:
        raw = json.loads(recipe_row["params_schema"] or "[]")
    except json.JSONDecodeError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"Recipe 参数定义 JSON 解析失败: {recipe_row['id']}",
            {"error": str(exc)},
        ) from exc
    if isinstance(raw, dict):
        if isinstance(raw.get("params"), list):
            raw = raw["params"]
        elif isinstance(raw.get("properties"), dict):
            required = set(raw.get("required") or [])
            specs: list[dict[str, Any]] = []
            for name, item in raw["properties"].items():
                spec = item if isinstance(item, dict) else {}
                spec_type = spec.get("type", "string")
                if spec_type not in {"string", "number", "integer", "boolean", "array"}:
                    spec_type = "string"
                specs.append(
                    {
                        "name": name,
                        "label": spec.get("label") or spec.get("title") or name,
                        "type": spec_type,
                        "default": spec.get("default"),
                        "required": name in required,
                    }
                )
            return specs
        else:
            return []
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("name")]


def _format_recipe_arg(value: Any, param_type: str) -> str | None:
    if value is None:
        return None
    if param_type == "array":
        if isinstance(value, (list, tuple)):
            return ",".join(str(item) for item in value)
        return str(value)
    if param_type == "boolean":
        return "true" if bool(value) else "false"
    return str(value)


def _recipe_argv_params(recipe_row: Any, params: dict[str, Any]) -> list[str]:
    values: list[str] = []
    for spec in _recipe_param_specs(recipe_row):
        name = str(spec.get("name") or "")
        if not name:
            continue
        raw_value = params.get(name, spec.get("default"))
        formatted = _format_recipe_arg(raw_value, str(spec.get("type") or "string"))
        if formatted is not None:
            values.append(formatted)
    return values


def _resolve_python_bin(root: Path, config: ProjectConfig) -> str:
    python_bin = config.python_bin
    path = Path(python_bin).expanduser()
    if path.is_absolute():
        return str(path)
    candidate = root / path
    if candidate.exists():
        return str(candidate)
    return python_bin


def build_recipe_argv(
    project_row: Any,
    recipe_row: Any,
    params: dict[str, Any],
) -> list[str]:
    """按 Recipe 声明顺序构建 argv。"""
    config = project_config_from_row(project_row)
    root = Path(project_row["root_path"])
    python_bin = _resolve_python_bin(root, config)
    exec_type = recipe_row["exec_type"]
    entrypoint = recipe_row["entrypoint"]
    argv_params = _recipe_argv_params(recipe_row, params)

    if exec_type == "python_script":
        return [python_bin, entrypoint, *argv_params]
    if exec_type == "pytest_nodeid":
        return [python_bin, "-m", "pytest", entrypoint]
    if exec_type == "python_callable":
        module_name, separator, function_name = entrypoint.partition(":")
        if not separator or not module_name or not function_name:
            raise QawError(
                VALIDATION_ERROR,
                f"Recipe {recipe_row['id']} 的 python_callable 入口必须为 module:function",
                {"entrypoint": entrypoint},
            )
        call_code = (
            "import importlib, json, sys; "
            f"module = importlib.import_module({module_name!r}); "
            f"function = getattr(module, {function_name!r}); "
            "result = function(*sys.argv[1:]); "
            "print(json.dumps(result, ensure_ascii=False)) if result is not None else None"
        )
        return [python_bin, "-c", call_code, *argv_params]
    raise QawError(
        VALIDATION_ERROR,
        f"Recipe {recipe_row['id']} 的执行类型不受支持: {exec_type}",
        {"exec_type": exec_type},
    )


def _load_json_object(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _load_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


_SOURCE_MARKER_RE = re.compile(r"来源：需求\s*(\S+)\s*/\s*用例")


def _snake_slug(slug: str) -> str:
    """需求 slug 转生成目标文件名用的 snake 片段（与生成器 _snake 一致）。"""
    return re.sub(r"[^a-z0-9]+", "_", (slug or "").lower()).strip("_")


def _relative_to_root(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _snapshot_target_files(
    root: Path,
    targets: list[str],
    *,
    run_type: str,
    target_ref: str,
    conn: sqlite3.Connection,
    project_id: str,
) -> list[str]:
    """执行涉及的用例文件（项目内相对路径，保序去重）。

    pytest 目标取 ``::`` 前的文件部分；目标是目录时展开其下全部
    ``*.py``（排序后）；recipe 目标取其入口脚本。文件不存在时不列入。
    """
    files: list[str] = []

    def _add_file(path: Path) -> None:
        if path.is_file():
            rel = _relative_to_root(root, path.resolve())
            if rel not in files:
                files.append(rel)

    def _add_target_file(file_part: str) -> None:
        if not file_part:
            return
        raw = Path(file_part)
        path = raw if raw.is_absolute() else root / raw
        if path.is_dir():
            for py_file in sorted(path.rglob("*.py")):
                _add_file(py_file)
        else:
            _add_file(path)

    if run_type == "recipe":
        try:
            recipe_row = _get_recipe_row(conn, project_id, target_ref)
        except QawError:
            recipe_row = None
        if recipe_row is not None:
            entrypoint = str(recipe_row["entrypoint"] or "")
            raw = Path(entrypoint)
            _add_file(raw if raw.is_absolute() else root / raw)
        return files
    for target in targets:
        _add_target_file(str(target).split("::")[0].strip())
    return files


def _snapshot_requirement_slugs(
    conn: sqlite3.Connection,
    project_id: str,
    root: Path,
    targets: list[str],
    files: list[str],
) -> list[str]:
    """从执行目标反查关联需求 slug（保序去重）。

    优先用已采纳草案 spec.notes 里的“来源：需求 <slug> / 用例”标记
    （生成用例采纳时写下，精确）；无标记时，对
    ``tests/requirements/test_<slug>.py`` 形态的目标文件，按需求文档
    列表逐一比对 snake 后的 slug。人工编写、无来源标记的用例查不到
    需求时返回空列表，调用方记 requirement=None，不编造关联。
    """
    slugs: list[str] = []

    def _add(slug: str) -> None:
        slug = (slug or "").strip()
        if slug and slug not in slugs:
            slugs.append(slug)

    # 1. 已采纳草案的来源标记：(目标文件, 函数名) -> slug。
    marker_by_case: dict[tuple[str, str], str] = {}
    try:
        rows = conn.execute(
            """
            SELECT spec_json FROM drafts
            WHERE project_id = ? AND status = 'applied'
              AND draft_type IN ('pytest_case', 'refactor_case')
            """,
            (project_id,),
        ).fetchall()
    except sqlite3.Error:
        rows = []
    for row in rows:
        try:
            spec = json.loads(row["spec_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if not isinstance(spec, dict):
            continue
        match = _SOURCE_MARKER_RE.search(str(spec.get("notes") or ""))
        if not match:
            continue
        target_file = str(spec.get("target_file") or "").strip()
        function_name = str(spec.get("function_name") or "").strip()
        if target_file and function_name:
            marker_by_case[(target_file, function_name)] = match.group(1)
    for target in targets:
        parts = str(target).split("::")
        if len(parts) < 2:
            continue
        slug = marker_by_case.get((parts[0].strip(), parts[-1].strip()))
        if slug:
            _add(slug)
    if slugs:
        return slugs

    # 2. 回退：需求文档目录下的生成文件按 snake(slug) 比对。
    try:
        from qaw.core import requirement_service

        docs = requirement_service.list_requirements(root)
    except Exception:  # noqa: BLE001 - 需求文档读不到时快照只记文件哈希
        docs = []
    by_snake = {_snake_slug(str(doc.slug)): str(doc.slug) for doc in docs}
    for file in files:
        stem = Path(file).stem
        if file.startswith("tests/requirements/") and stem.startswith("test_"):
            slug = by_snake.get(stem[len("test_"):])
            if slug:
                _add(slug)
    return slugs


def build_execution_snapshot(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    run_type: str = "pytest",
    targets: list[str] | None = None,
    target_ref: str = "",
) -> dict[str, Any]:
    """在执行时刻采集一次执行快照（只写、不改旧记录）。

    快照内容：关联需求（slug + 执行时读到的 version；无关联时为 None）、
    执行时各用例文件的内容哈希（sha256，取执行开始时的文件字节）、
    采集时间。调用方把它写进 runs.params_json 的 ``snapshot`` 键，
    不动 ``schema.sql``、不改 ``qaw/models/`` 契约；读回走现有
    ``get_run`` / ``GET /api/agent/runs/{run_id}`` 的 ``params.snapshot``。
    后续改版只产生新快照，历史记录的快照永不回溯修改。
    """
    project_row = _get_project_row(conn, project_id)
    root = Path(str(project_row["root_path"])).expanduser().resolve()
    clean_targets = [str(item).strip() for item in (targets or []) if str(item).strip()]
    files = _snapshot_target_files(
        root,
        clean_targets,
        run_type=run_type,
        target_ref=target_ref,
        conn=conn,
        project_id=project_id,
    )
    case_files: list[dict[str, Any]] = []
    for rel in files:
        path = root / rel
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
        case_files.append({"file": rel, "sha256": digest})
    slugs = _snapshot_requirement_slugs(conn, project_id, root, clean_targets, files)
    requirements: list[dict[str, Any]] = []
    for slug in slugs:
        version: int | None = None
        try:
            from qaw.core import requirement_service

            version = requirement_service.get_requirement(str(root), slug).version
        except Exception:  # noqa: BLE001 - 文档缺失/解析失败时只记 slug
            version = None
        requirements.append({"slug": slug, "version": version})
    return {
        "requirement": requirements[0] if requirements else None,
        "requirements": requirements,
        "case_files": case_files,
        "captured_at": utc_now(),
    }


def _run_out_from_row(row: Any) -> RunOut:
    return RunOut(
        id=row["id"],
        project_id=row["project_id"],
        run_type=row["run_type"],
        target_ref=row["target_ref"],
        environment=row["environment"],
        operator=row["operator"],
        lock_key=row["lock_key"],
        command_text=row["command_text"],
        status=row["status"],
        summary=RunSummary.model_validate(_load_json_object(row["summary_json"])),
        output=RunOutputPayload.model_validate(_load_json_object(row["output_json"])),
        log_path=row["log_path"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


def _run_case_result_from_row(row: Any) -> RunCaseResultOut:
    assertions = [
        AssertionTraceItem.model_validate(item)
        for item in _load_json_list(row["assertions_log"])
        if isinstance(item, dict)
    ]
    http_trace = [
        HttpTraceItem.model_validate(item)
        for item in _load_json_list(row["http_trace_json"])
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


def enqueue_pytest_run(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    env: str,
    targets: list[str],
    markers: str = "",
    operator: str = "local",
) -> RunOut:
    """将 pytest 执行任务写入 runs 队列（由 worker 异步执行）。"""
    project_row = _get_project_row(conn, project_id)
    config = project_config_from_row(project_row)
    _require_env(config, project_id, env)
    markers = markers or ""

    clean_targets = [str(target).strip() for target in (targets or []) if str(target).strip()]
    if not clean_targets:
        raise QawError(
            VALIDATION_ERROR,
            "至少需要 1 个 pytest 执行目标（用例 nodeid 或目录）",
            {"field": "targets"},
        )

    argv = build_pytest_argv(project_row, env=env, targets=clean_targets, markers=markers)
    run_id = _new_id()
    now = utc_now()
    lock_key = f"{project_id}:{env}:write" if _has_write_marker(markers) else None
    params = {"targets": clean_targets, "markers": markers}
    with conn:
        conn.execute(
            """
            INSERT INTO runs (
                id, project_id, run_type, target_ref, environment, operator, lock_key,
                params_json, command_text, status, summary_json, output_json, created_at
            ) VALUES (?, ?, 'pytest', ?, ?, ?, ?, ?, ?, 'queued', '{}', '{}', ?)
            """,
            (
                run_id,
                project_id,
                ", ".join(clean_targets),
                env,
                operator,
                lock_key,
                json.dumps(params, ensure_ascii=False),
                redact_text(shlex.join(argv)),
                now,
            ),
        )
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _run_out_from_row(row)


def enqueue_recipe_run(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    recipe_id: str,
    env: str,
    params: dict[str, Any],
    operator: str = "local",
    confirmed: bool = False,
) -> RunOut:
    """校验参数和危险操作确认后，将 Recipe 造数/工具任务写入 runs 队列。"""
    project_row = _get_project_row(conn, project_id)
    config = project_config_from_row(project_row)
    _require_env(config, project_id, env)
    recipe_row = _get_recipe_row(conn, project_id, recipe_id)

    clean_params = recipe_service.validate_recipe_params(conn, project_id, recipe_id, env, params)
    if not isinstance(clean_params, dict):
        clean_params = dict(params)

    if config.environments[env].allow_write is False:
        raise QawError(
            ENV_FORBIDDEN,
            f"环境 {env} 禁止写操作与 Recipe 执行",
            {"project_id": project_id, "env": env, "recipe_id": recipe_id},
        )

    if bool(recipe_row["is_dangerous"]) and not confirmed:
        raise QawError(
            VALIDATION_ERROR,
            f"Recipe「{recipe_row['name']}」属于危险操作，请确认后重试（confirmed=true）",
            {"project_id": project_id, "recipe_id": recipe_id, "field": "confirmed"},
        )

    argv = build_recipe_argv(project_row, recipe_row, clean_params)
    run_id = _new_id()
    now = utc_now()
    storage_params = {"recipe_id": recipe_id, "params": clean_params}
    with conn:
        conn.execute(
            """
            INSERT INTO runs (
                id, project_id, run_type, target_ref, environment, operator, lock_key,
                params_json, command_text, status, summary_json, output_json, created_at
            ) VALUES (?, ?, 'recipe', ?, ?, ?, ?, ?, ?, 'queued', '{}', '{}', ?)
            """,
            (
                run_id,
                project_id,
                recipe_id,
                env,
                operator,
                f"{project_id}:{env}:write",
                json.dumps(storage_params, ensure_ascii=False),
                redact_text(shlex.join(argv)),
                now,
            ),
        )
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _run_out_from_row(row)


def get_run(conn: sqlite3.Connection, run_id: str) -> RunDetail:
    """查询单次执行详情、汇总统计与逐条断言轨迹。"""
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"执行记录不存在: {run_id}", {"run_id": run_id})
    case_rows = conn.execute(
        "SELECT * FROM run_case_results WHERE run_id = ? ORDER BY id ASC",
        (run_id,),
    ).fetchall()
    base = _run_out_from_row(row)
    return RunDetail(
        **base.model_dump(),
        params=_load_json_object(row["params_json"]),
        case_results=[_run_case_result_from_row(case_row) for case_row in case_rows],
    )


def list_runs(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    limit: int = 30,
) -> list[RunOut]:
    """按创建时间倒序列出执行历史。"""
    if limit < 0:
        raise QawError(VALIDATION_ERROR, "limit 必须大于或等于 0", {"field": "limit"})
    rows = conn.execute(
        "SELECT * FROM runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
        (project_id, limit),
    ).fetchall()
    return [_run_out_from_row(row) for row in rows]


def cancel_run(conn: sqlite3.Connection, run_id: str) -> RunOut:
    """取消排队中或运行中的任务。"""
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"执行记录不存在: {run_id}", {"run_id": run_id})
    if row["status"] not in {"queued", "running"}:
        raise QawError(
            VALIDATION_ERROR,
            f"任务已结束（{row['status']}），无法取消",
            {"run_id": run_id, "status": row["status"]},
        )
    with conn:
        updated = conn.execute(
            """
            UPDATE runs SET status = 'cancelled', finished_at = ?
            WHERE id = ? AND status IN ('queued', 'running')
            """,
            (utc_now(), run_id),
        )
    if updated.rowcount != 1:
        current = conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
        current_status = current["status"] if current is not None else "missing"
        raise QawError(
            VALIDATION_ERROR,
            f"任务已结束（{current_status}），无法取消",
            {"run_id": run_id, "status": current_status},
        )
    updated = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _run_out_from_row(updated)
