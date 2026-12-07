# QAWorkbench 用户使用指南

> 面向测试人员：尽量不写代码，也能挂项目、跑用例、造数、补用例、跟进缺陷。
> 技术架构与开发分工见 [docs/DESIGN.md](DESIGN.md)；各阶段交付验收见 [docs/deliveries/](deliveries/)。

## 1. 这是什么

QAWorkbench 是一个单机轻量测试工作台（Python + FastAPI + Jinja2 + HTMX + SQLite），
帮你把散在各处的测试工作收到一个地方：

- **挂任意 pytest 仓库**，自动读出用例的中文标题、预期结果、marker 与调用链；
- **导入 Apifox / OpenAPI 接口文档**，看版本变化与“哪些接口还没用例覆盖”；
- **造数与工具脚本**（Recipe）点一点就能跑，参数自动生成表单；
- **跑用例、看报告**，失败自动归因并生成 Bug 草稿；
- **不会写代码也能补用例**：在页面填中文草案，工作台按模板渲染成代码，
  过 4 道机械门禁、你确认 Diff 后才写入仓库；
- **AI 助手**（`/chat`）可以在浏览器里对话，调用与 MCP 完全一致的窄口工具。

数据默认存在运行命令时所在目录下的 `instance/`（可用环境变量 `QAW_DATA_DIR` 改位置），
模型 Key 与 Apifox Token 只存 `instance/keys/`（文件权限 0600），不进数据库、不进日志。

## 2. 快速开始

### 2.1 安装与初始化

```bash
# 安装依赖（推荐 uv；未装 uv 时可用 venv + pip）
uv sync --extra dev --extra mcp
# 备选：python3 -m venv .venv && .venv/bin/pip install -e ".[dev,mcp]"

# 初始化工作台数据目录（默认 instance/）
export QAW_DATA_DIR=instance
.venv/bin/qaw init
```

### 2.2 挂载你的测试项目

```bash
# 挂任意 pytest 仓库（通用适配器）
# 没有 .qaw/project.yaml 也能挂：会自动生成一份默认配置并写到
# <项目>/.qaw/project.yaml（CLI 会提示“已自动生成默认配置”）。
# 默认配置：通用 pytest 适配器；解释器取当前工作台 venv 的 Python；
# 用例目录按实际存在的 tests/ 或 test/ 推断（默认 tests/）；
# 默认带一个允许写操作的 test 环境。已有配置文件时绝不覆盖，
# 生成后如需改解释器或目录，直接编辑 .qaw/project.yaml 再重新挂载。
.venv/bin/qaw project add /path/to/your-pytest-repo

# 挂 TestFramework（专用适配器，无需在其仓库内新增 .qaw 配置）
.venv/bin/qaw project add ~/Code/TestFramework --adapter testframework

# 同步索引：扫描用例与能力目录
.venv/bin/qaw index sync <project_id>
.venv/bin/qaw index sync testframework --full   # TestFramework 全量同步

# 空目录想从零开始：脚手架会初始化项目并跑通首条用例
.venv/bin/qaw project scaffold /path/to/new-project --name my-project
```

`project_id` 是挂载时生成的项目标识，`qaw project list` 可以查看。

### 2.3 启动

```bash
# Web 控制台（默认 http://127.0.0.1:8800）
.venv/bin/qaw web
# 改地址/端口：.venv/bin/qaw web --host 0.0.0.0 --port 8801，
# 或用环境变量 QAW_HOST / QAW_PORT

# 只用 CLI / MCP 时，另开一个终端启动执行队列 Worker
# （Web 控制台已内置 Worker，用 Web 时不用单独启动）
.venv/bin/qaw worker
```

首次打开 Web 时，右上角填一下操作人昵称（存在浏览器 Cookie 里），
之后你的运行、草案、缺陷记录都会带上这个名字。

## 3. 日常工作流（推荐顺序）

1. **挂项目、同步索引**（上节）。
2. **导入接口文档**（第 4 节），看接口变化与覆盖缺口。
3. **在 `/cases` 挑用例跑**，或在 `/recipes` 造数（第 5、6 节）。
4. **在 `/runs` 看结果**；失败的去 `/defects` 跟进（第 7 节）。
5. **缺用例时**，在 `/drafts` 新建补用例草案，走门禁与确认（第 8 节）。
6. **重复的“造数 + 跑几条用例”**串成套件（第 9 节），下次一键执行。

## 4. 接口契约与覆盖（`/endpoints`）

- **导入**：页面点“导入并计算 Diff”，上传 Apifox 导出的 OpenAPI 3.0/3.1 JSON/YAML 或 Swagger 2.0；
  CLI：`.venv/bin/qaw endpoint import <project_id> /path/to/openapi.json --version v1`。
- **版本 Diff**：再次导入新版本后，接口按 `(method, path)` 对比上一快照，
  标记 `added`（新增）、`modified`（必填参数增删、字段类型或枚举变化）、`removed`（已下线，
  提示关联用例需核查）。目录树优先读 `x-apifox-folder`，缺失时回退到 `tags[0]`。
- **覆盖缺口**：页面可按覆盖状态筛选，直接列出“本次变更中尚未被用例覆盖的接口清单”；
  CLI：`.venv/bin/qaw endpoint gaps <project_id>`。
  缺口清单可对照着在 `/drafts` 手工起草补用例草案（目前没有从接口一键跳转到草案的按钮）。
- **Apifox 在线同步**：在 `/endpoints` 填 Apifox 项目 ID + 只读 Access Token（保存后只显示掩码），
  点“在线同步”拉取最新 OpenAPI 并做增量 Diff，不会清空重插已有数据。
  CLI：`.venv/bin/qaw apifox config-save <project_id> --project-id <id>`、
  `.venv/bin/qaw apifox sync <project_id>`、`.venv/bin/qaw apifox config-show <project_id>`。

## 5. 用例（`/cases`）与执行台（`/runs`）

### 用例页

- 按产品 / 模块树形展示中文标题、预期结果、marker、调用链与历史状态；
- 支持关键词搜索；点进用例详情点“运行此用例”（跳转到 `/runs` 入队），
  或直接在 `/runs` 填 targets 入队。页面目前没有勾选批量运行与“存为套件”入口，
  套件请在 `/suites` 新建（见第 9 节）或用 CLI `qaw suite create`。
- CLI：`.venv/bin/qaw case search <project_id> --q 关键词`、
  `.venv/bin/qaw case show <project_id> <case_id>`。

### 执行

- Web：在用例详情页点“运行此用例”，或在 `/runs` 直接入队；
  CLI：`.venv/bin/qaw run pytest <project_id> --env test -t tests/api/order/test_order_create.py`。
- **环境写锁**：同一环境的写 / 造数任务会自动串行排队，只读任务可并发，
  避免多人同时跑导致测试账号数据打架。
- **执行台**（`/runs`）：队列状态、实时日志流（SSE）、单条用例的断言与 HTTP 轨迹展开、
  失败用例可从 `/defects` 的回归清单一键重跑（或在 `/runs` 重新入队）、一键导出 Markdown 测试报告（`/runs/<run_id>/report.md`，
  CLI：`.venv/bin/qaw report export <run_id>`）。
- CLI 查看与取消：`.venv/bin/qaw run list <project_id>`、`.venv/bin/qaw run show <run_id>`、
  `.venv/bin/qaw run cancel <run_id>`。

> 注意：用例在哪个 Python 环境里跑，取挂载项目配置的解释器。
> 如果项目有自己的 `.venv`，确保项目配置指向它，否则可能出现第三方依赖找不到的情况。

## 6. 造数与工具中心（`/recipes`）

Recipe 是注册好的造数 / 清理 / 探测脚本（如“造一个已开户并入金的测试用户”）。

- 页面按分类展示卡片，点开自动按参数 Schema 渲染表单，提交后右侧实时滚日志，
  结束后展示可一键复制的结果键值表（如手机号、user_id）。
- CLI：`.venv/bin/qaw recipe list <project_id>`、`.venv/bin/qaw recipe sync <project_id>`、
  `.venv/bin/qaw recipe run <project_id> <recipe_id> --env test --param amount=100`。
  注意 `--env` 是必填项（Recipe 只能在允许的环境里执行）。
- 参数有类型、必填、取值范围校验，不合规会中文报错；只能在允许的环境（如 `test`）里执行。

## 7. 缺陷归因与知识库（`/defects`、`/knowledge`）

### 缺陷页

失败用例在运行结果里会标注失败类型；从失败运行生成缺陷记录时按此自动归类：

- `env_block`：环境阻塞（如连不上服务），先修环境，不算产品缺陷；
- `bug`：真实缺陷；
- （`flaky` 与 `spec_gap` 分类目前暂不产出，见第 16 节已知限制）

每条缺陷带 HTTP / 断言证据预览，可一键生成 Bug 草稿、
从回归清单一键触发重跑。跑完后在 `/runs` 导出 Markdown 测试报告。

### 知识库页

知识库条目（如环境怪癖、Flaky 结论、业务规则）可以在 `/knowledge` 用 Markdown 卡片维护，
AI 助手与 MCP 都能读到。MCP 工具：`query_knowledge`、`save_knowledge`。
（目前知识库以后台表存储，未与 `.qa/` 文件双向同步，见第 16 节。）

另外 `qaw/playbooks/` 里有精简任务卡（固定输入输出 Schema），如失败归因、按接口补用例、
Apifox 同步后补缺口，供助手按步骤执行。

## 8. 无代码补用例：草案工作台（`/drafts`）

这是“不会写代码也能补用例”的核心流程，全程确定性、可审计：

1. **提交草案**：在 `/drafts` 新建；填中文标题、预期结果、调用方法、参数与断言，
   提交的是结构化 JSON 草案，不是代码。
2. **确认**：点“确认草案”，草案进入 `confirmed` 状态。
   如果门禁失败过，详情页会把草案显示为可编辑文本框，改完再点确认即可重跑门禁。
3. **渲染与门禁**：点“渲染检查”，工作台按 Jinja2 模板把草案渲染成 Python 代码
   （字符串与参数一律安全转义），再按顺序过 4 道机械门禁：
   Ruff → AST 反模式检查（裸 `time.sleep`、无断言、空 `except` 等）
   → pytest `--collect-only` → 可选单条试跑。
   门禁全程在临时暂存区跑，**门禁全绿 + 你确认之前，绝不写目标仓库的正式目录**。
4. **看 Diff、采纳**：页面展示 Unified Diff，确认无误点“采纳写入”，代码才落盘。

CLI 同样能走全流程：`qaw draft submit / list / show / confirm / render / apply / diff`。
MCP 工具：`submit_draft`、`render_and_check_draft`（仅预览，不改原仓库；
落盘必须由测试人员在 Web 点确认，或本地 CLI 显式带 `--approve` 交互确认）。

模板目前有 4 类：pytest 用例、Recipe 脚本、Service 方法、重构用例（`refactor_case`）。
（`api_endpoint` 模板文件存在，但草案提交暂不支持该类型。）

## 9. 无代码编排套件（`/suites`）

把“Recipe 造数 + 多条 pytest 用例”串成一个套件，下次一键执行：

- 在 `/suites` 新建后填步骤 JSON（Recipe 造数 + pytest 用例），或用 CLI `qaw suite create`；
- 步骤按顺序执行，默认某步失败即停止（`stop_on_fail`，默认开启），服从环境写锁；
- CLI：`qaw suite list / create / show / run / delete`；MCP 工具：`list_suites`、`run_suite`。

## 10. AI 测试助手（`/chat`）

浏览器内嵌对话助手，调用的工具集与 MCP 完全一致（17 个核心窄口工具），
没有通用文件读写与 bash 工具。

- **配置模型**：在 `/chat` 页面：Key 通过“保存 Key”表单单独保存（只显示掩码），
  base_url 与模型名在发送消息的表单里填写；也可直接用环境变量：
  `QAW_MODEL_BASE_URL`（默认 `https://api.openai.com/v1`）、
  `QAW_MODEL_MODEL`（默认 `gpt-4o-mini`）、`QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）。
  Key 只存 `instance/keys/`（0600）或环境变量，页面上只显示掩码。
  未配置 Key 时，`/chat` 会明确提示不可用。
- **对话**：直接说需求，如“查一下订单创建接口最近的变更，有缺口就帮我起草补用例的草案”。
  页面会展示每次工具调用的入参与结果，生成的草案或运行记录可一键跳转。
- **安全上限**：单次对话最多 8 步工具调用、单次模型请求超时 60 秒；
  同一个工具用同样的错误参数连错 2 次会自动中断并告诉你原因。
  助手只能提议，不能直接写仓库文件——落盘永远要经过第 8 节的门禁与人工确认。

## 11. CLI 与 MCP 速查

```bash
qaw init                                  # 初始化数据目录
qaw web [--host 127.0.0.1] [--port 8800]  # 启动 Web 控制台
qaw worker [--once]                       # 启动执行队列 Worker（仅 CLI/MCP 独立使用时需要）
qaw project add <path> [--adapter testframework]
qaw project scaffold <path> --name <name> # 空目录一键初始化新项目
qaw project list
qaw index sync <project_id> [--full]
qaw endpoint import <project_id> <openapi.json> --version v1
qaw endpoint list <project_id>
qaw endpoint gaps <project_id>
qaw case search <project_id> --q <关键词>
qaw case show <project_id> <case_id>
qaw recipe list <project_id>
qaw recipe sync <project_id>
qaw recipe run <project_id> <recipe_id> --env test --param k=v
qaw run pytest <project_id> --env test -t <nodeid>
qaw run list <project_id> / show <run_id> / cancel <run_id>
qaw report export <run_id>
qaw draft submit / list / show / confirm / render / apply / diff
qaw suite list / create / show / run / delete
qaw apifox sync <project_id>
qaw apifox config-save <project_id> --project-id <id>
qaw apifox config-show <project_id>
qaw requirement list / create / get / update / import <project_id>
qaw requirement validate <project_id> [slug]   # 严格校验需求文档格式；不带 slug 时校验全部
qaw requirement impact <project_id> <slug>     # 需求升版影响分析，清单落 impact/v<版本>.md
qaw requirement impact-resolve <project_id> <slug> <版本>  # 复核清除影响清单
qaw requirement traceability <project_id>       # 打印追溯矩阵（需求 × 用例/代码/缺陷/最近结果/覆盖状态/套件）
qaw requirement-case generate <project_id> <slug>
qaw requirement-case export <project_id> <slug> --fmt markdown|json|csv -o <文件>
qaw apitest export <project_id> --requirement <slug> --out-dir <目录> [--base-url <地址>]
```

MCP 接入（供 Codex / Claude Code 等客户端以 stdio 启动）：

```bash
.venv/bin/qaw-mcp
```

共 40 个工具：17 个核心工具（查项目、用例、接口、覆盖缺口、能力目录、Recipe、
跑用例、读运行结果、提交与检查草案、生成缺陷草稿、读写知识库）+ 套件 3 个 + Apifox 2 个
+ 需求 5 个 + 需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个。
套件工具现为 `list_suites` / `run_suite` / `create_suite`（新增 `create_suite`，
agent 可按业务场景编套件，归属需求见第 14 节）。
MCP 故意不提供“直接覆写仓库文件”的免审工具：采纳落盘必须由调用方显式传
`approved: true`，且门禁全绿，否则服务层直接拒绝。

## 12. 通用工作台：需求 → 用例 → 接口自动化测试工程

需求不落数据库，单一事实来源是挂载项目里的 Markdown 文档：
`<项目>/.qaw/requirements/<需求 slug>/index.md`（YAML frontmatter：
id、标题、状态 draft/reviewing/approved/deprecated、版本、负责人、关联接口、
关联需求；正文固定小节：背景 / 业务目标 / 适用范围 / 业务规则表，
每行规则含编号、条件/输入、预期行为/输出、优先级、关联接口、用例提示、边界/枚举说明）。

```bash
# 1. 在项目里写需求文档（或在 /requirements 页面新建/编辑），然后生成用例
qaw requirement-case generate <project_id> <slug>   # 每条规则至少 1 条正向用例，带边界信号时另有边界用例
# 需求页“生成用例”可逐条勾选后批量提交为草案，走 /drafts 的 4 道门禁与人工确认落盘

# 2. 导出用例集（纯读，不写仓库）
qaw requirement-case export <project_id> <slug> --fmt markdown -o cases.md
qaw requirement-case export <project_id> <slug> --fmt json -o cases.json
qaw requirement-case export <project_id> <slug> --fmt csv -o cases.csv

# 3. 导出接口自动化测试工程（真实 httpx 调用，门禁通过后才给下载）
qaw apitest export <project_id> --requirement <slug> --out-dir ./apitest-out --base-url https://petstore.swagger.io
# 注意：若接口路径本身带 /v2 前缀，base-url 不要再带 /v2，否则路径会 double

# 可选：把文档导入数据库做快照（幂等；文档仍是事实来源，不改 schema.sql）
qaw requirement import <project_id>

# 写完需求文档先校验格式（frontmatter 缺字段、规则表列不对、规则编号不连续等都会报错并指明行与字段）
qaw requirement validate <project_id> <slug>   # 不带 slug 时校验全部需求；需求详情页也有“校验格式”按钮
# 生成用例前会先校验，格式漂移的文档直接拒绝生成，不会错生成
```

生成工程的 `base_url`（接口服务根地址）按以下顺序覆盖，高优先级胜出：
环境变量 `PETSTORE_BASE_URL` > 导出时传入的 `base_url`（固化为生成工程 `conftest.py`
里 `BASE_URL` 的默认值）> 生成器默认值。导出或执行时传入的服务地址会过 SSRF 白名单
校验：私网 / 回环 / 云元数据地址默认拒绝，`localhost` 须显式放行
（环境变量 `QAW_ALLOW_LOCALHOST=1`），否则生成与执行都会中文报错拒绝。

## 13. AI 闭环：让外部 agent 编写与调整用例

一期工作台自身不提供 AI 能力，不内置模型调用，也不复用 `/chat` 助手做这件事；
工作台只提供入口，由外部 agent 按 skill 走完闭环。两份 skill 都在仓库里：

- 编写与调整：`qaw/skills/api_case_authoring/SKILL.md`（+ 同目录 `schema.json`）
- 打分：`qaw/skills/case_scoring/SKILL.md`（+ `rubric.yaml` 与 `schema.json`）

闭环（全程可无人工点击）：读需求文档 → 生成用例 → 提交草案 → 确认 →
渲染过 4 道门禁 → 采纳落盘 → 执行 → 读失败归因 → 按归因调整用例
（改 spec、重提交、重确认、重过门禁、重执行）→ 导出自动化测试工程 →
（可选）提交打分。入口分两类，同一份数据结构：REST API（`/api/agent/...`，
另有 `/api/scoring/...`）与 MCP 工具（`qaw-mcp`，40 个）。

三条红线（写进 skill，服务层强制执行）：

- 草案提交先过 spec 结构校验；落盘前必须确认 + 渲染 + 4 道门禁全绿。
- 采纳一步必须显式传 `{"approved": true}`（API 请求体或 MCP `apply_draft` 参数），
  缺省或 `false` 时直接拒绝，绝不默认自动落盘。
- 需求文档对外部 agent 只读不写（改需求等于自己改考卷）；用例删除不对外部 agent 开放。
  读到需求与实现矛盾、或需要删用例时，agent 应停下来问人，由人处理。

失败调整先读归因再决策：`env_block`（环境阻塞）修环境重跑、不要改用例；
`bug` 先判用例错还是接口错，用例错按需求改 spec，接口疑似真缺陷时不要改断言迁就错误返回。
同一用例连续调整 3 轮仍未通过时停下来问人。

生成、打分、调整前要先查知识库（skill 版本化见第 15 节）：
skill 强制要求先调 `query_knowledge`（MCP）或 `GET /api/agent/knowledge`
（另有别名 `GET /api/knowledge`）检索业务知识，再动手；新结论用 `save_knowledge`
写回时须带来源。已采纳的用例会被冻结——原地改 spec 会被中文错误拒绝，
调整必须走 `refactor_case` 新草案；每次执行都会在运行记录里留一份快照
（需求版本 + 用例文件 sha256），可在运行详情里查看。

## 14. 追溯矩阵与需求升版影响分析

导航栏“追溯矩阵”打开 `/requirements/traceability`：一行一个需求，
列出每个需求的用例、代码、缺陷、最近结果、覆盖状态与套件。

- **覆盖状态**：没有关联用例的需求标“未覆盖”；关联用例已采纳但最近一次执行失败的标失败；
  已采纳用例被需求升版标记为待复核的，矩阵里同样可见。
- **孤儿缺陷**：没有关联需求的缺陷单独列在矩阵下方，提示去补链（先确认缺陷属于哪个需求，
  再到缺陷记录里关联）。
- **套件列**：每个需求归属的套件（一个套件 = 一个业务场景，见第 9 节）列在同一行；
  未归属任何需求的套件也列出，不会漏掉。

需求改了怎么办（升版影响分析）：

```bash
# 1. 在需求文档里把 version 升版（如 version: 1 → 2），保存
# 2. 分析影响：关联用例标 needs_review、已生成代码标 stale、受影响套件列出，
#    清单写到 <项目>/.qaw/requirements/<slug>/impact/v<版本>.md + 同名 .json（可进 Git）
qaw requirement impact <project_id> <slug>
# 也可在需求详情页或追溯矩阵页点“分析影响”

# 3. 逐条复核受影响的用例（按需重生成 / 调整 / 确认仍有效），复核完清除清单
qaw requirement impact-resolve <project_id> <slug> <版本>
# 只看矩阵不分析：qaw requirement traceability <project_id>
```

注意：影响清单是当前版本的全量关联，不是新旧规则逐条 diff——旧版需求文档不保留，
所以清单会列出该需求当前全部关联用例与代码，由人逐条复核。

## 15. Skill 版本化（`skill_version` 声明与服务端校验）

两份 agent skill 都有版本号，当前均为 `1.0.0`：

- 打分：`case_scoring@1.0.0`（`qaw/skills/case_scoring/`，`rubric.yaml` 与 `schema.json` 带版本）
- 编写与调整：`api_case_authoring@1.0.0`（`qaw/skills/api_case_authoring/`，`schema.json` 带版本）

调用 API 或 MCP 入口时可以在请求里声明所用版本，服务端会校验：

| 声明 | 服务端行为 |
| --- | --- |
| 不传 `skill_version`（或传空串） | 按当前版本处理，并在响应 / 落盘记录里写明实际用的版本 |
| 传 `1.0.0` 或 `case_scoring@1.0.0` | 校验通过，按该版本处理并记录 |
| 传不支持的版本（如 `9.9.9`） | 返回中文 `VALIDATION_ERROR`，拒绝执行，不静默按新版跑 |

打分提交的请求体可带 `skill_version`（MCP `submit_case_scores` 同样可带）；
落盘的打分结果（`scores/<时间戳>.json` 与同名 `.md` 摘要）会记录本次任务绑定的
`skill_version`。生成用例入口（`POST /api/agent/requirements/{slug}/cases/generate`、
MCP `generate_requirement_cases`）同样接受 `skill_version` 并在响应里回显解析后的版本。

skill 升级时只改注册表与对应 skill 目录里的 `version` 字段；历史任务沿用原绑定版本，
已落盘的打分结果与已采纳用例不受升级影响（不回溯改写）。

## 16. 已知限制

- Recipe 的 `regex` 输出格式尚未支持（Phase 1 遗留，见 `docs/deliveries/phase1-mvp.md`）。
- 缺陷归因目前只产出 `env_block` 与 `bug`，不产出 `flaky` 与 `spec_gap`。
  环境阻塞只按异常消息首行判断：断言失败即使源码里写了 `timeout=15` 这类字样，
  也不会被误判为环境阻塞。
- 套件运行结果不持久化，执行后请通过页面上的运行链接查看。
- 知识库目前以后台表存储，未与 `.qa/` 文件双向同步。
- `/endpoints` 没有一键发起补用例草案的按钮，`/cases` 没有勾选批量运行与“存为套件”入口；
  对应操作分别见第 8、9 节。
- AI 闭环里需求文档对外部 agent 只读不写，用例删除不对外部 agent 开放；
  打分与编写/调整均由外部 agent 执行，一期工作台自身不提供 AI 能力。
  但 MCP 的 `create_requirement` / `update_requirement` 仍注册存在，
  不遵守 skill 的 agent 可直接调用，服务端不拦截（见交付文档 §十一.8 的 F6）。
- 知识库写回的来源目前靠 `verified_by` 与正文记录，没有独立的 source 字段
  （需改表，本轮未做，见交付文档 §十一.8 的 F8）。
- 需求升版影响清单是当前版本的全量关联，不是新旧规则逐条 diff（见第 14 节）。
- 执行快照的需求关联优先用已采纳草案的来源标记，查不到时记 null。
- 本指南未覆盖 Phase 3（多人内网共享、Flaky 统计、独立打包）——尚未实现。

## 17. 出问题先看这里

| 现象 | 先检查 |
| --- | --- |
| Web 能打开，但跑用例一直排队不动 | 是否只开了 Web 没开 Worker？Web 内置 Worker，一般不用单独开；只用 CLI/MCP 时必须另开 `qaw worker` |
| 挂项目后用例扫不到 / 跑不起来 | 先看 `<项目>/.qaw/project.yaml` 是否为自动生成的默认配置：默认只扫 `tests/`（或 `test/`），解释器取工作台 venv 的 Python；目录或解释器不对就直接改这个文件，再重新挂载并同步索引 |
| 草案门禁报“未注册导入” | 只有草案新引入的第三方导入才拦截；目标文件里已有的导入不再拦截（若仍报错，检查草案是否引入了新库） |
| 用例报第三方库找不到（如 `loguru`） | 挂载项目的解释器配置是否指向项目自己的 `.venv` |
| `/chat` 提示未配置模型 | 是否配了 Key（页面配置或 `QAW_MODEL_API_KEY` 环境变量），以及 base_url / 模型名是否正确 |
| Apifox 同步失败 | Token 是否为只读 Access Token、项目 ID 是否正确；同步失败会返回中文错误，按提示修正 |
| 草案门禁报中文错误 | 按报错改草案：常见是裸 `time.sleep`、无断言、参数名不合法；在 `/drafts` 详情页改完重确认即可 |
| 端口被占用 | 换端口：`qaw web --port 8801`，或设 `QAW_PORT` |
