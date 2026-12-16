from __future__ import annotations
import csv
import io
import json
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..db import get_db
from pydantic import BaseModel

from ..services import (apifox, audit, cases, contract, dependencies,
                        drafts as draft_svc, gates, git_repo, importer,
                        overview as overview_svc, paging)
from ..services import requirement_points as rp_svc
from .. import models as _m

router = APIRouter(prefix="/api", tags=["projects"])


def _project(db: Session, pid: int) -> models.Project:
    p = db.get(models.Project, pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


def _project_out(p: models.Project, db: Session | None = None) -> dict:
    out = {"id": p.id, "name": p.name, "asset_repo_path": p.asset_repo_path,
           "apifox_services": list(json.loads(p.apifox_services_json or "{}").keys()),
           "created_at": p.created_at.isoformat() if p.created_at else None,
           "last_activity_at": None}
    if db is not None:  # 前端默认进最近有活动的项目，不再默认第一个
        out["last_activity_at"] = overview_svc._iso(
            overview_svc.last_activity_ts(db, p))
    return out


def _resolve_asset_path(db: Session, raw: str, name: str) -> Path:
    """资产仓库路径解析：留空自动建 <平台>/data/projects/<slug>/（项目目录内，
    与 DB/报告同处 data/，clone 后自包含）；~/ 展开；
    相对路径拼用户主目录（不按后端启动目录，避免建到 backend/ 下找不到）。
    默认目录撞车（已存在且非空，或已被其他项目使用）自动加后缀 -2/-3，
    绝不覆盖合并已有目录。"""
    raw = (raw or "").strip()
    if not raw:
        slug = re.sub(r"[^\w\-]+", "-", name.strip(), flags=re.UNICODE).strip("-") or "project"
        base = settings.data_dir / "projects"
        candidate, n = base / slug, 1
        while True:
            taken = db.query(models.Project).filter_by(
                asset_repo_path=str(candidate.resolve())).first()
            occupied = candidate.exists() and any(candidate.iterdir())
            if not taken and not occupied:
                return candidate.resolve()
            n += 1
            candidate = base / f"{slug}-{n}"
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.home() / path
    return path.resolve()


_SYSTEM_DIRS = ("/etc", "/usr", "/var", "/bin", "/sbin", "/boot", "/sys", "/proc",
                "/dev", "/root", "/opt", "/lib", "/lib64")


def _check_asset_path_safe(path: Path):
    """资产路径防误填：禁系统目录；已存在非空且不是资产仓库的目录拒绝
    （否则会在里面 git init 并把既有文件全量提交）。"""
    sp = str(path)
    # 默认资产目录 data/projects 是平台自己生成的（root 运行时平台可能在 /root 下），不被系统目录禁令误伤
    default_base = str((settings.data_dir / "projects").resolve())
    if sp == default_base or sp.startswith(default_base + "/"):
        pass
    elif sp == "/" or any(sp == d or sp.startswith(d + "/") for d in _SYSTEM_DIRS):
        raise HTTPException(422, f"资产仓库路径不能放在系统目录: {path}")
    if path.exists() and any(path.iterdir()):
        markers = (".git", "api-cases", "functional-cases", "contracts")
        if not any((path / m).exists() for m in markers):
            raise HTTPException(422, f"目录已存在且非空、又不是 qa-work 资产仓库，"
                                     f"拒绝在里面初始化（会把既有文件全量 git 提交）: {path}")


def _check_path_free(db: Session, path: Path, exclude_id: int | None = None):
    q = db.query(models.Project).filter_by(asset_repo_path=str(path))
    if exclude_id:
        q = q.filter(models.Project.id != exclude_id)
    other = q.first()
    if other:
        raise HTTPException(409, f"资产仓库路径已被项目「{other.name}」使用：{path}")


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    return [_project_out(p, db) for p in db.query(models.Project).order_by(models.Project.id)]


@router.get("/projects/{pid}/overview")
def project_overview(pid: int, db: Session = Depends(get_db)):
    """项目概览聚合：需求/评审疑问/需求点/功能用例/验证点/接口用例/接口库一次返回。"""
    return overview_svc.build_overview(db, _project(db, pid))


@router.get("/projects/{pid}/requirements/detail")
def requirement_detail(pid: int, file: str, db: Session = Depends(get_db)):
    """需求原文正文（含澄清记录段）；file=requirements/xxx.md，防路径穿越。"""
    repo = Path(_project(db, pid).asset_repo_path)
    detail = overview_svc.requirement_detail(repo, file)
    if detail is None:
        raise HTTPException(404, "需求文件不存在")
    return detail


@router.post("/projects")
async def create_project(body: schemas.ProjectCreate, db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "项目名不能为空")
    if db.query(models.Project).filter_by(name=name).first():
        raise HTTPException(409, "项目名已存在")
    path = _resolve_asset_path(db, body.asset_repo_path, name)
    _check_asset_path_safe(path)
    _check_path_free(db, path)
    async with git_repo.repo_lock(str(path)):
        repo = git_repo.init_asset_repo(str(path))
    p = models.Project(name=name, asset_repo_path=str(repo), apifox_services_json="{}")
    apifox.save_services(p, body.apifox_services)  # 密码加密存（无密钥明文兼容）
    db.add(p)
    db.commit()
    db.refresh(p)
    audit.add(db, p.id, "create_project", "project", p.id,
              detail={"name": p.name, "asset_repo_path": p.asset_repo_path})
    db.commit()
    return _project_out(p)


@router.put("/projects/{pid}")
async def update_project(pid: int, body: schemas.ProjectUpdate, db: Session = Depends(get_db)):
    """编辑项目名/资产仓库路径；改路径初始化新目录结构，旧目录保留不动。"""
    p = _project(db, pid)
    old_name, old_path = p.name, p.asset_repo_path
    if body.name is not None:
        name = body.name.strip()
        if not name:
            raise HTTPException(422, "项目名不能为空")
        dup = db.query(models.Project).filter_by(name=name).first()
        if dup and dup.id != pid:
            raise HTTPException(409, "项目名已存在")
        p.name = name
    if body.asset_repo_path is not None and body.asset_repo_path.strip():
        path = _resolve_asset_path(db, body.asset_repo_path, p.name)
        if str(path) != p.asset_repo_path:
            _check_asset_path_safe(path)
            _check_path_free(db, path, exclude_id=pid)
            async with git_repo.repo_lock(str(path)):
                repo = git_repo.init_asset_repo(str(path))
            p.asset_repo_path = str(repo)
    db.commit()
    db.refresh(p)
    audit.add(db, p.id, "update_project", "project", p.id,
              detail={"old_name": old_name, "name": p.name,
                      "old_asset_repo_path": old_path,
                      "asset_repo_path": p.asset_repo_path})
    db.commit()
    return _project_out(p)


@router.delete("/projects/{pid}")
def delete_project(pid: int, db: Session = Depends(get_db)):
    """删除项目运行时数据；资产 Git 仓库保留在磁盘上，不删正式资产。"""
    p = _project(db, pid)
    conv_ids = [c.id for c in db.query(models.Conversation).filter_by(project_id=pid)]
    draft_ids = [d.id for d in db.query(models.Draft).filter_by(project_id=pid)]
    env_ids = [e.id for e in db.query(models.Environment).filter_by(project_id=pid)]
    deleted = {}
    if draft_ids:
        deleted["review_findings"] = db.query(models.ReviewFinding).filter(
            models.ReviewFinding.draft_id.in_(draft_ids)).delete(synchronize_session=False)
    if conv_ids:
        deleted["messages"] = db.query(models.Message).filter(
            models.Message.conversation_id.in_(conv_ids)).delete(synchronize_session=False)
        deleted["agent_runs"] = db.query(models.AgentRun).filter(
            models.AgentRun.conversation_id.in_(conv_ids)).delete(synchronize_session=False)
    if env_ids:
        deleted["account_leases"] = db.query(models.AccountLease).filter(
            models.AccountLease.environment_id.in_(env_ids)).delete(synchronize_session=False)
    task_ids = [t.id for t in db.query(models.TaskRun).filter_by(project_id=pid)]
    if task_ids:
        deleted["task_steps"] = db.query(models.TaskStep).filter(
            models.TaskStep.task_run_id.in_(task_ids)).delete(synchronize_session=False)
        deleted["task_runs"] = db.query(models.TaskRun).filter(
            models.TaskRun.id.in_(task_ids)).delete(synchronize_session=False)
    for model in (models.NotificationLog, models.Schedule, models.Conflict,
                  models.Impact, models.ContractSync, models.Execution,
                  models.ExecutionBatch, models.Draft, models.Conversation,
                  models.Environment, models.AuditLog):
        deleted[model.__tablename__] = db.query(model).filter_by(
            project_id=pid).delete(synchronize_session=False)
    name, repo = p.name, p.asset_repo_path
    db.delete(p)
    db.commit()
    import shutil as _sh
    _sh.rmtree(settings.data_dir / "reports" / str(pid), ignore_errors=True)
    return {"deleted_project": name, "asset_repo_retained": repo, "deleted_rows": deleted}


@router.get("/projects/{pid}/functional-cases")
def list_fcs(pid: int, keyword: str = "", page: int = 1, page_size: int = 50,
             db: Session = Depends(get_db)):
    """功能用例列表：服务端分页+搜索。覆盖率统计走 /coverage 全量口径，不受分页影响。"""
    repo = Path(_project(db, pid).asset_repo_path)
    fcs, acs = cases.scan_functional_cases(repo), cases.scan_api_cases(repo)
    cov = {p["point"]: p["status"] for p in cases.compute_coverage(fcs, acs)["points"]}
    rp_titles = {r["id"]: r["title"] for r in rp_svc.scan_requirement_points(repo)}

    def search_values(fc):
        return [fc.get("id"), fc.get("title"), fc.get("status"), fc.get("requirement"),
                *(fc.get("tags") or []), *(fc.get("requirement_points") or []),
                *[rp_titles.get(rid, "") for rid in fc.get("requirement_points") or []],
                *[vp.get("id") for vp in fc.get("verification_points") or []]]

    out = paging.paginate(fcs, keyword, search_values, page, page_size)
    for fc in out["items"]:  # 只 enrich 当前页
        fc["requirement_point_titles"] = {rid: rp_titles.get(rid, "")
                                          for rid in fc.get("requirement_points") or []}
        for vp in fc.get("verification_points") or []:
            vp["coverage_status"] = cov.get(vp["id"], "uncovered")
    return out


class FunctionalCaseCreate(BaseModel):
    title: str
    preconditions: list[str] = []
    steps: list[str] = []
    verification_points: list[str] = []  # 每条一句可判定预期
    requirement_points: list[str] = []
    tags: list[str] = []


@router.post("/projects/{pid}/functional-cases")
async def create_functional_case(pid: int, body: FunctionalCaseCreate,
                                 db: Session = Depends(get_db)):
    """手动新增功能用例：过同一套门禁后直接落盘 functional-cases/FC-xxxx.md
    并 commit（人写的内容不跑 AI 审稿、不走草案采纳）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    clean = lambda xs: [str(x).strip() for x in xs if str(x).strip()]
    title = body.title.strip()
    steps, expects = clean(body.steps), clean(body.verification_points)
    rp_ids = list(dict.fromkeys(clean(body.requirement_points)))
    if not title:
        raise HTTPException(422, "用例标题不能为空")
    if not steps:
        raise HTTPException(422, "操作步骤不能为空（至少写一步）")
    if not expects:
        raise HTTPException(422, "验证点不能为空（至少写一条可判定的预期）")
    async with git_repo.repo_lock(str(repo)):
        fc_id = draft_svc.next_asset_id(db, repo, "functional_case", pid)
        rps = {r["id"]: r for r in rp_svc.scan_requirement_points(repo)}
        payload = {
            "id": fc_id, "title": title, "status": "active", "version": 1,
            "tags": clean(body.tags) or ["手动新增"],
            "requirement": next((rps[r].get("requirement") or "" for r in rp_ids
                                 if r in rps and rps[r].get("requirement")), ""),
            "references": [], "requirement_points": rp_ids,
            "preconditions": clean(body.preconditions),
            "steps": steps,
            "verification_points": [
                {"id": f"{fc_id}-V{i}", "expect": e,
                 **({"requirement_point": rp_ids[0]} if len(rp_ids) == 1 else {})}
                for i, e in enumerate(expects, 1)],
        }
        result = gates.run_gates(repo, "functional_case", payload)
        if result.errors:
            raise HTTPException(422, {"message": "功能用例校验未过，未落盘",
                                      "errors": result.errors})
        rel = f"functional-cases/{fc_id}.md"
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(cases.render_functional_case(payload), encoding="utf-8")
        commit = git_repo.commit_paths(repo, f"feat: 手动新增功能用例 {fc_id} {title}", [rel])
    audit.add(db, pid, "create_functional_case", "functional_case", fc_id,
              detail={"title": title, "requirement_points": rp_ids}, commit_hash=commit)
    db.commit()
    return {**payload, "file": rel, "commit_hash": commit,
            "warnings": result.warnings}


@router.get("/projects/{pid}/functional-cases/import-template")
def import_template(pid: int, db: Session = Depends(get_db)):
    """标准导入模板下载（表头与导入列映射一致，带示例行与填写说明页）。
    必须注册在 /functional-cases/{fc_id} 之前，否则被当成用例编号。"""
    _project(db, pid)
    return Response(
        content=importer.build_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":
                 'attachment; filename="functional-cases-template.xlsx"'})


@router.get("/projects/{pid}/functional-cases/export")
def export_functional_cases(pid: int, format: str = "markdown",
                            db: Session = Depends(get_db)):
    """功能用例导出 Markdown/CSV 供评审（§15）。"""
    project = _project(db, pid)
    repo = Path(project.asset_repo_path)
    fcs, acs = cases.scan_functional_cases(repo), cases.scan_api_cases(repo)
    cov = {pt["point"]: pt["status"]
           for pt in cases.compute_coverage(fcs, acs)["points"]}
    fmt = format.lower()
    if fmt in ("md", "markdown"):
        lines = [f"# {project.name} 功能用例导出", ""]
        for fc in fcs:
            lines += [f"## {fc['id']} {fc.get('title', '')}", "",
                      f"- 状态：{fc.get('status', '')}；版本：{fc.get('version', '')}；"
                      f"标签：{', '.join(fc.get('tags') or [])}",
                      f"- 需求：{fc.get('requirement', '')}", "", "### 前置条件"]
            lines += [f"{i}. {x}" for i, x in enumerate(fc.get("preconditions") or [], 1)]
            lines += ["", "### 操作步骤"]
            lines += [f"{i}. {x}" for i, x in enumerate(fc.get("steps") or [], 1)]
            lines += ["", "### 验证点", "",
                      "| 编号 | 预期 | 覆盖状态 |", "|---|---|---|"]
            for vp in fc.get("verification_points") or []:
                expect = str(vp.get("expect", "")).replace("|", "\\|")
                lines.append(f"| {vp['id']} | {expect} | {cov.get(vp['id'], 'uncovered')} |")
            lines.append("")
        content, media, ext = "\n".join(lines) + "\n", "text/markdown; charset=utf-8", "md"
    elif fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "title", "status", "version", "tags", "requirement",
                         "references", "preconditions", "steps", "verification_points",
                         "coverage"])
        for fc in fcs:
            vps = fc.get("verification_points") or []
            writer.writerow([
                fc["id"], fc.get("title", ""), fc.get("status", ""), fc.get("version", ""),
                ";".join(fc.get("tags") or []), fc.get("requirement", ""),
                ";".join(fc.get("references") or []),
                "\n".join(fc.get("preconditions") or []),
                "\n".join(fc.get("steps") or []),
                "\n".join(f"{vp['id']}: {vp.get('expect', '')}" for vp in vps),
                ";".join(f"{vp['id']}={cov.get(vp['id'], 'uncovered')}" for vp in vps)])
        content = "\ufeff" + buf.getvalue()  # BOM 让 Excel 正确识别 UTF-8
        media, ext = "text/csv; charset=utf-8", "csv"
    else:
        raise HTTPException(422, "format 只支持 markdown / csv")
    audit.add(db, pid, "export_functional_cases", "functional_case", "all",
              detail={"format": fmt, "count": len(fcs)})
    db.commit()
    return Response(content=content, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="functional-cases.{ext}"'})


@router.get("/projects/{pid}/audit-logs")
def list_audit_logs(pid: int, action: str = "", db: Session = Depends(get_db)):
    _project(db, pid)
    q = db.query(models.AuditLog).filter_by(project_id=pid)
    if action:
        q = q.filter_by(action=action)
    return [audit.out(r) for r in q.order_by(models.AuditLog.id.desc()).limit(200)]


@router.get("/projects/{pid}/dependencies")
def dependency_graph(pid: int, db: Session = Depends(get_db)):
    """include 依赖图：每条接口用例直接 include 的子用例 + 被谁引用。"""
    repo = Path(_project(db, pid).asset_repo_path)
    graph = dependencies.dependency_graph(repo)
    return [{"api_case_id": cid, "includes": children,
             "included_by": dependencies.dependents(repo, cid)}
            for cid, children in sorted(graph.items())]


@router.get("/projects/{pid}/functional-cases/{fc_id}")
def get_fc(pid: int, fc_id: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    for fc in cases.scan_functional_cases(repo):
        if fc["id"] == fc_id:
            fc["requirement_point_details"] = [
                r for r in rp_svc.scan_requirement_points(repo)
                if r["id"] in (fc.get("requirement_points") or [])]
            fc["api_cases"] = [ac["id"] for ac in cases.scan_api_cases(repo)
                               if any(c["point"].startswith(fc_id + "-") for c in ac.get("covers") or [])]
            return fc
    raise HTTPException(404, "功能用例不存在")


@router.get("/projects/{pid}/api-cases")
def list_acs(pid: int, keyword: str = "", page: int = 1, page_size: int = 50,
             db: Session = Depends(get_db)):
    """接口用例列表：服务端分页+搜索（编号/标题/标签/覆盖验证点/include/步骤接口）。"""
    repo = Path(_project(db, pid).asset_repo_path)
    acs = cases.scan_api_cases(repo)
    cov = {pt["point"]: pt["status"] for pt in cases.compute_coverage(
        cases.scan_functional_cases(repo), acs)["points"]}
    pending = {}
    for imp in db.query(_m.Impact).filter_by(project_id=pid, status="pending"):
        pending[imp.affected_asset_id] = pending.get(imp.affected_asset_id, 0) + 1
    # include 反向图只算一次（原逐条 dependents() 会把全部用例文件重扫 N 遍）
    includes_of = {ac["id"]: [d["child_id"] for d in dependencies.direct_includes(ac)]
                   for ac in acs}
    reverse: dict[str, list[str]] = {}
    for parent, children in includes_of.items():
        for child in children:
            reverse.setdefault(child, []).append(parent)

    def included_by(cid):
        seen, queue = [], list(reverse.get(cid, []))
        while queue:
            cur = queue.pop(0)
            if cur == cid or cur in seen:
                continue
            seen.append(cur)
            queue += reverse.get(cur, [])
        return sorted(seen)

    def search_values(ac):
        return [ac.get("id"), ac.get("title"), ac.get("status"),
                *(ac.get("tags") or []),
                *[c.get("point") for c in ac.get("covers") or []],
                *includes_of.get(ac["id"], []), *included_by(ac["id"]),
                *[s.get("api") for _phase, s in dependencies.all_steps(ac)]]

    out = paging.paginate(acs, keyword, search_values, page, page_size)
    for ac in out["items"]:  # 只 enrich 当前页
        ac.pop("raw_yaml", None)
        statuses = [cov.get(c.get("point"), "uncovered") for c in ac.get("covers") or []]
        ac["coverage_status"] = "stale" if "stale" in statuses else \
            "uncovered" if statuses and all(s == "uncovered" for s in statuses) else "synced"
        ac["pending_impacts"] = pending.get(ac["id"], 0)
        ac["includes"] = includes_of.get(ac["id"], [])
        ac["included_by"] = included_by(ac["id"])
    return out


@router.get("/projects/{pid}/api-cases/{ac_id}")
def get_ac(pid: int, ac_id: str, db: Session = Depends(get_db)):
    repo = Path(_project(db, pid).asset_repo_path)
    for ac in cases.scan_api_cases(repo):
        if ac["id"] == ac_id:
            return ac
    raise HTTPException(404, "接口用例不存在")


@router.get("/projects/{pid}/contracts")
def list_contracts(pid: int, service: str = "", keyword: str = "", module: str = "",
                   method: str = "", page: int = 1, page_size: int = 50,
                   db: Session = Depends(get_db)):
    """接口库列表：服务端分页 + 模块树计数。几百个接口不再全量返回/渲染。
    module 按路径前缀筛选（选「交易」含「交易/委托下单」）。"""
    repo = Path(_project(db, pid).asset_repo_path)
    ops = contract.scan_contracts(repo)
    # 模块树：服务 -> 模块路径逐级计数
    tree: dict = {}
    for o in ops:
        node = tree.setdefault(o["service"], {"name": o["service"], "path": "", "count": 0, "children": {}})
        node["count"] += 1
        parts = [x for x in (o.get("module") or "未分组").split("/") if x]
        cur = node
        for i, part in enumerate(parts):
            cur = cur["children"].setdefault(
                part, {"name": part, "path": "/".join(parts[:i + 1]), "count": 0, "children": {}})
            cur["count"] += 1

    def _tree_out(node):
        return {"name": node["name"], "path": node["path"], "count": node["count"],
                "children": [_tree_out(c) for c in sorted(node["children"].values(),
                                                          key=lambda x: x["name"])]}

    kw = keyword.strip().lower()
    filtered = [o for o in ops
                if (not service or o["service"] == service)
                and (not method or o["method"] == method.upper())
                and (not module or (o.get("module") or "") == module
                     or (o.get("module") or "").startswith(module.rstrip("/") + "/"))
                and (not kw or kw in o["api_key"].lower() or kw in (o.get("summary") or "").lower()
                     or kw in (o.get("module") or "").lower())]
    filtered.sort(key=lambda o: (o["service"], o.get("module") or "", o["path"], o["method"]))
    page_size = max(1, min(page_size, 200))
    page = max(1, page)
    total = len(filtered)
    items = filtered[(page - 1) * page_size: page * page_size]
    return {"items": [{**{k: o.get(k, "") for k in
                          ("api_key", "service", "method", "path", "summary", "module", "source")},
                       "manual": bool(o.get("manual")),
                       "source_conflict": bool(o.get("source_conflict"))}
                      for o in items],
            "total": total, "all_total": len(ops), "page": page, "page_size": page_size,
            "modules": [_tree_out(tree[s]) for s in sorted(tree)]}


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
