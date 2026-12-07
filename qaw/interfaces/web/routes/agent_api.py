"""AI 编写与调整接口测试用例的 REST API（前缀 /api/agent）。

薄调用层：全部业务逻辑在 ``qaw/core/``，路由只做参数解析与项目定位；
路由内不写 SQL、不跑子进程、不复制业务规则。

定位：一期工作台自身不提供 AI 能力，本路由是给外部 agent 用的入口，
与 MCP 工具返回同一份数据结构（``{"ok": True, "data": ...}``）。
完整闭环见 ``qaw/skills/api_case_authoring/SKILL.md``：

    读需求文档（/api/scoring 的 doc 端点）→ 生成用例 → 提交草案 →
    确认 → 渲染过 4 道门禁 → 采纳落盘 → 执行 → 读失败归因 →
    调整用例（改 spec 重提交、重确认、重过门禁、重执行）→ 导出自动化测试工程。

红线（服务层强制执行，路由不再放宽）：
- 草案提交先过 spec 结构校验；落盘前必须渲染 + 4 道门禁全绿；
- 采纳一步必须由调用方在请求体里显式传 ``{"approved": true}``，
  缺省或 false 时直接 400，绝不默认自动落盘；
- 需求文档本身不对外部 agent 开放写入口（读见 /api/scoring 的 doc 端点；
  改需求是改测试 oracle，须由人来做，见 skill 的“停下来问人”一节）。
  本路由因此不提供创建/修改需求文档的端点。
- 用例删除不对外部 agent 开放：删用例是破坏性操作，人用 Git 做。

project_id 的传法与 /api/scoring 一致：GET 用查询参数，没传时按现有
cookie / 首个项目解析；POST 从 JSON 体里取 project_id。
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from qaw.core import (
    VALIDATION_ERROR,
    QawError,
    catalog_service,
    defect_service,
    draft_service,
    knowledge_service,
    requirement_case_service,
    requirement_service,
    runner_service,
    skill_versions,
    suite_service,
)
from qaw.core.project_service import get_project
from qaw.interfaces.web.common import DbConn, current_operator, resolve_project
from qaw.models import ProjectOut

router = APIRouter(prefix="/api/agent", tags=["agent"])

# 兼容别名：方案 §2.3 的 GET /api/knowledge，与 /api/agent/knowledge
# 同一只读 handler；skill 里的路径仍以 /api/agent/knowledge 为准，
# 别名只作兼容。app.py 与测试用的 _make_api_app 须同时 include 本路由。
knowledge_alias_router = APIRouter(prefix="/api", tags=["agent"])

_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "skills"
    / "api_case_authoring"
    / "schema.json"
)

# 套件与需求的关联只存 suites.requirement_slug 列（运行期补列，不改
# schema.sql 基线），创建/编辑/过滤/展示走 qaw/core/suite_service.py；
# 不再往 description 里写标记。读回时优先读列，description 首行
# “关联需求：<slug>” 只作旧数据兼容回退（本分支尚无旧数据，不迁移）。
_REQUIREMENT_MARKER_RE = re.compile(r"^关联需求：([a-z0-9][a-z0-9\-]*)\s*$", re.MULTILINE)


def _resolve(conn: sqlite3.Connection, request: Request, project_id: str = "") -> ProjectOut:
    """按查询参数 project_id 取项目；没传时按现有 cookie / 首个项目解析。"""
    if (project_id or "").strip():
        return get_project(conn, project_id.strip())
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    return project


async def _json_body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError as exc:
        raise QawError(VALIDATION_ERROR, "请求体必须是 JSON 对象") from exc
    if not isinstance(payload, dict):
        raise QawError(VALIDATION_ERROR, "请求体必须是 JSON 对象")
    return payload


def _ok(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def _requirement_slug_from_description(description: str) -> str:
    """旧数据兼容回退：从套件 description 首行解析关联的需求 slug。

    列式落列后新建套件不再写标记；仅当列为空且 description 带旧标记
    时返回该 slug，否则为空。"""
    match = _REQUIREMENT_MARKER_RE.search(description or "")
    return match.group(1) if match else ""


# ---------------------------------------------------------------------------
# Skill 版本与 Schema（任务开始时声明版本，服务端统一校验）
# ---------------------------------------------------------------------------


@router.get("/skill-versions")
def list_skill_versions_api() -> dict[str, Any]:
    """两份 skill 的版本总览：当前版本、支持版本、修订记录与适用平台版本。"""
    return _ok(skill_versions.list_skill_versions())


@router.get("/schema")
def get_authoring_schema_api() -> dict[str, Any]:
    """返回编写/调整 skill 的 JSON Schema（含 version）。"""
    try:
        schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    except OSError as exc:
        raise QawError(VALIDATION_ERROR, f"编写 skill schema 文件读取失败: {_SCHEMA_PATH}（{exc}）") from exc
    except json.JSONDecodeError as exc:
        raise QawError(VALIDATION_ERROR, f"编写 skill schema 文件解析失败: {exc}") from exc
    if not isinstance(schema, dict):
        raise QawError(VALIDATION_ERROR, "编写 skill schema 必须是 JSON 对象")
    return {"ok": True, "data": schema}


# ---------------------------------------------------------------------------
# 知识库（只读，供外部 agent 在生成/打分/调整前检索业务知识）
# ---------------------------------------------------------------------------


@router.get("/knowledge")
@knowledge_alias_router.get("/knowledge")
def query_knowledge_api(
    conn: DbConn,
    request: Request,
    project_id: str = "",
    q: str = "",
    topic: str = "",
) -> dict[str, Any]:
    """按关键词 / 主题检索知识库条目（只读；写回走 MCP save_knowledge）。

    skill 要求 agent 在生成用例、打分、调整用例前先调本接口（或 MCP
    ``query_knowledge``），把检索结果作为上下文；无相关条目时要在
    打分缺口里注明。知识库写入口对外部 agent 开放，但需求文档写入口
    永久不开放，两者不要混淆。
    """
    project = _resolve(conn, request, project_id)
    entries = knowledge_service.query_knowledge(
        conn, project.id, q=q.strip(), topic=topic.strip()
    )
    return _ok([entry.model_dump(mode="json") for entry in entries])


# ---------------------------------------------------------------------------
# 需求文档（读）
# ---------------------------------------------------------------------------


@router.get("/requirements/{slug}/doc")
def get_requirement_doc_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """读需求文档全文（与 /api/scoring 的 doc 端点同一份结构）。"""
    project = _resolve(conn, request, project_id)
    doc = requirement_service.get_requirement(project.root_path, slug)
    return _ok(doc.model_dump(mode="json"))


# ---------------------------------------------------------------------------
# 用例：读（已有）与生成
# ---------------------------------------------------------------------------


@router.get("/cases")
def search_cases_api(
    conn: DbConn,
    request: Request,
    project_id: str = "",
    q: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """按关键词检索已有用例（分页）。"""
    project = _resolve(conn, request, project_id)
    page = catalog_service.search_cases(conn, project.id, q=q, limit=limit, offset=offset)
    return _ok(page.model_dump(mode="json"))


@router.get("/cases/{case_id:path}")
def get_case_api(
    case_id: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """读一条已有用例的详情（含最近执行状态）。"""
    project = _resolve(conn, request, project_id)
    detail = catalog_service.get_case_detail(conn, project.id, case_id)
    return _ok(detail.model_dump(mode="json"))


@router.get("/requirements/{slug}/cases")
def list_generated_cases_api(
    slug: str, conn: DbConn, request: Request, project_id: str = ""
) -> dict[str, Any]:
    """列出按需求文档生成的用例（确定性生成，每次同一批）。"""
    project = _resolve(conn, request, project_id)
    cases = requirement_case_service.generate_cases(
        project.root_path, slug, conn=conn, project_id=project.id
    )
    return _ok([case.model_dump(mode="json") for case in cases])


@router.post("/requirements/{slug}/cases/generate")
async def generate_cases_api(
    slug: str, conn: DbConn, request: Request
) -> dict[str, Any]:
    """按需求文档生成用例（POST 版，与 GET 列表同一份结果，便于 agent 显式触发）。

    任务开始时 agent 在请求体里声明所用 skill 版本（``skill_version``，
    如 ``api_case_authoring@1.0.0`` 或 ``1.0.0``）：缺省按当前版本处理，
    响应里返回本次任务绑定的版本；明确传入不支持的版本时直接返回
    中文错误，不静默按新版执行。
    """
    payload = await _json_body(request)
    project_id = str(payload.get("project_id") or "").strip()
    project = _resolve(conn, request, project_id)
    resolved = skill_versions.resolve_skill_version(
        skill_versions.API_CASE_AUTHORING, payload.get("skill_version")
    )
    cases = requirement_case_service.generate_cases(
        project.root_path, slug, conn=conn, project_id=project.id
    )
    return {
        "ok": True,
        "data": [case.model_dump(mode="json") for case in cases],
        "skill_version": resolved,
    }


# ---------------------------------------------------------------------------
# 草案：提交 / 读取 / 确认 / 渲染过门禁 / 采纳
# ---------------------------------------------------------------------------


@router.post("/drafts")
async def submit_draft_api(conn: DbConn, request: Request) -> dict[str, Any]:
    """提交草案：先过 spec 结构校验，状态为 editing；不写仓库。"""
    payload = await _json_body(request)
    project_id = str(payload.get("project_id") or "").strip()
    if not project_id:
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
    draft_type = str(payload.get("draft_type") or "").strip()
    spec = payload.get("spec")
    if not isinstance(spec, dict):
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 spec（JSON 对象）")
    draft = draft_service.submit_draft(
        conn,
        project_id,
        draft_type=draft_type,
        spec=spec,
        created_by=str(payload.get("created_by") or "agent"),
    )
    return _ok(draft.model_dump(mode="json"))


@router.get("/drafts/{draft_id}")
def get_draft_api(draft_id: str, conn: DbConn) -> dict[str, Any]:
    """读草案：状态、spec、渲染结果、Diff 与门禁报告。"""
    draft = draft_service.get_draft(conn, draft_id)
    return _ok(draft.model_dump(mode="json"))


@router.post("/drafts/{draft_id}/confirm")
async def confirm_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
    """确认草案（editing / gate_failed → confirmed），可带 spec_patch 微调。"""
    payload = await _json_body(request)
    spec_patch = payload.get("spec_patch")
    if spec_patch is not None and not isinstance(spec_patch, dict):
        raise QawError(VALIDATION_ERROR, "spec_patch 必须是 JSON 对象")
    draft = draft_service.confirm_draft(
        conn, draft_id, spec_patch=spec_patch, operator=current_operator(request)
    )
    return _ok(draft.model_dump(mode="json"))


@router.post("/drafts/{draft_id}/render")
async def render_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
    """渲染并过 4 道门禁（只预览，不写仓库；run_smoke 可单条试跑）。"""
    payload = await _json_body(request)
    draft = draft_service.render_and_check_draft(
        conn,
        draft_id,
        run_smoke=bool(payload.get("run_smoke") or False),
        env=str(payload.get("env") or ""),
    )
    return _ok(draft.model_dump(mode="json"))


@router.post("/drafts/{draft_id}/apply")
async def apply_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
    """采纳落盘：门禁全绿 + 请求体显式 {"approved": true} 时才写仓库。

    approved 缺省或为 false 时直接 400，绝不默认自动落盘。
    """
    payload = await _json_body(request)
    if payload.get("approved") is not True:
        raise QawError(
            VALIDATION_ERROR,
            "采纳落盘须在请求体里显式传 {\"approved\": true}，缺省或 false 时拒绝写入仓库",
            {"draft_id": draft_id},
        )
    result = draft_service.apply_draft(
        conn, draft_id, operator=current_operator(request), approved=True
    )
    return _ok(result.model_dump(mode="json"))


# ---------------------------------------------------------------------------
# 执行与失败归因
# ---------------------------------------------------------------------------


@router.post("/runs")
async def enqueue_run_api(conn: DbConn, request: Request) -> dict[str, Any]:
    """入队执行 pytest（只入队，由 worker 异步执行；用 GET /runs/{id} 轮询结果）。"""
    payload = await _json_body(request)
    project_id = str(payload.get("project_id") or "").strip()
    if not project_id:
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
    env = str(payload.get("env") or "").strip()
    targets = payload.get("targets") or []
    if not isinstance(targets, list) or not all(isinstance(item, str) for item in targets):
        raise QawError(VALIDATION_ERROR, "targets 必须是字符串列表（用例 nodeid 或目录）")
    run = runner_service.enqueue_pytest_run(
        conn,
        project_id,
        env=env,
        targets=[str(item) for item in targets],
        markers=str(payload.get("markers") or ""),
        operator=current_operator(request),
    )
    return _ok(run.model_dump(mode="json"))


@router.get("/runs/{run_id}")
def get_run_api(run_id: str, conn: DbConn) -> dict[str, Any]:
    """读一次执行的摘要、逐条用例结果与脱敏 HTTP 轨迹。"""
    run = runner_service.get_run(conn, run_id)
    return _ok(run.model_dump(mode="json"))


@router.post("/defects/from-run")
async def defect_from_run_api(conn: DbConn, request: Request) -> dict[str, Any]:
    """读失败归因：基于失败的 run_id 与 nodeid 组装带证据的缺陷草稿与回归建议。

    返回含归因分类（env_block / bug）、失败断言、脱敏 HTTP 轨迹与回归用例清单，
    agent 据此调整用例 spec，再走提交 → 门禁 → 执行的回路。
    """
    payload = await _json_body(request)
    project_id = str(payload.get("project_id") or "").strip()
    if not project_id:
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
    run_id = str(payload.get("run_id") or "").strip()
    nodeid = str(payload.get("nodeid") or "").strip()
    if not run_id or not nodeid:
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 run_id 与 nodeid")
    defect = defect_service.create_defect_from_run(
        conn,
        project_id,
        run_id=run_id,
        nodeid=nodeid,
        title=str(payload.get("title") or ""),
        operator=current_operator(request),
    )
    return _ok(defect.model_dump(mode="json"))


# ---------------------------------------------------------------------------
# 套件即场景：agent 创建套件并关联需求、列出套件
# ---------------------------------------------------------------------------


@router.get("/suites")
def list_suites_api(
    conn: DbConn, request: Request, project_id: str = "", requirement_slug: str = ""
) -> dict[str, Any]:
    """列出项目下的套件（每项附带 requirement_slug，优先读列；

    列为空时回退到 description 首行的旧标记。传 requirement_slug 时
    只返回归属该需求的套件。"""
    project = _resolve(conn, request, project_id)
    suites = suite_service.list_suites(
        conn, project.id, requirement_slug=requirement_slug.strip() or None
    )
    return _ok(
        [
            {
                **suite.model_dump(mode="json"),
                "requirement_slug": (
                    suite.requirement_slug
                    or _requirement_slug_from_description(suite.description)
                ),
            }
            for suite in suites
        ]
    )


@router.post("/suites")
async def create_suite_api(conn: DbConn, request: Request) -> dict[str, Any]:
    """创建套件并关联需求（一个套件 = 一个业务场景）。

    请求体：``{project_id, name, environment, steps, description?,
    requirement_slug?, skill_version?}``；``steps`` 每步为
    ``{"kind": "pytest", "target": "<nodeid 或目录>", "name": "..."}``
    或 ``{"kind": "recipe", "recipe_id": "...", "params": {...}}``。
    ``requirement_slug`` 给出时先校验需求文档存在，再以列式落到
    suites.requirement_slug（不写 description 标记）；不存在的需求直接
    拒绝。执行走 MCP ``run_suite`` 或 Web ``POST /suites/{id}/run``，
    执行结果按套件汇总，失败定位到套件内具体步骤。
    """
    payload = await _json_body(request)
    project_id = str(payload.get("project_id") or "").strip()
    if not project_id:
        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
    project = _resolve(conn, request, project_id)
    resolved = skill_versions.resolve_skill_version(
        skill_versions.API_CASE_AUTHORING, payload.get("skill_version")
    )
    requirement_slug = str(payload.get("requirement_slug") or "").strip()
    if requirement_slug:
        requirement_service.get_requirement(project.root_path, requirement_slug)
    steps = payload.get("steps")
    suite = suite_service.create_suite(
        conn,
        project.id,
        name=str(payload.get("name") or ""),
        description=str(payload.get("description") or ""),
        environment=str(payload.get("environment") or "").strip(),
        steps=steps,
        created_by=str(payload.get("created_by") or "agent"),
        requirement_slug=requirement_slug,
    )
    return {
        "ok": True,
        "data": {
            **suite.model_dump(mode="json"),
            "requirement_slug": suite.requirement_slug,
        },
        "skill_version": resolved,
    }
