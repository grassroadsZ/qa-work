from __future__ import annotations
"""函数注册表（§4.3/§16，M5）：内置函数 + 资产仓库 functions/*.py 项目函数。

- 项目函数 importlib 动态加载（按文件 mtime 缓存），与内置重名时项目优先并标注
  overrides_builtin；pick_account 为保留名，项目函数不能覆盖正式租约逻辑。
- 自定义函数 AST 白名单（G10）：只允许纯计算 import（math/datetime/decimal 等），
  禁文件/网络/OS/动态执行；加载前校验，不过的文件不注册并在清单里标注错误。
- 项目函数在独立子进程执行，5 秒超时强杀，死循环不拖垮平台进程。
- pick_account 正式租约：account_leases 表（environment+pool+account 唯一约束），
  TTL 600 秒过期释放，执行结束 finally 释放（executor Runner.close 调 release_leases），
  池空等待 600 秒（排队）后报环境资源不足；BEGIN IMMEDIATE 事务保证并发不重复分配。
"""
import ast
import hashlib
import re as _re
import importlib.util
import inspect
import multiprocessing
import os
import random
import sqlite3
import time
import uuid as _uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

LEASE_TTL_SECONDS = int(os.environ.get("QA_WORK_ACCOUNT_LEASE_TTL_SECONDS", "600"))
LEASE_WAIT_SECONDS = float(os.environ.get("QA_WORK_ACCOUNT_LEASE_WAIT_SECONDS", "600"))
FUNCTION_TIMEOUT_SECONDS = float(os.environ.get("QA_WORK_FUNCTION_TIMEOUT_SECONDS", "5"))
FUNCTION_MEMORY_MB = int(os.environ.get("QA_WORK_FUNCTION_MEMORY_MB", "2048"))


# ---------- 内置函数 ----------
def _id_card_check(body17: str) -> str:
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    codes = "10X98765432"
    return codes[sum(int(d) * w for d, w in zip(body17, weights)) % 11]


def random_phone(prefix: str = "") -> str:
    head = prefix or random.choice(["130", "131", "135", "136", "137", "138", "139",
                                     "150", "151", "158", "159", "186", "188", "189"])
    return head + "".join(random.choices("0123456789", k=11 - len(head)))


def random_id_card(birth: str = "19900101", area: str = "420106") -> str:
    body = f"{area}{birth}{random.randint(100, 999)}"
    return body + _id_card_check(body)


def random_bank_card(prefix: str = "622202") -> str:
    body = prefix + "".join(random.choices("0123456789", k=15 - len(prefix)))
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return body + str((10 - total % 10) % 10)


def random_string(length: int = 8, prefix: str = "") -> str:
    return prefix + "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=int(length)))


def random_int(min: int = 1, max: int = 100) -> int:
    return random.randint(int(min), int(max))


def uuid() -> str:
    return str(_uuid.uuid4())


def timestamp() -> int:
    return int(datetime.now().timestamp())


def timestamp_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


def today(format: str = "%Y%m%d") -> str:
    return date.today().strftime(format)


def now(format: str = "%Y-%m-%d %H:%M:%S") -> str:
    return datetime.now().strftime(format)


def date_offset(days: int = 0, format: str = "%Y%m%d") -> str:
    return (date.today() + timedelta(days=int(days))).strftime(format)


def next_trading_day(offset: int = 1, format: str = "%Y%m%d") -> str:
    """简单版交易日：跳过周末（节假日口径由项目自定义函数覆盖）。"""
    d, left = date.today(), int(offset)
    step = 1 if left >= 0 else -1
    while left:
        d += timedelta(days=step)
        if d.weekday() < 5:
            left -= step
    return d.strftime(format)


def bearer(token: str = "") -> str:
    """拼 Authorization 头：Bearer <token>（token 用 ref 引用登录前置提取值）。"""
    return f"Bearer {token}"


def concat(prefix: str = "", value: str = "", suffix: str = "") -> str:
    return f"{prefix}{value}{suffix}"


def md5(text: str = "") -> str:
    return hashlib.md5(str(text).encode()).hexdigest()


def sha256(text: str = "") -> str:
    return hashlib.sha256(str(text).encode()).hexdigest()


_REGISTRY = {
    "random_phone": (random_phone, "随机手机号", {"prefix": "138"}),
    "random_id_card": (random_id_card, "随机身份证号（校验位正确）", {"birth": "19900101"}),
    "random_bank_card": (random_bank_card, "随机银行卡号（Luhn 校验位正确）", {}),
    "random_string": (random_string, "随机字符串", {"length": 8, "prefix": ""}),
    "random_int": (random_int, "随机整数", {"min": 1, "max": 100}),
    "uuid": (uuid, "UUID", {}),
    "timestamp": (timestamp, "当前时间戳（秒）", {}),
    "timestamp_ms": (timestamp_ms, "当前时间戳（毫秒）", {}),
    "today": (today, "今天日期", {"format": "%Y%m%d"}),
    "now": (now, "当前时间", {"format": "%Y-%m-%d %H:%M:%S"}),
    "date_offset": (date_offset, "日期偏移", {"days": 1, "format": "%Y%m%d"}),
    "next_trading_day": (next_trading_day, "下一交易日（简单版跳周末）", {"offset": 1}),
    "bearer": (bearer, "拼 Bearer 鉴权头（token 用 ref）", {"token": ""}),
    "concat": (concat, "字符串拼接 prefix+value+suffix", {"prefix": "", "value": "", "suffix": ""}),
    "md5": (md5, "MD5 签名", {"text": ""}),
    "sha256": (sha256, "SHA256 签名", {"text": ""}),
    "pick_account": (None, "从环境账号池取账号（account_leases 正式租约，TTL600s）",
                     {"pool": "funded", "field": "cust_id"}),
}


# ---------- AST 白名单（G10） ----------
ALLOWED_IMPORTS = {"math", "decimal", "datetime", "random", "hashlib", "hmac", "base64",
                   "json", "re", "string", "uuid", "calendar", "itertools", "functools",
                   "collections", "statistics", "fractions", "time"}
BANNED_NAMES = {"open", "eval", "exec", "compile", "__import__", "input", "globals",
                "locals", "vars", "getattr", "setattr", "delattr", "hasattr",
                "breakpoint", "exit", "quit", "help", "memoryview", "object",
                "super", "type", "dir"}
_FORMAT_DUNDER = _re.compile(r"\{[^{}]*__\w+__")
BANNED_ATTRS = {"system", "popen", "run", "call", "check_output", "connect", "request",
                "urlopen", "socket", "remove", "unlink", "rmdir", "mkdir", "rename",
                "write", "writelines", "read", "readline", "readlines", "seek",
                "truncate", "flush", "close", "send", "recv", "bind", "listen",
                "accept", "fork", "kill", "execv", "execve", "spawnl", "spawnv",
                "getenv", "environ", "putenv", "chdir", "listdir", "walk", "glob",
                "Formatter", "getnode"}


def _is_literal(node) -> bool:
    """顶层赋值/默认参数只允许字面量：它们在平台进程加载模块时就求值，
    "a"*10**9 这类表达式会直接在平台进程里吃内存，必须拦在 AST 层。"""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return isinstance(node.operand, ast.Constant) \
            and isinstance(node.operand.value, (int, float))
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_is_literal(e) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(k is not None and _is_literal(k) and _is_literal(v)
                   for k, v in zip(node.keys, node.values))
    return False


def _is_simple_annotation(node) -> bool:
    """注解在加载期于平台进程求值，只允许类型名/字面量形态，
    禁调用与运算（time.sleep(...)、"a"*10**9 这类注解会挂/吃爆平台进程）。"""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (str, type(None)))
    if isinstance(node, ast.Name):
        return True
    if isinstance(node, ast.Attribute):
        return _is_simple_annotation(node.value)
    if isinstance(node, ast.Subscript):
        return _is_simple_annotation(node.value) and _is_simple_annotation(node.slice)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(_is_simple_annotation(e) for e in node.elts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _is_simple_annotation(node.left) and _is_simple_annotation(node.right)
    return False


def validate_function_code(code: str, filename: str = "project_funcs.py") -> list[str]:
    """G10：纯计算白名单。返回错误列表，空表示通过。"""
    errors = []
    try:
        tree = ast.parse(code or "", filename=filename)
    except SyntaxError as e:
        return [f"{filename} 语法错误: {e.msg}（第 {e.lineno} 行）"]
    funcs = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # 模块 docstring
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.FunctionDef):
            funcs.append(node)
            continue
        if isinstance(node, ast.Assign):
            if _is_literal(node.value):
                continue  # 顶层常量赋值（只允许字面量，加载期在平台进程求值）
            errors.append(f"{filename} 第 {node.lineno} 行顶层赋值只允许字面量常量"
                          "（加载期在平台进程求值），表达式请放进函数里")
            continue
        errors.append(f"{filename} 顶层只允许 import/函数定义/常量赋值，"
                      f"第 {node.lineno} 行是 {type(node).__name__}")
    if not funcs:
        errors.append(f"{filename} 没有定义任何函数")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    errors.append(f"import {alias.name} 不在白名单（只允许纯计算模块: "
                                  f"{', '.join(sorted(ALLOWED_IMPORTS))}），禁止文件/网络/OS 访问")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if node.level or mod not in ALLOWED_IMPORTS:
                errors.append(f"from {node.module or '.'} import 不在白名单，禁止文件/网络/OS 访问")
            if any(a.name == "*" for a in node.names):
                errors.append("禁止 from ... import *")
            for a in node.names:
                if a.name.startswith("_") or a.name in BANNED_NAMES or a.name in BANNED_ATTRS:
                    errors.append(f"禁止 from {node.module} import {a.name}（反射/文件/网络类能力不在白名单）")
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            errors.append(f"禁止使用 {node.id}（动态执行/文件/反射类能力不在白名单）")
        elif isinstance(node, ast.Name) and _re.fullmatch(r"__\w+__", node.id):
            # 裸 __builtins__/__file__ 等模块魔术名：拿到 __builtins__ 即可动态 import os
            errors.append(f"禁止使用魔术名 {node.id}（自定义函数只做纯计算）")
        elif isinstance(node, ast.arg) and _re.fullmatch(r"__\w+__", node.arg):
            errors.append(f"禁止魔术参数名 {node.arg}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and _FORMAT_DUNDER.search(node.value):
            # "{0.__class__}".format(x) 绕过 AST 属性检查，能读到魔术属性/globals
            errors.append("禁止在 format 字符串里访问魔术属性（如 {0.__class__}），"
                          "自定义函数只做纯计算")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                errors.append(f"禁止访问私有/魔术属性 .{node.attr}")
            elif node.attr in BANNED_ATTRS:
                errors.append(f"禁止调用 .{node.attr}（文件/网络/OS 类能力不在白名单）")
            elif node.attr in ("format", "format_map") and not (
                    isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)):
                # 动态拼 format 字符串（"+"__cl"+"ass__"、chr 拼）可绕过魔术属性检查读 globals
                errors.append("format/format_map 只允许字面量字符串模板"
                              "（动态拼模板可访问魔术属性，禁止）")
        elif isinstance(node, (ast.AsyncFunctionDef, ast.ClassDef, ast.Global, ast.Nonlocal)):
            errors.append(f"禁止 {type(node).__name__}（自定义函数只做纯计算）")
        elif isinstance(node, ast.FunctionDef):
            if node.decorator_list:
                errors.append(f"函数 {node.name} 禁止装饰器")
            annotations = [a.annotation for a in
                           list(node.args.posonlyargs) + list(node.args.args)
                           + list(node.args.kwonlyargs) if a.annotation]
            if node.args.vararg and node.args.vararg.annotation:
                annotations.append(node.args.vararg.annotation)
            if node.args.kwarg and node.args.kwarg.annotation:
                annotations.append(node.args.kwarg.annotation)
            if node.returns:
                annotations.append(node.returns)
            if any(not _is_simple_annotation(a) for a in annotations):
                errors.append(f"函数 {node.name} 注解只允许类型名/字面量"
                              "（注解在加载期于平台进程求值，禁止调用/运算）")
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d]:
                if not _is_literal(default):
                    errors.append(f"函数 {node.name} 默认参数只允许字面量"
                                  "（加载期在平台进程求值，禁止表达式/函数调用）")
            if node.name == "pick_account":
                errors.append("pick_account 是保留名（正式账号租约），项目函数不能覆盖")
    return sorted(set(errors))


def _signature(fn) -> dict:
    params, required = {}, []
    for name, p in inspect.signature(fn).parameters.items():
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            params[name] = "**" if p.kind == p.VAR_KEYWORD else "*"
            continue
        params[name] = None if p.default is inspect.Parameter.empty else p.default
        if p.default is inspect.Parameter.empty:
            required.append(name)
    return {"params": params, "required": required}


# ---------- 项目函数动态加载 ----------
_cache: dict[tuple, dict] = {}


_SAFE_BUILTIN_NAMES = (
    "abs all any ascii bin bool bytearray bytes callable chr complex dict divmod "
    "enumerate filter float format frozenset hash hex int isinstance issubclass iter "
    "len list map max min next oct ord pow print range repr reversed round set slice "
    "sorted str sum tuple zip "
    "ArithmeticError AssertionError AttributeError Exception IndexError KeyError "
    "LookupError NameError OverflowError RuntimeError StopIteration TypeError "
    "UnicodeError ValueError ZeroDivisionError").split()


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    """项目函数运行期 import 只放行纯计算白名单（AST 漏检时兜底，
    动态拼名 import os 也在这里被拦）。"""
    import builtins as _builtins
    if level or name.split(".")[0] not in ALLOWED_IMPORTS:
        raise ImportError(f"import {name} 不在白名单（只允许纯计算模块）")
    return _builtins.__import__(name, globals, locals, fromlist, level)


def _safe_builtins() -> dict:
    import builtins as _builtins
    out = {n: getattr(_builtins, n) for n in _SAFE_BUILTIN_NAMES}
    out["__import__"] = _safe_import
    return out


def _load_module(path: Path):
    mod_name = "qa_work_project_funcs_" + hashlib.sha1(
        f"{path}:{path.stat().st_mtime_ns}:{path.stat().st_size}".encode()).hexdigest()[:12]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    # 受限 builtins：无 open/eval/getattr/type 等，即使 AST 漏检也拿不到动态执行能力
    module.__dict__["__builtins__"] = _safe_builtins()
    spec.loader.exec_module(module)
    return module


def load_project_functions(repo) -> dict:
    """{name: {fn, file, description, signature}} + errors 列表（校验不过的文件不注册）。"""
    if not repo:
        return {"functions": {}, "errors": []}
    repo = Path(repo)
    folder = repo / "functions"
    functions, errors = {}, []
    if not folder.exists():
        return {"functions": functions, "errors": errors}
    for path in sorted(folder.glob("*.py")):
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size)
        if key not in _cache:
            code = path.read_text(encoding="utf-8", errors="ignore")
            errs = validate_function_code(code, path.name)
            entry = {"functions": {}, "errors": errs}
            if not errs:
                try:
                    module = _load_module(path)
                    for name, fn in vars(module).items():
                        if inspect.isfunction(fn) and fn.__module__ == module.__name__ \
                                and not name.startswith("_"):
                            doc = (inspect.getdoc(fn) or "").splitlines()
                            entry["functions"][name] = {
                                "fn": fn, "file": f"functions/{path.name}",
                                "description": doc[0] if doc else "",
                                "signature": _signature(fn)}
                except Exception as e:  # 加载期异常不拖垮平台，清单里标注
                    entry["errors"] = [f"{path.name} 加载失败: {type(e).__name__} {e}"]
            _cache.clear()  # 只保留当前版本，避免旧模块堆积
            _cache[key] = entry
        cached = _cache[key]
        errors += [{"file": f"functions/{path.name}", "message": m} for m in cached["errors"]]
        functions.update(cached["functions"])
    return {"functions": functions, "errors": errors}


def function_specs(repo=None) -> dict:
    """name -> {source, params, required, file?, overrides_builtin}，门禁 G10 用。"""
    specs = {}
    for name, (fn, _desc, _args) in _REGISTRY.items():
        if name == "pick_account":
            specs[name] = {"source": "builtin", "params": {"pool": "funded", "field": ""},
                           "required": []}
        else:
            specs[name] = {"source": "builtin", **_signature(fn)}
    for name, info in load_project_functions(repo)["functions"].items():
        specs[name] = {"source": "project", "file": info["file"],
                       "overrides_builtin": name in _REGISTRY, **info["signature"]}
    return specs


def list_functions(repo=None) -> list[dict]:
    """内置 + 项目函数合并清单；重名项目优先并标注 overrides_builtin。"""
    project = load_project_functions(repo)
    out = []
    for name, (_fn, desc, args) in _REGISTRY.items():
        if name in project["functions"]:
            continue  # 被项目函数覆盖，下面以项目条目呈现并标注
        out.append({"name": name, "description": desc, "args": args, "source": "builtin"})
    for name, info in sorted(project["functions"].items()):
        out.append({"name": name, "description": info["description"],
                    "args": info["signature"]["params"], "source": "project",
                    "file": info["file"], "overrides_builtin": name in _REGISTRY})
    for err in project["errors"]:
        out.append({"name": "", "description": err["message"], "args": {},
                    "source": "project_error", "file": err["file"]})
    return out


def _project_worker(repo: str, filename: str, name: str, args: dict, queue):
    # fork 继承了 uvicorn 的 SIGTERM Python 处理器，死循环里它只置标志不退出，
    # terminate 后还要等 kill；重置为默认处理，SIGTERM 立即生效
    import signal
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    try:
        import resource
        cpu = int(FUNCTION_TIMEOUT_SECONDS) + 2
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        # 地址空间上限：内存炸弹在子进程里 MemoryError，不触发整机 OOM 误杀平台
        mem = FUNCTION_MEMORY_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    except Exception:
        pass
    try:
        module = _load_module(Path(repo) / filename)
        queue.put(("ok", getattr(module, name)(**args)))
    except MemoryError:
        queue.put(("error", f"内存超限（上限 {FUNCTION_MEMORY_MB}MB），已拦截"))
    except Exception as e:
        queue.put(("error", f"{type(e).__name__}: {e}"))


def _call_project(repo, info: dict, name: str, args: dict):
    """独立子进程执行 + 5 秒超时强杀（线程杀不掉死循环，必须用进程）。

    边等边读 queue：返回值较大时子进程 feeder 线程会堵在管道上，
    先 join 再 get 会把「结果太大」误报成死循环超时。"""
    import queue as queue_mod
    ctx = multiprocessing.get_context("fork")
    queue = ctx.Queue()
    proc = ctx.Process(target=_project_worker,
                       args=(str(repo), info["file"], name, args, queue), daemon=True)
    proc.start()
    deadline = time.time() + FUNCTION_TIMEOUT_SECONDS
    try:
        while True:
            try:
                status, value = queue.get(timeout=max(0.05, deadline - time.time()))
                break
            except queue_mod.Empty:
                if not proc.is_alive():
                    raise ValueError(f"自定义函数 {name} 子进程异常退出"
                                     f"（exitcode={proc.exitcode}）")
                if time.time() >= deadline:
                    proc.terminate()
                    proc.join(2)
                    if proc.is_alive():
                        proc.kill()
                        proc.join(2)
                    raise ValueError(
                        f"自定义函数 {name} 执行超时（>{FUNCTION_TIMEOUT_SECONDS:g} 秒），"
                        "疑似死循环，已拦截")
    finally:
        if proc.is_alive():
            proc.terminate()
            proc.join(2)
            if proc.is_alive():
                proc.kill()
        queue.close()
    if status == "error":
        raise ValueError(value)
    return value


def call_function(name: str, args: dict | None, ctx: dict):
    args = dict(args or {})
    if name == "pick_account":
        return pick_account(ctx, **args)
    repo = ctx.get("repo")
    loaded = load_project_functions(repo) if repo else {"functions": {}, "errors": []}
    project = loaded["functions"]
    if name in project:  # 项目优先
        return _call_project(repo, project[name], name, args)
    entry = _REGISTRY.get(name)
    if not entry or entry[0] is None:
        known = ", ".join(sorted(set(_REGISTRY) | set(project)))
        hint = ""
        if loaded["errors"]:  # 多半是函数文件没过 AST 白名单，把原因带出来
            hint = "；项目函数文件校验未通过（函数未注册）: " + "；".join(
                f"{e['file']} {e['message']}" for e in loaded["errors"][:3])
        raise ValueError(f"函数 {name} 不存在（可用: {known}）{hint}")
    return entry[0](**args)


# ---------- pick_account 正式租约（account_leases 表） ----------
def _account_key(acc) -> str:
    if isinstance(acc, dict):
        for k in ("cust_id", "account", "id", "value", "username"):
            if k in acc:
                return str(acc[k])
        return str(sorted(acc.items()))
    return str(acc)


def _db_path() -> str:
    from ..config import settings
    return str(settings.data_dir / "qa_work.db")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # SQLite DateTime 存 naive UTC


def _try_acquire(env_id: int, pool: str, accounts: list, exec_id: int):
    """BEGIN IMMEDIATE 事务内：清过期租约 → 选第一个空闲账号 → 落租约。"""
    now = _utcnow()
    conn = sqlite3.connect(_db_path(), timeout=10, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM account_leases WHERE environment_id=? AND pool_name=?"
                     " AND expires_at<=?", (env_id, pool, now.isoformat(sep=" ")))
        held = {row[0]: row[1] for row in conn.execute(
            "SELECT account_key, execution_id FROM account_leases"
            " WHERE environment_id=? AND pool_name=?", (env_id, pool))}
        chosen = None
        for acc in accounts:
            key = _account_key(acc)
            if held.get(key) in (None, exec_id):
                chosen = acc
                break
        if chosen is None:
            conn.execute("ROLLBACK")
            return None
        key = _account_key(chosen)
        expires = (now + timedelta(seconds=LEASE_TTL_SECONDS)).isoformat(sep=" ")
        if key in held:  # 本执行已持有，续期
            conn.execute("UPDATE account_leases SET expires_at=? WHERE environment_id=?"
                         " AND pool_name=? AND account_key=?", (expires, env_id, pool, key))
        else:
            conn.execute("INSERT INTO account_leases"
                         " (environment_id, pool_name, account_key, execution_id, leased_at, expires_at)"
                         " VALUES (?,?,?,?,?,?)",
                         (env_id, pool, key, exec_id, now.isoformat(sep=" "), expires))
        conn.execute("COMMIT")
        return chosen
    finally:
        conn.close()


def pick_account(ctx: dict, pool: str = "funded", field: str = ""):
    """从环境账号池取账号：同执行同池同一账号；跨执行 DB 租约防串号。

    池中账号全被占用时等待 LEASE_WAIT_SECONDS（默认 600 秒排队），仍无空闲报环境资源不足。
    """
    pools = ctx.get("account_pool") or {}
    accounts = pools.get(pool)
    if not accounts:
        raise ValueError(f"账号池 {pool} 为空或未配置（环境 account_pool），环境资源不足")
    picked = ctx.setdefault("picked_accounts", {})
    if pool not in picked:
        env_id, exec_id = ctx.get("environment_id"), ctx.get("execution_id")
        if env_id is None or exec_id is None:
            raise ValueError("pick_account 需要执行上下文（environment_id/execution_id）")
        deadline = time.time() + LEASE_WAIT_SECONDS
        chosen = None
        while True:
            chosen = _try_acquire(env_id, pool, accounts, exec_id)
            if chosen is not None or time.time() >= deadline:
                break
            time.sleep(0.2)
        if chosen is None:
            raise ValueError(f"账号池 {pool} 全部被占用，等待 {LEASE_WAIT_SECONDS:g} 秒仍无空闲账号，"
                             "环境资源不足")
        picked[pool] = chosen
        ctx.setdefault("leased", []).append((env_id, pool, _account_key(chosen)))
    acc = picked[pool]
    if isinstance(acc, dict):
        if field:
            if field not in acc:
                raise ValueError(f"账号池 {pool} 账号没有字段 {field}")
            return acc[field]
        for k in ("cust_id", "account", "id", "value", "username"):
            if k in acc:
                return acc[k]
        raise ValueError(f"账号池 {pool} 账号对象缺少 cust_id/account/id 字段")
    return acc


def release_leases(ctx: dict):
    """执行结束 finally 释放本执行全部租约（executor Runner.close 调用）。"""
    leased = ctx.get("leased") or []
    if not leased:
        return
    conn = sqlite3.connect(_db_path(), timeout=10, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout=10000")
        for env_id, pool, key in leased:
            conn.execute("DELETE FROM account_leases WHERE environment_id=? AND pool_name=?"
                         " AND account_key=? AND execution_id=?",
                         (env_id, pool, key, ctx.get("execution_id")))
    finally:
        conn.close()
    ctx["leased"] = []
