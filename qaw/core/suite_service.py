"""无代码编排套件（suites）服务：CRUD 与按序执行。

Phase 2B 2.4 实现范围：

- 套件 CRUD 落在 ``suites`` 表（字段见 ``qaw/db/schema.sql`` §9），
  步骤 ``steps_json`` 为列表，每步一种由任务契约定的写法：
  ``{"kind": "recipe", "recipe_id": "...", "params": {...}}`` 或
  ``{"kind": "pytest", "target": "<nodeid 或目录>", "name": "可选显示名"}``；
  为兼容 DESIGN §11.4 的旧写法，也接受
  ``{"type": "recipe"/"pytest", "ref": "...", "params": {...},
  "stop_on_fail": true}``，入库前统一归一化为前一种写法。
- 校验：步骤非空、每步结构合法、recipe 必须存在于同一项目且参数
  通过 ``recipe_service.validate_recipe_params``（含环境白名单、
  必填与类型/枚举校验），pytest 步骤的 target 非空。
- 执行只通过 ``runner_service`` 入队，不直接写目标仓库、不跑子进程。

顺序执行策略（见 ``run_suite`` 注释）：
``worker.py`` 没有“同步执行指定 run_id”的入口，
``Worker.run_once()`` 只按 FIFO 领取队列头的下一个任务；因此本服务
默认只做“入队 + 轮询 ``get_run`` 直到终态再入队下一步”，由外部
Worker（Web 控制台后台 Worker 或 ``qaw worker``）真正执行任务。
调用方如需在没有后台 Worker 的进程里同步跑完套件，可传 ``drive``
回调（例如 ``Worker(db_path).run_once``，CLI 就是这么做的），
服务在每次轮询前调用它推进队列；``drive`` 抛错不中断轮询，
最终由超时统一报错。
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from qaw.core import recipe_service, runner_service
from qaw.core.errors import ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import get_project

_TERMINAL_STATUSES = frozenset({"passed", "failed", "cancelled", "error"})
_STEP_KINDS = ("recipe", "pytest")
_REQUIREMENT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class SuiteOut(BaseModel):
    """套件出参：steps 已归一化为 kind/recipe_id/target 写法。"""

    id: str
    project_id: str
    name: str
    description: str = ""
    environment: str
    steps: list[dict[str, Any]] = Field(default_factory=list)
    created_by: str = "local"
    updated_at: str
    requirement_slug: str = ""


class SuiteStepResult(BaseModel):
    """套件单步执行结果：run_id 指向 /runs/<id> 的执行记录。"""

    index: int
    kind: str
    name: str = ""
    ref: str = ""
    run_id: str | None = None
    status: str = ""
    error: str = ""


class SuiteRunResult(BaseModel):
    """套件整轮执行汇总：失败步骤后停止，status 即为 failed。"""

    suite_id: str
    project_id: str
    status: str = "passed"
    total_steps: int = 0
    passed_steps: int = 0
    steps: list[SuiteStepResult] = Field(default_factory=list)
    failed_step_index: int | None = None
    message: str = ""
    requirement_slug: str = ""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return f"suite-{uuid.uuid4().hex[:12]}"


def _ensure_requirement_column(conn: sqlite3.Connection) -> None:
    """保证 suites 表有 requirement_slug 列（运行期补列，不动 schema.sql 基线）。

    套件归属需求（一个需求可有多个场景套件），归属只存 slug 字符串，
    不校验需求文档是否存在——套件可以先于需求文档创建，追溯矩阵只把
    能对应上已有需求文档的套件归入行，归属不上时列为“未归属需求的套件”。
    """
    try:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(suites)").fetchall()}
    except sqlite3.OperationalError:
        return
    if "requirement_slug" not in columns:
        with conn:
            conn.execute(
                "ALTER TABLE suites ADD COLUMN requirement_slug TEXT NOT NULL DEFAULT ''"
            )


def _validate_requirement_slug(value: str) -> str:
    slug = (value or "").strip()
    if slug and not _REQUIREMENT_SLUG_RE.match(slug):
        raise QawError(
            VALIDATION_ERROR,
            f"套件归属需求 slug 格式不正确（只允许小写字母、数字、中划线）: {value}",
            {"requirement_slug": value},
        )
    return slug


def _suite_from_row(row: sqlite3.Row) -> SuiteOut:
    try:
        steps = json.loads(row["steps_json"] or "[]")
    except json.JSONDecodeError:
        steps = []
    try:
        requirement_slug = row["requirement_slug"] or ""
    except (IndexError, KeyError):
        requirement_slug = ""
    return SuiteOut(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        description=row["description"] or "",
        environment=row["environment"],
        steps=steps if isinstance(steps, list) else [],
        created_by=row["created_by"] or "local",
        updated_at=row["updated_at"],
        requirement_slug=requirement_slug,
    )


def _load_suite(conn: sqlite3.Connection, suite_id: str) -> SuiteOut:
    _ensure_requirement_column(conn)
    row = conn.execute("SELECT * FROM suites WHERE id = ?", (suite_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"套件不存在: {suite_id}", {"suite_id": suite_id})
    return _suite_from_row(row)


def _normalize_step(raw: Any, index: int) -> dict[str, Any]:
    """把单步归一化为 kind/recipe_id/target 写法，不合法时抛中文校验错。"""
    label = f"第 {index + 1} 步"
    if not isinstance(raw, dict):
        raise QawError(VALIDATION_ERROR, f"{label}必须是 JSON 对象", {"step_index": index})
    kind = str(raw.get("kind") or raw.get("type") or "").strip()
    if kind not in _STEP_KINDS:
        raise QawError(
            VALIDATION_ERROR,
            f"{label}的类型无效: {kind or '（空）'}，合法值: recipe / pytest",
            {"step_index": index, "kind": kind},
        )
    params = raw.get("params") or {}
    if not isinstance(params, dict):
        raise QawError(
            VALIDATION_ERROR,
            f"{label}的 params 必须是 JSON 对象",
            {"step_index": index},
        )
    stop_on_fail = raw.get("stop_on_fail", True)
    if not isinstance(stop_on_fail, bool):
        raise QawError(
            VALIDATION_ERROR,
            f"{label}的 stop_on_fail 必须是布尔值",
            {"step_index": index},
        )
    if kind == "recipe":
        recipe_id = str(raw.get("recipe_id") or raw.get("ref") or "").strip()
        if not recipe_id:
            raise QawError(
                VALIDATION_ERROR,
                f"{label}缺少 recipe_id",
                {"step_index": index},
            )
        return {
            "kind": "recipe",
            "recipe_id": recipe_id,
            "params": dict(params),
            "name": str(raw.get("name") or recipe_id),
            "stop_on_fail": stop_on_fail,
        }
    target = str(raw.get("target") or raw.get("ref") or "").strip()
    if not target:
        raise QawError(
            VALIDATION_ERROR,
            f"{label}缺少 pytest 执行目标 target",
            {"step_index": index},
        )
    return {
        "kind": "pytest",
        "target": target,
        "params": dict(params),
        "name": str(raw.get("name") or target),
        "stop_on_fail": stop_on_fail,
    }


def validate_steps(
    conn: sqlite3.Connection,
    project_id: str,
    environment: str,
    steps: Any,
) -> list[dict[str, Any]]:
    """校验并归一化步骤列表：空步骤、未知 kind、缺失字段、不存在的
    recipe、recipe 参数/环境不合法时均抛 QawError。返回归一化后的步骤。"""
    if not isinstance(steps, list) or not steps:
        raise QawError(VALIDATION_ERROR, "套件至少需要 1 个步骤", {"field": "steps"})
    normalized = [_normalize_step(raw, index) for index, raw in enumerate(steps)]
    for step in normalized:
        if step["kind"] != "recipe":
            continue
        # 校验 recipe 存在、环境白名单与参数 Schema，并用补齐默认值后的
        # 干净参数替换原 params，保证执行时与单跑 recipe 的校验一致。
        step["params"] = recipe_service.validate_recipe_params(
            conn,
            project_id,
            step["recipe_id"],
            environment,
            step["params"],
        )
    return normalized


def _require_env(project_id: str, environment: str, env_names: list[str]) -> None:
    if environment not in env_names:
        available = "、".join(sorted(env_names)) or "（未配置）"
        raise QawError(
            ENV_FORBIDDEN,
            f"环境 {environment} 未在项目 {project_id} 中声明，可用环境: {available}",
            {"project_id": project_id, "env": environment, "available_envs": sorted(env_names)},
        )


def create_suite(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    name: str,
    description: str = "",
    environment: str,
    steps: Any,
    created_by: str = "local",
    requirement_slug: str = "",
) -> SuiteOut:
    """校验项目、环境与步骤后创建套件。"""
    project = get_project(conn, project_id)
    clean_name = (name or "").strip()
    if not clean_name:
        raise QawError(VALIDATION_ERROR, "套件名称不能为空", {"field": "name"})
    clean_requirement = _validate_requirement_slug(requirement_slug)
    _require_env(project_id, environment, list(project.config.environments.keys()))
    normalized = validate_steps(conn, project_id, environment, steps)
    suite_id = _new_id()
    now = _now()
    _ensure_requirement_column(conn)
    with conn:
        conn.execute(
            """
            INSERT INTO suites (
                id, project_id, name, description, environment,
                steps_json, created_by, updated_at, requirement_slug
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                suite_id,
                project_id,
                clean_name,
                description or "",
                environment,
                json.dumps(normalized, ensure_ascii=False),
                created_by,
                now,
                clean_requirement,
            ),
        )
    return _load_suite(conn, suite_id)


def list_suites(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    requirement_slug: str | None = None,
) -> list[SuiteOut]:
    """列出指定项目的套件（最新更新在前）。

    ``requirement_slug`` 非空时只返回归属该需求的套件；不传则返回全部。
    """
    get_project(conn, project_id)
    _ensure_requirement_column(conn)
    if requirement_slug:
        clean_requirement = _validate_requirement_slug(requirement_slug)
        rows = conn.execute(
            """
            SELECT * FROM suites
            WHERE project_id = ? AND requirement_slug = ?
            ORDER BY updated_at DESC, id
            """,
            (project_id, clean_requirement),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM suites WHERE project_id = ? ORDER BY updated_at DESC, id",
            (project_id,),
        ).fetchall()
    return [_suite_from_row(row) for row in rows]


def get_suite(conn: sqlite3.Connection, suite_id: str) -> SuiteOut:
    """按 ID 读取套件，不存在时抛 NOT_FOUND。"""
    return _load_suite(conn, suite_id)


def update_suite(
    conn: sqlite3.Connection,
    suite_id: str,
    *,
    name: str | None = None,
    description: str | None = None,
    environment: str | None = None,
    steps: Any = None,
    requirement_slug: str | None = None,
) -> SuiteOut:
    """更新套件：只更新传入的字段；改 steps 或 environment 时重新校验。

    ``requirement_slug`` 为 None 时不改归属，传空字符串时清除归属。
    """
    suite = _load_suite(conn, suite_id)
    clean_name = suite.name
    if name is not None:
        clean_name = (name or "").strip()
        if not clean_name:
            raise QawError(VALIDATION_ERROR, "套件名称不能为空", {"field": "name"})
    clean_env = suite.environment
    if environment is not None:
        project = get_project(conn, suite.project_id)
        _require_env(suite.project_id, environment, list(project.config.environments.keys()))
        clean_env = environment
    normalized = suite.steps
    if steps is not None:
        normalized = validate_steps(conn, suite.project_id, clean_env, steps)
    clean_requirement = suite.requirement_slug
    if requirement_slug is not None:
        clean_requirement = _validate_requirement_slug(requirement_slug)
    _ensure_requirement_column(conn)
    with conn:
        conn.execute(
            """
            UPDATE suites
            SET name = ?, description = ?, environment = ?, steps_json = ?,
                updated_at = ?, requirement_slug = ?
            WHERE id = ?
            """,
            (
                clean_name,
                suite.description if description is None else description,
                clean_env,
                json.dumps(normalized, ensure_ascii=False),
                _now(),
                clean_requirement,
                suite_id,
            ),
        )
    return _load_suite(conn, suite_id)


def delete_suite(conn: sqlite3.Connection, suite_id: str) -> None:
    """删除套件（不删已产生的 runs 执行记录）。"""
    _load_suite(conn, suite_id)
    with conn:
        conn.execute("DELETE FROM suites WHERE id = ?", (suite_id,))


def _wait_for_run(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    timeout_seconds: float,
    poll_interval: float,
    drive: Callable[[], bool] | None,
) -> tuple[str, str]:
    """轮询单个 run 直到终态，返回 (status, error)。

    顺序执行的唯一同步点：上一步未到终态（passed/failed/cancelled/
    error）前，调用方绝不入队下一步。``drive`` 每次轮询前被调用一次，
    用于在没有后台 Worker 的进程里推进队列；无 ``drive`` 时完全依赖
    外部 Worker，超时则返回 error 而非挂死。
    """
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    last_status = "queued"
    while True:
        if drive is not None:
            try:
                drive()
            except Exception:  # noqa: BLE001, S110 - 驱动队列失败不直接中断：继续轮询，超时后统一报超时错误，避免一次瞬时失败就误判整步失败。
                pass
        try:
            detail = runner_service.get_run(conn, run_id)
        except QawError as exc:
            return "error", f"执行记录丢失: {exc.message}"
        last_status = detail.status
        if last_status in _TERMINAL_STATUSES:
            return last_status, ""
        if time.monotonic() >= deadline:
            return (
                "error",
                (
                    f"等待执行结果超时（{timeout_seconds:g} 秒），run 仍为 {last_status}；"
                    "请确认 Worker 正在运行（qaw worker 或 Web 控制台后台 Worker）"
                ),
            )
        time.sleep(poll_interval)


def _failed_result(
    suite: SuiteOut,
    results: list[SuiteStepResult],
    failed_step_index: int,
    message: str,
) -> SuiteRunResult:
    return SuiteRunResult(
        suite_id=suite.id,
        project_id=suite.project_id,
        status="failed",
        total_steps=len(suite.steps),
        passed_steps=sum(1 for item in results if item.status == "passed"),
        steps=results,
        failed_step_index=failed_step_index,
        message=message,
        requirement_slug=suite.requirement_slug,
    )


def run_suite(
    conn: sqlite3.Connection,
    suite_id: str,
    operator: str = "local",
    *,
    timeout_seconds: float = 120.0,
    poll_interval: float = 0.25,
    drive: Callable[[], bool] | None = None,
    confirmed: bool = False,
) -> SuiteRunResult:
    """按序执行套件：每步经 runner 入队，等上一步到终态再入队下一步。

    失败步骤（入队失败、执行 failed/error/cancelled、等待超时）后，
    若该步 ``stop_on_fail`` 为 True 则立即停止并返回 failed 汇总；
    为 False 则继续执行后续步骤，但整轮汇总仍为 failed。
    危险 Recipe 步骤需调用方传 ``confirmed=True``，否则入队失败。
    本函数只入队与轮询，不直接执行命令、不写目标仓库。
    """
    suite = _load_suite(conn, suite_id)
    # 执行前重新校验：创建后 recipe 可能被删除或改了参数 Schema。
    steps = validate_steps(conn, suite.project_id, suite.environment, suite.steps)
    results: list[SuiteStepResult] = []
    first_failed_index: int | None = None
    for index, step in enumerate(steps):
        ref = step["recipe_id"] if step["kind"] == "recipe" else step["target"]
        try:
            if step["kind"] == "recipe":
                run = runner_service.enqueue_recipe_run(
                    conn,
                    suite.project_id,
                    recipe_id=step["recipe_id"],
                    env=suite.environment,
                    params=step["params"],
                    operator=operator,
                    confirmed=confirmed,
                )
            else:
                markers = step["params"].get("markers") if step["params"] else ""
                run = runner_service.enqueue_pytest_run(
                    conn,
                    suite.project_id,
                    env=suite.environment,
                    targets=[step["target"]],
                    markers=str(markers or ""),
                    operator=operator,
                )
        except QawError as exc:
            results.append(
                SuiteStepResult(
                    index=index,
                    kind=step["kind"],
                    name=step["name"],
                    ref=ref,
                    run_id=None,
                    status="error",
                    error=exc.message,
                )
            )
            if first_failed_index is None:
                first_failed_index = index
            if step["stop_on_fail"]:
                return _failed_result(
                    suite,
                    results,
                    index,
                    f"第 {index + 1} 步「{step['name']}」入队失败: {exc.message}",
                )
            continue
        status, error = _wait_for_run(
            conn,
            run.id,
            timeout_seconds=timeout_seconds,
            poll_interval=poll_interval,
            drive=drive,
        )
        results.append(
            SuiteStepResult(
                index=index,
                kind=step["kind"],
                name=step["name"],
                ref=ref,
                run_id=run.id,
                status=status,
                error=error,
            )
        )
        if status != "passed":
            if first_failed_index is None:
                first_failed_index = index
            if step["stop_on_fail"]:
                return _failed_result(
                    suite,
                    results,
                    index,
                    f"第 {index + 1} 步「{step['name']}」执行结果为 {status}，套件已停止"
                    + (f"：{error}" if error else ""),
                )
    if first_failed_index is not None:
        return _failed_result(
            suite,
            results,
            first_failed_index,
            f"第 {first_failed_index + 1} 步失败，但其 stop_on_fail 为 False，套件继续执行完毕",
        )
    return SuiteRunResult(
        suite_id=suite.id,
        project_id=suite.project_id,
        status="passed",
        total_steps=len(steps),
        passed_steps=len(results),
        steps=results,
        failed_step_index=None,
        message=f"套件共 {len(steps)} 步，全部通过",
        requirement_slug=suite.requirement_slug,
    )
