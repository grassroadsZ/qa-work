import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..services import cases, contract, git_repo

router = APIRouter(prefix="/api", tags=["projects"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def _project_out(p: models.Project) -> dict:
    return {"id": p.id, "name": p.name, "asset_repo_path": p.asset_repo_path,
            "apifox_services": list(json.loads(p.apifox_services_json or "{}").keys()),
            "created_at": p.created_at.isoformat() if p.created_at else None}


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    return [_project_out(p) for p in db.query(models.Project).order_by(models.Project.id)]


@router.post("/projects")
async def create_project(body: schemas.ProjectCreate, db: Session = Depends(get_db)):
    if db.query(models.Project).filter_by(name=body.name).first():
        raise HTTPException(409, "项目名已存在")
    async with git_repo.repo_lock(body.asset_repo_path):
        repo = git_repo.init_asset_repo(body.asset_repo_path)
    p = models.Project(name=body.name, asset_repo_path=str(repo),
                       apifox_services_json=json.dumps(body.apifox_services, ensure_ascii=False))
    db.add(p)
    db.commit()
    db.refresh(p)
    return _project_out(p)


@router.get("/projects/{pid}/environments")
def list_environments(pid: int, db: Session = Depends(get_db)):
    _project(db, pid)
    rows = db.query(models.Environment).filter_by(project_id=pid)
    return [{"id": e.id, "name": e.name, "base_urls": json.loads(e.base_urls_json or "{}"),
             "headers": json.loads(e.headers_json or "{}"),
             "login_config": json.loads(e.login_config_json) if e.login_config_json else None,
             "account_pool": json.loads(e.account_pool_json or "{}")} for e in rows]


@router.post("/projects/{pid}/environments")
def create_environment(pid: int, body: schemas.EnvironmentCreate, db: Session = Depends(get_db)):
    _project(db, pid)
    e = models.Environment(project_id=pid, name=body.name,
                           base_urls_json=json.dumps(body.base_urls, ensure_ascii=False),
                           headers_json=json.dumps(body.headers, ensure_ascii=False),
                           login_config_json=json.dumps(body.login_config, ensure_ascii=False) if body.login_config else None,
                           db_config_json=json.dumps(body.db_config, ensure_ascii=False) if body.db_config else None,
                           account_pool_json=json.dumps(body.account_pool, ensure_ascii=False),
                           webhook_url=body.webhook_url)
    db.add(e)
    db.commit()
    db.refresh(e)
    return {"id": e.id, "name": e.name, "base_urls": body.base_urls}


@router.get("/projects/{pid}/functional-cases")
def list_fcs(pid: int, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    fcs, acs = cases.scan_functional_cases(repo), cases.scan_api_cases(repo)
    cov = {p["point"]: p["status"] for p in cases.compute_coverage(fcs, acs)["points"]}
    for fc in fcs:
        for vp in fc.get("verification_points") or []:
            vp["coverage_status"] = cov.get(vp["id"], "uncovered")
    return fcs


@router.get("/projects/{pid}/functional-cases/{fc_id}")
def get_fc(pid: int, fc_id: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    for fc in cases.scan_functional_cases(repo):
        if fc["id"] == fc_id:
            fc["api_cases"] = [ac["id"] for ac in cases.scan_api_cases(repo)
                               if any(c["point"].startswith(fc_id + "-") for c in ac.get("covers") or [])]
            return fc
    raise HTTPException(404, "功能用例不存在")


@router.get("/projects/{pid}/api-cases")
def list_acs(pid: int, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    acs = cases.scan_api_cases(repo)
    for ac in acs:
        ac.pop("raw_yaml", None)
    return acs


@router.get("/projects/{pid}/api-cases/{ac_id}")
def get_ac(pid: int, ac_id: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    for ac in cases.scan_api_cases(repo):
        if ac["id"] == ac_id:
            return ac
    raise HTTPException(404, "接口用例不存在")


@router.get("/projects/{pid}/contracts")
def list_contracts(pid: int, service: str = "", keyword: str = "", db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    ops = contract.scan_contracts(repo)
    return [{k: o[k] for k in ("api_key", "service", "method", "path", "summary")}
            for o in ops if (not service or o["service"] == service)
            and (not keyword or keyword in o["api_key"] or keyword in o["summary"])]


@router.get("/projects/{pid}/contracts/detail")
def contract_detail(pid: int, api_key: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    for o in contract.scan_contracts(repo):
        if o["api_key"] == api_key:
            return o
    raise HTTPException(404, "接口不存在")


@router.get("/projects/{pid}/coverage")
def coverage(pid: int, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    return cases.compute_coverage(cases.scan_functional_cases(repo), cases.scan_api_cases(repo))
