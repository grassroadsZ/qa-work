from __future__ import annotations
"""执行报告落盘与 HTML 渲染（§3/§10）：data/reports/<project_id>/<时间>-<AC>-exec<id>/。

报告进文件不进 Git；写入前已由执行引擎脱敏，这里只负责渲染。
"""
import html
import json
from datetime import datetime
from pathlib import Path

from ..config import settings

_STATUS_LABEL = {"passed": "通过", "failed": "失败", "error": "错误",
                 "skipped": "跳过", "running": "运行中"}
_PHASE_LABEL = {"login": "自动登录", "setup": "前置准备", "steps": "正式步骤",
                "teardown": "清理"}


def write_report(project_id: int, api_case_id: str, execution_id: int, report: dict) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = settings.data_dir / "reports" / str(project_id) / f"{stamp}-{api_case_id}-exec{execution_id}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (folder / "report.html").write_text(render_html(report), encoding="utf-8")
    return folder


def load_report(report_path: str | None) -> dict | None:
    if not report_path:
        return None
    f = Path(report_path) / "report.json"
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8"))


def _pre(value) -> str:
    if value in (None, "", {}, []):
        return '<span class="muted">（空）</span>'
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2, default=str)
    return f"<pre>{html.escape(str(text))}</pre>"


def _flatten_steps(steps, prefix=""):
    """include 子步骤展开：父步骤一行汇总，子步骤缩进跟随（报告定位到具体子步骤）。"""
    out = []
    for step in steps or []:
        out.append((step, prefix))
        if step.get("sub_steps"):
            label = f"{step.get('name', '')}（include {step.get('include', '')}）"
            out += _flatten_steps(step["sub_steps"], f"{prefix}{label} / ")
    return out


def _curl(req: dict) -> str:
    """由脱敏请求记录拼 curl 复现命令（*** 需替换真实值后执行）。"""
    from urllib.parse import urlencode
    url = str(req.get("url", ""))
    if req.get("query"):
        url += ("&" if "?" in url else "?") + urlencode(req["query"], doseq=True)
    lines = [f"curl -X {req.get('method', 'GET')} '{url}'"]
    for k, v in (req.get("headers") or {}).items():
        lines.append(f"  -H '{k}: {v}'")
    body = req.get("body")
    if body not in (None, {}, []):
        if req.get("body_type") in ("form", "multipart") and isinstance(body, dict):
            flag = "--data-urlencode" if req["body_type"] == "form" else "-F"
            for k, v in body.items():
                for x in v if isinstance(v, list) else [v]:
                    lines.append(f"  {flag} '{k}={x}'")
        else:
            lines.append(f"  -d '{json.dumps(body, ensure_ascii=False)}'")
    return " \\\n".join(lines)


def render_html(report: dict) -> str:
    status = report.get("status", "")
    summary = report.get("summary") or {}
    rows = []
    for step, prefix in _flatten_steps(report.get("steps")):
        st = step.get("status", "")
        asserts = "".join(
            f'<tr class="{"ok" if a.get("passed") else "bad"}"><td>{html.escape(str(a.get("type", "")))}</td>'
            f'<td>{html.escape(str(a.get("path") or a.get("column") or ""))}</td>'
            f'<td>{html.escape(str(a.get("op", "")))}</td>'
            f'<td>{html.escape(str(a.get("expected", "")))}</td>'
            f'<td>{html.escape(str(a.get("actual", "")))}</td>'
            f'<td>{"通过" if a.get("passed") else "失败"}</td>'
            f'<td>{html.escape(str(a.get("message", "")))}</td></tr>'
            for a in step.get("assertions") or [])
        req, resp = step.get("request") or {}, step.get("response") or {}
        rows.append(f"""
<section class="step {st}">
  <details {"open" if st in ("failed", "error") else ""}>
    <summary><span class="tag {st}">{_STATUS_LABEL.get(st, st)}</span>
      [{_PHASE_LABEL.get(step.get("phase"), step.get("phase", ""))}]
      {html.escape(prefix + str(step.get("name", "")))}
      {f'· 子用例 {html.escape(str(step.get("child_case_id")))}' if step.get("include") else ""}
      {f'· defer 清理（来自 {html.escape(str(step.get("deferred_from")))}）' if step.get("deferred_from") else ""}
      <span class="muted">{html.escape(str(step.get("api", "")))} · {step.get("duration_ms", 0)}ms
      {f'· 轮询 {step["attempts"]} 次' if step.get("attempts", 1) > 1 else ""}</span></summary>
    {f'<p class="err">{html.escape(str(step["error"]))}</p>' if step.get("error") else ""}
    {f'<h4>include 参数覆盖</h4>{_pre(step["params_override"])}' if step.get("params_override") else ""}
    {f'<p class="muted">开始 {html.escape(str(step["started_at"]))} · 耗时 {step.get("duration_ms", 0)}ms</p>' if step.get("started_at") else ""}
    <h4>请求 {html.escape(str(req.get("method", "")))} {html.escape(str(req.get("url", "")))}
      {f'（{html.escape(str(req["body_type"]))}）' if req.get("body_type") else ""}</h4>
    {_pre({k: req[k] for k in ("headers", "query", "body", "files") if req.get(k) not in (None, {}, [])})}
    {f'<h4>curl 复现（敏感字段已脱敏）</h4>{_pre(_curl(req))}' if req.get("url") else ""}
    <h4>响应 {resp.get("status_code", "")} · {step.get("duration_ms", 0)}ms</h4>
    {_pre({k: resp[k] for k in ("headers", "body") if resp.get(k) not in (None, {}, [])})}
    {f'<h4>提取变量</h4>{_pre(step["extract"])}' if step.get("extract") else ""}
    {f'<h4>断言</h4><table><tr><th>断言说明</th><th>类型</th><th>路径/列</th><th>op</th><th>期望</th><th>实际</th><th>结果</th><th>说明</th></tr>{asserts}</table>' if asserts else ""}
  </details>
</section>""")
    analysis = report.get("analysis") or {}
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{html.escape(str(report.get("api_case_id", "")))} 执行报告 #{report.get("execution_id", "")}</title>
<style>
body{{font-family:system-ui,"PingFang SC","Microsoft YaHei",sans-serif;margin:24px;color:#303133}}
.muted{{color:#909399}} .err{{color:#f56c6c;white-space:pre-wrap}}
.tag{{padding:2px 8px;border-radius:4px;color:#fff;font-size:12px}}
.tag.passed{{background:#67c23a}} .tag.failed,.tag.error{{background:#f56c6c}} .tag.skipped{{background:#909399}}
.step{{border:1px solid #e4e7ed;border-radius:6px;padding:10px 14px;margin:10px 0}}
.step.failed,.step.error{{border-color:#f56c6c;background:#fef0f0}}
pre{{background:#f5f7fa;padding:10px;border-radius:4px;overflow:auto;white-space:pre-wrap;word-break:break-all}}
table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #e4e7ed;padding:6px 8px;text-align:left}}
tr.bad td{{background:#fef0f0;color:#c45656}}
</style></head><body>
<h2>{html.escape(str(report.get("api_case_id", "")))} {html.escape(str(report.get("title", "")))}
  <span class="tag {status}">{_STATUS_LABEL.get(status, status)}</span></h2>
<p class="muted">执行 #{report.get("execution_id", "")} · 环境 {html.escape(str(report.get("environment_name", "")))}
  · {html.escape(str(report.get("started_at", "")))} · 耗时 {report.get("duration_ms", 0)}ms
  {f'· 失败阶段 {_PHASE_LABEL.get(report.get("failure_phase"), report.get("failure_phase"))}' if report.get("failure_phase") else ""}
  <br>步骤 通过 {summary.get("passed_steps", 0)}/{summary.get("total_steps", 0)}
  · 断言 通过 {summary.get("passed_assertions", 0)}/{summary.get("total_assertions", 0)}
  {f'<br>{html.escape(str(report["message"]))}' if report.get("message") else ""}</p>
<p><a href="/reports/{report.get("execution_id", "")}">在平台打开报告 / AI 分析失败</a>
   <span class="muted">（敏感字段已脱敏）</span></p>
{f'<section class="step"><h3>AI 失败分析：{html.escape(str(analysis.get("category_label", "")))}</h3><p>{html.escape(str(analysis.get("reason", "")))}</p></section>' if analysis else ""}
{''.join(rows)}
</body></html>"""
