"""YAML 接口用例执行引擎（M3，§4.3/§15/§16）。

setup/steps/teardown 三段，teardown 必执行；五种参数来源
constant/func/ref/sql/file(multipart)；嵌套 body 叶子解析；
params（方案格式）与 body（M2 生成格式）兼容，另支持 query/path_params/headers；
断言 status_code/duration_ms/jsonpath/db（retry、eq_delta+base_ref 增量）；
poll 轮询、requires_trading_hours 跳过、自动登录 + 401 重登一次（token 只存内存）。
报告与返回一律脱敏，原始 token/密码不落盘。
"""
import json
import mimetypes
import os
import re
import sqlite3
import time
from datetime import datetime, time as dtime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from . import functions, mask
from .gates import GateResult, check_sql

_ENV_REF = re.compile(r"\$\{ENV_([A-Za-z0-9_]+)\}")


class StepError(Exception):
    """参数解析/连接等执行错误（区别于断言失败）。"""


# ---------- 环境配置 ----------
def env_config(env) -> dict:
    """Environment 行 -> dict（未脱敏，仅引擎内部用）。"""
    return {
        "id": env.id, "name": env.name,
        "base_urls": json.loads(env.base_urls_json or "{}"),
        "headers": json.loads(env.headers_json or "{}"),
        "login_config": json.loads(env.login_config_json) if env.login_config_json else None,
        "db_config": json.loads(env.db_config_json) if env.db_config_json else None,
        "account_pool": json.loads(env.account_pool_json or "{}"),
        "webhook_url": env.webhook_url,
    }


def expand_env(value):
    """递归展开 ${ENV_XXX} 环境变量引用，缺失直接报错指出变量名。"""
    if isinstance(value, str):
        def repl(m):
            # ${ENV_LOGIN_PASSWORD} 依次找 ENV_LOGIN_PASSWORD、LOGIN_PASSWORD 两个变量名
            for name in (f"ENV_{m.group(1)}", m.group(1)):
                if name in os.environ:
                    return os.environ[name]
            raise StepError(f"环境变量 ENV_{m.group(1)} 未设置（配置引用 ${{ENV_{m.group(1)}}})")
        return _ENV_REF.sub(repl, value)
    if isinstance(value, dict):
        return {k: expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_env(v) for v in value]
    return value


# ---------- JSONPath 子集：data.token / data.items[0].id / $.data[*].id ----------
def jsonpath_get(data, path: str):
    p = str(path or "").strip()
    if p.startswith("$."):
        p = p[2:]
    elif p == "$":
        return data
    tokens = []
    for part in p.split("."):
        if not part:
            continue
        m = re.match(r"^([^\[]*)((?:\[[^\]]*\])*)$", part)
        if m.group(1):
            tokens.append(m.group(1))
        tokens += re.findall(r"\[([^\]]*)\]", m.group(2))
    cur = [data]
    for tok in tokens:
        nxt = []
        for node in cur:
            if tok in ("*", ""):
                if isinstance(node, list):
                    nxt += node
                elif isinstance(node, dict):
                    nxt += list(node.values())
            elif tok.lstrip("-").isdigit():
                if isinstance(node, list) and -len(node) <= int(tok) < len(node):
                    nxt.append(node[int(tok)])
            elif isinstance(node, dict) and tok in node:
                nxt.append(node[tok])
        cur = nxt
        if not cur:
            return None
    return cur[0] if len(cur) == 1 else cur


# ---------- 比较 ----------
def _decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def compare(op: str, actual, expected) -> bool:
    if op == "not_empty":
        return actual not in (None, "", [], {})
    if op == "empty":
        return actual in (None, "", [], {})
    if op == "contains":
        if isinstance(actual, (list, tuple)):
            return expected in actual
        return str(expected) in str(actual)
    da, de = _decimal(actual), _decimal(expected)
    if da is not None and de is not None and not isinstance(actual, bool):
        a, e = da, de
    else:
        a, e = actual, expected
    return {"eq": a == e, "ne": a != e, "gt": a > e, "ge": a >= e,
            "lt": a < e, "le": a <= e}.get(op, False)


# ---------- DB 只读查询 ----------
def db_query(db_config: dict | None, sql: str, params: dict):
    """只允许单条只读 SELECT（G8 同规则）。返回第一行 dict 或 None。"""
    if not db_config:
        raise StepError("环境未配置 db_config，无法执行 sql 参数来源/DB 断言")
    g = GateResult()
    check_sql(g, sql, "SQL", params)
    if g.errors:
        raise StepError(g.errors[0]["message"])
    cfg = expand_env(db_config)
    url = cfg.get("url") or cfg.get("dsn") or ""
    path = cfg.get("path") or cfg.get("database") if cfg.get("type") == "sqlite" else cfg.get("path")
    if url.startswith("sqlite:///"):
        path = url[len("sqlite:///"):]
    if path:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None
        except sqlite3.Error as e:
            raise StepError(f"DB 查询失败: {e}") from e
        finally:
            conn.close()
    if url:  # 非 sqlite 走 SQLAlchemy（驱动由部署环境提供）
        from sqlalchemy import create_engine, text
        engine = create_engine(url)
        try:
            with engine.connect() as conn:
                row = conn.execute(text(sql), params).mappings().first()
                return dict(row) if row else None
        except Exception as e:
            raise StepError(f"DB 查询失败: {e}") from e
        finally:
            engine.dispose()
    raise StepError("db_config 缺少 url 或 sqlite path")


def _column_value(row, column):
    if row is None:
        return None
    if column and column in row:
        return row[column]
    if column:
        for k, v in row.items():
            if k.lower() == str(column).lower():
                return v
    return next(iter(row.values())) if row else None


# ---------- 参数解析 ----------
class Context:
    def __init__(self, repo: Path, env: dict, execution_id: int):
        self.repo, self.env = repo, env
        self.vars: dict[str, dict] = {}  # 步骤名 -> {变量: 值}
        self.fn_ctx = {"account_pool": env.get("account_pool") or {},
                       "environment_id": env.get("id"), "execution_id": execution_id}
        self.token_header: tuple[str, str] | None = None  # (header 名, 值)，只存内存

    def ref(self, ref: str):
        ref = str(ref or "")
        if "." in ref:
            step, var = ref.rsplit(".", 1)
            if step in self.vars and var in self.vars[step]:
                return self.vars[step][var]
            raise StepError(f"引用 {ref} 不存在（步骤未执行或未提取该变量）")
        for values in self.vars.values():
            if ref in values:
                return values[ref]
        raise StepError(f"引用 {ref} 不存在")


def resolve(ctx: Context, node):
    """递归解析参数规格：带 source 的 dict 是叶子，普通 dict/list 继续下钻，
    裸值按 constant 处理（兼容手写 YAML）。"""
    if isinstance(node, dict) and "source" in node:
        src = node["source"]
        if src == "constant":
            return node.get("value")
        if src == "ref":
            return ctx.ref(node.get("ref"))
        if src == "func":
            args = {k: resolve(ctx, v) if isinstance(v, dict) else v
                    for k, v in (node.get("args") or {}).items()}
            try:
                return functions.call_function(node.get("func"), args, ctx.fn_ctx)
            except (ValueError, TypeError) as e:
                raise StepError(f"函数 {node.get('func')} 执行失败: {e}") from e
        if src == "sql":
            params = {k: resolve(ctx, v) for k, v in (node.get("params") or {}).items()}
            row = db_query(ctx.env.get("db_config"), node.get("sql") or "", params)
            value = _column_value(row, node.get("column"))
            if row is None:
                raise StepError(f"sql 参数来源无结果: {node.get('sql')}")
            return value
        if src == "file":
            return {"__file__": node.get("file") or node.get("value") or node.get("path") or ""}
        raise StepError(f"参数 source={src} 不合法")
    if isinstance(node, dict):
        return {k: resolve(ctx, v) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve(ctx, v) for v in node]
    return node


def _is_file_value(v):
    return isinstance(v, dict) and set(v) == {"__file__"}


# ---------- 交易时段 ----------
def in_trading_hours(case: dict) -> bool:
    cfg = case.get("trading_hours") or {}
    now = datetime.now(ZoneInfo(cfg.get("timezone", "Asia/Shanghai")))
    if now.isoweekday() not in (cfg.get("days") or [1, 2, 3, 4, 5]):
        return False
    sessions = cfg.get("sessions") or [["09:30", "11:30"], ["13:00", "15:00"]]
    for start, end in sessions:
        s = dtime.fromisoformat(str(start))
        e = dtime.fromisoformat(str(end))
        if s <= now.time() <= e:
            return True
    return False


# ---------- 断言 ----------
def eval_assertions(ctx: Context, step: dict, resp_status, resp_body, duration_ms,
                    only_types=None) -> list[dict]:
    out = []
    for a in step.get("assert") or []:
        atype = a.get("type")
        if only_types and atype not in only_types:
            continue
        op = a.get("op") or ("lt" if atype == "duration_ms" else "eq")
        item = {"type": atype, "path": a.get("path"), "column": a.get("column"),
                "op": op, "expected": a.get("value"), "verifies": a.get("verifies") or []}
        try:
            if atype == "status_code":
                item["actual"] = resp_status
                item["passed"] = compare(op, resp_status, a.get("value"))
            elif atype == "duration_ms":
                item["actual"] = duration_ms
                item["passed"] = compare(op, duration_ms, a.get("value"))
            elif atype == "jsonpath":
                item["actual"] = jsonpath_get(resp_body, a.get("path") or "")
                item["passed"] = compare(op, item["actual"], a.get("value"))
            elif atype == "db":
                _eval_db_assert(ctx, a, item)
            else:
                item.update(actual=None, passed=False, message=f"断言 type={atype} 不支持")
        except StepError as e:
            item.update(actual=None, passed=False, message=str(e))
        if mask.is_sensitive_key(str(a.get("path") or "").rsplit(".", 1)[-1]):
            item["actual"] = item["expected"] = mask.MASK
            item["message"] = "" if item["passed"] else "敏感字段断言未通过（值已脱敏）"
        item.setdefault("message", "" if item["passed"] else
                        f"期望 {op} {a.get('value')!r}，实际 {item.get('actual')!r}")
        out.append(mask.mask_value(item))
    return out


def _eval_db_assert(ctx: Context, a: dict, item: dict):
    params = {k: resolve(ctx, v) for k, v in (a.get("params") or {}).items()}
    retry, interval = int(a.get("retry") or 0), float(a.get("retry_interval") or 1)
    last_error = None
    for attempt in range(retry + 1):
        if attempt:
            time.sleep(interval)
        try:
            row = db_query(ctx.env.get("db_config"), a.get("sql") or "", params)
        except StepError as e:
            last_error = e
            continue
        actual = _column_value(row, a.get("column"))
        item["actual"], item["attempts"] = actual, attempt + 1
        if a.get("op") == "eq_delta":
            base = ctx.ref(a["base_ref"]) if a.get("base_ref") else 0
            da, db_, de = _decimal(actual), _decimal(base), _decimal(a.get("value"))
            if da is None or db_ is None or de is None:
                item["passed"] = False
                item["message"] = f"eq_delta 需数值：实际 {actual!r}，初始 {base!r}，期望增量 {a.get('value')!r}"
                return
            item["base"] = base
            item["delta"] = str(da - db_)
            item["passed"] = (da - db_) == de
            if not item["passed"]:
                item["message"] = f"增量期望 {a.get('value')}，实际增量 {da - db_}（初始 {base}，当前 {actual}）"
            if item["passed"]:
                return
        else:
            item["passed"] = compare(a.get("op") or "eq", actual, a.get("value"))
            if item["passed"]:
                return
    if last_error and "actual" not in item:
        raise last_error
    item.setdefault("passed", False)


# ---------- HTTP 步骤 ----------
def parse_api(api, env: dict) -> tuple[str, str, str]:
    """'vonci POST /api/login' -> (service, method, path)；也接受 'POST /path'。"""
    parts = str(api or "").strip().split()
    if len(parts) == 3:
        return parts[0], parts[1].upper(), parts[2]
    if len(parts) == 2:
        base_urls = env.get("base_urls") or {}
        service = next(iter(base_urls), "")
        return service, parts[0].upper(), parts[1]
    raise StepError(f"api 格式应为 '服务名 方法 路径': {api}")


class Runner:
    def __init__(self, repo: Path, env: dict, execution_id: int, transport=None):
        self.ctx = Context(repo, env, execution_id)
        self.env = env
        self.client = httpx.Client(timeout=30, transport=transport, follow_redirects=True, trust_env=False)
        self.login_record = None

    def close(self):
        self.client.close()
        functions.release_leases(self.ctx.fn_ctx)

    # 自动登录：token 只存内存 ctx.token_header，报告里请求/响应脱敏
    def login(self, relogin=False) -> dict:
        cfg = self.env.get("login_config")
        if not cfg:
            raise StepError("环境未配置 login_config")
        record = self._request_step(
            {"name": "自动登录" + ("（401 重登）" if relogin else ""), "api": cfg.get("api"),
             "body": cfg.get("params") or cfg.get("body") or {}},
            phase="login", skip_auth=True)
        token = jsonpath_get((record.get("_raw_body")), cfg.get("token_path") or "data.token")
        if record["response"].get("status_code", 0) >= 400 or not token:
            record["status"] = "error"
            record["error"] = "自动登录失败：未提取到 token（检查 login_config 的 api/params/token_path）"
            raise _LoginFailed(record)
        header_name = cfg.get("header_name") or "Authorization"
        self.ctx.token_header = (header_name, f"{cfg.get('header_prefix', 'Bearer ')}{token}")
        record["status"] = "passed"
        return record

    def _build_request(self, step: dict, skip_auth=False):
        ctx, env = self.ctx, self.env
        service, method, path = parse_api(step.get("api"), env)
        base = (env.get("base_urls") or {}).get(service)
        if not base:
            raise StepError(f"环境 base_urls 未配置服务 {service}（已配置: "
                            f"{', '.join(env.get('base_urls') or {}) or '无'}）")
        path_params = {k: expand_env(resolve(ctx, v)) for k, v in (step.get("path_params") or {}).items()}
        for name in re.findall(r"\{(\w+)\}", path):
            if name not in path_params:
                raise StepError(f"路径参数 {{{name}}} 未在 path_params 提供")
            path = path.replace("{" + name + "}", str(path_params[name]))
        query = {k: expand_env(resolve(ctx, v)) for k, v in (step.get("query") or {}).items()}
        body_node = step.get("body")
        params_node = step.get("params")
        if method in ("GET", "HEAD", "DELETE") and params_node and body_node is None:
            query.update({k: expand_env(resolve(ctx, v)) for k, v in params_node.items()})
            body = None
        else:
            body = {}
            if params_node:
                body.update(expand_env(resolve(ctx, params_node)))
            if body_node is not None:
                resolved = expand_env(resolve(ctx, body_node))
                if isinstance(resolved, dict):
                    body.update(resolved)
                else:
                    body = resolved
            if body == {}:
                body = None
        headers = {str(k): str(v) for k, v in expand_env(env.get("headers") or {}).items()}
        if ctx.token_header and not skip_auth:
            headers[ctx.token_header[0]] = ctx.token_header[1]
        for k, v in (step.get("headers") or {}).items():
            headers[str(k)] = str(expand_env(resolve(ctx, v)))
        files, form = {}, None
        if isinstance(body, dict):
            file_fields = {k: v for k, v in body.items() if _is_file_value(v)}
            if file_fields:
                form = {k: ("" if v is None else str(v)) for k, v in body.items() if k not in file_fields}
                for field, spec in file_fields.items():
                    rel = spec["__file__"]
                    fpath = (ctx.repo / "files" / rel).resolve()
                    if ctx.repo.resolve() not in fpath.parents or not fpath.is_file():
                        raise StepError(f"文件参数 {field} 引用的 files/{rel} 不存在")
                    files[field] = (fpath.name, fpath.read_bytes(),
                                    mimetypes.guess_type(fpath.name)[0] or "application/octet-stream")
                body = None
        url = base.rstrip("/") + "/" + path.lstrip("/")
        return method, url, headers, query, body, form, files

    def _send(self, step: dict, skip_auth=False):
        method, url, headers, query, body, form, files = self._build_request(step, skip_auth)
        started = time.time()
        try:
            resp = self.client.request(method, url, headers=headers, params=query or None,
                                       json=body if form is None and body is not None else None,
                                       data=form, files=files or None,
                                       timeout=float(step.get("timeout") or 30))
        except httpx.HTTPError as e:
            raise StepError(f"请求失败 {method} {url}: {type(e).__name__} {e}") from e
        duration = int((time.time() - started) * 1000)
        try:
            resp_body = resp.json()
        except ValueError:
            resp_body = resp.text[:10000]
        request = {"method": method, "url": mask.mask_url(url),
                   "headers": mask.mask_value(headers), "query": mask.mask_value(query),
                   "body": mask.mask_value(form if form is not None else body),
                   "files": {k: {"filename": v[0], "size": len(v[1])} for k, v in files.items()}}
        response = {"status_code": resp.status_code,
                    "headers": mask.mask_value(dict(resp.headers)),
                    "body": mask.mask_value(resp_body)}
        return request, response, resp_body, duration

    def _request_step(self, step: dict, phase: str, skip_auth=False) -> dict:
        """发一次请求（401 自动重登一次），返回步骤记录（含未脱敏 _raw_body 供提取，落盘前删除）。"""
        request, response, raw_body, duration = self._send(step, skip_auth)
        relogin_record = None
        if response["status_code"] == 401 and not skip_auth and self.env.get("login_config"):
            relogin_record = self.login(relogin=True)  # 重登失败抛 _LoginFailed
            request, response, raw_body, duration = self._send(step)
        record = {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
                  "status": "passed", "duration_ms": duration, "attempts": 1,
                  "request": request, "response": response, "assertions": [],
                  "extract": {}, "error": None, "_raw_body": raw_body}
        if relogin_record:
            record["relogin"] = True
        return record

    def run_step(self, step: dict, phase: str) -> dict:
        started = time.time()
        try:
            if step.get("include"):
                raise StepError(f"include 引用 {step['include']} 在 M5 支持，本期请展开为普通步骤")
            poll = step.get("poll") or {}
            if poll:
                record = self._run_poll(step, phase, poll)
            else:
                record = self._request_step(step, phase)
                record["assertions"] = eval_assertions(
                    self.ctx, step, record["response"]["status_code"],
                    record["_raw_body"], record["duration_ms"])
                record["status"] = "passed" if all(a["passed"] for a in record["assertions"]) else "failed"
            # extract（断言失败也尽量提取，teardown 清理要用 entrust_no 等）
            raw = record.pop("_raw_body", None)
            extracted = {}
            for var, spec in (step.get("extract") or {}).items():
                path = spec.get("path") or spec.get("jsonpath") if isinstance(spec, dict) else spec
                value = jsonpath_get(raw, path or "")
                if value is None:
                    if record["status"] == "passed":
                        record["status"] = "failed"
                    record["error"] = (record.get("error") or "") + f"提取变量 {var} 失败：响应无 {path}；"
                else:
                    extracted[var] = value
            self.ctx.vars[step.get("name", "")] = extracted
            record["extract"] = mask.mask_value(extracted)
            record["duration_ms"] = int((time.time() - started) * 1000) or record["duration_ms"]
            return record
        except _LoginFailed as e:
            record = e.record
            record.pop("_raw_body", None)
            record["phase"], record["name"] = phase, step.get("name", "")
            record["error"] = f"401 重登失败：{record.get('error')}"
            return record
        except StepError as e:
            return {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
                    "status": "error", "duration_ms": int((time.time() - started) * 1000),
                    "attempts": 1, "request": {}, "response": {}, "assertions": [],
                    "extract": {}, "error": mask.mask_text(str(e))}

    def _run_poll(self, step: dict, phase: str, poll: dict) -> dict:
        interval = float(poll.get("interval") or 1)
        timeout = float(poll.get("timeout") or 30)
        until = poll.get("until_assert")
        until_step = {"assert": until if isinstance(until, list) else [until]} if until else None
        deadline = time.time() + timeout
        attempts, record = 0, None
        while True:
            attempts += 1
            try:
                record = self._request_step(step, phase)
            except StepError:
                if time.time() >= deadline:
                    raise
                time.sleep(interval)
                continue
            check_step = until_step or {"assert": [a for a in step.get("assert") or []
                                                   if a.get("type") != "db"]}
            checks = eval_assertions(self.ctx, check_step, record["response"]["status_code"],
                                     record["_raw_body"], record["duration_ms"])
            if all(a["passed"] for a in checks) or time.time() >= deadline:
                break
            time.sleep(interval)
        record["attempts"] = attempts
        record["assertions"] = eval_assertions(
            self.ctx, step, record["response"]["status_code"],
            record["_raw_body"], record["duration_ms"])
        record["status"] = "passed" if all(a["passed"] for a in record["assertions"]) else "failed"
        if record["status"] == "failed" and attempts > 1:
            record["error"] = f"轮询 {attempts} 次（{timeout}s）后断言仍未满足"
        return record


class _LoginFailed(Exception):
    def __init__(self, record):
        self.record = record


def _skipped(step: dict, phase: str, reason: str) -> dict:
    return {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
            "status": "skipped", "duration_ms": 0, "attempts": 0, "request": {},
            "response": {}, "assertions": [], "extract": {}, "error": reason}


def run_case(repo: Path, env: dict, case: dict, execution_id: int, transport=None) -> dict:
    """执行一条接口用例，返回脱敏报告 dict（不落盘，调用方写文件+落库）。"""
    started = time.time()
    started_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    report = {"execution_id": execution_id, "api_case_id": case.get("id"),
              "title": case.get("title", ""), "environment_id": env.get("id"),
              "environment_name": env.get("name", ""), "status": "running",
              "failure_phase": None, "started_at": started_at, "steps": [],
              "message": None, "login": {"performed": False}}
    sections = [(phase, case.get(phase) or []) for phase in ("setup", "steps", "teardown")]

    if case.get("requires_trading_hours") and not in_trading_hours(case):
        report.update(status="skipped",
                      message="当前不在交易时段（工作日 09:30-11:30/13:00-15:00），按 requires_trading_hours 跳过，不判失败")
        report["steps"] = [_skipped(s, phase, "非交易时段跳过")
                           for phase, steps in sections for s in steps]
        return _finish(report, started)

    runner = Runner(repo, env, execution_id, transport=transport)
    try:
        if env.get("login_config"):
            try:
                record = runner.login()
                record.pop("_raw_body", None)
                report["steps"].append(record)
                report["login"] = {"performed": True, "api": env["login_config"].get("api")}
            except _LoginFailed as e:
                record = e.record
                record.pop("_raw_body", None)
                report["steps"].append(record)
                report.update(status="error", failure_phase="login",
                              message=record.get("error"))
                report["steps"] += [_skipped(s, phase, "自动登录失败，未执行")
                                    for phase, steps in sections for s in steps]
                return _finish(report, started)
            except StepError as e:
                report.update(status="error", failure_phase="login", message=mask.mask_text(str(e)))
                report["steps"] += [_skipped(s, phase, "自动登录失败，未执行")
                                    for phase, steps in sections for s in steps]
                return _finish(report, started)

        failed_phase = None
        for phase, steps in sections:
            for step in steps:
                if failed_phase and phase != "teardown":
                    report["steps"].append(_skipped(step, phase, f"{failed_phase} 阶段已失败，未执行"))
                    continue
                record = runner.run_step(step, phase)
                if phase == "teardown" and record["status"] in ("failed", "error"):
                    if (step.get("on_failure") or "fail") == "ignore":
                        record["ignored"] = True
                        if record["status"] == "error" and "不存在" in (record.get("error") or ""):
                            record["status"] = "skipped"  # 前置没产出变量，清理无从做起
                    elif not failed_phase:
                        failed_phase = "teardown"
                report["steps"].append(record)
                if phase != "teardown" and record["status"] in ("failed", "error") and not failed_phase:
                    failed_phase = phase
        if failed_phase:
            bad = next(s for s in report["steps"]
                       if s["phase"] == failed_phase and s["status"] in ("failed", "error"))
            report["status"] = "error" if bad["status"] == "error" else "failed"
            report["failure_phase"] = failed_phase
            report["message"] = (f"{'前置条件不满足' if failed_phase == 'setup' else '执行失败'}："
                                 f"步骤「{bad['name']}」{bad.get('error') or '断言未通过'}")
        else:
            report["status"] = "passed"
        if runner.ctx.fn_ctx.get("picked_accounts"):
            report["picked_accounts"] = mask.mask_value(
                {pool: functions._account_key(acc)
                 for pool, acc in runner.ctx.fn_ctx["picked_accounts"].items()})
        return _finish(report, started)
    finally:
        runner.close()


def _finish(report: dict, started: float) -> dict:
    steps = [s for s in report["steps"] if s["phase"] != "login"]
    asserts = [a for s in report["steps"] for a in s.get("assertions") or []]
    report["summary"] = {
        "total_steps": len(steps),
        "passed_steps": sum(s["status"] == "passed" for s in steps),
        "failed_steps": sum(s["status"] in ("failed", "error") and not s.get("ignored") for s in steps),
        "skipped_steps": sum(s["status"] == "skipped" for s in steps),
        "total_assertions": len(asserts),
        "passed_assertions": sum(bool(a.get("passed")) for a in asserts),
        "failed_assertions": sum(not a.get("passed") for a in asserts),
    }
    report["duration_ms"] = int((time.time() - started) * 1000)
    report["finished_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    for s in report["steps"]:
        s.pop("_raw_body", None)
    return mask.mask_value(report)
