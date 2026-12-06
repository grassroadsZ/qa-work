# QAWorkbench Phase 2B 交付与验收报告

- 验收日期：2026-12-06
- 基线提交：`1eaf595e2faa8e5fa7d9b8f02dc5d730f80e9286`（`main`，PR #2 评审包移入 `docs/changelog/` 之后）
- 原交付分支：`feat/phase-2b`；复查基线：`81f79b8`，整改在 `main` 收口。
- 本批结论：2.4 套件、2.5 缺陷与知识库页面、2.6 助手及 Apifox 同步已实现；**Phase 2 DoD 仍有未完成项**。本报告已按 2026-12-06 复查更新，逐项问题与截图见 [复查整改记录](phase2b-review.md)。
- 工作方式：2.4 / 2.5 / 2.6 / Apifox 四条线并行实现、目录所有权隔离，最后由总协调人统一接线（`web/app.py`、`base.html`、`cli/main.py`、`mcp/server.py`）并联调。

> <span style="color:#b91c1c">未完成项：2.5 的 `.qa/` 文件同步、Flaky / spec_gap 自动分类仍待实现；真实模型与 Apifox 成功链路待配置有效凭据验收。套件级历史尚无独立持久化。以下分别记录实现状态与实测边界。</span>

## 一、范围对照表（对照 DESIGN §10 Phase 2）

| 序号 | DESIGN 对应 | 交付物 | 状态 |
| :--- | :--- | :--- | :--- |
| 2.4 | 无代码编排套件 | `qaw/core/suite_service.py` + `/suites` 页面 + `/cases` 存为套件 + `qaw suite` CLI + MCP `list_suites` / `run_suite` | 已完成 |
| 2.5 | 缺陷归因、知识库与 Playbooks | `/defects`、`/knowledge`、3 张任务卡及 wheel 资源；回归包含原失败用例 | 部分完成：知识存 SQLite，`.qa/` 文件同步与完整自动分类待补 |
| 2.6 | Web 内嵌 AI 助手 | `qaw/interfaces/assistant/`、`/chat`、与 MCP 共用全部 21 个工具、本地凭证加密 | 实现完成；真实模型调用待有效凭据验收 |
| 2.6 延伸 | Apifox 在线同步（§5.1 第 2 项） | `apifox_service.sync_from_apifox`、Web / CLI / MCP 入口、快照与覆盖缺口 | 实现完成；Mock 契约与错误路径已测，真实成功链路待有效凭据验收 |

### DoD 检查表

| DoD | 证据 |
| :--- | :--- |
| 2.4：页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行 | `tests/test_phase2b_suites.py` 覆盖真实 Worker 按序执行、失败中断与继续；真实浏览器完成 Recipe + pytest 两步套件，截图见复查记录第 8 节 |
| 2.4：套件 CRUD 与步骤校验 | 创建/更新时校验步骤、Recipe 参数、环境及 pytest 适配器限制；只改环境时重新校验原有步骤；超时取消当前任务并停止，Web 轮询交给线程池 |
| 2.5：失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告 | `/defects/from-run` 仅允许 failed / error 记录生成草稿，详情包含证据与回归清单；报告复用 `/runs/{id}/report.md`；完整自动分类仍待补 |
| 2.5：回归清单一键重跑 | 缺陷详情 `POST /defects/{id}/rerun` 仅调 `runner_service.enqueue_pytest_run` 入队，303 跳新 run；测试在 DB 核查新 run 为 `queued` 且 `target_ref` 含回归 nodeid |
| 2.5：`.qa/` 知识条目可页面编辑并被 MCP 读取 | 部分完成：Web 与 MCP 共用 SQLite `knowledge_entries`；真实浏览器已编辑并保存知识条目，`.qa/` 文件同步待补 |
| 2.5：Playbooks 精简任务卡 | `triage_failure`、`create_case_from_endpoint`、`sync_apifox_and_fill_gaps` 均含 Input / Output Schema；实际 wheel 已检查包含全部 3 张；3.2 的 `refactor_legacy_case` 属后续范围 |
| 2.6：支持配置 OpenAI 兼容模型（Key 加密存本地），浏览器直接聊天调用与 MCP 完全一致的工具集 | 注册表与 MCP 共用全部 21 个函数，Key / Token Fernet 加密、旧配置自动迁移，Fake 客户端覆盖工具循环；真实模型成功调用待验收 |
| 2.6：执行循环上限与中断规则 | `MAX_STEPS = 8` 硬上限（按工具调用次数计）；同一工具+同一参数连续失败 2 次中断并返回中文原因；成功或换参即重置计数 |
| Apifox：配置项目 ID + 只读 Token，一键拉取最新 OpenAPI JSON | `tests/test_phase2b_apifox_sync.py` 20 个测试；MockTransport 断言锁定 POST 契约（见第二节） |
| Apifox：增量 Diff，禁清空重插 | 3 次同步后快照 3 行、接口行 8 行（旧行保留）；`added/modified/removed` 分类正确；代码中无任何 DELETE/TRUNCATE |
| Apifox：同步后覆盖率缺口联动展示 | 缺口根据当前快照与用例关联计算，重复同步无 Diff 时仍保留未覆盖接口；页面展示 Diff 与缺口，字段级回归验收需单独确认 |
| 三端薄调用层（Service First §1.2） | Web / CLI / MCP 共用同一服务层；新增的 CLI 子命令（`suite`、`apifox`）与 MCP 工具均为薄注册；对应测试见第四节 |
| 每次提交前 Ruff + pytest 门禁 | 见第五节及推前评审包：Ruff 通过，pytest 183 passed；既有 Warning 1，新增 0 |

## 二、四条线实现说明

### 2.4 无代码编排套件

- 服务：`qaw/core/suite_service.py`。步骤格式 `{"kind": "recipe", "recipe_id", "params"}` / `{"kind": "pytest", "target", "name"}`，同时兼容 DESIGN §11.4 旧写法（入库前归一化）；`stop_on_fail` 默认 `True`。`SuiteOut` / `SuiteStepResult` / `SuiteRunResult` 定义在服务内（`models/` 冻结，不动它）。
- 顺序执行：服务层入队后轮询 `get_run`，前一步结束后再入队下一步；Web 在线程池中等待，由后台 Worker 执行。无 Worker 时默认 120s/步超时，取消当前任务并始终停止套件，即使 `stop_on_fail=False`。CLI 默认通过 `drive=Worker.run_once` 驱动本地队列（`--no-drive` 可关）；MCP 依赖后台 Worker。
- 各步骤 run 已持久化，套件级历史尚无独立表。Web 通过 `?run_ids=` 回显步骤结果，保留查询串刷新可继续显示，从列表重新进入则没有上次结果。
- Web：`/suites` 列表/新建、`/suites/{id}` 详情/编辑/执行/删除；`/cases` 勾选后“存为套件”（`_case_cards.html` 勾选栏按钮，`formaction="/suites/new"`）。
- CLI：`qaw suite list/create/run/show/delete`（`qaw/interfaces/cli/suite_cli.py`，`suite_app`）；MCP：`list_suites` / `run_suite`（`qaw/interfaces/mcp/suite_tools.py`，`register_suite_tools(mcp)`）。

### 2.5 缺陷归因与知识库收尾

- 服务层复用 `defect_service` 与 `knowledge_service`，补齐列表与详情查询。复查后仅 failed / error 用例可生成缺陷，回归清单首项始终包含原失败 nodeid，读取历史空清单时自动补齐并去重；知识存储仍为 SQLite。
- Web：`GET /defects?category=&status=`（分类与状态双过滤）、`POST /defects/from-run`（需 `run_id` + `nodeid`，303 跳详情页）、`GET /defects/{id}`（证据预览、根因、回归清单）、`POST /defects/{id}/rerun`（回归重跑入队，303 跳新 run）；`GET /knowledge?q=&topic=&edit_id=`、`POST /knowledge`（新建/编辑，标签逗号分隔）。
- Playbooks：`qaw/playbooks/triage_failure.md`、`create_case_from_endpoint.md`、`sync_apifox_and_fill_gaps.md`。

### 2.6 Web 内嵌 AI 助手

- 包：`qaw/interfaces/assistant/` 包含工具注册表、OpenAI 兼容客户端、执行循环、凭证与聊天记录存储；客户端单请求超时 60s，`trust_env=False`。JSON Schema 支持可空类型，工具调用前严格校验参数类型，非法 JSON 返回结构化错误供模型修正。
- 工具共用方案：`tool_registry.TOOL_NAMES` 包含全部 21 个工具，`CORE_TOOL_NAMES` 为核心 17 个；MCP 与助手调用同一个函数对象。权限分布：`read` 12 个、`exec_test` 6 个、`write_repo` 3 个。MCP 的 `server.TOOL_NAMES` 保留核心 17 个的兼容名称，实际注册数为 21。
- 实例与确认边界：ContextVar 传递当前应用配置，避免工具访问其他实例；模型自传 `confirmed=true` 返回 `CONFIRMATION_REQUIRED`，危险操作转页面人工确认。
- Key：环境变量 `QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）优先于本地文件；本地模型 Key 与 Apifox Token 统一 Fernet 加密，旧明文首次读取自动迁移。文件权限 0600、目录 0700；备份须保留完整 `instance/keys/`，使 `master.key` 与密文配对恢复；缺少主密钥返回中文恢复错误。配置展示只显掩码，无 Key 时页面显示“未配置模型，不可用”。
- 聊天记录：`instance/chat/<会话 uuid>.json`，每条消息含 role/content/tool_calls（脱敏后），文件 0600；不建表（schema 冻结）。
- 执行保留原始工具参数；展示、保存聊天记录与返回模型的结果继续脱敏。结果链接分别跳转草案、运行、缺陷和套件详情。

### Apifox 在线同步

- 服务：`qaw/core/apifox_service.py` 新增 `sync_from_apifox` 与配置存储 `save_apifox_config` / `get_apifox_config`（返回掩码 `前4...后4`，如 `apif...3456`）。`import_openapi_file` 的 Diff/落库体抽为 `_import_document`，文件导入与在线同步共用同一函数。
- **接口纠正（GET → POST）**：任务初稿写的是 GET，按“以 Apifox 官方 OpenAPI 文档为准”核查后纠正为 **`POST /v1/projects/{projectId}/export-openapi`**，请求头 `Authorization: Bearer <Token>` + `X-Apifox-Api-Version: 2024-03-28`，请求体 `{"scope": {"type": "ALL"}, "oasVersion": "3.0", "exportFormat": "JSON", "options": {"includeApifoxExtensionProperties": true, "addFoldersToTags": false}}`。依据：官方文档 `https://apifox-openapi.apifox.cn/`，基础地址 `https://api.apifox.com`；Apifox MCP Server、apifox-mcp-server、ApidogFetcher 三个独立实现均为同一 POST 路径；GET 无请求体，无法表达 scope/oasVersion/exportFormat。只做只读拉取，不做任何写回 Apifox 的操作。
- 配置存储：`instance/keys/apifox-{project_id}.json`，Token 加密后原子替换写入，文件 0600、目录 0700；旧明文自动迁移，Token 为空时复用已保存值；页面与 MCP 只返回掩码。
- 增量保证：逐项用既有 `_contract_modified` + `_latest_snapshot` 按 `(method, path)` 对比上一快照，只新增一个快照行与该快照下的接口行，旧快照/旧接口行全部保留；`removed` 仅出现在 Diff 摘要中，不删除旧行。`version_label` 未传时自动生成 `apifox-YYYYMMDD-HHMMSS`。
- 代理环境修复（联调发现）：沙箱 `NO_PROXY` 含 httpx 0.29 无法解析的 `[::1]` 写法时，默认 `httpx.Client()` 构造即抛 `InvalidURL`，同步直接 500。`_resolve_http_client` 改为 `trust_env=False`（与助手客户端同款处理），失败一律转为中文 `QawError`；新增测试 `test_http_client_ignores_broken_proxy_env` 锁定该行为。
- Web：`/endpoints` 页新增“Apifox 在线同步”区块（配置表单只显掩码 + “在线同步”按钮 + Diff 摘要 + 覆盖率缺口列表），路由 `POST /endpoints/apifox-config` 与 `POST /endpoints/apifox-sync`。
- CLI：`qaw apifox sync/config-save/config-show`（`qaw/interfaces/cli/apifox_cli.py`，自带 `_db`/`_emit`，避免 `main.py` 反向 import 循环）；MCP：`sync_apifox` 与 `get_apifox_config_status`（只返回掩码）。

### 总协调人接线（不在四条线内）

- `qaw/interfaces/web/app.py`：`include_router(suites/defects/knowledge/chat)`；`templates/base.html` 导航加 `/suites`、`/defects`、`/knowledge`、`/chat` 入口。
- `qaw/interfaces/cli/main.py`：文件末尾 `app.add_typer(suite_app, name="suite")` 与 `app.add_typer(apifox_app, name="apifox")`（必须放末尾：`suite_cli` 从本模块导入 `_db`/`_emit`/`_handle_errors`，顶层导入会循环导入）。
- `qaw/interfaces/mcp/server.py`：核心与套件 / Apifox 扩展注册均复用助手注册表的函数；测试覆盖全部 21 个工具及相同函数对象。

## 三、红线逐条验收

### 红线 1：门禁全绿 + 人工确认前，严禁写目标仓库正式目录

- 套件执行只经 `runner_service.enqueue_*` 入队，不直接写目标仓库、不跑子进程；危险 Recipe 步骤需 `confirmed=True`。
- 助手写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径（Phase 2A 红线不变）。
- 缺陷回归重跑只入队，不直接写目标仓库。
- 证据：套件测试中断言失败步骤后第二步未入队，超时取消后无遗留 queued 任务；最终全量 `pytest` 183 passed；页面验证见第四节。

### 红线 2：模板渲染用 repr()、禁裸拼

- 2B 不新增模板（`qaw/templates_code/` 未动），Phase 2A 的渲染约束不变。

### 红线 3：Web 助手 Tool Calling 约束

| 约束 | 实现与证据 |
| :--- | :--- |
| max_steps=8 硬上限 | `assistant/service.py` `MAX_STEPS = 8`（按工具调用次数计），超限返回中文说明；测试 Fake 客户端一直要求调工具，验证 8 步后停止 |
| 单请求超时 60s | `assistant/client.py` httpx 超时 60s；测试 MockTransport 抛 `ReadTimeout` → 中文超时错误 |
| 同工具同参数连错 2 次中断 | 执行循环计数，成功或换参即重置；测试断言中断且含中文原因（含工具名与底层错误信息） |
| 仅窄口工具，与 MCP 同源 | 注册表 21 个工具与 MCP 同一函数对象；无通用文件读写/bash 工具（`FORBIDDEN_TOOL_NAMES` 断言） |
| 本地凭证加密或通过环境变量读取 | 模型 Key 与 Apifox Token Fernet 加密，主密钥与密文 0600、目录 0700；覆盖旧明文迁移及主密钥丢失错误 |
| 过 `redact.py` 脱敏，配置 UI 只显掩码 | 原始参数用于执行，展示、落盘及返回模型的结果脱敏；无 Key 明确提示不可用 |

### 红线 4：Apifox 同步按快照版本增量 Diff，禁清空重插

- 复用 `_import_document`（与文件导入同一流程）；3 次同步后快照 3 行、接口行 8 行（旧行保留）；`removed` 只进 Diff 摘要；代码中无任何 DELETE/TRUNCATE。
- 证据：`test_phase2b_apifox_sync.py` 的二次同步无变化、改字段后 modified、删接口后 removed 测试。

## 四、测试与页面验证

### 单元 / 集成测试（原交付基线）

| 测试文件 | 数量 | 说明 |
| :--- | :--- | :--- |
| `tests/test_phase2b_suites.py` | 11 | CRUD、6 类校验反例、真实 Worker 按序执行、失败中断、Web/CLI/MCP |
| `tests/test_phase2b_defect_knowledge.py` | 9 | 两页面 200、过滤/搜索、回归重跑入队、Bug 草稿生成、知识 upsert、playbook Schema、9 类非法输入中文错 |
| `tests/test_phase2b_assistant.py` | 34 | 注册表一致性、max_steps=8、连错 2 次中断、无 Key、超时 60s、Key 0600 与掩码、聊天 JSON 脱敏、会话 uuid/路径穿越、`/chat` 全流程 |
| `tests/test_phase2b_apifox_sync.py` | 20 | Diff 三类、快照保留、401/404/超时/无效 JSON/无配置中文错、配置 0600 + 掩码 + Token 不落库/不进日志、Web/CLI/MCP、坏代理环境 |
| 既有测试 | 93 | Phase 1（60）+ Phase 2A（33，含合并前修复新增 6 个）回归全过 |

上表为 `81f79b8` 的 167 条基线记录。本次增加超时取消、参数与环境边界、助手实例及确认边界、凭证加密迁移、覆盖缺口与缺陷回归等验证，最终为 **183 passed**；最终命令与结果见第五节及推前评审包。

### 真实启动页面验证（2026-12-06，`qaw web` 端口 8803，数据目录 `/tmp/qaw-2b-ui/data`，目标项目为 `tests/fixtures/sample_repo` 的 `/tmp` 副本）

- 全部页面 200：`/`、`/suites`、`/defects`、`/knowledge`、`/chat`、`/endpoints`、`/cases`、`/drafts`、`/runs`。
- 套件端到端：挂载 sample_repo 副本并索引（1 个用例）→ `qaw suite create` 建“冒烟套件”→ Web `POST /suites/{id}/run` 303，run 通过（`passed`）。**插曲**：首轮 run 为 `error`——sample_repo 的 `python_bin: python3` 指向系统 `/usr/bin/python3`（无 pytest），属 Phase 1 既有行为（2.4 测试里同样靠改写 `python_bin` 规避）；把副本的 `python_bin` 指到工作台 `.venv/bin/python` 后重跑通过。仓库夹具本身未动。
- 缺陷端到端：向副本追加一个恒假断言用例并索引 → 运行失败（`failed`）→ `POST /defects/from-run` 303 生成缺陷（分类 `bug`，证据与回归清单齐全）→ 详情页 200 → 回归重跑 303 跳新 run。注：采集不到用例的 error run（如不存在的 nodeid）建草稿会 404，因无失败用例记录可归因，属预期行为。
- 知识库：`POST /knowledge`（`topic=business_rule`）303，列表页可见“订单幂等”条目；非法 topic（如 `orders`）返回中文 `VALIDATION_ERROR`。
- 助手：`/chat` 页明确显示“未配置模型，不可用”；`POST /chat` 会话落盘 `instance/chat/<uuid>.json`，含该提示；无真实 Key、未调真实模型。
- Apifox：无配置时同步 400 中文错“未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token”；保存假配置后页面只显掩码 `apif...3456` 与项目 ID；有假配置同步时曾返回 500（坏代理环境，见第二节修复），修复并重启后返回 400 中文网络错误（沙箱直连被 egress 代理拦截，属环境限制；MockTransport 测试已锁定真实 POST 契约与成功 Diff）。
- 服务器验证后已停止，端口确认关闭；测试数据只在 `/tmp`。

### 本地真实浏览器复验（2026-12-06）

在独立临时数据目录、sample_repo 副本及 `127.0.0.1:8804` 完成真实浏览器操作：Recipe + pytest 两步套件通过 → 注入订单状态断言失败 → 创建缺陷并确认原 nodeid → 恢复夹具并回归通过 → 编辑知识条目 → 检查助手全部 21 个工具与无模型配置提示。1200px 宽套件表格溢出已修复。6 张截图、实际 run_id、复现步骤见 [复查记录第 8 节](phase2b-review.md#8-真实浏览器验收与复现步骤)。

### 已知限制（本批不修）

1. **三分类名不副实**：`defect_service._infer_category` 只返回 `env_block` / `bug`，永远产生不了 `flaky` / `spec_gap`，而 `DefectCategory` 模型有 4 个值；`flaky` 判定缺失（未用 `flaky_score` 或重试历史）。建议后续补 flaky 判定规则。
2. **`.qa/` 文件同步待实现**：当前 Web / MCP 共用 SQLite `knowledge_entries`；README、DESIGN 与服务说明已按实际存储收口，2.5 仍为部分完成。
3. **`_ENV_BLOCK_KEYWORDS` 过宽**：含 `connect` / `connection` 子串，断言/错误文本里提到连接字样即判环境阻塞，易误分类；`timeout` 同理。
4. **`failure_kind` 是受限 Literal**：自由形式的异常名（如 `ConnectionError`）会被 Pydantic 拒绝。
5. **回归范围基于静态关联**：原失败 nodeid 已始终包含在清单中，关联项主要来自同文件或已索引用例；跨模块业务依赖需要人工补充。
6. **Apifox 同步依赖直连**：客户端 `trust_env=False` 不走环境代理；在必须走代理才能出网的环境需另配（当前实现无代理配置项）。
7. **外部成功链路待验收**：真实模型和 Apifox 的有效凭据尚未配置；当前证据为 Mock 成功契约、真实页面和配置缺失 / 网络错误路径。
8. **套件级历史未独立持久化**：步骤 run 已入库；保留 `?run_ids=` 刷新可继续显示，从列表重新打开详情则无上次步骤结果。

## 五、门禁结果

```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/pytest
183 passed, 1 warning
```

原交付基线为 167 条，本次复查后为 183 条。剩余 1 条 Warning 为 Phase 1 已有的 `fastapi/testclient.py` Starlette 弃用提示，新增 Warning 为 0。提交前再次执行门禁；完整输出见 [推前评审包](../changelog/review_packet_phase2b-review.md)。

## 六、未动契约

`qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py` 未改动。`qaw/interfaces/mcp/server.py` 改为薄注册层（工具行为、信封、错误结构未变，MCP 测试全过）。
