from __future__ import annotations
"""门禁 G1-G11（§7/§16）：纯代码检查，不调模型。Error 不许采纳，Warning 可确认后采纳。

G1 schema / G2 接口存在 / G3 字段存在 / G4 ref·file 引用 / G5 断言非空非恒真 /
G6 验证点覆盖 / G7 功能用例完整性 / G8 SQL 只读单条 SELECT + 绑定变量 /
G9 include 无环·深度≤3·子用例存在且 active·params/extract 变量存在 /
G10 函数存在且参数匹配 + 自定义函数 AST 白名单 /
G11 前置条件未落 setup（Warning）。
"""
import re
from pathlib import Path

from . import cases, contract, dependencies, functions, knowledge, requirement_points as rp_svc

PARAM_CONTAINERS = ("body", "params", "query", "path_params", "headers")
SOURCES = {"constant", "func", "ref", "sql", "file"}
ASSERT_TYPES = {"jsonpath", "status_code", "duration_ms", "db"}
OPS = {"eq", "ne", "gt", "ge", "lt", "le", "contains", "not_empty", "eq_delta"}
SQL_WRITE = re.compile(r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|merge|replace|exec|call)\b", re.I)


class GateResult:
    def __init__(self):
        self.items = []  # {gate, level: error|warning, message}

    def error(self, gate, message):
        self.items.append({"gate": gate, "level": "error", "message": message})

    def warning(self, gate, message):
        self.items.append({"gate": gate, "level": "warning", "message": message})

    @property
    def errors(self):
        return [i for i in self.items if i["level"] == "error"]

    @property
    def warnings(self):
        return [i for i in self.items if i["level"] == "warning"]

    def to_dict(self, heal_history=None):
        return {"passed": not self.errors, "errors": self.errors, "warnings": self.warnings,
                "items": self.items, "heal_history": heal_history or []}


def iter_param_specs(step):
    """产出 (容器, 字段路径, spec)。嵌套对象（如 ext_info.channel）递归展开。"""
    for container in PARAM_CONTAINERS:
        node = step.get(container)
        if node is None:
            continue
        if not isinstance(node, dict):
            yield container, "", node
            continue
        yield from _walk(container, "", node)


def _walk(container, prefix, node):
    for key, val in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(val, dict) and "source" not in val and val and all(isinstance(v, dict) for v in val.values()):
            yield from _walk(container, path, val)
        else:
            yield container, path, val


def all_steps(payload):
    return [("setup", s) for s in payload.get("setup") or []] + \
           [("steps", s) for s in payload.get("steps") or []] + \
           [("teardown", s) for s in payload.get("teardown") or []]


def check_sql(g, sql, where, params=None):
    """G8：只读、单条 SELECT、绑定变量，不许字面量拼接。"""
    s = (sql or "").strip()
    if not s:
        g.error("G8", f"{where} SQL 为空")
        return
    body = s[:-1].strip() if s.endswith(";") else s
    if ";" in body:
        g.error("G8", f"{where} SQL 必须是单条语句: {s[:60]}")
    if not re.match(r"(?is)^(select|with)\b", body) or SQL_WRITE.search(body):
        g.error("G8", f"{where} SQL 只允许只读 SELECT，禁止写语句: {s[:60]}")
    if "'" in body or '"' in body or "%s" in body or "{}" in body:
        g.error("G8", f"{where} SQL 参数必须用绑定变量（如 :cust_id），不许字面量/拼接: {s[:60]}")
    binds = set(re.findall(r":([A-Za-z_][A-Za-z0-9_]*)", body))
    if params is not None:
        for b in sorted(binds - set(params or {})):
            g.error("G8", f"{where} SQL 绑定变量 :{b} 未提供 params")


def run_gates(repo: Path, kind: str, payload: dict) -> GateResult:
    g = GateResult()
    if kind == "functional_case":
        _gates_fc(repo, payload, g)
    elif kind == "api_case":
        _gates_ac(repo, payload, g)
    elif kind == "custom_function":
        _gates_custom_function(repo, payload, g)
    elif kind == "knowledge":
        _gates_knowledge(repo, payload, g)
    else:
        g.error("G1", f"未知草案类型 {kind}")
    return g


def _check_func(g, repo, spec, loc):
    """G10：函数存在（内置或项目函数）且 args 与签名匹配。"""
    name = spec.get("func")
    if not name:
        g.error("G1", f"{loc} func 缺少函数名")
        return
    info = functions.function_specs(repo).get(name)
    if not info:
        g.error("G10", f"{loc} 函数 {name} 不存在（内置与 functions/ 项目函数均无，先查 list_functions）")
        return
    args = spec.get("args") or {}
    if not isinstance(args, dict):
        g.error("G10", f"{loc} 函数 {name} args 必须是对象")
        return
    params = info.get("params") or {}
    if "**" not in params.values():
        for k in sorted(set(args) - set(params)):
            g.error("G10", f"{loc} 函数 {name} 没有参数 {k}（可用: {', '.join(params) or '无'}）")
    for k in info.get("required") or []:
        if k not in args:
            g.error("G10", f"{loc} 函数 {name} 缺少必填参数 {k}")


def _check_param_spec(g, repo, spec, extracted, loc):
    """include params 覆盖值等独立参数规格的来源检查（G1/G4/G8/G10）。"""
    if not isinstance(spec, dict) or "source" not in spec:
        return  # 裸值按 constant 处理（兼容手写 YAML）
    src = spec["source"]
    if src not in SOURCES:
        g.error("G1", f"{loc} source={src} 不合法")
    elif src == "constant" and "value" not in spec:
        g.error("G1", f"{loc} constant 缺少 value")
    elif src == "ref":
        _check_ref(g, spec.get("ref"), extracted, loc)
    elif src == "func":
        _check_func(g, repo, spec, loc)
    elif src == "sql":
        check_sql(g, spec.get("sql"), loc, spec.get("params"))
    elif src == "file":
        f = spec.get("file") or spec.get("value") or ""
        target = (repo / "files" / f).resolve()
        if not f or (repo / "files").resolve() not in target.parents or not target.is_file():
            g.error("G4", f"{loc} 引用文件 files/{f} 不存在或越界")


def _gates_custom_function(repo, p, g):
    """custom_function 草案：{filename, code, append?}，G10 AST 白名单。"""
    filename = str(p.get("filename") or p.get("file") or "project_funcs.py")
    if "/" in filename or "\\" in filename or not filename.endswith(".py") or filename.startswith("."):
        g.error("G1", f"filename 必须是 functions/ 下的 .py 文件名: {filename}")
    code = p.get("code") or p.get("source") or ""
    if not str(code).strip():
        g.error("G1", "code 必填（自定义函数 Python 代码）")
        return
    for msg in functions.validate_function_code(str(code), filename):
        g.error("G10", msg)


def _gates_include(g, repo, p, section, step, extracted, ac_map):
    """G9：子用例存在且 active、params 覆盖变量存在、extract 映射变量存在、teardown_policy 合法。"""
    where = f"{section}[{step.get('name', '?')}]"
    child_id = step.get("include")
    policy = step.get("teardown_policy") or "defer"
    if policy not in ("defer", "skip"):
        g.error("G9", f"{where} teardown_policy={policy} 不合法（defer 延迟逆序 / skip 跳过）")
    child = ac_map.get(child_id)
    if child_id == p.get("id"):
        g.error("G9", f"{where} include 循环引用: {child_id} -> {child_id}")
        return
    if not child:
        g.error("G9", f"{where} include 子用例 {child_id} 不存在")
        return
    if child.get("status") == "deprecated":
        g.error("G9", f"{where} include 子用例 {child_id} 已 deprecated，不能引用")
    constants = dependencies.child_constant_names(child)
    for name, spec in (step.get("params") or {}).items():
        if name not in constants:
            g.error("G9", f"{where} params 覆盖变量 {name} 在子用例 {child_id} 不存在"
                          f"（可覆盖的 constant: {', '.join(sorted(constants)) or '无'}）")
        _check_param_spec(g, repo, spec, extracted, f"{where}.params.{name}")
    extract_names = dependencies.child_extract_names(child)
    by_step = dependencies.child_extract_by_step(child)
    for var, src in (step.get("extract") or {}).items():
        src = str(src)
        if "." in src:
            step_name, child_var = src.rsplit(".", 1)
            if child_var not in by_step.get(step_name, set()):
                g.error("G9", f"{where} extract 映射 {var}: {src} 在子用例 {child_id} 不存在")
        elif src not in extract_names:
            g.error("G9", f"{where} extract 映射变量 {src} 在子用例 {child_id} 不存在"
                          f"（子用例提取: {', '.join(sorted(extract_names)) or '无'}）")


def _gates_fc(repo, p, g):
    # G1
    if not str(p.get("title") or "").strip():
        g.error("G1", "title 必填")
    if not isinstance(p.get("preconditions") or [], list):
        g.error("G1", "preconditions 必须是列表")
    if not p.get("steps"):
        g.error("G1", "steps 不能为空")
    vps = p.get("verification_points") or []
    for i, vp in enumerate(vps):
        expect = str(vp.get("expect") or "").strip() if isinstance(vp, dict) else ""
        if not expect:
            g.error("G1", f"verification_points[{i}].expect 必填")
        elif len(expect) < 4 or not re.search(r"[\w\u4e00-\u9fff]", expect):
            # 最小可判定性：过短/纯标点的预期（如「。」）无法判定通过与否
            g.error("G1", f"verification_points[{i}].expect 过短或纯标点，不可判定: {expect!r}（至少 4 字写明判定标准）")
    # G7
    if not vps:
        g.error("G7", "验证点不能为空")
    ids = [vp.get("id") for vp in vps if isinstance(vp, dict)]
    if len(ids) != len(set(ids)):
        g.error("G7", "验证点 id 重复")
    for vp in vps:
        if p.get("id") and vp.get("id") and not str(vp["id"]).startswith(p["id"] + "-V"):
            g.error("G7", f"验证点 {vp['id']} 与功能用例 {p['id']} 编号不匹配")
    for fc in cases.scan_functional_cases(repo):
        if fc.get("title") == p.get("title") and fc.get("id") != p.get("id") and fc.get("status") != "deprecated":
            g.error("G7", f"与 {fc['id']} 标题重复: {p.get('title')}")
    # 需求点关联：存量用例无关联不报错；声明了就必须存在（防编造 RP 编号）
    known_rps = {r["id"] for r in rp_svc.scan_requirement_points(repo)}
    for rp_id in p.get("requirement_points") or []:
        if rp_id not in known_rps:
            g.error("G7", f"所属需求点 {rp_id} 不存在（先在需求点页创建或计划确认落盘）")
    for vp in vps:
        if isinstance(vp, dict) and vp.get("requirement_point") \
                and vp["requirement_point"] not in known_rps:
            g.error("G7", f"验证点 {vp.get('id')} 所属需求点 {vp['requirement_point']} 不存在")


def _gates_ac(repo, p, g):
    ops = {o["api_key"]: o for o in contract.scan_contracts(repo)}
    fcs = cases.scan_functional_cases(repo)
    points = {vp["id"]: (fc, vp) for fc in fcs for vp in fc.get("verification_points") or []}
    ac_map = dependencies.case_map(repo)
    for msg in dependencies.include_chain_errors(repo, p):  # G9 循环/深度
        g.error("G9", msg)
    # G1 顶层
    if not str(p.get("title") or "").strip():
        g.error("G1", "title 必填")
    if not p.get("steps"):
        g.error("G1", "steps 不能为空")
    if not p.get("covers"):
        g.error("G6", "covers 为空，未声明覆盖的验证点")

    extracted = {}  # 步骤名 -> set(变量)，按执行顺序累积（G4 只许引用前面的步骤）
    verifies = set()
    for section, step in all_steps(p):
        where = f"{section}[{step.get('name', '?')}]"
        if not isinstance(step, dict) or not step.get("name"):
            g.error("G1", f"{section} 步骤缺少 name")
            continue
        if step.get("include"):
            _gates_include(g, repo, p, section, step, extracted, ac_map)
            extracted[step["name"]] = set((step.get("extract") or {}).keys())
            continue
        # G2
        api_key = step.get("api") or ""
        op = ops.get(api_key)
        if not api_key:
            g.error("G1", f"{where} 缺少 api")
        elif not op:
            g.error("G2", f"{where} 接口 {api_key} 不存在")
        # 表单/上传接口必须标 body_type，否则执行器发 JSON 被服务端 400（mall 登录实测；
        # multipart 即使步骤已有 file source 也要求显式标注，保持一致）
        if op and "x-www-form-urlencoded" in (op.get("body_content_type") or "") \
                and str(step.get("body_type") or "").lower() != "form":
            g.error("G3", f"{where} 接口 {api_key} 是表单提交"
                          "（application/x-www-form-urlencoded），步骤必须加 body_type: form")
        if op and "multipart/form-data" in (op.get("body_content_type") or "") \
                and str(step.get("body_type") or "").lower() != "multipart":
            g.error("G3", f"{where} 接口 {api_key} 是文件上传提交"
                          "（multipart/form-data），步骤必须加 body_type: multipart")
        # G1/G3/G4/G8 参数
        for container, field, spec in iter_param_specs(step):
            loc = f"{where}.{container}.{field}"
            if not isinstance(spec, dict) or "source" not in spec:
                g.error("G1", f"{loc} 缺少 source")
                continue
            src = spec["source"]
            if src not in SOURCES:
                g.error("G1", f"{loc} source={src} 不合法")
                continue
            if src == "constant" and "value" not in spec:
                g.error("G1", f"{loc} constant 缺少 value")
            if src == "func":
                _check_func(g, repo, spec, loc)  # G10
            if src == "ref":
                _check_ref(g, spec.get("ref"), extracted, loc)
            if src == "sql":
                check_sql(g, spec.get("sql"), loc, spec.get("params"))
            if src == "file":
                f = spec.get("file") or spec.get("value") or ""
                target = (repo / "files" / f).resolve()
                if not f or (repo / "files").resolve() not in target.parents or not target.is_file():
                    g.error("G4", f"{loc} 引用文件 files/{f} 不存在或越界")
            if op and container in ("body", "params"):
                allowed = {f["path"] for f in op["body_fields"]}
                if field not in allowed:
                    g.error("G3", f"{where} 接口 {api_key} 没有字段 {field}")
            elif op and container in ("query", "path_params"):  # headers 允许自定义头（trace/签名等），不按接口库拦截
                allowed = {f["path"] for f in op[container]}
                if field not in allowed:
                    g.error("G3", f"{where} 接口 {api_key} 的 {container} 没有字段 {field}")
        # G5/G6/G8 断言
        asserts = step.get("assert") or []
        if not asserts:
            g.error("G5", f"步骤 {step['name']} 无断言")
        for a in asserts:
            if not isinstance(a, dict) or a.get("type") not in ASSERT_TYPES:
                g.error("G1", f"{where} 断言 type 不合法: {a}")
                continue
            if a.get("op") and a["op"] not in OPS:
                g.error("G1", f"{where} 断言 op={a['op']} 不合法")
            if a["type"] == "jsonpath":
                if not a.get("path") or not a.get("op"):
                    g.error("G1", f"{where} jsonpath 断言缺少 path/op")
                elif a["op"] == "eq" and str(a.get("value")) == str(a["path"]):
                    g.error("G5", f"{where} 断言恒真: {a['path']} eq 自身")
                elif op and op["response_fields"]:
                    allowed = {f["path"] for f in op["response_fields"]}
                    if a["path"] not in allowed and a["path"].replace("[]", "") not in allowed:
                        g.error("G3", f"{where} 接口 {api_key} 响应没有字段 {a['path']}")
            if a["type"] == "db":
                check_sql(g, a.get("sql"), f"{where} db断言", a.get("params"))
                for pname, pspec in (a.get("params") or {}).items():
                    if isinstance(pspec, dict) and pspec.get("source") == "ref":
                        _check_ref(g, pspec.get("ref"), extracted, f"{where} db断言.params.{pname}")
                if a.get("base_ref"):
                    _check_ref(g, a["base_ref"], extracted, f"{where} db断言.base_ref")
            for v in a.get("verifies") or []:
                verifies.add(v)
        extracted[step["name"]] = set((step.get("extract") or {}).keys())

    # G6
    for c in p.get("covers") or []:
        point = c.get("point") if isinstance(c, dict) else None
        if point not in points:
            g.error("G6", f"covers 验证点 {point} 不存在")
        elif point not in verifies:
            g.error("G6", f"{point} 无断言覆盖（断言需带 verifies: [{point}]）")
    for v in sorted(verifies - {c.get("point") for c in p.get("covers") or [] if isinstance(c, dict)}):
        g.warning("G6", f"断言 verifies {v} 未在 covers 中声明")

    # G11 前置条件落 setup（Warning）
    setup = p.get("setup") or []
    setup_text = str(setup)
    for c in p.get("covers") or []:
        fc_vp = points.get(c.get("point")) if isinstance(c, dict) else None
        if not fc_vp:
            continue
        for pre in fc_vp[0].get("preconditions") or []:
            if not setup:
                g.warning("G11", f"前置条件未落 setup: {pre}")
            elif any(k in pre for k in ("余额", "资金", "入金")) and not any(
                    k in setup_text for k in ("available_balance", "balance", "account/query", "pick_account")):
                g.warning("G11", f"前置条件未落 setup（未见账户/余额校验）: {pre}")
            elif "登录" in pre and not any(k in setup_text for k in ("login", "pick_account")):
                g.warning("G11", f"前置条件未落 setup（未见登录/账号池）: {pre}")
            elif any(k in pre for k in ("开户", "状态正常")) and not any(
                    k in setup_text for k in ("account/query", "pick_account", "data.status")):
                g.warning("G11", f"前置条件未落 setup（未见账户状态校验）: {pre}")


def _check_ref(g, ref, extracted, loc):
    if not ref or "." not in str(ref):
        g.error("G4", f"{loc} ref 格式应为 步骤名.变量名: {ref}")
        return
    step_name, var = str(ref).rsplit(".", 1)
    if step_name not in extracted:
        g.error("G4", f"{loc} 引用 {ref} 不存在，步骤 {step_name} 不在前面")
    elif var not in extracted[step_name]:
        g.error("G4", f"{loc} 引用 {ref} 不存在，该步骤未提取此变量")


def _gates_knowledge(repo, p, g):
    """knowledge 草案门禁（M6）：标题/正文/来源六选一/状态/生效日期；重名 Warning。"""
    if not str(p.get("title") or "").strip():
        g.error("G1", "title 必填")
    content = str(p.get("content") or p.get("body") or "").strip()
    if len(content) < 10:
        g.error("G1", "content 正文必填且不少于 10 字（写清规则与出处）")
    if p.get("source_type") not in knowledge.SOURCE_TYPES:
        g.error("G1", f"source_type 必须是六来源之一 {knowledge.SOURCE_TYPES}，当前 {p.get('source_type')}")
    if p.get("status", "active") not in knowledge.STATUSES:
        g.error("G1", f"status 必须是 {knowledge.STATUSES}，当前 {p.get('status')}")
    eff = str(p.get("effective_date") or "")
    if eff and not re.match(r"^\d{4}-\d{2}-\d{2}$", eff):
        g.error("G1", f"effective_date 必须是 YYYY-MM-DD，当前 {eff}")
    for sup in p.get("supersedes") or []:
        if not knowledge.get_kb(repo, sup):
            g.error("G1", f"supersedes 引用的知识条目 {sup} 不存在")
    for kb in knowledge.scan_knowledge(repo):
        if (kb.get("title") == p.get("title") and kb["id"] != p.get("id")
                and kb.get("status") == "active"):
            g.warning("G7", f"与 {kb['id']} 标题重复，确认是修订还是新条目")
