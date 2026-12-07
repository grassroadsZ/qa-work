"""业务需求文档服务：需求不落库，一切皆文档。

单一事实来源是挂载项目下的 ``.qaw/requirements/<slug>/index.md``，
每个需求一个文件夹，跟随项目仓库走 Git。文件格式为 YAML
frontmatter + 固定小节（背景 / 业务目标 / 适用范围 / 业务规则表），
见 ``docs`` 里的需求文档规范。

解析与生成共用同一套读写函数（``_render`` / ``_parse``），保证
“写出 → 读回”完全一致：写出的文件再读回，字段与规则表内容不变。

导入数据库只是快照（见 ``import_requirements``）：文档仍是事实来源，
导入按 id 幂等 upsert；建表语句只在导入实现里执行，不动
``qaw/db/schema.sql`` 的基线建表逻辑。
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError

RequirementStatus = Literal["draft", "reviewing", "approved", "deprecated"]
RulePriority = Literal["high", "medium", "low"]

_STATUSES = ("draft", "reviewing", "approved", "deprecated")
_PRIORITIES = ("high", "medium", "low")
_REQUIREMENTS_DIRNAME = ".qaw/requirements"
_SECTION_TITLES = ("背景", "业务目标", "适用范围", "业务规则")
_RULE_TABLE_HEADER = ("编号", "条件/输入", "预期行为/输出", "优先级", "关联接口", "用例提示", "边界/枚举说明")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_RULE_NO_RE = re.compile(r"^R\d+$")
_ENDPOINT_RE = re.compile(r"^[A-Z]+ \S+$")
_SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")


class RuleOut(BaseModel):
    """业务规则表中的一行：编号固定为 R1、R2……按表内顺序连续编号。"""

    no: str
    condition: str
    expected: str
    priority: RulePriority = "medium"
    linked_endpoints: list[str] = Field(default_factory=list)
    case_hint: str = ""
    boundary: str = ""


class RequirementDoc(BaseModel):
    """需求文档的内存表示：slug 即目录名，与 frontmatter 的 id 同名。"""

    slug: str
    id: str
    title: str
    status: RequirementStatus = "draft"
    version: int = 1
    owner: str = "local"
    linked_endpoints: list[str] = Field(default_factory=list)
    related_requirements: list[str] = Field(default_factory=list)
    background: str = ""
    goal: str = ""
    scope: str = ""
    rules: list[RuleOut] = Field(default_factory=list)
    path: str = ""


def _now() -> str:
    return datetime.now(UTC).isoformat()


# ---------------------------------------------------------------------------
# 路径与 slug
# ---------------------------------------------------------------------------


def requirements_dir(project_root: Path | str) -> Path:
    """返回项目下需求文档的根目录（不存在时不自动创建）。"""
    return Path(project_root) / _REQUIREMENTS_DIRNAME


def _doc_path(project_root: Path | str, slug: str) -> Path:
    return requirements_dir(project_root) / slug / "index.md"


def _validate_slug(slug: str) -> str:
    value = (slug or "").strip()
    if not _SLUG_RE.match(value):
        raise QawError(
            VALIDATION_ERROR,
            f"需求 slug 格式不正确（只允许小写字母、数字、中划线）: {slug}",
            {"slug": slug},
        )
    return value


def _slugify(text: str) -> str:
    lowered = (text or "").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    return re.sub(r"-{2,}", "-", slug)


def _new_slug(project_root: Path | str, title: str) -> str:
    """由标题派生 slug：`req-` 前缀 + 标题转写；标题无拉丁字符时用随机后缀。"""
    base = _slugify(title)
    if not base:
        base = uuid.uuid4().hex[:8]
    slug = base if base.startswith("req-") else f"req-{base}"
    candidate = slug
    suffix = 2
    while _doc_path(project_root, candidate).exists():
        candidate = f"{slug}-{suffix}"
        suffix += 1
    return candidate


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------


def _validate_status(status: str) -> RequirementStatus:
    if status not in _STATUSES:
        raise QawError(
            VALIDATION_ERROR,
            f"需求状态必须是以下值之一: {', '.join(_STATUSES)}",
            {"status": status},
        )
    return status  # type: ignore[return-value]


def _parse_endpoint_ref(ref: str) -> tuple[str, str]:
    """校验 `METHOD /path` 写法，返回 (method, path)。"""
    value = (ref or "").strip()
    if not _ENDPOINT_RE.match(value):
        raise QawError(
            VALIDATION_ERROR,
            f"关联接口格式不正确，应为 'METHOD /path'，如 'GET /pet/findByStatus': {ref}",
            {"linked_endpoint": ref},
        )
    method, _, path = value.partition(" ")
    return method, path


def _clean_endpoint_list(raw: Any, *, field: str) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
        raise QawError(
            VALIDATION_ERROR,
            f"{field} 必须是字符串列表",
            {"field": field},
        )
    cleaned = [str(item).strip() for item in raw if str(item).strip()]
    for ref in cleaned:
        _parse_endpoint_ref(ref)
    return cleaned


def _clean_str_list(raw: Any, *, field: str) -> list[str]:
    """只要求字符串列表的宽松校验（用于 related_requirements 这类 slug 列表）。"""
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
        raise QawError(
            VALIDATION_ERROR,
            f"{field} 必须是字符串列表",
            {"field": field},
        )
    return [str(item).strip() for item in raw if str(item).strip()]


def _clean_rule(data: Any, no: str) -> RuleOut:
    if not isinstance(data, dict):
        raise QawError(VALIDATION_ERROR, "业务规则必须是对象", {"rule": data})
    condition = str(data.get("condition") or "").strip()
    expected = str(data.get("expected") or "").strip()
    if not condition:
        raise QawError(VALIDATION_ERROR, "业务规则条件不能为空", {"rule_no": no})
    if not expected:
        raise QawError(VALIDATION_ERROR, "业务规则预期行为不能为空", {"rule_no": no})
    priority = str(data.get("priority") or "medium").strip().lower()
    if priority not in _PRIORITIES:
        raise QawError(
            VALIDATION_ERROR,
            f"业务规则优先级必须是以下值之一: {', '.join(_PRIORITIES)}",
            {"rule_no": no, "priority": priority},
        )
    return RuleOut(
        no=no,
        condition=condition,
        expected=expected,
        priority=priority,  # type: ignore[arg-type]
        linked_endpoints=_clean_endpoint_list(data.get("linked_endpoints"), field="linked_endpoints"),
        case_hint=str(data.get("case_hint") or "").strip(),
        boundary=str(data.get("boundary") or "").strip(),
    )


def _union_endpoints(rules: list[RuleOut]) -> list[str]:
    seen: list[str] = []
    for rule in rules:
        for ref in rule.linked_endpoints:
            if ref not in seen:
                seen.append(ref)
    return seen


# ---------------------------------------------------------------------------
# Markdown 表格单元格转义
# ---------------------------------------------------------------------------


def _escape_cell(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r", "")
        .replace("\n", "<br>")
    )


def _split_row(line: str) -> list[str]:
    """按未转义的 `|` 切分表格行，返回去转义后的单元格。"""
    text = line.strip().removeprefix("|")
    cells: list[str] = []
    buf: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] in {"|", "\\"}:
            buf.append(text[index + 1])
            index += 2
            continue
        if char == "|":
            cells.append("".join(buf))
            buf = []
            index += 1
            continue
        buf.append(char)
        index += 1
    cells.append("".join(buf))
    # 行尾分隔符会多出一个空单元格，去掉恰好一个。
    if cells and cells[-1] == "":
        cells.pop()
    return [cell.strip().replace("<br>", "\n") for cell in cells]


# ---------------------------------------------------------------------------
# 渲染与解析（共用同一套格式，保证写出 → 读回一致）
# ---------------------------------------------------------------------------


def _render(doc: RequirementDoc) -> str:
    frontmatter = {
        "id": doc.id,
        "title": doc.title,
        "status": doc.status,
        "version": doc.version,
        "owner": doc.owner,
        "linked_endpoints": doc.linked_endpoints,
        "related_requirements": doc.related_requirements,
    }
    fm_text = yaml.safe_dump(
        frontmatter, allow_unicode=True, sort_keys=False, default_flow_style=False
    ).rstrip("\n")
    lines = ["---", fm_text, "---", "", f"# {doc.title}", ""]
    for title, body in (
        ("背景", doc.background),
        ("业务目标", doc.goal),
        ("适用范围", doc.scope),
    ):
        lines.append(f"## {title}")
        lines.append(body.strip())
        lines.append("")
    lines.append("## 业务规则")
    lines.append("")
    lines.append("| " + " | ".join(_RULE_TABLE_HEADER) + " |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for rule in doc.rules:
        cells = [
            rule.no,
            rule.condition,
            rule.expected,
            rule.priority,
            ", ".join(rule.linked_endpoints),
            rule.case_hint,
            rule.boundary,
        ]
        lines.append("| " + " | ".join(_escape_cell(cell) for cell in cells) + " |")
    return "\n".join(lines) + "\n"


def _split_frontmatter(text: str, slug: str) -> tuple[dict[str, Any], str]:
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档缺少 frontmatter（文件须以 --- 开头）: {slug}",
            {"slug": slug},
        )
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档 frontmatter 未闭合（缺少结尾 ---）: {slug}",
            {"slug": slug},
        )
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档 frontmatter 解析失败: {slug}（{exc}）",
            {"slug": slug},
        ) from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档 frontmatter 必须是键值对: {slug}",
            {"slug": slug},
        )
    return data, "\n".join(lines[end + 1 :])


def _split_sections(body: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
        elif line.startswith("# "):
            current = None
        elif current is not None:
            sections[current].append(line)
    return sections


def _parse_rules(section_lines: list[str], slug: str) -> list[RuleOut]:
    rows = [line for line in section_lines if line.strip().startswith("|")]
    if not rows:
        return []
    rules: list[RuleOut] = []
    for line in rows[1:]:  # 跳过表头
        cells = _split_row(line)
        if len(cells) == 1 and not cells[0]:
            continue
        if all(_SEPARATOR_CELL_RE.match(cell) for cell in cells):
            continue
        if len(cells) != len(_RULE_TABLE_HEADER):
            raise QawError(
                VALIDATION_ERROR,
                f"需求文档业务规则表每行需要 {len(_RULE_TABLE_HEADER)} 列: {slug}（行：{line.strip()[:80]}）",
                {"slug": slug},
            )
        no, condition, expected, priority, endpoints_cell, case_hint, boundary = cells
        if not _RULE_NO_RE.match(no):
            raise QawError(
                VALIDATION_ERROR,
                f"需求文档业务规则编号格式不正确，应为 R1、R2……: {slug}（{no}）",
                {"slug": slug, "rule_no": no},
            )
        endpoints = [item.strip() for item in endpoints_cell.split(",") if item.strip()]
        rules.append(
            _clean_rule(
                {
                    "condition": condition,
                    "expected": expected,
                    "priority": priority or "medium",
                    "linked_endpoints": endpoints,
                    "case_hint": case_hint,
                    "boundary": boundary,
                },
                no,
            )
        )
    return rules


def _parse(text: str, slug: str, path: Path) -> RequirementDoc:
    """解析 index.md 文本；frontmatter 缺字段时给默认值，文件损坏时抛中文错。"""
    frontmatter, body = _split_frontmatter(text, slug)
    sections = _split_sections(body)

    def section(name: str) -> str:
        return "\n".join(sections.get(name, [])).strip()

    status_raw = str(frontmatter.get("status") or "draft").strip()
    try:
        version = int(frontmatter.get("version") or 1)
    except (TypeError, ValueError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档 version 必须是整数: {slug}",
            {"slug": slug},
        ) from exc
    rules = _parse_rules(sections.get("业务规则", []), slug)
    linked = frontmatter.get("linked_endpoints")
    linked_endpoints = (
        _clean_endpoint_list(linked, field="linked_endpoints")
        if linked is not None
        else _union_endpoints(rules)
    )
    # related_requirements 是需求 slug 列表，不做接口格式校验，只要求字符串。
    related = _clean_str_list(frontmatter.get("related_requirements"), field="related_requirements")
    return RequirementDoc(
        slug=slug,
        id=str(frontmatter.get("id") or slug).strip(),
        title=str(frontmatter.get("title") or slug).strip(),
        status=_validate_status(status_raw),
        version=version,
        owner=str(frontmatter.get("owner") or "local").strip() or "local",
        linked_endpoints=linked_endpoints,
        related_requirements=related,
        background=section("背景"),
        goal=section("业务目标"),
        scope=section("适用范围"),
        rules=rules,
        path=str(path),
    )


def _read_doc(project_root: Path | str, slug: str) -> RequirementDoc:
    slug = _validate_slug(slug)
    path = _doc_path(project_root, slug)
    if not path.is_file():
        raise QawError(NOT_FOUND, f"需求不存在: {slug}", {"slug": slug})
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"需求文档读取失败: {slug}（{exc}）",
            {"slug": slug},
        ) from exc
    return _parse(text, slug, path)


def _write_doc(project_root: Path | str, doc: RequirementDoc) -> RequirementDoc:
    path = _doc_path(project_root, doc.slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = _render(doc)
    tmp_path = path.with_suffix(".md.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    tmp_path.replace(path)
    doc.path = str(path)
    return doc


def _renumber(rules: list[RuleOut]) -> list[RuleOut]:
    return [
        rule.model_copy(update={"no": f"R{index}"}) for index, rule in enumerate(rules, start=1)
    ]


# ---------------------------------------------------------------------------
# 文件式服务
# ---------------------------------------------------------------------------


def list_requirements(project_root: Path | str) -> list[RequirementDoc]:
    """扫描 `.qaw/requirements/*/index.md`，按 slug 排序返回全部需求文档。"""
    base = requirements_dir(project_root)
    if not base.is_dir():
        return []
    docs: list[RequirementDoc] = []
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        if not child.is_dir():
            continue
        index_path = child / "index.md"
        if not index_path.is_file():
            continue
        docs.append(_parse(index_path.read_text(encoding="utf-8"), child.name, index_path))
    return docs


def get_requirement(project_root: Path | str, slug: str) -> RequirementDoc:
    """按 slug 读取单份需求文档，不存在时抛 NOT_FOUND。"""
    return _read_doc(project_root, slug)


def create_requirement(
    project_root: Path | str,
    title: str,
    background: str = "",
    goal: str = "",
    scope: str = "",
    rules: list[dict[str, Any]] | None = None,
    owner: str = "local",
) -> RequirementDoc:
    """新建需求文档并写文件；slug 由标题派生（`req-` 前缀），重名时加 -2、-3。"""
    clean_title = (title or "").strip()
    if not clean_title:
        raise QawError(VALIDATION_ERROR, "需求标题不能为空", {"field": "title"})
    slug = _new_slug(project_root, clean_title)
    cleaned_rules = _renumber(
        [_clean_rule(item, f"R{index}") for index, item in enumerate(rules or [], start=1)]
    )
    doc = RequirementDoc(
        slug=slug,
        id=slug,
        title=clean_title,
        status="draft",
        version=1,
        owner=(owner or "local").strip() or "local",
        linked_endpoints=_union_endpoints(cleaned_rules),
        related_requirements=[],
        background=(background or "").strip(),
        goal=(goal or "").strip(),
        scope=(scope or "").strip(),
        rules=cleaned_rules,
    )
    return _write_doc(project_root, doc)


def update_requirement(
    project_root: Path | str,
    slug: str,
    title: str | None = None,
    background: str | None = None,
    goal: str | None = None,
    scope: str | None = None,
    status: str | None = None,
    rules: list[dict[str, Any]] | None = None,
) -> RequirementDoc:
    """更新需求文档；传 rules 时整组替换并 version +1，只改文本时 version 不变。"""
    doc = _read_doc(project_root, slug)
    if title is not None:
        clean_title = title.strip()
        if not clean_title:
            raise QawError(VALIDATION_ERROR, "需求标题不能为空", {"field": "title"})
        doc.title = clean_title
    if background is not None:
        doc.background = background.strip()
    if goal is not None:
        doc.goal = goal.strip()
    if scope is not None:
        doc.scope = scope.strip()
    if status is not None:
        doc.status = _validate_status(str(status).strip())
    if rules is not None:
        doc.rules = _renumber(
            [_clean_rule(item, f"R{index}") for index, item in enumerate(rules, start=1)]
        )
        doc.linked_endpoints = _union_endpoints(doc.rules)
        doc.version += 1
    return _write_doc(project_root, doc)


def set_requirement_status(
    project_root: Path | str, slug: str, status: str
) -> RequirementDoc:
    """只改需求状态；非法状态报中文 VALIDATION_ERROR。"""
    return update_requirement(project_root, slug, status=status)


def add_rule(project_root: Path | str, slug: str, rule: dict[str, Any]) -> RuleOut:
    """在规则表末尾追加一条规则，编号顺延；规则变更后 version +1。"""
    doc = _read_doc(project_root, slug)
    cleaned = _clean_rule(rule, f"R{len(doc.rules) + 1}")
    doc.rules.append(cleaned)
    doc.linked_endpoints = _union_endpoints(doc.rules)
    doc.version += 1
    _write_doc(project_root, doc)
    return cleaned


def update_rule(project_root: Path | str, slug: str, no: str, **patch: Any) -> RuleOut:
    """按规则编号（如 R1）修改一条规则；规则变更后 version +1。"""
    allowed = {"condition", "expected", "priority", "linked_endpoints", "case_hint", "boundary"}
    unknown = sorted(set(patch) - allowed)
    if unknown:
        raise QawError(
            VALIDATION_ERROR,
            f"不支持的规则字段: {', '.join(unknown)}",
            {"rule_no": no, "fields": unknown},
        )
    doc = _read_doc(project_root, slug)
    target: RuleOut | None = None
    for rule in doc.rules:
        if rule.no == no:
            target = rule
            break
    if target is None:
        raise QawError(NOT_FOUND, f"业务规则不存在: {slug} / {no}", {"slug": slug, "rule_no": no})
    merged = target.model_dump()
    merged.update(patch)
    updated = _clean_rule(merged, no)
    doc.rules = [updated if rule.no == no else rule for rule in doc.rules]
    doc.linked_endpoints = _union_endpoints(doc.rules)
    doc.version += 1
    _write_doc(project_root, doc)
    return updated


def delete_rule(project_root: Path | str, slug: str, no: str) -> None:
    """按规则编号删除一条规则，其余规则重新连续编号；version +1。"""
    doc = _read_doc(project_root, slug)
    remaining = [rule for rule in doc.rules if rule.no != no]
    if len(remaining) == len(doc.rules):
        raise QawError(NOT_FOUND, f"业务规则不存在: {slug} / {no}", {"slug": slug, "rule_no": no})
    doc.rules = _renumber(remaining)
    doc.linked_endpoints = _union_endpoints(doc.rules)
    doc.version += 1
    _write_doc(project_root, doc)


# ---------------------------------------------------------------------------
# 关联接口与导入快照（读数据库，不写 schema.sql 基线）
# ---------------------------------------------------------------------------


def requirement_endpoints(
    conn: sqlite3.Connection, project_id: str, linked_endpoints: list[str]
) -> list[dict[str, Any]]:
    """把关联接口去重后到 endpoints 表查每条接口，返回 method/path/change_status/title。

    接口不存在时 change_status 写 'missing'；endpoints 表尚未建好时同样处理。
    """
    deduped: list[str] = []
    for ref in linked_endpoints or []:
        if ref not in deduped:
            deduped.append(ref)
    results: list[dict[str, Any]] = []
    for ref in deduped:
        try:
            method, path = _parse_endpoint_ref(ref)
        except QawError:
            results.append({"method": ref, "path": "", "change_status": "missing", "title": ""})
            continue
        row = None
        try:
            row = conn.execute(
                """
                SELECT method, path, summary, change_status FROM endpoints
                WHERE project_id = ? AND method = ? AND path = ?
                ORDER BY rowid DESC LIMIT 1
                """,
                (project_id, method, path),
            ).fetchone()
        except sqlite3.OperationalError:
            row = None
        if row is None:
            results.append(
                {"method": method, "path": path, "change_status": "missing", "title": ""}
            )
        else:
            results.append(
                {
                    "method": row["method"],
                    "path": row["path"],
                    "change_status": row["change_status"],
                    "title": row["summary"] or "",
                }
            )
    return results


def imported_ids(conn: sqlite3.Connection, project_id: str) -> set[str]:
    """返回已导入数据库的需求 id 集合；导入表尚未建好时返回空集。"""
    try:
        rows = conn.execute(
            "SELECT id FROM requirements WHERE project_id = ?", (project_id,)
        ).fetchall()
    except sqlite3.OperationalError:
        return set()
    return {row["id"] for row in rows}


# 导入快照用的表结构（只在导入实现里执行 CREATE TABLE IF NOT EXISTS，
# 不动 qaw/db/schema.sql 的基线建表逻辑；第 2 步用 requirement_cases 表）。
_IMPORT_SCHEMA = """
CREATE TABLE IF NOT EXISTS requirements (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL,
    title           TEXT NOT NULL,
    background      TEXT DEFAULT '',
    goal            TEXT DEFAULT '',
    scope           TEXT DEFAULT '',
    status          TEXT DEFAULT 'draft',
    version         INTEGER DEFAULT 1,
    created_at      TEXT,
    updated_at      TEXT
);
CREATE TABLE IF NOT EXISTS requirement_rules (
    id               TEXT PRIMARY KEY,
    requirement_id   TEXT NOT NULL,
    idx              INTEGER NOT NULL,
    condition        TEXT NOT NULL,
    expected         TEXT NOT NULL,
    priority         TEXT DEFAULT 'medium',
    linked_endpoints TEXT DEFAULT '[]',
    case_hint        TEXT DEFAULT '',
    boundary         TEXT DEFAULT '',
    created_at       TEXT
);
CREATE INDEX IF NOT EXISTS idx_requirement_rules_req
    ON requirement_rules(requirement_id, idx);
CREATE TABLE IF NOT EXISTS requirement_cases (
    id               TEXT PRIMARY KEY,
    requirement_id   TEXT NOT NULL,
    rule_id          TEXT NOT NULL,
    title            TEXT NOT NULL,
    spec_json        TEXT NOT NULL,
    draft_id         TEXT,
    status           TEXT DEFAULT 'generated',
    created_at       TEXT
);
CREATE INDEX IF NOT EXISTS idx_requirement_cases_req
    ON requirement_cases(requirement_id, rule_id);
"""


def _import_one(
    conn: sqlite3.Connection, project_id: str, doc: RequirementDoc, now: str
) -> str:
    """按 id upsert 单份文档及其规则，返回 'imported' 或 'updated'。"""
    existing = conn.execute(
        "SELECT id FROM requirements WHERE id = ?", (doc.id,)
    ).fetchone()
    rule_rows = [
        (
            f"rule-{doc.id}-{rule.no}",
            doc.id,
            index,
            rule.condition,
            rule.expected,
            rule.priority,
            json.dumps(rule.linked_endpoints, ensure_ascii=False),
            rule.case_hint,
            rule.boundary,
            now,
        )
        for index, rule in enumerate(doc.rules)
    ]
    with conn:
        if existing is None:
            conn.execute(
                """
                INSERT INTO requirements (
                    id, project_id, title, background, goal, scope,
                    status, version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.id,
                    project_id,
                    doc.title,
                    doc.background,
                    doc.goal,
                    doc.scope,
                    doc.status,
                    doc.version,
                    now,
                    now,
                ),
            )
            action = "imported"
        else:
            conn.execute(
                """
                UPDATE requirements SET
                    project_id = ?, title = ?, background = ?, goal = ?, scope = ?,
                    status = ?, version = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    project_id,
                    doc.title,
                    doc.background,
                    doc.goal,
                    doc.scope,
                    doc.status,
                    doc.version,
                    now,
                    doc.id,
                ),
            )
            action = "updated"
        conn.execute("DELETE FROM requirement_rules WHERE requirement_id = ?", (doc.id,))
        conn.executemany(
            """
            INSERT INTO requirement_rules (
                id, requirement_id, idx, condition, expected, priority,
                linked_endpoints, case_hint, boundary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rule_rows,
        )
    return action


def import_requirements(
    conn: sqlite3.Connection, project_id: str, project_root: Path | str
) -> dict[str, int]:
    """把 `.qaw/requirements/` 下的文档解析后导入数据库（快照，非事实来源）。

    按 id 幂等 upsert：新文档计 imported，已存在计 updated，解析损坏的
    文档计 skipped 并跳过（不中断整批导入）。返回计数
    ``{"imported": n, "updated": n, "skipped": n}``。
    """
    row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise QawError(NOT_FOUND, f"项目不存在: {project_id}", {"project_id": project_id})
    conn.executescript(_IMPORT_SCHEMA)
    base = requirements_dir(project_root)
    counts = {"imported": 0, "updated": 0, "skipped": 0}
    if not base.is_dir():
        return counts
    now = _now()
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        if not child.is_dir():
            continue
        index_path = child / "index.md"
        if not index_path.is_file():
            continue
        try:
            doc = _parse(index_path.read_text(encoding="utf-8"), child.name, index_path)
        except (QawError, OSError, UnicodeDecodeError):
            counts["skipped"] += 1
            continue
        counts[_import_one(conn, project_id, doc, now)] += 1
    return counts
