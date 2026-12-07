"""第 3 步：可执行测试用例 -> 接口自动化测试工程生成。

消费方式（通用工作台新方向：需求不落数据库，一切皆文档）：

- 主入口直接收 pytest_case 草案 spec 列表（字段以 ``qaw/models/draft.py``
  的 ``CaseDraftSpec`` 为准），不查任何需求/用例数据库表；
- 整需求导出时，调用第 2 步同事的
  ``qaw.core.requirement_case_service.generate_cases(project_root, slug)``
  取 spec（本模块不自己解析 Markdown，只做薄封装；该服务未就绪时报
  中文错）；第 2 步返回的 ``RequirementCase`` 把接口放在
  ``linked_endpoints``（如 ``"GET /pet/findByStatus?status=available"``），
  spec 本身只含能力占位调用，本模块据此把 method/path 注入 spec 的
  ``endpoint`` 字典后再生成；
- 草案导出时，用 ``draft_service.get_draft`` 读 spec 后走同一主入口，
  仅允许 ``status='applied'``（已确认落盘）的草案；草案 spec 的
  ``notes`` 里有第 2 步写的“关联接口：...”一行，可作为解析后备。

生成物约定：

- HTTP 调用步骤必须是真实请求代码：按关联接口的 method/path/必填字段
  生成 ``httpx`` 调用（如
  ``resp = client.get(f"{base_url}/pet/findByStatus", params={...})``），
  绝不生成 ``raise NotImplementedError`` 占位；
- 关联接口的来源（按优先级）：spec 的 ``endpoint`` /
  ``linked_endpoint`` / ``api_endpoint`` 字典、spec 顶层 ``method`` +
  ``path``、``action_call.args`` 里的 ``method`` / ``path``（草案经
  ``draft_service`` 校验时能力名只能是点分式方法名，接口信息只能放
  args 里）、``action_call.capability`` 里的 ``"GET /path"`` 写法、
  spec 的 ``endpoint_id`` + 传入的 ``conn``/``project_id`` 查 Apifox
  快照（``apifox_service.get_endpoint_schema``）；
- 多条用例按关联接口分组到不同测试文件，``function_name`` 冲突时加
  后缀去重；
- 门禁复用 ``GenericPytestAdapter.run_quality_gates``（ruff +
  ast_guard + pytest --collect-only），在临时暂存区跑，不写目标仓库；
  门禁失败时调用方不得提供下载、不得写出文件。
"""

from __future__ import annotations

import ast
import io
import json
import re
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from zipfile import ZipInfo

from pydantic import ValidationError

from qaw.adapters.generic_pytest import GenericPytestAdapter
from qaw.core import GATE_FAILED, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.models import CaseDraftSpec
from qaw.models.project import ProjectConfig

DEFAULT_BASE_URL = "https://petstore.swagger.io/v2"
ENV_BASE_URL_VAR = "PETSTORE_BASE_URL"

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_MARKER_RE = re.compile(r"^[a-z0-9_]+$")
_FUNCTION_RE = re.compile(r"^test_[a-z0-9_]+$")
_PATH_PARAM_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_CAPABILITY_HTTP_RE = re.compile(
    r"^(?:api\.)?(GET|POST|PUT|PATCH|DELETE)\s+(/\S+)$", re.IGNORECASE
)
_LINKED_ENDPOINT_IN_NOTES_RE = re.compile(r"关联接口：\s*([^；\n]+)")
_METHODS_WITH_BODY = {"POST", "PUT", "PATCH"}
_ROUTING_ARG_KEYS = {"method", "path", "endpoint_id", "endpoint"}
# 进入 docstring 的中文文本键：剥离三引号，防止闭合 docstring 注入代码
# （与 draft_service._sanitize_render_spec 同款处理）。
_DOCSTRING_TEXT_KEYS = {"title", "expected", "notes"}


def _py_literal(value: Any) -> str:
    """确定性 Python 字面量渲染：dict 按 key 排序，字符串用 repr，禁裸拼。"""
    if isinstance(value, dict):
        inner = ", ".join(f"{key!r}: {_py_literal(value[key])}" for key in sorted(value))
        return "{" + inner + "}"
    if isinstance(value, (list, tuple)):
        inner = ", ".join(_py_literal(item) for item in value)
        return "[" + inner + "]"
    return repr(value)


def _sanitize_docstring_text(value: str, *, single_line: bool = False) -> str:
    text = value.replace('"""', '"').replace("\r", "")
    if single_line:
        text = text.replace("\n", " ")
    if text.endswith("\\"):
        text += "\\"
    elif text.endswith('"'):
        text += " "
    return text


def _validation_message(exc: ValidationError) -> str:
    parts: list[str] = []
    for item in exc.errors(include_url=False):
        loc = ".".join(str(value) for value in item.get("loc", ()))
        kind = str(item.get("type", ""))
        hint = str(item.get("msg", "值无效"))
        if kind == "string_pattern_mismatch" and "function_name" in loc:
            hint = "格式不正确（用例函数名必须以 test_ 开头，仅含小写字母、数字和下划线）"
        parts.append(f"{loc}: {hint}" if loc else hint)
    return "；".join(parts) if parts else "用例 spec 内容无效"


def _check_assertion_expr(expr: str, title: str) -> None:
    try:
        ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"用例「{title}」的断言表达式不是合法 Python 表达式: {expr}（{exc.msg}），请修正后再导出",
            {"expr": expr},
        ) from exc


def _slug_segment(text: str) -> str:
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text)
    text = re.sub(r"[^A-Za-z0-9]+", "_", text)
    return text.strip("_").lower()


def _slug_from_path(path: str) -> str:
    parts = [_slug_segment(part) for part in path.strip("/").split("/") if part.strip()]
    slug = "_".join(part for part in parts if part)
    return slug or "api"


def _placeholder_for_schema(schema: dict[str, Any]) -> Any:
    """按 JSON Schema 类型给必填参数一个可运行的占位值。"""
    if not isinstance(schema, dict):
        return "example"
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    enum = schema.get("enum")
    if isinstance(enum, list) and enum:
        return enum[0]
    schema_type = schema.get("type")
    if schema_type == "integer":
        return 1
    if schema_type == "number":
        return 1.0
    if schema_type == "boolean":
        return True
    if schema_type == "array":
        items = schema.get("items")
        if isinstance(items, dict):
            return [_placeholder_for_schema(items)]
        return []
    if schema_type == "object":
        return {}
    return "example"


def _split_request_schema(schema: Any) -> dict[str, Any]:
    """把接口 request_schema 归一化为 query/path/body 三段。

    接受 Apifox 归一化形状（``{"query": {...}, "path": {...}, "body": {...}}``）、
    扁平对象 Schema（视为 body）与 OpenAPI ``parameters`` 列表形状。
    """
    result: dict[str, Any] = {"query": {}, "path": {}, "body": {}}
    if not isinstance(schema, dict):
        return result
    if any(key in schema for key in ("query", "path", "body")):
        for key in ("query", "path", "body"):
            value = schema.get(key)
            if isinstance(value, dict):
                result[key] = value
        return result
    parameters = schema.get("parameters")
    if isinstance(parameters, list):
        for parameter in parameters:
            if not isinstance(parameter, dict):
                continue
            location = str(parameter.get("in", ""))
            name = str(parameter.get("name", ""))
            if location not in {"query", "path"} or not name:
                continue
            section = result[location]
            properties = section.setdefault("properties", {})
            properties[name] = parameter.get("schema") or {}
            if parameter.get("required") is True:
                section.setdefault("required", []).append(name)
        return result
    if schema.get("type") == "object" or isinstance(schema.get("properties"), dict):
        result["body"] = schema
    return result


class _EndpointInfo:
    """生成时使用的关联接口信息。"""

    def __init__(
        self,
        method: str,
        path: str,
        *,
        request_schema: dict[str, Any] | None = None,
        required_fields: list[str] | None = None,
    ) -> None:
        self.method = method.upper()
        self.path = path
        self.required_fields = list(required_fields or [])
        split = _split_request_schema(request_schema or {})
        self.query_schema = split["query"]
        self.path_schema = split["path"]
        self.body_schema = split["body"]

    @property
    def query_properties(self) -> dict[str, Any]:
        properties = self.query_schema.get("properties")
        return properties if isinstance(properties, dict) else {}

    @property
    def query_required(self) -> list[str]:
        required = self.query_schema.get("required")
        return [str(item) for item in required] if isinstance(required, list) else []

    @property
    def path_properties(self) -> dict[str, Any]:
        properties = self.path_schema.get("properties")
        return properties if isinstance(properties, dict) else {}

    @property
    def body_properties(self) -> dict[str, Any]:
        properties = self.body_schema.get("properties")
        return properties if isinstance(properties, dict) else {}

    @property
    def body_required(self) -> list[str]:
        required = self.body_schema.get("required")
        return [str(item) for item in required] if isinstance(required, list) else []


def _parse_linked_endpoint(text: str) -> tuple[str, str]:
    """拆 'GET /pet/findByStatus?status=available' 为 (方法, 路径)。

    与第 2 步 ``requirement_case_service._parse_endpoint`` 同款格式：
    方法缺省为 GET，查询串不进路径。
    """
    text = (text or "").strip()
    method = "GET"
    rest = text
    parts = text.split(None, 1)
    if len(parts) == 2 and parts[0].isalpha() and parts[0].isupper():
        method, rest = parts[0], parts[1]
    path = rest.partition("?")[0].strip()
    return method, path


def _endpoint_from_dict(raw: Any, title: str) -> _EndpointInfo | None:
    if not isinstance(raw, dict):
        return None
    method = str(raw.get("method") or "").strip().upper()
    path = str(raw.get("path") or "").strip()
    if not method or not path:
        return None
    if not path.startswith("/"):
        raise QawError(
            VALIDATION_ERROR,
            f"用例「{title}」关联的接口路径必须以 / 开头: {path}",
            {"path": path},
        )
    return _EndpointInfo(
        method,
        path,
        request_schema=raw.get("request_schema") if isinstance(raw.get("request_schema"), dict) else None,
        required_fields=raw.get("required_fields") if isinstance(raw.get("required_fields"), list) else None,
    )


def _resolve_endpoint(
    spec: dict[str, Any],
    title: str,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str = "",
) -> _EndpointInfo:
    """按优先级从 spec 里解析关联接口，解析不到时报中文错，不生成占位调用。"""
    for key in ("endpoint", "linked_endpoint", "api_endpoint"):
        info = _endpoint_from_dict(spec.get(key), title)
        if info is not None:
            return _with_schema(info, conn, project_id)
    method = str(spec.get("method") or "").strip().upper()
    path = str(spec.get("path") or "").strip()
    if method and path:
        return _with_schema(
            _EndpointInfo(
                method,
                path,
                request_schema=spec.get("request_schema")
                if isinstance(spec.get("request_schema"), dict)
                else None,
            ),
            conn,
            project_id,
        )
    action_call = spec.get("action_call")
    args: dict[str, Any] = {}
    capability = ""
    if isinstance(action_call, dict):
        raw_args = action_call.get("args")
        if isinstance(raw_args, dict):
            args = dict(raw_args)
        capability = str(action_call.get("capability") or "").strip()
    endpoint_id = str(args.get("endpoint_id") or spec.get("endpoint_id") or "").strip()
    if endpoint_id and conn is not None and project_id:
        from qaw.core.apifox_service import get_endpoint_schema

        try:
            detail = get_endpoint_schema(conn, project_id, endpoint_id)
        except QawError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"用例「{title}」关联的接口不存在: {endpoint_id}（{exc.message}）",
                {"endpoint_id": endpoint_id},
            ) from exc
        return _EndpointInfo(
            detail.method,
            detail.path,
            request_schema=detail.request_schema,
            required_fields=list(detail.required_fields),
        )
    arg_method = str(args.get("method") or "").strip().upper()
    arg_path = str(args.get("path") or "").strip()
    if arg_method and arg_path:
        return _with_schema(_EndpointInfo(arg_method, arg_path), conn, project_id)
    match = _CAPABILITY_HTTP_RE.match(capability)
    if match:
        return _with_schema(
            _EndpointInfo(match.group(1), match.group(2)), conn, project_id
        )
    # 后备：第 2 步在 spec.notes 里写“关联接口：GET /path?...”一行，
    # 经草案提交（只保留 CaseDraftSpec 字段）后仍在，可据此解析。
    notes = spec.get("notes") or ""
    if isinstance(notes, str):
        found = _LINKED_ENDPOINT_IN_NOTES_RE.search(notes)
        if found:
            method, path = _parse_linked_endpoint(found.group(1))
            if path.startswith("/"):
                return _with_schema(_EndpointInfo(method, path), conn, project_id)
    raise QawError(
        VALIDATION_ERROR,
        f"用例「{title}」未关联接口，无法生成真实 HTTP 调用："
        "请在 spec 的 endpoint 字典、顶层 method/path 或 action_call.args 的 "
        "method/path 里给出接口方法与路径",
        {"title": title},
    )


def _name_variants(name: str) -> list[str]:
    """参数名的等价写法：原名、snake_case、camelCase、全小写。

    OpenAPI 路径参数常用 camelCase（如 ``petId``），而能力签名参数
    常用 snake_case（如 ``pet_id``），查参时按这些等价写法匹配。
    """
    variants = [name]
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
    if snake != name:
        variants.append(snake)
    camel = re.sub(r"_([a-z])", lambda m: m.group(1).upper(), snake)
    if camel not in variants:
        variants.append(camel)
    lowered = name.lower()
    if lowered not in variants:
        variants.append(lowered)
    for base in (name, snake):
        singular = _singular(base)
        if singular not in variants:
            variants.append(singular)
    return variants


def _singular(word: str) -> str:
    """去尾部复数 s（status/class 等词不动），与用例生成的词元规则一致。"""
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "status", "class")):
        return word[:-1]
    return word


def _lookup_arg(args: dict[str, Any], name: str) -> tuple[bool, Any]:
    """按等价写法在 args 里找参数名，返回 (找到与否, 值)；不修改 args。"""
    for variant in _name_variants(name):
        if variant in args:
            return True, args[variant]
    return False, None


_RESPONSE_ATTRS = {
    "status_code",
    "headers",
    "text",
    "content",
    "request",
    "url",
    "elapsed",
    "history",
    "cookies",
    "is_success",
    "is_error",
    "is_redirect",
    "raise_for_status",
    "reason_phrase",
    "http_version",
}


def _rewrite_assertion_expr(expr: str, result_var: str, response_var: str) -> str:
    """断言里的结果变量指响应体；只有响应对象属性才指 Response。

    用例 spec 的断言按“结果变量 = 接口返回的数据”编写（如 ``data == []``）；
    生成工程里结果变量是 ``resp.json()`` 的解析结果，因此：
    - ``data.status_code`` / ``data.headers`` 等响应属性重写为 ``resp.…``；
    - ``data.json()`` 这种对 Response 的调用直接折叠为 ``data`` 本身
      （结果变量已经是解析后的体）。
    """
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return expr

    class _Rewriter(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> Any:
            self.generic_visit(node)
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == result_var
                and func.attr == "json"
                and not node.args
                and not node.keywords
            ):
                return ast.copy_location(ast.Name(id=result_var, ctx=ast.Load()), node)
            return node

        def visit_Attribute(self, node: ast.Attribute) -> ast.Attribute:
            self.generic_visit(node)
            if (
                isinstance(node.value, ast.Name)
                and node.value.id == result_var
                and node.attr in _RESPONSE_ATTRS
            ):
                node.value = ast.Name(id=response_var, ctx=ast.Load())
            return node

    rewritten = _Rewriter().visit(tree)
    ast.fix_missing_locations(rewritten)
    return ast.unparse(rewritten)


def _with_schema(
    info: _EndpointInfo | None,
    conn: sqlite3.Connection | None,
    project_id: str,
) -> _EndpointInfo | None:
    """用接口快照表按 (method, path) 补全接口的 request_schema。

    spec 里的 endpoint 字典通常只有 method/path（无参数 Schema），
    有 conn 时按方法+路径在 endpoints 表里找最新一条记录，把 query/path/body
    参数定义补上，这样查询参数名按接口定义取（如 ``tags`` 而非用例里的 ``tag``）。
    找不到时原样返回，不报错。
    """
    if info is None or conn is None or not project_id:
        return info
    if info.query_schema or info.path_schema or info.body_schema:
        return info
    try:
        row = conn.execute(
            """SELECT request_schema, required_fields FROM endpoints
               WHERE project_id = ? AND method = ? AND path = ?
               ORDER BY rowid DESC LIMIT 1""",
            (project_id, info.method, info.path),
        ).fetchone()
    except sqlite3.Error:
        return info
    if row is None:
        return info
    try:
        schema = json.loads(row["request_schema"] or "{}")
        required = json.loads(row["required_fields"] or "[]")
    except ValueError:
        return info
    if not isinstance(schema, dict) or not isinstance(required, list):
        return info
    return _EndpointInfo(
        info.method,
        info.path,
        request_schema=schema,
        required_fields=[str(item) for item in required],
    )


def _build_request(
    endpoint: _EndpointInfo,
    args: dict[str, Any],
    title: str,
) -> str:
    """生成真实 httpx 调用表达式。

    路径参数进 f-string，query 参数进 params=，POST/PUT/PATCH 的其余参数
    进 json=；必填参数缺失时按 Schema 的 example/default/枚举/类型占位值
    补齐，不留空缺。
    """
    remaining = {key: value for key, value in args.items() if key not in _ROUTING_ARG_KEYS}
    query_args: dict[str, Any] = {}
    body_args: dict[str, Any] = {}
    headers: dict[str, Any] = {}
    if isinstance(remaining.get("headers"), dict):
        headers = dict(remaining.pop("headers"))
    if isinstance(remaining.get("query"), dict):
        query_args.update(remaining.pop("query"))
    if isinstance(remaining.get("params"), dict):
        query_args.update(remaining.pop("params"))
    explicit_body = remaining.pop("json", None)
    if explicit_body is None:
        explicit_body = remaining.pop("body", None)
    if isinstance(explicit_body, dict):
        body_args.update(explicit_body)

    path = endpoint.path
    for name in _PATH_PARAM_RE.findall(path):
        found, value = _lookup_arg(remaining, name)
        if found:
            for variant in _name_variants(name):
                remaining.pop(variant, None)
        elif name in endpoint.path_properties:
            value = _placeholder_for_schema(endpoint.path_properties[name])
        else:
            raise QawError(
                VALIDATION_ERROR,
                f"用例「{title}」的接口路径缺少路径参数 {name}，"
                "请在 action_call.args 里给出该参数",
                {"param": name, "path": path},
            )
        path = path.replace(f"{{{name}}}", "{" + _py_literal(value) + "}")
    url_expr = f'f"{{base_url}}{path}"'

    for name, schema in endpoint.query_properties.items():
        found, value = _lookup_arg(remaining, name)
        if found:
            query_args[name] = value
            for variant in _name_variants(name):
                remaining.pop(variant, None)
        elif name in endpoint.query_required:
            query_args[name] = _placeholder_for_schema(schema if isinstance(schema, dict) else {})
    if endpoint.method in _METHODS_WITH_BODY:
        for name, value in remaining.items():
            body_args[name] = value
        for name in endpoint.body_required:
            if name not in body_args:
                schema = endpoint.body_properties.get(name)
                body_args[name] = _placeholder_for_schema(schema if isinstance(schema, dict) else {})
    else:
        for name, value in remaining.items():
            query_args[name] = value

    call_args = ""
    if query_args:
        call_args += f", params={_py_literal(query_args)}"
    if endpoint.method in _METHODS_WITH_BODY and body_args:
        call_args += f", json={_py_literal(body_args)}"
    if headers:
        call_args += f", headers={_py_literal(headers)}"
    method_name = endpoint.method.lower()
    return f"client.{method_name}({url_expr}{call_args})"


def _render_test_function(
    spec: CaseDraftSpec,
    endpoint: _EndpointInfo,
    *,
    used_names: set[str],
) -> tuple[str, bool, bool]:
    """渲染一条用例函数；返回 (源码, 是否用 pytest, 是否用 httpx)。"""
    title = _sanitize_docstring_text(spec.title, single_line=True)
    if not title.endswith(("。", ".", "!", "?", "！", "？")):
        title += "。"
    expected = _sanitize_docstring_text(spec.expected or "")
    function_name = spec.function_name
    base_name = function_name
    suffix = 2
    while function_name in used_names:
        function_name = f"{base_name}_{suffix}"
        suffix += 1
    used_names.add(function_name)

    for marker in spec.markers:
        if not _MARKER_RE.match(marker):
            raise QawError(
                VALIDATION_ERROR,
                f"用例「{spec.title}」的 marker 格式不正确: {marker}，仅允许小写字母、数字和下划线",
                {"marker": marker},
            )
    for fixture in spec.fixtures:
        if not _IDENTIFIER_RE.match(fixture):
            raise QawError(
                VALIDATION_ERROR,
                f"用例「{spec.title}」的 fixture 名称格式不正确: {fixture}",
                {"fixture": fixture},
            )
    for assertion in spec.assertions:
        _check_assertion_expr(assertion.expr, spec.title)

    assign_to = spec.action_call.assign_to or "resp"
    if not _IDENTIFIER_RE.match(assign_to):
        raise QawError(
            VALIDATION_ERROR,
            f"用例「{spec.title}」的结果变量名格式不正确: {assign_to}",
            {"assign_to": assign_to},
        )
    call_expr = _build_request(endpoint, dict(spec.action_call.args), spec.title)
    use_pytest = bool(spec.markers) or spec.action_call.expect_mode == "failed"
    use_httpx = spec.action_call.expect_mode == "failed"

    params = ["client", "base_url"]
    for fixture in spec.fixtures:
        if fixture not in params:
            params.append(fixture)

    lines: list[str] = []
    for marker in spec.markers:
        lines.append(f"@pytest.mark.{marker}")
    lines.append(f"def {function_name}({', '.join(params)}) -> None:")
    lines.append(f'    """{title}')
    lines.append("")
    lines.append(f"    预期结果：{expected}" if expected else "    预期结果：（见用例标题）")
    if spec.notes:
        lines.append(f"    备注：{_sanitize_docstring_text(spec.notes)}")
    lines.append('    """')
    for call in spec.setup_calls:
        # 前置调用引用工作台内登记的能力方法，生成工程内无该能力：
        # 只留注释说明，不生成会门禁报错（F821 未定义名称）的调用。
        lines.append(
            f"    # 前置步骤（工作台内能力调用，生成工程内不执行，需手动处理）："
            f" {call.assign_to} = {call.capability}(...)"
        )
    # 用例 spec 的断言按“结果变量 = 接口返回的数据”编写；生成工程里先把
    # httpx Response 存到 response_var，再把解析后的 JSON 体绑到结果变量上，
    # 断言才能直接对 body 断言（如 ``data == []``）；状态码等属性经
    # _rewrite_assertion_expr 重写回 Response。
    response_var = "resp" if assign_to != "resp" else "response"
    if spec.action_call.expect_mode == "failed":
        lines.append("    with pytest.raises(httpx.HTTPStatusError):")
        lines.append(f"        {response_var} = {call_expr}")
        lines.append(f"        {response_var}.raise_for_status()")
    else:
        lines.append(f"    {response_var} = {call_expr}")
    lines.append("    try:")
    lines.append(f"        {assign_to} = {response_var}.json()")
    lines.append("    except ValueError:")
    lines.append(f"        {assign_to} = None")
    if spec.action_call.expected_code is not None:
        code = spec.action_call.expected_code
        if not any("status_code" in assertion.expr for assertion in spec.assertions):
            lines.append(f'    assert {response_var}.status_code == {code}, "状态码应为 {code}"')
    for assertion in spec.assertions:
        message = _sanitize_docstring_text(assertion.message, single_line=True)
        rewritten = _rewrite_assertion_expr(assertion.expr, assign_to, response_var)
        lines.append(f"    assert {rewritten}, {_py_literal(message)}")
    return "\n".join(lines) + "\n", use_pytest, use_httpx


def _render_test_file(
    endpoint: _EndpointInfo,
    functions: list[tuple[str, bool, bool]],
) -> str:
    use_pytest = any(item[1] for item in functions)
    use_httpx = any(item[2] for item in functions)
    lines = [
        f'"""接口 {endpoint.method} {endpoint.path} 的自动化测试。',
        "",
        "由 QAWorkbench 接口测试工程生成器生成，重新导出会覆盖本文件。",
        '"""',
        "",
        "from __future__ import annotations",
        "",
    ]
    if use_httpx:
        lines.append("import httpx")
        lines.append("")
    if use_pytest:
        lines.append("import pytest")
        lines.append("")
    lines.append("")
    for index, (function_src, _, _) in enumerate(functions):
        if index:
            lines.append("")
            lines.append("")
        lines.append(function_src.rstrip("\n"))
    return "\n".join(lines).rstrip("\n") + "\n"


def _render_conftest(base_url: str) -> str:
    return f'''"""接口自动化测试工程配置：base_url 可配，httpx client fixture。

变量作用域与覆盖顺序（高 → 低）：
  1. 环境变量 {ENV_BASE_URL_VAR}（运行测试时传入，优先级最高）；
  2. 导出时传入的 base_url（已固化为下面 BASE_URL 的默认值）；
  3. 生成器默认值 {DEFAULT_BASE_URL}（导出时未传 base_url 时用）。
"""

from __future__ import annotations

import os

import httpx
import pytest

# 代理环境净化：某些环境的 NO_PROXY/no_proxy 里含有 httpx 无法解析的
# 方括号 IPv6 写法（如 [::1]），httpx 建 Client 时会直接报错；这里按
# 与工作台 qaw.core.proc_env 相同的规则，只去掉以 "[" 开头的条目。
for _key in ("NO_PROXY", "no_proxy"):
    _value = os.environ.get(_key)
    if _value:
        _kept = [
            part.strip()
            for part in _value.split(",")
            if part.strip() and not part.strip().startswith("[")
        ]
        os.environ[_key] = ",".join(_kept)

# base_url 覆盖顺序：环境变量 {ENV_BASE_URL_VAR} > 导出时传入的 base_url（默认值）
# > 生成器默认值 {DEFAULT_BASE_URL}。
BASE_URL = os.environ.get({ENV_BASE_URL_VAR!r}, {_py_literal(base_url)})


@pytest.fixture(scope="session")
def base_url() -> str:
    """接口服务根地址：覆盖顺序为环境变量 {ENV_BASE_URL_VAR} > 导出时传入 > 默认值。"""
    return BASE_URL


@pytest.fixture
def client(base_url: str) -> httpx.Client:
    """每个用例一个 httpx 客户端，用例结束自动关闭。"""
    with httpx.Client(timeout=30.0) as http_client:
        yield http_client
'''


def _render_requirements() -> str:
    return "pytest>=8.0,<9\nhttpx>=0.27,<1\n"


def _render_pytest_ini() -> str:
    return (
        "[pytest]\n"
        "testpaths = tests\n"
        "markers =\n"
        "    generated: 工作台确定性生成的用例\n"
    )


def _render_readme(base_url: str, endpoints: list[_EndpointInfo], case_count: int) -> str:
    lines = [
        "# 接口自动化测试工程",
        "",
        "由 QAWorkbench「可执行测试用例 → 接口自动化测试工程」生成：每条用例都是",
        "对真实接口的 `httpx` 调用，断言按用例 spec 生成。",
        "",
        "## 覆盖接口",
        "",
    ]
    for endpoint in endpoints:
        lines.append(f"- `{endpoint.method} {endpoint.path}`")
    lines.extend(
        [
            "",
            f"共 {case_count} 条用例。",
            "",
            "## 安装与运行",
            "",
            "```bash",
            "pip install -r requirements.txt",
            "pytest -q",
            "```",
            "",
            "## 切换服务地址",
            "",
            "默认服务地址为生成时传入的 `base_url`。两种改法（二选一）：",
            "",
            "```bash",
            f"export {ENV_BASE_URL_VAR}={base_url}",
            "pytest -q",
            "```",
            "",
            "或直接改 `conftest.py` 里的 `BASE_URL` 默认值。",
            "",
            "## 变量作用域与覆盖顺序",
            "",
            "`base_url`（接口服务根地址）的取值按以下顺序覆盖，高优先级胜出：",
            "",
            f"1. 环境变量 `{ENV_BASE_URL_VAR}`（运行 `pytest` 时传入，优先级最高）；",
            "2. 导出时传入的 `base_url`（已固化为 `conftest.py` 里 `BASE_URL` 的默认值）；",
            f"3. 生成器默认值 `{DEFAULT_BASE_URL}`（导出时未传 `base_url` 时用）。",
            "",
            "示例：导出时传入 `https://staging.example.com`，运行时刻这样覆盖：",
            "",
            "```bash",
            f"export {ENV_BASE_URL_VAR}=https://dev.example.com",
            "pytest -q   # 实际请求 https://dev.example.com",
            "```",
            "",
            "不设环境变量时，实际请求导出时传入的地址；导出时也未传，则请求默认值。",
            "",
            "## 注意事项",
            "",
            "- 用例会真实请求目标服务，请确认目标环境可写/可读后再跑；",
            "- 生成时 spec 里的前置调用（`setup_calls`）引用工作台内能力方法，",
            "  生成工程内没有这些能力，已转为注释，跑通前请按注释手动处理前置数据。",
            "",
        ]
    )
    return "\n".join(lines)


def _validate_spec_dict(raw: Any, *, index: int) -> CaseDraftSpec:
    if not isinstance(raw, dict):
        raise QawError(
            VALIDATION_ERROR,
            f"第 {index + 1} 条用例 spec 必须是 JSON 对象",
        )
    try:
        return CaseDraftSpec.model_validate(raw)
    except ValidationError as exc:
        title = str(raw.get("title") or f"第 {index + 1} 条用例")
        raise QawError(
            VALIDATION_ERROR,
            f"用例「{title}」校验失败: {_validation_message(exc)}",
        ) from exc


def generate_api_test_project(
    specs: list[dict],
    base_url: str = DEFAULT_BASE_URL,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str = "",
) -> dict[str, str]:
    """把 pytest_case 草案 spec 列表生成接口自动化测试工程文件字典。

    返回 ``{相对路径: 文件内容}``，包含 ``tests/test_<接口>.py``、
    ``conftest.py``、``requirements.txt``、``pytest.ini``、``README.md``。
    不写任何磁盘文件、不联网、不查用例数据库表。
    """
    if not specs:
        raise QawError(VALIDATION_ERROR, "没有可生成的用例 spec，请先传入至少一条用例")
    base_url = (base_url or "").strip()
    if not base_url:
        raise QawError(VALIDATION_ERROR, "base_url 不能为空", {"base_url": base_url})
    # SSRF 白名单：生成用例的请求目标只允许公网 http/https，拒绝私网/
    # 回环/云元数据地址；本地调试放行 localhost 须显式设置 QAW_ALLOW_LOCALHOST=1。
    from qaw.core.ssrf import check_request_url

    base_url = check_request_url(base_url).rstrip("/")

    grouped: dict[tuple[str, str], list[tuple[CaseDraftSpec, _EndpointInfo]]] = {}
    endpoints: list[_EndpointInfo] = []
    seen_endpoints: set[tuple[str, str]] = set()
    for index, raw in enumerate(specs):
        spec = _validate_spec_dict(raw, index=index)
        endpoint = _resolve_endpoint(
            raw if isinstance(raw, dict) else {},
            spec.title,
            conn=conn,
            project_id=project_id,
        )
        key = (endpoint.method, endpoint.path)
        grouped.setdefault(key, []).append((spec, endpoint))
        if key not in seen_endpoints:
            seen_endpoints.add(key)
            endpoints.append(endpoint)

    files: dict[str, str] = {}
    used_file_slugs: dict[str, int] = {}
    for (method, path), items in sorted(grouped.items()):
        slug = _slug_from_path(path)
        if slug in used_file_slugs:
            used_file_slugs[slug] += 1
            slug = f"{slug}_{used_file_slugs[slug]}"
        else:
            used_file_slugs[slug] = 1
        endpoint = items[0][1]
        used_names: set[str] = set()
        functions = [
            _render_test_function(spec, endpoint, used_names=used_names) for spec, _ in items
        ]
        files[f"tests/test_{slug}.py"] = _render_test_file(endpoint, functions)
    files["conftest.py"] = _render_conftest(base_url)
    files["requirements.txt"] = _render_requirements()
    files["pytest.ini"] = _render_pytest_ini()
    files["README.md"] = _render_readme(base_url, endpoints, len(specs))
    return files


def _normalize_case_item(item: Any) -> tuple[str | None, dict[str, Any], list[str]]:
    """把第 2 步返回的用例条目归一化为 (用例 id, spec 字典, 关联接口列表)。

    接受：spec 字典本身、带 ``spec`` / ``spec_json`` 键的字典、带
    ``.spec`` / ``.spec_json`` / ``.model_dump()`` 的对象（如第 2 步的
    ``RequirementCase``：``.id`` / ``.linked_endpoints`` / ``.spec``）。
    """
    case_id: str | None = None
    linked_endpoints: list[str] = []
    spec: Any = item
    if isinstance(item, dict):
        case_id = item.get("id") or item.get("case_id") or item.get("rule_id")
        raw_links = item.get("linked_endpoints")
        if isinstance(raw_links, list):
            linked_endpoints = [str(link) for link in raw_links if str(link).strip()]
        if isinstance(item.get("spec"), dict):
            spec = item["spec"]
        elif isinstance(item.get("spec_json"), str):
            try:
                spec = json.loads(item["spec_json"])
            except json.JSONDecodeError as exc:
                raise QawError(
                    VALIDATION_ERROR,
                    f"用例 {case_id or ''} 的 spec_json 不是合法 JSON: {exc}",
                ) from exc
        elif "spec_json" in item and isinstance(item.get("spec_json"), dict):
            spec = item["spec_json"]
    else:
        case_id = getattr(item, "id", None) or getattr(item, "case_id", None)
        raw_links = getattr(item, "linked_endpoints", None)
        if isinstance(raw_links, list):
            linked_endpoints = [str(link) for link in raw_links if str(link).strip()]
        inner = getattr(item, "spec", None)
        if isinstance(inner, dict):
            spec = inner
        elif isinstance(getattr(item, "spec_json", None), str):
            try:
                spec = json.loads(item.spec_json)
            except json.JSONDecodeError as exc:
                raise QawError(
                    VALIDATION_ERROR,
                    f"用例 {case_id or ''} 的 spec_json 不是合法 JSON: {exc}",
                ) from exc
        elif hasattr(item, "model_dump"):
            spec = item.model_dump(mode="json")
    if not isinstance(spec, dict):
        raise QawError(VALIDATION_ERROR, "需求用例条目无法解析为 spec 字典，请检查第 2 步的返回结构")
    return (str(case_id) if case_id else None, spec, linked_endpoints)


def _inject_linked_endpoint(spec: dict[str, Any], linked_endpoints: list[str]) -> dict[str, Any]:
    """第 2 步的 spec 不含接口信息时，把 linked_endpoints[0] 注入 endpoint 字典。

    spec 自带 endpoint/method+path 时不动；注入后生成器按真实接口出 httpx 调用。
    """
    if not linked_endpoints:
        return spec
    if any(key in spec for key in ("endpoint", "linked_endpoint", "api_endpoint")):
        return spec
    if spec.get("method") and spec.get("path"):
        return spec
    method, path = _parse_linked_endpoint(linked_endpoints[0])
    if not path.startswith("/"):
        return spec
    injected = dict(spec)
    injected["endpoint"] = {"method": method, "path": path}
    return injected


def specs_from_requirement(
    project_root: str | Path,
    slug: str,
    case_ids: list[str] | None = None,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str | None = None,
) -> list[dict[str, Any]]:
    """薄 helper：调第 2 步的服务，从需求文档取用例 spec 列表。

    本模块不解析 ``.qaw/requirements/<slug>/index.md``，只转发调用；
    ``case_ids`` 给出时按用例 id 过滤（第 2 步返回的条目须带 id）。
    ``conn`` / ``project_id`` 给出时透传给第 2 步，供其优先匹配能力
    目录已登记的能力；不给也不影响接口导出（接口信息取自
    ``linked_endpoints``）。
    第 2 步服务未就绪时报中文错，不自己造假数据。
    """
    slug = (slug or "").strip()
    if not slug:
        raise QawError(VALIDATION_ERROR, "需求 slug 不能为空")
    # 生成入口先严格校验需求文档格式：手写文档格式漂移时直接拒绝，
    # 避免生成一半才报错。
    from qaw.core.requirement_service import validate_requirement_or_raise

    validate_requirement_or_raise(project_root, slug)
    try:
        from qaw.core.requirement_case_service import generate_cases
    except ImportError as exc:
        raise QawError(
            VALIDATION_ERROR,
            "需求转用例服务尚未就绪（第 2 步未完成），请先完成需求转可执行测试用例后再导出接口测试工程",
            {"slug": slug},
        ) from exc
    try:
        raw_cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
    except QawError:
        raise
    except Exception as exc:  # 第 2 步内部错误：原样转中文，不吞堆栈细节
        raise QawError(
            VALIDATION_ERROR,
            f"从需求 {slug} 生成用例失败: {exc}",
            {"slug": slug},
        ) from exc
    normalized = [_normalize_case_item(item) for item in (raw_cases or [])]
    injected = [
        (case_id, _inject_linked_endpoint(spec, linked))
        for case_id, spec, linked in normalized
    ]
    if case_ids:
        wanted = set(case_ids)
        kept = [spec for case_id, spec in injected if case_id in wanted]
        missing = wanted - {case_id for case_id, _ in injected if case_id}
        if not injected or any(case_id is None for case_id, _ in injected):
            raise QawError(
                VALIDATION_ERROR,
                "无法按用例 ID 过滤：第 2 步返回的用例条目缺少 id，请先确认需求转用例的返回结构",
                {"slug": slug, "case_ids": sorted(wanted)},
            )
        if missing:
            raise QawError(
                NOT_FOUND,
                f"需求 {slug} 下找不到用例: {', '.join(sorted(missing))}",
                {"slug": slug, "missing": sorted(missing)},
            )
        return kept
    return [spec for _, spec in injected]


def specs_from_drafts(conn: sqlite3.Connection, draft_ids: list[str]) -> list[dict[str, Any]]:
    """薄 helper：从已确认落盘（applied）的草案取 spec 列表。"""
    if not draft_ids:
        raise QawError(VALIDATION_ERROR, "请至少给出一个草案 ID")
    from qaw.core.draft_service import get_draft

    specs: list[dict[str, Any]] = []
    for draft_id in draft_ids:
        draft = get_draft(conn, draft_id)
        if draft.draft_type not in {"pytest_case", "refactor_case"}:
            raise QawError(
                VALIDATION_ERROR,
                f"草案 {draft_id} 类型为 {draft.draft_type}，不是可执行测试用例草案",
                {"draft_id": draft_id, "draft_type": draft.draft_type},
            )
        if draft.status != "applied":
            raise QawError(
                VALIDATION_ERROR,
                f"草案 {draft_id} 当前状态为 {draft.status}，"
                "仅已确认落盘（applied）的草案可导出接口测试工程",
                {"draft_id": draft_id, "status": draft.status},
            )
        specs.append(dict(draft.spec))
    return specs


def _gate_error_lines(report: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for gate in report.get("gates", []):
        if gate.get("passed") is False:
            for error in gate.get("errors", []):
                detail = str(error.get("message", "")).strip()
                lines.append(f"{gate.get('name')}: {detail}")
    return lines


def validate_generated_project(
    files: dict[str, str],
    python_bin: str | None = None,
) -> dict[str, Any]:
    """对生成物跑门禁（ruff + ast_guard + pytest --collect-only）。

    复用 ``GenericPytestAdapter.run_quality_gates``：文件只写进临时暂存区，
    不写目标仓库；只做收集不执行、不联网。返回
    ``{passed: bool, gates: [...], errors: [中文明细...]}``。

    注意：适配器假定输入全是 Python 源码（ruff + AST 解析），所以只把
    ``.py`` 文件送进门禁；``pytest.ini`` / ``requirements.txt`` /
    ``README.md`` 是工程配套文件，不参与 Python 门禁。
    """
    if not files:
        return {"passed": False, "gates": [], "errors": ["生成物为空，无法执行门禁"]}
    py_files = {path: content for path, content in files.items() if path.endswith(".py")}
    if not py_files:
        return {"passed": False, "gates": [], "errors": ["生成物中没有 Python 文件，无法执行门禁"]}
    config = ProjectConfig(
        id="apitest-gen",
        name="接口自动化测试工程（门禁临时工程）",
        python_bin=python_bin or sys.executable,
    )
    with tempfile.TemporaryDirectory(prefix="qaw-apitest-gate-") as temp_dir:
        root = Path(temp_dir)
        adapter = GenericPytestAdapter()
        report = adapter.run_quality_gates(root, config, py_files)
    data = report.model_dump(mode="json")
    return {
        "passed": bool(data["passed"]),
        "gates": data["gates"],
        "errors": _gate_error_lines(data),
    }


def gate_failed_message(result: dict[str, Any]) -> str:
    """把门禁结果拼成一句中文错误，供 Web/CLI 在拒绝下载/写出时展示。"""
    errors = result.get("errors") or []
    if not errors:
        return "接口测试工程门禁未通过"
    detail = "；".join(errors)
    return f"接口测试工程门禁未通过，无法下载/写出：{detail}"[:2000]


def build_project_zip(files: dict[str, str]) -> bytes:
    """把生成物打包成 zip；zip 内顶层即文件本身，不多套一层空目录。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative_path in sorted(files):
            info = ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[relative_path])
    return buffer.getvalue()


def export_project_zip(
    specs: list[dict],
    base_url: str = DEFAULT_BASE_URL,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str = "",
    python_bin: str | None = None,
) -> tuple[bytes, dict[str, str]]:
    """生成 + 门禁 + 打包的一站式入口：门禁失败时抛 GATE_FAILED，不给 zip。"""
    files = generate_api_test_project(specs, base_url, conn=conn, project_id=project_id)
    result = validate_generated_project(files, python_bin=python_bin)
    if not result["passed"]:
        raise QawError(GATE_FAILED, gate_failed_message(result), {"gates": result["gates"]})
    return build_project_zip(files), files


__all__ = [
    "DEFAULT_BASE_URL",
    "build_project_zip",
    "export_project_zip",
    "gate_failed_message",
    "generate_api_test_project",
    "specs_from_drafts",
    "specs_from_requirement",
    "validate_generated_project",
]
