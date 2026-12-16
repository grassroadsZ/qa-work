from __future__ import annotations
"""接口巡检工具（任务 Agent 的 inspect_apis）：按范围逐个调用接口库接口。

参数只用接口库示例值/默认值/枚举首值，必填参数无值跳过并记录原因，
不编造参数。记录状态码、耗时、响应必填字段存在性，失败分类：
http_4xx/http_5xx/timeout/network/structure/skipped/auth。
并发可控、可取消、进度落库。报告脱敏。
"""
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


from . import contract as contract_svc
from . import executor, mask

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
CATEGORY_ZH = {
    "passed": "通过", "http_4xx": "4xx 错误", "http_5xx": "5xx 错误",
    "timeout": "超时", "network": "网络错误", "structure": "响应结构不符",
    "skipped": "跳过（必填参数无值）", "auth": "登录失败", "cancelled": "已取消",
}
_cancel_events: dict = {}  # task_id -> Event，取消接口置位



def filter_ops(ops: list[dict], scope: dict) -> list[dict]:
    """范围展开归平台：service/module/method/keyword（单数或复数）+ api_keys 精确清单。"""
    scope = scope or {}
    methods = [m.upper() for m in (scope.get("methods") or [])]
    if scope.get("method"):
        methods += [m.strip().upper() for m in str(scope["method"]).replace(",", "/").split("/") if m.strip()]
    services = list(scope.get("services") or ([scope["service"]] if scope.get("service") else []))
    modules = list(scope.get("modules") or ([scope["module"]] if scope.get("module") else []))
    keyword = (scope.get("keyword") or "").strip().lower()
    api_keys = set(scope.get("api_keys") or [])
    out = []
    for op in ops:
        if api_keys and op["api_key"] not in api_keys:
            continue
        if methods and op["method"] not in methods:
            continue
        if services and op["service"] not in services:
            continue
        if modules and not any((op.get("module") or "") == m
                               or (op.get("module") or "").startswith(m + "/")
                               for m in modules):
            continue
        if keyword and keyword not in (op["path"] + " " + (op.get("summary") or "")
                                       + " " + (op.get("module") or "")).lower():
            continue
        out.append(op)
    return out


def param_value(field: dict):
    """示例值 > 默认值 > 枚举首值；都没有返回 None（不编造）。"""
    for k in ("example", "default"):
        if field.get(k) is not None:
            return field[k]
    enum = field.get("enum") or []
    return enum[0] if enum else None


def missing_required(op: dict) -> list[str]:
    """必填参数无示例/默认值清单（巡检将跳过，不编造）。

    path/query 必填无值一律跳过；写接口（非 GET/HEAD）body/headers 必填无值也跳过，
    防误下单类副作用。"""
    out = []
    locs = ["path_params", "query"]
    if op["method"] not in ("GET", "HEAD"):
        locs += ["headers", "body_fields"]
    for loc in locs:
        for f in op.get(loc) or []:
            if "." in f["path"] and loc == "body_fields":
                continue  # 嵌套字段由父级必填把关
            if f.get("required") and param_value(f) is None:
                out.append(f"{loc}.{f['path']}")
    # 必填文件字段（format: binary）巡检无法构造文件内容（示例值多半只是文件名），
    # 一律跳过不编造；上面的无示例值分支已覆盖无示例情形，这里补有示例/GET 的情形
    for f in op.get("body_fields") or []:
        if f.get("required") and f.get("format") == "binary" \
                and f"body_fields.{f['path']}" not in out:
            out.append(f"body_fields.{f['path']}")
    return out


def _step_for(op: dict) -> dict:
    step = {"name": op.get("summary") or op["api_key"], "api": op["api_key"]}
    for loc in ("path_params", "query", "headers"):
        vals = {}
        for f in op.get(loc) or []:
            v = param_value(f)
            if v is not None:
                vals[f["path"]] = v
        if vals:
            step[loc] = vals
    body = {}
    for f in op.get("body_fields") or []:
        if "[]" in f["path"] or f.get("format") == "binary":
            continue  # 文件字段巡检不编造（必填 binary 已在 missing_required 跳过整接口）
        v = param_value(f)
        if v is None:
            continue
        cur = body
        parts = f["path"].split(".")
        for part in parts[:-1]:
            cur = cur.setdefault(part, {})
            if not isinstance(cur, dict):
                break
        else:
            cur[parts[-1]] = v
    if body:
        step["body"] = body
    # 表单/上传接口即使无示例字段也要标 body_type，否则执行器发 JSON 被拒
    if "x-www-form-urlencoded" in (op.get("body_content_type") or ""):
        step["body_type"] = "form"
    elif "multipart/form-data" in (op.get("body_content_type") or ""):
        step["body_type"] = "multipart"
    return step


def _structure_missing(op: dict, raw_body) -> list[str]:
    """响应必填字段存在性校验（顶层与嵌套，[] 数组字段查父级）。"""
    if not isinstance(raw_body, (dict, list)):
        req = [f["path"] for f in op.get("response_fields") or [] if f.get("required")]
        return req
    missing = []
    for f in op.get("response_fields") or []:
        if not f.get("required"):
            continue
        path = f["path"].replace("[]", "[0]")
        if executor.jsonpath_get(raw_body, path) is None:
            # 数组为空时 [0] 取不到不算结构不符，只查到数组本身
            parent = re.sub(r"\[0\].*$", "", path)
            if "[0]" in path and isinstance(executor.jsonpath_get(raw_body, parent), list):
                continue
            missing.append(f["path"])
    return missing


def _run_one(repo: Path, env: dict, op: dict, auth: dict | None, timeout: float,
             cancel: threading.Event | None = None) -> dict:
    base = {"api_key": op["api_key"], "service": op["service"], "method": op["method"],
            "path": op["path"], "module": op.get("module") or "未分组",
            "summary": op.get("summary") or ""}
    if cancel is not None and cancel.is_set():
        return {**base, "status": "skipped", "category": "cancelled", "status_code": None,
                "duration_ms": 0, "message": "任务已取消，未发出请求",
                "request": None, "response": None}
    miss = missing_required(op)
    if miss:
        return {**base, "status": "skipped", "category": "skipped", "status_code": None,
                "duration_ms": 0, "message": f"必填参数无示例值：{', '.join(miss)}",
                "request": None, "response": None}
    runner = executor.Runner(repo, env, execution_id=0,
                             login_cache=(auth or {}).get("cache"))
    if auth:
        runner.ctx.auth_headers = dict(auth.get("headers") or {})
        runner.auth_entries = [dict(e) for e in auth.get("entries") or []]
        for name, value in (auth.get("cookies") or {}).items():
            runner.client.cookies.set(name, value)
    step = _step_for(op)
    step["timeout"] = timeout
    try:
        record = runner._request_step(step, phase="inspection")
    except executor.StepError as e:
        msg = str(e)
        category = "timeout" if "Timeout" in msg or "超时" in msg else "network"
        if "base_urls" in msg:
            category = "network"
        return {**base, "status": "failed", "category": category, "status_code": None,
                "duration_ms": 0, "message": mask.mask_text(msg)[:300],
                "request": None, "response": None}
    except Exception as e:  # 登录失败等
        return {**base, "status": "failed", "category": "auth", "status_code": None,
                "duration_ms": 0, "message": mask.mask_text(f"{type(e).__name__}: {e}")[:300],
                "request": None, "response": None}
    finally:
        runner.close()
    raw_body = record.pop("_raw_body", None)  # 未脱敏原文只用于结构校验，不进结果
    code = record["response"].get("status_code") or 0
    resp_body = record["response"].get("body")
    if isinstance(resp_body, str) and len(resp_body) > 2000:
        record["response"] = {**record["response"], "body": resp_body[:2000] + "…（截断）"}
    result = {**base, "status_code": code, "duration_ms": record.get("duration_ms") or 0,
              "request": record.get("request"), "response": record.get("response")}
    if 400 <= code < 500:
        return {**result, "status": "failed", "category": "http_4xx",
                "message": f"HTTP {code}"}
    if code >= 500:
        return {**result, "status": "failed", "category": "http_5xx",
                "message": f"HTTP {code}"}
    missing = _structure_missing(op, raw_body)
    if missing:
        return {**result, "status": "failed", "category": "structure",
                "message": f"响应缺少必填字段：{', '.join(missing[:10])}"}
    return {**result, "status": "passed", "category": "passed", "message": f"HTTP {code}"}


def run_inspection(task_id, repo: Path, env: dict, scope: dict,
                   concurrency: int = 5, timeout: float = 10.0, on_progress=None,
                   cancel_event: threading.Event | None = None,
                   login_case: dict | None = None, auth_headers: dict | None = None) -> dict:
    """同步执行巡检（后台线程调用）；on_progress(done,total,counts) 回报进度。

    并发默认 5、上限 10，单接口超时默认 10 秒；cancel_event 置位后未开始的
    接口不再发出（检查点在每个接口开始前）。"""
    ops = filter_ops(contract_svc.scan_contracts(repo), scope)
    cancel = cancel_event or threading.Event()
    _cancel_events[task_id] = cancel
    started = time.time()
    # 登录前置整批只跑一次：跑 login_case 的 setup（login: true 步骤走批次缓存），
    # 提取变量按 auth_headers 模板注入鉴权头，cookie 直接共享（只存内存）
    auth, login_error = None, None
    if login_case:
        cache = executor.LoginCache()
        runner = executor.Runner(repo, env, execution_id=0, login_cache=cache)
        try:
            records, failed_phase = runner._run_sections(
                login_case, ("setup",), 0, [login_case.get("id")])
            if failed_phase:
                bad = executor._first_bad(records)
                raise executor.StepError(
                    f"登录前置失败：步骤「{bad['name'] if bad else '?'}」"
                    f"{(bad.get('error') if bad else '') or '断言未通过'}")
            flat = {}
            for step_vars in runner.ctx.vars.values():
                flat.update(step_vars)
            templates = auth_headers or ({"Authorization": "Bearer {token}"}
                                         if "token" in flat else {})
            headers = {k: v.format(**flat) for k, v in templates.items()}
            entries = []
            for e in runner.auth_entries:
                e = dict(e)
                e["auth_headers"] = templates
                entries.append(e)
            auth = {"cache": cache, "headers": headers, "entries": entries,
                    "cookies": dict(runner.client.cookies.items()),
                    "login_stats": dict(runner.login_stats)}
        except Exception as e:
            login_error = mask.mask_text(f"{type(e).__name__}: {e}")[:300]
        finally:
            runner.close()
    results: list[dict] = []
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    if login_error:
        results = [{"api_key": op["api_key"], "service": op["service"], "method": op["method"],
                    "path": op["path"], "module": op.get("module") or "未分组",
                    "summary": op.get("summary") or "", "status": "failed", "category": "auth",
                    "status_code": None, "duration_ms": 0,
                    "message": f"登录前置失败：{login_error}", "request": None, "response": None}
                   for op in ops]
        counts["failed"] = len(results)
        if on_progress:
            on_progress(len(results), len(ops), counts)
    else:
        workers = max(1, min(int(concurrency or 5), 10))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_run_one, repo, env, op, auth, timeout, cancel): op
                       for op in ops}
            for fut in as_completed(futures):
                # 取消后未开始的接口在 _run_one 检查点直接返回 cancelled，
                # 结果照常收集，报告计数完整
                try:
                    r = fut.result()
                except Exception as e:
                    op = futures[fut]
                    r = {"api_key": op["api_key"], "service": op["service"],
                         "method": op["method"], "path": op["path"],
                         "module": op.get("module") or "未分组",
                         "summary": op.get("summary") or "", "status": "failed",
                         "category": "network", "status_code": None, "duration_ms": 0,
                         "message": mask.mask_text(f"{type(e).__name__}: {e}")[:300],
                         "request": None, "response": None}
                results.append(r)
                counts[r["status"]] = counts.get(r["status"], 0) + 1
                if on_progress:
                    on_progress(len(results), len(ops), counts)
    _cancel_events.pop(task_id, None)
    results.sort(key=lambda r: (r["service"], r["module"], r["path"], r["method"]))
    by_category: dict[str, int] = {}
    for r in results:
        by_category[r["category"]] = by_category.get(r["category"], 0) + 1
    return {"total": len(ops), "done": len(results), **counts,
            "by_category": by_category,
            "cancelled": cancel.is_set(),
            "login": (auth or {}).get("login_stats") or {"performed": 0, "reused": 0, "relogin": 0},
            "duration_ms": int((time.time() - started) * 1000),
            "results": results}


def cancel_inspection(task_id) -> bool:
    ev = _cancel_events.get(task_id)
    if ev:
        ev.set()
        return True
    return False


def report_markdown(meta: dict, results: list[dict]) -> str:
    total = meta.get("total") or len(results)
    passed = sum(1 for r in results if r["status"] == "passed")
    failed = [r for r in results if r["status"] == "failed"]
    skipped = [r for r in results if r["status"] == "skipped"]
    rate = f"{passed / total * 100:.1f}%" if total else "-"
    lines = [f"# 接口巡检报告 #{meta.get('id')}", "",
             f"- 环境：{meta.get('environment_name') or meta.get('environment_id')}",
             f"- 范围：{meta.get('scope_label') or ''}",
             f"- 总数 {total}，通过 {passed}，失败 {len(failed)}，跳过 {len(skipped)}，通过率 {rate}",
             f"- 状态：{meta.get('status')}，耗时 {meta.get('duration_ms') or 0} ms", ""]
    by_cat: dict[str, int] = {}
    for r in failed + skipped:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    if by_cat:
        lines += ["## 失败分类", ""]
        lines += [f"- {CATEGORY_ZH.get(k, k)}：{v}" for k, v in sorted(by_cat.items())]
        lines.append("")
    if failed:
        lines += ["## 失败清单（按模块）", ""]
        cur = None
        for r in sorted(failed, key=lambda x: (x["service"], x["module"], x["path"])):
            group = f"{r['service']} / {r['module']}"
            if group != cur:
                lines += [f"### {group}", ""]
                cur = group
            lines.append(f"- `{r['method']} {r['path']}` {r['summary']} — "
                         f"{CATEGORY_ZH.get(r['category'], r['category'])}"
                         f"（{r['status_code'] or '-'}，{r['duration_ms']} ms）：{r['message']}")
        lines.append("")
    if skipped:
        lines += ["## 跳过清单", ""]
        lines += [f"- `{r['method']} {r['path']}` {r['summary']} — {r['message']}"
                  for r in skipped]
        lines.append("")
    return "\n".join(lines)


def write_report_file(task_id, meta: dict, summary: dict) -> str:
    """巡检报告落 data/reports/inspection-<task_id>.json（已脱敏）+ 同名 .md。"""
    import json as _json
    from ..config import settings
    folder = settings.data_dir / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"inspection-{task_id}.json"
    payload = mask.mask_value({"task_id": task_id, **meta,
                               **{k: v for k, v in summary.items() if k != "results"},
                               "results": summary.get("results") or []})
    path.write_text(_json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8")
    (folder / f"inspection-{task_id}.md").write_text(
        report_markdown({**meta, "id": task_id}, summary.get("results") or []),
        encoding="utf-8")
    return str(path)
