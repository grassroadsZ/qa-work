from __future__ import annotations
"""环境数据库只读连接（DB 断言 / sql 参数来源）。

db_config 结构：
- MySQL:      {type: mysql, host, port=3306, database, username, password_enc}
- PostgreSQL: {type: postgres, host, port=5432, database, username, password_enc}
- SQLite:     {type: sqlite, path}
- 旧兼容:     {url: "mysql+pymysql://..."} / {dsn: ...} / {path: ...}
密码用 QA_WORK_SECRET_KEY 加密存 password_enc（复用 apifox 加密逻辑，
无密钥明文兼容）；界面回显只给 password="***"。
"""
from pathlib import Path
from urllib.parse import quote_plus

from . import apifox, mask

_TYPES = {"mysql": 3306, "postgres": 5432, "postgresql": 5432, "sqlite": None}
_DRIVERS = {"mysql": "mysql+pymysql", "postgres": "postgresql+psycopg",
            "postgresql": "postgresql+psycopg"}


def normalize_type(db_config: dict) -> str:
    t = str((db_config or {}).get("type") or "").lower()
    if t in _TYPES:
        return "postgres" if t == "postgresql" else t
    url = str((db_config or {}).get("url") or (db_config or {}).get("dsn") or "")
    if url.startswith(("mysql", "mariadb")):
        return "mysql"
    if url.startswith(("postgres", "postgresql")):
        return "postgres"
    return "sqlite"


def resolve_password(cfg: dict) -> str:
    if cfg.get("password_enc"):
        return apifox.decrypt_password(str(cfg["password_enc"]))
    return str(cfg.get("password") or "")


def build_url(cfg: dict) -> str:
    """由结构化字段拼 SQLAlchemy 连接串；旧 url/dsn 直接透传（补驱动名）。"""
    url = str(cfg.get("url") or cfg.get("dsn") or "").strip()
    if url:
        for bare, full in (("mysql://", "mysql+pymysql://"),
                           ("mariadb://", "mysql+pymysql://"),
                           ("postgresql://", "postgresql+psycopg://"),
                           ("postgres://", "postgresql+psycopg://")):
            if url.startswith(bare):
                return full + url[len(bare):]
        return url
    t = normalize_type(cfg)
    if t == "sqlite":
        path = cfg.get("path") or cfg.get("database") or ""
        return f"sqlite:///{path}" if path else ""
    host = str(cfg.get("host") or "127.0.0.1")
    port = int(cfg.get("port") or _TYPES[t])
    user = quote_plus(str(cfg.get("username") or ""))
    pwd = quote_plus(resolve_password(cfg))
    auth = user + (f":{pwd}" if pwd else "") + "@" if user else ""
    db = quote_plus(str(cfg.get("database") or ""))
    extra = "?charset=utf8mb4" if t == "mysql" else ""
    return f"{_DRIVERS[t]}://{auth}{host}:{port}/{db}{extra}"


def validate(db_config) -> str | None:
    """返回人话错误，None 表示通过。"""
    if db_config is None:
        return None
    if not isinstance(db_config, dict):
        return "数据库配置格式不对"
    if db_config.get("url") or db_config.get("dsn"):
        return None
    t = normalize_type(db_config)
    if t == "sqlite":
        return None if (db_config.get("path") or db_config.get("database")) \
            else "SQLite 需填数据库文件路径"
    if not str(db_config.get("host") or "").strip():
        return "数据库主机不能为空"
    if not str(db_config.get("database") or "").strip():
        return "数据库名不能为空"
    if not str(db_config.get("username") or "").strip():
        return "数据库用户名不能为空（建议用只读账号）"
    port = db_config.get("port")
    if port not in (None, "") and not (str(port).isdigit() and 1 <= int(port) <= 65535):
        return "数据库端口必须是 1-65535 的数字"
    return None


def prepare_for_store(db_config, old: dict | None = None):
    """保存前处理：明文 password 加密为 password_enc；password='***' 保留旧密码。"""
    if not db_config:
        return db_config
    cfg = dict(db_config)
    pwd = cfg.pop("password", None)
    if pwd == "***":
        if old and old.get("password_enc"):
            cfg["password_enc"] = old["password_enc"]
        elif old and old.get("password"):
            cfg["password_enc"] = apifox.encrypt_password(str(old["password"]))
    elif pwd:
        cfg["password_enc"] = apifox.encrypt_password(str(pwd))
    else:
        cfg.pop("password_enc", None)
    return cfg


def for_display(db_config):
    """回显：去掉 password_enc，有密码时给 password='***'。"""
    if not db_config:
        return db_config
    cfg = dict(db_config)
    has_pwd = bool(cfg.pop("password_enc", None) or cfg.get("password"))
    if has_pwd:
        cfg["password"] = "***"
    for k in ("url", "dsn"):
        if cfg.get(k):
            cfg[k] = mask.mask_url(cfg[k])
    return cfg


def human_error(e: Exception, cfg: dict) -> str:
    msg = str(e)
    low = msg.lower()
    t = normalize_type(cfg)
    name = {"mysql": "MySQL", "postgres": "PostgreSQL", "sqlite": "SQLite"}[t]
    host = cfg.get("host") or ""
    port = cfg.get("port") or _TYPES.get(t) or ""
    where = f"{host}:{port}" if host else ""
    if "no module named" in low or "can't load plugin" in low:
        return f"平台缺少 {name} 驱动，请在后端环境执行 pip install -r requirements.txt 后重启"
    if "access denied" in low or "password authentication failed" in low \
            or "authentication failed" in low:
        return f"{name} 账号或密码不对（用户 {cfg.get('username') or '?'}），检查用户名/密码及该账号的远程登录权限"
    if "unknown database" in low or "does not exist" in low and "database" in low:
        return f"{name} 里没有数据库「{cfg.get('database') or ''}」，检查库名"
    if "connection refused" in low or "can't connect" in low or "could not connect" in low:
        return f"连不上 {name} {where}：服务没启动、端口不对，或防火墙/安全组没放行"
    if "timed out" in low or "timeout" in low:
        return f"连接 {name} {where} 超时：检查主机地址、网络与防火墙"
    if "name or service not known" in low or "nodename nor servname" in low \
            or "temporary failure in name resolution" in low:
        return f"解析不了数据库主机「{host}」，检查主机名/IP 是否写对"
    if "unable to open database file" in low or "no such file" in low:
        return "SQLite 文件路径不存在或无权读取，检查路径"
    if "host" in low and "not allowed" in low:
        return f"{name} 拒绝当前机器连接：该账号未授权从本机 IP 登录（GRANT 时 host 需放行）"
    return f"{name} 连接失败：{msg.splitlines()[0][:200]}"


def _resolve_sqlite_path(path: str) -> str:
    """相对路径按平台根目录解析（dev-mock/mock.db 示例开箱可用）。"""
    p = Path(path).expanduser()
    if p.is_absolute():
        return str(p)
    for base in (Path(__file__).resolve().parents[3], Path.cwd()):
        if (base / p).exists():
            return str(base / p)
    return str(Path(__file__).resolve().parents[3] / p)


def query_first(cfg: dict, sql: str, params: dict):
    """只读执行单条 SELECT（调用方已过 SQL 门禁），返回第一行 dict 或 None。"""
    import sqlite3
    t = normalize_type(cfg)
    url = str(cfg.get("url") or cfg.get("dsn") or "")
    path = ""
    if t == "sqlite":
        path = cfg.get("path") or cfg.get("database") or ""
        if url.startswith("sqlite:///"):
            path = url[len("sqlite:///"):]
    if path:
        conn = sqlite3.connect(f"file:{_resolve_sqlite_path(path)}?mode=ro",
                               uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    from sqlalchemy import create_engine, text
    engine = create_engine(build_url(cfg), connect_args=_connect_args(t),
                           pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            if t in ("mysql", "postgres"):
                conn.execute(text("SET TRANSACTION READ ONLY"))
            row = conn.execute(text(sql), params).mappings().first()
            return dict(row) if row else None
    finally:
        engine.dispose()


def _connect_args(t: str) -> dict:
    if t == "mysql":
        return {"connect_timeout": 5, "read_timeout": 10}
    if t == "postgres":
        return {"connect_timeout": 5}
    return {}


def test_connection(cfg: dict) -> dict:
    """测试连通：跑 SELECT 1。返回 {ok, message}，失败给人话原因。"""
    err = validate(cfg)
    if err:
        return {"ok": False, "message": err}
    try:
        query_first(cfg, "SELECT 1 AS ok", {})
    except Exception as e:  # noqa: BLE001 人话化后返回
        return {"ok": False, "message": human_error(e, cfg)}
    t = normalize_type(cfg)
    name = {"mysql": "MySQL", "postgres": "PostgreSQL", "sqlite": "SQLite"}[t]
    target = cfg.get("path") or cfg.get("database") or ""
    return {"ok": True, "message": f"{name} 连接成功（{target}），只读查询可用"}
