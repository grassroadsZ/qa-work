"""业务需求文档 -> 可执行测试用例（确定性生成）+ 导出 + 提交为草案。

需求的单一事实来源是被挂载项目里
``.qaw/requirements/<slug>/index.md`` 的 Markdown 文档，不新增数据库表，
不改 ``schema.sql``。文档解析只归第 1 步的
``qaw/core/requirement_service.py``，本模块只消费它的文件式函数::

    get_requirement(project_root, slug) -> RequirementDoc

其中 ``RequirementDoc.rules`` 每条规则含 ``no`` / ``condition`` /
``expected`` / ``priority`` / ``linked_endpoints`` / ``case_hint`` /
``boundary``；``.project_id`` 不在 doc 上，由调用方传入。

生成是确定性的：同一文档每次生成同一批用例，用例 id 稳定
（``f"{slug}-r{规则编号}-{序号}"``），Web 与导出靠“重新生成”复现
同一批用例，不依赖数据库存生成结果。

用例落盘只走现有草案流水线：提交时调
``draft_service.submit_draft(draft_type='pytest_case')``，门禁全绿 +
人工确认前绝不写目标仓库正式目录；本模块不写任何仓库文件，
导出是纯读操作。
"""

from __future__ import annotations

import ast
import csv
import json
import re
import sqlite3
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from types import ModuleType
from typing import Any, Literal

from pydantic import BaseModel, Field

from qaw.core import NOT_FOUND, VALIDATION_ERROR, QawError, draft_service
from qaw.models import CaseDraftSpec

_CASE_KIND = Literal["positive", "boundary"]
_REQUIREMENT_SERVICE: ModuleType | None | False = None

# 生成的草案 spec 允许的顶层字段（与 CaseDraftSpec 一致）：提交前只传
# 这些字段，多余的生成期元数据不进草案。
_CASE_SPEC_FIELDS = {
    "target_file",
    "function_name",
    "title",
    "expected",
    "notes",
    "markers",
    "fixtures",
    "setup_calls",
    "action_call",
    "assertions",
}

# 断言表达式全部只引用 action_call 的结果变量 ``data``，且是固定的
# 表达式模板，不插规则文本：任何规则文本都过不了 ast 校验的风险为零。
_POSITIVE_ASSERTION = ("data is not None", "调用应返回非空结果")

# 边界信号 ->（断言表达式，断言提示，字符串参数哨兵值）。
# 哨兵值只在关联接口带查询参数时作用于第一个参数。
# 顺序即检测优先级：“不存在/非法”比“空”更具体，必须先判——规则常写
# “标签不存在时返回空列表”，其中“空列表”说的是预期结果而非输入，
# 若先判 empty 会把“不存在”误判成“传空值”，哨兵与断言都错。
_BOUNDARY_SIGNALS: tuple[tuple[str, tuple[str, ...], tuple[str, str], str], ...] = (
    (
        "not_found",
        ("不存在", "未找到", "找不到", "404"),
        (
            (
                "data is None or data == [] or data == {} or "
                "(isinstance(data, dict) and bool(data.get(\"message\") or data.get(\"error\")))"
            ),
            "不存在的资源应返回空结果或未找到提示",
        ),
        "nonexistent",
    ),
    (
        "invalid",
        ("非法", "无效", "格式错误", "不合法"),
        ("data is None or data == [] or data == {}", "非法输入应返回空结果"),
        "invalid",
    ),
    (
        "empty",
        ("为空", "空值", "空字符串", "空列表", "null", "none"),
        ("data is None or data == [] or data == {}", "空输入应返回空结果"),
        "",
    ),
    (
        "exceed",
        ("超过", "超出", "大于", "上限", "最大值", "过多"),
        ("data is not None", "边界值调用应返回明确结果"),
        "",
    ),
    (
        "less",
        ("小于", "低于", "下限", "最小值", "过少"),
        ("data is not None", "边界值调用应返回明确结果"),
        "",
    ),
    (
        "equal",
        ("等于", "边界值", "临界", "恰好"),
        ("data is not None", "边界值调用应返回明确结果"),
        "",
    ),
    (
        "enum",
        ("枚举", "枚举值", "可选值", "取值范围"),
        ("data is not None", "枚举值调用应返回明确结果"),
        "",
    ),
)
_BOUNDARY_BY_KEY = {item[0]: item for item in _BOUNDARY_SIGNALS}
_BOUNDARY_LABELS = {
    "empty": "空值",
    "not_found": "不存在",
    "invalid": "非法输入",
    "exceed": "超过上限",
    "less": "小于下限",
    "equal": "等于边界",
    "enum": "枚举值",
    "query": "查询参数",
    "boundary": "边界条件",
}

# 常见中文关键词 -> 英文缩写，用于拼合法的 Python 用例函数名。
_KEYWORD_SLUG_MAP = (
    ("状态", "status"),
    ("订单", "order"),
    ("用户", "user"),
    ("宠物", "pet"),
    ("创建", "create"),
    ("查询", "query"),
    ("删除", "delete"),
    ("更新", "update"),
    ("登录", "login"),
    ("登出", "logout"),
    ("列表", "list"),
    ("详情", "detail"),
    ("返回", "return"),
    ("成功", "success"),
    ("失败", "fail"),
    ("为空", "empty"),
    ("不存在", "not_found"),
    ("非法", "invalid"),
    ("超过", "exceed"),
    ("小于", "less"),
    ("等于", "equal"),
    ("枚举", "enum"),
    ("参数", "param"),
    ("接口", "api"),
    ("权限", "permission"),
    ("分页", "page"),
    ("数量", "count"),
    ("价格", "price"),
    ("名称", "name"),
    ("编号", "id"),
)

_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_NON_SLUG = re.compile(r"[^a-z0-9]+")


class RequirementCase(BaseModel):
    """一条确定性生成的可执行测试用例。

    ``spec`` 是可直接喂给 ``draft_service.submit_draft`` 的合法
    ``pytest_case`` 草案 spec；``preconditions`` / ``steps`` 是给
    人看的前置条件与调用步骤，也会写进 spec.notes。
    """

    id: str
    slug: str
    rule_no: str
    kind: _CASE_KIND
    title: str
    preconditions: str
    steps: list[str] = Field(default_factory=list)
    linked_endpoints: list[str] = Field(default_factory=list)
    spec: dict[str, Any] = Field(default_factory=dict)


def _load_requirement_service() -> ModuleType:
    """懒加载第 1 步的 requirement_service；未就绪时报 NOT_IMPLEMENTED。"""
    global _REQUIREMENT_SERVICE
    if _REQUIREMENT_SERVICE is None:
        try:
            from qaw.core import requirement_service
        except ImportError:
            _REQUIREMENT_SERVICE = False
        else:
            _REQUIREMENT_SERVICE = requirement_service
    if _REQUIREMENT_SERVICE is False:
        raise QawError(
            "NOT_IMPLEMENTED",
            "需求服务尚未就绪：qaw/core/requirement_service.py 仍在实现中，请等待第 1 步交付后再生成用例",
        )
    return _REQUIREMENT_SERVICE


def load_requirement(project_root: str | Path, slug: str) -> Any:
    """取需求文档对象（RequirementDoc），解析归 requirement_service。"""
    service = _load_requirement_service()
    return service.get_requirement(str(project_root), slug)


def _rule_text(rule: Any, *names: str) -> str:
    for name in names:
        value = getattr(rule, name, "") or ""
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _rule_endpoints(rule: Any) -> list[str]:
    value = getattr(rule, "linked_endpoints", None) or []
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [str(item).strip() for item in value if str(item).strip()]


def _snake(text: str) -> str:
    """转合法的小写 snake 片段：驼峰拆分、非字母数字变下划线。"""
    if not text:
        return ""
    spaced = _CAMEL_BOUNDARY.sub(" ", text)
    lowered = _NON_SLUG.sub("_", spaced.lower()).strip("_")
    return re.sub(r"_+", "_", lowered)


def _slug_tokens(condition: str, expected: str, endpoints: list[str]) -> list[str]:
    """从规则文本确定性提取函数名 token：先中文关键词，后 ASCII 词。"""
    tokens: list[str] = []
    haystack = f"{condition} {expected}"
    for chinese, slug in _KEYWORD_SLUG_MAP:
        if chinese in haystack and slug not in tokens:
            tokens.append(slug)
    ascii_text = f"{condition} {expected} {' '.join(endpoints)}"
    for word in _snake(ascii_text).split("_"):
        if word and word not in tokens and not word.isdigit():
            tokens.append(word)
    return tokens[:3]


def _rule_no_num(rule_no: str) -> str:
    """规则编号归一化为数字部分：R1 -> 1、1 -> 1，供用例 id 与函数名使用。"""
    text = (rule_no or "").strip()
    match = re.fullmatch(r"[Rr](\d+)", text)
    if match:
        return match.group(1)
    if text.isdigit():
        return text
    return _snake(text) or "0"


def _case_id(slug: str, rule_no: str, seq: int) -> str:
    return f"{slug}-r{_rule_no_num(rule_no)}-{seq}"


def _target_file(slug: str) -> str:
    return f"tests/requirements/test_{_snake(slug) or 'requirement'}.py"


def _function_name(slug: str, rule_no: str, kind: _CASE_KIND, tokens: list[str]) -> str:
    base = "_".join(tokens) or "rule"
    if len(base) > 30:
        base = base[:30].rstrip("_")
    suffix = "ok" if kind == "positive" else "edge"
    return f"test_{_snake(slug) or 'requirement'}_{base}_r{_rule_no_num(str(rule_no))}_{suffix}"


def _detect_boundary(rule: Any) -> str | None:
    """判断规则是否带边界/枚举信号，返回信号 key；无信号返回 None。"""
    boundary = _rule_text(rule, "boundary")
    haystack = " ".join(
        [
            _rule_text(rule, "condition"),
            _rule_text(rule, "expected"),
            _rule_text(rule, "case_hint"),
            boundary,
        ]
    )
    for key, keywords, _assertion, _sentinel in _BOUNDARY_SIGNALS:
        if any(keyword in haystack for keyword in keywords):
            return key
    if boundary:
        return "boundary"
    for endpoint in _rule_endpoints(rule):
        if "?" in endpoint or "=" in endpoint:
            return "query"
    return None


def _parse_endpoint(endpoint: str) -> tuple[str, str, dict[str, str]]:
    """拆 'GET /pet/findByStatus?status=available' 为方法/路径/查询参数。"""
    text = (endpoint or "").strip()
    method = "GET"
    rest = text
    parts = text.split(None, 1)
    if len(parts) == 2 and parts[0].isalpha() and parts[0].isupper():
        method, rest = parts[0], parts[1]
    path, _, query = rest.partition("?")
    params: dict[str, str] = {}
    for pair in query.split("&"):
        if not pair:
            continue
        key, _, value = pair.partition("=")
        if key.strip():
            params[key.strip()] = value.strip()
    return method, path.strip(), params


def _endpoint_call_name(endpoint: str) -> tuple[str, str]:
    """由关联接口派生占位 service 调用的模块与函数名（需人工确认）。"""
    _method, path, _params = _parse_endpoint(endpoint)
    segments = [seg for seg in path.split("/") if seg and not seg.startswith("{")]
    resource = _snake(segments[0]) if segments else "generated"
    action = _snake(segments[-1]) if segments else "call"
    module = f"services.{resource}.{resource.title().replace('_', '')}Service"
    return module, action or "call"


def _singular(word: str) -> str:
    """去尾部复数 s：pets -> pet、tags -> tag；status/class 等不动。"""
    if len(word) > 2 and word.endswith("s") and not word.endswith(("ss", "us")):
        return word[:-1]
    return word


def _match_tokens(text: str) -> set[str]:
    """切词元：拆 camelCase，下划线/连字符/斜杠等转分隔，全小写，去尾部复数 s。

    ``findByTags`` -> ``{find, by, tag}``；``find_pets_by_tag`` ->
    ``{find, pet, by, tag}``；``status`` 保持 ``{status}``。
    """
    spaced = _CAMEL_BOUNDARY.sub(" ", text or "")
    tokens: set[str] = set()
    for word in re.split(r"[^a-z0-9]+", spaced.lower()):
        if word:
            tokens.add(_singular(word))
    return tokens


def _token_match_score(path_tokens: set[str], capability_tokens: set[str]) -> float:
    """词元重合度：路径词元落在能力词元集合里的比例；1.0 表示全部命中。"""
    if not path_tokens:
        return 0.0
    return len(path_tokens & capability_tokens) / len(path_tokens)


def _token_jaccard(left: set[str], right: set[str]) -> float:
    """Jaccard 相似度：同分排序用，越贴近能力名本身分越高。"""
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _endpoint_path_tokens(endpoint: str) -> set[str]:
    """接口路径词元：最后一段 + 路径参数（如 ``{petId}``）的词元。

    ``GET /v2/pet/findByTags`` -> ``{find, by, tag}``；
    ``GET /v2/pet/{petId}`` -> ``{pet, id}``（最后一段 pet + 参数 petId）。
    """
    _method, path, _params = _parse_endpoint(endpoint)
    segments = [seg for seg in path.split("/") if seg]
    tokens: set[str] = set()
    for seg in segments:
        if seg.startswith("{") and seg.endswith("}"):
            tokens |= _match_tokens(seg[1:-1])
    last = next((seg for seg in reversed(segments) if not seg.startswith("{")), "")
    if last:
        tokens |= _match_tokens(last)
    return tokens


def _best_capability_match(
    path_tokens: set[str],
    capabilities: list[Any],
) -> tuple[Any, float] | None:
    """在已登记能力里找词元匹配最好的一个。

    只有路径词元全部落在能力词元集合里（重合度 1.0）才算匹配；多个
    候选时取重合度最高者，同分取 Jaccard 最高、词元最少、模块名/
    符号名字典序最小者（确定性）。无匹配返回 None。
    """
    ranked: list[tuple[float, float, int, str, str, Any]] = []
    for capability in capabilities:
        cap_tokens = _match_tokens(capability.symbol_name or "")
        score = _token_match_score(path_tokens, cap_tokens)
        if score < 1.0:
            continue
        ranked.append(
            (
                -score,
                -_token_jaccard(path_tokens, cap_tokens),
                len(cap_tokens),
                capability.module_name or "",
                capability.symbol_name or "",
                capability,
            )
        )
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[:5])
    best = ranked[0]
    return best[5], -best[0]


_PARAM_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*([^=,]+?))?\s*(?:=\s*(.+))?$")


def _parse_signature_params(signature: str) -> list[tuple[str, str]]:
    """解析能力签名 ``(tag: str, pet_id: int = 1)`` 为 [(参数名, 类型名)]。

    跳过 ``*args`` / ``**kwargs`` 与 ``self`` / ``cls``；无类型时
    类型名为空字符串。
    """
    text = (signature or "").strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    params: list[tuple[str, str]] = []
    for part in text.split(","):
        part = part.strip()
        if not part or part.startswith("*"):
            continue
        match = _PARAM_RE.match(part)
        if not match:
            continue
        name, type_name = match.group(1), (match.group(2) or "").strip()
        if name in {"self", "cls"}:
            continue
        params.append((name, type_name))
    return params


def _default_value_for_type(type_name: str) -> Any:
    """按类型给合理默认值：str -> 'test'，int -> 1，float -> 1.0，bool -> True。"""
    base = (type_name or "").strip().lower()
    if base in {"int", "integer"}:
        return 1
    if base in {"float", "number"}:
        return 1.0
    if base in {"bool", "boolean"}:
        return True
    return "test"


def _coerce_example(value: str, type_name: str) -> Any:
    """把规则文本/查询参数里的示例值按能力参数类型转换，转换失败回默认值。"""
    base = (type_name or "").strip().lower()
    if base in {"int", "integer"}:
        try:
            return int(value)
        except ValueError:
            return 1
    if base in {"float", "number"}:
        try:
            return float(value)
        except ValueError:
            return 1.0
    if base in {"bool", "boolean"}:
        return value.strip().lower() in {"true", "1", "yes"}
    return value


def _lookup_param_value(
    name: str,
    type_name: str,
    endpoint_params: dict[str, str],
    rule_text: str,
    *,
    single_param: bool,
) -> Any:
    """给一个能力参数找值：接口查询参数 > 规则文本示例值 > 类型默认值。

    查询参数按参数名匹配，复数形式也认（``tags`` 认 ``tag``）；
    规则文本认 ``<参数名>=<值>`` 与单参数时的 ``如 <值>``（如条件里
    提到 friendly 就用它）。
    """
    for key, raw in endpoint_params.items():
        if key == name or _singular(key) == _singular(name):
            return _coerce_example(raw, type_name)
    match = re.search(rf"{re.escape(name)}\s*[=＝:：]\s*[\"'“‘]?([A-Za-z0-9_.\-]+)", rule_text)
    if match:
        return _coerce_example(match.group(1), type_name)
    if single_param:
        match = re.search(r"如\s*[\"'“‘]?([A-Za-z0-9_.\-]+)", rule_text)
        if match:
            return _coerce_example(match.group(1), type_name)
    return _default_value_for_type(type_name)


def _matched_call_args(
    capability: Any,
    rule: Any,
    endpoint_params: dict[str, str],
) -> dict[str, Any]:
    """按能力签名的参数名填值，返回渲染用的 args。"""
    params = _parse_signature_params(capability.signature or "")
    rule_text = " ".join(
        [
            _rule_text(rule, "condition"),
            _rule_text(rule, "expected"),
            _rule_text(rule, "case_hint"),
        ]
    )
    return {
        name: _lookup_param_value(
            name,
            type_name,
            endpoint_params,
            rule_text,
            single_param=len(params) == 1,
        )
        for name, type_name in params
    }


def _find_importing_file(
    project_root: str | Path,
    module_name: str,
    symbol: str,
) -> str | None:
    """在项目 ``tests`` 下找已 ``from <module> import <symbol>`` 的用例文件。

    返回项目内相对路径（如 ``tests/test_petstore.py``）；找不到返回 None。
    按路径排序扫描，结果确定。
    """
    tests_dir = Path(project_root) / "tests"
    if not tests_dir.is_dir():
        return None
    for path in sorted(tests_dir.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == module_name
                and any(alias.name == symbol for alias in node.names)
            ):
                return path.relative_to(Path(project_root)).as_posix()
    return None


@dataclass
class _ResolvedCall:
    """能力解析结果：渲染用的调用、参数、是否占位、匹配全名与目标文件。"""

    capability: str
    args: dict[str, Any]
    is_placeholder: bool
    matched_full_name: str | None = None
    target_file: str | None = None


def _resolve_capability(
    rule: Any,
    *,
    conn: sqlite3.Connection | None,
    project_id: str | None,
    project_root: str | Path | None,
) -> _ResolvedCall:
    """优先用能力目录已登记的能力，否则用关联接口派生占位调用。

    匹配是词元归一化匹配：接口路径词元全部落在能力名词元集合里才算
    匹配（``findByTags`` 匹配 ``find_pets_by_tag``，``findByStatus``
    不匹配）。匹配成功时 ``capability`` 写裸符号名（如
    ``find_pets_by_tag``），``args`` 按能力签名参数名填值；随后扫描
    项目 ``tests`` 下已引入该符号的既有用例文件，找到就定为目标文件，
    这样渲染出的裸调用在该文件里已有导入，ruff 能过。占位调用一定在
    notes 里写明“需人工确认调用方式”，绝不冒充已登记的能力。
    """
    endpoints = _rule_endpoints(rule)
    _method, _path, params = _parse_endpoint(endpoints[0]) if endpoints else ("GET", "", {})
    if conn is not None and project_id:
        from qaw.core import catalog_service

        capabilities = catalog_service.list_capabilities(conn, project_id)
        for endpoint in endpoints:
            path_tokens = _endpoint_path_tokens(endpoint)
            matched = _best_capability_match(path_tokens, capabilities)
            if matched is None:
                continue
            capability, _score = matched
            _m, _p, endpoint_params = _parse_endpoint(endpoint)
            args = _matched_call_args(capability, rule, endpoint_params)
            full_name = f"{capability.module_name}.{capability.symbol_name}"
            target_file = None
            if project_root is not None:
                target_file = _find_importing_file(
                    project_root, capability.module_name, capability.symbol_name
                )
            return _ResolvedCall(
                capability=capability.symbol_name,
                args=args,
                is_placeholder=False,
                matched_full_name=full_name,
                target_file=target_file,
            )
    if endpoints:
        module, action = _endpoint_call_name(endpoints[0])
        return _ResolvedCall(
            capability=f"{module}.{action}",
            args=dict(params),
            is_placeholder=True,
        )
    return _ResolvedCall(
        capability="services.generated.GeneratedService.call",
        args=dict(params),
        is_placeholder=True,
    )


def _first_query_param(
    conn: sqlite3.Connection | None,
    project_id: str | None,
    endpoints: list[str],
) -> str | None:
    """取关联接口的第一个查询参数名（按 endpoints 表最新快照）。

    正向用例无参数时（如占位调用 args 为空），边界用例没有可打哨兵的
    参数名；此时按 (method, path) 查接口快照，把第一个 query 参数名
    交给 _boundary_args，让哨兵有地方落。查不到时返回 None。
    """
    if conn is None or not project_id or not endpoints:
        return None
    method, path, _params = _parse_endpoint(endpoints[0])
    try:
        row = conn.execute(
            """SELECT request_schema FROM endpoints
               WHERE project_id = ? AND method = ? AND path = ?
               ORDER BY rowid DESC LIMIT 1""",
            (project_id, method, path),
        ).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    try:
        schema = json.loads(row["request_schema"] or "{}")
    except (ValueError, TypeError):
        return None
    query = schema.get("query") if isinstance(schema, dict) else None
    properties = query.get("properties") if isinstance(query, dict) else None
    if not isinstance(properties, dict) or not properties:
        return None
    return min(properties)


def _boundary_args(
    args: dict[str, Any],
    signal: str,
    first_param: str | None = None,
) -> dict[str, Any]:
    """边界用例的参数：有关联接口查询参数时，给第一个参数打哨兵值。

    哨兵值为空字符串时也照常打上去（“空值”信号本身就是传空值）；
    只有未定义哨兵的信号（exceed/less/equal/enum/query 等）才保留原值。
    正向用例无参数时，first_param 给出时把哨兵打到该参数上，否则
    边界用例与正向无区别，返回空参数。
    """
    entry = _BOUNDARY_BY_KEY.get(signal)
    if entry is None:
        return dict(args)
    sentinel = entry[3]
    if not sentinel and signal != "empty":
        return dict(args)
    if args:
        first_key = min(args)
        return {**args, first_key: sentinel}
    if first_param:
        return {first_param: sentinel}
    return {}


def _build_case(
    slug: str,
    rule: Any,
    rule_index: int,
    *,
    kind: _CASE_KIND,
    signal: str | None,
    conn: sqlite3.Connection | None,
    project_id: str | None,
    project_root: str | Path,
) -> RequirementCase:
    condition = _rule_text(rule, "condition") or "满足业务规则"
    expected = _rule_text(rule, "expected") or "返回符合预期的结果"
    hint = _rule_text(rule, "case_hint")
    boundary = _rule_text(rule, "boundary")
    endpoints = _rule_endpoints(rule)
    rule_no = str(getattr(rule, "no", "") or "").strip() or str(rule_index + 1)
    tokens = _slug_tokens(condition, expected, endpoints)
    resolved = _resolve_capability(rule, conn=conn, project_id=project_id, project_root=project_root)
    capability, args, is_placeholder = resolved.capability, resolved.args, resolved.is_placeholder

    if kind == "positive":
        case_id = _case_id(slug, rule_no, 1)
        title = f"{condition}应符合预期"
        assertion = _POSITIVE_ASSERTION
        preconditions = f"满足条件：{condition}"
        call_args = dict(args)
        expected_text = expected
    else:
        case_id = _case_id(slug, rule_no, 2)
        label = _BOUNDARY_LABELS.get(signal or "boundary", "边界条件")
        detail = boundary or condition
        title = f"{condition}（边界：{label}）应符合预期"
        assertion = _BOUNDARY_BY_KEY.get(signal or "", ("", (), _POSITIVE_ASSERTION, ""))[2]
        preconditions = f"满足边界条件：{detail}"
        call_args = _boundary_args(
            args,
            signal or "boundary",
            first_param=_first_query_param(conn, project_id, endpoints) if not args else None,
        )
        expected_text = {
            "empty": "返回空结果",
            "not_found": "返回空结果或未找到提示",
            "invalid": "返回空结果或错误提示",
        }.get(signal or "", expected)

    steps = [f"准备输入数据：{condition if kind == 'positive' else (boundary or condition)}"]
    if hint:
        steps.append(f"用例提示：{hint}")
    if endpoints:
        steps.append(f"调用关联接口：{endpoints[0]}")
    else:
        steps.append("调用被测能力")
    steps.append(f"检查返回结果：{expected_text}")

    notes_lines = [
        f"来源：需求 {slug} / 用例 {case_id}",
        f"前置条件：{preconditions}",
        "调用步骤：" + "；".join(f"{index + 1}. {step}" for index, step in enumerate(steps)),
    ]
    if endpoints:
        notes_lines.append("关联接口：" + "；".join(endpoints))
    if resolved.matched_full_name:
        notes_lines.append(f"已匹配能力目录：{resolved.matched_full_name}")
        if resolved.target_file is None:
            notes_lines.append("目标文件尚未引入该能力，需人工确认调用方式")
    elif is_placeholder:
        notes_lines.append("需人工确认调用方式（占位调用，未在能力目录中登记）")
        notes_lines.append(f"缺失能力：{capability}")
    notes = "\n".join(notes_lines)

    spec: dict[str, Any] = {
        "target_file": resolved.target_file or _target_file(slug),
        "function_name": _function_name(slug, rule_no, kind, tokens),
        "title": title[:120],
        "expected": expected_text,
        "notes": notes,
        "markers": ["generated"],
        "fixtures": [],
        "setup_calls": [],
        "action_call": {
            "assign_to": "data",
            "capability": capability,
            "args": call_args,
            "expect_mode": "ok",
        },
        "assertions": [{"expr": assertion[0], "message": assertion[1]}],
    }
    if is_placeholder:
        # 无能力登记时不产生不可运行的占位调用：旧实现把派生的点分式调用
        # 原样写进用例体，渲染后文件里无对应 import，ruff 报 F821，草案
        # 永远过不了门禁。改生成 pytest.skip 调用：门禁可过，缺口以跳过
        # 原因 + notes 里的“缺失能力”可见，执行结果为 skipped 而非失败。
        # 跳过原因写在调用里而不用 @pytest.mark.skip 修饰符：CaseDraftSpec
        # 没有 skip 原因字段，且 marker 会原样进导出的自动化测试工程，
        # 那里的调用是真实 HTTP 调用，不应被跳过。
        spec["action_call"] = {
            "assign_to": "data",
            "capability": "pytest.skip",
            "args": {"reason": f"需人工确认调用方式：{capability}（未在能力目录中登记）"},
            "expect_mode": "ok",
        }
        spec["notes"] = (
            notes
            + f"\n未生成可运行调用：缺失能力 {capability}，用例执行时跳过（pytest.skip），"
            "待人工确认调用方式后改写"
        )
    # 生成期安全网：任何非法 spec（非法 expr、非法函数名等）都不落地，
    # 直接报错而不是生成一条过不了校验的用例。
    draft_service._validate_spec("pytest_case", spec)
    return RequirementCase(
        id=case_id,
        slug=slug,
        rule_no=rule_no,
        kind=kind,
        title=spec["title"],
        preconditions=preconditions,
        steps=steps,
        linked_endpoints=endpoints,
        spec=spec,
    )


def generate_cases(
    project_root: str | Path,
    slug: str,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str | None = None,
) -> list[RequirementCase]:
    """按规则逐条确定性生成用例：每规则至少 1 条正向用例。

    边界/枚举信号（规则的 boundary 字段、条件/预期/提示文本中的
    “为空/不存在/非法/超过/小于/等于/枚举值”等，或关联接口含查询参数）
    额外生成 1 条边界用例。同一文档每次生成同一批用例（id 与 spec 稳定）。
    ``conn`` / ``project_id`` 传入时优先匹配能力目录已登记的能力，
    否则不产生不可运行的占位调用：该用例的 action 为
    ``pytest.skip(reason="需人工确认调用方式：<缺失能力>")``，门禁可过，
    缺口以跳过原因与 notes 里的“缺失能力”可见。

    生成入口先严格校验需求文档格式（与 ``specs_from_requirement``
    的接口测试工程导出路径同一调用）：格式漂移时直接拒绝并返回中文
    错误，不生成一半才报错。
    """
    service = _load_requirement_service()
    service.validate_requirement_or_raise(project_root, slug)
    doc = load_requirement(project_root, slug)
    rules = list(getattr(doc, "rules", None) or [])
    cases: list[RequirementCase] = []
    for index, rule in enumerate(rules):
        cases.append(
            _build_case(
                slug,
                rule,
                index,
                kind="positive",
                signal=None,
                conn=conn,
                project_id=project_id,
                project_root=project_root,
            )
        )
        signal = _detect_boundary(rule)
        if signal is not None:
            cases.append(
                _build_case(
                    slug,
                    rule,
                    index,
                    kind="boundary",
                    signal=signal,
                    conn=conn,
                    project_id=project_id,
                    project_root=project_root,
                )
            )
    return cases


def _normalized_spec(spec: dict[str, Any]) -> dict[str, Any]:
    return CaseDraftSpec.model_validate(spec).model_dump(mode="json")


def _find_existing_draft(
    conn: sqlite3.Connection,
    project_id: str,
    slug: str,
    case_id: str,
    spec: dict[str, Any],
) -> str | None:
    """幂等查找：同用例 id 且同 spec 的草案已存在时返回其 draft_id。

    按草案 spec.notes 里的“来源：需求 <slug> / 用例 <case_id>”标记
    定位，再全量比对 spec：文档改过导致 spec 变化时不复用旧草案。
    """
    marker = f"来源：需求 {slug} / 用例 {case_id}"
    wanted = _normalized_spec(spec)
    rows = conn.execute(
        "SELECT id, spec_json FROM drafts WHERE project_id = ? AND draft_type = 'pytest_case'",
        (project_id,),
    ).fetchall()
    for row in rows:
        try:
            stored = json.loads(row["spec_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if marker not in str(stored.get("notes", "")):
            continue
        try:
            if _normalized_spec(stored) == wanted:
                return str(row["id"])
        except Exception:  # noqa: BLE001, S112 - 脏 spec 行跳过，不阻断提交
            continue
    return None


def submit_cases_as_drafts(
    conn: sqlite3.Connection,
    project_id: str,
    project_root: str | Path,
    slug: str,
    case_ids: list[str],
    operator: str = "local",
) -> list[str]:
    """把选中的用例逐条提交为 pytest_case 草案，返回 draft_id 列表。

    内部先 ``generate_cases`` 再按 case_id 过滤，不依赖数据库存中间态；
    已存在同 spec 草案的用例跳过并返回原 draft_id（幂等）。
    草案只进入 editing 状态，后续确认 / 渲染 / 门禁 / 采纳仍走现有流程。
    """
    wanted_ids = list(dict.fromkeys(case_ids))
    cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
    by_id = {case.id: case for case in cases}
    missing = [case_id for case_id in wanted_ids if case_id not in by_id]
    if missing:
        raise QawError(
            NOT_FOUND,
            f"需求 {slug} 下不存在用例: {', '.join(missing)}，请先重新生成",
            {"slug": slug, "missing": missing},
        )
    draft_ids: list[str] = []
    for case_id in wanted_ids:
        case = by_id[case_id]
        spec = {key: case.spec[key] for key in _CASE_SPEC_FIELDS if key in case.spec}
        existing = _find_existing_draft(conn, project_id, slug, case_id, spec)
        if existing is not None:
            draft_ids.append(existing)
            continue
        draft = draft_service.submit_draft(
            conn,
            project_id,
            draft_type="pytest_case",
            spec=spec,
            created_by=operator,
        )
        draft_ids.append(draft.id)
    return draft_ids


def _safe_filename_slug(slug: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", slug.strip()) or "requirement"


def export_cases(
    project_root: str | Path,
    slug: str,
    fmt: str,
    *,
    conn: sqlite3.Connection | None = None,
    project_id: str | None = None,
) -> tuple[str, str]:
    """导出用例：Markdown / JSON / CSV。纯读操作，不写仓库。"""
    if fmt not in {"markdown", "json", "csv"}:
        raise QawError(
            VALIDATION_ERROR,
            f"导出格式无效: {fmt}，合法值: markdown / json / csv",
            {"fmt": fmt},
        )
    doc = load_requirement(project_root, slug)
    title = str(getattr(doc, "title", "") or "").strip() or slug
    status = str(getattr(doc, "status", "") or "").strip()
    version = str(getattr(doc, "version", "") or "").strip()
    cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
    safe_slug = _safe_filename_slug(slug)
    if fmt == "markdown":
        return f"requirement_{safe_slug}_cases.md", _render_markdown(slug, title, status, version, cases)
    if fmt == "json":
        payload = {
            "requirement": {
                "slug": slug,
                "title": title,
                "status": status,
                "version": version,
            },
            "cases": [case.model_dump(mode="json") for case in cases],
        }
        return (
            f"requirement_{safe_slug}_cases.json",
            json.dumps(payload, ensure_ascii=False, indent=2),
        )
    return f"requirement_{safe_slug}_cases.csv", _render_csv(cases)


def _render_markdown(
    slug: str,
    title: str,
    status: str,
    version: str,
    cases: list[RequirementCase],
) -> str:
    lines = [f"# {title}", "", f"需求：{slug}"]
    meta = "；".join(
        part for part in (f"状态：{status}" if status else "", f"版本：{version}" if version else "") if part
    )
    if meta:
        lines.append(meta)
    lines.append("")
    lines.append("## 用例清单")
    lines.append("")
    lines.append("| 用例 | 规则 | 类型 | 关联接口 |")
    lines.append("| --- | --- | --- | --- |")
    for case in cases:
        kind = "正向" if case.kind == "positive" else "边界"
        endpoints = "；".join(case.linked_endpoints) or "-"
        lines.append(f"| {case.title} | {case.rule_no} | {kind} | {endpoints} |")
    for case in cases:
        lines.append("")
        lines.append(f"## {case.title}")
        lines.append("")
        lines.append(f"- 用例 ID：{case.id}")
        lines.append(f"- 规则编号：{case.rule_no}")
        lines.append(f"- 类型：{'正向' if case.kind == 'positive' else '边界'}")
        lines.append(f"- 前置条件：{case.preconditions}")
        lines.append("- 调用步骤：")
        for index, step in enumerate(case.steps, start=1):
            lines.append(f"  {index}. {step}")
        lines.append("- 断言：")
        for assertion in case.spec.get("assertions", []):
            lines.append(f"  - `{assertion.get('expr', '')}` — {assertion.get('message', '')}")
        action = case.spec.get("action_call", {})
        lines.append(f"- 调用：{action.get('capability', '')}（参数：{action.get('args', {})}）")
        if case.linked_endpoints:
            lines.append("- 关联接口：" + "；".join(case.linked_endpoints))
    lines.append("")
    return "\n".join(lines)


def _render_csv(cases: list[RequirementCase]) -> str:
    """CSV 导出：方案 §6.3 的 6 列（用例 id、标题、规则、关联接口、断言、状态）。

    “状态”取用例类型：正向 / 边界。
    """
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["用例 id", "标题", "规则", "关联接口", "断言", "状态"])
    for case in cases:
        assertions = "; ".join(
            f"{item.get('expr', '')}（{item.get('message', '')}）" for item in case.spec.get("assertions", [])
        )
        writer.writerow(
            [
                case.id,
                case.title,
                f"{case.rule_no}",
                "; ".join(case.linked_endpoints),
                assertions,
                "正向" if case.kind == "positive" else "边界",
            ]
        )
    return buffer.getvalue()
