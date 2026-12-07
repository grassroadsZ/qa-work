"""单进程执行 Worker：原子领取 runs 队列任务并执行 pytest / Recipe。"""

from __future__ import annotations

import json
import logging
import os
import shlex
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from qaw.core import runner_service
from qaw.core.errors import QawError
from qaw.core.proc_env import sanitized_child_env
from qaw.core.redact import redact_dict, redact_text
from qaw.core.ssrf import allow_localhost_enabled, check_request_url
from qaw.db import connect
from qaw.models import RunCaseResultOut, RunOutputPayload, RunSummary

logger = logging.getLogger(__name__)

_ENV_BLOCK_KEYWORDS = ("timeout", "timed out", "connection", "connect", "econnrefused", "env_block")
_SCRIPT_ERROR_KEYWORDS = ("importerror", "modulenotfound", "syntaxerror", "fixture")


def _now() -> str:
    return runner_service.utc_now()


def _load_json_object(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _junit_nodeid(file_path: str, classname: str, name: str, root: Path | None = None) -> str:
    if not file_path:
        if classname and root is not None:
            parts = classname.split(".")
            for index in range(len(parts), 0, -1):
                candidate = root.joinpath(*parts[:index]).with_suffix(".py")
                if candidate.is_file():
                    relative = candidate.relative_to(root).as_posix()
                    class_parts = parts[index:]
                    class_suffix = "::" + "::".join(class_parts) if class_parts else ""
                    return f"{relative}{class_suffix}::{name}"
        return f"{classname.replace('.', '/')}::{name}" if classname else name
    file_path = file_path.replace("\\", "/")
    if classname:
        module_path = file_path[:-3].replace("/", ".") if file_path.endswith(".py") else ""
        if module_path and classname.startswith(f"{module_path}."):
            class_part = classname[len(module_path) + 1 :]
            if class_part:
                return f"{file_path}::{class_part}::{name}"
    return f"{file_path}::{name}"


def _element_text(element: ET.Element) -> str:
    message = element.get("message", "")
    body = element.text or ""
    combined = "\n".join(part.strip() for part in (message, body) if part.strip())
    return combined[:8000]


def _failure_kind(text: str) -> str:
    lowered = (text or "").lower()
    # 环境阻塞关键词只看异常消息首行：JUnit 文本后半段是用例源码，
    # 源码里的 timeout=15、connect() 这类写法会被子串匹配误判为环境阻塞。
    first_line = (text or "").strip().splitlines()[0].lower() if (text or "").strip() else ""
    if any(keyword in first_line for keyword in _ENV_BLOCK_KEYWORDS):
        return "env_block"
    if "assert" in lowered:
        return "assertion_fail"
    if any(keyword in lowered for keyword in _SCRIPT_ERROR_KEYWORDS):
        return "script_error"
    return "unknown"


# 生成的接口测试工程的 conftest.py 标识（api_test_gen_service
# _render_conftest 的文档字符串首行）：执行前 SSRF 校验只对这类工程
# 的请求目标做检查，普通 pytest 用例不受影响。
_GENERATED_CONFTEST_MARKER = "接口自动化测试工程配置"


def _effective_apitest_base_url(project_root: Path, targets: list[str]) -> str | None:
    """执行目标属于生成的接口测试工程时，返回其生效的 base_url，否则 None。

    沿执行目标向上找带生成标识的 conftest.py；生效地址取子进程环境
    变量 ``PETSTORE_BASE_URL``，未设时取生成器默认值。
    """
    from qaw.core.api_test_gen_service import DEFAULT_BASE_URL, ENV_BASE_URL_VAR

    root = project_root
    for target in targets or []:
        node = str(target).split("::")[0].strip()
        if not node:
            continue
        path = Path(node)
        if not path.is_absolute():
            path = root / path
        start = path if path.is_dir() else path.parent
        try:
            start.relative_to(root)
        except ValueError:
            continue
        current = start
        while True:
            conftest = current / "conftest.py"
            if conftest.is_file():
                try:
                    text = conftest.read_text(encoding="utf-8")
                except OSError:
                    text = ""
                if _GENERATED_CONFTEST_MARKER in text:
                    env = sanitized_child_env()
                    return (env.get(ENV_BASE_URL_VAR) or "").strip() or DEFAULT_BASE_URL
            if current == root:
                break
            current = current.parent
    return None


class Worker:
    """SQLite 队列单进程 Worker，可独立运行或作为后台线程启动。"""

    def __init__(
        self,
        db_path: str | Path,
        poll_interval: float = 0.5,
        runs_dir: str | Path | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.poll_interval = poll_interval
        self.runs_dir = Path(runs_dir) if runs_dir is not None else self.db_path.parent / "runs"
        self._conn = connect(self.db_path)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start_background(self) -> None:
        """在独立后台线程中持续消费队列。"""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self.run_forever,
            name=f"qaw-worker-{self.db_path.name}",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """通知 Worker 停止并等待后台线程退出。"""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join()
        self._thread = None

    def close(self) -> None:
        self._conn.close()

    def run_forever(self) -> None:
        """持续轮询队列，直到 stop() 被调用。"""
        while not self._stop_event.is_set():
            try:
                handled = self.run_once()
            except Exception:
                logger.exception("Worker 轮询执行任务失败")
                handled = False
            if not handled:
                self._stop_event.wait(self.poll_interval)

    def run_once(self) -> bool:
        """领取并执行一个任务；没有可执行任务时返回 False。"""
        run_row = self._claim_next_run()
        if run_row is None:
            return False
        self._execute_run(run_row)
        return True

    def _claim_next_run(self) -> Any | None:
        conn = self._conn
        if conn.in_transaction:
            conn.commit()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT candidate.*
                FROM runs AS candidate
                WHERE candidate.status = 'queued'
                  AND (
                      candidate.lock_key IS NULL
                      OR NOT EXISTS (
                          SELECT 1
                          FROM runs AS busy
                          WHERE busy.status = 'running'
                            AND busy.lock_key = candidate.lock_key
                      )
                  )
                ORDER BY candidate.created_at ASC, candidate.rowid ASC
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                conn.commit()
                return None
            updated = conn.execute(
                "UPDATE runs SET status = 'running', started_at = ? WHERE id = ? AND status = 'queued'",
                (_now(), row["id"]),
            )
            if updated.rowcount != 1:
                conn.rollback()
                return None
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return conn.execute("SELECT * FROM runs WHERE id = ?", (row["id"],)).fetchone()

    def _is_cancelled(self, run_id: str) -> bool:
        row = self._conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
        return row is None or row["status"] == "cancelled"

    def _record_execution_snapshot(self, run_row: Any, log: Any) -> None:
        """执行开始时采集并落库一次执行快照（只写、不改旧记录）。

        快照写进 runs.params_json 的 ``snapshot`` 键，随 ``get_run`` /
        ``GET /api/agent/runs/{run_id}`` 的 ``params.snapshot`` 读回。
        采集失败（项目缺失、需求文档读不到等）只记日志、不阻断执行：
        没有快照的运行仍正常跑，只是读回时无 snapshot。
        """
        try:
            params = _load_json_object(run_row["params_json"])
            targets = [str(item) for item in params.get("targets") or []]
            snapshot = runner_service.build_execution_snapshot(
                self._conn,
                run_row["project_id"],
                run_type=run_row["run_type"],
                targets=targets,
                target_ref=str(run_row["target_ref"] or ""),
            )
        except Exception as exc:  # 快照失败不阻断执行
            logger.exception("记录执行快照失败: %s", run_row["id"])
            try:
                log.write(redact_text(f"[worker] 执行快照记录失败: {exc}\n"))
                log.flush()
            except OSError:
                pass
            return
        params["snapshot"] = snapshot
        self._conn.execute(
            "UPDATE runs SET params_json = ? WHERE id = ?",
            (json.dumps(params, ensure_ascii=False), run_row["id"]),
        )
        self._conn.commit()
        try:
            log.write(
                redact_text(
                    "[worker] 执行快照已记录: "
                    f"需求={snapshot.get('requirement')}, "
                    f"用例文件={len(snapshot.get('case_files') or [])} 个\n"
                )
            )
            log.flush()
        except OSError:
            pass

    def _execute_run(self, run_row: Any) -> None:
        run_id = run_row["id"]
        log_path = self.runs_dir / f"{run_id}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn.execute("UPDATE runs SET log_path = ? WHERE id = ?", (str(log_path), run_id))
        self._conn.commit()

        status = "error"
        summary = RunSummary()
        output: RunOutputPayload | None = None
        case_results: list[RunCaseResultOut] = []
        started = time.monotonic()
        try:
            with log_path.open("w", encoding="utf-8") as log:
                log.write(redact_text(f"[worker] 开始执行任务 {run_id}（{run_row['run_type']}）\n"))
                if run_row["command_text"]:
                    log.write(redact_text(f"[worker] 命令: {run_row['command_text']}\n"))
                log.flush()
                # 执行快照取执行开始时的文件内容与需求版本：必须在 pytest /
                # Recipe 真正跑起来之前采，跑完再采就可能采到执行中被改的文件。
                self._record_execution_snapshot(run_row, log)
                if run_row["run_type"] == "pytest":
                    status, summary, case_results = self._execute_pytest(run_row, log)
                elif run_row["run_type"] == "recipe":
                    status, summary, output = self._execute_recipe(run_row, log)
                else:
                    raise RuntimeError(f"不支持的 run_type: {run_row['run_type']}")
                log.write(redact_text(f"[worker] 任务结束: {status}\n"))
        except Exception as exc:  # noqa: BLE001
            status = "error"
            summary = RunSummary(
                total=0,
                passed=0,
                failed=0,
                skipped=0,
                error=1,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            case_results = []
            output = None
            try:
                with log_path.open("a", encoding="utf-8") as log:
                    log.write(redact_text(f"[worker] 执行异常: {type(exc).__name__}: {exc}\n"))
            except OSError:
                logger.exception("写入 Worker 错误日志失败: %s", log_path)
        self._finalize(run_id, status, summary, output, case_results, log_path)

    def _execute_pytest(
        self,
        run_row: Any,
        log: Any,
    ) -> tuple[str, RunSummary, list[RunCaseResultOut]]:
        project_row = self._conn.execute(
            "SELECT * FROM projects WHERE id = ?",
            (run_row["project_id"],),
        ).fetchone()
        if project_row is None:
            raise RuntimeError(f"项目不存在: {run_row['project_id']}")

        params = _load_json_object(run_row["params_json"])
        targets = [str(item) for item in params.get("targets") or []]
        started = time.monotonic()
        # 执行前 SSRF 校验：目标属于生成的接口测试工程时，校验其生效的
        # base_url（环境变量覆盖后的地址）；拒绝时不执行、不静默放过。
        base_url = _effective_apitest_base_url(Path(project_row["root_path"]), targets)
        if base_url is not None:
            try:
                check_request_url(base_url, allow_localhost=allow_localhost_enabled())
            except QawError as exc:
                message = f"执行前 SSRF 校验拒绝了请求目标，任务未执行: {exc.message}"
                log.write(redact_text(f"[worker] {message}\n"))
                log.flush()
                return (
                    "error",
                    RunSummary(
                        total=0,
                        error=1,
                        duration_ms=int((time.monotonic() - started) * 1000),
                    ),
                    [],
                )
        argv = runner_service.build_pytest_argv(
            project_row,
            env=run_row["environment"],
            targets=targets,
            markers=str(params.get("markers") or ""),
        )
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        handle, junit_path = tempfile.mkstemp(
            prefix=f"qaw-{run_row['id']}-",
            suffix=".xml",
            dir=str(self.runs_dir),
        )
        os.close(handle)
        argv = [*argv, "--junitxml", junit_path]
        log.write(redact_text(f"[worker] 实际执行: {shlex.join(argv)}\n"))
        log.flush()

        try:
            returncode, _lines, cancelled = self._run_process(
                argv,
                Path(project_row["root_path"]),
                log,
                run_row["id"],
            )
            duration_ms = int((time.monotonic() - started) * 1000)
            if cancelled:
                return "cancelled", RunSummary(duration_ms=duration_ms), []
            case_results = self._parse_junit(junit_path, Path(project_row["root_path"]))
        finally:
            try:
                os.unlink(junit_path)
            except OSError:
                pass

        summary = self._summary_from_cases(case_results, duration_ms)
        if returncode == 0:
            status = "passed"
        elif any(item.outcome in {"failed", "error"} for item in case_results):
            status = "failed"
        else:
            status = "error"
            summary.error = max(summary.error, 1)
        log.write(redact_text(f"[worker] pytest 退出码: {returncode}\n"))
        log.flush()
        return status, summary, case_results

    def _parse_junit(self, junit_path: str, root: Path) -> list[RunCaseResultOut]:
        tree = ET.parse(junit_path)
        results: list[RunCaseResultOut] = []
        for case in tree.getroot().iter("testcase"):
            name = case.get("name", "")
            nodeid = _junit_nodeid(case.get("file", ""), case.get("classname", ""), name, root)
            duration_ms = round(float(case.get("time", "0") or 0) * 1000)
            failure = case.find("failure")
            error = case.find("error")
            skipped = case.find("skipped")
            if failure is not None:
                message = _element_text(failure)
                results.append(
                    RunCaseResultOut(
                        nodeid=nodeid,
                        outcome="failed",
                        duration_ms=duration_ms,
                        failure_kind=_failure_kind(message),
                        error_summary=message,
                    )
                )
            elif error is not None:
                message = _element_text(error)
                results.append(
                    RunCaseResultOut(
                        nodeid=nodeid,
                        outcome="error",
                        duration_ms=duration_ms,
                        failure_kind=_failure_kind(message),
                        error_summary=message,
                    )
                )
            elif skipped is not None:
                results.append(
                    RunCaseResultOut(
                        nodeid=nodeid,
                        outcome="skipped",
                        duration_ms=duration_ms,
                        error_summary=_element_text(skipped),
                    )
                )
            else:
                results.append(
                    RunCaseResultOut(
                        nodeid=nodeid,
                        outcome="passed",
                        duration_ms=duration_ms,
                    )
                )
        return results

    @staticmethod
    def _summary_from_cases(case_results: list[RunCaseResultOut], duration_ms: int) -> RunSummary:
        summary = RunSummary(total=len(case_results), duration_ms=duration_ms)
        for item in case_results:
            if item.outcome == "passed":
                summary.passed += 1
            elif item.outcome == "failed":
                summary.failed += 1
            elif item.outcome == "skipped":
                summary.skipped += 1
            else:
                summary.error += 1
        return summary

    def _execute_recipe(
        self,
        run_row: Any,
        log: Any,
    ) -> tuple[str, RunSummary, RunOutputPayload | None]:
        project_row = self._conn.execute(
            "SELECT * FROM projects WHERE id = ?",
            (run_row["project_id"],),
        ).fetchone()
        if project_row is None:
            raise RuntimeError(f"项目不存在: {run_row['project_id']}")

        params = _load_json_object(run_row["params_json"])
        recipe_id = str(params.get("recipe_id") or run_row["target_ref"])
        recipe_row = self._conn.execute(
            "SELECT * FROM recipes WHERE id = ? AND project_id = ?",
            (recipe_id, run_row["project_id"]),
        ).fetchone()
        if recipe_row is None:
            raise RuntimeError(f"Recipe 不存在: {recipe_id}")

        recipe_params = params.get("params")
        if not isinstance(recipe_params, dict):
            recipe_params = {}
        argv = runner_service.build_recipe_argv(project_row, recipe_row, recipe_params)
        log.write(redact_text(f"[worker] 实际执行: {shlex.join(argv)}\n"))
        log.flush()

        started = time.monotonic()
        returncode, output_lines, cancelled = self._run_process(
            argv,
            Path(project_row["root_path"]),
            log,
            run_row["id"],
        )
        duration_ms = int((time.monotonic() - started) * 1000)
        if cancelled:
            return "cancelled", RunSummary(duration_ms=duration_ms), None

        summary = RunSummary(total=1, passed=1 if returncode == 0 else 0, duration_ms=duration_ms)
        if returncode != 0:
            summary.failed = 1
            log.write(redact_text(f"[worker] Recipe 退出码: {returncode}\n"))
            log.flush()
            return "failed", summary, None

        try:
            output = self._extract_recipe_output(recipe_row, output_lines)
        except ValueError as exc:
            summary.passed = 0
            summary.error = 1
            log.write(redact_text(f"[worker] Recipe 输出解析失败: {exc}\n"))
            log.flush()
            return "error", summary, None
        log.write(redact_text(f"[worker] Recipe 退出码: {returncode}\n"))
        log.flush()
        return "passed", summary, output

    @staticmethod
    def _extract_recipe_output(
        recipe_row: Any,
        output_lines: list[str],
    ) -> RunOutputPayload:
        try:
            spec = json.loads(recipe_row["output_spec"] or "{}")
        except json.JSONDecodeError:
            spec = {}
        if not isinstance(spec, dict):
            spec = {}
        output_format = spec.get("format", "json_stdout_last_line")
        if output_format == "raw":
            raw: dict[str, Any] = {"stdout": redact_text("".join(output_lines).strip())}
        elif output_format == "json_stdout_last_line":
            last_line = next(
                (line.strip() for line in reversed(output_lines) if line.strip()),
                "",
            )
            if not last_line:
                raise ValueError("脚本没有输出任何内容")
            try:
                parsed = json.loads(last_line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"最后一行不是合法 JSON: {last_line[:200]}") from exc
            if not isinstance(parsed, dict):
                raise ValueError("最后一行 JSON 必须为对象")
            raw = redact_dict(parsed)
        else:
            raise ValueError(f"暂不支持 output.format={output_format}")

        expose_fields = spec.get("expose_fields") or []
        fields: list[dict[str, Any]] = []
        if isinstance(expose_fields, list):
            for field in expose_fields:
                if not isinstance(field, dict) or not field.get("key"):
                    continue
                key = str(field["key"])
                fields.append(
                    {
                        "key": key,
                        "label": str(field.get("label") or key),
                        "value": raw.get(key),
                    }
                )
        return RunOutputPayload.model_validate({"fields": fields, "raw": raw})

    def _run_process(
        self,
        argv: list[str],
        cwd: Path,
        log: Any,
        run_id: str,
    ) -> tuple[int, list[str], bool]:
        log.write(redact_text("[worker] 启动子进程\n"))
        log.flush()
        process = subprocess.Popen(
            argv,
            cwd=str(cwd),
            env=sanitized_child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            shell=False,
        )
        output_lines: list[str] = []

        def pump_output() -> None:
            if process.stdout is None:
                return
            for line in process.stdout:
                output_lines.append(line)
                log.write(redact_text(line))
                log.flush()

        reader = threading.Thread(target=pump_output, name=f"qaw-log-{run_id}", daemon=True)
        reader.start()
        cancelled = False
        while True:
            if process.poll() is not None:
                break
            if self._is_cancelled(run_id):
                cancelled = True
                log.write(redact_text("[worker] 收到取消请求，正在终止子进程\n"))
                log.flush()
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                break
            time.sleep(0.2)
        reader.join(timeout=5)
        if process.stdout is not None:
            process.stdout.close()
        returncode = process.returncode if process.returncode is not None else -1
        return returncode, output_lines, cancelled

    def _finalize(
        self,
        run_id: str,
        status: str,
        summary: RunSummary,
        output: RunOutputPayload | None,
        case_results: list[RunCaseResultOut],
        log_path: Path,
    ) -> None:
        with self._conn:
            current = self._conn.execute(
                "SELECT status, project_id FROM runs WHERE id = ?",
                (run_id,),
            ).fetchone()
            if current is None:
                return
            if current["status"] == "cancelled":
                status = "cancelled"
                case_results = []
            self._conn.execute("DELETE FROM run_case_results WHERE run_id = ?", (run_id,))
            for item in case_results:
                self._conn.execute(
                    """
                    INSERT INTO run_case_results (
                        run_id, nodeid, outcome, duration_ms, failure_kind,
                        error_summary, assertions_log, http_trace_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        item.nodeid,
                        item.outcome,
                        item.duration_ms,
                        item.failure_kind,
                        redact_text(item.error_summary),
                        json.dumps(
                            [trace.model_dump() for trace in item.assertions_log],
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            [trace.model_dump() for trace in item.http_trace],
                            ensure_ascii=False,
                        ),
                    ),
                )
                case_status = "failed" if item.outcome == "error" else item.outcome
                candidates = self._conn.execute(
                    "SELECT id, nodeid FROM case_items WHERE project_id = ?",
                    (current["project_id"],),
                ).fetchall()
                for candidate in candidates:
                    nodeid = candidate["nodeid"]
                    if item.nodeid == nodeid or item.nodeid.startswith(f"{nodeid}["):
                        self._conn.execute(
                            "UPDATE case_items SET last_status = ?, updated_at = ? WHERE id = ?",
                            (case_status, _now(), candidate["id"]),
                        )
                        break
            output_json = (
                json.dumps(output.model_dump(), ensure_ascii=False) if output is not None else "{}"
            )
            self._conn.execute(
                """
                UPDATE runs
                SET status = ?, summary_json = ?, output_json = ?, log_path = ?, finished_at = ?
                WHERE id = ? AND status IN ('running', 'cancelled')
                """,
                (
                    status,
                    json.dumps(summary.model_dump(), ensure_ascii=False),
                    output_json,
                    str(log_path),
                    _now(),
                    run_id,
                ),
            )
