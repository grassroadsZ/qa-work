#!/usr/bin/env python3
"""UI 交互验收：不只查路由 200，实际点击打开每个弹窗并断言在视口内完整可见，
触发保存 toast 并断言可见，Apifox 配置加两个服务保存成功。

用法（后端先启动，默认 http://127.0.0.1:8000）：
  backend/.venv/bin/python scripts/ui-check.py [--base http://127.0.0.1:8000] [--shot screenshots/apifox-config.png]
需要 Playwright：backend/.venv/bin/pip install playwright && backend/.venv/bin/python -m playwright install chromium
脚本自建临时项目跑完删除，不污染现有项目数据。
"""
import argparse
import json
import sys
import tempfile
import urllib.request

from playwright.sync_api import sync_playwright

FAILURES = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  {detail}" if detail and not ok else ""))
    if not ok:
        FAILURES.append(name)


def api(base, method, path, body=None):
    req = urllib.request.Request(
        base + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or b"{}")


def in_viewport(box, vp):
    return (box and box["x"] >= -1 and box["y"] >= -1
            and box["x"] + box["width"] <= vp["width"] + 1
            and box["y"] + box["height"] <= vp["height"] + 1)


def assert_dialog(page, vp, label):
    dlg = page.locator('[role="dialog"][data-slot="content"]').last
    dlg.wait_for(state="visible", timeout=5000)
    page.wait_for_timeout(350)  # 入场动画 220ms 后再量
    box = dlg.bounding_box()
    check(f"{label} 弹窗完整可见", in_viewport(box, vp), f"box={box} vp={vp}")
    return dlg


def close_dialog(page):
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)


def backend_checks(base):
    """真实 bug 回归：默认资产路径在主目录+撞车后缀；同步前自动提交不 409。"""
    import os
    import shutil
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from pathlib import Path

    created = []
    try:
        # 1) 不指定路径 -> ~/qa-work-assets/<slug>，slug 撞车自动 -2
        p1 = api(base, "POST", "/api/projects", {"name": "ui check 默认路径", "asset_repo_path": ""})
        created.append(p1)
        check("默认资产路径在 ~/qa-work-assets",
              p1["asset_repo_path"].startswith(str(Path.home() / "qa-work-assets")),
              p1["asset_repo_path"])
        p2 = api(base, "POST", "/api/projects", {"name": "ui-check-默认路径", "asset_repo_path": ""})
        created.append(p2)
        check("slug 撞车自动加后缀不覆盖",
              p2["asset_repo_path"] == p1["asset_repo_path"] + "-2",
              f'{p1["asset_repo_path"]} vs {p2["asset_repo_path"]}')
        try:
            api(base, "POST", "/api/projects", {"name": "ui check 默认路径", "asset_repo_path": ""})
            check("同名项目 409", False)
        except Exception as e:
            check("同名项目 409", "409" in str(e), str(e))

        # 概览聚合 + 需求原文防路径穿越
        ov = api(base, "GET", f"/api/projects/{p1['id']}/overview")
        check("概览聚合返回计数", ov["counts"]["requirement_points"] == 0
              and ov["project"]["id"] == p1["id"], str(ov)[:200])
        try:
            api(base, "GET", f"/api/projects/{p1['id']}/requirements/detail"
                             "?file=requirements/../../etc/passwd")
            check("需求原文路径穿越 404", False)
        except Exception as e:
            check("需求原文路径穿越 404", "404" in str(e), str(e))

        # 2) 故意留未提交文件 -> 配置模拟 Apifox 分享 -> 同步成功且自动提交
        md = ("# 登录\n\n```yaml\nopenapi: 3.0.0\ninfo:\n  title: t\n  version: '1'\n"
              "paths:\n  /api/login:\n    post:\n      summary: 登录\n"
              "      responses:\n        '200':\n          description: ok\n```\n")

        class Share(BaseHTTPRequestHandler):
            def do_GET(self):
                body = md if self.path.endswith("api-1.md") else "api-1"
                data = body.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        server = HTTPServer(("127.0.0.1", 0), Share)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            repo = Path(p1["asset_repo_path"])
            (repo / "未提交文件.txt").write_text("平台生成未提交", encoding="utf-8")
            (repo / "knowledge" / "草稿.md").write_text("未提交知识", encoding="utf-8")
            api(base, "PUT", f"/api/projects/{p1['id']}/apifox-services",
                {"services": {"vonci": {
                    "share_url": f"http://127.0.0.1:{server.server_port}/share",
                    "password": ""}}})
            r = api(base, "POST", f"/api/projects/{p1['id']}/contracts/sync", {})
            check("工作区不干净同步不 409", r.get("ok") is True, str(r)[:200])
            check("同步前自动提交未提交文件",
                  len(r.get("auto_committed_files") or []) >= 2,
                  str(r.get("auto_committed_files")))
            check("同步拉到接口", r["results"][0]["operation_count"] == 1, str(r)[:200])
            # 本地变更检测：其他文件同样自动提交不卡死
            (repo / "随手记.txt").write_text("x", encoding="utf-8")
            r2 = api(base, "POST", f"/api/projects/{p1['id']}/contracts/detect", {})
            check("本地检测其他文件自动提交不 409",
                  r2.get("ok") is True and len(r2.get("auto_committed_files") or []) == 1,
                  str(r2)[:200])
        finally:
            server.shutdown()
    finally:
        for p in created:
            api(base, "DELETE", f"/api/projects/{p['id']}")
            shutil.rmtree(p["asset_repo_path"], ignore_errors=True)


def run(base, shot):
    backend_checks(base)
    tmp = tempfile.mkdtemp(prefix="qa-ui-check-")
    proj = api(base, "POST", "/api/projects",
               {"name": "ui-check-临时", "asset_repo_path": tmp + "/asset"})
    pid = proj["id"]
    routes = ["/overview", "/chat", "/requirement-points", "/functional-cases",
              "/api-cases", "/contracts", "/environments", "/knowledge", "/settings"]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vp_name, vp in [("桌面1440", {"width": 1440, "height": 900}),
                                ("移动390", {"width": 390, "height": 844})]:
                page = browser.new_page(viewport=vp)
                # pid_explicit=模拟用户手动选过项目；不设则默认进最近有活动的项目
                page.add_init_script(
                    f"localStorage.setItem('pid', '{pid}');"
                    "localStorage.setItem('pid_explicit', '1')")
                errors = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))

                for route in routes:
                    resp = page.goto(base + route, wait_until="networkidle")
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth > document.documentElement.clientWidth")
                    check(f"{vp_name} {route} 200/无溢出", resp.status == 200 and not overflow)

                # 首页默认落项目概览，数字卡可见
                page.goto(base + "/", wait_until="networkidle")
                check(f"{vp_name} 首页落项目概览",
                      page.url.endswith("/overview")
                      and "需求点" in page.inner_text("main")
                      and "当前项目" in page.inner_text("main"), page.url)

                def sidebar_click(name):
                    if vp["width"] < 1024:
                        page.get_by_label("打开菜单").click()
                        page.wait_for_timeout(400)
                    page.get_by_role("button", name=name, exact=True).last.click()
                    page.wait_for_timeout(400)

                # 新建 / 编辑 / 删除确认弹窗
                page.goto(base + "/chat", wait_until="networkidle")
                sidebar_click("新建项目")
                assert_dialog(page, vp, f"{vp_name} 新建项目")
                close_dialog(page)
                sidebar_click("编辑项目")
                assert_dialog(page, vp, f"{vp_name} 编辑项目")
                close_dialog(page)
                sidebar_click("删除项目")
                assert_dialog(page, vp, f"{vp_name} 删除确认")
                page.locator('[role="dialog"]').last.get_by_role("button", name="取消", exact=True).click()
                page.wait_for_timeout(300)

                # 环境：新建环境 + 新建定时任务
                page.goto(base + "/environments", wait_until="networkidle")
                page.get_by_role("button", name="新建环境").click()
                assert_dialog(page, vp, f"{vp_name} 新建环境")
                close_dialog(page)
                page.get_by_role("button", name="新建定时任务").click()
                assert_dialog(page, vp, f"{vp_name} 新建定时回归")
                close_dialog(page)

                # 知识库：人工编写
                page.goto(base + "/knowledge", wait_until="networkidle")
                page.get_by_role("button", name="人工编写知识").click()
                assert_dialog(page, vp, f"{vp_name} 人工编写知识")
                close_dialog(page)

                # 需求点：新增 + AI 补点
                page.goto(base + "/requirement-points", wait_until="networkidle")
                page.get_by_role("button", name="新增需求点").click()
                assert_dialog(page, vp, f"{vp_name} 新增需求点")
                close_dialog(page)
                page.get_by_role("button", name="AI 补点").click()
                assert_dialog(page, vp, f"{vp_name} AI 补点")
                close_dialog(page)

                # 接口库：无待处理影响时清单整块不渲染
                page.goto(base + "/contracts", wait_until="networkidle")
                check(f"{vp_name} 无影响时清单不占版面",
                      "变更影响清单" not in page.inner_text("main"))
                # Apifox 配置加两个服务 + 一个空行，保存，toast 断言
                page.get_by_role("button", name="Apifox 服务配置").click()
                dlg = assert_dialog(page, vp, f"{vp_name} Apifox 服务配置")
                cards = dlg.locator('[data-testid="apifox-service-card"]')
                for i in range(2):
                    if cards.count() <= i:
                        dlg.get_by_role("button", name="加一个服务").click()
                        page.wait_for_timeout(200)
                    card = cards.nth(i)
                    card.get_by_label("服务名").fill(f"svc-{vp_name}-{i + 1}")
                    card.get_by_label("分享链接").fill(f"https://s.apifox.cn/ui-check-{i + 1}")
                    card.get_by_label("分享密码").fill("check-pwd")
                dlg.get_by_role("button", name="加一个服务").click()  # 空行，应被忽略
                page.wait_for_timeout(200)
                if vp_name == "桌面1440" and shot:
                    page.screenshot(path=shot)
                dlg.get_by_role("button", name="保存", exact=True).click()
                toast = page.locator('[data-slot="viewport"] li').last
                toast.wait_for(state="visible", timeout=5000)
                page.wait_for_timeout(350)
                box = toast.bounding_box()
                text = toast.inner_text()
                check(f"{vp_name} 保存 toast 完整可见", in_viewport(box, vp),
                      f"box={box} vp={vp} text={text}")
                check(f"{vp_name} toast 在顶部", box and box["y"] < vp["height"] / 3, f"box={box}")
                check(f"{vp_name} 两个服务保存+空行忽略提示",
                      "2 个服务" in text and "空行" in text, f"text={text}")
                cfg = api(base, "GET", f"/api/projects/{pid}/apifox-services")
                check(f"{vp_name} 后端存了两个服务", len(cfg["services"]) == 2,
                      f"services={list(cfg['services'])}")
                # 重开弹窗确认回显两张卡片，再截图（弹窗+toast 同框）
                page.get_by_role("button", name="Apifox 服务配置").click()
                dlg = assert_dialog(page, vp, f"{vp_name} Apifox 配置回显")
                check(f"{vp_name} 回显两张服务卡片",
                      dlg.locator('[data-testid="apifox-service-card"]').count() == 2)
                if vp_name == "桌面1440" and shot:
                    page.screenshot(path=shot)
                close_dialog(page)

                check(f"{vp_name} 无控制台错误", not errors, "; ".join(errors[:3]))
                page.close()
            browser.close()
    finally:
        api(base, "DELETE", f"/api/projects/{pid}")
    print(f"\n{'全部通过' if not FAILURES else f'{len(FAILURES)} 项失败: ' + '、'.join(FAILURES)}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--shot", default="")
    args = ap.parse_args()
    sys.exit(run(args.base.rstrip("/"), args.shot))
