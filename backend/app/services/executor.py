from __future__ import annotations
"""YAML 接口用例执行引擎（M3+M5，§4.3/§15/§16）。

setup/steps/teardown 三段，teardown 必执行；五种参数来源
constant/func/ref/sql/file(multipart)；嵌套 body 叶子解析；
params（方案格式）与 body（M2 生成格式）兼容，另支持 query/path_params/headers；
断言 status_code/duration_ms/jsonpath/db（retry、eq_delta+base_ref 增量）；
poll 轮询、requires_trading_hours 跳过。登录是普通 setup 前置步骤（标 login: true），
批次内同环境+同登录请求只真正登录一次、提取变量与 cookie 缓存复用，401 自动重登刷新。
M5 include 子流程：params 覆盖子用例 constant、extract 映射回父用例、
teardown_policy defer（延迟到父用例末尾逆序）/skip、报告 sub_steps 展开明细、
子用例失败定位到具体子步骤；账号池正式租约与项目函数见 functions.py。
报告与返回一律脱敏，原始 token/密码不落盘。
"""
import copy
import json
import mimetypes
import os
import re
import threading
import time
import uuid
from datetime import datetime, time as dtime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from . import cases, dbconn, dependencies, functions, mask
from .gates import GateResult, check_sql

_ENV_REF = re.compile(r"\$\{ENV_([A-Za-z0-9_]+)\}")


class StepError(Exception):
    """参数解析/连接等执行错误（区别于断言失败）。request 为已构建的脱敏请求记录，
    网络失败时报告里也能看到实际发出的请求，不只剩一句错误。"""
    def __init__(self, message, request=None):
        super().__init__(message)
        self.request = request or {}


# ---------- 环境配置 ----------
def env_config(env) -> dict:
    """Environment 行 -> dict（未脱敏，仅引擎内部用）。"""
    return {
        "id": env.id, "name": env.name,
        "base_urls": json.loads(env.base_urls_json or "{}"),
        "headers": json.loads(env.headers_json or "{}"),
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
MISSING = object()  # 区分「字段缺失」与「字段值为 null」


def jsonpath_get(data, path: str, missing=None):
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
            return missing
    return cur[0] if len(cur) == 1 else cur


# ---------- 比较 ----------
def _decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


KNOWN_OPS = ("eq", "ne", "gt", "ge", "lt", "le", "contains", "empty", "not_empty",
             "exists", "not_exists", "length_eq", "length_gt", "length_ge",
             "length_lt", "length_le", "approx", "eq_delta")


def compare(op: str, actual, expected, tolerance=None) -> bool:
    if op.startswith("length_"):
        if not isinstance(actual, (list, tuple, dict, str)):
            return False
        return compare(op[len("length_"):], len(actual), expected)
    if op == "approx":
        da, de = _decimal(actual), _decimal(expected)
        tol = _decimal(tolerance) if tolerance is not None else Decimal("0.01")
        return da is not None and de is not None and abs(da - de) <= tol
    if op in ("eq", "ne") and (isinstance(actual, bool) or isinstance(expected, bool)):
        eq = isinstance(actual, bool) and isinstance(expected, bool) and actual == expected
        return eq if op == "eq" else not eq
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
    # 惰性分支：dict 字面量会急切求值全部比较，expected 为 None 时 gt 直接 TypeError
    # （mall 自测 AC-0003 断言 value:null 触发，整条用例 error 无步骤记录）
    try:
        if op == "eq":
            return a == e
        if op == "ne":
            return a != e
        if op == "gt":
            return a > e
        if op == "ge":
            return a >= e
        if op == "lt":
            return a < e
        if op == "le":
            return a <= e
    except TypeError:
        return False
    return False


# ---------- DB 只读查询（MySQL/SQLite，见 dbconn） ----------
def db_query(db_config: dict | None, sql: str, params: dict):
    """只允许单条只读 SELECT（G8 同规则）。返回第一行 dict 或 None。"""
    if not db_config:
        raise StepError("环境未配置数据库连接，无法执行 sql 参数来源/DB 断言（环境页「数据库连接」里填 MySQL/SQLite）")
    g = GateResult()
    check_sql(g, sql, "SQL", params)
    if g.errors:
        raise StepError(g.errors[0]["message"])
    cfg = expand_env(db_config)
    try:
        return dbconn.query_first(cfg, sql, params)
    except StepError:
        raise
    except Exception as e:
        raise StepError(dbconn.human_error(e, cfg)) from e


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
        self.fn_ctx = {"account_pool": env.get("account_pool") or {}, "repo": str(repo),
                       "environment_id": env.get("id"), "execution_id": execution_id}
        self.auth_headers: dict[str, str] = {}  # 巡检登录前置注入的鉴权头，只存内存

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


def _contains_file(v) -> bool:
    if _is_file_value(v):
        return True
    if isinstance(v, dict):
        return any(_contains_file(x) for x in v.values())
    if isinstance(v, list):
        return any(_contains_file(x) for x in v)
    return False


def _form_scalar(v) -> str:
    """form/multipart 普通字段值转字符串：None 空串、dict 转 JSON 字符串
    （嵌套对象在表单里只能以 JSON 文本传，常见服务端如此约定）。"""
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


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
                "op": op, "expected": a.get("value"), "verifies": a.get("verifies") or [],
                "description": a.get("assert") or ""}
        try:
            if atype == "status_code":
                item["actual"] = resp_status
                item["passed"] = compare(op, resp_status, a.get("value"))
            elif atype == "duration_ms":
                item["actual"] = duration_ms
                item["passed"] = compare(op, duration_ms, a.get("value"))
            elif atype == "jsonpath":
                _actual = jsonpath_get(resp_body, a.get("path") or "", missing=MISSING)
                if op not in KNOWN_OPS:
                    item.update(actual=None if _actual is MISSING else _actual, passed=False,
                                message=f"断言 op={op} 不支持（可用: {', '.join(KNOWN_OPS)}）")
                elif _actual is MISSING:
                    item.update(actual=None, passed=(op == "not_exists"),
                                message="" if op == "not_exists" else
                                f"路径 {a.get('path')} 不存在（字段缺失，与值为 null 不同）")
                elif op == "exists":
                    item.update(actual=_actual, passed=True)
                elif op == "not_exists":
                    item.update(actual=_actual, passed=False,
                                message=f"路径 {a.get('path')} 存在，实际 {_actual!r}")
                else:
                    item["actual"] = _actual
                    item["passed"] = compare(op, _actual, a.get("value"),
                                             tolerance=a.get("tolerance"))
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



class LoginCache:
    """批次级登录缓存：同环境+同登录请求（接口+账号参数）只真正登录一次。

    缓存提取变量与响应 cookie（只存内存）；每 key 一把锁，并发同账号
    只发一次登录请求，其余等待复用。401 时 invalidate 后重登刷新。"""

    def __init__(self):
        self._entries: dict[str, dict] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self.stats = {"logins": 0, "reused": 0, "relogins": 0}

    def lock_for(self, key: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())

    def get(self, key: str):
        with self._guard:
            entry = self._entries.get(key)
            return copy.deepcopy(entry) if entry else None

    def put(self, key: str, entry: dict):
        with self._guard:
            self._entries[key] = copy.deepcopy(entry)

    def invalidate(self, key: str):
        with self._guard:
            self._entries.pop(key, None)


def _login_cache_key(env_id, prebuilt) -> str:
    method, url, headers, query, body, form, files, _content = prebuilt
    payload = json.dumps({"env": env_id, "method": method, "url": url,
                          "query": query, "body": form if form is not None else body,
                          "files": [[field, part[0]] for field, part in files if part[0]],
                          "headers": headers},
                         ensure_ascii=False, sort_keys=True, default=str)
    return payload



def _extract_vars(step: dict, raw_body, raw_headers: dict):
    """按 extract 规格提取变量：值是路径字符串查响应体，
    {header: "set-cookie"} 查响应头。任一缺失返回 None。"""
    out = {}
    for var, spec in (step.get("extract") or {}).items():
        if isinstance(spec, dict) and spec.get("header"):
            value = (raw_headers or {}).get(str(spec["header"]).lower())
        else:
            path = spec.get("path") or spec.get("jsonpath") if isinstance(spec, dict) else spec
            value = jsonpath_get(raw_body, path or "", missing=MISSING)
        if value is MISSING or value is None and isinstance(spec, dict) and spec.get("header"):
            return None
        out[var] = value
    return out

def _mask_extract(step: dict, extracted: dict) -> dict:
    """提取变量脱敏：变量名或来源路径任一敏感即打码（tok 提取自 data.token 也打码）。"""
    out = {}
    for var, value in (extracted or {}).items():
        spec = (step.get("extract") or {}).get(var)
        src = spec.get("header") or spec.get("path") or "" if isinstance(spec, dict) else str(spec or "")
        if mask.is_sensitive_key(var) or mask.is_sensitive_key(str(src).rsplit(".", 1)[-1]):
            out[var] = mask.MASK if value not in (None, "") else value
        else:
            out[var] = mask.mask_value(value, var)
    return out


class Runner:
    def __init__(self, repo: Path, env: dict, execution_id: int, transport=None,
                 login_cache: LoginCache | None = None, cancel_event=None):
        self.cancel_event = cancel_event
        self.ctx = Context(repo, env, execution_id)
        self.env = env
        self.client = httpx.Client(timeout=30, transport=transport, follow_redirects=True, trust_env=False)
        self.repo = repo
        self._case_map = None
        self.deferred = []  # include 子用例延迟 teardown 栈（LIFO 逆序执行）
        self.login_cache = login_cache or LoginCache()
        self.auth_entries: list[dict] = []  # 本用例已执行的登录前置（401 重登用）
        self.login_stats = {"performed": 0, "reused": 0, "relogin": 0}

    def case_map(self):
        if self._case_map is None:
            self._case_map = dependencies.case_map(self.repo)
        return self._case_map

    def close(self):
        self.client.close()
        functions.release_leases(self.ctx.fn_ctx)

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
        if ctx.auth_headers and not skip_auth:
            headers.update(ctx.auth_headers)
        for k, v in (step.get("headers") or {}).items():
            headers[str(k)] = str(expand_env(resolve(ctx, v)))
        # body_type: form -> urlencoded；multipart -> multipart/form-data（无文件字段
        # 也必须真 multipart，不能退化 urlencoded 被服务端拒）。body 里有 file 字段
        # 时无论 body_type 如何都走 multipart（文件无法 urlencode/JSON）。
        # 列表值展开为重复字段（同名多 part，httpx/常见服务端兼容），dict 值转 JSON 字符串。
        body_type = str(step.get("body_type") or "").lower()
        files, form, content = [], None, None
        if body_type in ("form", "multipart"):
            if body is None:
                body = {}
            if not isinstance(body, dict):
                raise StepError(f"body_type={body_type} 时 body 必须是字段对象")
        has_file = isinstance(body, dict) and any(_contains_file(v) for v in body.values())
        if body_type == "form" and not has_file:
            form = {}
            for k, v in body.items():
                values = [_form_scalar(x) for x in v] if isinstance(v, list) else [_form_scalar(v)]
                if values:
                    form[k] = values[0] if len(values) == 1 else values
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded;charset=utf-8")
            body = None
        elif body_type == "multipart" or has_file:
            form = {}
            for field, v in body.items():
                for item in v if isinstance(v, list) else [v]:
                    if _is_file_value(item):
                        rel = item["__file__"]
                        fpath = (ctx.repo / "files" / rel).resolve()
                        if (ctx.repo / "files").resolve() not in fpath.parents or not fpath.is_file():
                            raise StepError(f"文件参数 {field} 引用的 files/{rel} 不存在")
                        files.append((field, (fpath.name, fpath.read_bytes(),
                                              mimetypes.guess_type(fpath.name)[0]
                                              or "application/octet-stream")))
                    elif _contains_file(item):
                        raise StepError(f"文件参数 {field} 必须是 body 顶层字段"
                                        "（或顶层字段的列表元素），不能嵌在对象里")
                    else:
                        text = _form_scalar(item)
                        # 普通字段也进 files 列表（filename=None）：httpx 只在有 files 时
                        # 发 multipart，这样无文件字段也不退化成 urlencoded
                        files.append((field, (None, text)))
                        form.setdefault(field, []).append(text)
            form = {k: vs[0] if len(vs) == 1 else vs for k, vs in form.items()}
            # 去掉手写 Content-Type（无 boundary 会让服务端解析失败），由 httpx 生成带 boundary 的
            headers = {k: v for k, v in headers.items() if k.lower() != "content-type"}
            if not files:  # 空 multipart：httpx 无 part 时不发 Content-Type，手工拼合法空体
                boundary = uuid.uuid4().hex
                content = f"--{boundary}--\r\n".encode()
                headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
            body = None
        url = base.rstrip("/") + "/" + path.lstrip("/")
        return method, url, headers, query, body, form, files, content

    def _send(self, step: dict, skip_auth=False, prebuilt=None):
        method, url, headers, query, body, form, files, content = \
            prebuilt or self._build_request(step, skip_auth)
        # 先构建脱敏请求记录：网络失败时也随异常带进报告，排查不用猜发了什么
        file_report: dict = {}
        for field, part in files:
            if part[0] is None:
                continue
            entry = {"filename": part[0], "size": len(part[1])}
            if field in file_report:
                prev = file_report[field]
                file_report[field] = prev + [entry] if isinstance(prev, list) else [prev, entry]
            else:
                file_report[field] = entry
        body_type = ("multipart" if files or content is not None else
                     "form" if form is not None else
                     "json" if body is not None else "none")
        request = {"method": method, "url": mask.mask_url(url),
                   "headers": mask.mask_value(headers), "query": mask.mask_value(query),
                   "body_type": body_type,
                   "body": mask.mask_value(form if form is not None else body),
                   "files": file_report}
        try:
            timeout = float(step.get("timeout") or 30)
        except (TypeError, ValueError):
            raise StepError(f"步骤 timeout={step.get('timeout')!r} 不是数字（秒）", request=request)
        follow = step.get("follow_redirects")
        started = time.time()
        try:
            resp = self.client.request(method, url, headers=headers, params=query or None,
                                       json=body if form is None and body is not None else None,
                                       data=form if not files and content is None else None,
                                       files=files or None, content=content,
                                       follow_redirects=True if follow is None else bool(follow),
                                       timeout=timeout)
        except httpx.HTTPError as e:
            raise StepError(f"请求失败 {method} {mask.mask_url(url)}（超时阈值 {timeout:g}s）: "
                            f"{type(e).__name__} {e}", request=request) from e
        duration = int((time.time() - started) * 1000)
        try:
            resp_body = resp.json()
        except ValueError:
            resp_body = resp.text
        # 报告体截断：原始体供断言/提取，报告只存前 200KB 并标注，防大包撑爆报告/内存
        report_body, truncated = resp_body, False
        if isinstance(resp_body, str) and len(resp_body) > 200_000:
            report_body = resp_body[:200_000] + f"\n…（响应文本共 {len(resp_body)} 字符，报告截断）"
            truncated = True
        elif not isinstance(resp_body, str):
            _dump = json.dumps(resp_body, ensure_ascii=False, default=str)
            if len(_dump) > 200_000:
                report_body = _dump[:200_000] + f"\n…（响应 JSON 共 {len(_dump)} 字符，报告截断，断言/提取仍用完整响应）"
                truncated = True
        response = {"status_code": resp.status_code,
                    "headers": mask.mask_value(dict(resp.headers)),
                    "body": mask.mask_value(report_body), "truncated": truncated,
                    "redirects": [{"status_code": h.status_code,
                                   "location": mask.mask_url(h.headers.get("location", ""))}
                                  for h in resp.history]}
        return request, response, resp_body, duration, dict(resp.headers)

    def _request_step(self, step: dict, phase: str, skip_auth=False, prebuilt=None) -> dict:
        """发一次请求；401 且本用例有登录前置时重登刷新后重试一次。
        返回步骤记录（含未脱敏 _raw_body/_raw_headers 供提取，落盘前删除）。"""
        request, response, raw_body, duration, raw_headers = self._send(step, skip_auth, prebuilt)
        relogin = False
        if response["status_code"] == 401 and not skip_auth and self.auth_entries \
                and not step.get("login"):
            self._relogin_all()  # 重登失败抛 StepError，步骤记 error
            relogin = True
            request, response, raw_body, duration, raw_headers = self._send(step, skip_auth)
        record = {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
                  "status": "passed", "duration_ms": duration, "attempts": 1,
                  "started_at": datetime.now().isoformat(timespec="milliseconds"),
                  "request": request, "response": response, "assertions": [],
                  "extract": {}, "error": None, "_raw_body": raw_body,
                  "_raw_headers": raw_headers}
        if relogin:
            record["relogin"] = True
            record["message"] = "401 已自动重登后重试"
        return record

    # ---------- 登录前置（login: true）+ 批次缓存 ----------
    def _apply_login_entry(self, entry: dict, step_name: str, step: dict | None = None):
        vars_ = copy.deepcopy(entry["vars"])
        if step:
            # 不同用例提取变量名可不同（token_head vs tokenHead），按 extract 路径对齐改名
            by_spec = {str(spec): vars_[var] for var, spec in
                       (entry.get("extract_specs") or {}).items() if var in vars_}
            renamed = {}
            for var, spec in (step.get("extract") or {}).items():
                if str(spec) in by_spec:
                    renamed[var] = by_spec[str(spec)]
                elif var in vars_:
                    renamed[var] = vars_[var]
            if renamed:
                vars_ = renamed
        self.ctx.vars[step_name] = vars_
        for name, value in (entry.get("cookies") or {}).items():
            self.client.cookies.set(name, value)

    def _do_login_request(self, step: dict, phase: str, prebuilt) -> tuple[dict, dict]:
        """真正发登录请求，返回 (record, cache_entry)；断言/提取在 run_step 统一做，
        这里只发请求并捕获 cookie。"""
        record = self._request_step(step, phase, skip_auth=True, prebuilt=prebuilt)
        cookies = {}
        for name, value in self.client.cookies.items():
            cookies[name] = value
        return record, {"vars": {}, "cookies": cookies}

    def _relogin_all(self):
        """401：失效本用例登录缓存并逐个重登刷新提取变量与 cookie。"""
        for entry in self.auth_entries:
            key = entry["key"]
            with self.login_cache.lock_for(key):
                self.login_cache.invalidate(key)
                record, fresh = self._do_login_request(entry["step"], "setup", entry["prebuilt"])
                raw = record.pop("_raw_body", None)
                raw_headers = record.pop("_raw_headers", {})
                extracted = _extract_vars(entry["step"], raw, raw_headers)
                if record["response"].get("status_code", 0) >= 400 or extracted is None:
                    raise StepError(f"401 重登失败：登录前置「{entry['step'].get('name', '')}」"
                                    f"返回 {record['response'].get('status_code')}")
                fresh["vars"] = extracted
                fresh["extract_specs"] = dict(entry["step"].get("extract") or {})
                self.login_cache.put(key, fresh)
                self.login_cache.stats["relogins"] += 1
                self.login_stats["relogin"] += 1
                self._apply_login_entry(fresh, entry["step"].get("name", ""))
                for hname, tmpl in (entry.get("auth_headers") or {}).items():
                    self.ctx.auth_headers[hname] = tmpl.format(**extracted)

    def run_step(self, step: dict, phase: str, depth: int = 0,
                 include_path: list | None = None) -> dict:
        include_path = include_path or []
        if step.get("include"):
            return self._run_include(step, phase, depth, include_path)
        started = time.time()
        try:
            if step.get("login"):
                return self._run_login_step(step, phase, depth, include_path, started)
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
            raw_headers = record.pop("_raw_headers", {})
            extracted = {}
            for var, spec in (step.get("extract") or {}).items():
                one = _extract_vars({"extract": {var: spec}}, raw, raw_headers)
                if one is None:
                    if record["status"] == "passed":
                        record["status"] = "failed"
                    record["error"] = (record.get("error") or "") + f"提取变量 {var} 失败：响应无 {spec}；"
                else:
                    extracted[var] = one[var]
            self.ctx.vars[step.get("name", "")] = extracted
            record["extract"] = _mask_extract(step, extracted)
            record["duration_ms"] = int((time.time() - started) * 1000) or record["duration_ms"]
            record.update(depth=depth, include_path=include_path,
                          case_id=include_path[-1] if include_path else None)
            return record
        except StepError as e:
            return {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
                    "status": "error", "duration_ms": int((time.time() - started) * 1000),
                    "attempts": 1, "request": getattr(e, "request", {}) or {},
                    "response": {}, "assertions": [],
                    "started_at": datetime.fromtimestamp(started).isoformat(timespec="milliseconds"),
                    "extract": {}, "error": mask.mask_text(str(e)),
                    "depth": depth, "include_path": include_path,
                    "case_id": include_path[-1] if include_path else None}

    # ---------- M5 include 子流程 ----------
    def _run_login_step(self, step: dict, phase: str, depth: int,
                        include_path: list, started: float) -> dict:
        """登录前置：批次缓存命中则复用提取变量+cookie 不发请求；
        未命中真正登录并写入缓存。记录标注 login_reused。"""
        prebuilt = self._build_request(step, skip_auth=True)
        key = _login_cache_key(self.env.get("id"), prebuilt)
        entry = {"key": key, "step": copy.deepcopy(step), "prebuilt": prebuilt}
        if entry not in self.auth_entries:
            self.auth_entries.append(entry)
        with self.login_cache.lock_for(key):
            cached = self.login_cache.get(key)
            if cached:
                self.login_cache.stats["reused"] += 1
                self.login_stats["reused"] += 1
                self._apply_login_entry(cached, step.get("name", ""), step)
                return {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
                        "status": "passed", "duration_ms": 0, "attempts": 0,
                        "request": {}, "response": {}, "assertions": [],
                        "extract": _mask_extract(step, cached["vars"]), "error": None,
                        "login": True, "login_reused": True,
                        "message": "登录态复用批次缓存，未重复登录",
                        "depth": depth, "include_path": include_path,
                        "case_id": include_path[-1] if include_path else None}
            record, fresh = self._do_login_request(step, phase, prebuilt)
            record["assertions"] = eval_assertions(
                self.ctx, step, record["response"]["status_code"],
                record["_raw_body"], record["duration_ms"])
            record["status"] = "passed" if all(a["passed"] for a in record["assertions"]) else "failed"
            raw = record.pop("_raw_body", None)
            raw_headers = record.pop("_raw_headers", {})
            extracted = _extract_vars(step, raw, raw_headers)
            if extracted is None:
                if record["status"] == "passed":
                    record["status"] = "failed"
                record["error"] = (record.get("error") or "") + "登录提取变量失败：响应无对应字段；"
                extracted = {}
            self.ctx.vars[step.get("name", "")] = extracted
            record["extract"] = _mask_extract(step, extracted)
            record["login"] = True
            record["login_reused"] = False
            if record["status"] == "passed":
                fresh["vars"] = extracted
                fresh["extract_specs"] = dict(step.get("extract") or {})
                self.login_cache.put(key, fresh)
                self.login_cache.stats["logins"] += 1
                self.login_stats["performed"] += 1
            record["duration_ms"] = int((time.time() - started) * 1000) or record["duration_ms"]
            record.update(depth=depth, include_path=include_path,
                          case_id=include_path[-1] if include_path else None)
            return record

    def _run_sections(self, case: dict, phases, depth: int, include_path: list):
        """按段执行 setup/steps/teardown；失败后跳过非 teardown 段，teardown 必执行。
        返回 (records, failed_phase)。"""
        records, failed_phase = [], None
        for phase in phases:
            for step in case.get(phase) or []:
                if (self.cancel_event is not None and self.cancel_event.is_set()
                        and phase != "teardown" and not failed_phase):
                    failed_phase = "cancelled"
                if failed_phase and phase != "teardown":
                    rec = _skipped(step, phase, "已取消，未执行" if failed_phase == "cancelled"
                                   else f"{failed_phase} 阶段已失败，未执行")
                    rec.update(depth=depth, include_path=include_path,
                               case_id=include_path[-1] if include_path else None)
                    records.append(rec)
                    continue
                record = self.run_step(step, phase, depth, include_path)
                if phase == "teardown" and record["status"] in ("failed", "error"):
                    if (step.get("on_failure") or "fail") == "ignore":
                        record["ignored"] = True
                        if record["status"] == "error" and "不存在" in (record.get("error") or ""):
                            record["status"] = "skipped"  # 前置没产出变量，清理无从做起
                    elif not failed_phase:
                        failed_phase = "teardown"
                records.append(record)
                if phase != "teardown" and record["status"] in ("failed", "error") \
                        and not failed_phase:
                    failed_phase = phase
        return records, failed_phase

    def _run_include(self, step: dict, phase: str, depth: int, include_path: list) -> dict:
        started = time.time()
        child_id = step["include"]
        policy = step.get("teardown_policy") or "defer"
        record = {"phase": phase, "name": step.get("name", ""), "api": f"include {child_id}",
                  "include": child_id, "child_case_id": child_id, "teardown_policy": policy,
                  "status": "passed", "duration_ms": 0, "attempts": 1, "request": {},
                  "response": {}, "assertions": [], "extract": {}, "error": None,
                  "sub_steps": [], "depth": depth, "include_path": include_path,
                  "case_id": include_path[-1] if include_path else None}

        def fail(message):
            record.update(status="error", error=mask.mask_text(message),
                          duration_ms=int((time.time() - started) * 1000))
            self.ctx.vars[step.get("name", "")] = {}
            return record

        if depth + 1 > 3:
            return fail(f"include 深度超过 3 层: {' -> '.join(include_path + [child_id])}")
        if child_id in include_path:
            return fail(f"include 循环引用: {' -> '.join(include_path + [child_id])}")
        child = self.case_map().get(child_id)
        if not child:
            return fail(f"include 子用例 {child_id} 不存在")
        if child.get("status") == "deprecated":
            return fail(f"include 子用例 {child_id} 已 deprecated，不能引用")
        if policy not in ("defer", "skip"):
            return fail(f"teardown_policy={policy} 不合法（defer/skip）")
        # params 覆盖值在父上下文解析（可 ref 父步骤 / pick_account / func）
        try:
            overrides = {}
            for name, spec in (step.get("params") or {}).items():
                overrides[name] = expand_env(resolve(self.ctx, spec)) \
                    if isinstance(spec, dict) and "source" in spec else spec
        except StepError as e:
            return fail(f"include {child_id} params 解析失败: {e}")
        child = copy.deepcopy({k: v for k, v in child.items()
                               if k not in ("file", "raw_yaml")})
        _apply_overrides(child, overrides)
        record["params_override"] = mask.mask_value(overrides)
        record["child_title"] = child.get("title", "")

        parent_vars = self.ctx.vars
        param_vars = {}
        for name, spec in dependencies.declared_params(child).items():
            param_vars[name] = spec.get("value") if isinstance(spec, dict) \
                and spec.get("source") == "constant" else spec
        param_vars.update(overrides)
        self.ctx.vars = {"params": param_vars}
        try:
            sub_records, failed_phase = self._run_sections(
                child, ("setup", "steps"), depth + 1, include_path + [child_id])
            record["sub_steps"] = sub_records
            if policy == "defer" and child.get("teardown"):
                self.deferred.append({"case": child, "vars": copy.deepcopy(self.ctx.vars),
                                      "include_step": step.get("name", ""),
                                      "child_id": child_id, "depth": depth + 1,
                                      "include_path": include_path + [child_id]})
                record["teardown_deferred"] = True
            elif policy == "skip":
                record["teardown_skipped"] = True
            # extract 映射：子变量（扁平或 步骤.变量）-> 父用例变量
            flat = {}
            for step_vars in self.ctx.vars.values():
                flat.update(step_vars)
            mapped, missing = {}, []
            for var, src in (step.get("extract") or {}).items():
                src = str(src)
                if "." in src:
                    s_name, s_var = src.rsplit(".", 1)
                    if s_var in self.ctx.vars.get(s_name, {}):
                        mapped[var] = self.ctx.vars[s_name][s_var]
                    else:
                        missing.append(src)
                elif src in flat:
                    mapped[var] = flat[src]
                else:
                    missing.append(src)
        finally:
            self.ctx.vars = parent_vars
        self.ctx.vars[step.get("name", "")] = mapped
        record["extract"] = mask.mask_value(mapped)
        record["duration_ms"] = int((time.time() - started) * 1000)
        if failed_phase:
            bad = _first_bad(sub_records)
            record["status"] = bad["status"] if bad else "failed"
            record["failure_phase"] = failed_phase
            record["error"] = mask.mask_text(
                f"子用例 {child_id}《{child.get('title', '')}》失败定位："
                f"{bad['phase'] if bad else failed_phase} 步骤「{bad['name'] if bad else '?'}」"
                f"{(bad.get('error') if bad else '') or '断言未通过'}")
        elif missing:
            record["status"] = "error"
            record["error"] = f"include {child_id} extract 映射变量不存在: {', '.join(missing)}"
        return record

    def run_deferred(self):
        """父用例末尾逆序执行 defer 的子用例 teardown。返回 (records, 是否失败)。"""
        records, failed = [], False
        while self.deferred:
            item = self.deferred.pop()  # LIFO：后 include 的先清理
            parent_vars = self.ctx.vars
            self.ctx.vars = copy.deepcopy(item["vars"])
            try:
                sub, failed_phase = self._run_sections(
                    item["case"], ("teardown",), item["depth"], item["include_path"])
            finally:
                self.ctx.vars = parent_vars
            for rec in sub:
                rec.update(deferred_from=item["include_step"],
                           child_case_id=item["child_id"], teardown_policy="defer")
            records += sub
            failed = failed or bool(failed_phase)
        return records, failed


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


def _apply_overrides(child: dict, overrides: dict):
    """params 覆盖子用例 constant：顶层声明 + 各步骤参数叶子同名字段。"""
    if not overrides:
        return
    for key in ("params", "variables", "defaults"):
        if isinstance(child.get(key), dict):
            for name in overrides:
                if name in child[key]:
                    child[key][name] = {"source": "constant",
                                        "value": copy.deepcopy(overrides[name])}

    def walk(node):
        if isinstance(node, dict):
            for k, v in list(node.items()):
                if k in overrides and isinstance(v, dict) and v.get("source") == "constant":
                    node[k] = {"source": "constant", "value": copy.deepcopy(overrides[k])}
                else:
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for _phase, step in dependencies.all_steps(child):
        if step.get("include"):
            walk(step.get("params") or {})
        else:
            for container in dependencies.PARAM_CONTAINERS:
                walk(step.get(container) or {})


def _leaf_steps(records):
    """展开 sub_steps 到叶子步骤（include 汇总记录本身不重复计数）。"""
    out = []
    for r in records:
        if r.get("sub_steps"):
            out += _leaf_steps(r["sub_steps"])
        else:
            out.append(r)
    return out


def _first_bad(records):
    for r in _leaf_steps(records):
        if r["status"] in ("failed", "error") and not r.get("ignored"):
            return r
    return None


def _skipped(step: dict, phase: str, reason: str) -> dict:
    rec = {"phase": phase, "name": step.get("name", ""), "api": step.get("api", ""),
           "status": "skipped", "duration_ms": 0, "attempts": 0, "request": {},
           "response": {}, "assertions": [], "extract": {}, "error": reason}
    if step.get("include"):
        rec.update(api=f"include {step['include']}", include=step["include"],
                   child_case_id=step["include"], sub_steps=[])
    return rec


def run_case(repo: Path, env: dict, case: dict, execution_id: int, transport=None,
             login_cache: LoginCache | None = None, cancel_event=None) -> dict:
    """执行一条接口用例，返回脱敏报告 dict（不落盘，调用方写文件+落库）。"""
    started = time.time()
    started_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="milliseconds")
    report = {"execution_id": execution_id, "api_case_id": case.get("id"),
              "title": case.get("title", ""), "environment_id": env.get("id"),
              "environment_name": env.get("name", ""), "status": "running",
              "failure_phase": None, "started_at": started_at, "steps": [],
              "message": None, "login": {"performed": 0, "reused": 0, "relogin": 0}}
    sections = [(phase, case.get(phase) or []) for phase in ("setup", "steps", "teardown")]

    if case.get("requires_trading_hours") and not in_trading_hours(case):
        report.update(status="skipped",
                      message="当前不在交易时段（工作日 09:30-11:30/13:00-15:00），按 requires_trading_hours 跳过，不判失败")
        report["steps"] = [_skipped(s, phase, "非交易时段跳过")
                           for phase, steps in sections for s in steps]
        return _finish(report, started)

    runner = Runner(repo, env, execution_id, transport=transport, login_cache=login_cache,
                    cancel_event=cancel_event)
    try:
        records, failed_phase = runner._run_sections(
            case, ("setup", "steps", "teardown"), 0, [case.get("id")])
        report["steps"] += records
        deferred_records, deferred_failed = runner.run_deferred()
        report["steps"] += deferred_records
        if deferred_failed and not failed_phase:
            failed_phase = "teardown"
        if failed_phase == "cancelled":
            report.update(status="cancelled", failure_phase="cancelled",
                          message="已取消：后续步骤未执行")
        elif failed_phase:
            bad = _first_bad(report["steps"])
            report["status"] = "error" if bad["status"] == "error" else "failed"
            report["failure_phase"] = failed_phase
            where = " -> ".join(x for x in (bad.get("include_path") or []) if x)
            report["message"] = (f"{'前置条件不满足' if failed_phase == 'setup' else '执行失败'}："
                                 f"{where + ' ' if where else ''}步骤「{bad['name']}」"
                                 f"{bad.get('error') or '断言未通过'}")
        else:
            report["status"] = "passed"
        report["login"] = dict(runner.login_stats)
        if runner.ctx.fn_ctx.get("picked_accounts"):
            report["picked_accounts"] = mask.mask_value(
                {pool: functions._account_key(acc)
                 for pool, acc in runner.ctx.fn_ctx["picked_accounts"].items()})
        return _finish(report, started)
    finally:
        runner.close()


def _finish(report: dict, started: float) -> dict:
    steps = _leaf_steps(report["steps"])
    asserts = [a for s in _leaf_steps(report["steps"]) for a in s.get("assertions") or []]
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
    report["finished_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="milliseconds")
    for s in _leaf_steps(report["steps"]) + report["steps"]:
        s.pop("_raw_body", None)
        s.pop("_raw_headers", None)
    return mask.mask_value(report)
