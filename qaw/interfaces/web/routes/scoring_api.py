"""用例打分 API（只读 + 提交分数，前缀 /api/scoring）。

薄调用层：全部业务逻辑在 ``qaw/core/case_scoring_service.py``，路由只做
参数解析与项目定位；路由内不写 SQL、不跑子进程、不复制业务规则。

project_id 用查询参数传（如 ``?project_id=xxx``），与现有路由“先解析
项目、再调服务”的风格一致：给了 project_id 就按 id 取项目，没给就
按现有 cookie / 首个项目解析（``resolve_project``）。

接线（总协调人统一做，本模块不改 ``app.py``）：

.. code-block:: python

    from qaw.interfaces.web.routes import scoring_api

    application.include_router(scoring_api.router)

返回包一律 ``{"ok": True, "data": ...}``；业务异常由 app 的 QawError
处理器统一转为 ``{"ok": False, "error": ...}``。四个 GET 的数据与 MCP
工具共用 ``case_scoring_service.get_scoring_context`` 的同一份结构，
不另写序列化。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from qaw.core import VALIDATION_ERROR, QawError, case_scoring_service
from qaw.core.project_service import get_project
from qaw.interfaces.web.common import DbConn, resolve_project
from qaw.models import ProjectOut

router = APIRouter(prefix="/api/scoring", tags=["scoring"])

_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "skills"
    / "case_scoring"
    / "schema.json"
)


def _resolve(conn: sqlite3.Connection, request: Request, project_id: str = "") -> ProjectOut:
    """按查询参数 project_id 取项目；没传时按现有 cookie / 首个项目解析。"""
    if (project_id or "").strip():
        return get_project(conn, project_id.strip())
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


def _context(conn: sqlite3.Connection, request: Request, slug: str, project_id: str = "") -> dict:
    project = _resolve(conn, request, project_id)
    return case_scoring_service.get_scoring_context(conn, project.id, project.root_path, slug)


@router.get("/requirements/{slug}/doc")
def get_requirement_doc_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """需求文档（打分上下文里的 requirement 部分）。"""
    context = _context(conn, request, slug, project_id)
    return {"ok": True, "data": context["requirement"]}


@router.get("/requirements/{slug}/cases/generated")
def list_generated_cases_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """本次生成的用例列表（打分上下文里的 generated_cases 部分）。"""
    context = _context(conn, request, slug, project_id)
    return {"ok": True, "data": context["generated_cases"]}


@router.get("/requirements/{slug}/cases/existing")
def list_existing_cases_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """已有用例与覆盖关系（打分上下文里的 existing_cases + coverage 部分）。"""
    context = _context(conn, request, slug, project_id)
    return {
        "ok": True,
        "data": {
            "existing_cases": context["existing_cases"],
            "coverage": context["coverage"],
        },
    }


@router.get("/rubric")
def get_scoring_rubric_api() -> dict[str, Any]:
    """返回 rubric.yaml 的内容（含 version 字段，与服务层同一份口径）。"""
    return {"ok": True, "data": case_scoring_service.get_scoring_rubric()}


@router.get("/schema")
def get_scoring_schema_api() -> dict[str, Any]:
    """返回打分提交的 JSON Schema（qaw/skills/case_scoring/schema.json，含 version）。"""
    try:
        schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    except OSError as exc:
        raise QawError(VALIDATION_ERROR, f"打分 schema 文件读取失败: {_SCHEMA_PATH}（{exc}）") from exc
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"打分 schema 文件解析失败: {exc}") from exc
    if not isinstance(schema, dict):
        raise QawError(VALIDATION_ERROR, "打分 schema 必须是 JSON 对象")
    return {"ok": True, "data": schema}


@router.post("/requirements/{slug}/scores")
async def submit_case_scores_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """提交打分结果：校验后落盘到需求文件夹下的 scores/（json + md）。

    请求体可带 ``skill_version``（如 ``case_scoring@1.0.0`` 或 ``1.0.0``）：
    缺省按当前版本处理并记录在落盘记录里；明确传入不支持的版本时
    服务层返回中文错误，不静默按新版执行。
    """
    try:
        payload = await request.json()
    except ValueError as exc:
        raise QawError(VALIDATION_ERROR, "打分结果必须是 JSON 对象") from exc
    project = _resolve(conn, request, project_id)
    result = case_scoring_service.submit_case_scores(project.root_path, slug, payload)
    return {"ok": True, "data": result}


@router.get("/requirements/{slug}/scores")
def list_score_reports_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """历史打分记录（按时间戳倒序）。"""
    project = _resolve(conn, request, project_id)
    reports = case_scoring_service.list_score_reports(project.root_path, slug)
    return {"ok": True, "data": reports}
