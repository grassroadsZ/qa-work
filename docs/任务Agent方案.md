# qa-work 通用任务 Agent 详细方案

> 状态：方案待用户确认，未开工。确认后再按 §10 里程碑逐个做、逐个验收。
> 背景：用户要对话一句话任意任务（如「对所有 GET 接口做巡检」只是举例），AI 自己规划步骤，关键动作（批量生成/执行/落盘）出计划等确认。不是给巡检加专用功能。
> 模型基线（用户定，2026-12-15）：起步就是 deepseek（deepseek-v4.1-flash 已实测全流程通），只会更强不会更弱。不为小模型做妥协设计——不收窄工具、不做计划模板兜底、不做预取注入；规划靠模型能力。保留的只有与模型强弱无关的保护：安全门禁（计划确认、落盘走草案、删除不开放）和成本/轮次上限。

## 1. 现状与差距

### 1.1 现状（引用具体文件/函数）

对话链路三层：

1. **后端状态机分流** `backend/app/routers/conversations.py::_handle_message`（约 367–543 行）：
   - stage 只有 `idle / awaiting_plan_confirm / reviewing_draft` 三态（`models.Conversation.stage`）。
   - idle 时正则分流：`存入知识库：` → 知识草案；含「知识库/规则是什么/什么是」→ `ai.answer_knowledge`；「分析执行报告 #id」→ `ai.analyze_failure`；含「接口用例」→ 找 FC 后 `_make_plan(intent="api_case")`；含「功能用例/需求」或长文本 >60 字 → 落盘需求后 `_make_plan(intent="functional_case")`；其余全部落到知识问答兜底。
   - `awaiting_plan_confirm` 时只认取消/带疑问继续/确认/计划调整意见；`reviewing_draft` 时只认采纳/弃用/修订意见。显式新任务靠正则 `FC-\d{4}.*接口用例|生成接口用例|生成.*功能用例` 或长文本 >200 字才切出当前阶段。
2. **专职 Agent** `backend/app/services/ai.py::build_agents`：10 个 Agent（requirement_analyst / api_planner / fc_writer / fc_reviewer / ac_writer / ac_reviewer / change_sync / knowledge_qa / knowledge_writer / failure_analyst），每个 output_type 结构化、工具集写死收窄。`_run_agent_once` 统一跑 `Runner.run(max_turns=10)`，带模型容错（去围栏纠偏解析、幻觉工具纠正重试、429 退避、超轮次回收已提交草案）。
3. **工具池** `ai.py::_tools`：只有 9 个工具——list_contracts / get_contract / list_functional_cases / get_functional_case / search_knowledge / search_requirements / create_draft / list_functions / get_report。全部是「查资产 + 交草案」，**没有任何执行类工具**（不能调接口、不能批量执行、不能同步 Apifox、不能查覆盖率/执行历史）。
4. **设置页 Agent 配置** `backend/app/services/ai_settings.py::AGENTS`：10 个 Agent 可单独覆盖模型/网关/Key，`agent_config(key)` 解析生效配置。新增 Agent 只需在 AGENTS 加一行 + build_agents 加定义，设置页自动出现。
5. 已有可复用的确定性能力（都在 Python 服务层）：`contract.scan_contracts`（接口库扫描/模块/合并）、`cases.scan_* / compute_coverage`、`drafts.create_draft/adopt_draft`（门禁+审稿+采纳落盘）、`executor.run_case`（单用例执行，含登录/账号池/断言/DB）、`routers/executions.py` 批量执行（execution-batches，ac_ids/fc_ids/tags 选集）、`apifox` 同步、`impacts` 变更传导、`report.load_report`、`knowledge.search_*`。

### 1.2 差距

| 用户诉求 | 现状 | 差距 |
|---|---|---|
| 一句话任意任务 | 正则分流 5 类意图，其余当知识问答 | 「巡检/补覆盖/重跑失败」会被误判或答非所问（实测：计划阶段问知识被当接口规划继续） |
| AI 自己规划步骤 | 计划是固定结构 PlanOut（items/apis/需求点），步骤由状态机写死 | 没有「步骤清单」概念，计划不能表达查→生成→执行→汇总的任意组合 |
| 关键动作出计划等确认 | 只有生成计划确认一处 | 批量执行/同步/批量生成没有确认门，Agent 也调不到这些动作 |
| 逐步执行汇报 | 一次请求跑完才返回消息，长任务靠 HTTP 等待 | 无进度事件，几百接口巡检会超时且看不到进展 |
| 失败/取消/超轮次 | 单 Agent 有容错，任务级没有 | 步骤失败怎么继续、用户怎么中途取消、成本上限都没有 |

结论：SDK 能规划能调工具，是平台把 Agent 框在单步专职里。改造不需要换框架（见 §11），需要加一个通用任务 Agent + 任务计划/执行机制，专职链路保留。

## 2. 目标架构

### 2.1 定位与分工

新增第 11 个 Agent：**task_agent（通用任务）**。分工原则：

- **专职链路不变**：需求→评审→需求点→功能用例、FC→接口用例、草案修订、知识问答、失败分析，继续走现有状态机和专职 Agent。理由：这些链路已实测跑通（deepseek 全流程），结构化产出质量稳，动它风险大。
- **任务 Agent 管其余一切**：巡检、补覆盖、重跑失败、批量生成、同步后处理、统计查询、组合任务。任务 Agent 不直接写用例内容——需要生成用例时，它调「批量生成」工具，内部复用专职 writer 链路产草案；它负责规划、调度、汇总。
- **确定性工作不给 Agent**（沿用设计方案原则）：接口筛选、参数填充、批量调用、覆盖率计算、报告汇总全是平台代码，Agent 只做理解意图、选范围、排步骤、读结果下结论。巡检 522 个接口是平台循环调用，不是模型逐个调工具。

### 2.2 意图分流改造

`_handle_message` idle 分流顺序改成：

1. 现有强规则不变且优先：存入知识库、分析执行报告、明确 FC 编号生成接口用例、粘贴长需求（>200 字或含需求文档结构）→ 专职链路。
2. 明确知识问句（含「是什么/规则/为什么」且无动作词）→ 知识问答。
3. **其余全部 → 任务 Agent**（含「巡检/补/重跑/批量/统计/同步/检查/跑一遍」等动作任务，也含分流不准的模糊句）。
4. mock 模式（无网关）：任务 Agent 不可用，直接回复「当前 mock 模式，配置模型（deepseek 起步）后可处理任意任务」，不做规则模板模拟。

误判兜底三道：

- 任务 Agent 出的计划卡上有「这不是我要的」入口（取消计划），取消后用户重说，不产生副作用（计划确认前零执行）。
- 计划卡明示它理解的任务和范围（接口数/用例数/环境），理解错了在确认前就能发现。
- 专职链路误入任务 Agent 时，任务 Agent 的工具里有「转专职生成」工具（generate_functional_cases / generate_api_cases），计划里一步转交，不丢任务。

### 2.3 两阶段运行模型

任务 Agent 分两次运行，中间隔用户确认：

- **规划阶段**（只读工具）：理解任务 → 调只读工具摸清范围（接口数、覆盖情况、失败记录、环境列表）→ 输出结构化任务计划（§5.1）。此阶段工具集只有只读，物理上不可能执行/落盘。
- **执行阶段**（确认后）：平台按计划步骤逐步执行。步骤分两类：**确定性步骤**平台直接跑工具函数（如批量巡检调用）；**模型步骤**才调任务 Agent 或专职 Agent（如汇总结论、生成草案）。每步状态落库、发进度事件（§5.3）。

为什么不让 Agent 一次运行自己调完全部工具：长任务（522 接口巡检、批量生成几十条）单次 Runner 运行必超轮次/超时，且中途不可取消、不可见进度。计划落库后平台调度，Agent 只在需要判断的节点介入。

## 3. 工具清单全表

权限级别：`只读`（规划/执行都可调）/ `草案`（产出进草案，采纳才落盘）/ `执行`（对环境发请求或改运行时数据，须计划确认）/ `落盘`（写资产 Git，任务 Agent 不直接持有，只经草案采纳）。

### 3.1 只读工具

| 工具名 | 入参 | 出参 | 对应现有函数 | 状态 |
|---|---|---|---|---|
| list_contracts | keyword?, service?, module?, method?, page? | 接口清单（api_key/说明/模块/方法）+ 总数 | contract.scan_contracts + paging | 已有，需加筛选分页参数（现在全量返回，522 条爆上下文） |
| get_contract | api_key | 字段表全文 | contract.scan_contracts | 已有 |
| count_contracts | service?, module?, method? | 总数 + 按服务/模块/方法分布 | scan_contracts 聚合 | **新建**（规划阶段摸范围，禁止把全量清单喂模型） |
| list_functional_cases | keyword?, page? | FC 清单 + 总数 | cases.scan_functional_cases | 已有，加分页 |
| get_functional_case | fc_id | FC 全文 | cases.scan_functional_cases | 已有 |
| list_api_cases | keyword?, tag?, page? | AC 清单（id/标题/covers/标签）+ 总数 | cases.scan_api_cases | **新建** |
| get_api_case | ac_id | AC YAML 全文 | cases.scan_api_cases | **新建** |
| coverage_report | scope?（服务/模块） | 覆盖率：验证点覆盖状态、未覆盖接口清单（分页） | cases.compute_coverage + scan_contracts 对照 | **新建**（补覆盖任务核心） |
| list_requirement_points | status?, page? | RP 清单+覆盖状态 | requirement_points 服务 | **新建** |
| search_knowledge | keyword | 命中段落+出处 | knowledge.search_knowledge | 已有 |
| search_requirements | keyword | 命中段落+出处 | knowledge.search_requirements | 已有 |
| list_environments | — | 环境清单（id/名称/服务地址/是否有登录配置，不含密码） | models.Environment 查询 | **新建** |
| list_executions | status?, since?, page? | 执行记录（id/用例/结果/时间） | models.Execution 查询 | **新建**（重跑失败任务核心） |
| get_report | execution_id | 脱敏报告摘要 | report.load_report | 已有（现只认注入的单份报告，改按 id 读） |
| list_impacts | status? | 待处理变更影响清单 | impacts 服务 | **新建** |
| list_functions | — | 函数清单 | functions.list_functions | 已有 |

### 3.2 草案工具

| 工具名 | 入参 | 出参 | 对应 | 状态 |
|---|---|---|---|---|
| create_draft | kind, payload_json | 门禁预检结果 | gates.run_gates（captured 模式） | 已有 |
| generate_functional_cases | requirement_file 或需求文本, instruction? | 草案 id 列表 | 转专职链路 make_plan+generate_payloads+drafts.create_draft | **新建**（任务内转交，仍出草案等采纳） |
| generate_api_cases | fc_ids[], instruction? | 草案 id 列表 | api_planner+ac_writer 链路批量版 | **新建**（逐 FC 生成，失败单条报不阻断） |
| generate_case_for_api | api_key, instruction? | 草案 id | 按单接口拼最小 FC 上下文走 ac_writer | **新建**（巡检失败转用例、补覆盖用） |

### 3.3 执行工具（须计划确认，确认卡明示范围+环境）

| 工具名 | 入参 | 出参 | 对应 | 状态 |
|---|---|---|---|---|
| inspect_apis | 范围（service/module/method/keyword）, environment_id, concurrency=5 | 巡检汇总（通过/失败/跳过分类）+ 报告 id | **新建** inspection 服务：逐接口组请求（示例值填参、login_case_id 登录前置整批登一次、公共头）→ 状态码/耗时/响应必填字段校验 | **新建**（核心新能力；注意工作区已有未提交的 inspection.py 半成品，开发时先核对去留） |
| run_api_cases | ac_ids[] 或筛选条件, environment_id | 批次 id + 通过/失败汇总 | routers/executions 批量执行逻辑抽服务函数 | 部分已有（路由层有，抽 service 供工具调） |
| rerun_failed | since?, environment_id? | 批次 id + 汇总 | list_executions 取失败 ac_ids → run_api_cases | **新建**（组合工具，平台代码实现） |
| sync_apifox | services[] | 每服务接口数/变更数/影响数 | apifox 同步服务 | 部分已有（路由层有，抽 service） |
| detect_changes | — | 变更影响清单 | contracts/detect 逻辑 | 部分已有（抽 service） |

### 3.4 明确不给的工具

删除项目/用例/接口、采纳草案（落盘）、改环境配置、改设置、备份恢复。任务 Agent 产出全部停在草案/报告，用户在界面采纳。计划里出现这类诉求时，Agent 回复指引用户去对应页面操作。

### 3.5 工具实现规范

- 工具函数签名与现有 `_tools` 一致：入参标量/JSON 字符串，出参 JSON 字符串，错误返回人话字符串不抛异常（模型能读懂并调整）。
- 列表类工具强制分页+总数，单次返回上限 50 条，防 522 接口爆上下文。
- 执行类工具入参里的范围条件由平台展开成具体清单并计数，计划卡展示计数，执行时按清单跑，不许模型逐个枚举 api_key（枚举费轮次且易漏，范围展开是确定性工作归平台）。
- 每个工具调用记 AgentRun/步骤日志（工具名、入参摘要、耗时、结果摘要），脱敏走现有 mask 服务。

## 4. 计划与确认机制

### 4.1 计划卡结构（TaskPlanOut）

```json
{
  "task_summary": "巡检 vonci 所有 GET 接口",
  "understanding": "范围：vonci 服务全部 GET 接口共 213 个；环境：测试环境（登录前置 AC-LOGIN-USER）；必填参数无示例值的 17 个将跳过并列出",
  "steps": [
    {"id": "s1", "title": "巡检 213 个 GET 接口", "tool": "inspect_apis",
     "args": {"service": "vonci", "method": "GET", "environment_id": 2, "concurrency": 5},
     "kind": "execute", "estimate": "约 213 次请求，预计 1-3 分钟"},
    {"id": "s2", "title": "汇总失败并分类", "tool": "summarize", "kind": "model",
     "estimate": "模型调用 1 次"}
  ],
  "risks": ["将对测试环境发出 213 次真实请求", "17 个接口因缺必填参数跳过"],
  "questions": []
}
```

字段定死：task_summary / understanding / steps[]（id/title/tool/args/kind=readonly|draft|execute|model/estimate）/ risks[] / questions[]（复用 ReviewQuestion 结构，缺环境等关键信息时提问，答完才可确认）。步骤数上限 8，超了要求模型合并（批量工具一步顶多步）。

### 4.2 步骤状态机

```
pending → running → done / failed / skipped
任务整体：awaiting_confirm → running → done / failed / cancelled / partial（部分步骤失败但跑完）
```

- 计划落库（§6 数据结构），确认前可改：用户回话调整意见 → 任务 Agent 带原计划重新规划（复用现有计划调整模式）；计划卡上环境可下拉改、范围计数实时刷新（平台重算不靠模型）。
- 执行逐步推进：确定性步骤平台跑，模型步骤调 Agent；每步开始/结束写状态+日志+进度事件。
- 失败处理：单步失败默认停下汇报，用户选「跳过继续 / 重试本步 / 取消任务」；批量工具内部单条失败不算步骤失败（巡检 213 个挂 5 个是结果不是失败）。
- 取消：运行中可取消，当前批量工具在下一个检查点停（巡检逐接口检查取消标记），已完成步骤结果保留，任务标 cancelled。
- 超轮次保护：规划阶段 max_turns=10（沿用）；模型步骤单步 max_turns=10；任务总模型调用次数上限 20，超了停下汇报。429/幻觉工具/解析失败沿用 `_run_agent_once` 容错。
- 成本/耗时预估：计划卡每步 estimate 由平台按计数算（请求数、生成条数、模型调用次数），不让模型估。执行中显示已用时与进度（已完成 x/213）。

### 4.3 进度汇报（事件流）

借鉴 pi-agent 的事件流设计（§11）：后端任务执行发事件，前端订阅渲染步骤进度，不再一次 HTTP 等到底。

- 事件类型：task_started / step_started / step_progress（current/total）/ step_done / step_failed / task_done / task_cancelled。
- 传输：先用轮询（GET 任务状态接口，前端 2 秒一刷）落地，接口形态按事件设计，后续可换 SSE 不改前端结构。理由：现有前端无 SSE 基础设施，轮询够用且简单；巡检几分钟级，2 秒粒度可接受。
- 对话里任务卡片实时更新步骤状态；任务完成发一条汇总消息进对话（通过率、失败清单入口、草案入口）。

### 4.4 运行中注入消息（steering）

借鉴 pi 的 steering：任务运行中用户发消息，不打断当前步骤，消息排队，当前步骤结束时任务 Agent 读到并决定调整后续步骤（如「失败的先别生成用例」）。一期简化：运行中消息只支持「取消」和补充说明存档，步骤间由模型步骤读取；二期再做完整 steering。方案里预留字段，不一期硬做。

## 5. 安全门禁

1. **落盘只走草案**：任务 Agent 无采纳工具，生成类产出全是草案，用户界面采纳（可全部采纳，失败单独报，现有能力）。
2. **执行须确认范围+环境**：计划卡明示请求总数、目标环境、是否带登录；环境未指定且有多个环境时 questions 提问，不许默认猜。生产类环境（名称含 prod/生产）二次确认勾选。
3. **写接口保护**：巡检默认只允许 GET/HEAD；范围含 POST/PUT/DELETE 时计划卡红字风险+单独勾选确认，且逐接口参数必须有示例值否则跳过（防误下单类副作用）。补覆盖生成用例不执行写接口，无此问题。
4. **删除不开放**：见 §3.4。
5. **参数缺失跳过**：必填参数无示例/默认值不许模型编造填充，跳过并在报告列明原因；可选参数不填。
6. **脱敏**：巡检/执行报告请求响应走现有 mask（token/密码/手机号），工具出参给模型前先脱敏。
7. **限流与并发**：巡检并发默认 5、上限 10，单接口超时 10 秒，任务总时长上限 30 分钟；对目标环境友好，也防把测试环境打挂。
8. **审计**：任务计划、确认人动作、每步工具调用、执行范围全部进 audit_logs + AgentRun，可追溯。

## 6. 数据结构与 API 变更

### 6.1 数据结构

新增表（SQLite，运行时数据，资产仍 Git 为事实源）：

```sql
task_runs(
  id, conversation_id, project_id,
  task_text,            -- 用户原话
  plan_json,            -- TaskPlanOut 全文（含步骤 args）
  status,               -- awaiting_confirm/running/done/failed/cancelled/partial
  current_step,         -- 当前步骤 id
  result_summary,       -- 完成汇总文本
  created_at, updated_at, started_at, finished_at
)
task_steps(
  id, task_run_id, step_key, title, tool, args_json, kind,
  status,               -- pending/running/done/failed/skipped
  progress_current, progress_total,
  result_json,          -- 步骤结果摘要（大报告存文件，DB 只存引用）
  error, started_at, finished_at
)
```

巡检报告存文件 `data/reports/inspection-<task_id>.json`（与执行报告同目录同脱敏规则），task_steps.result_json 只存汇总+文件路径。Conversation.stage 增加 `awaiting_task_confirm / task_running` 两态（或复用 awaiting_plan_confirm + plan 类型标记——推荐加新态，状态机分支清晰）。

### 6.2 API 变更

| 接口 | 说明 |
|---|---|
| POST /conversations/{cid}/messages | 不变，分流内部新增任务分支，返回含 task 卡片消息 |
| GET /tasks/{tid} | 任务状态+步骤列表（前端轮询进度） |
| POST /tasks/{tid}/confirm | 确认计划开始执行（可带 environment_id 覆盖、写接口确认勾选） |
| POST /tasks/{tid}/cancel | 取消任务 |
| POST /tasks/{tid}/steps/{step_key}/retry | 失败步骤重试 |
| POST /tasks/{tid}/steps/{step_key}/skip | 跳过失败步骤继续 |
| GET /tasks/{tid}/report | 巡检/任务报告详情（分页失败清单） |

执行引擎：任务执行放后台协程（asyncio.create_task + DB 状态），与现有 execution-batches 202 模式一致；进程重启后 running 任务标 failed 并提示重跑（不做断点续跑，一期）。

### 6.3 前端改动

- 对话页新增任务计划卡组件（复用现有计划卡样式）：理解说明、步骤列表（工具/范围/预估）、风险红字、环境下拉、确认/取消/调整按钮；运行中变进度卡（步骤状态图标、x/total 进度条、取消按钮）；完成变汇总卡（结果、报告入口、草案入口）。
- 报告页或任务卡内展开失败清单（分页，按模块分组），失败接口行「生成用例」按钮。
- 设置页 Agent 列表自动多一行「通用任务」（AGENTS 加配置即可，见 §6.4），可单独配模型（默认继承全局，基线 deepseek）。

### 6.4 设置页

`ai_settings.AGENTS` 加 `{"key": "task_agent", "name": "通用任务", "duty": "理解一句话任务、规划步骤、调度工具执行并汇总", "role": "model"}`，build_agents 加定义。mock 模式任务 Agent 不可用并提示配置模型（§2.2）。

## 7. 模型基线与工具开放策略

用户定（2026-12-15）：起步就是 deepseek，只会更强不会更弱。不为小模型做妥协设计：

- **工具全集开放**：规划阶段给全部只读工具，执行阶段模型步骤给全部工具（只读+草案+执行）。不按步骤类型收窄工具子集——收窄是给弱模型的拐杖，强模型自己选工具更灵活，工具描述写清用途与禁止事项即可。唯一保留的阶段隔离是安全门禁而非能力妥协：规划阶段物理上只有只读工具（确认前零执行），执行阶段工具调用由调度器校验在已确认计划的范围/环境内（§5、§10.3 审批钩子）。
- **不做预取注入**：项目概况不预先塞进 prompt，模型自己调 count_contracts / coverage_report / list_environments 等只读工具摸清范围。摸底多花几轮调用，换规划上下文干净、信息不过期。
- **不做计划模板兜底**：巡检/补覆盖/重跑失败不预置模板计划，全部由模型现场规划。规划失败或超轮次就如实报错让用户重说或调整，不降级套模板装样子。mock 模式同理不模拟任务（§2.2）。
- **保留的保护与模型强弱无关**：计划确认门、落盘走草案、删除不开放、写接口单独勾选（§5）；轮次上限（规划/单步 max_turns=10、任务总模型调用上限 20）与成本预估明示（§4.2）。模型再强，这些也不撤——防的是误操作和失控花费，不是模型笨。
- 既有模型容错层保留（去围栏纠偏解析、幻觉工具纠正重试、429 退避）：那是网关/输出格式兼容，不是能力妥协，deepseek 实测也幻觉调过 glob/read 工具。

### 7.1 三个例子走一遍

**例 1「对所有 GET 接口做巡检」**：分流→任务 Agent。规划阶段模型调 count_contracts{method:GET} 摸分布、list_environments 看环境 → 计划卡：s1 inspect_apis{method:GET, environment:测试环境} 预估 213 请求 1–3 分钟，风险「17 个缺必填参数跳过」；s2 summarize。确认→平台并发调用→进度 213/213→汇总：通过 190、4xx 3、5xx 2、跳过 17、结构不符 1，失败清单按模块分组，可一键转用例。

**例 2「把交易模块没覆盖的接口补上用例」**：规划调 coverage_report{module:交易} → 未覆盖 12 个接口 → 计划：s1 generate_case_for_api ×12（批量一步，逐条出草案失败单独报），s2 summarize。确认→12 条草案进对话，用户全部采纳或逐条看。落盘仍等采纳。

**例 3「昨天失败的用例重跑一遍」**：规划调 list_executions{status:failed, since:昨天} → 失败 8 条 → 计划：s1 run_api_cases{ac_ids:[...], environment:原环境}，s2 summarize（对比上次结果：仍失败 3、已通过 5）。确认→批次执行→汇总。

## 8. 里程碑与验收

每步独立可验证，前一步不过不进下一步。

| 里程碑 | 内容 | 验收 |
|---|---|---|
| M1 任务骨架 | task_runs/task_steps 表、任务 Agent 定义+设置页、规划阶段（只读工具全集）、计划卡渲染、确认/取消 API；执行阶段只跑只读+模型步骤 | deepseek 一句话出合理计划卡；mock 模式明确提示配置模型；取消零副作用 |
| M2 巡检工具 | inspection 服务（组请求/填参/登录/并发/取消检查点/报告文件）、inspect_apis 工具、进度轮询、失败清单分页 | dev-mock+合成多模块接口巡检分类正确（通过/4xx/5xx/跳过/结构不符）；取消中途停；522 量级合成数据进度可见不超时 |
| M3 执行与生成工具 | run_api_cases/rerun_failed/generate_* 工具、步骤失败跳过/重试、汇总步骤 | 重跑失败、补覆盖两剧本 deepseek 跑通；草案落盘仍须采纳 |
| M4 分流与兜底 | 意图分流改造、误判兜底、写接口保护、生产环境二次确认 | 现有专职链路回归（需求→FC→AC 全流程）不破；ui-check 全过；模糊句不误入专职链路 |
| M5 真实模型验收 | deepseek-v4.1-flash 全剧本 | 见下 |

M5 验收剧本（真实模型，隔离项目）：①「对所有 GET 接口做巡检」计划→确认→报告；②「把交易模块没覆盖的接口补上用例」→草案→采纳；③「昨天失败的用例重跑一遍」→汇总对比；④模糊任务「看看下单这块测得怎么样」→计划合理或提问澄清；⑤专职链路回归一条需求全流程。每段记耗时/轮次/是否人工干预，平台问题修完复测。

## 9. 风险与取舍

- **规划质量**：模型可能规划出不存在的工具、错误范围、漏步骤。缓解：工具清单写死+幻觉纠正重试（已有）、计划卡人工确认、范围计数平台重算。取舍：接受计划偶尔要用户调整，不追求一次完美；基线 deepseek 起步只会更强，不为规划质量加模板拐杖。
- **耗时**：规划+执行多段模型调用，单任务可能 5–20 分钟。缓解：确定性步骤不调模型、进度可见、可取消、预估明示。取舍：不做流式逐字输出，步骤级进度够用。
- **与现有状态机冲突**：新 stage 与 awaiting_plan_confirm/reviewing_draft 并存，显式新任务切换规则要扩到任务态；任务运行中发普通消息的排队语义一期简化（§4.4）。缓解：M4 专门回归，状态转换写单元断言。
- **执行副作用**：巡检打真实环境、写接口误调用。缓解：§5 全套门禁，默认只读方法。
- **成本失控**：批量生成几十条草案是几十次模型调用。缓解：计划卡明示生成条数与预估调用次数，确认才跑；任务级模型调用上限 20（批量生成内部调用单独计数并在计划卡明示）。
- **不做**：多 Agent 并行规划、任务断点续跑、跨项目任务、定时任务 Agent（已有 schedules 确定性回归，不混）。

## 10. 框架选型对比：OpenAI Agents SDK vs pi-agent

### 10.1 两者是什么

- **OpenAI Agents SDK**（现用）：OpenAI 官方 Python/TS SDK，Agent+Runner+function_tool+handoffs，结构化输出、工具调用、轮次控制齐全。本平台锁版 openai-agents==0.8.4 + openai<2.45 + pydantic<2.14（Python 3.9 只能装 0.8.4，openai 2.46+ 与之不兼容，实测 500 已修）。
- **pi-agent**（pi-agent-core）：TypeScript/Node 22+ 的轻量 Agent 框架，特点是事件流（agent 运行全程事件订阅）、steering（运行中注入消息改方向）、beforeToolCall 钩子（工具调用前拦截审批）、工具定义简洁。生态与文档规模小于官方 SDK，面向编码 Agent 场景多。

### 10.2 结合本平台现状

| 维度 | 继续 Agents SDK | 迁 pi-agent |
|---|---|---|
| 语言栈 | 后端 Python/FastAPI，10 个 Agent、9 个工具、全部服务层（executor/contract/drafts/gates）都是 Python，同进程直调 | 需新增 Node 22+ 服务进程，工具全要跨进程 RPC 暴露 Python 服务层，或把服务层重写 TS——两条都是大工程 |
| 已验证资产 | 模型容错层（去围栏解析、幻觉工具纠正、429 退避、超轮次回收）全长在 SDK 的 Runner 之上，deepseek 全流程实测通 | 容错层要重做，网关兼容的坑重新踩 |
| 依赖风险 | Python 3.9 锁版是真实约束：agents 0.8.4 是支持 3.9 的最后一版，升级 SDK 必须先升 Python | Node 22+ 对用户本地 Mac 是新增环境要求（现只需 Python 3.9+/Node 20 构建前端） |
| 任务 Agent 需要的能力 | 规划+工具调用+结构化计划：SDK 够用；事件流/审批钩子/steering SDK 无现成，需平台自己实现（本方案 §4.3/§4.4/§5 已设计，工作量可控） | 事件流/steering/beforeToolCall 现成，正对任务 Agent 的进度/审批/注入需求 |
| 模型兼容 | chat_completions 模式接任意 OpenAI 兼容网关（Magpie/公益站已实测） | 同样支持多 provider，但网关兼容性需重新实测 |

### 10.3 结论：继续 Agents SDK，借鉴 pi 的三个设计点

继续的理由：平台全部能力在 Python 服务层，迁移成本是重写或双进程 RPC，换来的事件流/钩子/steering 在本方案里用平台代码实现只需几百行（任务状态落库+轮询、确认门在计划层、消息排队）。为框架特性迁语言栈不划算，且会丢掉已实测的模型容错层。

借鉴 pi 的设计点（本方案已吸收）：

1. **事件流进度** → §4.3 任务事件类型设计（先轮询传输，形态按事件，后续可换 SSE）。
2. **beforeToolCall 审批钩子** → §5 执行类工具的计划确认门：工具执行前平台拦截校验（范围/环境/写接口确认），不依赖模型自觉。实现位置在任务调度器调工具函数之前，等价于钩子。
3. **steering 运行中注入** → §4.4 消息排队、步骤间读取，一期简化、二期完整。

### 10.4 什么条件下值得迁移

同时满足多条再评估：①用户本地 Python 升到 3.11+ 且 SDK 新版仍满足不了需求（如官方放弃 chat_completions 兼容网关）；②任务 Agent 成为平台核心且 steering/实时事件流是刚需、轮询体验被用户明确否定；③平台决定加 Node 服务端（如前端 SSR/实时协作）使双进程成本摊薄；④pi-agent 生态成熟到有稳定的 Python 桥或官方多语言实现。单条不构成迁移理由。另：Python 3.9 锁版是中期风险，建议用户本地有条件时升 Python 3.11+，届时解锁 SDK 新版（此事与框架选型无关，单独提醒）。
