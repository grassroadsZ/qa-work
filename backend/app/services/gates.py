"""门禁 G1-G8、G11（§7/§16）：纯代码检查，不调模型。Error 不许采纳，Warning 可确认后采纳。

G1 schema / G2 接口存在 / G3 字段存在 / G4 ref·file 引用 / G5 断言非空非恒真 /
G6 验证点覆盖 / G7 功能用例完整性 / G8 SQL 只读单条 SELECT + 绑定变量 /
G11 前置条件未落 setup（Warning）。
"""
import re
from pathlib import Path

from . import cases, contract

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
    else:
        g.error("G1", f"未知草案类型 {kind}")
    return g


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
        if not isinstance(vp, dict) or not vp.get("expect"):
            g.error("G1", f"verification_points[{i}].expect 必填")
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


def _gates_ac(repo, p, g):
    ops = {o["api_key"]: o for o in contract.scan_contracts(repo)}
    fcs = cases.scan_functional_cases(repo)
    points = {vp["id"]: (fc, vp) for fc in fcs for vp in fc.get("verification_points") or []}
    # G1 顶层
    if not str(p.get("title") or "").strip():
        g.error("G1", "title 必填")
    if not p.get("steps"):
        g.error("G1", "steps 不能为空")
    if not p.get("covers"):
        g.warning("G6", "covers 为空，未声明覆盖的验证点")

    extracted = {}  # 步骤名 -> set(变量)，按执行顺序累积（G4 只许引用前面的步骤）
    verifies = set()
    for section, step in all_steps(p):
        where = f"{section}[{step.get('name', '?')}]"
        if not isinstance(step, dict) or not step.get("name"):
            g.error("G1", f"{section} 步骤缺少 name")
            continue
        if step.get("include"):
            extracted[step["name"]] = set((step.get("extract") or {}).keys())
            continue
        # G2
        api_key = step.get("api") or ""
        op = ops.get(api_key)
        if not api_key:
            g.error("G1", f"{where} 缺少 api")
        elif not op:
            g.error("G2", f"{where} 接口 {api_key} 不存在")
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
            if src == "func" and not spec.get("func"):
                g.error("G1", f"{loc} func 缺少函数名")
            if src == "ref":
                _check_ref(g, spec.get("ref"), extracted, loc)
            if src == "sql":
                check_sql(g, spec.get("sql"), loc, spec.get("params"))
            if src == "file":
                f = spec.get("file") or spec.get("value") or ""
                if not f or not (repo / "files" / f).exists():
                    g.error("G4", f"{loc} 引用文件 files/{f} 不存在")
            if op and container in ("body", "params"):
                allowed = {f["path"] for f in op["body_fields"]}
                if field not in allowed:
                    g.error("G3", f"{where} 接口 {api_key} 没有字段 {field}")
            elif op and container in ("query", "path_params", "headers"):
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
