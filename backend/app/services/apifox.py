from __future__ import annotations
"""Apifox 分享页同步（§4.2）：按用户脚本逻辑集成，去掉 aomaker 依赖。

流程：分享页认证（POST shared-doc-auth）→ 抓 llms.txt 索引（退到分享页）
提取接口链接（真实 Apifox 为 <数字>e0.md，旧模拟为 api-<数字>）→
并发下载每个接口的 .md → 提取内嵌 OpenAPI YAML 代码块 →
落 contracts/<服务>/markdown|openapi|api-index.json（+manifest.json/接口索引.md，
含时间戳，靠资产仓库 .gitignore 忽略，不进 diff）。
配置从 projects.apifox_services_json 读 share_url/password_enc；
密码加密存储：优先环境变量 QA_WORK_SECRET_KEY，未设置时自动生成密钥
持久化到 data/.secret_key（600 权限），不再明文入库；存量明文启动时迁移。
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from ..config import settings
from . import contract

# ---------- 敏感配置加密（API Key / Apifox 密码 / DB 密码共用） ----------
# 密钥来源：环境变量 QA_WORK_SECRET_KEY 优先；未设置时首次使用自动生成
# 随机密钥持久化到 data/.secret_key（600 权限），保证永不明文入库。
# 解密时环境变量与文件密钥都试：先用文件密钥加密、后补设环境变量也不丢。
_ENC_PREFIX = "enc:v1:"
_SECRET_FILE = ".secret_key"
_file_secret_cache: str | None = None


def secret_key_path() -> Path:
    return settings.data_dir / _SECRET_FILE


def _file_secret() -> str:
    """读 data/.secret_key，不存在则原子生成（O_EXCL + 600），并发安全。"""
    global _file_secret_cache
    if _file_secret_cache:
        return _file_secret_cache
    path = secret_key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        value = path.read_text(encoding="utf-8").strip()
        if not value:  # 空文件视为损坏，重新生成覆盖
            value = secrets.token_urlsafe(48)
            path.write_text(value + "\n", encoding="utf-8")
        try:
            os.chmod(path, 0o600)  # 存量权限过宽时收紧
        except OSError:
            pass
    else:
        value = secrets.token_urlsafe(48)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(value + "\n")
    _file_secret_cache = value
    return value


def secret_key_source() -> str:
    """当前加密密钥来源：env（环境变量）/ file（data/.secret_key 自动生成）。"""
    return "env" if settings.secret_key else "file"


def secret_key_note() -> str:
    if settings.secret_key:
        return "API Key 等敏感配置使用环境变量 QA_WORK_SECRET_KEY 加密存储，不进 Git。"
    return ("API Key 等敏感配置已加密存储；加密密钥自动生成并保存在 data/.secret_key"
            "（仅本机、600 权限）。备份/迁移平台时请一并保管该文件，丢失将无法解密已保存的 Key。")


def ensure_secret_key() -> str:
    """服务初始化调用：确保加密密钥就绪（未设环境变量则生成密钥文件）。"""
    return settings.secret_key or _file_secret()


def _fernet(secret: str):
    from cryptography.fernet import Fernet
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest())
    return Fernet(key)


def encrypt_password(password: str) -> str:
    """始终加密存储（环境变量密钥优先，否则 data/.secret_key 自动密钥）。"""
    if not password:
        return ""
    if is_encrypted(password):
        return password
    return _ENC_PREFIX + _fernet(ensure_secret_key()).encrypt(password.encode()).decode()


def decrypt_password(stored: str) -> str:
    if not stored:
        return ""
    if not stored.startswith(_ENC_PREFIX):
        return stored  # 存量明文兼容读（启动迁移会加密，见 migrate_plaintext_secrets）
    token = stored[len(_ENC_PREFIX):].encode()
    candidates = [settings.secret_key] if settings.secret_key else []
    candidates.append(_file_secret())
    for secret in dict.fromkeys(candidates):
        try:
            return _fernet(secret).decrypt(token).decode()
        except Exception:
            continue
    raise ValueError("敏感配置已加密存储，但当前密钥（QA_WORK_SECRET_KEY / data/.secret_key）"
                     "无法解密，请确认密钥未被更换或丢失，修正后重新保存该配置")


def is_encrypted(stored: str) -> bool:
    return bool(stored) and stored.startswith(_ENC_PREFIX)


def migrate_plaintext_secrets() -> dict:
    """启动迁移：存量明文敏感配置自动加密入库（幂等，已加密的不动）。

    覆盖：设置页全局 API Key、各 Agent 覆盖 Key、Apifox 分享密码、
    环境 DB 密码。返回各处迁移条数，供启动日志/验证使用。
    """
    from .. import models
    from ..db import SessionLocal

    ensure_secret_key()
    counts = {"ai_api_key": 0, "agent_api_keys": 0, "apifox_passwords": 0, "db_passwords": 0}
    with SessionLocal() as db:
        row = db.get(models.PlatformSetting, "ai.api_key_enc")
        if row and row.value and not is_encrypted(row.value):
            row.value = encrypt_password(row.value)
            counts["ai_api_key"] += 1
        row = db.get(models.PlatformSetting, "ai.agents")
        if row and row.value:
            try:
                agents = json.loads(row.value)
            except ValueError:
                agents = {}
            changed = False
            for ov in (agents or {}).values():
                stored = (ov or {}).get("api_key_enc") or ""
                if stored and not is_encrypted(stored):
                    ov["api_key_enc"] = encrypt_password(stored)
                    counts["agent_api_keys"] += 1
                    changed = True
            if changed:
                row.value = json.dumps(agents, ensure_ascii=False)
        for project in db.query(models.Project).all():
            try:
                services = json.loads(project.apifox_services_json or "{}")
            except ValueError:
                continue
            changed = False
            for cfg in (services or {}).values():
                if not isinstance(cfg, dict):
                    continue
                stored = cfg.get("password_enc") or cfg.get("password") or ""
                if stored and not is_encrypted(stored):
                    cfg["password_enc"] = encrypt_password(stored)
                    cfg.pop("password", None)
                    counts["apifox_passwords"] += 1
                    changed = True
            if changed:
                project.apifox_services_json = json.dumps(services, ensure_ascii=False)
        for env in db.query(models.Environment).all():
            if not env.db_config_json:
                continue
            try:
                cfg = json.loads(env.db_config_json)
            except ValueError:
                continue
            if not isinstance(cfg, dict):
                continue
            stored = cfg.get("password_enc") or cfg.get("password") or ""
            if stored and stored != "***" and not is_encrypted(stored):
                cfg["password_enc"] = encrypt_password(stored)
                cfg.pop("password", None)
                env.db_config_json = json.dumps(cfg, ensure_ascii=False)
                counts["db_passwords"] += 1
        db.commit()
    return counts


def load_services(project) -> dict:
    return json.loads(project.apifox_services_json or "{}")


def services_out(project) -> dict:
    """脱敏返回：只给 share_url + 是否已设密码/是否加密，绝不回密码原文。"""
    out = {}
    for name, cfg in load_services(project).items():
        stored = cfg.get("password_enc") or cfg.get("password") or ""
        out[name] = {"share_url": cfg.get("share_url", ""), "password_set": bool(stored),
                     "password_masked": "***" if stored else "", "encrypted": is_encrypted(stored)}
    return {"services": out, "secret_key_configured": True,
            "secret_key_source": secret_key_source(),
            "secret_key_note": secret_key_note(), "warning": ""}


def validate_share_url(url: str) -> bool:
    """分享链接必须是带 host 的 http(s) URL（空串表示未配置，允许保存）。"""
    url = (url or "").strip()
    if not url:
        return True
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def save_services(project, services: dict) -> None:
    """写入配置；password 传 *** 或空表示保留原密码。share_url 非法抛 ValueError。"""
    old = load_services(project)
    new = {}
    for name, cfg in (services or {}).items():
        name = str(name).strip()
        if not name:
            continue
        share_url = (cfg.get("share_url") or "").strip()
        if not validate_share_url(share_url):
            raise ValueError(f"服务 {name} 的 share_url 不是合法 http(s) URL: {share_url}")
        pwd = cfg.get("password") or ""
        if pwd in ("", "***"):
            stored = (old.get(name) or {}).get("password_enc") or (old.get(name) or {}).get("password") or ""
        else:
            stored = encrypt_password(pwd)
        new[name] = {"share_url": (cfg.get("share_url") or "").strip(), "password_enc": stored}
    project.apifox_services_json = json.dumps(new, ensure_ascii=False)


# ---------- 分享页抓取 ----------
# 真实 Apifox 分享页接口链接形如 <数字>e0.md（llms.txt 索引里），
# 早期模拟分享服务用 api-<数字>；两种都认，带 .md 后缀的优先。
_MD_LINK = re.compile(r"((?:api-\d+)|\d+e\d+)\.md\b")
_BARE_LINK = re.compile(r"\b(api-\d+|\d+e\d+)\b")
_YAML_BLOCK = re.compile(r"```(?:yaml|yml)\s*\n(.*?)```", re.S)


def _extract_api_ids(text: str) -> list[str]:
    ids = _MD_LINK.findall(text) or _BARE_LINK.findall(text)
    return sorted(set(ids), key=lambda s: (len(s), s))


def _extract_modules(text: str) -> dict[str, str]:
    """从 llms.txt 索引提取目录层级，返回 {api_id: "模块/子模块"}。

    真实 Apifox 格式（公开宠物商店分享站实测）：标题只有 # 项目名与
    ## Docs / ## API Docs / ## Schemas 三个分区，目录树编码在每行链接前的
    面包屑前缀里，形如「- 根目录 > 交易 > 委托下单 [创建订单](.../111e0.md): 说明」。
    取前缀去掉「根目录」后以 / 连接；只有根目录的接口不给模块（退回 tags/路径分组）。
    标题层级格式（## 模块 / ### 子模块）作兜底兼容，分区名不算模块。"""
    modules, stack = {}, []
    for line in text.splitlines():
        hm = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", line.strip())
        if hm:
            level, title = len(hm.group(1)), hm.group(2).strip()
            if level == 1 or title in ("Docs", "API Docs", "Schemas"):
                stack = []
                continue
            stack = stack[:level - 2] + [title]
            continue
        ids = _MD_LINK.findall(line) or _BARE_LINK.findall(line)
        if not ids:
            continue
        # 面包屑前缀：链接文字 [ 之前的部分，去掉列表符号
        prefix = line.split("[", 1)[0].strip().lstrip("-*").strip()
        parts = [p.strip() for p in prefix.split(">") if p.strip()]
        if parts and parts[0] == "根目录":
            parts = parts[1:]
        module = "/".join(parts) if parts else "/".join(stack)
        if module:
            for api_id in ids:
                modules.setdefault(api_id, module)
    return modules


def _module_from_markdown(md_text: str) -> str:
    """单接口 markdown 里的目录信息：面包屑或「目录/模块/分组：」行。"""
    for line in md_text.splitlines()[:40]:
        m = re.match(r"^\s*(?:目录|模块|分组|文件夹|所属目录|所属模块)\s*[:：]\s*(.+)$", line)
        if m:
            return m.group(1).strip().strip("/")
        # 面包屑：> 交易 > 委托下单 或 交易 / 委托下单（不含链接与代码）
        m = re.match(r"^>\s*([^>\[\]`]+(?:>\s*[^>\[\]`]+)+)$", line.strip())
        if m:
            parts = [x.strip() for x in m.group(1).split(">") if x.strip()]
            if len(parts) >= 2:
                return "/".join(parts)
    return ""


def _shared_id(share_url: str) -> str:
    path = urlparse(share_url).path.strip("/")
    parts = [p for p in path.split("/") if p]
    for p in parts:
        if p.startswith("shared-"):
            return p
    return parts[-1] if parts else ""


async def _auth(client: httpx.AsyncClient, share_url: str, password: str) -> dict:
    """分享页认证：POST {origin}/api/v1/shared-doc-auth，返回要带上的请求头。

    Apifox 分享页靠 cookie/token 放行；两种都收：响应 cookie 由 client 自动保存，
    响应体里的 token 转 Authorization 头。无密码的公开分享跳过认证。
    """
    if not password:
        return {}
    origin = f"{urlparse(share_url).scheme}://{urlparse(share_url).netloc}"
    sid = _shared_id(share_url)
    resp = await client.post(f"{origin}/api/v1/shared-doc-auth",
                             json={"id": sid, "shared_id": sid, "password": password})
    if resp.status_code >= 400:
        raise ValueError(f"Apifox 分享页认证失败 HTTP {resp.status_code}（检查分享链接/密码）: "
                         f"{resp.text[:200]}")
    headers = {}
    try:
        data = resp.json()
    except ValueError:
        data = {}
    token = (data.get("data") or {}).get("token") or data.get("token") or ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def extract_openapi_yaml(md_text: str) -> str:
    """提取 md 内嵌的 OpenAPI YAML 代码块（含 openapi: 的那块）。"""
    for block in _YAML_BLOCK.findall(md_text):
        if re.search(r"^openapi\s*:", block, re.M):
            return block.strip() + "\n"
    return ""


async def fetch_service(service: str, share_url: str, password: str, dest: Path) -> dict:
    """全量同步一个服务（校验 URL + httpx 异常统一转 ValueError，调用方转 4xx/502）。"""
    if not share_url:
        raise ValueError(f"服务 {service} 未配置 Apifox 分享链接")
    if not validate_share_url(share_url):
        raise ValueError(f"服务 {service} 的 share_url 不是合法 http(s) URL: {share_url}，请在接口库页修正配置")
    try:
        return await _fetch_service(service, share_url, password, dest)
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise ValueError(f"Apifox 同步请求失败（{share_url}）: {type(e).__name__} {e}") from e
    finally:
        # 失败时清掉临时目录：残留的 .<服务>.tmp 会被接口库扫描误认成服务，
        # 还会被下次同步的自动提交带进 Git。成功时 tmp 已 rename 成 dest，不存在。
        tmp = dest.parent / f".{service}.tmp"
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)


async def _fetch_service(service: str, share_url: str, password: str, dest: Path) -> dict:
    """先下临时目录，成功再整体替换 dest（contracts/<服务>）。

    返回 {service, api_count, operation_count, files:[...]}。
    """
    tmp = dest.parent / f".{service}.tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "markdown").mkdir(parents=True)
    (tmp / "openapi").mkdir(parents=True)
    async with httpx.AsyncClient(timeout=60, follow_redirects=True, trust_env=False) as client:
        headers = await _auth(client, share_url, password)
        # llms.txt 是分享站的接口索引（真实 Apifox 每接口一行 .md 链接），优先用它；
        # 分享页 HTML 是 SPA，正文里没有 .md 链接，只作兜底。
        api_ids, llms_modules = [], {}
        llms = await client.get(urljoin(share_url.rstrip("/") + "/", "llms.txt"), headers=headers)
        if llms.status_code < 400:
            api_ids = _extract_api_ids(llms.text)
            llms_modules = _extract_modules(llms.text)
        if not api_ids:
            page = await client.get(share_url, headers=headers)
            if page.status_code >= 400:
                raise ValueError(f"打开 Apifox 分享页失败 HTTP {page.status_code}: {share_url}")
            api_ids = _extract_api_ids(page.text)
        if not api_ids:
            raise ValueError(f"分享页未提取到接口链接（{share_url}），"
                             "确认链接是 Apifox 分享链接且密码正确")

        sem = asyncio.Semaphore(8)

        async def download(api_id: str) -> tuple[str, str]:
            async with sem:
                url = urljoin(share_url.rstrip("/") + "/", f"{api_id}.md")
                for attempt in range(3):
                    r = await client.get(url, headers=headers)
                    if r.status_code < 400:
                        return api_id, r.text
                    if r.status_code not in (429,) and r.status_code < 500:
                        break
                    await asyncio.sleep(1 + attempt)  # 限流/服务端抖动退避重试
                raise ValueError(f"下载 {api_id}.md 失败 HTTP {r.status_code}")

        results = await asyncio.gather(*(download(a) for a in api_ids))

    index, op_count = [], 0
    for api_id, md_text in results:
        (tmp / "markdown" / f"{api_id}.md").write_text(md_text, encoding="utf-8")
        title_m = re.search(r"^#\s+(.+)$", md_text, re.M)
        entry = {"id": api_id, "title": title_m.group(1).strip() if title_m else api_id,
                 "module": llms_modules.get(api_id) or _module_from_markdown(md_text),
                 "markdown_file": f"markdown/{api_id}.md", "openapi_file": None, "operations": []}
        yaml_text = extract_openapi_yaml(md_text)
        if yaml_text:
            yf = tmp / "openapi" / f"{api_id}.yaml"
            yf.write_text(yaml_text, encoding="utf-8")
            entry["openapi_file"] = f"openapi/{api_id}.yaml"
            for op in contract.parse_openapi_file(yf, service):
                if not entry["module"]:
                    entry["module"] = op.get("module", "")
                entry["operations"].append({"method": op["method"], "path": op["path"],
                                            "summary": op["summary"], "api_key": op["api_key"],
                                            "module": entry["module"]})
            op_count += len(entry["operations"])
        index.append(entry)
    (tmp / "api-index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fetched_at = datetime.now(timezone.utc).isoformat()
    (tmp / "manifest.json").write_text(json.dumps(
        {"service": service, "share_url": share_url, "fetched_at": fetched_at,
         "api_count": len(index), "operation_count": op_count}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    lines = [f"# {service} 接口索引", "", f"同步时间：{fetched_at}", ""]
    by_module: dict[str, list] = {}
    for e in index:
        by_module.setdefault(e.get("module") or "未分组", []).append(e)
    for module in sorted(by_module):
        lines += [f"## {module}（{len(by_module[module])}）", ""]
        lines += [f"- {e['id']} {e['title']}：" +
                  "、".join(f"{o['method']} {o['path']}" for o in e["operations"])
                  for e in by_module[module]]
        lines.append("")
    (tmp / "接口索引.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 手动接口不在 Apifox 里，同步整体替换服务目录时必须原样保留 manual/
    manual = dest / "manual"
    if manual.exists():
        shutil.copytree(manual, tmp / "manual")
    if dest.exists():
        shutil.rmtree(dest)
    tmp.rename(dest)
    return {"service": service, "api_count": len(index), "operation_count": op_count,
            "fetched_at": fetched_at}
