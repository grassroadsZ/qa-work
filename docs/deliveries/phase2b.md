# QAWorkbench Phase 2B 交付与验收报告

- 验收日期：2026-12-06
- 基线提交：`1eaf595e2faa8e5fa7d9b8f02dc5d730f80e9286`（`main`，PR #2 评审包移入 `docs/changelog/` 之后）
- 分支：`feat/phase-2b`
- 本批结论：**Phase 2 全部 DoD 已闭合（2.4 / 2.5 / 2.6 + Apifox 在线同步）**；Phase 2A 已在 PR #1 合并，本批只做 2B。
- 工作方式：2.4 / 2.5 / 2.6 / Apifox 四条线并行实现、目录所有权隔离，最后由总协调人统一接线（`web/app.py`、`base.html`、`cli/main.py`、`mcp/server.py`）并联调。

## 一、范围对照表（对照 DESIGN §10 Phase 2）

| 序号 | DESIGN 对应 | 交付物 | 状态 |
| :--- | :--- | :--- | :--- |
| 2.4 | 无代码编排套件 | `qaw/core/suite_service.py` + `/suites` 页面 + `/cases` 存为套件 + `qaw suite` CLI + MCP `list_suites` / `run_suite` | 已完成 |
| 2.5 | 缺陷归因、知识库与 Playbooks | `/defects`、`/knowledge` 页面 + `qaw/playbooks/` 3 张任务卡（`defect_service` / `knowledge_service` 为 Phase 1 已有，本批只补 Web 面与只读查询） | 已完成 |
| 2.6 | Web 内嵌 AI 助手 | `qaw/interfaces/assistant/`（与 MCP 共用工具注册表）+ `/chat` 页面 | 已完成 |
| 2.6 延伸 | Apifox 在线同步（§5.1 第 2 项） | `apifox_service.sync_from_apifox`（POST 导出接口）+ `/endpoints` 同步按钮 + `qaw apifox` CLI + MCP `sync_apifox` | 已完成 |

### DoD 检查表

| DoD | 证据 |
| :--- | :--- |
| 2.4：页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行 | `tests/test_phase2b_suites.py` 11 个测试：真实 Worker 驱动的按序通过（断言第一步 `finished_at <=` 第二步 `created_at`）、失败步骤中断且第二步未入队、`stop_on_fail=False` 继续；Web 列表/新建/详情 200 与执行跳转 |
| 2.4：套件 CRUD 与步骤校验 | 创建/更新时校验空步骤、未知 kind、不存在的 recipe（`NOT_FOUND`）、recipe 参数与环境白名单、非法环境（`ENV_FORBIDDEN`），均返回中文 `QawError` |
| 2.5：失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告 | `tests/test_phase2b_defect_knowledge.py` 9 个测试：`/defects/from-run` 生成草稿并 303 跳详情页，详情页含 `evidence_md` 预览与回归清单；报告导出复用既有 `/runs/{id}/report.md`（`export_run_report_md`） |
| 2.5：回归清单一键重跑 | 缺陷详情 `POST /defects/{id}/rerun` 仅调 `runner_service.enqueue_pytest_run` 入队，303 跳新 run；测试在 DB 核查新 run 为 `queued` 且 `target_ref` 含回归 nodeid |
| 2.5：`.qa/` 知识条目可页面编辑并被 MCP 读取 | `/knowledge` 列表/搜索/新建·编辑（`save_knowledge` 同主题同标题 upsert）；MCP `query_knowledge` / `save_knowledge` 为 Phase 1 已有，未动。**注意**：知识库实际存储是 SQLite `knowledge_entries` 表，全仓无 `.qa/` 文件读写代码（见第四节已知限制 2） |
| 2.5：Playbooks 精简任务卡 | `qaw/playbooks/` 3 张：`triage_failure`、`create_case_from_endpoint`、`sync_apifox_and_fill_gaps`，每张含 `## Input Schema` 与 `## Output Schema`；未做 3.2 的 `refactor_legacy_case` |
| 2.6：支持配置 OpenAI 兼容模型（Key 加密存本地），浏览器直接聊天调用与 MCP 完全一致的工具集 | `tests/test_phase2b_assistant.py` 34 个测试：注册表与 MCP 工具集一致（17 个核心工具、同一函数对象、无通用文件读写/bash 工具）；`/chat` 页面 200 与 Fake 客户端发帖全流程 |
| 2.6：执行循环上限与中断规则 | `MAX_STEPS = 8` 硬上限（按工具调用次数计）；同一工具+同一参数连续失败 2 次中断并返回中文原因；成功或换参即重置计数 |
| Apifox：配置项目 ID + 只读 Token，一键拉取最新 OpenAPI JSON | `tests/test_phase2b_apifox_sync.py` 20 个测试；MockTransport 断言锁定 POST 契约（见第二节） |
| Apifox：增量 Diff，禁清空重插 | 3 次同步后快照 3 行、接口行 8 行（旧行保留）；`added/modified/removed` 分类正确；代码中无任何 DELETE/TRUNCATE |
| Apifox：同步后覆盖率缺口联动展示 | `sync_from_apifox` 返回 `coverage_gaps`（`get_coverage_gaps`）；`/endpoints` 页同步后展示 Diff 摘要与缺口列表 |
| 三端薄调用层（Service First §1.2） | Web / CLI / MCP 共用同一服务层；新增的 CLI 子命令（`suite`、`apifox`）与 MCP 工具均为薄注册；对应测试见第四节 |
| 每次提交前 Ruff + pytest 门禁 | 见第六节：`ruff check .` 全绿，`pytest` 167 passed |

## 二、四条线实现说明

### 2.4 无代码编排套件

- 服务：`qaw/core/suite_service.py`。步骤格式 `{"kind": "recipe", "recipe_id", "params"}` / `{"kind": "pytest", "target", "name"}`，同时兼容 DESIGN §11.4 旧写法（入库前归一化）；`stop_on_fail` 默认 `True`。`SuiteOut` / `SuiteStepResult` / `SuiteRunResult` 定义在服务内（`models/` 冻结，不动它）。
- 顺序执行：`worker.py` 没有“同步执行指定 run_id”的入口，服务层默认只做“入队 + 轮询 `get_run` 直到终态再入队下一步”，由外部 Worker（Web 后台 Worker 或 `qaw worker`）真正执行；无 Worker 时轮询到超时（默认 120s/步）返回 error 而非挂死。另设可选 `drive` 回调供无后台 Worker 的进程同步推进队列——CLI `suite run` 默认用它在进程内驱动 `Worker.run_once`（`--no-drive` 可关），Web/MCP 不传，依赖后台 Worker。
- 套件运行结果不另建表持久化（schema 冻结）：Web 执行后重定向到详情页并以 `?run_ids=` 查询串带回各步 run_id。
- Web：`/suites` 列表/新建、`/suites/{id}` 详情/编辑/执行/删除；`/cases` 勾选后“存为套件”（`_case_cards.html` 勾选栏按钮，`formaction="/suites/new"`）。
- CLI：`qaw suite list/create/run/show/delete`（`qaw/interfaces/cli/suite_cli.py`，`suite_app`）；MCP：`list_suites` / `run_suite`（`qaw/interfaces/mcp/suite_tools.py`，`register_suite_tools(mcp)`）。

### 2.5 缺陷归因与知识库收尾

- 服务层复用 Phase 1：`defect_service`（`_infer_category`、`create_defect_from_run`、`export_run_report_md`）、`knowledge_service`（`query_knowledge` / `save_knowledge`）。本批仅在 `defect_service.py` 追加两个纯读函数 `list_defects`（按 category/status 过滤，非法值报中文错）与 `get_defect`（不存在报 `缺陷不存在`），已有函数一行未动——此前服务层没有缺陷列表/详情查询，路由按 Service First 不能写 SQL。
- Web：`GET /defects?category=&status=`（分类与状态双过滤）、`POST /defects/from-run`（需 `run_id` + `nodeid`，303 跳详情页）、`GET /defects/{id}`（证据预览、根因、回归清单）、`POST /defects/{id}/rerun`（回归重跑入队，303 跳新 run）；`GET /knowledge?q=&topic=&edit_id=`、`POST /knowledge`（新建/编辑，标签逗号分隔）。
- Playbooks：`qaw/playbooks/triage_failure.md`、`create_case_from_endpoint.md`、`sync_apifox_and_fill_gaps.md`。

### 2.6 Web 内嵌 AI 助手

- 包：`qaw/interfaces/assistant/`——`tool_registry.py`（17 个工具函数实现与定义，JSON Schema 由签名经 `inspect` + `get_type_hints` 派生）、`client.py`（OpenAI 兼容，httpx，单请求超时 60s，`trust_env=False`）、`service.py`（执行循环 + 结果链接提取）、`key_store.py`、`store.py`（聊天记录落盘 `instance/chat/` JSON）、`__init__.py`。
- 工具共用方案：定义集中到 `tool_registry.py`，`qaw/interfaces/mcp/server.py` 改为薄注册层（只做 `mcp.tool()` 挂接，不复制工具行为）；测试断言 `REGISTRY[name].func is server._<name>`，证明是同一函数对象。权限级别：`read`（10 个）、`exec_test`（4 个）、`write_repo`（3 个）。**任务背景说 16 个工具，代码实际是 17 个**（`TOOL_NAMES` 与既有 MCP 测试均断言 17），本次按 17 个原样保留。
- MCP 工具总数：核心 17 个 + 套件 2 个 + Apifox 2 个 = **21 个**。`TOOL_NAMES` 仍为 17 个核心工具（与助手注册表保持一致）；扩展工具另行注册，工具名见 `SUITE_TOOL_NAMES` / `APIFOX_TOOL_NAMES`。`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set` 已同步更新该口径。
- Key：优先级环境变量 `QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）> `instance/keys/model.key` 文件；文件 0600、目录 0700；绝不存库、不进日志；展示只用掩码（前 3 位 + `****` + 后 4 位）；无 Key 时 `/chat` 与对话均明确显示“未配置模型，不可用”。
- 聊天记录：`instance/chat/<会话 uuid>.json`，每条消息含 role/content/tool_calls（脱敏后），文件 0600；不建表（schema 冻结）。
- 结果链接：`find_result_links` 从工具结果中提取 `draft_id` / `run_id`，模板渲染为 `/drafts/<id>`、`/runs/<id>` 跳转按钮。

### Apifox 在线同步

- 服务：`qaw/core/apifox_service.py` 新增 `sync_from_apifox` 与配置存储 `save_apifox_config` / `get_apifox_config`（返回掩码 `前4...后4`，如 `apif...3456`）。`import_openapi_file` 的 Diff/落库体抽为 `_import_document`，文件导入与在线同步共用同一函数。
- **接口纠正（GET → POST）**：任务初稿写的是 GET，按“以 Apifox 官方 OpenAPI 文档为准”核查后纠正为 **`POST /v1/projects/{projectId}/export-openapi`**，请求头 `Authorization: Bearer <Token>` + `X-Apifox-Api-Version: 2024-03-28`，请求体 `{"scope": {"type": "ALL"}, "oasVersion": "3.0", "exportFormat": "JSON", "options": {"includeApifoxExtensionProperties": true, "addFoldersToTags": false}}`。依据：官方文档 `https://apifox-openapi.apifox.cn/`，基础地址 `https://api.apifox.com`；Apifox MCP Server、apifox-mcp-server、ApidogFetcher 三个独立实现均为同一 POST 路径；GET 无请求体，无法表达 scope/oasVersion/exportFormat。只做只读拉取，不做任何写回 Apifox 的操作。
- 配置存储：`instance/keys/apifox-{project_id}.json`，`os.open(..., 0o600)` 创建 + `chmod 0600`，目录 0700；Token 不进库、不进日志（日志只记项目 ID/快照 ID/数量）、不进错误详情；Token 为空时复用已保存值。
- 增量保证：逐项用既有 `_contract_modified` + `_latest_snapshot` 按 `(method, path)` 对比上一快照，只新增一个快照行与该快照下的接口行，旧快照/旧接口行全部保留；`removed` 仅出现在 Diff 摘要中，不删除旧行。`version_label` 未传时自动生成 `apifox-YYYYMMDD-HHMMSS`。
- 代理环境修复（联调发现）：沙箱 `NO_PROXY` 含 httpx 0.29 无法解析的 `[::1]` 写法时，默认 `httpx.Client()` 构造即抛 `InvalidURL`，同步直接 500。`_resolve_http_client` 改为 `trust_env=False`（与助手客户端同款处理），失败一律转为中文 `QawError`；新增测试 `test_http_client_ignores_broken_proxy_env` 锁定该行为。
- Web：`/endpoints` 页新增“Apifox 在线同步”区块（配置表单只显掩码 + “在线同步”按钮 + Diff 摘要 + 覆盖率缺口列表），路由 `POST /endpoints/apifox-config` 与 `POST /endpoints/apifox-sync`。
- CLI：`qaw apifox sync/config-save/config-show`（`qaw/interfaces/cli/apifox_cli.py`，自带 `_db`/`_emit`，避免 `main.py` 反向 import 循环）；MCP：`sync_apifox` 与 `get_apifox_config_status`（只返回掩码）。

### 总协调人接线（不在四条线内）

- `qaw/interfaces/web/app.py`：`include_router(suites/defects/knowledge/chat)`；`templates/base.html` 导航加 `/suites`、`/defects`、`/knowledge`、`/chat` 入口。
- `qaw/interfaces/cli/main.py`：文件末尾 `app.add_typer(suite_app, name="suite")` 与 `app.add_typer(apifox_app, name="apifox")`（必须放末尾：`suite_cli` 从本模块导入 `_db`/`_emit`/`_handle_errors`，顶层导入会循环导入）。
- `qaw/interfaces/mcp/server.py`：调用 `register_suite_tools(mcp)` 与 `register_apifox_tools(mcp)`；`TOOL_NAMES` 保持 17 个核心工具（见 2.6 说明）。
- 接线后修复 1 个测试：`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set`（注册表覆盖 17 个核心工具，扩展 4 个工具另行注册）；另去掉 `main.py` 接线处多余的 `# noqa: E402`（`E402` 未启用，ruff RUF100）。

## 三、红线逐条验收

### 红线 1：门禁全绿 + 人工确认前，严禁写目标仓库正式目录

- 套件执行只经 `runner_service.enqueue_*` 入队，不直接写目标仓库、不跑子进程；危险 Recipe 步骤需 `confirmed=True`。
- 助手写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径（Phase 2A 红线不变）。
- 缺陷回归重跑只入队，不直接写目标仓库。
- 证据：套件测试中断言失败步骤后第二步未入队；全量 `pytest` 167 passed；页面验证见第四节。

### 红线 2：模板渲染用 repr()、禁裸拼

- 2B 不新增模板（`qaw/templates_code/` 未动），Phase 2A 的渲染约束不变。

### 红线 3：Web 助手 Tool Calling 约束

| 约束 | 实现与证据 |
| :--- | :--- |
| max_steps=8 硬上限 | `assistant/service.py` `MAX_STEPS = 8`（按工具调用次数计），超限返回中文说明；测试 Fake 客户端一直要求调工具，验证 8 步后停止 |
| 单请求超时 60s | `assistant/client.py` httpx 超时 60s；测试 MockTransport 抛 `ReadTimeout` → 中文超时错误 |
| 同工具同参数连错 2 次中断 | 执行循环计数，成功或换参即重置；测试断言中断且含中文原因（含工具名与底层错误信息） |
| 仅窄口工具，与 MCP 同源 | 注册表 17 个工具与 MCP 同一函数对象；无通用文件读写/bash 工具（`FORBIDDEN_TOOL_NAMES` 断言） |
| Key 只存 `instance/keys/`（0600）或环境变量 | `key_store.py`；测试断言 Key 文件 0600、目录 0700 |
| 过 `redact.py` 脱敏，配置 UI 只显掩码 | 所有工具入参/出参、落盘消息经 `redact_dict`；`/chat` Key 配置保存后只显示掩码；无 Key 明确提示不可用 |

### 红线 4：Apifox 同步按快照版本增量 Diff，禁清空重插

- 复用 `_import_document`（与文件导入同一流程）；3 次同步后快照 3 行、接口行 8 行（旧行保留）；`removed` 只进 Diff 摘要；代码中无任何 DELETE/TRUNCATE。
- 证据：`test_phase2b_apifox_sync.py` 的二次同步无变化、改字段后 modified、删接口后 removed 测试。

## 四、测试与页面验证

### 单元 / 集成测试

| 测试文件 | 数量 | 说明 |
| :--- | :--- | :--- |
| `tests/test_phase2b_suites.py` | 11 | CRUD、6 类校验反例、真实 Worker 按序执行、失败中断、Web/CLI/MCP |
| `tests/test_phase2b_defect_knowledge.py` | 9 | 两页面 200、过滤/搜索、回归重跑入队、Bug 草稿生成、知识 upsert、playbook Schema、9 类非法输入中文错 |
| `tests/test_phase2b_assistant.py` | 34 | 注册表一致性、max_steps=8、连错 2 次中断、无 Key、超时 60s、Key 0600 与掩码、聊天 JSON 脱敏、会话 uuid/路径穿越、`/chat` 全流程 |
| `tests/test_phase2b_apifox_sync.py` | 20 | Diff 三类、快照保留、401/404/超时/无效 JSON/无配置中文错、配置 0600 + 掩码 + Token 不落库/不进日志、Web/CLI/MCP、坏代理环境 |
| 既有测试 | 93 | Phase 1（60）+ Phase 2A（33，含合并前修复新增 6 个）回归全过 |

### 真实启动页面验证（2026-12-06，`qaw web` 端口 8803，数据目录 `/tmp/qaw-2b-ui/data`，目标项目为 `tests/fixtures/sample_repo` 的 `/tmp` 副本）

- 全部页面 200：`/`、`/suites`、`/defects`、`/knowledge`、`/chat`、`/endpoints`、`/cases`、`/drafts`、`/runs`。
- 套件端到端：挂载 sample_repo 副本并索引（1 个用例）→ `qaw suite create` 建“冒烟套件”→ Web `POST /suites/{id}/run` 303，run 通过（`passed`）。**插曲**：首轮 run 为 `error`——sample_repo 的 `python_bin: python3` 指向系统 `/usr/bin/python3`（无 pytest），属 Phase 1 既有行为（2.4 测试里同样靠改写 `python_bin` 规避）；把副本的 `python_bin` 指到工作台 `.venv/bin/python` 后重跑通过。仓库夹具本身未动。
- 缺陷端到端：向副本追加一个恒假断言用例并索引 → 运行失败（`failed`）→ `POST /defects/from-run` 303 生成缺陷（分类 `bug`，证据与回归清单齐全）→ 详情页 200 → 回归重跑 303 跳新 run。注：采集不到用例的 error run（如不存在的 nodeid）建草稿会 404，因无失败用例记录可归因，属预期行为。
- 知识库：`POST /knowledge`（`topic=business_rule`）303，列表页可见“订单幂等”条目；非法 topic（如 `orders`）返回中文 `VALIDATION_ERROR`。
- 助手：`/chat` 页明确显示“未配置模型，不可用”；`POST /chat` 会话落盘 `instance/chat/<uuid>.json`，含该提示；无真实 Key、未调真实模型。
- Apifox：无配置时同步 400 中文错“未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token”；保存假配置后页面只显掩码 `apif...3456` 与项目 ID；有假配置同步时曾返回 500（坏代理环境，见第二节修复），修复并重启后返回 400 中文网络错误（沙箱直连被 egress 代理拦截，属环境限制；MockTransport 测试已锁定真实 POST 契约与成功 Diff）。
- 服务器验证后已停止，端口确认关闭；测试数据只在 `/tmp`。

### 已知限制（本批不修）

1. **三分类名不副实**：`defect_service._infer_category` 只返回 `env_block` / `bug`，永远产生不了 `flaky` / `spec_gap`，而 `DefectCategory` 模型有 4 个值；`flaky` 判定缺失（未用 `flaky_score` 或重试历史）。建议后续补 flaky 判定规则。
2. **知识库并非 `.qa/` 文件**：`knowledge_service`（及 MCP docstring）自称“.qa/ 知识库”，实际是 SQLite `knowledge_entries` 表读写，全仓无 `.qa/` 文件读写代码。Web 层按服务实现走了 DB，未另造文件层；是否补 `.qa/` 文件同步待用户定。
3. **`_ENV_BLOCK_KEYWORDS` 过宽**：含 `connect` / `connection` 子串，断言/错误文本里提到连接字样即判环境阻塞，易误分类；`timeout` 同理。
4. **`failure_kind` 是受限 Literal**：自由形式的异常名（如 `ConnectionError`）会被 Pydantic 拒绝。
5. **`_default_regression_list` 边缘情况**：无 `::` 的 nodeid 回退查询会得到空串比对。
6. **Apifox 同步依赖直连**：客户端 `trust_env=False` 不走环境代理；在必须走代理才能出网的环境需另配（当前实现无代理配置项）。
7. **助手工具集不含套件/Apifox 扩展工具**：`/chat` 助手可调 17 个核心工具，`list_suites` / `run_suite` / `sync_apifox` / `get_apifox_config_status` 只注册在 MCP Server 上，未进助手注册表；如需助手也能编排套件/同步 Apifox，需把扩展工具纳入 `tool_registry`。
8. **套件运行结果不持久化**：依赖 `?run_ids=` 查询串回显，刷新详情页后步骤结果不再展示（schema 冻结，未建表）。
9. 本次验证为 HTTP 级真实启动验证，非真实浏览器视觉测试（云端浏览器无法访问本机 `127.0.0.1`）；如需视觉检查，请在本地 Mac 从 `feat/phase-2b` 分支跑 `qaw web`。

## 五、门禁结果

```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/python -m pytest -q
167 passed, 1 warning in 27.91s
```

基线 93 + 新增 74（套件 11、缺陷/知识库 9、助手 34、Apifox 20）。剩余 1 条 Warning 为 Phase 1 已有的 fastapi/testclient Starlette 弃用提示。

## 六、未动契约

`qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py` 未改动。`qaw/interfaces/mcp/server.py` 改为薄注册层（工具行为、信封、错误结构未变，MCP 测试全过）。
