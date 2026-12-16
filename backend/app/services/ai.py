from __future__ import annotations
"""AI 调用层（§6）：OpenAI Agents SDK 多 Agent 分工 + mock 模型替身。

编排归后端状态机，Agent 只做生成/审稿/分析。配置了 Magpie 网关走真实模型，
配置优先级：设置页界面配置 > 环境变量 MAGPIE_* > config.yaml（见 ai_settings）；
未配置时走 mock 本地规则生成器，接口与真实路径一致，走同一状态机/草案/门禁链路。
"""
import asyncio
import functools
import hashlib
import json
import re
import time
from pathlib import Path

from pydantic import BaseModel

from . import ai_settings, cases, contract, functions, gates, knowledge, mask, task_tools

PROMPT_VERSION = "m9-ac-writer-prefetch-1"
SYSTEM_RULES = ("只能引用注入材料或工具查到的接口和字段，不许编造；需求没写清的规则列入 clarification 待确认项；"
                "断言必须对应验证点的判定标准并带 verifies；SQL 只允许单条只读 SELECT + 绑定变量；"
                "前置子流程用 include 引用已有接口用例不复制；参数函数以注入的可用函数清单为准"
                "（未注入时查 list_functions，含项目函数），没有合适的才提议 custom_function 草案（纯计算、AST 白名单）；"
                "业务规则以注入材料或 search_knowledge/search_requirements 检索结果为准并标注出处文件，"
                "新需求与知识/历史口径冲突时不许自行选边，列入 clarification 待确认并呈现双方口径。")

try:
    from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner, function_tool, set_default_openai_api, set_default_openai_client, set_tracing_disabled
    from openai import AsyncOpenAI
    _SDK_OK = True
except ImportError:  # 未装 openai-agents 时 mock 仍可用
    _SDK_OK = False


def current_config() -> dict:
    return ai_settings.effective_config()


def ai_mode() -> str:
    cfg = current_config()
    return "real" if (_SDK_OK and cfg["base_url"] and cfg["api_key"] and cfg["model"]) else "mock"


_clients: dict = {}


def _gateway_client(base_url: str, api_key: str, timeout_seconds: int):
    """OpenAI 兼容网关 client（按地址/Key/超时缓存复用）。

    单次模型调用超时用设置页 timeout_seconds，建连超时固定 10s，
    网关不可达时快速失败而不是等满整段超时。
    """
    import httpx
    key = (base_url, hashlib.sha256(api_key.encode()).hexdigest(), timeout_seconds)
    if key not in _clients:
        _clients[key] = AsyncOpenAI(
            base_url=base_url, api_key=api_key, max_retries=0,
            timeout=httpx.Timeout(timeout_seconds, connect=10.0))
    return _clients[key]


def init_sdk():
    """启动/配置变更后初始化：关 tracing、切 Chat Completions、client 指向 Magpie（§6 两个默认坑）。

    设置页保存/删除后调用即热生效，不重启；切回 mock 时旧 client 不再被调用（ai_mode 把关）。
    SDK client 关自带重试（max_retries=0）：429/5xx 退避重试统一归平台层
    （_runner_run），避免双层重试叠加把网关限流打得更狠、次数不可控。
    """
    if not _SDK_OK:
        return
    set_tracing_disabled(True)
    set_default_openai_api("chat_completions")
    cfg = current_config()
    if cfg["base_url"] and cfg["api_key"]:
        set_default_openai_client(
            _gateway_client(cfg["base_url"], cfg["api_key"], cfg["timeout_seconds"]),
            use_for_tracing=False)


# ---------- 网关错误（429/5xx 退避重试 + 最终失败人话透传） ----------
class ModelGatewayError(RuntimeError):
    """模型网关最终失败：带 HTTP 状态码，main 层转 JSON detail 给前端，
    不裸 Internal Server Error。status_code 为网关原始码（429 或 5xx）。"""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class ModelTimeoutError(ModelGatewayError):
    """单次模型调用超时（设置页 timeout_seconds）：status_code=504，可调大超时后重试。"""

    def __init__(self, timeout_seconds: int):
        super().__init__(504, f"单次模型调用超时（已等待 {timeout_seconds} 秒），"
                              "可在设置页调大「模型调用超时」后重试；"
                              "若网关本身无响应，请先用设置页测试连接确认网关可用")
        self.timeout_seconds = timeout_seconds


_GATEWAY_DELAYS = (10, 20, 40, 60)  # 秒；网关限 15 次/分钟时等满窗口再试


def _gateway_status(exc: Exception) -> int | None:
    """识别网关限流/服务端错误：优先结构化 status_code，其次异常名/消息。"""
    for obj in (exc, getattr(exc, "response", None)):
        code = getattr(obj, "status_code", None)
        if isinstance(code, int) and (code == 429 or 500 <= code <= 599):
            return code
    if type(exc).__name__ == "RateLimitError":
        return 429
    m = re.search(r"\b(429|5\d\d)\b", str(exc))
    return int(m.group(1)) if m else None


def _gateway_delay(exc: Exception, attempt: int) -> float:
    """退避秒数：网关给了 Retry-After 就听它的（封顶 90s），否则阶梯退避。"""
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    try:
        retry_after = float(headers.get("retry-after") or headers.get("Retry-After"))
        return min(max(retry_after, 1), 90)
    except (TypeError, ValueError):
        return _GATEWAY_DELAYS[min(attempt, len(_GATEWAY_DELAYS) - 1)]


async def _runner_run(agent, prompt, max_turns=10):
    """Runner.run 统一入口：429/5xx 退避重试（最多 4 次），最终失败抛
    ModelGatewayError 人话错误；其余异常原样上抛（调用方处理超轮次等）。"""
    attempt = 0
    while True:
        try:
            return await Runner.run(agent, prompt, max_turns=max_turns)
        except Exception as e:
            if isinstance(e, (asyncio.TimeoutError, TimeoutError)) or \
                    type(e).__name__ in ("APITimeoutError", "ReadTimeout", "ConnectTimeout") or \
                    "timed out" in str(e).lower():
                raise ModelTimeoutError(
                    current_config()["timeout_seconds"]) from e
            status = _gateway_status(e)
            if status is None:
                raise
            if attempt >= len(_GATEWAY_DELAYS):
                detail = mask.mask_text(str(e))[:200]
                hint = ("网关限流（429），已退避重试仍被限流，请稍等一分钟再重试，"
                        "或在设置页换模型/网关" if status == 429 else
                        f"模型网关返回 {status}，已退避重试仍失败，"
                        "请检查网关服务状态或在设置页换模型/网关")
                raise ModelGatewayError(
                    status, f"{hint}（重试 {attempt} 次，原始错误：{detail}）") from e
            await asyncio.sleep(_gateway_delay(e, attempt))
            attempt += 1


# ---------- 结构化输出模型 ----------
class ReviewFinding(BaseModel):
    category: str  # completeness / consistency / testability / risk
    severity: str = "medium"  # high / medium / low
    title: str
    detail: str = ""
    evidence: str = ""  # 出处：需求原文/历史需求/知识库文件


class ReviewQuestion(BaseModel):
    category: str = "completeness"
    severity: str = "medium"  # high 未回答阻断生成
    question: str
    why: str = ""  # 为什么重要/影响哪些用例
    suggested_default: str = ""  # 建议默认口径，用户可一键采纳


class RequirementPointOut(BaseModel):
    title: str
    rule: str = ""  # 业务规则摘要
    boundary: str = ""  # 边界/异常
    source_excerpt: str = ""  # 来源段落（需求原文摘录）


class PlanOut(BaseModel):
    summary: str
    items: list[str] = []
    apis: list[str] = []
    clarifications: list[str] = []
    review_findings: list[ReviewFinding] = []
    review_questions: list[ReviewQuestion] = []
    requirement_points: list[RequirementPointOut] = []  # 需求拆点（功能用例按点分组生成）


class DraftOut(BaseModel):
    payload_json: str  # 草案完整 JSON（功能用例 frontmatter 字段 / 接口用例 YAML 结构）
    summary: str = ""


class Finding(BaseModel):
    category: str  # redundancy/logic/coverage_gap/clarification/assertion
    target: str
    action: str
    reason: str


class ReviewOut(BaseModel):
    findings: list[Finding] = []


class FailureAnalysisOut(BaseModel):
    category: str  # defect / case_issue / environment / none
    category_label: str  # 缺陷 / 用例问题 / 环境问题 / 无失败
    confidence: str = "medium"  # high / medium / low
    reason: str
    evidence: list[str] = []
    suggestions: list[str] = []


class TaskStepOut(BaseModel):
    id: str = ""
    title: str
    tool: str  # 工具名（平台白名单校验，见 services/tasks.py）
    args: dict = {}
    kind: str = "readonly"  # readonly/draft/execute/model，平台按工具强制修正
    estimate: str = ""  # 平台按计数重算，模型给的仅参考


class TaskPlanOut(BaseModel):
    task_summary: str
    understanding: str = ""
    steps: list[TaskStepOut] = []  # 上限 8 步，批量工具一步顶多步
    risks: list[str] = []
    questions: list[ReviewQuestion] = []  # 缺环境等关键信息时提问，答完才可确认


class TaskSummaryOut(BaseModel):
    summary: str
    findings: list[str] = []
    next_actions: list[str] = []


class KnowledgeAnswerOut(BaseModel):
    answer: str
    citations: list[str] = []  # 出处文件，如 knowledge/KB-0001.md


# ---------- 工具（专职 Agent 最小工具集 + 任务 Agent 只读全集，闭包绑定项目） ----------
READONLY_TOOLS = ["list_contracts", "get_contract", "count_contracts",
                  "list_functional_cases", "get_functional_case",
                  "list_api_cases", "get_api_case", "coverage_report",
                  "list_requirement_points", "search_knowledge", "search_requirements",
                  "list_environments", "list_executions", "get_report",
                  "list_impacts", "list_functions"]


def _tools(repo: Path, names: list[str], captured: dict, report: dict | None = None,
           project_id: int | None = None):
    """工具池：只读工具全集 + create_draft。执行/生成类工具不在此池，
    任务确认后由调度器按计划调用（规划阶段物理上零执行）。"""
    def _db():
        from ..db import SessionLocal
        return SessionLocal()

    def _dump(value) -> str:
        return json.dumps(mask.mask_value(value), ensure_ascii=False, default=str)

    def list_contracts(keyword: str = "", service: str = "", module: str = "",
                       method: str = "", page: int = 1) -> str:
        """查接口清单（分页，每页上限 50，带总数）。摸范围先用 count_contracts，别全量拉。"""
        return _dump(task_tools.list_contracts(repo, keyword, service, module, method, page))

    def get_contract(api_key: str) -> str:
        """查接口字段表全文（api_key 形如 vonci POST /api/orders）。"""
        return _dump(task_tools.get_contract(repo, api_key))

    def count_contracts(service: str = "", module: str = "", method: str = "") -> str:
        """接口总数 + 按服务/模块/方法分布。规划巡检/补覆盖范围先调这个。"""
        return _dump(task_tools.count_contracts(repo, service, module, method))

    def list_functional_cases(keyword: str = "", page: int = 1) -> str:
        """功能用例清单（分页上限 50，带总数）。"""
        return _dump(task_tools.list_functional_cases(repo, keyword, page))

    def get_functional_case(fc_id: str) -> str:
        """功能用例全文。"""
        return _dump(task_tools.get_functional_case(repo, fc_id))

    def list_api_cases(keyword: str = "", tag: str = "", page: int = 1) -> str:
        """接口用例清单（id/标题/covers/标签/引用接口，分页上限 50，带总数）。"""
        return _dump(task_tools.list_api_cases(repo, keyword, tag, page))

    def get_api_case(ac_id: str) -> str:
        """接口用例 YAML 全文。"""
        return _dump(task_tools.get_api_case(repo, ac_id))

    def coverage_report(service: str = "", module: str = "", page: int = 1) -> str:
        """覆盖率：验证点覆盖状态 + 未被接口用例引用的接口清单（分页）。补覆盖任务先调这个。"""
        return _dump(task_tools.coverage_report(repo, service, module, page))

    def list_requirement_points(status: str = "", page: int = 1) -> str:
        """需求点清单 + 覆盖状态（分页上限 50）。"""
        return _dump(task_tools.list_requirement_points(repo, status, page))

    def search_knowledge(keyword: str) -> str:
        """检索知识库（只返回 active 条目），命中段落带出处文件/来源/生效日期。"""
        return _dump(task_tools.search_knowledge(repo, keyword))

    def search_requirements(keyword: str) -> str:
        """检索历史需求，命中段落带出处文件和日期。"""
        return _dump(task_tools.search_requirements(repo, keyword))

    def list_environments() -> str:
        """环境清单（id/名称/服务地址/是否有登录配置/是否生产，不含密码）。执行类步骤选环境先调这个。"""
        with _db() as db:
            return _dump(task_tools.list_environments(db, project_id))

    def list_executions(status: str = "", since: str = "", page: int = 1) -> str:
        """执行记录（分页上限 50）。status=failed 查失败（重跑任务），since 为 ISO 日期时间。"""
        with _db() as db:
            return _dump(task_tools.list_executions(db, project_id, status, since, page))

    def list_impacts(status: str = "pending", page: int = 1) -> str:
        """变更影响清单（默认 pending，分页上限 50）。"""
        with _db() as db:
            return _dump(task_tools.list_impacts(db, project_id, status, page))

    def create_draft(kind: str, payload_json: str) -> str:
        """提交草案（AI 产出只能进草案）。返回门禁预检结果，Error 必须修正后重新提交。

        多条草案全部保留在 captured["payloads"] 列表（批量计划不再互相覆盖）；
        同 kind 同标题视为门禁修正重提，原地替换旧版不重复计数；
        captured["payload"] 保留最后一条，兼容修订/自愈等单条路径。
        """
        payload = json.loads(payload_json)
        captured["kind"], captured["payload"] = kind, payload
        entries = captured.setdefault("payloads", [])
        title = str(payload.get("title") or payload.get("id") or "")
        for entry in entries:
            if entry["kind"] == kind and title and \
                    str(entry["payload"].get("title") or entry["payload"].get("id") or "") == title:
                entry["payload"] = payload
                break
        else:
            entries.append({"kind": kind, "payload": payload})
        result = gates.run_gates(repo, kind, payload)
        return json.dumps(result.to_dict(), ensure_ascii=False)

    def list_functions() -> str:
        """可用函数清单（内置+项目 functions/，重名项目优先；source=func 时先查这里）。"""
        return _dump(task_tools.list_functions(repo))

    def get_report(execution_id: int) -> str:
        """按执行 id 读报告摘要（失败步骤/断言，已脱敏）。"""
        if report and int(report.get("execution_id") or 0) == int(execution_id):
            return _dump(report)
        with _db() as db:
            return _dump(task_tools.get_report(db, project_id, execution_id))

    pool = {f.__name__: f for f in (
        list_contracts, get_contract, count_contracts, list_functional_cases,
        get_functional_case, list_api_cases, get_api_case, coverage_report,
        list_requirement_points, search_knowledge, search_requirements,
        list_environments, list_executions, list_impacts, create_draft,
        list_functions, get_report)}

    def _logged(fn):
        @functools.wraps(fn)  # __wrapped__ 让 function_tool 按原签名生成 schema
        def wrapper(*args, **kwargs):
            started = time.time()
            try:
                out = fn(*args, **kwargs)
                status = "ok"
                return out
            except Exception as e:  # 工具错误回人话，模型能读懂并调整，不抛异常
                status = f"{type(e).__name__}: {e}"
                return f"工具 {fn.__name__} 调用失败：{status}"
            finally:
                captured.setdefault("tool_calls", []).append({
                    "tool": fn.__name__,
                    "input": mask.mask_text(json.dumps(
                        {"args": args, "kwargs": kwargs},
                        ensure_ascii=False, default=str))[:200],
                    "output": status[:200],
                    "duration_ms": int((time.time() - started) * 1000)})
        return wrapper

    return [function_tool(_logged(pool[n])) for n in names]


def _search_md(base: Path, keyword: str) -> list[dict]:
    hits = []
    if base.exists():
        for f in sorted(base.rglob("*.md")):
            text = f.read_text(encoding="utf-8", errors="ignore")
            for line in text.splitlines():
                if keyword and keyword in line:
                    hits.append({"file": str(f.relative_to(base.parent)), "line": line.strip()[:200]})
                    if len(hits) >= 20:
                        return hits
    return hits



TASK_AGENT_RULES = """你是通用任务 Agent。用户一句话任务，你先用只读工具摸清范围，再输出结构化任务计划等用户确认；你不能直接执行，执行由平台按确认后的计划逐步跑。

可用步骤工具（tool 字段只能填这些，args 按说明填）：
- 只读（kind=readonly）：list_contracts{keyword,service,module,method,page} / get_contract{api_key} / count_contracts{service,module,method} / list_functional_cases{keyword,page} / get_functional_case{fc_id} / list_api_cases{keyword,tag,page} / get_api_case{ac_id} / coverage_report{service,module,page} / list_requirement_points{status,page} / search_knowledge{keyword} / search_requirements{keyword} / list_environments{} / list_executions{status,since,page} / get_report{execution_id} / list_impacts{status,page} / list_functions{}
- 执行（kind=execute，须用户确认范围+环境）：inspect_apis{service,module,method,keyword,environment_id,concurrency,login_case_id,auth_headers} 接口巡检逐个调用（需登录时传 login_case_id 指向带 login:true 前置的用例，整批只登一次；auth_headers 为模板如 {"Authorization":"Bearer {token}"}，cookie 登录不用传）；run_api_cases{ac_ids 或 fc_ids/tags 筛选,environment_id,concurrency} 批量执行接口用例；rerun_failed{since,environment_id} 重跑失败用例；sync_apifox{services:[服务名]} 同步接口库；detect_changes{} 本地变更检测生成影响清单
- 草案（kind=draft，产出进草案、采纳才落盘）：generate_functional_cases{requirement_file 或 requirement_text,instruction}；generate_api_cases{fc_ids:[...],instruction} 逐功能用例生成接口用例草案；generate_case_for_api{api_keys:[...],instruction} 逐接口补用例草案（批量一步传全部 api_keys，不要一接口一步）；「巡检失败的生成草案」这类失败清单计划时未知的，用 generate_case_for_api{failed_from_step:"巡检步骤id",instruction}，平台执行时取该巡检步骤的失败清单
- 模型（kind=model）：summarize{} 汇总前面步骤结果下结论

规划规则：
1. 先调只读工具摸清真实范围（接口数/覆盖/失败记录/环境），understanding 写清范围与计数，不许凭空估数；列表工具分页上限 50，摸总数用 count 类工具，不要逐页拉全量。
2. 步骤上限 8，批量动作一步完成（范围条件交给平台展开计数，不要逐个枚举几百个 api_key；补覆盖的 api_keys 可枚举未覆盖清单）。
3. 执行类步骤必须定环境：先 list_environments；只有一个环境就用它；多个且用户没指定时，在 questions 里提问选哪个环境（severity=high），environment_id 先填 0；没有环境时在 risks 说明需先建环境。生产环境在 risks 明示。
4. 巡检默认只巡 GET（method="GET"）；用户明确说全部接口/含写接口时才放开 method，并在 risks 明示写接口副作用。必填参数无示例值的接口平台会跳过，risks 里提一句。
5. 最后一步放 summarize 汇总（纯查询任务可只用只读步骤+summarize）。
6. 删除、采纳草案、改环境/设置配置没有工具：这类诉求 steps 给空数组，understanding 说明去对应页面操作，不要编造工具。
7. risks 写真实副作用（对某环境发多少次请求、生成多少草案、同步会改接口库）；questions 只问真正缺失的关键信息并给 suggested_default。
8. 工具名只能用上面清单里的，禁止 glob/read/bash 等未提供工具。"""

# ---------- Agent 定义（writer/reviewer/需求分析/接口规划，配置网关即走真实模型） ----------
def build_agents(repo: Path, captured: dict, report: dict | None = None,
                 tool_overrides: dict | None = None, project_id: int | None = None,
                 task_mode: str = "plan") -> dict:
    cfg = current_config()

    def settings_for(key):
        # GLM 思考模式耗时数十秒且易截断/散文输出，关思考（实测 64s→3s）
        if "glm" in (ai_settings.agent_config(key)["model"] or "").lower():
            return ModelSettings(extra_body={"thinking": {"type": "disabled"}})
        return ModelSettings()

    def model_for(key):
        """每 Agent 生效模型：一律用 OpenAIChatCompletionsModel 兼容包装。

        自定义 OpenAI 兼容网关下模型 ID 常带厂商前缀（如 deepseek-ai/xxx），
        若把模型名以字符串交给 Agents SDK，它会把 / 前段当 provider 解析并报
        Unknown prefix；显式包装把完整模型 ID 原样透传给网关，不做前缀解析。
        """
        ac = ai_settings.agent_config(key)
        if ac["base_url"] and ac["api_key"] and ac["model"]:
            return OpenAIChatCompletionsModel(
                model=ac["model"],
                openai_client=_gateway_client(ac["base_url"], ac["api_key"],
                                              ac["timeout_seconds"]))
        return ac["model"]  # 未配网关（mock）不会真正调用，保留字符串占位

    agents = {
        "requirement_analyst": Agent(
            name="需求分析", model=model_for("requirement_analyst"), model_settings=settings_for("requirement_analyst"), output_type=PlanOut,
            instructions=("你是需求评审 Agent。先评审需求再出生成计划，不许拿到需求直接拆用例。"
                          "评审四维输出 review_findings：completeness 完整性（缺失的规则/边界/异常流）、"
                          "consistency 一致性（与历史需求/知识库冲突，evidence 写双方口径与出处文件，不自行选边）、"
                          "testability 可测性（预期不可验证的表述，如及时/正常/合理）、"
                          "risk 风险点（资金冻结/状态流转/并发重复提交/交易时段等金融场景）；"
                          "每项给 severity（high/medium/low）。需要用户拍板的输出 review_questions："
                          "question + why（为什么重要、影响哪些用例）+ suggested_default（仅 medium/low 工程细节可给简短参考思路，high 严重度业务/资金/政策/冲突项严禁替用户编造默认答案，suggested_default 必须留空字符串）+ severity，"
                          "资金口径/数值政策/待确认事项/异常流/口径冲突类定 high。评审后把需求拆成需求点 requirement_points：每点一个可独立验证的业务规则，含 title/rule（规则摘要）/boundary（边界异常）/source_excerpt（需求原文段落摘录）；用户可在计划卡增删改点。最后输出生成计划 items。"
                          f"{SYSTEM_RULES}"),
            tools=_tools(repo, ["search_requirements", "search_knowledge"], captured)),
        "api_planner": Agent(
            name="接口规划", model=model_for("api_planner"), model_settings=settings_for("api_planner"), output_type=PlanOut,
            instructions=f"你是接口规划 Agent。根据功能用例查接口库，规划要用哪些接口、缺什么，输出计划。{SYSTEM_RULES}",
            tools=_tools(repo, ["list_contracts", "get_contract", "get_functional_case"], captured)),
        "fc_writer": Agent(
            name="功能用例writer", model=model_for("fc_writer"), model_settings=settings_for("fc_writer"), output_type=DraftOut,
            instructions=(f"你是功能用例 writer。根据需求规则生成/修订功能用例草案，调 create_draft 提交，"
                          f"payload 含 title/preconditions/steps/verification_points[{{id,expect}}]。"
                          f"批量计划平台会逐条调用你：每轮只生成当前条目对应的一条功能用例并提交，"
                          f"requirement_points 只填与本条真正相关的需求点编号，不要把全部需求点挂到一条上；"
                          f"若计划含 unresolved_questions（待业务确认项），涉及未确认口径的步骤或验证点必须显式标注 [待业务确认]，严禁自行编造具体数值或业务政策；"
                          f"create_draft 返回门禁 Error 时保持同标题修正后重新提交。{SYSTEM_RULES}"),
            tools=_tools(repo, ["get_functional_case", "search_requirements", "search_knowledge", "create_draft"], captured)),
        "fc_reviewer": Agent(
            name="功能用例reviewer", model=model_for("fc_reviewer"), model_settings=settings_for("fc_reviewer"), output_type=ReviewOut,
            instructions="你是功能用例 reviewer，独立审稿：冗余、逻辑、覆盖缺口。只给结构化意见，不改稿。",
            tools=[]),
        # ac_writer 只给 get_contract+create_draft：功能用例全文/计划接口字段表/函数清单
        # 由平台预取注入（见 _ac_material），不给 list/search 类探索工具，小模型易在探索里打转不收尾。
        # 修订/自愈同样注入当前草案引用接口的字段表，收窄不丢能力；计划外接口仍可 get_contract 补查。
        "ac_writer": Agent(
            name="接口用例writer", model=model_for("ac_writer"), model_settings=settings_for("ac_writer"), output_type=DraftOut,
            instructions=(f"你是接口用例 writer。根据注入的功能用例全文+接口字段表生成/修订接口用例草案（YAML 结构 JSON），调 create_draft 提交；"
                          f"前置条件必须落 setup、账号池 pick_account 或 include 已有子用例（params 覆盖 constant、extract 映射、teardown_policy defer/skip）；covers 带 point/fc_version/point_hash/type。"
                          f"账号池是账号字符串列表：pick_account 只用于取 cust_id（args 只写 pool，不要写 field=password，池里没有密码）。"
                          f"需要登录时把登录接口写成 setup 第一步并标 login: true，extract 提取 token（如 token: data.token），后续步骤 headers 用 ref 引用（如 Authorization: {{source: ref, ref: 登录.token}}，需要 Bearer 前缀用 {{source: func, func: bearer, args: {{token: {{source: ref, ref: 登录.token}}}}}}）；cookie 登录 extract 用 {{header: set-cookie}} 或靠响应 cookie 自动携带。不要假设环境自动登录，环境没有登录配置。不同系统（用户端/管理后台）各写各的登录前置，可 include 已有登录子用例复用。登录密码用 constant 填示例密码或 ${{ENV_LOGIN_PASSWORD}}。接口字段表 body_content_type 是 application/x-www-form-urlencoded 时步骤必须加 body_type: form（表单提交，如很多登录接口），body 仍写字段对象。body_content_type 是 multipart/form-data 时步骤必须加 body_type: multipart（文件上传，如开户资料/图片上传），body 仍写字段对象，format: binary 的文件字段用 {{source: file, file: 文件名}} 引用项目 files/ 下文件，普通字段照常写 constant 等来源。"
                          f"收尾预算（写死）：注入材料足够时第一步就直接 create_draft，不要先探索；"
                          f"只有要用注入材料之外的接口时才 get_contract 补查，最多补查 2 次、同一接口不许重复查；"
                          f"create_draft 返回门禁 Error 时只按错误修正后重新提交，不要重新探索；"
                          f"create_draft 提交成功后立即收尾，只输出 DraftOut JSON，不再调任何工具。{SYSTEM_RULES}"),
            tools=_tools(repo, (tool_overrides or {}).get(
                "ac_writer", ["get_contract", "create_draft"]), captured)),
        "ac_reviewer": Agent(
            name="接口用例reviewer", model=model_for("ac_reviewer"), model_settings=settings_for("ac_reviewer"), output_type=ReviewOut,
            instructions="你是接口用例 reviewer，独立审稿：断言强度、假覆盖、编造字段。只给结构化意见，不改稿。",
            tools=_tools(repo, ["get_contract"], captured)),
        "change_sync": Agent(
            name="变更同步", model=model_for("change_sync"), model_settings=settings_for("change_sync"), output_type=DraftOut,
            instructions=("你是变更同步 Agent。输入是变更影响（接口库字段 diff 或功能用例验证点变更）"
                          "+原接口用例 YAML 全文。只做最小修订：字段改名按映射改参数/断言/提取路径，"
                          "新增必填字段补合理参数，删除字段移除引用，验证点预期变化同步调整断言期望；"
                          "不许改无关步骤、不许编造字段，改完调 create_draft 提交完整草案。"
                          f"{SYSTEM_RULES}"),
            tools=_tools(repo, ["get_contract", "get_functional_case", "create_draft"], captured)),
        "knowledge_qa": Agent(
            name="知识问答", model=model_for("knowledge_qa"), model_settings=settings_for("knowledge_qa"), output_type=KnowledgeAnswerOut,
            instructions=("你是知识问答 Agent。先调 search_knowledge 与 search_requirements 检索，"
                          "只依据命中的 active 知识与历史需求回答业务规则问题，"
                          "每条结论标注出处文件；没命中就明说未命中，不许编造。"
                          "口径冲突时呈现双方口径与出处，不自行选边。"),
            tools=_tools(repo, ["search_knowledge", "search_requirements"], captured)),
        "knowledge_writer": Agent(
            name="知识writer", model=model_for("knowledge_writer"), model_settings=settings_for("knowledge_writer"), output_type=DraftOut,
            instructions=("你是知识 writer。根据给定材料生成/修订知识条目草案并调 create_draft 提交，"
                          "payload 含 title/content/source_type/source_ref/effective_date/status/supersedes；"
                          "正文写清规则与出处，与已有知识冲突时标 CONFLICT 行不覆盖。"),
            tools=_tools(repo, ["search_knowledge", "search_requirements", "create_draft"], captured)),
        "failure_analyst": Agent(
            name="失败分析", model=model_for("failure_analyst"), model_settings=settings_for("failure_analyst"), output_type=FailureAnalysisOut,
            instructions=("你是失败分析 Agent。先调 get_report 读执行报告（已脱敏），必要时调 get_contract "
                          "核对字段口径，把失败分流为 defect（缺陷）/ case_issue（用例问题）/ "
                          "environment（环境问题）三类之一，给出证据与修复建议。"
                          "连接失败、超时、401/403、登录失败、前置数据不满足归环境问题；"
                          "接口正常返回但断言期望与实际不一致、引用/参数/SQL 写错归用例问题；"
                          "业务字段为空、状态流转错误、资金增量不一致归缺陷。不要编造报告里没有的事实。"),
            tools=_tools(repo, ["get_report", "get_contract"], captured, report=report,
                         project_id=project_id)),
    }
    # 通用任务 Agent：规划阶段只有只读工具（确认前零执行）；汇总阶段同样只读，
    # 执行类动作由平台调度器按已确认计划调用，不经模型手。
    agents["task_agent"] = Agent(
        name="通用任务", model=model_for("task_agent"),
        model_settings=settings_for("task_agent"),
        output_type=TaskSummaryOut if task_mode == "summarize" else TaskPlanOut,
        instructions=(TASK_AGENT_RULES if task_mode != "summarize" else
                      "你是通用任务汇总 Agent。根据各步骤结果写汇总结论：summary 一段话说清"
                      "做了什么、结果如何；findings 列关键发现（失败分类/未覆盖/异常）；"
                      "next_actions 列建议下一步。只依据给定的步骤结果，不编造数字。"),
        tools=_tools(repo, READONLY_TOOLS, captured, project_id=project_id))
    # 真实小模型（如 glm-4.5-flash）容易输出 Markdown 散文而非结构化 JSON，
    # 且思考模式耗时长、易截断：统一强化 JSON-only 指令，GLM 关思考。
    for key, agent in agents.items():
        agent.instructions = (agent.instructions or "") + (
            "最终回复只能是符合输出结构的 JSON 对象本身：不要 Markdown 标题、"
            "不要代码围栏、不要任何解释文字，第一个字符必须是 {、最后一个字符必须是 }。")
    return agents



def _extract_json(text: str) -> dict:
    """从模型回复里抽 JSON 对象：去代码围栏、截取首尾大括号。"""
    s = re.sub(r"```(?:json)?", "", str(text or "")).strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("回复里没有 JSON 对象")
    return json.loads(s[start:end + 1])


def _coerce_output(output_type, text: str):
    """小模型结构化输出容错：字段形态纠偏后按输出模型校验。
    常见偏差：review_findings 按类别分组 dict、payload_json 直接给对象、
    items/clarifications 里塞 dict、summary 缺失。"""
    data = _extract_json(text)
    if not isinstance(data, dict):
        raise ValueError("JSON 不是对象")
    if isinstance(data.get("payload_json"), (dict, list)):
        data["payload_json"] = json.dumps(data["payload_json"], ensure_ascii=False)
    for field in ("review_findings", "findings"):
        v = data.get(field)
        if isinstance(v, dict):  # {completeness: {severity, issues:[...]}} 分组形态
            flat = []
            for cat, val in v.items():
                if isinstance(val, dict):
                    for issue in val.get("issues") or val.get("items") or []:
                        flat.append({"category": cat, "severity": val.get("severity", "medium"),
                                     "title": str(issue), "target": str(issue),
                                     "action": "确认后补充", "reason": str(issue)})
                    if not (val.get("issues") or val.get("items")) and val.get("title"):
                        flat.append({"category": cat, **val})
                elif isinstance(val, list):
                    flat += [{"category": cat, **i} if isinstance(i, dict)
                             else {"category": cat, "title": str(i), "target": str(i),
                                   "action": "确认后补充", "reason": str(i)} for i in val]
            data[field] = flat
    v = data.get("review_questions")
    if isinstance(v, dict):
        flat = []
        for cat, val in v.items():
            for i in (val if isinstance(val, list) else [val]):
                flat.append({"category": cat, **i} if isinstance(i, dict)
                            else {"category": cat, "question": str(i)})
        data["review_questions"] = flat
    for field in ("items", "clarifications", "apis", "citations", "evidence", "suggestions"):
        v = data.get(field)
        if isinstance(v, list):
            data[field] = [str(i.get("title") or i.get("question") or i.get("name") or i)
                           if isinstance(i, dict) else str(i) for i in v]
        elif isinstance(v, str) and v:
            data[field] = [v]
    if output_type is TaskPlanOut:
        if isinstance(data.get("steps"), dict):
            data["steps"] = list(data["steps"].values())
        for step in data.get("steps") or []:
            if isinstance(step, dict):
                if isinstance(step.get("args"), str):
                    try:
                        step["args"] = json.loads(step["args"]) if step["args"].strip() else {}
                    except ValueError:
                        step["args"] = {}
                step.setdefault("title", step.get("tool", "步骤"))
        for field in ("risks",):
            if isinstance(data.get(field), str) and data[field]:
                data[field] = [data[field]]
        qs = data.get("questions")
        if isinstance(qs, list):
            data["questions"] = [{"question": q} if isinstance(q, str) else q for q in qs]
        if not data.get("task_summary"):
            data["task_summary"] = data.get("summary") or "通用任务"
    if isinstance(data.get("requirement_points"), dict):
        data["requirement_points"] = list(data["requirement_points"].values())
    if output_type is PlanOut and not data.get("summary"):
        data["summary"] = "需求评审与生成计划"
    if output_type is DraftOut and not data.get("payload_json"):
        # 模型把草案字段直接平铺在顶层
        data = {"payload_json": json.dumps(data, ensure_ascii=False),
                "summary": str(data.get("summary") or "")}
    return output_type.model_validate(data)


def _ac_material(repo: Path, plan: dict | None = None, payload: dict | None = None) -> dict:
    """接口用例 writer 预取材料：功能用例全文 + 计划/草案选中接口的字段表全文 + 可用函数清单。

    确定性减负：writer 不必自己 list/search 探索才能开工（小模型实测会在探索里
    反复调工具不提交 create_draft，10 轮耗尽）。只注入选中的接口控制体积；
    定位不到功能用例/接口时在材料里明说兜底口径，不让模型编造。"""
    plan, payload = plan or {}, payload or {}
    fc_ids = [plan.get("fc_id"), (plan.get("fc") or {}).get("id")]
    fc_ids += re.findall(r"FC-\d+", json.dumps(
        {k: plan.get(k) for k in ("summary", "items", "instruction")}, ensure_ascii=False))
    fc_ids += [str(c.get("point", "")).rsplit("-V", 1)[0]
               for c in payload.get("covers") or [] if isinstance(c, dict)]
    fcs = cases.scan_functional_cases(repo)
    fc = next((f for fid in fc_ids if fid for f in fcs if f["id"] == fid), None)
    if fc is None and (plan.get("fc") or {}).get("verification_points"):
        fc = plan["fc"]  # 计划里带的功能用例全文（尚未落盘时）
    wanted = list(plan.get("apis") or [])
    wanted += [s.get("api") for _, s in gates.all_steps(payload) if s.get("api")]
    ops = contract.scan_contracts(repo)
    contracts, missing, seen = [], [], set()
    for name in dict.fromkeys(str(w) for w in wanted if w):
        op = next((o for o in ops if o["api_key"] == name), None) or next(
            (o for o in ops if name in o["api_key"] or o["api_key"] in name
             or (o["summary"] and name == o["summary"])), None)
        if op is None:
            missing.append(name)
        elif op["api_key"] not in seen:
            seen.add(op["api_key"])
            contracts.append({k: v for k, v in op.items() if k != "source_file"})
    overflow = [c["api_key"] for c in contracts[12:]]
    funcs, func_chars = [], 0
    for fn in functions.list_functions(repo):
        func_chars += len(json.dumps(fn, ensure_ascii=False))
        if func_chars > 4000:
            break
        funcs.append(fn)
    material = {"contracts": contracts[:12], "available_functions": funcs}
    if fc:
        material["functional_case"] = fc
    else:
        material["functional_case_missing"] = (
            "未定位到关联功能用例：不要编造验证点编号，covers 只填计划中明确出现的"
            "验证点编号，没有就留空并在 summary 说明待人工关联功能用例。")
    if missing:
        material["apis_not_in_contract_library"] = missing + [
            "以上接口在接口库里不存在，不要编造其字段；改用已注入接口，"
            "确需计划外接口时 get_contract 补查（最多 2 次）。"]
    if overflow:
        material["contracts_not_injected_over_limit"] = overflow + [
            "接口过多只注入前 12 个字段表，其余确需使用时 get_contract 补查（最多 2 次），"
            "优先只用已注入接口完成草案。"]
    return material


def _ac_prompt(task: str, material: dict) -> str:
    return (task + "\n\n平台已预取以下材料（功能用例全文/选中接口字段表/可用函数清单），"
            "足够生成草案：第一步就调 create_draft(kind=\"api_case\") 提交完整草案，"
            "不要先探索；只有要用材料之外的接口时才 get_contract 补查（最多 2 次）；"
            "提交成功后只输出 DraftOut JSON 收尾。\n预取材料："
            + json.dumps(material, ensure_ascii=False, default=str))


async def _run_agent(repo, agent_key, prompt, captured, fallback_prompt=None,
                     project_id=None, task_mode='plan'):
    """跑 Agent；fallback_prompt 非空时（仅接口用例 writer 传入），超轮次且无已提交
    草案做一次受控兜底：只给 create_draft 一个工具、3 轮、必须立即提交。
    其他 Agent 不传 fallback_prompt，路径与原来一致。"""
    try:
        return await _run_agent_once(repo, agent_key, prompt, captured, max_turns=10,
                                     project_id=project_id, task_mode=task_mode)
    except Exception as e:
        if type(e).__name__ != "MaxTurnsExceeded" or captured.get("payload") \
                or not fallback_prompt:
            raise
    try:
        return await _run_agent_once(
            repo, agent_key, fallback_prompt, captured, max_turns=3,
            tool_overrides={agent_key: ["create_draft"]})
    except Exception as e:
        if captured.get("payload"):
            return DraftOut(payload_json=json.dumps(captured["payload"], ensure_ascii=False),
                            summary="草案已提交（模型未正常收尾，平台回收已提交草案）")
        if isinstance(e, ModelGatewayError):
            raise
        raise RuntimeError(
            "接口用例 writer 多轮调用工具未提交草案，平台已用仅 create_draft 工具"
            f"兜底重试仍未提交（{type(e).__name__}: {str(e)[:200]}）。"
            "请换更强的模型，或缩小计划选中的接口数后重试。") from e


async def _run_agent_once(repo, agent_key, prompt, captured, max_turns=10,
                          tool_overrides=None, project_id=None, task_mode="plan"):
    """跑 Agent 并容错解析结构化输出：不靠 SDK 严格解析（小模型爱加代码围栏/
    分组 dict，SDK 直接判 Invalid JSON），拿原始文本自己抽 JSON+纠偏校验，
    解析失败带 schema 纠正重试一次。"""
    agent = build_agents(repo, captured, tool_overrides=tool_overrides,
                         project_id=project_id, task_mode=task_mode)[agent_key]
    if tool_overrides:
        agent.instructions = (agent.instructions or "") + (
            "本轮你只有 create_draft 一个工具，没有任何查询工具："
            "用已注入材料现在必须调 create_draft 提交完整草案，提交后只输出 DraftOut JSON。")
    output_type = agent.output_type
    agent.output_type = None  # 原始文本输出，解析归平台
    schema = json.dumps(output_type.model_json_schema(), ensure_ascii=False) if output_type else ""
    full = prompt + (f"\n\n最终回复的 JSON 结构（JSON Schema）：{schema}" if schema else "")
    tool_names = [getattr(t, "name", str(t)) for t in (agent.tools or [])]
    full += (f"\n\n你只能调用这些工具：{', '.join(tool_names) or '（无工具，直接回复）'}。"
             "禁止调用 glob/read/grep/bash 等未提供的工具。")
    last_err = None
    for attempt in range(3):
        try:
            # 429/5xx 退避重试在 _runner_run 内，最终失败抛 ModelGatewayError
            result = await _runner_run(agent, full, max_turns=max_turns)
        except Exception as e:
            if type(e).__name__ == "MaxTurnsExceeded" and captured.get("payload"):
                # 小模型调完 create_draft 还在打转：已提交草案可直接用
                return DraftOut(payload_json=json.dumps(captured["payload"], ensure_ascii=False),
                                summary="草案已提交（模型未正常收尾，平台回收已提交草案）")
            if type(e).__name__ == "ModelBehaviorError" and "not found" in str(e) \
                    and attempt < 2:
                # 模型幻觉调用未提供的工具（glob/read 等）：纠正后重试，不直接失败
                full = (prompt + f"\n\n注意：上一次你调用了不存在的工具（{str(e)[:120]}）。"
                        f"你只能调用这些工具：{', '.join(tool_names) or '（无）'}，"
                        "禁止 glob/read/grep/bash。"
                        + (f"最终只输出符合此 JSON Schema 的 JSON：{schema}" if schema else ""))
                continue
            raise
        if not output_type:
            return result.final_output
        try:
            return _coerce_output(output_type, result.final_output)
        except Exception as e:
            last_err = e
            full = (prompt + f"\n\n注意：上一次回复解析失败（{str(e)[:200]}）。"
                    f"严格按此 JSON Schema 只输出 JSON 对象本身，不要围栏不要解释：{schema}")
    raise RuntimeError(f"模型结构化输出解析失败（重试1次仍失败）：{last_err}")


# ---------- 对外接口：plan / generate / revise / review（mock 与真实同签名） ----------
async def make_plan(repo: Path, intent: str, ctx: dict) -> tuple[dict, list]:
    """返回 (plan, tool_calls)。ctx: requirement_text/requirement_file/fc/instruction"""
    started = time.time()
    if ai_mode() == "real":
        key = "requirement_analyst" if intent == "functional_case" else "api_planner"
        out = await _run_agent(repo, key, json.dumps(ctx, ensure_ascii=False, default=str), {})
        plan = {"intent": intent, "summary": out.summary, "items": out.items,
                "apis": out.apis, "clarifications": out.clarifications,
                "requirement_points": _normalize_points(
                    [r.model_dump() for r in out.requirement_points], ctx)
                if intent == "functional_case" else [],
                "review": _normalize_review(
                    [f.model_dump() for f in out.review_findings],
                    [q.model_dump() for q in out.review_questions], ctx, "real")
                if intent == "functional_case" else None,
                **_plan_ctx(ctx),
                **{k: ctx[k] for k in ("context", "conflicts", "references",
                                       "referenced_files", "knowledge_hits") if ctx.get(k)}}
        if ctx.get("requirement_points"):
            plan["requirement_points"] = ctx["requirement_points"]
        return plan, [{"tool": key, "output": out.summary, "duration_ms": int((time.time() - started) * 1000)}]
    plan, tools = _mock_plan(repo, intent, ctx)
    if ctx.get("requirement_points"):
        plan["requirement_points"] = ctx["requirement_points"]
    return plan, tools


def _captured_payloads(captured: dict, kind: str) -> list[dict]:
    """本轮 create_draft 提交的全部草案（同标题修正版已原地替换，见 _tools）。"""
    return [e["payload"] for e in captured.get("payloads") or [] if e["kind"] == kind]


def _bigrams(text: str) -> set:
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", str(text or ""))
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _overlap_score(a: str, b: str) -> int:
    return len(_bigrams(a) & _bigrams(b))


def _attach_requirement_points(payload: dict, plan: dict, item_text: str = ""):
    """功能用例需求点关联兜底：模型填了合法编号就保留；漏填时按标题/规则
    与用例文本的词组重叠匹配真正相关的点，不再把全部需求点挂到每条用例。"""
    points = [r for r in plan.get("requirement_points") or [] if r.get("id")]
    if not points:
        return
    known = {r["id"] for r in points}
    filled = [pid for pid in payload.get("requirement_points") or [] if pid in known]
    if filled:
        payload["requirement_points"] = filled
        return
    text = item_text + " " + json.dumps(payload, ensure_ascii=False)
    matched = []
    for r in points:
        point_text = f"{r.get('title', '')} {r.get('rule', '')} {r.get('boundary', '')}"
        if (r.get("title") and r["title"] in text) or _overlap_score(point_text, text) >= 6:
            matched.append(r["id"])
    payload["requirement_points"] = matched or ([points[0]["id"]] if len(points) == 1 else [])


def _fc_subplan(plan: dict, item: str) -> dict:
    """批量逐条生成时的单条子计划：只带本条相关需求点与必要上下文，
    不把整份计划（含需求全文 context）逐条重复塞给模型烧额度。"""
    points = plan.get("requirement_points") or []
    scored = sorted(points, key=lambda r: -_overlap_score(
        f"{r.get('title', '')} {r.get('rule', '')}", item))
    related = [r for r in scored if _overlap_score(
        f"{r.get('title', '')} {r.get('rule', '')}", item) >= 3][:3]
    keep = ("intent", "summary", "apis", "clarifications", "requirement_file",
            "instruction", "clarification_conclusions", "unresolved_questions",
            "references", "referenced_files", "knowledge_hits")
    sub = {k: plan[k] for k in keep if plan.get(k)}
    sub["items"] = [item]
    sub["requirement_points"] = related or points
    return sub


async def generate_payloads(repo: Path, plan: dict, progress_cb=None) -> tuple[list[dict], list]:
    """按计划生成草案 payload 列表。

    功能用例批量计划按 items 逐条串行调用 fc_writer（网关限流下不并发），
    每条 create_draft 提交的草案全部保留，不再单 payload 互相覆盖只剩 1 条；
    单条失败不丢其余已生成草案，失败条目记入 tool_calls。接口用例一轮生成，
    模型若提交多条不同标题草案同样全部保留。
    """
    if ai_mode() != "real":
        return _mock_generate(repo, plan)
    if plan["intent"] == "functional_case" and len(plan.get("items") or []) > 1:
        payloads, failures, last_exc = [], [], None
        items = plan["items"]
        for i, item in enumerate(items, 1):
            if progress_cb:
                progress_cb(2, f"正在调用大模型生成功能用例草案（第 {i}/{len(items)} 条：{str(item)[:28]}）…")
            captured = {}
            prompt = (f"批量计划共 {len(items)} 条，本轮只生成第 {i} 条功能用例并调 "
                      f"create_draft(kind=\"functional_case\") 提交这一条，不要生成其他条目。"
                      f"本条计划：{item}\n子计划：" +
                      json.dumps(_fc_subplan(plan, item), ensure_ascii=False, default=str))
            try:
                await _run_agent(repo, "fc_writer", prompt, captured)
                got = _captured_payloads(captured, "functional_case")
                if not got:
                    raise RuntimeError("fc_writer 未调 create_draft 提交草案")
            except Exception as e:
                last_exc = e
                failures.append(f"第 {i} 条「{str(item)[:40]}」失败："
                                f"{type(e).__name__}: {str(e)[:160]}")
                continue
            for payload in got:
                _attach_requirement_points(payload, plan, item)
                payloads.append(payload)
        if not payloads:
            if isinstance(last_exc, ModelGatewayError):
                raise last_exc
            raise RuntimeError("批量生成全部失败：" + "；".join(failures))
        output = f"按计划 {len(items)} 条逐条生成，提交 {len(payloads)} 条功能用例草案"
        if failures:
            output += f"；{len(failures)} 条失败（" + "；".join(failures) + "）"
        return payloads, [{"tool": "create_draft", "output": output}]
    captured = {}
    key = "fc_writer" if plan["intent"] == "functional_case" else "ac_writer"
    prompt = "按计划生成草案并调 create_draft 提交。计划：" + \
        json.dumps(plan, ensure_ascii=False, default=str)
    fallback = None
    material = None
    if key == "ac_writer":
        material = _ac_material(repo, plan=plan)
        prompt = _ac_prompt(prompt, material)
        fallback = _ac_prompt(
            "上一轮你反复调用工具没有提交草案。现在必须提交完整草案，"
            "不许再做任何查询。计划：" + json.dumps(plan, ensure_ascii=False, default=str),
            material)
    out = await _run_agent(repo, key, prompt, captured, fallback_prompt=fallback)
    payloads = _captured_payloads(captured, plan["intent"]) or \
        [_extract_json(out.payload_json)]
    if plan["intent"] == "functional_case":
        for payload in payloads:
            _attach_requirement_points(payload, plan)
    tool_calls = [{"tool": "create_draft",
                   "output": f"{out.summary}（提交 {len(payloads)} 条草案）"}]
    if key == "ac_writer":
        fc = material.get("functional_case") or {}
        tool_calls.insert(0, {"tool": "prefetch", "output":
                              f"预取注入功能用例 {fc.get('id', '未定位到')} 全文、"
                              f"计划接口字段表 {len(material['contracts'])} 个、"
                              f"可用函数 {len(material['available_functions'])} 个"})
    return payloads, tool_calls


async def revise_payload(repo: Path, kind: str, current: dict, instruction: str,
                         gate_items: list, findings: list) -> tuple[dict, list]:
    """修订：输入当前草案全文 + 门禁/审稿意见 + 用户意见，不许只凭对话记忆重写。"""
    if ai_mode() == "real":
        captured = {}
        key = {"functional_case": "fc_writer", "knowledge": "knowledge_writer"}.get(kind, "ac_writer")
        prompt = json.dumps({"current_draft": current, "instruction": instruction,
                             "gate_items": gate_items, "review_findings": findings}, ensure_ascii=False)
        task = "修订草案并调 create_draft 提交：" + prompt
        fallback = None
        if kind == "api_case":  # 修订同样预取注入，ac_writer 收窄工具不丢字段依据
            material = _ac_material(repo, payload=current)
            task = _ac_prompt(task, material)
            fallback = _ac_prompt(
                "上一轮你反复调用工具没有提交草案。现在必须提交修订后的完整草案，"
                "不许再做任何查询。修订输入：" + prompt, material)
        out = await _run_agent(repo, key, task, captured, fallback_prompt=fallback)
        return captured.get("payload") or _extract_json(out.payload_json), [{"tool": "create_draft", "output": out.summary}]
    return _mock_revise(kind, current, instruction)


async def review_draft(repo: Path, kind: str, payload: dict) -> list[dict]:
    """reviewer 独立输入（只给草案+接口库/功能用例，不给 writer 历史）。失败由调用方重试1次。"""
    if "审稿失败测试" in str(payload.get("title") or ""):
        raise RuntimeError("reviewer 模拟失败（标题含审稿失败测试）")
    if ai_mode() == "real":
        key = "fc_reviewer" if kind in ("functional_case", "custom_function", "knowledge") else "ac_reviewer"
        ctx = {"draft": payload}
        if kind == "api_case":
            ctx["contracts"] = [o["api_key"] for o in contract.scan_contracts(repo)]
            ctx["functional_cases"] = cases.scan_functional_cases(repo)
        out = await _run_agent(repo, key, "独立审稿：" + json.dumps(ctx, ensure_ascii=False, default=str), {})
        return [f.model_dump() for f in out.findings]
    return _mock_review(kind, payload)


def _plan_ctx(ctx):
    return {k: ctx[k] for k in ("requirement_file", "fc_id", "instruction", "context",
                                "conflicts", "references", "referenced_files",
                                "knowledge_hits") if ctx.get(k)}


async def answer_knowledge(repo: Path, question: str) -> tuple[dict, list]:
    """知识问答（M6）：真实模式走知识问答 Agent，mock 走检索+出处组装。"""
    started = time.time()
    if ai_mode() == "real":
        out = await _run_agent(repo, "knowledge_qa", question, {})
        result = {"answer": out.answer, "citations": out.citations, "ai_mode": "real"}
        tool_calls = [{"tool": "knowledge_qa", "input": question[:50],
                       "output": f"引用 {len(out.citations)} 处出处",
                       "duration_ms": int((time.time() - started) * 1000)}]
        return result, tool_calls
    terms = knowledge.extract_terms(question)
    query = " ".join(terms) if terms else question
    kb_hits = knowledge.search_knowledge(repo, query, limit=5)
    req_hits = knowledge.search_requirements(repo, query, limit=5)
    lines, citations = [], []
    for h in kb_hits:
        lines.append(f"- {h['paragraph']}（出处 {h['file']}，{h['kb_id']}，"
                     f"来源 {h['source_type']}，生效 {h['effective_date'] or '-'}）")
        citations.append(h["file"])
    for h in req_hits:
        lines.append(f"- {h['paragraph']}（出处 {h['file']}，{h['date']}）")
        citations.append(h["file"])
    answer = ("根据知识库/历史需求：\n" + "\n".join(lines)) if lines else \
        "未在知识库（active 条目）/历史需求中命中相关规则。可以换个关键词，或把规则存入知识库后再问。"
    tool_calls = [
        {"tool": "search_knowledge", "input": query, "output": f"命中 {len(kb_hits)} 段 active 知识"},
        {"tool": "search_requirements", "input": query, "output": f"命中 {len(req_hits)} 段历史需求"}]
    return {"answer": answer, "citations": list(dict.fromkeys(citations)),
            "ai_mode": "mock"}, tool_calls


async def analyze_failure(repo: Path, report: dict) -> tuple[dict, list]:
    """失败分流：真实模式走失败分析 Agent（get_report 工具），mock 走规则分流替身。"""
    started = time.time()
    if ai_mode() == "real":
        agent = build_agents(repo, {}, report=report)["failure_analyst"]
        out = await _runner_run(
            agent, f"分析执行 #{report.get('execution_id')}（{report.get('api_case_id')}）的失败，"
                   "先调 get_report 读报告再分流。", max_turns=20)
        result = out.final_output.model_dump()
    else:
        result = _mock_triage(report)
    result.update(execution_id=report.get("execution_id"), api_case_id=report.get("api_case_id"),
                  ai_mode=ai_mode())
    tool_calls = [{"tool": "get_report", "input": report.get("execution_id"),
                   "output": f"{report.get('api_case_id')} {report.get('status')}"
                             f"（失败阶段 {report.get('failure_phase')}）"},
                  {"tool": "failure_analyst", "output": f"{result['category_label']}：{result['reason']}",
                   "duration_ms": int((time.time() - started) * 1000)}]
    return result, tool_calls



async def plan_task(repo: Path, project_id: int, task_text: str,
                    adjustment: str = "") -> tuple[dict, list]:
    """任务规划阶段：只读工具全集摸范围 → TaskPlanOut。mock 模式不模拟，由调用方提示配置模型。"""
    if ai_mode() != "real":
        raise RuntimeError("mock 模式任务 Agent 不可用")
    captured: dict = {}
    prompt = f"任务：{task_text}"
    if adjustment:
        prompt += f"\n用户对上一版计划的调整意见：{adjustment}（按调整后重新规划）"
    out = await _run_agent(repo, "task_agent", prompt, captured, project_id=project_id)
    return out.model_dump(), captured.get("tool_calls") or []


async def summarize_task(repo: Path, project_id: int, payload: dict) -> tuple[dict, list]:
    """任务汇总模型步骤。mock 模式（构造计划验证路径）用确定性汇总，不模拟规划。"""
    if ai_mode() != "real":
        lines = []
        for step in payload.get("steps") or []:
            result = step.get("result") or {}
            brief = result.get("message") or result.get("summary") or ""
            lines.append(f"{step.get('title')}：{step.get('status')}"
                         + (f"，{brief}" if brief else ""))
        return {"summary": "；".join(lines) or "任务已完成", "findings": [],
                "next_actions": []}, []
    captured: dict = {}
    out = await _run_agent(repo, "task_agent",
                           "汇总以下任务执行结果："
                           + json.dumps(payload, ensure_ascii=False, default=str)[:12000],
                           captured, project_id=project_id, task_mode="summarize")
    return out.model_dump(), captured.get("tool_calls") or []


def _mock_triage(report: dict) -> dict:
    """mock 规则分流（无网关替身）：缺陷 / 用例问题 / 环境问题。"""
    status = report.get("status")
    if status == "passed":
        return {"category": "none", "category_label": "无失败", "confidence": "high",
                "reason": "执行全部通过，无需分流。", "evidence": [], "suggestions": []}
    if status == "skipped":
        return {"category": "environment", "category_label": "环境问题", "confidence": "high",
                "reason": report.get("message") or "执行被跳过。",
                "evidence": [report.get("message") or "skipped"],
                "suggestions": ["在交易时段重跑，或确认用例 requires_trading_hours 是否必要。"]}
    steps = report.get("steps") or []
    bad = [s for s in steps if s.get("status") in ("failed", "error") and not s.get("ignored")]
    failed_asserts = [(s, a) for s in bad for a in s.get("assertions") or [] if not a.get("passed")]
    evidence = []
    for s in bad:
        if s.get("error"):
            evidence.append(f"[{s.get('phase')}] {s.get('name')}：{s['error']}")
    for s, a in failed_asserts:
        evidence.append(f"[{s.get('phase')}] {s.get('name')} 断言 {a.get('type')} "
                        f"{a.get('path') or a.get('column') or ''} {a.get('op')} "
                        f"期望 {a.get('expected')!r}，实际 {a.get('actual')!r}")
    text = " ".join(evidence) + " " + str(report.get("message") or "")
    phase = report.get("failure_phase")

    def out(category, label, confidence, reason, suggestions):
        return {"category": category, "category_label": label, "confidence": confidence,
                "reason": reason, "evidence": evidence[:8], "suggestions": suggestions}

    # 环境问题：登录/连接/超时/鉴权/前置数据
    if re.search(r"登录前置失败|401 重登失败|401|403|提取变量 .* 失败", text):
        return out("environment", "环境问题", "high",
                   "登录前置或鉴权失败，业务步骤未真正执行，先查用例 setup 登录步骤与账号密码。",
                   ["核对 setup 登录步骤（login: true）的接口/参数/extract 与 ENV 变量是否设置。",
                    "手工调登录接口确认账号可用。"])
    if re.search(r"请求失败|ConnectError|ConnectTimeout|ReadTimeout|Connection refused|"
                 r"Name or service not known|账号池.*(为空|全部被占用)|环境变量 .* 未设置|"
                 r"base_urls 未配置|未配置 db_config|DB 查询失败: (unable to open|no such table)", text):
        return out("environment", "环境问题", "high",
                   "连接/配置/资源类错误，被测服务或环境配置不可用，不是业务断言失败。",
                   ["确认被测服务已启动、base_urls 地址可达。", "核对环境 DB 连接、账号池与 ENV 变量。"])
    if phase == "setup":
        return out("environment", "环境问题", "medium",
                   "setup 前置条件不满足（账户状态/余额等），业务步骤未执行。",
                   ["检查账号池账号状态与资金，必要时换账号或先入金。",
                    "确认 setup 断言阈值与当前数据匹配。"])
    # 用例问题：引用/参数/函数/SQL 写法
    if re.search(r"引用 .* 不存在|提取变量 .* 失败|函数 .* (不存在|执行失败|执行超时)|自定义函数 .* 超时|"
                 r"文件参数 .* 不存在|路径参数 .* 未在|api 格式|source=.* 不合法|"
                 r"SQL (必须是|只允许|参数必须|绑定变量|为空)|include 引用", text):
        return out("case_issue", "用例问题", "high",
                   "用例本身的引用/参数/SQL 写法有问题，请求未正确发出或变量未提取到。",
                   ["按报错修正 YAML（ref 步骤名.变量名、extract、绑定变量），过门禁后重跑。"])
    if any(a.get("type") == "duration_ms" for _, a in failed_asserts):
        return out("environment", "环境问题", "medium",
                   "仅耗时断言未过，功能结果正常，优先怀疑环境/网络慢。",
                   ["重跑确认是否偶发；持续超限再查被测服务性能或放宽阈值。"])
    # 缺陷：关键业务字段为空 / DB 增量不一致 / 业务码异常且多断言失败
    if any(a.get("op") == "not_empty" for _, a in failed_asserts):
        return out("defect", "缺陷", "medium",
                   "关键业务字段为空（如委托编号未返回），接口未按接口库产出结果。",
                   ["带报告请求/响应提缺陷，核对接口库响应字段。"])
    if any(a.get("type") == "db" for _, a in failed_asserts):
        return out("defect", "缺陷", "medium",
                   "DB 交叉断言不一致（如冻结资金增量不对），接口返回与落库状态对不上。",
                   ["核对落库记录与期望增量，确认是异步延迟（加大 retry）还是真实资金错误后提缺陷。"])
    http_bad = [a for _, a in failed_asserts if a.get("type") == "status_code"
                and isinstance(a.get("actual"), int) and a["actual"] >= 400]
    if http_bad and http_bad[0]["actual"] >= 500:
        return out("defect", "缺陷", "medium",
                   f"被测服务返回 HTTP {http_bad[0]['actual']}，服务端异常。",
                   ["查被测服务日志定位异常，附报告请求提缺陷。"])
    if http_bad:
        return out("environment", "环境问题", "medium",
                   f"被测服务返回 HTTP {http_bad[0]['actual']}，接口路径或鉴权配置可能不对。",
                   ["核对接口库路径与环境 base_urls、setup 登录前置的 token 引用。"])
    biz_code_bad = any(a.get("path") == "code" and a.get("actual") not in (0, "0", None)
                       for _, a in failed_asserts)
    if biz_code_bad or len(failed_asserts) > 1:
        return out("defect", "缺陷", "medium",
                   "业务码异常或多条断言同时失败，接口行为与预期业务规则不符。",
                   ["对照需求/接口库确认期望口径无误后提缺陷，附报告链接。"])
    # 单条断言期望与实际不一致、接口正常返回：优先怀疑断言写错
    if len(failed_asserts) == 1:
        s, a = failed_asserts[0]
        return out("case_issue", "用例问题", "medium",
                   f"接口正常返回，仅一条断言期望与实际不一致（{a.get('path')} 期望 "
                   f"{a.get('expected')!r}，实际 {a.get('actual')!r}），优先怀疑断言期望写错。",
                   ["对照需求与接口库核对该字段的正确期望；期望无误则改判缺陷并提单。",
                    "在对话里说清正确期望，可生成修订草案。"])
    return out("defect", "缺陷", "low", "未能按规则明确分流，按缺陷暂记，需人工看报告确认。",
               ["打开报告看失败步骤请求/响应，人工判定后沉淀到知识库。"])


# ---------- mock 规则生成器（无网关时的本地替身） ----------
def _find_api(repo, *keywords):
    for o in contract.scan_contracts(repo):
        if any(k in o["path"] for k in keywords):
            return o["api_key"]
    return None


_SYNONYMS = {"买入": ("订单", "下单", "order"), "卖出": ("订单", "下单", "order"),
             "委托": ("订单", "order"), "撤单": ("撤销", "cancel"),
             "登录": ("login",), "注册": ("register",), "查询": ("list", "detail", "query")}


def _pick_real_api(repo, fc: dict, instruction: str = ""):
    """演示接口不在接口库时（真实项目），按功能用例标题/步骤关键词从接口库选最相关接口。"""
    ops = contract.scan_contracts(repo)
    if not ops:
        return None
    text = " ".join([fc.get("title") or "", instruction or ""] +
                    [str(s) for s in fc.get("steps") or []])
    grams = {text[i:i + 2] for i in range(len(text) - 1)
             if all("\u4e00" <= c <= "\u9fff" for c in text[i:i + 2])}
    for word, syns in _SYNONYMS.items():
        if word in text:
            grams.update(syns)
    best, best_score = None, -1
    for o in ops:
        hay = f"{o['summary']} {o['path']}".lower()
        score = sum(2 if g in o["summary"] else 1 for g in grams if g.lower() in hay)
        if o["method"] in ("POST", "PUT", "PATCH"):
            score += 1
        if any(k in o["path"] for k in ("cancel", "before-", "/dev", "detail", "list")):
            score -= 2  # 主步骤优先创建/提交类接口，不选撤销/详情/列表
        if score > best_score:
            best, best_score = o, score
    return best


def _example_value(field: dict):
    for k in ("example", "default"):
        if field.get(k) is not None:
            return field[k]
    if field.get("enum"):
        return field["enum"][0]
    t = field.get("type") or "string"
    if t in ("integer", "int"):
        return 1
    if t in ("number", "float", "double"):
        return 1
    if t == "boolean":
        return True
    if t == "array":
        return []
    if t == "object":
        return {}
    name = field.get("path", "").lower()
    if "market" in name:
        return "US"
    return "test"


def _generic_api_payload(repo, plan, fc, vps):
    """真实接口库兜底生成：选最相关接口，必填字段填示例值，断言引用真实响应字段。"""
    ops = contract.scan_contracts(repo)
    op = next((o for o in ops if o["api_key"] in (plan.get("apis") or [])), None) \
        or _pick_real_api(repo, fc, plan.get("instruction") or "")
    if not op:
        return None
    step = {"name": op["summary"] or "调用接口", "api": op["api_key"]}
    for container in ("path_params", "query"):
        vals = {f["path"]: {"source": "constant", "value": _example_value(f)}
                for f in op[container] if f.get("required")}
        if vals:
            step[container] = vals
    body = {f["path"]: {"source": "constant", "value": _example_value(f)}
            for f in op["body_fields"] if f.get("required") and "." not in f["path"]}
    if body:
        step["body"] = body
    verifies = [vp["id"] for vp in vps]
    asserts = [{"type": "status_code", "op": "eq", "value": 200}]
    resp = [f["path"] for f in op["response_fields"] if "[]" not in f["path"]]
    code_field = next((p for p in resp if p == "code" or p.endswith(".code")), None)
    if code_field:
        asserts.append({"type": "jsonpath", "path": code_field, "op": "eq", "value": 0,
                        "verifies": verifies})
    elif resp:
        asserts.append({"type": "jsonpath", "path": resp[0], "op": "not_empty",
                        "verifies": verifies})
    else:
        asserts[0]["verifies"] = verifies
    step["assert"] = asserts
    return {"title": fc.get("title", "接口用例"), "status": "active",
            "tags": ["回归集"], "references": plan.get("references") or fc.get("references") or [],
            "covers": [{"point": vp["id"], "fc_version": fc.get("version", 1),
                        "point_hash": vp.get("point_hash", ""), "type": "full"} for vp in vps],
            "setup": [], "steps": [step], "teardown": []}



# ---------- 需求评审（完整性/一致性/可测性/风险 + 结构化疑问） ----------
_CATEGORY_LABEL = {"completeness": "完整性", "consistency": "一致性",
                   "testability": "可测性", "risk": "风险"}


def _normalize_review(findings: list, questions: list, ctx: dict, mode: str) -> dict:
    """统一评审结构：补 id/status，冲突项强制进一致性发现+高严重疑问。"""
    out_f, out_q = [], []
    for i, f in enumerate(findings or [], 1):
        out_f.append({"id": f"F{i}", "category": f.get("category") or "completeness",
                      "severity": f.get("severity") or "medium", "title": f.get("title") or "",
                      "detail": f.get("detail") or "", "evidence": f.get("evidence") or ""})
    for i, q in enumerate(questions or [], 1):
        sev = q.get("severity") or "medium"
        # 严格「AI 只提问、人来拍板」：高严重度业务/资金/政策疑问后端强制清空默认口径，不靠模型自觉
        suggested = "" if sev == "high" else (q.get("suggested_default") or "")
        out_q.append({"id": f"Q{i}", "category": q.get("category") or "completeness",
                      "severity": sev, "question": q.get("question") or "",
                      "why": q.get("why") or "", "suggested_default": suggested,
                      "status": "pending", "answer": ""})
    for c in ctx.get("conflicts") or []:
        out_f.append({"id": f"F{len(out_f) + 1}", "category": "consistency", "severity": "high",
                      "title": f"口径冲突：{c['topic']}",
                      "detail": f"新口径「{c['new_claim']}」 vs 旧口径「{c['existing_claim']}」，不自行选边",
                      "evidence": f"新：{c['new_source']}；旧：{c['existing_source']}"})
        out_q.append({"id": f"Q{len(out_q) + 1}", "category": "consistency", "severity": "high",
                      "question": f"「{c['topic']}」以哪个口径为准？新口径「{c['new_claim']}」"
                                  f"（{c['new_source']}）还是旧口径「{c['existing_claim']}」（{c['existing_source']}）？",
                      "why": "口径不定，相关功能用例的验证点预期无法判定，接口断言也会跟着错",
                      "suggested_default": "",
                      "status": "pending", "answer": ""})
    return {"ai_mode": mode, "findings": out_f, "questions": out_q}


def blocking_questions(plan: dict) -> list:
    """未回答的高严重程度疑问（阻断生成）。"""
    return [q for q in (plan.get("review") or {}).get("questions") or []
            if q.get("severity") == "high" and q.get("status") == "pending"]


def _normalize_points(points: list, ctx: dict) -> list:
    """统一需求点结构：补 key（计划内临时标识，确认落盘时分配 RP 编号）。"""
    out = []
    for i, r in enumerate(points or [], 1):
        if not (r.get("title") or "").strip():
            continue
        out.append({"key": r.get("key") or f"P{i}", "title": r["title"].strip(),
                    "rule": r.get("rule") or "", "boundary": r.get("boundary") or "",
                    "source_excerpt": r.get("source_excerpt") or "",
                    "requirement": ctx.get("requirement_file") or ""})
    return out


def _mock_split_points(text: str, ctx: dict) -> list:
    """mock 规则拆点：金融关键词命中拆业务点，否则按标题/段落/规则句拆。"""
    rules = [
        (("限价", "买入", "下单", "委托"), "限价买入委托提交",
         "客户提交限价买入委托，系统受理并返回委托编号，委托状态为已报", "价格/数量不合法时拒绝"),
        (("冻结",), "委托资金冻结",
         "委托受理后按委托金额冻结资金，撤单释放、成交扣减", "冻结金额增量须与委托金额一致"),
        (("资金不足", "余额不足"), "资金不足拒绝下单",
         "可用余额小于委托金额时拒绝下单并返回资金不足错误，资金不冻结", "余额恰等于委托金额时可下单"),
        (("撤单",), "委托撤单与冻结释放",
         "已报/部成委托可撤单，撤后状态为已撤并释放剩余冻结资金", "已成/已撤委托不可再撤"),
        (("状态", "已报", "部成", "已成"), "委托状态流转",
         "委托状态按已报→部成→已成流转，查询结果与实际一致", "废单状态需给出废单原因"),
        (("涨跌停", "整数倍", "100", "上限", "最小"), "申报数量与价格边界",
         "申报数量/价格须在允许范围内，超出拒绝", "边界值本身（最小数量、涨跌停价）可申报"),
        (("重复提交", "幂等", "客户端请求号"), "重复提交幂等",
         "相同客户端请求号重复提交只生成一条委托记录，返回同一委托编号", "不同请求号的相同委托正常受理"),
        (("交易时段", "交易时间", "非交易"), "交易时段限制",
         "非交易时段提交委托按规则拒绝或预埋", "时段临界点提交的受理口径"),
    ]
    points, seen = [], set()
    for keywords, title, rule, boundary in rules:
        hit = next((k for k in keywords if k in text), None)
        if hit and title not in seen:
            seen.add(title)
            excerpt = next((ln.strip() for ln in text.splitlines() if hit in ln), "")
            points.append({"title": title, "rule": rule, "boundary": boundary,
                           "source_excerpt": excerpt[:200]})
    if not points:  # 通用拆分：标题行/编号条目/规则句
        for line in text.splitlines():
            s = line.strip().lstrip("#-*0123456789.、 ").strip()
            if len(s) >= 8 and any(k in s for k in ("应", "须", "必须", "不得", "禁止", "支持", "返回", "校验")):
                points.append({"title": s[:24], "rule": s, "boundary": "",
                               "source_excerpt": line.strip()[:200]})
            if len(points) >= 8:
                break
    if not points:
        first = next((ln.strip().lstrip("# ") for ln in text.splitlines() if ln.strip()), "需求规则")
        points.append({"title": first[:24], "rule": text.strip()[:300], "boundary": "",
                       "source_excerpt": first[:200]})
    return _normalize_points(points, ctx)


def _mock_requirement_review(text: str, ctx: dict) -> dict:
    """mock 规则评审替身：按缺失关键词/模糊表述/金融风险点出评审项与疑问。"""
    findings, questions = [], []

    def add(category, severity, title, detail, question=None, why="", default=""):
        findings.append({"category": category, "severity": severity, "title": title,
                         "detail": detail, "evidence": "需求原文未提及" if category == "completeness" else ""})
        if question:
            questions.append({"category": category, "severity": severity, "question": question,
                              "why": why, "suggested_default": default})

    is_order = any(k in text for k in ("委托", "下单", "买入", "卖出", "交易"))
    if is_order and "冻结" not in text:
        add("completeness", "high", "未写明冻结资金口径",
            "下单后冻结多少、何时释放没写，资金类验证点无法判定",
            "委托下单后冻结资金口径是什么（按委托金额全额冻结？含佣金？撤单/成交后何时释放）？",
            "影响限价买入成功、撤单成功等用例的资金验证点与接口 DB 增量断言",
            "按委托金额（价格×数量）全额冻结，撤单后释放、成交后按成交金额扣减")
    if is_order and not any(k in text for k in ("资金不足", "余额不足", "失败", "拒绝", "异常")):
        add("completeness", "high", "缺异常流",
            "只写了正常下单，没写资金不足/价格超限/状态异常时如何处理",
            "异常场景如何处理：资金不足、委托价格超涨跌停、账户状态异常时是拒绝下单还是部分接受？返回什么错误？",
            "异常流不补，功能用例只有正常流，接口用例的拒绝断言无依据",
            "资金不足/超限/状态异常一律拒绝下单并返回明确错误码，资金不冻结")
    if is_order and "撤单" not in text:
        add("completeness", "medium", "未写撤单与状态流转",
            "委托状态如何流转（已报/部成/已成/已撤/废单）、能否撤单没写",
            "委托提交后状态如何流转？哪些状态可撤单？",
            "影响撤单用例与委托查询的状态断言",
            "已报→部成→已成；已报/部成可撤，撤后为已撤并释放剩余冻结")
    if is_order and not any(k in text for k in ("100", "整数倍", "最小", "上限", "涨跌停", "价格笼子")):
        add("completeness", "medium", "缺数量/价格边界",
            "最小申报数量、数量步长、价格范围没写",
            "申报数量与价格的边界是什么（最小数量、整数倍、价格上下限）？",
            "边界值用例（99 股、0 股、超限价）无判定标准",
            "买入数量为 100 股整数倍，价格在涨跌停范围内，超出拒绝")
    if not any(k in text for k in ("开户", "状态正常", "前置", "已登录", "权限")):
        add("completeness", "medium", "前置条件未写明",
            "客户状态、账户状态、权限等前置没写，用例 setup 无依据",
            "前置条件是什么：客户开户状态、资金账户状态、交易权限有何要求？",
            "影响每条用例的 preconditions 与接口用例 setup/账号池选择",
            "客户已开户且状态正常，资金账户可用，具备相应交易权限")
    vague = [w for w in ("及时", "尽快", "正常处理", "合理", "适当", "等情况", "相关处理") if w in text]
    if vague:
        add("testability", "medium", "预期不可验证的表述",
            f"出现模糊表述：{'、'.join(vague)}，无法转成验证点判定标准",
            f"「{'、'.join(vague)}」具体判定标准是什么（时限/状态/数值）？",
            "模糊预期生成的验证点只能写空话，接口断言落不了地",
            "给出可量化标准（如 N 秒内返回、状态变为已报）")
    if is_order and not any(k in text for k in ("交易时段", "交易时间", "非交易")):
        add("risk", "medium", "交易时段风险",
            "非交易时段下单如何处理没写，回归执行时段也会受影响",
            "非交易时段提交委托如何处理（拒绝/预埋单）？",
            "影响时段相关用例，接口用例是否需要 requires_trading_hours",
            "非交易时段拒绝下单并返回错误；接口用例标 requires_trading_hours")
    if is_order and not any(k in text for k in ("重复", "并发", "幂等", "防重")):
        add("risk", "low", "重复提交风险",
            "重复点击/并发提交是否防重没写",
            "同一委托重复提交如何防重（幂等键/前端防抖/服务端去重）？",
            "影响并发与重复下单用例是否要写",
            "服务端按客户+证券+价格+数量短时去重，重复提交返回原委托")
    if not findings:
        findings.append({"category": "completeness", "severity": "low", "title": "评审未发现明显缺口",
                         "detail": "规则/边界/异常流/前置均有交代，可直接生成", "evidence": ""})
    return _normalize_review(findings, questions, ctx, "mock")


def _mock_plan(repo, intent, ctx):
    tools = []
    if intent == "functional_case":
        text = ctx.get("requirement_text", "")
        if not text and ctx.get("requirement_file") and (repo / ctx["requirement_file"]).exists():
            text = (repo / ctx["requirement_file"]).read_text(encoding="utf-8")
        kb_hits = (ctx.get("context") or {}).get("knowledge_hits") or \
            knowledge.search_knowledge(repo, " ".join(knowledge.extract_terms(text)) or "委托")
        req_hits = (ctx.get("context") or {}).get("requirement_hits") or \
            knowledge.search_requirements(repo, " ".join(knowledge.extract_terms(text)) or "委托",
                                          exclude_file=ctx.get("requirement_file", ""))
        tools.append({"tool": "search_knowledge", "input": " ".join(knowledge.extract_terms(text)),
                      "output": f"命中 {len(kb_hits)} 段 active 知识"
                                + ("：" + "、".join(h["file"] for h in kb_hits[:3]) if kb_hits else "")})
        tools.append({"tool": "search_requirements", "input": " ".join(knowledge.extract_terms(text)),
                      "output": f"命中 {len(req_hits)} 段历史需求"
                                + ("：" + "、".join(h["file"] for h in req_hits[:3]) if req_hits else "")})
        if ctx.get("referenced_files"):
            tools.append({"tool": "referenced_files", "input": "、".join(ctx["referenced_files"]),
                          "output": "引用文件全文已进本轮上下文（优先级仅次于本轮需求）"})
        if (ctx.get("context") or {}).get("truncated"):
            tools.append({"tool": "context_assemble", "output": "上下文超预算已截断："
                          + "；".join(ctx["context"]["truncated"])})
        items = ["限价买入成功（验证点：返回委托编号、状态已报且冻结资金增加）"]
        if any(k in text for k in ("资金不足", "余额不足")):
            items.append("资金不足委托失败（验证点：拒绝下单、资金未冻结）")
        if "撤单" in text:
            items.append("委托撤单成功（验证点：状态已撤、冻结资金释放）")
        review = _mock_requirement_review(text, ctx)
        points = _mock_split_points(text, ctx)
        clarifications = [q["question"] for q in review["questions"]]
        plan = {"intent": intent, "summary": f"需求评审完成（{len(review['findings'])} 项发现、"
                f"{len(review['questions'])} 条疑问），确认后生成 {len(items)} 条功能用例草案",
                "items": items, "apis": [], "clarifications": clarifications,
                "requirement_points": points,
                "review": review, **_plan_ctx(ctx)}
    else:
        fc = ctx.get("fc") or {}
        stages = [("setup 查账户", _find_api(repo, "account/query")),
                  ("委托下单", _find_api(repo, "orderAdd")),
                  ("委托查询", _find_api(repo, "orderQuery")),
                  ("teardown 撤单", _find_api(repo, "cancel"))]
        apis = [a for _, a in stages if a]
        # 摘要按接口库实际有的接口裁剪，缺哪个阶段就不承诺哪个阶段
        stage_text = "、".join(name for name, a in stages if a)
        if not stages[1][1]:  # 演示下单接口不在库里：按真实接口库选最相关接口
            picked = _pick_real_api(repo, fc, ctx.get("instruction") or "")
            if picked:
                apis = [picked["api_key"]]
                stage_text = f"调用 {picked['api_key']}（{picked['summary']}）"
        stage_text = stage_text or "接口库暂无可用接口，先同步接口库"
        tools.append({"tool": "get_functional_case", "input": fc.get("id"), "output": fc.get("title", "")})
        tools.append({"tool": "list_contracts", "input": "order", "output": "、".join(apis)})
        plan = {"intent": intent,
                "summary": f"为 {fc.get('id')} {fc.get('title')} 生成接口用例：{stage_text}",
                "items": [f"覆盖验证点 {vp['id']}：{vp['expect']}" for vp in fc.get("verification_points") or []],
                "apis": apis, "clarifications": [], **_plan_ctx(ctx)}
    return plan, tools


def _mock_generate(repo, plan):
    if plan["intent"] == "functional_case":
        refs = plan.get("references") or ([plan["requirement_file"]] if plan.get("requirement_file") else [])
        cite_pre = [f"参考知识：{h['paragraph']}（出处 {h['file']}）"
                    for h in (plan.get("knowledge_hits") or [])[:2]]
        cite_pre += [f"参考引用文件：{f}" for f in plan.get("referenced_files") or []]
        cite_pre += [f"需求澄清结论：{c}" for c in plan.get("clarification_conclusions") or []]
        payloads = [{
            "title": "限价买入成功", "requirement": plan.get("requirement_file", ""), "references": refs,
            "status": "active", "tags": ["交易核心"],
            "preconditions": ["客户已开户且状态正常，资金账户可用余额大于委托金额"] + cite_pre,
            "steps": ["选择证券 600519，限价 1800.00，数量 100，提交买入委托"],
            "verification_points": [
                {"expect": "委托提交成功，返回非空委托编号"},
                {"expect": "委托查询中该委托状态为已报，资金账户冻结金额增加 180000.00"}]}]
        if any("资金不足" in i for i in plan["items"]):
            payloads.append({
                "title": "资金不足委托失败", "requirement": plan.get("requirement_file", ""), "references": refs,
                "status": "active", "tags": ["交易核心"],
                "preconditions": ["客户已开户且状态正常，资金账户可用余额小于委托金额"],
                "steps": ["选择证券 600519，限价 1800.00，数量 100，提交买入委托"],
                "verification_points": [
                    {"expect": "委托被拒绝，返回资金不足错误"},
                    {"expect": "资金账户冻结金额不增加"}]})
        if any("撤单" in i for i in plan["items"]):
            payloads.append({
                "title": "委托撤单成功", "requirement": plan.get("requirement_file", ""), "references": refs,
                "status": "active", "tags": ["交易核心"],
                "preconditions": ["客户已有一笔状态为已报的委托"],
                "steps": ["对该委托提交撤单"],
                "verification_points": [{"expect": "撤单成功，委托状态为已撤，冻结资金释放"}]})
        _assign_points(payloads, plan)
        return payloads, [{"tool": "create_draft", "input": "functional_case",
                           "output": f"提交 {len(payloads)} 条功能用例草案（mock）"}]
    # 接口用例
    fc_id = plan.get("fc_id")
    fc = next((f for f in cases.scan_functional_cases(repo) if f["id"] == fc_id), None) \
        or plan.get("fc") or {}  # 补覆盖时功能用例还是草案，计划里带全文
    vps = fc.get("verification_points") or []
    acct, add, query, cancel = (_find_api(repo, "account/query"), _find_api(repo, "orderAdd"),
                                _find_api(repo, "orderQuery"), _find_api(repo, "cancel"))
    login_api = _find_api(repo, "login")
    if not add:
        # 演示接口不在接口库（真实项目）：从真实接口库选接口生成，不写死演示字段
        generic = _generic_api_payload(repo, plan, fc, vps)
        if generic:
            bad = re.search(r"不存在字段\s*([A-Za-z_][A-Za-z0-9_]*)", plan.get("instruction") or "")
            if bad:
                generic["steps"][0].setdefault("body", {})[bad.group(1)] = \
                    {"source": "constant", "value": 100}
            return [generic], [{"tool": "get_contract", "input": generic["steps"][0]["api"],
                                "output": "已读字段表"},
                               {"tool": "create_draft", "input": "api_case",
                                "output": "提交接口用例草案（mock，真实接口库）"}]
    insufficient = "资金不足" in (fc.get("title") or "")
    amount = 100000 if insufficient else 100
    payload = {
        "title": fc.get("title", "接口用例"), "status": "active", "tags": ["交易核心", "回归集"],
        "references": plan.get("references") or fc.get("references") or [],
        "covers": [{"point": vp["id"], "fc_version": fc.get("version", 1),
                    "point_hash": vp.get("point_hash", ""), "type": "full"} for vp in vps],
        "setup": ([{"name": "登录", "api": login_api, "login": True,
                    "body": {"cust_id": {"source": "func", "func": "pick_account",
                                         "args": {"pool": "funded"}},
                             "password": {"source": "constant", "value": "123456"}},
                    "extract": {"token": "data.token", "cust_id": "data.cust_id"},
                    "assert": [{"type": "jsonpath", "path": "data.token",
                                "op": "not_empty"}]}] if login_api else [])
                 + [{"name": "确认账户状态", "api": acct,
                   "body": {"cust_id": {"source": "func", "func": "pick_account", "args": {"pool": "funded"}}},
                   "extract": {"cust_id": "data.cust_id", "init_frozen": "data.frozen_amount"},
                   "assert": [{"type": "jsonpath", "path": "data.status", "op": "eq", "value": "正常"},
                              {"type": "jsonpath", "path": "data.available_balance", "op": "gt",
                               "value": 180000 if not insufficient else 0}]}],
        "steps": [{"name": "委托下单", "api": add,
                   "body": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"},
                            "stock_code": {"source": "constant", "value": "600519"},
                            "entrust_bs": {"source": "constant", "value": "1"},
                            "entrust_amount": {"source": "constant", "value": amount},
                            "entrust_price": {"source": "constant", "value": "1800.00"}},
                   "extract": {"entrust_no": "data.entrust_no"},
                   "assert": [{"type": "status_code", "op": "eq", "value": 200}]}],
        "teardown": []}
    if insufficient:
        payload["steps"][0]["assert"].append(
            {"type": "jsonpath", "path": "code", "op": "ne", "value": 0,
             "verifies": [vps[0]["id"]] if vps else []})
        payload["steps"][0]["assert"].append(
            {"type": "db", "sql": "SELECT frozen_amount FROM fund_account WHERE cust_id = :cust_id",
             "params": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"}},
             "column": "frozen_amount", "op": "eq_delta", "base_ref": "确认账户状态.init_frozen",
             "value": "0.00", "retry": 3, "retry_interval": 1,
             "verifies": [vps[1]["id"]] if len(vps) > 1 else []})
    else:
        payload["steps"][0]["assert"].append(
            {"type": "jsonpath", "path": "data.entrust_no", "op": "not_empty",
             "verifies": [vps[0]["id"]] if vps else []})
        payload["steps"].append(
            {"name": "委托查询", "api": query, "poll": {"interval": 1, "timeout": 5},
             "body": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"},
                      "entrust_no": {"source": "ref", "ref": "委托下单.entrust_no"}},
             "assert": [{"type": "jsonpath", "path": "data.status", "op": "eq", "value": "已报",
                         "verifies": [vps[1]["id"]] if len(vps) > 1 else []},
                        {"type": "db", "sql": "SELECT frozen_amount FROM fund_account WHERE cust_id = :cust_id",
                         "params": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"}},
                         "column": "frozen_amount", "op": "eq_delta",
                         "base_ref": "确认账户状态.init_frozen", "value": "180000.00",
                         "retry": 5, "retry_interval": 1,
                         "verifies": [vps[1]["id"]] if len(vps) > 1 else []}]})
        payload["teardown"] = [{"name": "撤单清理", "api": cancel,
                                "body": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"},
                                         "entrust_no": {"source": "ref", "ref": "委托下单.entrust_no"}},
                                "on_failure": "ignore",
                                "assert": [{"type": "jsonpath", "path": "code", "op": "eq", "value": 0}]}]
    # 演示自愈路径：指令故意引用不存在字段时先写进去，门禁 Error 后由 healer 修正
    bad = re.search(r"不存在字段\s*([A-Za-z_][A-Za-z0-9_]*)", plan.get("instruction") or "")
    if bad:
        payload["steps"][0]["body"][bad.group(1)] = {"source": "constant", "value": 100}
    return [payload], [{"tool": "get_contract", "input": add, "output": "已读字段表"},
                       {"tool": "create_draft", "input": "api_case", "output": "提交接口用例草案（mock）"}]


_POINT_PAYLOAD_KEYS = [
    ("限价买入成功", ("限价", "买入委托", "委托提交")),
    ("资金不足委托失败", ("资金不足",)),
    ("委托撤单成功", ("撤单",)),
]


def _assign_points(payloads: list, plan: dict):
    """按需求点分组：已有用例按关键词挂点，未挂上的点补一条通用功能用例，保证每点可追溯。"""
    points = [r for r in plan.get("requirement_points") or [] if r.get("id")]
    if not points:
        for p in payloads:
            p.setdefault("requirement_points", [])
        return
    covered = set()
    for payload in payloads:
        keys = next((ks for title, ks in _POINT_PAYLOAD_KEYS if title == payload["title"]), ())
        matched = [r for r in points
                   if any(k in r["title"] or k in r.get("rule", "") for k in keys)]
        if payload["title"] == "限价买入成功":  # 冻结/状态点由买入用例的验证点覆盖
            matched += [r for r in points if r not in matched
                        and any(k in r["title"] for k in ("冻结", "状态流转"))]
        payload["requirement_points"] = [r["id"] for r in matched]
        for i, vp in enumerate(payload.get("verification_points") or []):
            if matched:
                vp["requirement_point"] = matched[min(i, len(matched) - 1)]["id"]
        covered.update(payload["requirement_points"])
    refs = plan.get("references") or ([plan["requirement_file"]] if plan.get("requirement_file") else [])
    for r in points:
        if r["id"] in covered:
            continue
        payloads.append({
            "title": r["title"], "requirement": plan.get("requirement_file", ""),
            "references": refs, "status": "active", "tags": ["需求点覆盖"],
            "requirement_points": [r["id"]],
            "preconditions": ["客户已开户且状态正常，资金账户可用"],
            "steps": [f"按需求点 {r['id']}《{r['title']}》的规则执行操作"],
            "verification_points": [
                {"expect": r.get("rule") or r["title"], "requirement_point": r["id"]}]})
        covered.add(r["id"])


def _mock_revise(kind, current, instruction):
    import copy
    p = copy.deepcopy(current)
    if kind == "api_case":
        qty = re.search(r"数量[改为是\s]*(\d+)", instruction)
        price = re.search(r"价格[改为是\s]*([\d.]+)", instruction)
        for _, step in gates.all_steps(p):
            body = step.get("body") or step.get("params") or {}
            if qty and "entrust_amount" in body:
                body["entrust_amount"] = {"source": "constant", "value": int(qty.group(1))}
            if price and "entrust_price" in body:
                body["entrust_price"] = {"source": "constant", "value": price.group(1)}
            for a in step.get("assert") or []:
                if a.get("type") == "db" and a.get("op") == "eq_delta" and (qty or price):
                    amt = int((body.get("entrust_amount") or {}).get("value", 100)) if body else 100
                    prc = float((body.get("entrust_price") or {}).get("value", 1800)) if body else 1800
                    # db 断言在查询步，body 里没有委托参数时从下单步取
                    if not body.get("entrust_amount"):
                        for _, s2 in gates.all_steps(p):
                            b2 = s2.get("body") or {}
                            if "entrust_amount" in b2:
                                amt, prc = b2["entrust_amount"]["value"], float(b2["entrust_price"]["value"])
                    a["value"] = f"{amt * prc:.2f}"
        if "市价" in instruction:
            for _, step in gates.all_steps(p):
                body = step.get("body") or {}
                if "entrust_price" in body:
                    body["entrust_price"] = {"source": "constant", "value": "0"}
                    step["name"] = step["name"].replace("委托下单", "市价委托下单")
        if "撤单" in instruction and not any("撤单" in s.get("name", "") for _, s in gates.all_steps(p)):
            p.setdefault("teardown", []).append(
                {"name": "撤单清理", "api": "vonci POST /api/order/cancel",
                 "body": {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"},
                          "entrust_no": {"source": "ref", "ref": "委托下单.entrust_no"}},
                 "on_failure": "ignore",
                 "assert": [{"type": "jsonpath", "path": "code", "op": "eq", "value": 0}]})
        if not (qty or price or "市价" in instruction or "撤单" in instruction):
            p["steps"][0].setdefault("assert", []).append(
                {"type": "duration_ms", "op": "lt", "value": 3000})
    elif kind == "knowledge":
        p["content"] = str(p.get("content") or "") + f"\n\n修订补充：{instruction}"
    else:
        new_vp = re.search(r"(?:新增|加上|补充)验证点[:：]?\s*(.+)", instruction)
        # 只认显式改预期指令（预期改为/改成/是/为/：…）；「同步修订…验证点预期。」
        # 这类句尾带「预期」的指令不能把句尾标点当新预期写进验证点
        rewrite = re.search(r"(?:预期|期望)(?:改为|改成|是|为|[:：])\s*(.+)", instruction)
        new_expect = rewrite.group(1).strip(" 。") if rewrite else ""
        if new_vp and len(new_vp.group(1).strip(" 。")) >= 4:
            p.setdefault("verification_points", []).append({"expect": new_vp.group(1).strip()})
        elif len(new_expect) >= 4 and p.get("verification_points"):
            p["verification_points"][-1]["expect"] = new_expect
        else:
            p.setdefault("steps", []).append(instruction)
    return p, [{"tool": "create_draft", "input": kind, "output": f"按意见修订：{instruction[:50]}（mock）"}]


def _mock_review(kind, payload):
    findings = []
    if kind == "custom_function":
        if '"""' not in str(payload.get("code") or ""):
            findings.append({"category": "clarification", "target": payload.get("filename", ""),
                             "action": "给函数补 docstring 说明用途与参数",
                             "reason": "list_functions 靠 docstring 展示函数说明"})
        return findings
    if kind == "knowledge":
        if not payload.get("source_ref"):
            findings.append({"category": "clarification", "target": "source_ref",
                             "action": "补来源出处（需求文件/对话/执行/接口库）",
                             "reason": "知识条目必须可追溯出处"})
        if "CONFLICT" in str(payload.get("content") or ""):
            findings.append({"category": "clarification", "target": "content",
                             "action": "存在 CONFLICT 标注，采纳前请先裁决冲突",
                             "reason": "冲突未裁决的知识不应作为生成依据"})
        return findings
    if kind == "functional_case":
        if not payload.get("preconditions"):
            findings.append({"category": "logic", "target": "preconditions",
                             "action": "补前置条件", "reason": "无前置条件无法判断用例成立前提"})
        for vp in payload.get("verification_points") or []:
            if len(str(vp.get("expect", ""))) < 8:
                findings.append({"category": "assertion", "target": vp.get("id", "verification_points"),
                                 "action": "写明判定标准", "reason": "预期过短，不可判定"})
        if "成功" in str(payload.get("title")):
            findings.append({"category": "coverage_gap", "target": "title",
                             "action": "确认是否需要失败场景用例", "reason": "只有成功路径，异常分支未覆盖"})
    else:
        for _, step in gates.all_steps(payload):
            asserts = step.get("assert") or []
            if asserts and all(a.get("path") == "code" for a in asserts if a.get("type") == "jsonpath") \
                    and not any(a.get("verifies") for a in asserts):
                findings.append({"category": "assertion", "target": step["name"],
                                 "action": "补业务字段断言", "reason": "只断言 code 是假覆盖"})
            for container, field, spec in gates.iter_param_specs(step):
                if field == "cust_id" and isinstance(spec, dict) and spec.get("source") == "constant":
                    findings.append({"category": "clarification", "target": f"{step['name']}.cust_id",
                                     "action": "改账号池 pick_account", "reason": "写死账号会互相污染冻结资金"})
        if not any(a.get("type") == "db" for _, s in gates.all_steps(payload) for a in s.get("assert") or []):
            findings.append({"category": "coverage_gap", "target": "assert",
                             "action": "确认是否需要 DB 交叉断言", "reason": "资金类状态未查库核对"})
    return findings[:5]


# ---------- 自愈（create_draft 内 Error 自动修正，最多 2 次） ----------
async def heal_payload(repo, kind, payload, errors, attempt):
    """返回修正后 payload；mock 用规则修正，真实模式把门禁错误喂回 writer。"""
    if ai_mode() == "real":
        captured = {}
        key = "fc_writer" if kind == "functional_case" else "ac_writer"
        prompt = json.dumps({"draft": payload, "gate_errors": errors}, ensure_ascii=False)
        task = "草案门禁未过，修正后重新调 create_draft：" + prompt
        fallback = None
        if kind == "api_case":
            material = _ac_material(repo, payload=payload)
            task = _ac_prompt(task, material)
            fallback = _ac_prompt(
                "上一轮你反复调用工具没有提交草案。现在必须提交修正后的完整草案，"
                "不许再做任何查询。门禁输入：" + prompt, material)
        out = await _run_agent(repo, key, task, captured, fallback_prompt=fallback)
        return captured.get("payload") or json.loads(out.payload_json)
    import copy
    p = copy.deepcopy(payload)
    if kind == "custom_function":
        return p  # G10 白名单问题不自动改代码，交人/AI 修订
    if kind == "knowledge":
        from datetime import date as _date
        p.setdefault("source_type", "manual")
        p.setdefault("status", "active")
        p.setdefault("effective_date", _date.today().isoformat())
        return p
    if kind == "functional_case":
        if any(e["gate"] == "G7" and "标题重复" in e["message"] for e in errors):
            p["title"] = p["title"] + "（新需求）"
        if not p.get("verification_points"):
            p["verification_points"] = [{"expect": "操作成功，返回结果符合需求描述"}]
        for vp in p["verification_points"]:  # G1：过短/纯标点预期补成可判定表述
            expect = str(vp.get("expect") or "").strip()
            if len(expect) < 4 or not re.search(r"[\w\u4e00-\u9fff]", expect):
                vp["expect"] = "操作成功，返回结果符合需求描述"
        return p
    ops = {o["api_key"]: o for o in contract.scan_contracts(repo)}
    for _, step in gates.all_steps(p):
        op = ops.get(step.get("api") or "")
        if op:  # G3：删接口库里不存在的参数字段
            allowed = {f["path"] for f in op["body_fields"]}
            for container in ("body", "params"):
                node = step.get(container) or {}
                for field in list(node):
                    if field not in allowed and not any(a.startswith(field + ".") for a in allowed):
                        del node[field]
        if not step.get("assert") and not step.get("include"):  # G5：补基础断言
            step["assert"] = [{"type": "jsonpath", "path": "code", "op": "eq", "value": 0}]
        for a in step.get("assert") or []:  # G8：写 SQL 改只读查询
            if a.get("type") == "db" and gates.SQL_WRITE.search(a.get("sql") or ""):
                a["sql"] = f"SELECT {a.get('column', 'frozen_amount')} FROM fund_account WHERE cust_id = :cust_id"
                a.setdefault("params", {"cust_id": {"source": "ref", "ref": "确认账户状态.cust_id"}})
    # G6：给未覆盖验证点挂到第一个业务断言
    verifies = {v for _, s in gates.all_steps(p) for a in s.get("assert") or [] for v in a.get("verifies") or []}
    for c in p.get("covers") or []:
        if c.get("point") not in verifies:
            for _, s in gates.all_steps(p):
                biz = [a for a in s.get("assert") or [] if a.get("type") in ("jsonpath", "db") and a.get("path") != "code"]
                if biz:
                    biz[0].setdefault("verifies", []).append(c["point"])
                    break
    return p


# ---------- 变更同步（M4）：impact → 修订草案 payload ----------
async def sync_payload(repo: Path, current: dict, impact_detail: dict,
                       source_type: str, source_id: str) -> tuple[dict, list]:
    """真实模式走变更同步 Agent；mock 走规则修订（字段改名映射、必填补参、预期同步）。"""
    if ai_mode() == "real":
        captured = {}
        prompt = json.dumps({"source_type": source_type, "source_id": source_id,
                             "impact": impact_detail, "current_api_case": current},
                            ensure_ascii=False, default=str)
        out = await _run_agent(repo, "change_sync",
                               "按变更影响最小修订接口用例并调 create_draft 提交：" + prompt, captured)
        return captured.get("payload") or _extract_json(out.payload_json), \
            [{"tool": "create_draft", "output": out.summary}]
    return _mock_sync(current, impact_detail, source_type)


def _default_value(field: str, ftype: str):
    name = field.rsplit(".", 1)[-1]
    if "price" in name:
        return "0.00"
    if any(k in name for k in ("amount", "qty", "quantity", "count", "num")):
        return 1
    if name.endswith("_bs") or "direction" in name:
        return "1"
    if "channel" in name:
        return "PC"
    return {"integer": 0, "number": 0, "boolean": False, "array": []}.get(ftype, "")


def _rename_key(node: dict, old_path: str, new_path: str) -> bool:
    """嵌套参数 dict 里按点路径改名叶子键（ext_info.channel 这类）。"""
    parts_old, parts_new = old_path.split("."), new_path.split(".")
    cur = node
    for p in parts_old[:-1]:
        if not isinstance(cur.get(p), dict):
            return False
        cur = cur[p]
    if parts_old[-1] not in cur:
        return False
    cur[parts_new[-1]] = cur.pop(parts_old[-1])
    return True


def _delete_key(node: dict, path: str) -> bool:
    parts, stack, cur = path.split("."), [], node
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            return False
        stack.append((cur, p))
        cur = cur[p]
    if cur.pop(parts[-1], None) is None:
        return False
    for parent, key in reversed(stack):  # 剪掉删空的父对象，避免门禁误判缺少 source
        if isinstance(parent.get(key), dict) and not parent[key]:
            del parent[key]
    return True


def _set_key(node: dict, path: str, value) -> None:
    parts, cur = path.split("."), node
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur.setdefault(parts[-1], value)


def _mock_sync(current: dict, detail: dict, source_type: str):
    import copy
    p = copy.deepcopy(current)
    p.pop("file", None)
    p.pop("raw_yaml", None)
    notes = []
    if source_type == "contract":
        for c in detail.get("changes") or []:
            api_key, loc = c["api_key"], c.get("location")
            container = {"body_fields": ("body", "params"), "query": ("query",),
                         "path_params": ("path_params",), "headers": ("headers",)}.get(loc, ())
            for _, step in gates.all_steps(p):
                if step.get("api") != api_key:
                    continue
                if c["change_type"] == "field_renamed":
                    if loc == "response_fields":
                        for a in step.get("assert") or []:
                            if a.get("path", "").endswith("." + c["field"].rsplit(".", 1)[-1]) or \
                                    a.get("path") == c["field"]:
                                a["path"] = a["path"][: -len(c["field"].rsplit(".", 1)[-1])] + \
                                    c["renamed_to"].rsplit(".", 1)[-1]
                        for var, path in (step.get("extract") or {}).items():
                            if str(path).endswith("." + c["field"].rsplit(".", 1)[-1]):
                                step["extract"][var] = str(path)[: -len(c["field"].rsplit(".", 1)[-1])] + \
                                    c["renamed_to"].rsplit(".", 1)[-1]
                    else:
                        for cont in container:
                            if isinstance(step.get(cont), dict) and \
                                    _rename_key(step[cont], c["field"], c["renamed_to"]):
                                notes.append(f"{step['name']}.{cont} {c['field']}→{c['renamed_to']}")
                elif c["change_type"] == "field_removed":
                    if loc == "response_fields":
                        before = len(step.get("assert") or [])
                        step["assert"] = [a for a in step.get("assert") or []
                                          if not str(a.get("path", "")).endswith(
                                              "." + c["field"].rsplit(".", 1)[-1])]
                        if len(step["assert"]) < before:
                            notes.append(f"{step['name']} 移除已删响应字段 {c['field']} 的断言")
                    else:
                        for cont in container:
                            if isinstance(step.get(cont), dict) and _delete_key(step[cont], c["field"]):
                                notes.append(f"{step['name']}.{cont} 移除已删字段 {c['field']}")
                elif c["change_type"] in ("field_added", "field_required_changed") and \
                        (c.get("after") or {}).get("required") and container:
                    cont = next((x for x in container if isinstance(step.get(x), dict)), container[0])
                    node = step.setdefault(cont, {})
                    if c["field"].rsplit(".", 1)[-1] not in str(node):
                        _set_key(node, c["field"], {"source": "constant", "value":
                                 _default_value(c["field"], (c.get("after") or {}).get("type", "string"))})
                        notes.append(f"{step['name']}.{cont} 补必填参数 {c['field']}")
                elif c["change_type"] == "field_type_changed" and container:
                    for cont in container:
                        node = step.get(cont) or {}
                        spec = node.get(c["field"].rsplit(".", 1)[-1])
                        if isinstance(spec, dict) and spec.get("source") == "constant":
                            v, t = spec.get("value"), (c.get("after") or {}).get("type")
                            spec["value"] = str(v) if t == "string" else \
                                int(float(v)) if t == "integer" else float(v) if t == "number" else v
                            notes.append(f"{step['name']}.{cont}.{c['field']} 类型转换→{t}")
    elif source_type == "api_case_include":
        notes.append(f"子用例 {detail.get('child_id')} 变更，复核 include 的 params/extract 后采纳关闭 impact")
    elif source_type == "functional_case":
        for cp in detail.get("changed_points") or []:
            expect = cp.get("after_expect") or ""
            if cp["change"] == "removed":
                p["covers"] = [cv for cv in p.get("covers") or [] if cv.get("point") != cp["point"]]
                for _, step in gates.all_steps(p):
                    for a in step.get("assert") or []:
                        a["verifies"] = [v for v in a.get("verifies") or [] if v != cp["point"]]
                notes.append(f"验证点 {cp['point']} 已删除，移除 covers/verifies")
                continue
            # 预期里的状态词同步到 data.status 断言
            status = next((w for w in ("已成交", "部成", "已撤", "已报", "废单") if w in expect), None)
            # 预期里的大额数字同步到 DB eq_delta 期望
            amounts = [float(x) for x in re.findall(r"\d{4,}(?:\.\d+)?", expect.replace(",", ""))]
            for _, step in gates.all_steps(p):
                for a in step.get("assert") or []:
                    if cp["point"] not in (a.get("verifies") or []):
                        continue
                    if status and a.get("type") == "jsonpath" and str(a.get("path", "")).endswith("status") \
                            and a.get("op") == "eq" and a.get("value") != status:
                        a["value"] = status
                        notes.append(f"{step['name']} 状态断言→{status}（{cp['point']} 预期变更）")
                    if amounts and a.get("type") == "db" and a.get("op") == "eq_delta":
                        try:
                            if abs(float(a.get("value")) - amounts[-1]) > 0.001:
                                a["value"] = f"{amounts[-1]:.2f}"
                                notes.append(f"{step['name']} DB 增量断言→{a['value']}（{cp['point']} 预期变更）")
                        except (TypeError, ValueError):
                            pass
            if not notes:
                notes.append(f"{cp['point']} 预期变更，断言无需改（采纳时刷 point_hash）")
    return p, [{"tool": "change_sync", "output": "；".join(notes) or "无字段级修订（采纳刷齐 covers）"}]
