"""业务需求文档页面：列表、新建/编辑、详情、规则增删、导入数据库。

薄调用层：全部业务逻辑在 qaw/core/requirement_service.py，路由只做
表单解析与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。

需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
文档；“导入到数据库”只是把文档解析后写入导入快照表（幂等 upsert），
列表与详情页据此显示每行的来源状态（“文档”或“已导入”）。
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import VALIDATION_ERROR, QawError, requirement_service, traceability_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/requirements", tags=["requirements"])

_RULE_FIELD_RE = re.compile(r"^rules\[(\d+)\]\[(\w+)\]$")
_RULE_FIELDS = ("condition", "expected", "priority", "linked_endpoints", "case_hint", "boundary")


def _require_project(conn: sqlite3.Connection, request: Request):
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


def _parse_rules_form(form: dict) -> list[dict]:
    """解析 `rules[0][condition]` 这种带下标的表单字段为规则列表。"""
    grouped: dict[int, dict[str, str]] = {}
    for key, value in form.items():
        match = _RULE_FIELD_RE.match(key)
        if not match:
            continue
        index = int(match.group(1))
        field = match.group(2)
        if field not in _RULE_FIELDS:
            continue
        grouped.setdefault(index, {})[field] = str(value or "")
    rules: list[dict] = []
    for index in sorted(grouped):
        raw = grouped[index]
        condition = raw.get("condition", "").strip()
        expected = raw.get("expected", "").strip()
        if not condition and not expected:
            continue  # 全空的模板行视为未填写，跳过
        rules.append(
            {
                "condition": condition,
                "expected": expected,
                "priority": raw.get("priority", "medium").strip() or "medium",
                "linked_endpoints": [
                    item.strip()
                    for item in raw.get("linked_endpoints", "").replace("\n", ",").split(",")
                    if item.strip()
                ],
                "case_hint": raw.get("case_hint", "").strip(),
                "boundary": raw.get("boundary", "").strip(),
            }
        )
    return rules


def _parse_single_rule_form(form: dict) -> dict:
    return {
        "condition": str(form.get("condition") or "").strip(),
        "expected": str(form.get("expected") or "").strip(),
        "priority": str(form.get("priority") or "medium").strip() or "medium",
        "linked_endpoints": [
            item.strip()
            for item in str(form.get("linked_endpoints") or "").replace("\n", ",").split(",")
            if item.strip()
        ],
        "case_hint": str(form.get("case_hint") or "").strip(),
        "boundary": str(form.get("boundary") or "").strip(),
    }


@router.get("", response_class=HTMLResponse)
def requirements_page(request: Request, conn: DbConn) -> HTMLResponse:
    project = resolve_project(conn, request)
    docs = (
        requirement_service.list_requirements(Path(project.root_path)) if project else []
    )
    imported = (
        requirement_service.imported_ids(conn, project.id) if project else set()
    )
    return render_page(
        request,
        conn,
        "requirements.html",
        current_project=project,
        requirements=docs,
        imported_ids=imported,
    )


@router.post("")
async def create_requirement_route(request: Request, conn: DbConn) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    doc = requirement_service.create_requirement(
        Path(project.root_path),
        title=str(form.get("title") or ""),
        background=str(form.get("background") or ""),
        goal=str(form.get("goal") or ""),
        scope=str(form.get("scope") or ""),
        rules=_parse_rules_form(form),
        owner=current_operator(request),
    )
    return RedirectResponse(f"/requirements/{doc.slug}", status_code=303)


@router.post("/import")
async def import_requirements_route(request: Request, conn: DbConn) -> RedirectResponse:
    project = _require_project(conn, request)
    requirement_service.import_requirements(conn, project.id, Path(project.root_path))
    return RedirectResponse("/requirements", status_code=303)


@router.get("/traceability", response_class=HTMLResponse)
def traceability_page(request: Request, conn: DbConn) -> HTMLResponse:
    """追溯矩阵：行 = 需求，列 = 用例数 / 已生成代码数 / 缺陷数 /
    最近执行结果 / 覆盖状态 / 套件；无用例需求标“未覆盖”，
    无需求关联的缺陷列为“孤儿缺陷”并提示补链（只读展示）。

    注意：本路由必须定义在 `/{slug}` 之前，否则 /traceability 会被
    当作需求 slug 匹配进详情页。
    """
    project = resolve_project(conn, request)
    matrix = (
        traceability_service.build_matrix(conn, project.id, Path(project.root_path))
        if project
        else traceability_service.TraceabilityMatrix()
    )
    return render_page(
        request,
        conn,
        "traceability.html",
        current_project=project,
        matrix=matrix,
        errors=matrix.errors,
    )


@router.post("/{slug}/impact")
def analyze_impact_route(request: Request, slug: str, conn: DbConn) -> RedirectResponse:
    """需求升版影响分析：沿追溯链扩散，关联用例标 needs_review、
    已生成代码标 stale，影响清单落到需求文件夹下 impact/v<版本>.md。"""
    project = _require_project(conn, request)
    traceability_service.analyze_impact(
        conn,
        project.id,
        Path(project.root_path),
        slug,
        operator=current_operator(request),
    )
    return RedirectResponse("/requirements/traceability", status_code=303)


@router.post("/{slug}/impact/{version}/resolve")
def resolve_impact_route(
    request: Request, slug: str, version: int, conn: DbConn
) -> RedirectResponse:
    """复核通过，清掉 needs_review 标记（清单 JSON 置为 resolved）。"""
    project = _require_project(conn, request)
    traceability_service.resolve_impact(
        Path(project.root_path), slug, version, operator=current_operator(request)
    )
    return RedirectResponse("/requirements/traceability", status_code=303)


@router.post("/{slug}/validate", response_class=HTMLResponse)
def validate_requirement_route(
    request: Request, slug: str, conn: DbConn
) -> HTMLResponse:
    """详情页的“校验格式”按钮：严格校验文档格式，结果直接展示在详情页。"""
    project = _require_project(conn, request)
    doc = requirement_service.get_requirement(Path(project.root_path), slug)
    validation = requirement_service.validate_requirement(Path(project.root_path), slug)
    endpoints = requirement_service.requirement_endpoints(
        conn, project.id, doc.linked_endpoints
    )
    imported = doc.id in requirement_service.imported_ids(conn, project.id)
    related_docs = []
    for related_slug in doc.related_requirements:
        try:
            related_docs.append(
                requirement_service.get_requirement(Path(project.root_path), related_slug)
            )
        except QawError:
            continue
    impact_state = traceability_service.get_impact_state(Path(project.root_path), slug)
    impacts = traceability_service.list_impacts(Path(project.root_path), slug)
    return render_page(
        request,
        conn,
        "requirement_detail.html",
        current_project=project,
        requirement=doc,
        endpoints=endpoints,
        imported=imported,
        related_docs=related_docs,
        impact_state=impact_state,
        impacts=impacts,
        validation=validation,
    )


@router.get("/{slug}", response_class=HTMLResponse)
def requirement_detail_page(
    request: Request, slug: str, conn: DbConn
) -> HTMLResponse:
    project = _require_project(conn, request)
    doc = requirement_service.get_requirement(Path(project.root_path), slug)
    endpoints = requirement_service.requirement_endpoints(
        conn, project.id, doc.linked_endpoints
    )
    imported = doc.id in requirement_service.imported_ids(conn, project.id)
    related_docs = []
    for related_slug in doc.related_requirements:
        try:
            related_docs.append(
                requirement_service.get_requirement(Path(project.root_path), related_slug)
            )
        except QawError:
            continue
    impact_state = traceability_service.get_impact_state(Path(project.root_path), slug)
    impacts = traceability_service.list_impacts(Path(project.root_path), slug)
    return render_page(
        request,
        conn,
        "requirement_detail.html",
        current_project=project,
        requirement=doc,
        endpoints=endpoints,
        imported=imported,
        related_docs=related_docs,
        impact_state=impact_state,
        impacts=impacts,
        validation=None,
    )


@router.post("/{slug}/edit")
async def edit_requirement_route(
    request: Request, slug: str, conn: DbConn
) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    requirement_service.update_requirement(
        Path(project.root_path),
        slug,
        title=str(form.get("title") or ""),
        background=str(form.get("background") or ""),
        goal=str(form.get("goal") or ""),
        scope=str(form.get("scope") or ""),
        status=str(form.get("status") or "").strip() or None,
        rules=_parse_rules_form(form),
    )
    return RedirectResponse(f"/requirements/{slug}", status_code=303)


@router.post("/{slug}/status")
async def set_requirement_status_route(
    request: Request, slug: str, conn: DbConn
) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    requirement_service.set_requirement_status(
        Path(project.root_path), slug, str(form.get("status") or "").strip()
    )
    return RedirectResponse(f"/requirements/{slug}", status_code=303)


@router.post("/{slug}/rules")
async def add_requirement_rule_route(
    request: Request, slug: str, conn: DbConn
) -> RedirectResponse:
    project = _require_project(conn, request)
    form = await request.form()
    requirement_service.add_rule(
        Path(project.root_path), slug, _parse_single_rule_form(form)
    )
    return RedirectResponse(f"/requirements/{slug}", status_code=303)


@router.post("/{slug}/rules/{no}/delete")
def delete_requirement_rule_route(
    slug: str, no: str, conn: DbConn, request: Request
) -> RedirectResponse:
    project = _require_project(conn, request)
    requirement_service.delete_rule(Path(project.root_path), slug, no)
    return RedirectResponse(f"/requirements/{slug}", status_code=303)


@router.post("/{slug}/import")
async def import_single_requirement_route(
    request: Request, slug: str, conn: DbConn
) -> RedirectResponse:
    """详情页的“导入到数据库”按钮：导入是按项目整批幂等执行的。"""
    project = _require_project(conn, request)
    requirement_service.get_requirement(Path(project.root_path), slug)
    requirement_service.import_requirements(conn, project.id, Path(project.root_path))
    return RedirectResponse(f"/requirements/{slug}", status_code=303)
