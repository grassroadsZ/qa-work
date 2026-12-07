"""Spec-First 无代码生成草案状态机、模板渲染、质量门禁与 Diff 采纳落盘。

Phase 2A（DESIGN §7.1/§7.2、§10 2.2/2.3，另含并入 2A 的 2.4 脚手架）实现范围：

- 草案类型 ``pytest_case`` / ``refactor_case`` 按 §7.1 的 ``CaseDraftSpec``
  做 Pydantic 校验，错误信息为中文；
- ``recipe`` / ``service_method`` / ``api_endpoint`` 用本模块内的轻量 Spec
  模型校验，复用 ``qaw/templates_code/`` 下同名 Jinja2 模板；
- 状态机：editing -> confirmed -> rendered -> gate_failed / gate_passed
  -> applied；``gate_failed`` 可带修正后 Spec 重新确认；
- 4 道门禁按 §7.2 顺序执行（ruff -> ast_guard -> pytest_collect ->
  smoke_run，可选），门禁报告严格按 §11.4 的 ``gate_report`` 结构；
- 采纳写入仅在 ``gate_passed`` 且 ``approved=True`` 时发生，写入前页面
  / CLI 均可先看到 Unified Diff；不提供免审覆写入口。
- 已批准修订冻结（通用工作台 §4.3-3.4）：已采纳（applied）的用例视为
  已冻结修订；``pytest_case`` 草案的目标（目标文件 + 函数名）若已被
  采纳过，提交/确认/采纳时一律以中文 VALIDATION_ERROR 拒绝原地修改，
  调整必须走 ``refactor_case`` 新草案生成新版本；``refactor_case``
  本身不受冻结限制（它是新版本路径）。

本模块是 Service First 的唯一业务入口：Web / CLI / MCP 均为薄调用层，
不直接跑子进程、不写 SQL、不复制业务规则。子进程只在本模块内以 argv
列表（``shell=False``）执行，且一律在 SQLite 事务之外完成。
"""

from __future__ import annotations

import ast
import difflib
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel, Field, ValidationError

from qaw.adapters.generic_pytest import GenericPytestAdapter, _resolve_project_python
from qaw.core.errors import ADAPTER_ERROR, GATE_FAILED, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.proc_env import sanitized_child_env
from qaw.core.project_service import get_project
from qaw.core.redact import redact_text
from qaw.models import (
    ApplyResult,
    CaseDraftSpec,
    DraftOut,
    GateCheckItem,
    GateErrorItem,
    GateReport,
    ProjectOut,
    RecipeParamSpec,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates_code"
_DRAFT_TYPES = ("pytest_case", "recipe", "service_method", "refactor_case")
_TEMPLATE_BY_TYPE = {
    "pytest_case": "pytest_case.py.j2",
    "refactor_case": "pytest_case.py.j2",
    "recipe": "recipe_script.py.j2",
    "service_method": "service_method.py.j2",
    # api_endpoint 模板可由同一渲染器渲染；submit_draft 不开放该类型，
    # 因 models/draft.py 的 DraftType 契约中没有 api_endpoint（见模块文档）。
    "api_endpoint": "api_endpoint.py.j2",
}
# api_endpoint 不在 DraftType 字面量中：models/draft.py 的 DraftType 只含
# pytest_case | recipe | service_method | refactor_case；本模块按该契约
# 校验 draft_type，api_endpoint 模板供 service_method 式扩展时复用，
# 2A 不通过 submit_draft 创建 api_endpoint 类型草案。
_GATE_NAMES = ("ruff", "ast_guard", "pytest_collect", "smoke_run")
_DOTTED_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_MARKER_RE = re.compile(r"^[a-z0-9_]+$")
# 2A 允许的第三方导入：模板自身只用 pytest；api_endpoint 模板用 fastapi。
_EXTRA_ALLOWED_IMPORTS = {"fastapi"}

_FIELD_LABELS = {
    "target_file": "目标文件",
    "function_name": "函数名",
    "title": "标题",
    "expected": "预期结果",
    "notes": "备注",
    "markers": "marker 列表",
    "fixtures": "fixture 列表",
    "setup_calls": "前置调用",
    "action_call": "操作调用",
    "assertions": "断言列表",
    "capability": "能力方法",
    "args": "调用参数",
    "assign_to": "结果变量",
    "expect_mode": "期望模式",
    "expr": "断言表达式",
    "message": "断言提示",
    "name": "名称",
    "description": "描述",
    "category": "分类",
    "params": "参数列表",
    "class_name": "类名",
    "return_type": "返回类型",
    "method": "请求方法",
    "path": "接口路径",
    "status_code": "状态码",
    "label": "参数标签",
    "type": "参数类型",
    "default": "默认值",
}

_ERROR_TYPE_MESSAGES = {
    "missing": "缺少必填字段",
    "string_too_short": "内容过短",
    "string_too_long": "内容过长",
    "string_pattern_mismatch": "格式不正确",
    "string_type": "应为字符串",
    "list_too_short": "至少需要 1 项",
    "list_too_long": "项数过多",
    "literal_error": "取值不在允许范围内",
    "int_type": "应为整数",
    "float_type": "应为数字",
    "bool_type": "应为布尔值",
    "dict_type": "应为对象",
    "list_type": "应为列表",
    "value_error": "取值无效",
    "greater_than_equal": "数值过小",
    "less_than_equal": "数值过大",
}


class MethodParam(BaseModel):
    """service_method 草案的单个参数。"""

    name: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
    annotation: str = ""
    default: Any = None


class RecipeDraftSpec(BaseModel):
    """Recipe 脚本草案：目标脚本文件 + 名称 + 命令行参数。"""

    target_file: str = Field(..., min_length=1)
    function_name: str = Field(default="run_recipe", pattern=r"^[a-z_][a-z0-9_]*$")
    name: str = Field(..., min_length=2)
    description: str = ""
    category: Literal["seed", "cleanup", "probe", "flow"] = "seed"
    params: list[RecipeParamSpec] = Field(default_factory=list)


class ServiceMethodDraftSpec(BaseModel):
    """Service 方法草案：目标文件 + 类名（可空）+ 方法签名。"""

    target_file: str = Field(..., min_length=1)
    class_name: str = ""
    function_name: str = Field(..., pattern=r"^[a-z][a-z0-9_]*$")
    title: str = Field(..., min_length=2)
    description: str = ""
    params: list[MethodParam] = Field(default_factory=list)
    return_type: str = "dict"


class ApiEndpointDraftSpec(BaseModel):
    """API 端点草案：目标文件 + 方法 + 路径 + 处理函数名。"""

    target_file: str = Field(..., min_length=1)
    function_name: str = Field(..., pattern=r"^[a-z][a-z0-9_]*$")
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    path: str = Field(..., pattern=r"^/[^\s]*$")
    title: str = Field(..., min_length=2)
    description: str = ""
    status_code: int = Field(default=200, ge=100, le=599)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _validation_message(exc: ValidationError) -> str:
    parts: list[str] = []
    for item in exc.errors(include_url=False):
        loc = ".".join(str(value) for value in item.get("loc", ()))
        label = _FIELD_LABELS.get(loc.rsplit(".", 1)[-1], loc) if loc else ""
        kind = str(item.get("type", ""))
        hint = _ERROR_TYPE_MESSAGES.get(kind, str(item.get("msg", "值无效")))
        if kind == "string_pattern_mismatch" and "function_name" in loc:
            hint = "格式不正确（用例函数名必须以 test_ 开头，仅含小写字母、数字和下划线）"
        if kind == "string_pattern_mismatch" and loc.endswith("path"):
            hint = "格式不正确（接口路径必须以 / 开头且不含空格）"
        parts.append(f"{label}: {hint}" if label else hint)
    return "；".join(parts) if parts else "草案内容无效"


def _check_target_file(target_file: str) -> str:
    value = (target_file or "").strip()
    if not value or value.startswith("/") or ".." in Path(value).parts:
        raise QawError(VALIDATION_ERROR, f"目标文件路径无效: {target_file or ''}，须为项目内的相对路径")
    if not value.endswith(".py"):
        raise QawError(VALIDATION_ERROR, f"目标文件必须是 Python 文件: {value}")
    return value


def _check_case_spec(spec: CaseDraftSpec) -> None:
    _check_target_file(spec.target_file)
    for marker in spec.markers:
        if not _MARKER_RE.match(marker):
            raise QawError(
                VALIDATION_ERROR,
                f"marker 格式不正确: {marker}，仅允许小写字母、数字和下划线",
                {"marker": marker},
            )
    for fixture in spec.fixtures:
        if not _IDENTIFIER_RE.match(fixture):
            raise QawError(
                VALIDATION_ERROR,
                f"fixture 名称格式不正确: {fixture}",
                {"fixture": fixture},
            )
    for call in [*spec.setup_calls, spec.action_call]:
        if not _DOTTED_NAME_RE.match(call.capability):
            raise QawError(
                VALIDATION_ERROR,
                f"能力方法格式不正确: {call.capability}，应为点分式方法名，如 services.order_service.OrderService.create_order",
                {"capability": call.capability},
            )
        if not _IDENTIFIER_RE.match(call.assign_to):
            raise QawError(
                VALIDATION_ERROR,
                f"结果变量名格式不正确: {call.assign_to}",
                {"assign_to": call.assign_to},
            )
        for arg_key in call.args:
            if not _IDENTIFIER_RE.match(arg_key):
                raise QawError(
                    VALIDATION_ERROR,
                    f"调用参数名格式不正确: {arg_key}，仅允许字母、数字和下划线，且不能以数字开头",
                    {"arg": arg_key},
                )
    for assertion in spec.assertions:
        expr = (assertion.expr or "").strip()
        if not expr:
            raise QawError(VALIDATION_ERROR, "断言表达式不能为空", {"expr": assertion.expr})
        try:
            ast.parse(expr, mode="eval")
        except SyntaxError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"断言表达式不是合法 Python 表达式: {expr}（{exc.msg}），请修正后再提交",
                {"expr": expr},
            ) from exc


def _validate_spec(draft_type: str, spec: dict[str, Any]) -> BaseModel:
    """按草案类型做 Pydantic 校验，失败时抛中文 VALIDATION_ERROR。"""
    if draft_type not in _DRAFT_TYPES:
        raise QawError(
            VALIDATION_ERROR,
            f"草案类型无效: {draft_type}，合法值: pytest_case / recipe / service_method / refactor_case",
            {"draft_type": draft_type},
        )
    if not isinstance(spec, dict):
        raise QawError(VALIDATION_ERROR, "草案内容必须是 JSON 对象")
    model: type[BaseModel]
    if draft_type in {"pytest_case", "refactor_case"}:
        model = CaseDraftSpec
    elif draft_type == "recipe":
        model = RecipeDraftSpec
    elif draft_type == "service_method":
        model = ServiceMethodDraftSpec
    else:  # pragma: no cover - draft_type 已在上方收窄
        model = CaseDraftSpec
    try:
        validated = model.model_validate(spec)
    except ValidationError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"草案校验失败: {_validation_message(exc)}",
            {"errors": [str(error) for error in exc.errors(include_url=False)]},
        ) from exc
    if isinstance(validated, CaseDraftSpec):
        _check_case_spec(validated)
    elif isinstance(validated, RecipeDraftSpec):
        _check_target_file(validated.target_file)
        for param in validated.params:
            if not _IDENTIFIER_RE.match(param.name):
                raise QawError(
                    VALIDATION_ERROR,
                    f"参数名格式不正确: {param.name}",
                    {"param": param.name},
                )
    elif isinstance(validated, ServiceMethodDraftSpec):
        _check_target_file(validated.target_file)
        if validated.class_name and not _IDENTIFIER_RE.match(validated.class_name):
            raise QawError(
                VALIDATION_ERROR,
                f"类名格式不正确: {validated.class_name}",
                {"class_name": validated.class_name},
            )
    return validated


def _applied_case_targets(conn: sqlite3.Connection, project_id: str) -> set[tuple[str, str]]:
    """已采纳用例的目标集合：(目标文件, 函数名)。

    事实来源是 drafts 表中状态为 applied 的用例草案（pytest_case /
    refactor_case 均计入：refactor 采纳后该用例同样进入冻结态）。
    未采纳的草案（editing / gate_failed 等）不冻结，同一用例可反复
    提交草案直到其中一条被采纳。
    """
    targets: set[tuple[str, str]] = set()
    rows = conn.execute(
        """
        SELECT spec_json FROM drafts
        WHERE project_id = ? AND status = 'applied'
          AND draft_type IN ('pytest_case', 'refactor_case')
        """,
        (project_id,),
    ).fetchall()
    for row in rows:
        try:
            spec = json.loads(row["spec_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if not isinstance(spec, dict):
            continue
        target_file = str(spec.get("target_file") or "").strip()
        function_name = str(spec.get("function_name") or "").strip()
        if target_file and function_name:
            targets.add((target_file, function_name))
    return targets


def _check_revision_frozen(
    conn: sqlite3.Connection,
    project_id: str,
    draft_type: str,
    target_file: str,
    function_name: str,
) -> None:
    """已批准修订冻结校验：已采纳用例不得用 pytest_case 原地修改。

    仅拦截 ``pytest_case``；``refactor_case`` 是约定的新版本路径，
    不受冻结限制。recipe / service_method 不是用例，不参与冻结。
    """
    if draft_type != "pytest_case":
        return
    target = (str(target_file or "").strip(), str(function_name or "").strip())
    if not target[0] or not target[1]:
        return
    if target in _applied_case_targets(conn, project_id):
        raise QawError(
            VALIDATION_ERROR,
            f"用例 {target[0]}::{target[1]} 已采纳并冻结修订：已落盘用例不得原地修改，"
            "请走 refactor_case 新草案生成新版本",
            {"target_file": target[0], "function_name": target[1]},
        )


def _draft_from_row(row: sqlite3.Row) -> DraftOut:
    try:
        gate_report = GateReport.model_validate(json.loads(row["gate_report"] or "{}"))
    except (json.JSONDecodeError, ValidationError):
        gate_report = GateReport()
    try:
        spec = json.loads(row["spec_json"] or "{}")
    except json.JSONDecodeError:
        spec = {}
    try:
        rendered_files = json.loads(row["rendered_files"] or "{}")
    except json.JSONDecodeError:
        rendered_files = {}
    return DraftOut(
        id=row["id"],
        project_id=row["project_id"],
        draft_type=row["draft_type"],  # type: ignore[arg-type]
        status=row["status"],  # type: ignore[arg-type]
        spec=spec if isinstance(spec, dict) else {},
        rendered_files=rendered_files if isinstance(rendered_files, dict) else {},
        diff_text=row["diff_text"] or "",
        gate_report=gate_report,
        created_by=row["created_by"] or "local",
        updated_at=row["updated_at"],
    )


def _load_draft(conn: sqlite3.Connection, draft_id: str) -> DraftOut:
    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"草案不存在: {draft_id}", {"draft_id": draft_id})
    return _draft_from_row(row)


def get_draft(conn: sqlite3.Connection, draft_id: str) -> DraftOut:
    """按 ID 读取草案，不存在时抛 NOT_FOUND。"""
    return _load_draft(conn, draft_id)


def list_drafts(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    status: str = "",
) -> list[DraftOut]:
    """列出指定项目的草案（最新更新在前），供 /drafts 页面与 CLI 使用。"""
    if status.strip():
        rows = conn.execute(
            "SELECT * FROM drafts WHERE project_id = ? AND status = ? ORDER BY updated_at DESC, id",
            (project_id, status.strip()),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM drafts WHERE project_id = ? ORDER BY updated_at DESC, id",
            (project_id,),
        ).fetchall()
    return [_draft_from_row(row) for row in rows]


def submit_draft(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    draft_type: str,
    spec: dict[str, Any],
    created_by: str = "local",
) -> DraftOut:
    """校验结构化草案 Schema 并创建 editing 状态记录。"""
    get_project(conn, project_id)
    validated = _validate_spec(draft_type, spec)
    if isinstance(validated, CaseDraftSpec):
        _check_revision_frozen(conn, project_id, draft_type, validated.target_file, validated.function_name)
    draft_id = f"draft-{uuid.uuid4().hex[:12]}"
    now = _now()
    with conn:
        conn.execute(
            """
            INSERT INTO drafts (
                id, project_id, draft_type, status, spec_json, rendered_files,
                diff_text, gate_report, created_by, updated_at
            ) VALUES (?, ?, ?, 'editing', ?, '{}', '', '{}', ?, ?)
            """,
            (
                draft_id,
                project_id,
                draft_type,
                json.dumps(validated.model_dump(mode="json"), ensure_ascii=False),
                created_by,
                now,
            ),
        )
    return _load_draft(conn, draft_id)


def confirm_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    spec_patch: dict[str, Any] | None = None,
    operator: str = "local",
) -> DraftOut:
    """人工确认/微调中文草案，将状态推进至 confirmed。

    仅允许 editing 与 gate_failed 状态确认：gate_failed 表示门禁报错已回退
    给 AI/人工修正，带修正后的 spec_patch 重新确认；其余状态一律拒绝，
    避免跳过渲染与门禁直接采纳。
    """
    draft = _load_draft(conn, draft_id)
    if draft.status not in {"editing", "gate_failed"}:
        raise QawError(
            VALIDATION_ERROR,
            f"草案当前状态为 {draft.status}，无法确认；仅编辑中或门禁失败的草案可以确认",
            {"draft_id": draft_id, "status": draft.status},
        )
    spec = dict(draft.spec)
    if spec_patch:
        if not isinstance(spec_patch, dict):
            raise QawError(VALIDATION_ERROR, "草案修正内容必须是 JSON 对象")
        spec.update(spec_patch)
    validated = _validate_spec(draft.draft_type, spec)
    if isinstance(validated, CaseDraftSpec):
        _check_revision_frozen(conn, draft.project_id, draft.draft_type, validated.target_file, validated.function_name)
    with conn:
        conn.execute(
            "UPDATE drafts SET spec_json = ?, status = 'confirmed', updated_at = ? WHERE id = ?",
            (
                json.dumps(validated.model_dump(mode="json"), ensure_ascii=False),
                _now(),
                draft_id,
            ),
        )
    return _load_draft(conn, draft_id)


def _py_literal(value: Any) -> str:
    """确定性 Python 字面量渲染：dict 按 key 排序，字符串用 repr。"""
    if isinstance(value, dict):
        inner = ", ".join(f"{key!r}: {_py_literal(value[key])}" for key in sorted(value))
        return "{" + inner + "}"
    if isinstance(value, (list, tuple)):
        inner = ", ".join(_py_literal(item) for item in value)
        return "[" + inner + "]"
    return repr(value)


def _py_kwargs(args: dict[str, Any] | None) -> str:
    """把调用参数 dict 渲染为确定性的关键字参数串（按 key 排序）。"""
    if not args:
        return ""
    for key in args:
        if not _IDENTIFIER_RE.match(key):
            raise QawError(
                VALIDATION_ERROR,
                f"调用参数名格式不正确: {key}，仅允许字母、数字和下划线，且不能以数字开头",
                {"arg": key},
            )
    return ", ".join(f"{key}={_py_literal(args[key])}" for key in sorted(args))


def _template_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["pyliteral"] = _py_literal
    env.filters["pykwargs"] = _py_kwargs
    return env


_DOCSTRING_TEXT_KEYS = {"title", "name", "description", "expected", "notes", "label"}


def _sanitize_render_spec(value: Any, key: str | None = None) -> Any:
    """剥离进入 docstring 的中文文本中的三引号，防止闭合 docstring 注入代码。

    断言表达式（``expr``）与能力名等代码位不做改动：它们是生成代码本身，
    由 AST 门禁与 ruff 另行检查。
    """
    if isinstance(value, dict):
        return {item_key: _sanitize_render_spec(item_value, item_key) for item_key, item_value in value.items()}
    if isinstance(value, list):
        return [_sanitize_render_spec(item, key) for item in value]
    if isinstance(value, str) and key in _DOCSTRING_TEXT_KEYS:
        text = value.replace('"""', '"').replace("\r", "")
        if key in {"title", "name"}:
            # 单行标题/名称不允许换行，换行符改为空格，避免模板换行破坏结构。
            text = text.replace("\n", " ")
        if text.endswith("\\"):
            # 末尾恰好是反斜杠时，拼上模板里的 """ 会转义第一个引号而破坏
            # 三引号闭合：再补一个反斜杠，源码里 "\\" 即一个反斜杠，无警告。
            text += "\\"
        elif text.endswith('"'):
            # 末尾是引号时补一个空格隔离，避免与模板的 """ 粘连。
            text += " "
        return text
    return value


def _render_code(
    draft_type: str,
    spec: dict[str, Any],
    existing_content: str,
    first_party_roots: frozenset[str] = frozenset(),
) -> str:
    """用确定性 Jinja2 模板把 spec 渲染为完整文件内容。

    同一 spec 多次渲染结果完全相同：模板无时间、无随机数，dict 参数按
    key 排序渲染；目标文件已存在时，pytest_case 追加新用例到原文件末尾，
    其余类型渲染为完整新文件（Diff 中可见全量替换，采纳前需人工确认）。

    refactor_case 不走这里的追加分支：模板只会追加，重复定义同名函数
    会触发 ruff F811；重构的替换逻辑在 ``_render_refactored_file`` 里，
    先用本函数渲染新函数体，再用 AST 定位旧函数并整段替换。

    安全转义（落盘硬红线）：所有字符串/参数值统一经 repr() 序列化
    （``_py_literal`` / ``pyliteral`` 过滤器），模板禁止直接裸拼字符串；
    进入 docstring 的中文文本先剥离 ``\"\"\"``，防止闭合 docstring 注入代码。
    """
    template_name = _TEMPLATE_BY_TYPE[draft_type]
    template = _template_env().get_template(template_name)
    # 标题/名称统一以中文句号结尾（已带标点的不重复追加），保证渲染确定性。
    spec_for_render = _sanitize_render_spec(spec)
    for key in ("title", "name"):
        value = spec_for_render.get(key)
        if isinstance(value, str) and value and not value.endswith(("。", ".", "!", "?", "！", "？")):
            spec_for_render[key] = value + "。"
    rendered = template.render(spec=spec_for_render, existing_content=existing_content)
    if draft_type in {"pytest_case", "refactor_case"}:
        rendered = _ensure_pytest_import(rendered, first_party_roots)
    if not rendered.endswith("\n"):
        rendered += "\n"
    return rendered


def _top_level_function_span(content: str, function_name: str) -> tuple[int, int] | None:
    """顶层同名函数的起止行（0-based 半开区间），含装饰器行。

    找不到返回 None；内容无法解析时同样返回 None（调用方另行报中文错误）。
    只认模块顶层的 ``def`` / ``async def``，不认嵌套函数与方法。
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name != function_name:
            continue
        start = node.lineno
        for decorator in node.decorator_list:
            start = min(start, decorator.lineno)
        return start - 1, node.end_lineno or node.lineno
    return None


def _extract_function_block(rendered_new_file: str) -> str:
    """从“新文件”渲染结果里截取函数块：首个 marker/``def`` 行到文件末尾。"""
    lines = rendered_new_file.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(("@pytest.mark", "def ")):
            return "\n".join(lines[index:]).rstrip("\n")
    return ""


def _render_refactored_file(
    existing_content: str,
    spec: dict[str, Any],
    target_file: str,
    first_party_roots: frozenset[str] = frozenset(),
) -> str:
    """refactor_case 渲染：用新函数体替换目标文件中同名旧函数。

    AST 定位旧函数起止行（含装饰器）并整段替换，文件其余内容原样保留；
    找不到旧函数时报中文 VALIDATION_ERROR，绝不追加重复定义（重复定义
    会触发 ruff F811，调整回路永远过不了门禁）。
    """
    function_name = str(spec.get("function_name") or "")
    if not (existing_content or "").strip():
        raise QawError(
            VALIDATION_ERROR,
            f"目标文件不存在或为空: {target_file}，无法重构用例 {function_name}："
            "请先确认目标文件与函数名是否与原用例一致",
            {"target_file": target_file, "function_name": function_name},
        )
    try:
        ast.parse(existing_content)
    except SyntaxError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"目标文件 {target_file} 无法解析（{exc.msg}），无法重构用例 {function_name}",
            {"target_file": target_file, "function_name": function_name},
        ) from exc
    span = _top_level_function_span(existing_content, function_name)
    if span is None:
        raise QawError(
            VALIDATION_ERROR,
            f"目标文件 {target_file} 中找不到用例函数 {function_name}，无法替换原函数体："
            "请检查函数名是否与原用例一致",
            {"target_file": target_file, "function_name": function_name},
        )
    rendered_new = _render_code("refactor_case", spec, "", first_party_roots)
    block = _extract_function_block(rendered_new)
    if not block:
        raise QawError(
            VALIDATION_ERROR,
            f"重构渲染失败：未能生成用例函数 {function_name} 的新函数体",
            {"target_file": target_file, "function_name": function_name},
        )
    lines = existing_content.splitlines()
    start, end = span
    merged = "\n".join([*lines[:start], *block.splitlines(), *lines[end:]])
    if not merged.endswith("\n"):
        merged += "\n"
    return _ensure_pytest_import(merged, first_party_roots)


def _ensure_pytest_import(content: str, first_party_roots: frozenset[str] = frozenset()) -> str:
    """追加渲染时补缺失的 ``import pytest``。

    新文件模板自带 ``import pytest``；但往已有用例文件追加时，若该文件
    本来就没导入 pytest，渲染出的 ``@pytest.mark`` 会让 ruff 报 F821。
    只有渲染结果确实用了 ``pytest.`` 且全文无 pytest 导入时才补一行，
    按 isort 的段顺序插放（``__future__`` → 标准库 → 第三方按字母序 →
    项目内模块），跳过开头的 docstring / 注释 / 空行，渲染确定。
    """
    if "pytest." not in content:
        return content
    for line in content.splitlines():
        stripped = line.strip()
        if stripped == "import pytest" or stripped.startswith("from pytest import"):
            return content
    lines = content.splitlines()
    idx = 0
    # 跳过 shebang / 编码注释 / 空行 / 普通注释 / 开头模块 docstring
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped == "" or stripped.startswith("#"):
            idx += 1
            continue
        if stripped.startswith(('"""', "'''")):
            quote = stripped[:3]
            if stripped.count(quote) >= 2 and len(stripped) > 3:
                idx += 1
                continue
            idx += 1
            while idx < len(lines) and quote not in lines[idx]:
                idx += 1
            idx += 1
            continue
        break
    insert_at = idx
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped == "" or stripped.startswith("#"):
            idx += 1
            continue
        root = _import_root(stripped)
        if root is None:
            break
        if root == "__future__" or root in sys.stdlib_module_names:
            insert_at = idx + 1
            idx += 1
            continue
        if root in first_party_roots or root > "pytest":
            break
        insert_at = idx + 1
        idx += 1
    # isort 要求不同段之间空一行：上一行是 __future__/标准库导入时前面补
    # 空行（同为第三方段时不用）；下一行是项目内导入或相对导入时后面补空行。
    if insert_at > 0:
        prev_root = _import_root(lines[insert_at - 1].strip())
        if prev_root == "__future__" or (prev_root and prev_root in sys.stdlib_module_names):
            lines.insert(insert_at, "")
            insert_at += 1
    lines.insert(insert_at, "import pytest")
    if insert_at + 1 < len(lines):
        nxt = lines[insert_at + 1].strip()
        if nxt.startswith(("import ", "from ")):
            nxt_root = _import_root(nxt)
            if nxt_root is None or nxt_root in first_party_roots:
                lines.insert(insert_at + 1, "")
    return "\n".join(lines) + "\n"


def _import_root(stripped_line: str) -> str | None:
    """取一行 import 语句的顶层模块名；不是 import 行（或相对导入）返回 None。"""
    if stripped_line.startswith("from __future__ import"):
        return "__future__"
    if stripped_line.startswith("import "):
        names = stripped_line[len("import "):].split(",")[0].strip()
        return names.split(".")[0] or None
    if stripped_line.startswith("from "):
        rest = stripped_line[len("from "):].strip()
        if rest.startswith("."):
            return None
        return rest.split(".")[0].split()[0] or None
    return None


def _safe_target_path(root: Path, target_file: str) -> Path:
    relative = Path(_check_target_file(target_file))
    resolved_root = root.resolve()
    target = (resolved_root / relative).resolve()
    if resolved_root not in target.parents:
        raise QawError(VALIDATION_ERROR, f"目标文件路径越出项目根目录: {target_file}")
    return target


def _unified_diff(target_file: str, old: str, new: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{target_file}",
            tofile=f"b/{target_file}",
        )
    )


def _top_level_asserts(func: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.Assert]:
    """函数主流程中的 assert 节点。

    仅把 ``if`` / ``try`` / ``except`` 分支内的断言视为“分支内断言”：
    ``for`` / ``while`` / ``with`` 内的数据驱动断言仍属主流程，不误报。
    """
    found: list[ast.Assert] = []

    def visit(node: ast.AST) -> None:
        if isinstance(node, ast.Assert):
            found.append(node)
            return
        if isinstance(node, (ast.If, ast.Try, ast.ExceptHandler)):
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in func.body:
        visit(stmt)
    return found


def _branch_assertion_errors(content: str, file_path: str) -> list[GateErrorItem]:
    """断言跳过分支检查：断言全部在条件分支内，或断言前有条件提前返回。"""
    errors: list[GateErrorItem] = []
    try:
        tree = ast.parse(content, filename=file_path)
    except SyntaxError:
        return errors
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.name.startswith("test_"):
            continue
        asserts = [child for child in ast.walk(node) if isinstance(child, ast.Assert)]
        if not asserts:
            continue
        first_assert_line = min(item.lineno for item in asserts)
        early_return = any(
            isinstance(stmt, ast.If)
            and stmt.lineno < first_assert_line
            and any(isinstance(child, ast.Return) for child in ast.walk(stmt))
            for stmt in node.body
        )
        if _top_level_asserts(node) and not early_return:
            continue
        if early_return:
            errors.append(
                GateErrorItem(
                    line=node.lineno,
                    rule="assertion_skipped_in_branch",
                    message=f"用例 {node.name} 在断言前存在条件分支提前返回，可能跳过断言",
                )
            )
        else:
            errors.append(
                GateErrorItem(
                    line=node.lineno,
                    rule="assertion_skipped_in_branch",
                    message=f"用例 {node.name} 的断言仅在条件分支内执行，正常路径可能跳过断言，请把核心断言移到函数主流程",
                )
            )
    return errors


def _project_module_roots(root: Path) -> set[str]:
    roots: set[str] = set()
    try:
        for child in root.iterdir():
            if child.name.startswith("."):
                continue
            if child.suffix == ".py":
                roots.add(child.stem)
            elif child.is_dir():
                # 顶层目录都算项目内模块：ruff/isort 按 src 判定 first-party，
                # 无 __init__.py 的命名空间包（如 services/）同样是项目内模块；
                # 只认带 __init__.py 的包时，补 import pytest 会漏掉分段空行而报 I001。
                roots.add(child.name)
    except OSError:
        pass
    return roots


def _import_roots(content: str) -> set[str]:
    """提取一段 Python 源码的顶层导入模块名集合（解析失败返回空集）。"""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return set()
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                continue
            roots.add(node.module.split(".")[0])
    return roots


def _unregistered_import_errors(
    content: str,
    file_path: str,
    allowed_roots: set[str],
    existing_roots: set[str] | frozenset[str] = frozenset(),
) -> list[GateErrorItem]:
    """未登记导入检查：导入的顶层模块须为标准库、pytest、项目内模块或
    已登记在能力目录中的模块，否则视为非法导入。

    只检查相对目标文件已存在内容新增的导入：目标文件里本来就有的导入
    （如用例文件早就 ``import httpx``）是仓库已有的代码，不应由本次
    草案的门禁重复拦截；否则往任何引用了第三方库的既有用例文件里追加
    用例都会被门禁挡住。
    """
    errors: list[GateErrorItem] = []
    try:
        tree = ast.parse(content, filename=file_path)
    except SyntaxError:
        return errors
    stdlib_roots = set(sys.stdlib_module_names) | {"pytest"} | _EXTRA_ALLOWED_IMPORTS
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            if not node.module:
                continue
            names = [node.module.split(".")[0]]
        else:
            continue
        for name in names:
            if name in stdlib_roots or name in allowed_roots or name in existing_roots:
                continue
            errors.append(
                GateErrorItem(
                    line=node.lineno,
                    rule="unregistered_import",
                    message=f"导入 {name} 未登记在能力目录中，请先通过 list_capabilities 确认已登记的能力或改用标准库/pytest",
                )
            )
    return errors


_FORBIDDEN_CALLS = {"eval", "exec", "__import__"}


def _dangerous_call_errors(content: str, file_path: str) -> list[GateErrorItem]:
    """拦截 eval / exec / __import__：草案代码不得动态执行任意代码。"""
    errors: list[GateErrorItem] = []
    try:
        tree = ast.parse(content, filename=file_path)
    except SyntaxError:
        return errors
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name: str | None = None
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr
        if name in _FORBIDDEN_CALLS:
            errors.append(
                GateErrorItem(
                    line=node.lineno,
                    rule="forbid_eval_exec_import",
                    message=f"禁止在用例中调用 {name}，请改用已登记的能力方法或标准断言",
                )
            )
    return errors


def _extra_ast_guard(
    conn: sqlite3.Connection,
    project: ProjectOut,
    rendered_files: dict[str, str],
) -> list[GateErrorItem]:
    root = Path(project.root_path).expanduser().resolve()
    capability_roots: set[str] = set()
    rows = conn.execute(
        "SELECT module_name FROM capabilities WHERE project_id = ?",
        (project.id,),
    ).fetchall()
    for row in rows:
        module_name = str(row["module_name"] or "")
        if module_name:
            capability_roots.add(module_name.split(".")[0])
    allowed = capability_roots | _project_module_roots(root)
    errors: list[GateErrorItem] = []
    for file_path, content in sorted(rendered_files.items()):
        errors.extend(_branch_assertion_errors(content, file_path))
        existing_roots: set[str] = set()
        existing_path = root / file_path
        if existing_path.is_file():
            try:
                existing_roots = _import_roots(existing_path.read_text(encoding="utf-8"))
            except OSError:
                existing_roots = set()
        errors.extend(_unregistered_import_errors(content, file_path, allowed, existing_roots))
        errors.extend(_dangerous_call_errors(content, file_path))
    return errors


def _pick_adapter(config: Any) -> GenericPytestAdapter:
    if config.adapter == "testframework":
        from qaw.adapters.plugins.testframework import TestFrameworkAdapter

        return TestFrameworkAdapter()  # type: ignore[return-value]
    if config.adapter == "builtin_scaffold":
        from qaw.adapters.builtin_scaffold import BuiltinScaffoldAdapter

        return BuiltinScaffoldAdapter()
    return GenericPytestAdapter()


def _run_smoke_gate(
    root: Path,
    rendered_files: dict[str, str],
    target_file: str,
    python_bin: str,
    function_name: str = "",
) -> GateCheckItem:
    """可选单条真实试跑门禁：在临时沙箱中实际执行渲染出的用例文件。

    只跑本次草案新增的那一条用例（``target_file::function_name``），
    不跑整个目标文件：否则文件里其他无关用例失败时，本次草案的试跑
    也会被连带判失败。
    
    必须用被测项目配置的 Python 解释器（``config.python_bin``，如
    TestFramework 的独立 .venv），不得用工作台自身的 ``sys.executable``：
    否则挂载有独立依赖（如 loguru、pymysql）的项目时会直接 ModuleNotFoundError。
    """
    gate = GateCheckItem(name="smoke_run", passed=None)
    # 优先用项目配置的解释器（见 _resolve_project_python）：
    # TestFramework 这类有独立 .venv 的项目会走项目内的解释器，
    # 不会再因缺 loguru/pymysql 而 ModuleNotFoundError。
    python = _resolve_project_python(root, python_bin)
    with tempfile.TemporaryDirectory(prefix="qaw-smoke-") as temp_dir:
        base = Path(temp_dir)
        target = base / target_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered_files[target_file], encoding="utf-8")
        env = {**sanitized_child_env(), "PYTHONPATH": str(root)}
        try:
            nodeid = f"{target}::{function_name}" if function_name else str(target)
            completed = subprocess.run(
                [python, "-m", "pytest", nodeid, "-q", "--no-header"],
                cwd=base,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except subprocess.TimeoutExpired:
            gate.passed = False
            gate.errors.append(
                GateErrorItem(rule="smoke_run_timeout", message="单条试跑超时（120 秒），请检查用例是否死循环或等待过久")
            )
            return gate
        except OSError as exc:
            gate.passed = False
            gate.errors.append(
                GateErrorItem(rule="smoke_run_failed", message=f"单条试跑无法启动: {exc}")
            )
            return gate
        if completed.returncode == 0:
            gate.passed = True
            return gate
        output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
        gate.passed = False
        gate.errors.append(
            GateErrorItem(
                rule="smoke_run_failed",
                message=redact_text(output.strip() or "单条试跑失败")[:2000],
            )
        )
        return gate


def _run_quality_gates(
    conn: sqlite3.Connection,
    project: ProjectOut,
    draft_type: str,
    rendered_files: dict[str, str],
    *,
    run_smoke: bool,
    target_file: str,
    function_name: str = "",
) -> GateReport:
    """按 §7.2 顺序执行 4 道门禁，返回 §11.4 结构的 GateReport。"""
    root = Path(project.root_path).expanduser().resolve()
    config = project.config
    adapter = _pick_adapter(config)
    try:
        report = adapter.run_quality_gates(root, config, rendered_files)
        report = GateReport.model_validate(report.model_dump(mode="json"))
    except QawError as exc:
        report = GateReport(
            passed=False,
            gates=[
                GateCheckItem(name="ruff", passed=True),
                GateCheckItem(
                    name="ast_guard",
                    passed=False,
                    errors=[GateErrorItem(rule="adapter_error", message=exc.message)],
                ),
                GateCheckItem(name="pytest_collect", passed=True),
                GateCheckItem(name="smoke_run", passed=None),
            ],
        )
    gates_by_name = {gate.name: gate for gate in report.gates}
    for name in _GATE_NAMES:
        gates_by_name.setdefault(name, GateCheckItem(name=name, passed=None))  # type: ignore[arg-type]
    report.gates = [gates_by_name[name] for name in _GATE_NAMES]

    extra_errors = _extra_ast_guard(conn, project, rendered_files)
    ast_gate = gates_by_name["ast_guard"]
    for error in extra_errors:
        ast_gate.passed = False
        ast_gate.errors.append(error)

    if draft_type not in {"pytest_case", "refactor_case"}:
        # 非用例代码没有可收集的测试：适配器 collect-only 会因“无测试可收集”
        # 而退出码 5，该失败与代码质量无关，在此清掉，仅保留真实收集错误。
        collect_gate = gates_by_name["pytest_collect"]
        if collect_gate.passed is False and any(
            "no tests ran" in error.message or "no tests collected" in error.message
            for error in collect_gate.errors
        ):
            collect_gate.passed = True
            collect_gate.errors = []

    # 任一前置门禁失败即阻断：不再执行真实试跑，smoke 门禁保持未执行（None）。
    first_three_ok = all(
        gates_by_name[name].passed for name in ("ruff", "ast_guard", "pytest_collect")
    )
    if run_smoke and draft_type in {"pytest_case", "refactor_case"} and first_three_ok:
        gates_by_name["smoke_run"] = _run_smoke_gate(
            root, rendered_files, target_file, project.config.python_bin, function_name
        )
        report.gates = [gates_by_name[name] for name in _GATE_NAMES]
    report.passed = all(gate.passed for gate in report.gates if gate.passed is not None)
    return report


def render_and_check_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    run_smoke: bool = False,
    env: str = "",
) -> DraftOut:
    """使用确定性 Jinja2 模板渲染代码、生成 Unified Diff 并执行 4 道机械质量门禁。"""
    draft = _load_draft(conn, draft_id)
    if draft.status not in {"confirmed", "rendered", "gate_failed", "gate_passed"}:
        raise QawError(
            VALIDATION_ERROR,
            f"草案当前状态为 {draft.status}，请先确认草案后再渲染检查",
            {"draft_id": draft_id, "status": draft.status},
        )
    project = get_project(conn, draft.project_id)
    root = Path(project.root_path).expanduser().resolve()
    spec = draft.spec
    target_file = _check_target_file(str(spec.get("target_file", "")))
    target_path = root / target_file
    existing_content = target_path.read_text(encoding="utf-8") if target_path.is_file() else ""
    if draft.draft_type == "refactor_case":
        # 重构是替换而非追加：AST 定位旧函数并整段替换，找不到旧函数时
        # 直接报中文错误（见 _render_refactored_file），不产生重复定义。
        rendered = _render_refactored_file(
            existing_content, spec, target_file, _project_module_roots(root)
        )
    else:
        # 仅 pytest_case 支持追加到已有文件；其余类型渲染完整新文件。
        render_existing = existing_content if draft.draft_type == "pytest_case" else ""
        rendered = _render_code(draft.draft_type, spec, render_existing, _project_module_roots(root))
    rendered_files = {target_file: rendered}
    diff_text = _unified_diff(target_file, existing_content, rendered)
    # 子进程门禁在事务外执行，拿到结果后再开短事务写库（§12 红线 3）。
    gate_report = _run_quality_gates(
        conn,
        project,
        draft.draft_type,
        rendered_files,
        run_smoke=run_smoke,
        target_file=target_file,
        function_name=str(spec.get("function_name") or ""),
    )
    status = "gate_passed" if gate_report.passed else "gate_failed"
    with conn:
        conn.execute(
            """
            UPDATE drafts
            SET rendered_files = ?, diff_text = ?, gate_report = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                json.dumps(rendered_files, ensure_ascii=False),
                diff_text,
                gate_report.model_dump_json(),
                status,
                _now(),
                draft_id,
            ),
        )
    return _load_draft(conn, draft_id)


def apply_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    operator: str,
    approved: bool = False,
) -> ApplyResult:
    """仅当门禁全绿且 approved=True 时将渲染结果写入目标仓库。"""
    draft = _load_draft(conn, draft_id)
    if not approved:
        raise QawError(
            VALIDATION_ERROR,
            "未勾选批准，无法将草案写入仓库；请先在页面查看 Diff 并勾选批准采纳",
            {"draft_id": draft_id, "status": draft.status},
        )
    if draft.status != "gate_passed":
        raise QawError(
            GATE_FAILED,
            f"草案门禁未通过（当前状态 {draft.status}），无法采纳写入仓库",
            {"draft_id": draft_id, "status": draft.status, "gate_report": draft.gate_report.model_dump(mode="json")},
        )
    if not draft.rendered_files:
        raise QawError(
            VALIDATION_ERROR,
            "草案没有已渲染的代码，请先渲染并通过门禁",
            {"draft_id": draft_id},
        )
    if draft.draft_type == "pytest_case":
        # 纵深校验：草案在冻结前已确认/渲染、冻结后才走到采纳时，同样拦截。
        _check_revision_frozen(
            conn,
            draft.project_id,
            draft.draft_type,
            str(draft.spec.get("target_file") or ""),
            str(draft.spec.get("function_name") or ""),
        )
    project = get_project(conn, draft.project_id)
    root = Path(project.root_path).expanduser().resolve()
    written: list[str] = []
    try:
        for target_file, content in sorted(draft.rendered_files.items()):
            target = _safe_target_path(root, target_file)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(target_file)
    except OSError as exc:
        raise QawError(
            ADAPTER_ERROR,
            f"写入目标仓库失败: {exc}",
            {"draft_id": draft_id, "files": written},
        ) from exc
    with conn:
        conn.execute(
            "UPDATE drafts SET status = 'applied', updated_at = ? WHERE id = ?",
            (_now(), draft_id),
        )
    return ApplyResult(draft_id=draft_id, written_files=written, status="applied")
