from __future__ import annotations
"""环境管理 API（M3）：服务地址映射 / 公共 headers / 数据库连接 /
账号池 / 失败通知。界面结构化表单填写，不再手写 JSON。
db_config: {type: mysql|sqlite（postgres 暂未支持）, host, port, database, username,
password_enc} 或旧 {type: sqlite, path} / {url}；数据库密码加密存储、回显掩码。
login_config 已移除：登录是接口用例 setup 前置步骤（login: true），环境不配登录；
存量 login_config_json 保留兼容读、不再使用，写入忽略。
密钥脱敏返回；更新时传回 "***" 表示保留原值。
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..services import audit, dbconn, mask

router = APIRouter(prefix="/api", tags=["environments"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def env_out(e: models.Environment) -> dict:
    return {
        "id": e.id, "project_id": e.project_id, "name": e.name,
        "base_urls": json.loads(e.base_urls_json or "{}"),
        "headers": mask.mask_value(json.loads(e.headers_json or "{}")),
        "login_config": mask.mask_value(json.loads(e.login_config_json)) if e.login_config_json else None,
        "db_config": dbconn.for_display(mask.mask_value(
            json.loads(e.db_config_json))) if e.db_config_json else None,
        "account_pool": mask.mask_value(json.loads(e.account_pool_json or "{}")),
        "webhook_url": mask.mask_url(e.webhook_url),
        "version": e.version or 1,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


def _validate(base_urls, db_config):
    if not isinstance(base_urls, dict) or not base_urls:
        raise HTTPException(422, "base_urls 必须是服务名到地址的映射，如 {\"vonci\": \"http://127.0.0.1:9001\"}")
    for svc, url in base_urls.items():
        if not str(url).startswith(("http://", "https://")):
            raise HTTPException(422, f"base_urls.{svc} 必须是 http(s) 地址: {url}")
    err = dbconn.validate(db_config)
    if err:
        raise HTTPException(422, err)


def _merge_masked(new, old):
    """更新时客户端传回的脱敏占位 *** 保留原值，避免把密钥冲掉。"""
    if new == mask.MASK:
        return old
    if isinstance(new, dict) and isinstance(old, dict):
        return {k: _merge_masked(v, old.get(k)) for k, v in new.items()}
    if isinstance(new, list) and isinstance(old, list):
        return [_merge_masked(v, old[i] if i < len(old) else None) for i, v in enumerate(new)]
    return new


@router.get("/projects/{pid}/environments")
def list_environments(pid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    rows = db.query(models.Environment).filter_by(project_id=pid).order_by(models.Environment.id)
    return [env_out(e) for e in rows]


def _check_name_unique(db, pid, name, exclude_id=None):
    name = (name or "").strip()
    if not name:
        raise HTTPException(422, "环境名称不能为空")
    for e in db.query(models.Environment).filter_by(project_id=pid):
        if e.id != exclude_id and e.name.strip() == name:
            raise HTTPException(409, f"本项目已有同名环境「{name}」，请换个名称")
    return name


@router.post("/projects/{pid}/environments")
def create_environment(pid: int, body: schemas.EnvironmentCreate, db: Session = Depends(get_db)):
    _project(db, pid)
    body.name = _check_name_unique(db, pid, body.name)
    body.db_config = dbconn.prepare_for_store(body.db_config)
    _validate(body.base_urls, body.db_config)
    e = models.Environment(
        project_id=pid, name=body.name,
        base_urls_json=json.dumps(body.base_urls, ensure_ascii=False),
        headers_json=json.dumps(body.headers, ensure_ascii=False),
        login_config_json=None,
        db_config_json=json.dumps(body.db_config, ensure_ascii=False) if body.db_config else None,
        account_pool_json=json.dumps(body.account_pool, ensure_ascii=False),
        webhook_url=body.webhook_url)
    db.add(e)
    db.commit()
    db.refresh(e)
    audit.add(db, pid, "create_environment", "environment", e.id,
              detail={"name": e.name, "base_urls": body.base_urls})
    db.commit()
    return env_out(e)


@router.get("/projects/{pid}/environments/{eid}")
def get_environment(pid: int, eid: int, db: Session = Depends(get_db)):
    e = db.get(models.Environment, eid)
    if not e or e.project_id != pid:
        raise HTTPException(404, "环境不存在")
    return env_out(e)


@router.put("/projects/{pid}/environments/{eid}")
def update_environment(pid: int, eid: int, body: schemas.EnvironmentUpdate,
                       db: Session = Depends(get_db)):
    e = db.get(models.Environment, eid)
    if not e or e.project_id != pid:
        raise HTTPException(404, "环境不存在")
    if body.version is not None and body.version != (e.version or 1):
        raise HTTPException(409, f"环境「{e.name}」已被他人修改（当前版本 v{e.version or 1}），"
                                 "请刷新后重新编辑，避免覆盖他人的修改")
    old = {"headers": json.loads(e.headers_json or "{}"),
           "db_config": json.loads(e.db_config_json) if e.db_config_json else None,
           "account_pool": json.loads(e.account_pool_json or "{}")}
    if body.name:
        e.name = _check_name_unique(db, pid, body.name, exclude_id=eid)
    if body.base_urls is not None:
        e.base_urls_json = json.dumps(body.base_urls, ensure_ascii=False)
    if body.headers is not None:
        e.headers_json = json.dumps(_merge_masked(body.headers, old["headers"]), ensure_ascii=False)
    if body.db_config is not None:
        merged = dbconn.prepare_for_store(body.db_config, old["db_config"])
        e.db_config_json = json.dumps(merged, ensure_ascii=False) if merged else None
    if body.account_pool is not None:
        e.account_pool_json = json.dumps(
            _merge_masked(body.account_pool, old["account_pool"]), ensure_ascii=False)
    if body.webhook_url is not None:
        e.webhook_url = body.webhook_url or None
    _validate(json.loads(e.base_urls_json or "{}"),
              json.loads(e.db_config_json) if e.db_config_json else None)
    e.version = (e.version or 1) + 1
    audit.add(db, pid, "update_environment", "environment", e.id, detail={"name": e.name})
    db.commit()
    db.refresh(e)
    return env_out(e)


class TestDbIn(schemas.BaseModel):
    db_config: dict
    environment_id: int | None = None  # 编辑已有环境时传，password="***" 复用已存密码


@router.post("/projects/{pid}/environments/test-db-connection")
def test_db_connection(pid: int, body: TestDbIn, db: Session = Depends(get_db)):
    """保存前测试数据库连通（SELECT 1），失败报人话原因。"""
    _project(db, pid)
    cfg = dict(body.db_config or {})
    if cfg.get("password") == mask.MASK and body.environment_id:
        e = db.get(models.Environment, body.environment_id)
        if e and e.project_id == pid and e.db_config_json:
            old = json.loads(e.db_config_json)
            cfg = dbconn.prepare_for_store(cfg, old)
    elif cfg.get("password"):
        cfg = dbconn.prepare_for_store(cfg)
    return dbconn.test_connection(cfg)


@router.delete("/projects/{pid}/environments/{eid}")
def delete_environment(pid: int, eid: int, db: Session = Depends(get_db)):
    e = db.get(models.Environment, eid)
    if not e or e.project_id != pid:
        raise HTTPException(404, "环境不存在")
    # 引用该环境的定时任务一并停用并明示，不留到调度 tick 静默停用/run-now 500
    referencing = db.query(models.Schedule).filter_by(
        project_id=pid, environment_id=eid).all()
    disabled = [{"id": s.id, "name": s.name} for s in referencing if s.enabled]
    for s in referencing:
        s.enabled = False
        s.next_run_at = None
    audit.add(db, pid, "delete_environment", "environment", eid,
              detail={"name": e.name, "disabled_schedules": disabled})
    db.delete(e)
    db.commit()
    return {"ok": True, "id": eid, "disabled_schedules": disabled}


@router.get("/projects/{pid}/environments/{eid}/account-leases")
def list_account_leases(pid: int, eid: int, db: Session = Depends(get_db)):
    """当前账号租约（account_leases 表，过期租约下次取号时清理）。"""
    _project(db, pid)
    e = db.get(models.Environment, eid)
    if not e or e.project_id != pid:
        raise HTTPException(404, "环境不存在")
    rows = db.query(models.AccountLease).filter_by(environment_id=eid) \
        .order_by(models.AccountLease.id)
    return [{"id": r.id, "environment_id": r.environment_id, "pool_name": r.pool_name,
             "account_key": r.account_key, "execution_id": r.execution_id,
             "leased_at": r.leased_at.isoformat() if r.leased_at else None,
             "expires_at": r.expires_at.isoformat() if r.expires_at else None}
            for r in rows]
