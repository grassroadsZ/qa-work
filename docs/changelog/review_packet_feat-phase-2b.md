# Review Packet: feat/phase-2b

- 对比范围: `main..HEAD`
- 分支: `feat/phase-2b`
- HEAD: `22ea95eeec006799da9ede11a720117d304a248f`
- 生成时间: 2026-12-06T11:29:42Z
- 说明: 本文件由 `scripts/review_packet.sh` 的同格式逻辑生成，数据取自 PR #3（本地工作副本无 .git，Git Log 未含逐提交 --stat，Diff 与门禁结果与脚本输出一致）。

## 1. Git Log

```
22ea95e feat(Phase 2B): 套件编排、缺陷归因、Web AI 助手与 Apifox 在线同步 (2026-12-06)
```

## 2. Ruff & Pytest

```
$ .venv/bin/ruff check .
All checks passed!
ruff exit: 0
$ .venv/bin/pytest -q
........................................................................ [ 43%]
........................................................................ [ 86%]
.......................                                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/hatch/workspace/qa-work/repo/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
167 passed, 1 warning in 26.44s
pytest exit: 0
```

## 3. Diff Stat

```
 README.md | 2 +-
 docs/deliveries/phase2b.md | 155 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/core/apifox_service.py | 440 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++---------
 qaw/core/defect_service.py | 50 +++++++++++++++++++++++++++++++++++++++++++++++++-
 qaw/core/suite_service.py | 489 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/__init__.py | 78 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/client.py | 139 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/key_store.py | 102 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/service.py | 329 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/store.py | 139 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/tool_registry.py | 533 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/cli/apifox_cli.py | 208 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/cli/main.py | 9 +++++++++
 qaw/interfaces/cli/suite_cli.py | 182 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/apifox_tools.py | 111 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/server.py | 395 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++------------------------------------------------------------
 qaw/interfaces/mcp/suite_tools.py | 99 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/app.py | 17 ++++++++++++++++-
 qaw/interfaces/web/routes/cases.py | 1 +
 qaw/interfaces/web/routes/chat.py | 117 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/defects.py | 143 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/endpoints.py | 98 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++-
 qaw/interfaces/web/routes/knowledge.py | 111 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/suites.py | 173 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/base.html | 4 ++++
 qaw/interfaces/web/templates/cases.html | 2 +-
 qaw/interfaces/web/templates/chat.html | 122 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/defect_detail.html | 68 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/defects.html | 78 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/endpoints.html | 58 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/knowledge.html | 99 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/partials/_case_cards.html | 7 +++++++
 qaw/interfaces/web/templates/suite_detail.html | 96 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/suites.html | 74 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/playbooks/create_case_from_endpoint.md | 54 ++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/playbooks/sync_apifox_and_fill_gaps.md | 53 +++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/playbooks/triage_failure.md | 54 ++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/fixtures/apifox_export.json | 1 +
 tests/test_phase2b_apifox_sync.py | 601 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_phase2b_assistant.py | 609 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_phase2b_defect_knowledge.py | 405 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_phase2b_suites.py | 498 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 42 files changed, 6674 insertions(+), 329 deletions(-)
```

## 4. Core Diff (排除测试夹具与锁文件)

```diff
diff --git a/README.md b/README.md
index 812a8ed..3712a1d 100644
--- a/README.md
+++ b/README.md
@@ -52,7 +52,7 @@ export QAW_DATA_DIR=instance
 .venv/bin/qaw-mcp
 ```
 
-当前边界：Phase 2A 已交付——Spec-First 草案状态机、Jinja2 模板渲染、4 道机械门禁、Diff 人工确认落盘、`/drafts` 页面、`qaw draft` CLI、MCP 草案工具与 `builtin_scaffold` 新项目脚手架（见 `docs/deliveries/phase2a-draft-pipeline.md`）。Phase 2B 的 Web AI 助手、Apifox 在线同步与失败归因导出尚未实现。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
+当前边界：Phase 2 已全部交付——Phase 2A（草案流水线与脚手架，见 `docs/deliveries/phase2a-draft-pipeline.md`）与 Phase 2B（无代码编排套件 `/suites`、缺陷归因 `/defects`、知识库 `/knowledge`、Web AI 助手 `/chat`、Apifox 在线同步，见 `docs/deliveries/phase2b.md`）。MCP 工具共 21 个（17 个核心工具 + 套件 2 个 + Apifox 2 个）。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
 
 ## 多人并行开发说明
 
diff --git a/docs/deliveries/phase2b.md b/docs/deliveries/phase2b.md
new file mode 100644
index 0000000..9890aeb
--- /dev/null
+++ b/docs/deliveries/phase2b.md
@@ -0,0 +1,155 @@
+# QAWorkbench Phase 2B 交付与验收报告
+
+- 验收日期：2026-12-06
+- 基线提交：`1eaf595e2faa8e5fa7d9b8f02dc5d730f80e9286`（`main`，PR #2 评审包移入 `docs/changelog/` 之后）
+- 分支：`feat/phase-2b`
+- 本批结论：**Phase 2 全部 DoD 已闭合（2.4 / 2.5 / 2.6 + Apifox 在线同步）**；Phase 2A 已在 PR #1 合并，本批只做 2B。
+- 工作方式：2.4 / 2.5 / 2.6 / Apifox 四条线并行实现、目录所有权隔离，最后由总协调人统一接线（`web/app.py`、`base.html`、`cli/main.py`、`mcp/server.py`）并联调。
+
+## 一、范围对照表（对照 DESIGN §10 Phase 2）
+
+| 序号 | DESIGN 对应 | 交付物 | 状态 |
+| :--- | :--- | :--- | :--- |
+| 2.4 | 无代码编排套件 | `qaw/core/suite_service.py` + `/suites` 页面 + `/cases` 存为套件 + `qaw suite` CLI + MCP `list_suites` / `run_suite` | 已完成 |
+| 2.5 | 缺陷归因、知识库与 Playbooks | `/defects`、`/knowledge` 页面 + `qaw/playbooks/` 3 张任务卡（`defect_service` / `knowledge_service` 为 Phase 1 已有，本批只补 Web 面与只读查询） | 已完成 |
+| 2.6 | Web 内嵌 AI 助手 | `qaw/interfaces/assistant/`（与 MCP 共用工具注册表）+ `/chat` 页面 | 已完成 |
+| 2.6 延伸 | Apifox 在线同步（§5.1 第 2 项） | `apifox_service.sync_from_apifox`（POST 导出接口）+ `/endpoints` 同步按钮 + `qaw apifox` CLI + MCP `sync_apifox` | 已完成 |
+
+### DoD 检查表
+
+| DoD | 证据 |
+| :--- | :--- |
+| 2.4：页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行 | `tests/test_phase2b_suites.py` 11 个测试：真实 Worker 驱动的按序通过（断言第一步 `finished_at <=` 第二步 `created_at`）、失败步骤中断且第二步未入队、`stop_on_fail=False` 继续；Web 列表/新建/详情 200 与执行跳转 |
+| 2.4：套件 CRUD 与步骤校验 | 创建/更新时校验空步骤、未知 kind、不存在的 recipe（`NOT_FOUND`）、recipe 参数与环境白名单、非法环境（`ENV_FORBIDDEN`），均返回中文 `QawError` |
+| 2.5：失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告 | `tests/test_phase2b_defect_knowledge.py` 9 个测试：`/defects/from-run` 生成草稿并 303 跳详情页，详情页含 `evidence_md` 预览与回归清单；报告导出复用既有 `/runs/{id}/report.md`（`export_run_report_md`） |
+| 2.5：回归清单一键重跑 | 缺陷详情 `POST /defects/{id}/rerun` 仅调 `runner_service.enqueue_pytest_run` 入队，303 跳新 run；测试在 DB 核查新 run 为 `queued` 且 `target_ref` 含回归 nodeid |
+| 2.5：`.qa/` 知识条目可页面编辑并被 MCP 读取 | `/knowledge` 列表/搜索/新建·编辑（`save_knowledge` 同主题同标题 upsert）；MCP `query_knowledge` / `save_knowledge` 为 Phase 1 已有，未动。**注意**：知识库实际存储是 SQLite `knowledge_entries` 表，全仓无 `.qa/` 文件读写代码（见第四节已知限制 2） |
+| 2.5：Playbooks 精简任务卡 | `qaw/playbooks/` 3 张：`triage_failure`、`create_case_from_endpoint`、`sync_apifox_and_fill_gaps`，每张含 `## Input Schema` 与 `## Output Schema`；未做 3.2 的 `refactor_legacy_case` |
+| 2.6：支持配置 OpenAI 兼容模型（Key 加密存本地），浏览器直接聊天调用与 MCP 完全一致的工具集 | `tests/test_phase2b_assistant.py` 34 个测试：注册表与 MCP 工具集一致（17 个核心工具、同一函数对象、无通用文件读写/bash 工具）；`/chat` 页面 200 与 Fake 客户端发帖全流程 |
+| 2.6：执行循环上限与中断规则 | `MAX_STEPS = 8` 硬上限（按工具调用次数计）；同一工具+同一参数连续失败 2 次中断并返回中文原因；成功或换参即重置计数 |
+| Apifox：配置项目 ID + 只读 Token，一键拉取最新 OpenAPI JSON | `tests/test_phase2b_apifox_sync.py` 20 个测试；MockTransport 断言锁定 POST 契约（见第二节） |
+| Apifox：增量 Diff，禁清空重插 | 3 次同步后快照 3 行、接口行 8 行（旧行保留）；`added/modified/removed` 分类正确；代码中无任何 DELETE/TRUNCATE |
+| Apifox：同步后覆盖率缺口联动展示 | `sync_from_apifox` 返回 `coverage_gaps`（`get_coverage_gaps`）；`/endpoints` 页同步后展示 Diff 摘要与缺口列表 |
+| 三端薄调用层（Service First §1.2） | Web / CLI / MCP 共用同一服务层；新增的 CLI 子命令（`suite`、`apifox`）与 MCP 工具均为薄注册；对应测试见第四节 |
+| 每次提交前 Ruff + pytest 门禁 | 见第六节：`ruff check .` 全绿，`pytest` 167 passed |
+
+## 二、四条线实现说明
+
+### 2.4 无代码编排套件
+
+- 服务：`qaw/core/suite_service.py`。步骤格式 `{"kind": "recipe", "recipe_id", "params"}` / `{"kind": "pytest", "target", "name"}`，同时兼容 DESIGN §11.4 旧写法（入库前归一化）；`stop_on_fail` 默认 `True`。`SuiteOut` / `SuiteStepResult` / `SuiteRunResult` 定义在服务内（`models/` 冻结，不动它）。
+- 顺序执行：`worker.py` 没有“同步执行指定 run_id”的入口，服务层默认只做“入队 + 轮询 `get_run` 直到终态再入队下一步”，由外部 Worker（Web 后台 Worker 或 `qaw worker`）真正执行；无 Worker 时轮询到超时（默认 120s/步）返回 error 而非挂死。另设可选 `drive` 回调供无后台 Worker 的进程同步推进队列——CLI `suite run` 默认用它在进程内驱动 `Worker.run_once`（`--no-drive` 可关），Web/MCP 不传，依赖后台 Worker。
+- 套件运行结果不另建表持久化（schema 冻结）：Web 执行后重定向到详情页并以 `?run_ids=` 查询串带回各步 run_id。
+- Web：`/suites` 列表/新建、`/suites/{id}` 详情/编辑/执行/删除；`/cases` 勾选后“存为套件”（`_case_cards.html` 勾选栏按钮，`formaction="/suites/new"`）。
+- CLI：`qaw suite list/create/run/show/delete`（`qaw/interfaces/cli/suite_cli.py`，`suite_app`）；MCP：`list_suites` / `run_suite`（`qaw/interfaces/mcp/suite_tools.py`，`register_suite_tools(mcp)`）。
+
+### 2.5 缺陷归因与知识库收尾
+
+- 服务层复用 Phase 1：`defect_service`（`_infer_category`、`create_defect_from_run`、`export_run_report_md`）、`knowledge_service`（`query_knowledge` / `save_knowledge`）。本批仅在 `defect_service.py` 追加两个纯读函数 `list_defects`（按 category/status 过滤，非法值报中文错）与 `get_defect`（不存在报 `缺陷不存在`），已有函数一行未动——此前服务层没有缺陷列表/详情查询，路由按 Service First 不能写 SQL。
+- Web：`GET /defects?category=&status=`（分类与状态双过滤）、`POST /defects/from-run`（需 `run_id` + `nodeid`，303 跳详情页）、`GET /defects/{id}`（证据预览、根因、回归清单）、`POST /defects/{id}/rerun`（回归重跑入队，303 跳新 run）；`GET /knowledge?q=&topic=&edit_id=`、`POST /knowledge`（新建/编辑，标签逗号分隔）。
+- Playbooks：`qaw/playbooks/triage_failure.md`、`create_case_from_endpoint.md`、`sync_apifox_and_fill_gaps.md`。
+
+### 2.6 Web 内嵌 AI 助手
+
+- 包：`qaw/interfaces/assistant/`——`tool_registry.py`（17 个工具函数实现与定义，JSON Schema 由签名经 `inspect` + `get_type_hints` 派生）、`client.py`（OpenAI 兼容，httpx，单请求超时 60s，`trust_env=False`）、`service.py`（执行循环 + 结果链接提取）、`key_store.py`、`store.py`（聊天记录落盘 `instance/chat/` JSON）、`__init__.py`。
+- 工具共用方案：定义集中到 `tool_registry.py`，`qaw/interfaces/mcp/server.py` 改为薄注册层（只做 `mcp.tool()` 挂接，不复制工具行为）；测试断言 `REGISTRY[name].func is server._<name>`，证明是同一函数对象。权限级别：`read`（10 个）、`exec_test`（4 个）、`write_repo`（3 个）。**任务背景说 16 个工具，代码实际是 17 个**（`TOOL_NAMES` 与既有 MCP 测试均断言 17），本次按 17 个原样保留。
+- MCP 工具总数：核心 17 个 + 套件 2 个 + Apifox 2 个 = **21 个**。`TOOL_NAMES` 仍为 17 个核心工具（与助手注册表保持一致）；扩展工具另行注册，工具名见 `SUITE_TOOL_NAMES` / `APIFOX_TOOL_NAMES`。`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set` 已同步更新该口径。
+- Key：优先级环境变量 `QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）> `instance/keys/model.key` 文件；文件 0600、目录 0700；绝不存库、不进日志；展示只用掩码（前 3 位 + `****` + 后 4 位）；无 Key 时 `/chat` 与对话均明确显示“未配置模型，不可用”。
+- 聊天记录：`instance/chat/<会话 uuid>.json`，每条消息含 role/content/tool_calls（脱敏后），文件 0600；不建表（schema 冻结）。
+- 结果链接：`find_result_links` 从工具结果中提取 `draft_id` / `run_id`，模板渲染为 `/drafts/<id>`、`/runs/<id>` 跳转按钮。
+
+### Apifox 在线同步
+
+- 服务：`qaw/core/apifox_service.py` 新增 `sync_from_apifox` 与配置存储 `save_apifox_config` / `get_apifox_config`（返回掩码 `前4...后4`，如 `apif...3456`）。`import_openapi_file` 的 Diff/落库体抽为 `_import_document`，文件导入与在线同步共用同一函数。
+- **接口纠正（GET → POST）**：任务初稿写的是 GET，按“以 Apifox 官方 OpenAPI 文档为准”核查后纠正为 **`POST /v1/projects/{projectId}/export-openapi`**，请求头 `Authorization: Bearer <Token>` + `X-Apifox-Api-Version: 2024-03-28`，请求体 `{"scope": {"type": "ALL"}, "oasVersion": "3.0", "exportFormat": "JSON", "options": {"includeApifoxExtensionProperties": true, "addFoldersToTags": false}}`。依据：官方文档 `https://apifox-openapi.apifox.cn/`，基础地址 `https://api.apifox.com`；Apifox MCP Server、apifox-mcp-server、ApidogFetcher 三个独立实现均为同一 POST 路径；GET 无请求体，无法表达 scope/oasVersion/exportFormat。只做只读拉取，不做任何写回 Apifox 的操作。
+- 配置存储：`instance/keys/apifox-{project_id}.json`，`os.open(..., 0o600)` 创建 + `chmod 0600`，目录 0700；Token 不进库、不进日志（日志只记项目 ID/快照 ID/数量）、不进错误详情；Token 为空时复用已保存值。
+- 增量保证：逐项用既有 `_contract_modified` + `_latest_snapshot` 按 `(method, path)` 对比上一快照，只新增一个快照行与该快照下的接口行，旧快照/旧接口行全部保留；`removed` 仅出现在 Diff 摘要中，不删除旧行。`version_label` 未传时自动生成 `apifox-YYYYMMDD-HHMMSS`。
+- 代理环境修复（联调发现）：沙箱 `NO_PROXY` 含 httpx 0.29 无法解析的 `[::1]` 写法时，默认 `httpx.Client()` 构造即抛 `InvalidURL`，同步直接 500。`_resolve_http_client` 改为 `trust_env=False`（与助手客户端同款处理），失败一律转为中文 `QawError`；新增测试 `test_http_client_ignores_broken_proxy_env` 锁定该行为。
+- Web：`/endpoints` 页新增“Apifox 在线同步”区块（配置表单只显掩码 + “在线同步”按钮 + Diff 摘要 + 覆盖率缺口列表），路由 `POST /endpoints/apifox-config` 与 `POST /endpoints/apifox-sync`。
+- CLI：`qaw apifox sync/config-save/config-show`（`qaw/interfaces/cli/apifox_cli.py`，自带 `_db`/`_emit`，避免 `main.py` 反向 import 循环）；MCP：`sync_apifox` 与 `get_apifox_config_status`（只返回掩码）。
+
+### 总协调人接线（不在四条线内）
+
+- `qaw/interfaces/web/app.py`：`include_router(suites/defects/knowledge/chat)`；`templates/base.html` 导航加 `/suites`、`/defects`、`/knowledge`、`/chat` 入口。
+- `qaw/interfaces/cli/main.py`：文件末尾 `app.add_typer(suite_app, name="suite")` 与 `app.add_typer(apifox_app, name="apifox")`（必须放末尾：`suite_cli` 从本模块导入 `_db`/`_emit`/`_handle_errors`，顶层导入会循环导入）。
+- `qaw/interfaces/mcp/server.py`：调用 `register_suite_tools(mcp)` 与 `register_apifox_tools(mcp)`；`TOOL_NAMES` 保持 17 个核心工具（见 2.6 说明）。
+- 接线后修复 1 个测试：`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set`（注册表覆盖 17 个核心工具，扩展 4 个工具另行注册）；另去掉 `main.py` 接线处多余的 `# noqa: E402`（`E402` 未启用，ruff RUF100）。
+
+## 三、红线逐条验收
+
+### 红线 1：门禁全绿 + 人工确认前，严禁写目标仓库正式目录
+
+- 套件执行只经 `runner_service.enqueue_*` 入队，不直接写目标仓库、不跑子进程；危险 Recipe 步骤需 `confirmed=True`。
+- 助手写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径（Phase 2A 红线不变）。
+- 缺陷回归重跑只入队，不直接写目标仓库。
+- 证据：套件测试中断言失败步骤后第二步未入队；全量 `pytest` 167 passed；页面验证见第四节。
+
+### 红线 2：模板渲染用 repr()、禁裸拼
+
+- 2B 不新增模板（`qaw/templates_code/` 未动），Phase 2A 的渲染约束不变。
+
+### 红线 3：Web 助手 Tool Calling 约束
+
+| 约束 | 实现与证据 |
+| :--- | :--- |
+| max_steps=8 硬上限 | `assistant/service.py` `MAX_STEPS = 8`（按工具调用次数计），超限返回中文说明；测试 Fake 客户端一直要求调工具，验证 8 步后停止 |
+| 单请求超时 60s | `assistant/client.py` httpx 超时 60s；测试 MockTransport 抛 `ReadTimeout` → 中文超时错误 |
+| 同工具同参数连错 2 次中断 | 执行循环计数，成功或换参即重置；测试断言中断且含中文原因（含工具名与底层错误信息） |
+| 仅窄口工具，与 MCP 同源 | 注册表 17 个工具与 MCP 同一函数对象；无通用文件读写/bash 工具（`FORBIDDEN_TOOL_NAMES` 断言） |
+| Key 只存 `instance/keys/`（0600）或环境变量 | `key_store.py`；测试断言 Key 文件 0600、目录 0700 |
+| 过 `redact.py` 脱敏，配置 UI 只显掩码 | 所有工具入参/出参、落盘消息经 `redact_dict`；`/chat` Key 配置保存后只显示掩码；无 Key 明确提示不可用 |
+
+### 红线 4：Apifox 同步按快照版本增量 Diff，禁清空重插
+
+- 复用 `_import_document`（与文件导入同一流程）；3 次同步后快照 3 行、接口行 8 行（旧行保留）；`removed` 只进 Diff 摘要；代码中无任何 DELETE/TRUNCATE。
+- 证据：`test_phase2b_apifox_sync.py` 的二次同步无变化、改字段后 modified、删接口后 removed 测试。
+
+## 四、测试与页面验证
+
+### 单元 / 集成测试
+
+| 测试文件 | 数量 | 说明 |
+| :--- | :--- | :--- |
+| `tests/test_phase2b_suites.py` | 11 | CRUD、6 类校验反例、真实 Worker 按序执行、失败中断、Web/CLI/MCP |
+| `tests/test_phase2b_defect_knowledge.py` | 9 | 两页面 200、过滤/搜索、回归重跑入队、Bug 草稿生成、知识 upsert、playbook Schema、9 类非法输入中文错 |
+| `tests/test_phase2b_assistant.py` | 34 | 注册表一致性、max_steps=8、连错 2 次中断、无 Key、超时 60s、Key 0600 与掩码、聊天 JSON 脱敏、会话 uuid/路径穿越、`/chat` 全流程 |
+| `tests/test_phase2b_apifox_sync.py` | 20 | Diff 三类、快照保留、401/404/超时/无效 JSON/无配置中文错、配置 0600 + 掩码 + Token 不落库/不进日志、Web/CLI/MCP、坏代理环境 |
+| 既有测试 | 93 | Phase 1（60）+ Phase 2A（33，含合并前修复新增 6 个）回归全过 |
+
+### 真实启动页面验证（2026-12-06，`qaw web` 端口 8803，数据目录 `/tmp/qaw-2b-ui/data`，目标项目为 `tests/fixtures/sample_repo` 的 `/tmp` 副本）
+
+- 全部页面 200：`/`、`/suites`、`/defects`、`/knowledge`、`/chat`、`/endpoints`、`/cases`、`/drafts`、`/runs`。
+- 套件端到端：挂载 sample_repo 副本并索引（1 个用例）→ `qaw suite create` 建“冒烟套件”→ Web `POST /suites/{id}/run` 303，run 通过（`passed`）。**插曲**：首轮 run 为 `error`——sample_repo 的 `python_bin: python3` 指向系统 `/usr/bin/python3`（无 pytest），属 Phase 1 既有行为（2.4 测试里同样靠改写 `python_bin` 规避）；把副本的 `python_bin` 指到工作台 `.venv/bin/python` 后重跑通过。仓库夹具本身未动。
+- 缺陷端到端：向副本追加一个恒假断言用例并索引 → 运行失败（`failed`）→ `POST /defects/from-run` 303 生成缺陷（分类 `bug`，证据与回归清单齐全）→ 详情页 200 → 回归重跑 303 跳新 run。注：采集不到用例的 error run（如不存在的 nodeid）建草稿会 404，因无失败用例记录可归因，属预期行为。
+- 知识库：`POST /knowledge`（`topic=business_rule`）303，列表页可见“订单幂等”条目；非法 topic（如 `orders`）返回中文 `VALIDATION_ERROR`。
+- 助手：`/chat` 页明确显示“未配置模型，不可用”；`POST /chat` 会话落盘 `instance/chat/<uuid>.json`，含该提示；无真实 Key、未调真实模型。
+- Apifox：无配置时同步 400 中文错“未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token”；保存假配置后页面只显掩码 `apif...3456` 与项目 ID；有假配置同步时曾返回 500（坏代理环境，见第二节修复），修复并重启后返回 400 中文网络错误（沙箱直连被 egress 代理拦截，属环境限制；MockTransport 测试已锁定真实 POST 契约与成功 Diff）。
+- 服务器验证后已停止，端口确认关闭；测试数据只在 `/tmp`。
+
+### 已知限制（本批不修）
+
+1. **三分类名不副实**：`defect_service._infer_category` 只返回 `env_block` / `bug`，永远产生不了 `flaky` / `spec_gap`，而 `DefectCategory` 模型有 4 个值；`flaky` 判定缺失（未用 `flaky_score` 或重试历史）。建议后续补 flaky 判定规则。
+2. **知识库并非 `.qa/` 文件**：`knowledge_service`（及 MCP docstring）自称“.qa/ 知识库”，实际是 SQLite `knowledge_entries` 表读写，全仓无 `.qa/` 文件读写代码。Web 层按服务实现走了 DB，未另造文件层；是否补 `.qa/` 文件同步待用户定。
+3. **`_ENV_BLOCK_KEYWORDS` 过宽**：含 `connect` / `connection` 子串，断言/错误文本里提到连接字样即判环境阻塞，易误分类；`timeout` 同理。
+4. **`failure_kind` 是受限 Literal**：自由形式的异常名（如 `ConnectionError`）会被 Pydantic 拒绝。
+5. **`_default_regression_list` 边缘情况**：无 `::` 的 nodeid 回退查询会得到空串比对。
+6. **Apifox 同步依赖直连**：客户端 `trust_env=False` 不走环境代理；在必须走代理才能出网的环境需另配（当前实现无代理配置项）。
+7. **助手工具集不含套件/Apifox 扩展工具**：`/chat` 助手可调 17 个核心工具，`list_suites` / `run_suite` / `sync_apifox` / `get_apifox_config_status` 只注册在 MCP Server 上，未进助手注册表；如需助手也能编排套件/同步 Apifox，需把扩展工具纳入 `tool_registry`。
+8. **套件运行结果不持久化**：依赖 `?run_ids=` 查询串回显，刷新详情页后步骤结果不再展示（schema 冻结，未建表）。
+9. 本次验证为 HTTP 级真实启动验证，非真实浏览器视觉测试（云端浏览器无法访问本机 `127.0.0.1`）；如需视觉检查，请在本地 Mac 从 `feat/phase-2b` 分支跑 `qaw web`。
+
+## 五、门禁结果
+
+```text
+$ .venv/bin/ruff check .
+All checks passed!
+
+$ .venv/bin/python -m pytest -q
+167 passed, 1 warning in 27.91s
+```
+
+基线 93 + 新增 74（套件 11、缺陷/知识库 9、助手 34、Apifox 20）。剩余 1 条 Warning 为 Phase 1 已有的 fastapi/testclient Starlette 弃用提示。
+
+## 六、未动契约
+
+`qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py` 未改动。`qaw/interfaces/mcp/server.py` 改为薄注册层（工具行为、信封、错误结构未变，MCP 测试全过）。
diff --git a/qaw/core/apifox_service.py b/qaw/core/apifox_service.py
index 33b1207..700a489 100644
--- a/qaw/core/apifox_service.py
+++ b/qaw/core/apifox_service.py
@@ -1,21 +1,54 @@
-"""Apifox / OpenAPI 接口解析、版本 Diff 与覆盖率服务。"""
+"""Apifox / OpenAPI 接口解析、版本 Diff 与覆盖率服务。
+
+在线同步（Phase 2B）接口依据——任务初稿写的是 GET，但以 Apifox 官方
+OpenAPI 文档为准后纠正为 POST：
+
+- 官方文档：https://apifox-openapi.apifox.cn/（Apifox OpenAPI 参考，
+  dltHub 亦引其为权威来源；基础地址 https://api.apifox.com）。
+- 导出接口：POST /v1/projects/{projectId}/export-openapi，
+  请求头 Authorization: Bearer <Access Token> 与
+  X-Apifox-Api-Version: 2024-03-28，请求体为
+  {"scope": {"type": "ALL"}, "oasVersion": "3.0",
+   "exportFormat": "JSON",
+   "options": {"includeApifoxExtensionProperties": true,
+               "addFoldersToTags": false}}。
+  多个独立实现（Apifox MCP Server、apifox-mcp-server、ApidogFetcher）
+  均使用同一 POST 路径/请求头/请求体结构；GET 无请求体，无法表达
+  scope/oasVersion/exportFormat，故不采用。
+- 本模块只做只读拉取（export-openapi），不做任何写回 Apifox 的操作；
+  Token 只读权限假设，由调用方保证。
+"""
 
 from __future__ import annotations
 
 import hashlib
 import json
+import logging
+import os
+import re
 import sqlite3
 import uuid
 from datetime import UTC, datetime
 from pathlib import Path
 from typing import Any
 
+import httpx
 import yaml
+from pydantic import BaseModel, Field
 
 from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
 from qaw.core.project_service import get_project
+from qaw.core.redact import redact_text
 from qaw.models import CoverageGap, EndpointDetail, EndpointSummary, SnapshotDiffOut
 
+logger = logging.getLogger(__name__)
+
+APIFOX_DEFAULT_BASE_URL = "https://api.apifox.com"
+APIFOX_API_VERSION = "2024-03-28"
+APIFOX_EXPORT_PATH_TEMPLATE = "/v1/projects/{project_id}/export-openapi"
+
+_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
+
 _HTTP_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "trace"})
 
 
@@ -399,20 +432,24 @@ def _summary_from_row(row: sqlite3.Row) -> EndpointSummary:
     )
 
 
-def import_openapi_file(
+def _import_document(
     conn: sqlite3.Connection,
     project_id: str,
-    file_path: str,
+    document: dict[str, Any],
+    raw_bytes: bytes,
     version_label: str,
+    *,
+    source_type: str | None = None,
 ) -> SnapshotDiffOut:
-    """导入 OpenAPI/Apifox JSON 或 YAML，展开必填字段并与上一快照计算 Diff。"""
+    """把已解析的 OpenAPI 文档按快照增量 Diff 落库（复用点：在线同步与文件导入共用）。
+
+    只新增一个快照行与该快照下的接口行，旧快照与旧接口行全部保留；
+    本函数内无任何 DELETE / TRUNCATE / 清空重插。变更分类只用
+    _contract_modified 与上一快照逐项对比（added/modified/removed）。
+    """
     get_project(conn, project_id)
     if not version_label.strip():
         raise QawError(VALIDATION_ERROR, "版本标签不能为空", {"field": "version_label"})
-    path = Path(file_path).expanduser().resolve()
-    if not path.is_file():
-        raise QawError(VALIDATION_ERROR, f"OpenAPI 文件不存在: {path}")
-    document, raw_bytes = _load_document(path)
     endpoints = _extract_endpoints(document)
     previous_snapshot = _latest_snapshot(conn, project_id)
     previous_by_key: dict[tuple[str, str], sqlite3.Row] = {}
@@ -460,7 +497,12 @@ def import_openapi_file(
         "removed": removed,
         "unchanged": unchanged,
     }
-    source_type = "apifox_file" if "x-apifox" in raw_bytes.decode("utf-8", errors="ignore") else "openapi_file"
+    if source_type is None:
+        source_type = (
+            "apifox_file"
+            if "x-apifox" in raw_bytes.decode("utf-8", errors="ignore")
+            else "openapi_file"
+        )
     with conn:
         conn.execute(
             """
@@ -515,6 +557,386 @@ def import_openapi_file(
     )
 
 
+def import_openapi_file(
+    conn: sqlite3.Connection,
+    project_id: str,
+    file_path: str,
+    version_label: str,
+) -> SnapshotDiffOut:
+    """导入 OpenAPI/Apifox JSON 或 YAML，展开必填字段并与上一快照计算 Diff。"""
+    path = Path(file_path).expanduser().resolve()
+    if not path.is_file():
+        raise QawError(VALIDATION_ERROR, f"OpenAPI 文件不存在: {path}")
+    document, raw_bytes = _load_document(path)
+    return _import_document(conn, project_id, document, raw_bytes, version_label)
+
+
+# ---------------------------------------------------------------------------
+# Apifox 在线同步配置（Phase 2B）：Token 只存 instance/keys/，库里只存掩码
+# ---------------------------------------------------------------------------
+
+
+def mask_apifox_token(token: str) -> str:
+    """Token 掩码预览（如 test...3456），绝不返回明文 Token 本身。"""
+    if not token:
+        return ""
+    if len(token) <= 8:
+        return "****"
+    return f"{token[:4]}...{token[-4:]}"
+
+
+class ApifoxConfigOut(BaseModel):
+    """Apifox 配置的对外视图：只含掩码，永不含 Token 明文。"""
+
+    project_id: str
+    apifox_project_id: str
+    base_url: str = APIFOX_DEFAULT_BASE_URL
+    token_masked: str = ""
+    has_token: bool = False
+
+
+class ApifoxSyncResult(BaseModel):
+    """在线同步结果摘要：快照 Diff + 本次覆盖率缺口联动结果。"""
+
+    snapshot_id: str
+    project_id: str
+    apifox_project_id: str
+    version_label: str
+    source_type: str = "apifox_url"
+    endpoint_count: int = 0
+    added: list[str] = Field(default_factory=list)
+    modified: list[str] = Field(default_factory=list)
+    removed: list[str] = Field(default_factory=list)
+    coverage_gaps: list[CoverageGap] = Field(default_factory=list)
+
+    @property
+    def added_count(self) -> int:
+        return len(self.added)
+
+    @property
+    def modified_count(self) -> int:
+        return len(self.modified)
+
+    @property
+    def removed_count(self) -> int:
+        return len(self.removed)
+
+    @property
+    def coverage_gap_count(self) -> int:
+        return len(self.coverage_gaps)
+
+
+def _apifox_config_path(keys_dir: Path | str, project_id: str) -> Path:
+    if not _PROJECT_ID_RE.match(project_id or ""):
+        raise QawError(VALIDATION_ERROR, f"项目 ID 非法: {project_id}")
+    return Path(keys_dir) / f"apifox-{project_id}.json"
+
+
+def save_apifox_config(
+    keys_dir: Path | str,
+    project_id: str,
+    *,
+    project_id_apifox: str,
+    token: str | None = None,
+    base_url: str = APIFOX_DEFAULT_BASE_URL,
+) -> ApifoxConfigOut:
+    """保存 Apifox 项目 ID + 只读 Access Token 到 instance/keys/ 下文件（0600）。
+
+    Token 不写入数据库、不写入日志；返回的视图只含掩码。
+    token 为空时复用已保存的 Token（用于只改项目 ID 的场景）；
+    从未保存过 Token 时空 token 仍报中文错。
+    """
+    apifox_project_id = (project_id_apifox or "").strip()
+    if not apifox_project_id:
+        raise QawError(VALIDATION_ERROR, "Apifox 项目 ID 不能为空", {"field": "project_id_apifox"})
+    resolved_token = (token or "").strip()
+    if not resolved_token:
+        existing = get_apifox_config(keys_dir, project_id)
+        if existing is not None and existing.has_token:
+            _saved_id, saved_token, _saved_base = _load_apifox_credentials(keys_dir, project_id)
+            resolved_token = saved_token
+    if not resolved_token:
+        raise QawError(VALIDATION_ERROR, "Apifox Access Token 不能为空", {"field": "token"})
+    base = (base_url or APIFOX_DEFAULT_BASE_URL).strip().rstrip("/")
+    if not base.startswith(("http://", "https://")):
+        raise QawError(VALIDATION_ERROR, "Apifox 服务地址必须是 http(s) URL", {"field": "base_url"})
+    keys_path = Path(keys_dir)
+    keys_path.mkdir(parents=True, exist_ok=True)
+    try:
+        os.chmod(keys_path, 0o700)
+    except OSError:
+        pass
+    target = _apifox_config_path(keys_path, project_id)
+    payload = {
+        "project_id_apifox": apifox_project_id,
+        "access_token": resolved_token,
+        "base_url": base,
+    }
+    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
+    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
+    try:
+        os.write(fd, raw)
+    finally:
+        os.close(fd)
+    try:
+        os.chmod(target, 0o600)
+    except OSError:
+        pass
+    logger.info("Apifox 配置已保存: project_id=%s apifox_project_id=%s", project_id, apifox_project_id)
+    return ApifoxConfigOut(
+        project_id=project_id,
+        apifox_project_id=apifox_project_id,
+        base_url=base,
+        token_masked=mask_apifox_token(resolved_token),
+        has_token=True,
+    )
+
+
+def get_apifox_config(keys_dir: Path | str, project_id: str) -> ApifoxConfigOut | None:
+    """读取 Apifox 配置的掩码视图；未配置返回 None，文件损坏报中文错。"""
+    target = _apifox_config_path(keys_dir, project_id)
+    if not target.is_file():
+        return None
+    try:
+        payload = json.loads(target.read_text(encoding="utf-8"))
+    except (OSError, json.JSONDecodeError) as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 配置文件损坏，请重新保存 Apifox 配置",
+            {"error": redact_text(str(exc))},
+        ) from exc
+    if not isinstance(payload, dict) or not payload.get("project_id_apifox"):
+        raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
+    token = str(payload.get("access_token") or "")
+    return ApifoxConfigOut(
+        project_id=project_id,
+        apifox_project_id=str(payload["project_id_apifox"]),
+        base_url=str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL),
+        token_masked=mask_apifox_token(token),
+        has_token=bool(token),
+    )
+
+
+def _load_apifox_credentials(
+    keys_dir: Path | str, project_id: str
+) -> tuple[str, str, str]:
+    """从 instance/keys/ 文件读回 (Apifox 项目 ID, Token 明文, base_url)，仅供同步内部使用。"""
+    target = _apifox_config_path(keys_dir, project_id)
+    if not target.is_file():
+        raise QawError(
+            VALIDATION_ERROR,
+            "尚未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token",
+        )
+    try:
+        payload = json.loads(target.read_text(encoding="utf-8"))
+    except (OSError, json.JSONDecodeError) as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 配置文件损坏，请重新保存 Apifox 配置",
+            {"error": redact_text(str(exc))},
+        ) from exc
+    if not isinstance(payload, dict):
+        raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
+    apifox_project_id = str(payload.get("project_id_apifox") or "").strip()
+    token = str(payload.get("access_token") or "").strip()
+    if not apifox_project_id or not token:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 配置不完整，请重新保存 Apifox 项目 ID 与 Access Token",
+        )
+    return apifox_project_id, token, str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL)
+
+
+def _resolve_http_client(
+    http_client: httpx.Client | httpx.BaseTransport | None,
+    timeout: float,
+) -> tuple[httpx.Client, bool]:
+    """解析调用方传入的 HTTP 客户端；返回 (client, 是否由本函数创建并负责关闭)。"""
+    # trust_env=False：不读取环境代理变量。某些沙箱/企业环境的 NO_PROXY
+    # 含 httpx 无法解析的写法（如 [::1]），默认 Client 构造即抛 InvalidURL，
+    # 会导致同步直接 500；直连 Apifox 不需要走环境代理。
+    if http_client is None:
+        return httpx.Client(timeout=timeout, trust_env=False), True
+    if isinstance(http_client, httpx.Client):
+        return http_client, False
+    if isinstance(http_client, httpx.BaseTransport):
+        return httpx.Client(transport=http_client, timeout=timeout, trust_env=False), True
+    raise QawError(VALIDATION_ERROR, "http_client 必须是 httpx.Client 或 httpx.MockTransport")
+
+
+def _fetch_openapi_document(
+    project_id_apifox: str,
+    token: str,
+    *,
+    base_url: str,
+    timeout: float,
+    http_client: httpx.Client | httpx.BaseTransport | None,
+) -> dict[str, Any]:
+    """POST Apifox 导出接口拉取 OpenAPI JSON；失败一律返回中文 QawError（不含 Token）。"""
+    url = f"{base_url.rstrip('/')}{APIFOX_EXPORT_PATH_TEMPLATE.format(project_id=project_id_apifox)}"
+    payload = {
+        "scope": {"type": "ALL"},
+        "oasVersion": "3.0",
+        "exportFormat": "JSON",
+        "options": {
+            "includeApifoxExtensionProperties": True,
+            "addFoldersToTags": False,
+        },
+    }
+    headers = {
+        "Authorization": "Bearer <redacted>",
+        "X-Apifox-Api-Version": APIFOX_API_VERSION,
+        "Content-Type": "application/json",
+        "Accept": "application/json",
+    }
+    # 真实请求头只在发请求的一刻组装，不进入任何日志/错误详情。
+    request_headers = {**headers, "Authorization": f"Bearer {token}"}
+    client, owned = _resolve_http_client(http_client, timeout)
+    try:
+        try:
+            response = client.post(url, json=payload, headers=request_headers, timeout=timeout)
+        except httpx.TimeoutException as exc:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"Apifox 同步超时（{timeout:g} 秒），请检查网络后重试",
+                {"error": redact_text(str(exc))},
+            ) from exc
+        except httpx.HTTPError as exc:
+            raise QawError(
+                VALIDATION_ERROR,
+                "Apifox 同步失败：网络错误，请检查网络或 Apifox 服务地址后重试",
+                {"error": redact_text(str(exc))},
+            ) from exc
+    finally:
+        if owned:
+            client.close()
+    if response.status_code == 401:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 同步失败：未授权（401），请检查 Access Token 是否有效、是否具有该项目的只读权限",
+            {"status_code": 401},
+        )
+    if response.status_code == 403:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 同步失败：权限不足（403），该 Token 无权访问此项目",
+            {"status_code": 403},
+        )
+    if response.status_code == 404:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 同步失败：项目不存在（404），请检查 Apifox 项目 ID",
+            {"status_code": 404},
+        )
+    if response.status_code == 429:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 同步失败：请求过于频繁（429），请稍后重试",
+            {"status_code": 429},
+        )
+    if response.status_code != 200:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"Apifox 同步失败：HTTP {response.status_code}，请稍后重试",
+            {"status_code": response.status_code},
+        )
+    try:
+        document = response.json()
+    except ValueError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            "Apifox 同步失败：返回的 OpenAPI 文档不是有效的 JSON",
+        ) from exc
+    if not isinstance(document, dict):
+        raise QawError(VALIDATION_ERROR, "Apifox 同步失败：返回的 OpenAPI 文档无效，根节点必须为对象")
+    if not isinstance(document.get("paths"), dict):
+        raise QawError(VALIDATION_ERROR, "Apifox 同步失败：返回的 OpenAPI 文档无效，缺少 paths 对象")
+    return document
+
+
+def sync_from_apifox(
+    conn: sqlite3.Connection,
+    project_id: str,
+    *,
+    project_id_apifox: str | None = None,
+    token: str | None = None,
+    base_url: str = APIFOX_DEFAULT_BASE_URL,
+    timeout: float = 30,
+    http_client: httpx.Client | httpx.BaseTransport | None = None,
+    keys_dir: Path | str | None = None,
+    version_label: str | None = None,
+) -> ApifoxSyncResult:
+    """从 Apifox 在线拉取 OpenAPI JSON 并增量同步（只读，不写回 Apifox）。
+
+    未传 project_id_apifox/token 时从 keys_dir 下的已保存配置读取；
+    拿到文档后复用 _import_document（与文件导入同一 Diff 流程：
+    _contract_modified + 上一快照比较，只新增/更新变化的端点），
+    再用 get_coverage_gaps 计算本次同步的覆盖率缺口。
+    """
+    resolved_apifox_id = (project_id_apifox or "").strip()
+    resolved_token = (token or "").strip()
+    resolved_base_url = (base_url or APIFOX_DEFAULT_BASE_URL).strip().rstrip("/")
+    if (not resolved_apifox_id or not resolved_token) and keys_dir is not None:
+        saved_id, saved_token, saved_base_url = _load_apifox_credentials(keys_dir, project_id)
+        resolved_apifox_id = resolved_apifox_id or saved_id
+        resolved_token = resolved_token or saved_token
+        if base_url == APIFOX_DEFAULT_BASE_URL and saved_base_url:
+            resolved_base_url = saved_base_url.rstrip("/")
+    if not resolved_apifox_id:
+        raise QawError(
+            VALIDATION_ERROR,
+            "尚未配置 Apifox 项目 ID，请先保存 Apifox 配置",
+            {"field": "project_id_apifox"},
+        )
+    if not resolved_token:
+        raise QawError(
+            VALIDATION_ERROR,
+            "尚未配置 Apifox Access Token，请先保存 Apifox 配置",
+            {"field": "token"},
+        )
+    label = (version_label or "").strip() or datetime.now(UTC).strftime("apifox-%Y%m%d-%H%M%S")
+    document = _fetch_openapi_document(
+        resolved_apifox_id,
+        resolved_token,
+        base_url=resolved_base_url,
+        timeout=timeout,
+        http_client=http_client,
+    )
+    raw_bytes = _json_dumps(document).encode("utf-8")
+    diff = _import_document(
+        conn,
+        project_id,
+        document,
+        raw_bytes,
+        label,
+        source_type="apifox_url",
+    )
+    gaps = get_coverage_gaps(conn, project_id, diff.snapshot_id)
+    logger.info(
+        "Apifox 同步完成: project_id=%s apifox_project_id=%s snapshot_id=%s "
+        "added=%d modified=%d removed=%d gaps=%d",
+        project_id,
+        redact_text(resolved_apifox_id),
+        diff.snapshot_id,
+        len(diff.added),
+        len(diff.modified),
+        len(diff.removed),
+        len(gaps),
+    )
+    return ApifoxSyncResult(
+        snapshot_id=diff.snapshot_id,
+        project_id=project_id,
+        apifox_project_id=resolved_apifox_id,
+        version_label=diff.version_label,
+        source_type="apifox_url",
+        endpoint_count=diff.endpoint_count,
+        added=diff.added,
+        modified=diff.modified,
+        removed=diff.removed,
+        coverage_gaps=gaps,
+    )
+
+
 def search_endpoints(
     conn: sqlite3.Connection,
     project_id: str,
diff --git a/qaw/core/defect_service.py b/qaw/core/defect_service.py
index cfcb8f9..d02d1aa 100644
--- a/qaw/core/defect_service.py
+++ b/qaw/core/defect_service.py
@@ -8,7 +8,7 @@
 from datetime import UTC, datetime
 from typing import Any
 
-from qaw.core.errors import NOT_FOUND, QawError
+from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
 from qaw.core.redact import redact_dict, redact_text
 from qaw.models import AssertionTraceItem, DefectOut, HttpTraceItem, RunCaseResultOut, RunSummary
 
@@ -271,6 +271,54 @@ def _defect_out_from_row(row: Any) -> DefectOut:
     )
 
 
+_DEFECT_CATEGORIES = ("bug", "env_block", "flaky", "spec_gap")
+_DEFECT_STATUSES = ("open", "confirmed", "fixed", "closed")
+
+
+def list_defects(
+    conn: sqlite3.Connection,
+    project_id: str,
+    *,
+    category: str = "",
+    status: str = "",
+) -> list[DefectOut]:
+    """列出指定项目的缺陷（最新在前），供 /defects 页面按分类/状态过滤。
+
+    纯读查询：不改写任何记录；非法过滤值以中文错误返回。
+    """
+    if category and category not in _DEFECT_CATEGORIES:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"缺陷分类必须是以下值之一: {', '.join(_DEFECT_CATEGORIES)}",
+            {"category": category},
+        )
+    if status and status not in _DEFECT_STATUSES:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"缺陷状态必须是以下值之一: {', '.join(_DEFECT_STATUSES)}",
+            {"status": status},
+        )
+    sql = "SELECT * FROM defects WHERE project_id = ?"
+    params: list[str] = [project_id]
+    if category:
+        sql += " AND category = ?"
+        params.append(category)
+    if status:
+        sql += " AND status = ?"
+        params.append(status)
+    sql += " ORDER BY updated_at DESC, rowid DESC"
+    rows = conn.execute(sql, params).fetchall()
+    return [_defect_out_from_row(row) for row in rows]
+
+
+def get_defect(conn: sqlite3.Connection, defect_id: str) -> DefectOut:
+    """按 ID 读取单条缺陷，不存在时抛 NOT_FOUND。"""
+    row = conn.execute("SELECT * FROM defects WHERE id = ?", (defect_id,)).fetchone()
+    if row is None:
+        raise QawError(NOT_FOUND, f"缺陷不存在: {defect_id}", {"defect_id": defect_id})
+    return _defect_out_from_row(row)
+
+
 def export_run_report_md(conn: sqlite3.Connection, run_id: str) -> str:
     """导出指定执行记录的 Markdown 格式测试报告。"""
     run_row = _get_run_row(conn, run_id)
diff --git a/qaw/core/suite_service.py b/qaw/core/suite_service.py
new file mode 100644
index 0000000..3187abb
--- /dev/null
+++ b/qaw/core/suite_service.py
@@ -0,0 +1,489 @@
+"""无代码编排套件（suites）服务：CRUD 与按序执行。
+
+Phase 2B 2.4 实现范围：
+
+- 套件 CRUD 落在 ``suites`` 表（字段见 ``qaw/db/schema.sql`` §9），
+  步骤 ``steps_json`` 为列表，每步一种由任务契约定的写法：
+  ``{"kind": "recipe", "recipe_id": "...", "params": {...}}`` 或
+  ``{"kind": "pytest", "target": "<nodeid 或目录>", "name": "可选显示名"}``；
+  为兼容 DESIGN §11.4 的旧写法，也接受
+  ``{"type": "recipe"/"pytest", "ref": "...", "params": {...},
+  "stop_on_fail": true}``，入库前统一归一化为前一种写法。
+- 校验：步骤非空、每步结构合法、recipe 必须存在于同一项目且参数
+  通过 ``recipe_service.validate_recipe_params``（含环境白名单、
+  必填与类型/枚举校验），pytest 步骤的 target 非空。
+- 执行只通过 ``runner_service`` 入队，不直接写目标仓库、不跑子进程。
+
+顺序执行策略（见 ``run_suite`` 注释）：
+``worker.py`` 没有“同步执行指定 run_id”的入口，
+``Worker.run_once()`` 只按 FIFO 领取队列头的下一个任务；因此本服务
+默认只做“入队 + 轮询 ``get_run`` 直到终态再入队下一步”，由外部
+Worker（Web 控制台后台 Worker 或 ``qaw worker``）真正执行任务。
+调用方如需在没有后台 Worker 的进程里同步跑完套件，可传 ``drive``
+回调（例如 ``Worker(db_path).run_once``，CLI 就是这么做的），
+服务在每次轮询前调用它推进队列；``drive`` 抛错不中断轮询，
+最终由超时统一报错。
+"""
+
+from __future__ import annotations
+
+import json
+import sqlite3
+import time
+import uuid
+from collections.abc import Callable
+from datetime import UTC, datetime
+from typing import Any
+
+from pydantic import BaseModel, Field
+
+from qaw.core import recipe_service, runner_service
+from qaw.core.errors import ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
+from qaw.core.project_service import get_project
+
+_TERMINAL_STATUSES = frozenset({"passed", "failed", "cancelled", "error"})
+_STEP_KINDS = ("recipe", "pytest")
+
+
+class SuiteOut(BaseModel):
+    """套件出参：steps 已归一化为 kind/recipe_id/target 写法。"""
+
+    id: str
+    project_id: str
+    name: str
+    description: str = ""
+    environment: str
+    steps: list[dict[str, Any]] = Field(default_factory=list)
+    created_by: str = "local"
+    updated_at: str
+
+
+class SuiteStepResult(BaseModel):
+    """套件单步执行结果：run_id 指向 /runs/<id> 的执行记录。"""
+
+    index: int
+    kind: str
+    name: str = ""
+    ref: str = ""
+    run_id: str | None = None
+    status: str = ""
+    error: str = ""
+
+
+class SuiteRunResult(BaseModel):
+    """套件整轮执行汇总：失败步骤后停止，status 即为 failed。"""
+
+    suite_id: str
+    project_id: str
+    status: str = "passed"
+    total_steps: int = 0
+    passed_steps: int = 0
+    steps: list[SuiteStepResult] = Field(default_factory=list)
+    failed_step_index: int | None = None
+    message: str = ""
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _new_id() -> str:
+    return f"suite-{uuid.uuid4().hex[:12]}"
+
+
+def _suite_from_row(row: sqlite3.Row) -> SuiteOut:
+    try:
+        steps = json.loads(row["steps_json"] or "[]")
+    except json.JSONDecodeError:
+        steps = []
+    return SuiteOut(
+        id=row["id"],
+        project_id=row["project_id"],
+        name=row["name"],
+        description=row["description"] or "",
+        environment=row["environment"],
+        steps=steps if isinstance(steps, list) else [],
+        created_by=row["created_by"] or "local",
+        updated_at=row["updated_at"],
+    )
+
+
+def _load_suite(conn: sqlite3.Connection, suite_id: str) -> SuiteOut:
+    row = conn.execute("SELECT * FROM suites WHERE id = ?", (suite_id,)).fetchone()
+    if row is None:
+        raise QawError(NOT_FOUND, f"套件不存在: {suite_id}", {"suite_id": suite_id})
+    return _suite_from_row(row)
+
+
+def _normalize_step(raw: Any, index: int) -> dict[str, Any]:
+    """把单步归一化为 kind/recipe_id/target 写法，不合法时抛中文校验错。"""
+    label = f"第 {index + 1} 步"
+    if not isinstance(raw, dict):
+        raise QawError(VALIDATION_ERROR, f"{label}必须是 JSON 对象", {"step_index": index})
+    kind = str(raw.get("kind") or raw.get("type") or "").strip()
+    if kind not in _STEP_KINDS:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{label}的类型无效: {kind or '（空）'}，合法值: recipe / pytest",
+            {"step_index": index, "kind": kind},
+        )
+    params = raw.get("params") or {}
+    if not isinstance(params, dict):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{label}的 params 必须是 JSON 对象",
+            {"step_index": index},
+        )
+    stop_on_fail = raw.get("stop_on_fail", True)
+    if not isinstance(stop_on_fail, bool):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{label}的 stop_on_fail 必须是布尔值",
+            {"step_index": index},
+        )
+    if kind == "recipe":
+        recipe_id = str(raw.get("recipe_id") or raw.get("ref") or "").strip()
+        if not recipe_id:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"{label}缺少 recipe_id",
+                {"step_index": index},
+            )
+        return {
+            "kind": "recipe",
+            "recipe_id": recipe_id,
+            "params": dict(params),
+            "name": str(raw.get("name") or recipe_id),
+            "stop_on_fail": stop_on_fail,
+        }
+    target = str(raw.get("target") or raw.get("ref") or "").strip()
+    if not target:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{label}缺少 pytest 执行目标 target",
+            {"step_index": index},
+        )
+    return {
+        "kind": "pytest",
+        "target": target,
+        "params": dict(params),
+        "name": str(raw.get("name") or target),
+        "stop_on_fail": stop_on_fail,
+    }
+
+
+def validate_steps(
+    conn: sqlite3.Connection,
+    project_id: str,
+    environment: str,
+    steps: Any,
+) -> list[dict[str, Any]]:
+    """校验并归一化步骤列表：空步骤、未知 kind、缺失字段、不存在的
+    recipe、recipe 参数/环境不合法时均抛 QawError。返回归一化后的步骤。"""
+    if not isinstance(steps, list) or not steps:
+        raise QawError(VALIDATION_ERROR, "套件至少需要 1 个步骤", {"field": "steps"})
+    normalized = [_normalize_step(raw, index) for index, raw in enumerate(steps)]
+    for step in normalized:
+        if step["kind"] != "recipe":
+            continue
+        # 校验 recipe 存在、环境白名单与参数 Schema，并用补齐默认值后的
+        # 干净参数替换原 params，保证执行时与单跑 recipe 的校验一致。
+        step["params"] = recipe_service.validate_recipe_params(
+            conn,
+            project_id,
+            step["recipe_id"],
+            environment,
+            step["params"],
+        )
+    return normalized
+
+
+def _require_env(project_id: str, environment: str, env_names: list[str]) -> None:
+    if environment not in env_names:
+        available = "、".join(sorted(env_names)) or "（未配置）"
+        raise QawError(
+            ENV_FORBIDDEN,
+            f"环境 {environment} 未在项目 {project_id} 中声明，可用环境: {available}",
+            {"project_id": project_id, "env": environment, "available_envs": sorted(env_names)},
+        )
+
+
+def create_suite(
+    conn: sqlite3.Connection,
+    project_id: str,
+    *,
+    name: str,
+    description: str = "",
+    environment: str,
+    steps: Any,
+    created_by: str = "local",
+) -> SuiteOut:
+    """校验项目、环境与步骤后创建套件。"""
+    project = get_project(conn, project_id)
+    clean_name = (name or "").strip()
+    if not clean_name:
+        raise QawError(VALIDATION_ERROR, "套件名称不能为空", {"field": "name"})
+    _require_env(project_id, environment, list(project.config.environments.keys()))
+    normalized = validate_steps(conn, project_id, environment, steps)
+    suite_id = _new_id()
+    now = _now()
+    with conn:
+        conn.execute(
+            """
+            INSERT INTO suites (
+                id, project_id, name, description, environment,
+                steps_json, created_by, updated_at
+            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
+            """,
+            (
+                suite_id,
+                project_id,
+                clean_name,
+                description or "",
+                environment,
+                json.dumps(normalized, ensure_ascii=False),
+                created_by,
+                now,
+            ),
+        )
+    return _load_suite(conn, suite_id)
+
+
+def list_suites(conn: sqlite3.Connection, project_id: str) -> list[SuiteOut]:
+    """列出指定项目的套件（最新更新在前）。"""
+    get_project(conn, project_id)
+    rows = conn.execute(
+        "SELECT * FROM suites WHERE project_id = ? ORDER BY updated_at DESC, id",
+        (project_id,),
+    ).fetchall()
+    return [_suite_from_row(row) for row in rows]
+
+
+def get_suite(conn: sqlite3.Connection, suite_id: str) -> SuiteOut:
+    """按 ID 读取套件，不存在时抛 NOT_FOUND。"""
+    return _load_suite(conn, suite_id)
+
+
+def update_suite(
+    conn: sqlite3.Connection,
+    suite_id: str,
+    *,
+    name: str | None = None,
+    description: str | None = None,
+    environment: str | None = None,
+    steps: Any = None,
+) -> SuiteOut:
+    """更新套件：只更新传入的字段；改 steps 或 environment 时重新校验。"""
+    suite = _load_suite(conn, suite_id)
+    clean_name = suite.name
+    if name is not None:
+        clean_name = (name or "").strip()
+        if not clean_name:
+            raise QawError(VALIDATION_ERROR, "套件名称不能为空", {"field": "name"})
+    clean_env = suite.environment
+    if environment is not None:
+        project = get_project(conn, suite.project_id)
+        _require_env(suite.project_id, environment, list(project.config.environments.keys()))
+        clean_env = environment
+    normalized = suite.steps
+    if steps is not None:
+        normalized = validate_steps(conn, suite.project_id, clean_env, steps)
+    with conn:
+        conn.execute(
+            """
+            UPDATE suites
+            SET name = ?, description = ?, environment = ?, steps_json = ?, updated_at = ?
+            WHERE id = ?
+            """,
+            (
+                clean_name,
+                suite.description if description is None else description,
+                clean_env,
+                json.dumps(normalized, ensure_ascii=False),
+                _now(),
+                suite_id,
+            ),
+        )
+    return _load_suite(conn, suite_id)
+
+
+def delete_suite(conn: sqlite3.Connection, suite_id: str) -> None:
+    """删除套件（不删已产生的 runs 执行记录）。"""
+    _load_suite(conn, suite_id)
+    with conn:
+        conn.execute("DELETE FROM suites WHERE id = ?", (suite_id,))
+
+
+def _wait_for_run(
+    conn: sqlite3.Connection,
+    run_id: str,
+    *,
+    timeout_seconds: float,
+    poll_interval: float,
+    drive: Callable[[], bool] | None,
+) -> tuple[str, str]:
+    """轮询单个 run 直到终态，返回 (status, error)。
+
+    顺序执行的唯一同步点：上一步未到终态（passed/failed/cancelled/
+    error）前，调用方绝不入队下一步。``drive`` 每次轮询前被调用一次，
+    用于在没有后台 Worker 的进程里推进队列；无 ``drive`` 时完全依赖
+    外部 Worker，超时则返回 error 而非挂死。
+    """
+    deadline = time.monotonic() + max(0.0, timeout_seconds)
+    last_status = "queued"
+    while True:
+        if drive is not None:
+            try:
+                drive()
+            except Exception:  # noqa: BLE001, S110 - 驱动队列失败不直接中断：继续轮询，超时后统一报超时错误，避免一次瞬时失败就误判整步失败。
+                pass
+        try:
+            detail = runner_service.get_run(conn, run_id)
+        except QawError as exc:
+            return "error", f"执行记录丢失: {exc.message}"
+        last_status = detail.status
+        if last_status in _TERMINAL_STATUSES:
+            return last_status, ""
+        if time.monotonic() >= deadline:
+            return (
+                "error",
+                (
+                    f"等待执行结果超时（{timeout_seconds:g} 秒），run 仍为 {last_status}；"
+                    "请确认 Worker 正在运行（qaw worker 或 Web 控制台后台 Worker）"
+                ),
+            )
+        time.sleep(poll_interval)
+
+
+def _failed_result(
+    suite: SuiteOut,
+    results: list[SuiteStepResult],
+    failed_step_index: int,
+    message: str,
+) -> SuiteRunResult:
+    return SuiteRunResult(
+        suite_id=suite.id,
+        project_id=suite.project_id,
+        status="failed",
+        total_steps=len(suite.steps),
+        passed_steps=sum(1 for item in results if item.status == "passed"),
+        steps=results,
+        failed_step_index=failed_step_index,
+        message=message,
+    )
+
+
+def run_suite(
+    conn: sqlite3.Connection,
+    suite_id: str,
+    operator: str = "local",
+    *,
+    timeout_seconds: float = 120.0,
+    poll_interval: float = 0.25,
+    drive: Callable[[], bool] | None = None,
+    confirmed: bool = False,
+) -> SuiteRunResult:
+    """按序执行套件：每步经 runner 入队，等上一步到终态再入队下一步。
+
+    失败步骤（入队失败、执行 failed/error/cancelled、等待超时）后，
+    若该步 ``stop_on_fail`` 为 True 则立即停止并返回 failed 汇总；
+    为 False 则继续执行后续步骤，但整轮汇总仍为 failed。
+    危险 Recipe 步骤需调用方传 ``confirmed=True``，否则入队失败。
+    本函数只入队与轮询，不直接执行命令、不写目标仓库。
+    """
+    suite = _load_suite(conn, suite_id)
+    # 执行前重新校验：创建后 recipe 可能被删除或改了参数 Schema。
+    steps = validate_steps(conn, suite.project_id, suite.environment, suite.steps)
+    results: list[SuiteStepResult] = []
+    first_failed_index: int | None = None
+    for index, step in enumerate(steps):
+        ref = step["recipe_id"] if step["kind"] == "recipe" else step["target"]
+        try:
+            if step["kind"] == "recipe":
+                run = runner_service.enqueue_recipe_run(
+                    conn,
+                    suite.project_id,
+                    recipe_id=step["recipe_id"],
+                    env=suite.environment,
+                    params=step["params"],
+                    operator=operator,
+                    confirmed=confirmed,
+                )
+            else:
+                markers = step["params"].get("markers") if step["params"] else ""
+                run = runner_service.enqueue_pytest_run(
+                    conn,
+                    suite.project_id,
+                    env=suite.environment,
+                    targets=[step["target"]],
+                    markers=str(markers or ""),
+                    operator=operator,
+                )
+        except QawError as exc:
+            results.append(
+                SuiteStepResult(
+                    index=index,
+                    kind=step["kind"],
+                    name=step["name"],
+                    ref=ref,
+                    run_id=None,
+                    status="error",
+                    error=exc.message,
+                )
+            )
+            if first_failed_index is None:
+                first_failed_index = index
+            if step["stop_on_fail"]:
+                return _failed_result(
+                    suite,
+                    results,
+                    index,
+                    f"第 {index + 1} 步「{step['name']}」入队失败: {exc.message}",
+                )
+            continue
+        status, error = _wait_for_run(
+            conn,
+            run.id,
+            timeout_seconds=timeout_seconds,
+            poll_interval=poll_interval,
+            drive=drive,
+        )
+        results.append(
+            SuiteStepResult(
+                index=index,
+                kind=step["kind"],
+                name=step["name"],
+                ref=ref,
+                run_id=run.id,
+                status=status,
+                error=error,
+            )
+        )
+        if status != "passed":
+            if first_failed_index is None:
+                first_failed_index = index
+            if step["stop_on_fail"]:
+                return _failed_result(
+                    suite,
+                    results,
+                    index,
+                    f"第 {index + 1} 步「{step['name']}」执行结果为 {status}，套件已停止"
+                    + (f"：{error}" if error else ""),
+                )
+    if first_failed_index is not None:
+        return _failed_result(
+            suite,
+            results,
+            first_failed_index,
+            f"第 {first_failed_index + 1} 步失败，但其 stop_on_fail 为 False，套件继续执行完毕",
+        )
+    return SuiteRunResult(
+        suite_id=suite.id,
+        project_id=suite.project_id,
+        status="passed",
+        total_steps=len(steps),
+        passed_steps=len(results),
+        steps=results,
+        failed_step_index=None,
+        message=f"套件共 {len(steps)} 步，全部通过",
+    )
diff --git a/qaw/interfaces/assistant/__init__.py b/qaw/interfaces/assistant/__init__.py
new file mode 100644
index 0000000..fd40e02
--- /dev/null
+++ b/qaw/interfaces/assistant/__init__.py
@@ -0,0 +1,78 @@
+"""Web 内嵌 AI 助手（Phase 2B 2.6 线）。"""
+
+from __future__ import annotations
+
+from .client import (
+    DEFAULT_BASE_URL,
+    DEFAULT_MODEL,
+    OpenAICompatibleClient,
+    default_base_url,
+    default_model,
+)
+from .key_store import key_status, load_api_key, mask_api_key, save_api_key
+from .service import (
+    MAX_CONSECUTIVE_FAILURES,
+    MAX_STEPS,
+    NO_API_KEY_MESSAGE,
+    ChatResult,
+    StepRecord,
+    find_result_links,
+    run_chat,
+    stored_to_model_messages,
+)
+from .store import (
+    append_message,
+    list_sessions,
+    load_session,
+    new_session_id,
+    save_session,
+    validate_session_id,
+)
+from .tool_registry import (
+    FORBIDDEN_TOOL_NAMES,
+    PERMISSION_LEVELS,
+    PERMISSIONS,
+    REGISTRY,
+    TOOL_NAMES,
+    ToolDefinition,
+    call_tool,
+    get_tool,
+    list_tool_definitions,
+    to_openai_tools,
+)
+
+__all__ = [
+    "DEFAULT_BASE_URL",
+    "DEFAULT_MODEL",
+    "FORBIDDEN_TOOL_NAMES",
+    "MAX_CONSECUTIVE_FAILURES",
+    "MAX_STEPS",
+    "NO_API_KEY_MESSAGE",
+    "PERMISSIONS",
+    "PERMISSION_LEVELS",
+    "REGISTRY",
+    "TOOL_NAMES",
+    "ChatResult",
+    "OpenAICompatibleClient",
+    "StepRecord",
+    "ToolDefinition",
+    "append_message",
+    "call_tool",
+    "default_base_url",
+    "default_model",
+    "find_result_links",
+    "get_tool",
+    "key_status",
+    "list_sessions",
+    "list_tool_definitions",
+    "load_api_key",
+    "load_session",
+    "mask_api_key",
+    "new_session_id",
+    "run_chat",
+    "save_api_key",
+    "save_session",
+    "stored_to_model_messages",
+    "to_openai_tools",
+    "validate_session_id",
+]
diff --git a/qaw/interfaces/assistant/client.py b/qaw/interfaces/assistant/client.py
new file mode 100644
index 0000000..f555461
--- /dev/null
+++ b/qaw/interfaces/assistant/client.py
@@ -0,0 +1,139 @@
+"""OpenAI 兼容模型客户端（httpx，单请求超时 60s）。
+
+只做协议层：POST ``{base_url}/chat/completions``，解析
+``choices[0].message`` 的文本与 ``tool_calls``。Key 只出现在
+``Authorization`` 请求头里，永不进返回值、日志与异常信息。
+"""
+
+from __future__ import annotations
+
+import json
+import logging
+import os
+from dataclasses import dataclass, field
+from typing import Any
+
+import httpx
+
+from qaw.core.redact import redact_dict, redact_text
+
+logger = logging.getLogger(__name__)
+
+DEFAULT_BASE_URL = "https://api.openai.com/v1"
+DEFAULT_MODEL = "gpt-4o-mini"
+
+#: 单请求超时（秒），硬性要求 60s。
+REQUEST_TIMEOUT_SECONDS = 60.0
+
+
+def default_base_url() -> str:
+    return os.environ.get("QAW_MODEL_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
+
+
+def default_model() -> str:
+    return os.environ.get("QAW_MODEL_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
+
+
+class ModelClientError(Exception):
+    """模型调用失败（超时、HTTP 错误、响应解析失败等），消息为中文且不含 Key。"""
+
+
+@dataclass
+class ChatResponse:
+    """一次模型调用的解析结果（不含任何凭证）。"""
+
+    content: str | None = None
+    tool_calls: list[dict[str, Any]] = field(default_factory=list)
+
+    @property
+    def has_tool_calls(self) -> bool:
+        return bool(self.tool_calls)
+
+
+class OpenAICompatibleClient:
+    """OpenAI 兼容 Chat Completions 客户端。
+
+    ``transport`` 仅供测试注入 ``httpx.MockTransport``；生产不传。
+    """
+
+    def __init__(
+        self,
+        api_key: str,
+        base_url: str | None = None,
+        model: str | None = None,
+        timeout: float = REQUEST_TIMEOUT_SECONDS,
+        transport: httpx.BaseTransport | None = None,
+    ) -> None:
+        if not (api_key or "").strip():
+            raise ValueError("调用模型需要先配置模型 Key")
+        self._api_key = api_key.strip()
+        self.base_url = (base_url or default_base_url()).rstrip("/")
+        self.model = (model or default_model()).strip()
+        self.timeout = httpx.Timeout(timeout)
+        # 不继承进程代理环境变量：沙箱 no_proxy 含 httpx 无法解析的
+        # IPv6 写法时默认 Client() 会直接崩溃；模型直连不需要它。
+        self._client = httpx.Client(timeout=self.timeout, transport=transport, trust_env=False)
+
+    def chat(
+        self,
+        messages: list[dict[str, Any]],
+        tools: list[dict[str, Any]] | None = None,
+    ) -> ChatResponse:
+        """发送一次 Chat Completions 请求并解析文本 / tool_calls。"""
+        payload: dict[str, Any] = {"model": self.model, "messages": messages}
+        if tools:
+            payload["tools"] = tools
+            payload["tool_choice"] = "auto"
+        try:
+            response = self._client.post(
+                f"{self.base_url}/chat/completions",
+                json=payload,
+                headers={
+                    "Authorization": f"Bearer {self._api_key}",
+                    "Content-Type": "application/json",
+                },
+            )
+            response.raise_for_status()
+        except httpx.TimeoutException as exc:
+            logger.warning("模型请求超时（%s 秒）", REQUEST_TIMEOUT_SECONDS)
+            raise ModelClientError(
+                f"模型请求超时（{REQUEST_TIMEOUT_SECONDS:.0f} 秒），请稍后重试或检查模型服务"
+            ) from exc
+        except httpx.HTTPStatusError as exc:
+            logger.warning("模型请求失败：HTTP %s", exc.response.status_code)
+            raise ModelClientError(
+                f"模型请求失败：HTTP {exc.response.status_code}，请检查 base_url / 模型名 / Key 是否正确"
+            ) from exc
+        except httpx.HTTPError as exc:
+            logger.warning("模型请求失败：%s", type(exc).__name__)
+            raise ModelClientError(f"模型请求失败：{redact_text(str(exc)) or '网络错误'}") from exc
+        try:
+            body = response.json()
+            message = body["choices"][0]["message"]
+        except (ValueError, KeyError, IndexError, TypeError) as exc:
+            raise ModelClientError("模型返回无法解析，请检查 base_url 是否为 OpenAI 兼容服务") from exc
+        tool_calls: list[dict[str, Any]] = []
+        for call in message.get("tool_calls") or []:
+            function = call.get("function") or {}
+            raw_args = function.get("arguments") or "{}"
+            try:
+                arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
+            except json.JSONDecodeError:
+                arguments = {}
+            if not isinstance(arguments, dict):
+                arguments = {}
+            tool_calls.append(
+                {
+                    "id": str(call.get("id") or ""),
+                    "name": str(function.get("name") or ""),
+                    # 入参先脱敏再向上传递，日志与落盘都不见明文敏感值。
+                    "arguments": redact_dict(arguments),
+                }
+            )
+        content = message.get("content")
+        if content is not None and not isinstance(content, str):
+            content = json.dumps(content, ensure_ascii=False, default=str)
+        return ChatResponse(content=content, tool_calls=tool_calls)
+
+    def close(self) -> None:
+        self._client.close()
diff --git a/qaw/interfaces/assistant/key_store.py b/qaw/interfaces/assistant/key_store.py
new file mode 100644
index 0000000..1fc43ba
--- /dev/null
+++ b/qaw/interfaces/assistant/key_store.py
@@ -0,0 +1,102 @@
+"""模型 Key 配置：只存 instance/keys/ 下文件（0600）或环境变量。
+
+- 绝不存库、不进日志；读取与展示一律经掩码或 ``qaw.core.redact``。
+- 优先级：环境变量 ``QAW_MODEL_API_KEY``（回落 ``OPENAI_API_KEY``）
+  高于 Key 文件；文件默认名为 ``model.key``。
+- 掩码格式示例：``sk-****1234``（前 3 位 + ``****`` + 后 4 位）。
+"""
+
+from __future__ import annotations
+
+import os
+from pathlib import Path
+
+from qaw.config import WorkbenchConfig
+
+DEFAULT_KEY_NAME = "model"
+ENV_KEY_VARS = ("QAW_MODEL_API_KEY", "OPENAI_API_KEY")
+
+
+def key_file_path(config: WorkbenchConfig, name: str = DEFAULT_KEY_NAME) -> Path:
+    """Key 文件路径（文件名只允许安全字符，防止路径穿越）。"""
+    safe = "".join(ch for ch in name if ch.isalnum() or ch in ("-", "_")) or DEFAULT_KEY_NAME
+    return config.keys_dir / f"{safe}.key"
+
+
+def mask_api_key(api_key: str | None) -> str:
+    """掩码展示 Key；空 Key 返回空串，短 Key 全掩码。"""
+    if not api_key:
+        return ""
+    key = str(api_key).strip()
+    if len(key) <= 8:
+        return "****"
+    return f"{key[:3]}****{key[-4:]}"
+
+
+def load_api_key(
+    config: WorkbenchConfig,
+    name: str = DEFAULT_KEY_NAME,
+    env: dict[str, str] | None = None,
+) -> str | None:
+    """读 Key：先环境变量，后 Key 文件；都没有返回 None（不抛异常）。"""
+    environ = os.environ if env is None else env
+    for var in ENV_KEY_VARS:
+        value = (environ.get(var) or "").strip()
+        if value:
+            return value
+    path = key_file_path(config, name)
+    try:
+        value = path.read_text(encoding="utf-8").strip()
+    except OSError:
+        return None
+    return value or None
+
+
+def key_source(
+    config: WorkbenchConfig,
+    name: str = DEFAULT_KEY_NAME,
+    env: dict[str, str] | None = None,
+) -> str | None:
+    """Key 来源：``env`` / ``file`` / ``None``。"""
+    environ = os.environ if env is None else env
+    for var in ENV_KEY_VARS:
+        if (environ.get(var) or "").strip():
+            return "env"
+    return "file" if key_file_path(config, name).is_file() else None
+
+
+def key_status(
+    config: WorkbenchConfig,
+    name: str = DEFAULT_KEY_NAME,
+    env: dict[str, str] | None = None,
+) -> dict[str, str | bool | None]:
+    """Key 配置状态（只含掩码，永不含明文）。"""
+    api_key = load_api_key(config, name, env=env)
+    return {
+        "configured": api_key is not None,
+        "source": key_source(config, name, env=env),
+        "masked": mask_api_key(api_key) if api_key else None,
+        "key_file": str(key_file_path(config, name)),
+    }
+
+
+def save_api_key(
+    config: WorkbenchConfig,
+    api_key: str,
+    name: str = DEFAULT_KEY_NAME,
+) -> Path:
+    """把 Key 写进 instance/keys/ 下文件，权限 0600，目录 0700。
+
+    调用方不得记录 ``api_key`` 明文；返回值只是路径。
+    """
+    key = str(api_key).strip()
+    if not key:
+        raise ValueError("模型 Key 不能为空")
+    config.ensure_dirs()
+    path = key_file_path(config, name)
+    path.write_text(key + "\n", encoding="utf-8")
+    try:
+        os.chmod(path, 0o600)
+    except OSError:
+        pass
+    return path
diff --git a/qaw/interfaces/assistant/service.py b/qaw/interfaces/assistant/service.py
new file mode 100644
index 0000000..14e8311
--- /dev/null
+++ b/qaw/interfaces/assistant/service.py
@@ -0,0 +1,329 @@
+"""Tool Calling 执行循环（Service First：Web 路由只做薄转发）。
+
+硬性约束：
+- ``MAX_STEPS = 8``：工具调用总步数硬上限，达到即停止；
+- 同一工具 + 同一参数连续调用失败 2 次即中断，并返回中文原因说明；
+- 每步记录工具名、入参、出参（全部经 ``redact_dict`` 脱敏后）。
+"""
+
+from __future__ import annotations
+
+import json
+import logging
+from dataclasses import dataclass, field
+from typing import Any
+
+from qaw.core.redact import redact_dict
+
+from .client import ChatResponse, ModelClientError
+from .tool_registry import call_tool, to_openai_tools
+
+logger = logging.getLogger(__name__)
+
+#: 工具调用总步数硬上限。
+MAX_STEPS = 8
+
+#: 同一工具 + 同一参数连续失败达到该次数即中断。
+MAX_CONSECUTIVE_FAILURES = 2
+
+NO_API_KEY_MESSAGE = (
+    "未配置模型，不可用。请先在实例目录 instance/keys/ 下配置模型 Key 文件，"
+    "或设置环境变量 QAW_MODEL_API_KEY，再回来对话。"
+)
+
+SYSTEM_PROMPT = (
+    "你是 QAWorkbench 测试工作台的内嵌 AI 助手，只会中文回答。"
+    "你只能通过提供的窄口工具查询项目、用例、接口、Recipe 与执行结果，"
+    "或提交草案、创建缺陷草稿；没有通用文件读写与 shell 工具，"
+    "不要声称能直接读写仓库文件。先调用 list_projects 获取 project_id，"
+    "写草案前必须先调用 list_capabilities 查询已有能力签名。"
+    "执行类工具只负责入队，用 get_run_result 查询结果；"
+    "正式落盘前必须经过草案门禁与人工确认。"
+)
+
+
+@dataclass
+class StepRecord:
+    """单步工具调用记录（入参 / 出参已脱敏）。"""
+
+    step: int
+    tool_name: str
+    arguments: dict[str, Any]
+    result: dict[str, Any]
+    ok: bool
+    call_id: str = ""
+
+    def to_dict(self) -> dict[str, Any]:
+        return {
+            "step": self.step,
+            "tool_name": self.tool_name,
+            "arguments": redact_dict(self.arguments),
+            "result": redact_dict(self.result),
+            "ok": self.ok,
+            "call_id": self.call_id,
+        }
+
+
+@dataclass
+class ChatResult:
+    """一次对话轮次的执行结果。"""
+
+    reply: str
+    steps: list[StepRecord] = field(default_factory=list)
+    stopped_reason: str | None = None
+    steps_used: int = 0
+
+    @property
+    def interrupted(self) -> bool:
+        return self.stopped_reason is not None
+
+    def to_message(self) -> dict[str, Any]:
+        """转成可落盘的助手消息（已脱敏，含工具调用明细与跳转链接）。"""
+        return {
+            "role": "assistant",
+            "content": self.reply,
+            "tool_calls": [step.to_dict() for step in self.steps],
+            "links": find_result_links(self.steps),
+            "stopped_reason": self.stopped_reason,
+        }
+
+
+def _canonical_arguments(arguments: dict[str, Any]) -> str:
+    return json.dumps(redact_dict(arguments), ensure_ascii=False, sort_keys=True, default=str)
+
+
+def run_chat(
+    client: Any | None,
+    user_message: str,
+    history: list[dict[str, Any]] | None = None,
+    max_steps: int = MAX_STEPS,
+    system_prompt: str = SYSTEM_PROMPT,
+) -> ChatResult:
+    """执行一轮带工具调用的对话。
+
+    ``client`` 须提供 ``chat(messages, tools) -> ChatResponse``；传 ``None``
+    表示未配置模型，直接返回“未配置模型，不可用”，不伪装能聊天。
+    ``history`` 为 OpenAI 格式的历史消息（见 ``stored_to_model_messages``）。
+    """
+    if client is None:
+        return ChatResult(reply=NO_API_KEY_MESSAGE, stopped_reason="no_api_key")
+    max_steps = min(max_steps, MAX_STEPS)
+    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
+    messages.extend(history or [])
+    messages.append({"role": "user", "content": user_message})
+
+    steps: list[StepRecord] = []
+    consecutive_key: tuple[str, str] | None = None
+    consecutive_failures = 0
+    tools = to_openai_tools()
+
+    while len(steps) < max_steps:
+        try:
+            response: ChatResponse = client.chat(messages, tools)
+        except ModelClientError as exc:
+            logger.warning("模型请求失败，已停止本轮对话")
+            return ChatResult(
+                reply=f"模型请求失败：{exc}，已停止本次对话，请稍后重试。",
+                steps=steps,
+                stopped_reason="model_error",
+                steps_used=len(steps),
+            )
+        except Exception as exc:  # noqa: BLE001 - 模型层异常一律转中文停止原因
+            logger.warning("模型请求异常：%s", type(exc).__name__)
+            return ChatResult(
+                reply=f"模型请求失败：{exc}，已停止本次对话，请稍后重试。",
+                steps=steps,
+                stopped_reason="model_error",
+                steps_used=len(steps),
+            )
+        if not response.has_tool_calls:
+            content = (response.content or "").strip()
+            if not content:
+                content = "模型没有返回任何内容，请换一种问法重试。"
+            messages.append({"role": "assistant", "content": content})
+            return ChatResult(
+                reply=content,
+                steps=steps,
+                stopped_reason=None,
+                steps_used=len(steps),
+            )
+
+        messages.append(
+            {
+                "role": "assistant",
+                "content": response.content,
+                "tool_calls": [
+                    {
+                        "id": call.get("id") or f"call-{len(steps) + i + 1}",
+                        "type": "function",
+                        "function": {
+                            "name": call.get("name") or "",
+                            "arguments": json.dumps(
+                                call.get("arguments") or {}, ensure_ascii=False, default=str
+                            ),
+                        },
+                    }
+                    for i, call in enumerate(response.tool_calls)
+                ],
+            }
+        )
+        interrupted_reason: str | None = None
+        for call in response.tool_calls:
+            if len(steps) >= max_steps:
+                break
+            tool_name = str(call.get("name") or "")
+            arguments = dict(call.get("arguments") or {})
+            result = call_tool(tool_name, arguments)
+            redacted_args = redact_dict(arguments)
+            redacted_result = redact_dict(result)
+            ok = bool(result.get("ok"))
+            record = StepRecord(
+                step=len(steps) + 1,
+                tool_name=tool_name,
+                arguments=redacted_args,
+                result=redacted_result,
+                ok=ok,
+                call_id=str(call.get("id") or ""),
+            )
+            steps.append(record)
+            key = (tool_name, _canonical_arguments(arguments))
+            if ok:
+                consecutive_key = None
+                consecutive_failures = 0
+            else:
+                consecutive_failures = consecutive_failures + 1 if key == consecutive_key else 1
+                consecutive_key = key
+                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
+                    error_message = ""
+                    if isinstance(redacted_result.get("error"), dict):
+                        error_message = str(redacted_result["error"].get("message") or "")
+                    interrupted_reason = (
+                        f"工具 {tool_name} 使用相同参数连续调用失败 "
+                        f"{MAX_CONSECUTIVE_FAILURES} 次，已中断本次对话"
+                        + (f"，原因：{error_message}" if error_message else "。")
+                        + "请检查参数或换一种问法重试。"
+                    )
+                    break
+            messages.append(
+                {
+                    "role": "tool",
+                    "tool_call_id": record.call_id,
+                    "content": json.dumps(redacted_result, ensure_ascii=False, default=str),
+                }
+            )
+        if interrupted_reason is not None:
+            return ChatResult(
+                reply=interrupted_reason,
+                steps=steps,
+                stopped_reason="repeated_tool_failure",
+                steps_used=len(steps),
+            )
+        if len(steps) >= max_steps:
+            return ChatResult(
+                reply=(
+                    f"已达到最大步数（{MAX_STEPS} 步），停止继续调用工具。"
+                    "请缩小问题范围，或先查看已执行的工具结果后再继续提问。"
+                ),
+                steps=steps,
+                stopped_reason="max_steps",
+                steps_used=len(steps),
+            )
+    return ChatResult(
+        reply=(
+            f"已达到最大步数（{MAX_STEPS} 步），停止继续调用工具。"
+            "请缩小问题范围，或先查看已执行的工具结果后再继续提问。"
+        ),
+        steps=steps,
+        stopped_reason="max_steps",
+        steps_used=len(steps),
+    )
+
+
+def stored_to_model_messages(stored: list[dict[str, Any]]) -> list[dict[str, Any]]:
+    """把落盘的展示型会话消息转回 OpenAI 格式的历史消息。"""
+    messages: list[dict[str, Any]] = []
+    for item in stored:
+        role = str(item.get("role") or "")
+        if role == "user":
+            messages.append({"role": "user", "content": str(item.get("content") or "")})
+        elif role == "assistant":
+            tool_calls = item.get("tool_calls") or []
+            if not tool_calls:
+                messages.append({"role": "assistant", "content": str(item.get("content") or "")})
+                continue
+            openai_calls: list[dict[str, Any]] = []
+            tool_messages: list[dict[str, Any]] = []
+            for index, call in enumerate(tool_calls):
+                call_id = str(call.get("call_id") or f"call-{index + 1}")
+                openai_calls.append(
+                    {
+                        "id": call_id,
+                        "type": "function",
+                        "function": {
+                            "name": str(call.get("tool_name") or ""),
+                            "arguments": json.dumps(
+                                call.get("arguments") or {}, ensure_ascii=False, default=str
+                            ),
+                        },
+                    }
+                )
+                tool_messages.append(
+                    {
+                        "role": "tool",
+                        "tool_call_id": call_id,
+                        "content": json.dumps(
+                            call.get("result") or {}, ensure_ascii=False, default=str
+                        ),
+                    }
+                )
+            messages.append(
+                {
+                    "role": "assistant",
+                    "content": str(item.get("content") or "") or None,
+                    "tool_calls": openai_calls,
+                }
+            )
+            messages.extend(tool_messages)
+    return messages
+
+
+_DRAFT_TOOLS = {"submit_draft", "render_and_check_draft", "create_defect_draft"}
+_RUN_TOOLS = {"run_recipe", "run_pytest_scope", "get_run_result"}
+
+
+def find_result_links(steps: list[StepRecord]) -> list[dict[str, str]]:
+    """从工具执行结果里提取草案 / 执行记录跳转链接（去重、保序）。"""
+    links: list[dict[str, str]] = []
+    seen: set[tuple[str, str]] = set()
+
+    def _add(kind: str, item_id: str) -> None:
+        item_id = str(item_id or "").strip()
+        if not item_id or (kind, item_id) in seen:
+            return
+        seen.add((kind, item_id))
+        url = f"/drafts/{item_id}" if kind == "draft" else f"/runs/{item_id}"
+        links.append({"kind": kind, "id": item_id, "url": url})
+
+    def _walk(value: Any) -> None:
+        if isinstance(value, dict):
+            draft_id = value.get("draft_id")
+            if isinstance(draft_id, str):
+                _add("draft", draft_id)
+            run_id = value.get("run_id")
+            if isinstance(run_id, str):
+                _add("run", run_id)
+            for item in value.values():
+                _walk(item)
+        elif isinstance(value, list):
+            for item in value:
+                _walk(item)
+
+    for step in steps:
+        _walk(step.result)
+        data = step.result.get("data") if isinstance(step.result, dict) else None
+        if isinstance(data, dict) and isinstance(data.get("id"), str):
+            if step.tool_name in _DRAFT_TOOLS:
+                _add("draft", data["id"])
+            elif step.tool_name in _RUN_TOOLS:
+                _add("run", data["id"])
+    return links
diff --git a/qaw/interfaces/assistant/store.py b/qaw/interfaces/assistant/store.py
new file mode 100644
index 0000000..06b6228
--- /dev/null
+++ b/qaw/interfaces/assistant/store.py
@@ -0,0 +1,139 @@
+"""聊天记录落盘：instance/chat/ 下按会话存 JSON 文件，不建表。
+
+会话 ID 为 uuid；每条消息含 role / content / tool_calls（脱敏后）。
+文件权限 0600，目录随 ``WorkbenchConfig.ensure_dirs`` 之外按需创建。
+"""
+
+from __future__ import annotations
+
+import json
+import os
+import re
+import uuid
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+from qaw.config import WorkbenchConfig
+from qaw.core.redact import redact_dict
+
+_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
+
+
+def chat_dir(config: WorkbenchConfig) -> Path:
+    """聊天记录目录：instance/chat/。"""
+    return config.data_dir / "chat"
+
+
+def new_session_id() -> str:
+    """生成会话 ID（uuid hex）。"""
+    return uuid.uuid4().hex
+
+
+def validate_session_id(session_id: str) -> str:
+    """校验会话 ID，只允许安全字符，防路径穿越。"""
+    value = (session_id or "").strip()
+    if not _SESSION_ID_RE.match(value):
+        raise ValueError(f"无效的会话 ID：{session_id!r}")
+    return value
+
+
+def session_path(config: WorkbenchConfig, session_id: str) -> Path:
+    return chat_dir(config) / f"{validate_session_id(session_id)}.json"
+
+
+def _now_iso() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def load_session(config: WorkbenchConfig, session_id: str) -> dict[str, Any]:
+    """读会话；不存在返回空会话骨架（不抛异常）。"""
+    path = session_path(config, session_id)
+    try:
+        data = json.loads(path.read_text(encoding="utf-8"))
+    except (OSError, json.JSONDecodeError):
+        return {
+            "session_id": validate_session_id(session_id),
+            "messages": [],
+            "created_at": _now_iso(),
+            "updated_at": _now_iso(),
+        }
+    if not isinstance(data, dict):
+        return {
+            "session_id": validate_session_id(session_id),
+            "messages": [],
+            "created_at": _now_iso(),
+            "updated_at": _now_iso(),
+        }
+    data.setdefault("session_id", validate_session_id(session_id))
+    data.setdefault("messages", [])
+    data.setdefault("created_at", _now_iso())
+    data.setdefault("updated_at", _now_iso())
+    return data
+
+
+def save_session(
+    config: WorkbenchConfig,
+    session_id: str,
+    messages: list[dict[str, Any]],
+) -> Path:
+    """保存会话消息（写入前一律脱敏），文件权限 0600。"""
+    directory = chat_dir(config)
+    directory.mkdir(parents=True, exist_ok=True)
+    existing = load_session(config, session_id)
+    payload = {
+        "session_id": validate_session_id(session_id),
+        "messages": redact_dict(messages),
+        "created_at": existing.get("created_at") or _now_iso(),
+        "updated_at": _now_iso(),
+    }
+    path = session_path(config, session_id)
+    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
+    try:
+        os.chmod(path, 0o600)
+    except OSError:
+        pass
+    return path
+
+
+def append_message(
+    config: WorkbenchConfig,
+    session_id: str,
+    message: dict[str, Any],
+) -> Path:
+    """向会话追加一条消息并落盘（追加内容先脱敏）。"""
+    session = load_session(config, session_id)
+    messages = list(session.get("messages") or [])
+    messages.append(redact_dict(message))
+    return save_session(config, session_id, messages)
+
+
+def list_sessions(config: WorkbenchConfig) -> list[dict[str, Any]]:
+    """列出已有会话（ID、首条用户消息预览、消息数、更新时间，按更新倒序）。"""
+    directory = chat_dir(config)
+    if not directory.is_dir():
+        return []
+    sessions: list[dict[str, Any]] = []
+    for path in sorted(directory.glob("*.json")):
+        try:
+            data = json.loads(path.read_text(encoding="utf-8"))
+        except (OSError, json.JSONDecodeError):
+            continue
+        if not isinstance(data, dict):
+            continue
+        messages = data.get("messages") or []
+        preview = ""
+        for item in messages:
+            if isinstance(item, dict) and item.get("role") == "user":
+                preview = str(item.get("content") or "")[:60]
+                break
+        sessions.append(
+            {
+                "session_id": str(data.get("session_id") or path.stem),
+                "preview": preview,
+                "message_count": len(messages),
+                "updated_at": str(data.get("updated_at") or ""),
+            }
+        )
+    sessions.sort(key=lambda item: item["updated_at"], reverse=True)
+    return sessions
diff --git a/qaw/interfaces/assistant/tool_registry.py b/qaw/interfaces/assistant/tool_registry.py
new file mode 100644
index 0000000..a5abefd
--- /dev/null
+++ b/qaw/interfaces/assistant/tool_registry.py
@@ -0,0 +1,533 @@
+"""窄口工具注册表：MCP 与 Web 内嵌 AI 助手共用的唯一工具定义来源。
+
+单一事实来源：17 个工具函数的实现（签名、中文 docstring、底层调用）
+只定义在这里。``qaw/interfaces/mcp/server.py`` 只做薄注册（把这里的函数
+挂到 FastMCP 上），助手经 ``call_tool`` / ``to_openai_tools`` 调用同一套
+函数、同一份 JSON Schema 定义，不存在第二份复制粘贴的定义。
+
+权限级别：
+- ``read``：只读查询，不改任何状态；
+- ``exec_test``：触发索引同步 / 入队执行 / 渲染检查（只入队或只预览，
+  不直接写目标仓库）；
+- ``write_repo``：提交草案 / 缺陷草稿 / 知识库条目（写库内记录，正式
+  落盘仍走草案状态机与人工确认）。
+
+本模块不依赖 ``mcp`` 包，也不提供任何通用文件读写 / shell 工具。
+"""
+
+from __future__ import annotations
+
+import inspect
+import sqlite3
+import typing
+from collections.abc import Callable, Iterator
+from contextlib import contextmanager
+from dataclasses import dataclass, field
+from typing import Any, get_args, get_origin
+
+from pydantic import BaseModel
+
+from qaw.config import WorkbenchConfig
+from qaw.core import (
+    QawError,
+    apifox_service,
+    catalog_service,
+    defect_service,
+    draft_service,
+    knowledge_service,
+    project_service,
+    recipe_service,
+    runner_service,
+)
+from qaw.db import connect, init_db
+
+# ---------------------------------------------------------------------------
+# 工具实现：与原 MCP server.py 完全一致的行为（信封、错误结构不变）
+# ---------------------------------------------------------------------------
+
+
+@contextmanager
+def _db() -> Iterator[sqlite3.Connection]:
+    cfg = WorkbenchConfig.from_env()
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        yield conn
+    finally:
+        conn.close()
+
+
+def _jsonable(value: Any) -> Any:
+    if isinstance(value, BaseModel):
+        return value.model_dump(mode="json")
+    if isinstance(value, list):
+        return [_jsonable(item) for item in value]
+    if isinstance(value, dict):
+        return {key: _jsonable(item) for key, item in value.items()}
+    return value
+
+
+def _execute(action: Callable[[sqlite3.Connection], Any]) -> dict[str, Any]:
+    try:
+        with _db() as conn:
+            data = action(conn)
+        return {"ok": True, "data": _jsonable(data)}
+    except QawError as exc:
+        return {"ok": False, "error": exc.to_dict()}
+    except NotImplementedError as exc:
+        return {
+            "ok": False,
+            "error": {
+                "code": "NOT_IMPLEMENTED",
+                "message": f"该能力尚未实现（相关泳道仍在开发中）：{exc}",
+                "details": {},
+            },
+        }
+    except Exception as exc:  # noqa: BLE001 - 工具必须返回结构化错误而非崩溃
+        return {
+            "ok": False,
+            "error": {
+                "code": "INTERNAL_ERROR",
+                "message": f"内部错误：{exc}",
+                "details": {"type": type(exc).__name__},
+            },
+        }
+
+
+def list_projects() -> dict[str, Any]:
+    """列出已挂载项目及允许环境。"""
+    return _execute(lambda conn: project_service.list_projects(conn))
+
+
+def sync_project_index(project_id: str, full: bool = False) -> dict[str, Any]:
+    """增量或全量扫描项目 pytest 用例与能力目录。"""
+    return _execute(
+        lambda conn: catalog_service.sync_project_index(conn, project_id, full=full)
+    )
+
+
+def search_cases(
+    project_id: str,
+    q: str = "",
+    module: str = "",
+    marker: str = "",
+    status: str = "",
+    limit: int = 50,
+    offset: int = 0,
+) -> dict[str, Any]:
+    """按关键词、模块、marker 或执行状态检索用例语义卡片。"""
+    return _execute(
+        lambda conn: catalog_service.search_cases(
+            conn,
+            project_id,
+            q=q,
+            module=module,
+            marker=marker,
+            status=status,
+            limit=limit,
+            offset=offset,
+        )
+    )
+
+
+def get_case_detail(project_id: str, case_id: str) -> dict[str, Any]:
+    """读取单条用例的语义卡片与精简源码片段。"""
+    return _execute(lambda conn: catalog_service.get_case_detail(conn, project_id, case_id))
+
+
+def search_endpoints(
+    project_id: str,
+    q: str = "",
+    folder: str = "",
+    change_status: str = "",
+) -> dict[str, Any]:
+    """按路径/目录/变更状态（added/modified）检索接口。"""
+    return _execute(
+        lambda conn: apifox_service.search_endpoints(
+            conn,
+            project_id,
+            q=q,
+            folder=folder,
+            change_status=change_status,
+        )
+    )
+
+
+def get_endpoint_schema(project_id: str, endpoint_id: str) -> dict[str, Any]:
+    """获取单个接口展开 $ref 后的请求/响应 Schema 与必填字段。"""
+    return _execute(
+        lambda conn: apifox_service.get_endpoint_schema(conn, project_id, endpoint_id)
+    )
+
+
+def get_api_coverage_gaps(project_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
+    """返回未覆盖或已变更待补测的接口列表。"""
+    return _execute(
+        lambda conn: apifox_service.get_coverage_gaps(conn, project_id, snapshot_id)
+    )
+
+
+def list_capabilities(project_id: str, q: str = "", kind: str = "") -> dict[str, Any]:
+    """查询项目已有 Service/Helper/Fixture 签名（写草案前必调）。"""
+    return _execute(
+        lambda conn: catalog_service.list_capabilities(conn, project_id, q=q, kind=kind)
+    )
+
+
+def list_recipes(project_id: str, category: str = "") -> dict[str, Any]:
+    """查询可用造数与工具脚本列表及其参数 Schema。"""
+    return _execute(
+        lambda conn: recipe_service.list_recipes(conn, project_id, category=category)
+    )
+
+
+def run_recipe(
+    project_id: str,
+    recipe_id: str,
+    env: str,
+    params: dict[str, Any] | None = None,
+    confirmed: bool = False,
+    operator: str = "mcp",
+) -> dict[str, Any]:
+    """校验参数与环境白名单后入队执行 Recipe，返回 run_id。"""
+    return _execute(
+        lambda conn: runner_service.enqueue_recipe_run(
+            conn,
+            project_id,
+            recipe_id=recipe_id,
+            env=env,
+            params=params or {},
+            operator=operator,
+            confirmed=confirmed,
+        )
+    )
+
+
+def run_pytest_scope(
+    project_id: str,
+    env: str,
+    targets: list[str],
+    markers: str = "",
+    operator: str = "mcp",
+) -> dict[str, Any]:
+    """按安全环境规则入队执行指定用例/目录/套件，返回 run_id。"""
+    return _execute(
+        lambda conn: runner_service.enqueue_pytest_run(
+            conn,
+            project_id,
+            env=env,
+            targets=targets,
+            markers=markers,
+            operator=operator,
+        )
+    )
+
+
+def get_run_result(run_id: str) -> dict[str, Any]:
+    """读取执行摘要、失败断言与脱敏 HTTP 轨迹。"""
+    return _execute(lambda conn: runner_service.get_run(conn, run_id))
+
+
+def submit_draft(
+    project_id: str,
+    draft_type: str,
+    spec: dict[str, Any],
+    created_by: str = "mcp",
+) -> dict[str, Any]:
+    """提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果。"""
+    return _execute(
+        lambda conn: draft_service.submit_draft(
+            conn,
+            project_id,
+            draft_type=draft_type,
+            spec=spec,
+            created_by=created_by,
+        )
+    )
+
+
+def render_and_check_draft(
+    draft_id: str,
+    run_smoke: bool = False,
+    env: str = "",
+) -> dict[str, Any]:
+    """触发模板渲染与 4 道质量门禁检查（仅预览，不改原仓库）。"""
+    return _execute(
+        lambda conn: draft_service.render_and_check_draft(
+            conn,
+            draft_id,
+            run_smoke=run_smoke,
+            env=env,
+        )
+    )
+
+
+def create_defect_draft(
+    project_id: str,
+    run_id: str,
+    nodeid: str,
+    title: str = "",
+    operator: str = "mcp",
+) -> dict[str, Any]:
+    """基于失败 run_id 自动组装带证据的缺陷草稿与回归建议。"""
+    return _execute(
+        lambda conn: defect_service.create_defect_from_run(
+            conn,
+            project_id,
+            run_id=run_id,
+            nodeid=nodeid,
+            title=title,
+            operator=operator,
+        )
+    )
+
+
+def query_knowledge(project_id: str, q: str = "", topic: str = "") -> dict[str, Any]:
+    """查询 .qa/ 跨会话知识库条目。"""
+    return _execute(
+        lambda conn: knowledge_service.query_knowledge(conn, project_id, q=q, topic=topic)
+    )
+
+
+def save_knowledge(
+    project_id: str,
+    topic: str,
+    title: str,
+    content_md: str,
+    tags: list[str],
+    verified_by: str,
+) -> dict[str, Any]:
+    """新增或更新一条经复核的跨会话知识库条目。"""
+    return _execute(
+        lambda conn: knowledge_service.save_knowledge(
+            conn,
+            project_id,
+            topic=topic,
+            title=title,
+            content_md=content_md,
+            tags=tags,
+            verified_by=verified_by,
+        )
+    )
+
+
+# ---------------------------------------------------------------------------
+# 注册表：工具名 / 中文描述 / JSON Schema / 权限级别
+# ---------------------------------------------------------------------------
+
+TOOL_NAMES = (
+    "list_projects",
+    "sync_project_index",
+    "search_cases",
+    "get_case_detail",
+    "search_endpoints",
+    "get_endpoint_schema",
+    "get_api_coverage_gaps",
+    "list_capabilities",
+    "list_recipes",
+    "run_recipe",
+    "run_pytest_scope",
+    "get_run_result",
+    "submit_draft",
+    "render_and_check_draft",
+    "create_defect_draft",
+    "query_knowledge",
+    "save_knowledge",
+)
+
+PERMISSIONS: dict[str, str] = {
+    "list_projects": "read",
+    "sync_project_index": "exec_test",
+    "search_cases": "read",
+    "get_case_detail": "read",
+    "search_endpoints": "read",
+    "get_endpoint_schema": "read",
+    "get_api_coverage_gaps": "read",
+    "list_capabilities": "read",
+    "list_recipes": "read",
+    "run_recipe": "exec_test",
+    "run_pytest_scope": "exec_test",
+    "get_run_result": "read",
+    "submit_draft": "write_repo",
+    "render_and_check_draft": "exec_test",
+    "create_defect_draft": "write_repo",
+    "query_knowledge": "read",
+    "save_knowledge": "write_repo",
+}
+
+PERMISSION_LEVELS = ("read", "exec_test", "write_repo")
+
+#: 明确禁止的通用工具名：注册表永远不得出现文件读写 / shell 执行类工具。
+FORBIDDEN_TOOL_NAMES = frozenset(
+    {
+        "read_file",
+        "write_file",
+        "edit_file",
+        "delete_file",
+        "list_files",
+        "run_bash",
+        "run_shell",
+        "exec",
+        "execute_command",
+        "shell",
+        "bash",
+    }
+)
+
+_TOOL_FUNCS: dict[str, Callable[..., dict[str, Any]]] = {
+    name: globals()[name] for name in TOOL_NAMES
+}
+
+
+def _annotation_to_schema(annotation: Any) -> dict[str, Any]:
+    """把函数参数注解转成 JSON Schema 片段（定义由签名派生，不手写第二份）。"""
+    if annotation is inspect.Parameter.empty or annotation is Any:
+        return {}
+    origin = get_origin(annotation)
+    if origin is typing.Union:
+        args = [a for a in get_args(annotation) if a is not type(None)]
+        if len(args) == 1:
+            return _annotation_to_schema(args[0])
+        return {"anyOf": [_annotation_to_schema(a) for a in args]}
+    if annotation is str:
+        return {"type": "string"}
+    if annotation is int:
+        return {"type": "integer"}
+    if annotation is float:
+        return {"type": "number"}
+    if annotation is bool:
+        return {"type": "boolean"}
+    if origin in (list, tuple):
+        items = get_args(annotation)
+        schema: dict[str, Any] = {"type": "array"}
+        if items:
+            schema["items"] = _annotation_to_schema(items[0])
+        return schema
+    if origin is dict:
+        return {"type": "object"}
+    if annotation is dict:
+        return {"type": "object"}
+    return {}
+
+
+def _parameters_schema(func: Callable[..., Any]) -> dict[str, Any]:
+    """从函数签名派生 OpenAI function-calling 参数 Schema。"""
+    try:
+        hints = typing.get_type_hints(func)
+    except Exception:  # noqa: BLE001 - 注解解析失败时退回空 Schema 描述
+        hints = {}
+    properties: dict[str, Any] = {}
+    required: list[str] = []
+    for param in inspect.signature(func).parameters.values():
+        if param.name in {"self", "cls"}:
+            continue
+        schema = _annotation_to_schema(hints.get(param.name, param.annotation))
+        if param.default is not inspect.Parameter.empty:
+            schema["default"] = param.default
+        else:
+            required.append(param.name)
+        properties[param.name] = schema
+    return {"type": "object", "properties": properties, "required": required}
+
+
+@dataclass(frozen=True)
+class ToolDefinition:
+    """单个窄口工具的注册信息。"""
+
+    name: str
+    description: str
+    parameters: dict[str, Any]
+    permission: str
+    func: Callable[..., dict[str, Any]] = field(repr=False)
+
+    def to_openai_tool(self) -> dict[str, Any]:
+        return {
+            "type": "function",
+            "function": {
+                "name": self.name,
+                "description": self.description,
+                "parameters": self.parameters,
+            },
+        }
+
+
+def _build_registry() -> dict[str, ToolDefinition]:
+    registry: dict[str, ToolDefinition] = {}
+    for name in TOOL_NAMES:
+        func = _TOOL_FUNCS[name]
+        registry[name] = ToolDefinition(
+            name=name,
+            description=(inspect.getdoc(func) or "").strip(),
+            parameters=_parameters_schema(func),
+            permission=PERMISSIONS[name],
+            func=func,
+        )
+    return registry
+
+
+REGISTRY: dict[str, ToolDefinition] = _build_registry()
+
+
+def get_tool(name: str) -> ToolDefinition | None:
+    """按名取工具定义，未注册返回 None。"""
+    return REGISTRY.get(name)
+
+
+def list_tool_definitions() -> list[ToolDefinition]:
+    """按 TOOL_NAMES 顺序返回全部工具定义。"""
+    return [REGISTRY[name] for name in TOOL_NAMES]
+
+
+def to_openai_tools() -> list[dict[str, Any]]:
+    """返回 OpenAI function-calling 格式的工具列表（助手与模型交互用）。"""
+    return [definition.to_openai_tool() for definition in list_tool_definitions()]
+
+
+def call_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
+    """调用注册表中的窄口工具；未知工具或多余参数返回结构化错误，不抛异常。
+
+    只接受注册表内的工具名，天然拒绝任何通用文件读写 / shell 工具。
+    """
+    definition = REGISTRY.get(name)
+    if definition is None:
+        return {
+            "ok": False,
+            "error": {
+                "code": "UNKNOWN_TOOL",
+                "message": f"未知工具：{name}，助手只能调用注册表内的窄口工具",
+                "details": {"tool": name},
+            },
+        }
+    args = dict(arguments or {})
+    allowed = set(definition.parameters.get("properties", {}))
+    unknown = sorted(set(args) - allowed)
+    if unknown:
+        return {
+            "ok": False,
+            "error": {
+                "code": "INVALID_ARGUMENTS",
+                "message": f"工具 {name} 不支持参数：{', '.join(unknown)}",
+                "details": {"tool": name, "unknown_arguments": unknown},
+            },
+        }
+    try:
+        return definition.func(**args)
+    except TypeError as exc:
+        return {
+            "ok": False,
+            "error": {
+                "code": "INVALID_ARGUMENTS",
+                "message": f"工具 {name} 参数错误：{exc}",
+                "details": {"tool": name},
+            },
+        }
+    except Exception as exc:  # noqa: BLE001 - 工具层永不向循环抛原始异常
+        return {
+            "ok": False,
+            "error": {
+                "code": "INTERNAL_ERROR",
+                "message": f"工具 {name} 内部错误：{exc}",
+                "details": {"tool": name, "type": type(exc).__name__},
+            },
+        }
diff --git a/qaw/interfaces/cli/apifox_cli.py b/qaw/interfaces/cli/apifox_cli.py
new file mode 100644
index 0000000..2032974
--- /dev/null
+++ b/qaw/interfaces/cli/apifox_cli.py
@@ -0,0 +1,208 @@
+"""Apifox 在线同步 CLI 子应用（Phase 2B）。
+
+由总协调人在 qaw/interfaces/cli/main.py 中以
+``app.add_typer(apifox_app, name="apifox")`` 接线后生效，
+本模块不直接修改 main.py。本文件自带 _db/_emit/_handle_errors，
+与 main.py 同款模式但独立实现，避免 main.py 反向 import 时
+形成循环依赖。
+"""
+
+from __future__ import annotations
+
+import functools
+import json
+from collections.abc import Callable, Iterator
+from contextlib import contextmanager
+from typing import Annotated, Any, TypeVar, cast
+
+import typer
+from pydantic import BaseModel
+
+from qaw.config import WorkbenchConfig
+from qaw.core import VALIDATION_ERROR, QawError
+from qaw.core.apifox_service import (
+    APIFOX_DEFAULT_BASE_URL,
+    ApifoxConfigOut,
+    ApifoxSyncResult,
+    get_apifox_config,
+    save_apifox_config,
+    sync_from_apifox,
+)
+from qaw.db import connect, init_db
+
+apifox_app = typer.Typer(help="Apifox 在线同步与配置", no_args_is_help=True)
+
+JsonFlag = Annotated[bool, typer.Option("--json", help="以 JSON 格式输出")]
+
+F = TypeVar("F", bound=Callable[..., Any])
+
+
+@contextmanager
+def _db() -> Iterator[tuple[WorkbenchConfig, Any]]:
+    cfg = WorkbenchConfig.from_env()
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        yield cfg, conn
+    finally:
+        conn.close()
+
+
+def _jsonable(value: Any) -> Any:
+    if isinstance(value, BaseModel):
+        return value.model_dump(mode="json")
+    if isinstance(value, list):
+        return [_jsonable(item) for item in value]
+    if isinstance(value, dict):
+        return {key: _jsonable(item) for key, item in value.items()}
+    return value
+
+
+def _emit(value: Any, as_json: bool, human: Callable[[], None]) -> None:
+    if as_json:
+        typer.echo(json.dumps(_jsonable(value), ensure_ascii=False, indent=2))
+    else:
+        human()
+
+
+def _handle_errors(func: F) -> F:
+    @functools.wraps(func)
+    def wrapper(*args: Any, **kwargs: Any) -> Any:
+        try:
+            return func(*args, **kwargs)
+        except QawError as exc:
+            payload = {"ok": False, "error": exc.to_dict()}
+            if kwargs.get("json_output"):
+                typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
+            else:
+                typer.secho(f"[{exc.code}] {exc.message}", err=True, fg=typer.colors.RED)
+                if exc.details:
+                    typer.echo(json.dumps(exc.details, ensure_ascii=False, indent=2), err=True)
+            raise typer.Exit(code=1) from exc
+
+    return cast(F, wrapper)
+
+
+def _redacted_sync_payload(result: ApifoxSyncResult) -> dict[str, Any]:
+    """同步结果的 JSON 视图：只含 Diff 与缺口，绝不含 Token。"""
+    return _jsonable(result)
+
+
+@apifox_app.command("sync")
+@_handle_errors
+def apifox_sync(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    apifox_project_id: Annotated[
+        str | None,
+        typer.Option("--apifox-project-id", help="Apifox 项目 ID，缺省用已保存的配置"),
+    ] = None,
+    token: Annotated[
+        str | None,
+        typer.Option("--token", help="Apifox 只读 Access Token，缺省用已保存的配置（建议用配置，避免进 shell 历史）"),
+    ] = None,
+    base_url: Annotated[str, typer.Option("--base-url", help="Apifox 服务地址")] = (
+        APIFOX_DEFAULT_BASE_URL
+    ),
+    timeout: Annotated[float, typer.Option("--timeout", help="请求超时（秒）")] = 30,
+    version: Annotated[
+        str | None, typer.Option("--version", "-v", help="快照版本标签，缺省自动生成")
+    ] = None,
+    json_output: JsonFlag = False,
+) -> None:
+    """从 Apifox 在线拉取 OpenAPI 并增量同步（只读，不写回 Apifox）。"""
+    with _db() as (cfg, conn):
+        result = sync_from_apifox(
+            conn,
+            project_id,
+            project_id_apifox=apifox_project_id,
+            token=token,
+            base_url=base_url,
+            timeout=timeout,
+            keys_dir=cfg.keys_dir,
+            version_label=version,
+        )
+
+    def human() -> None:
+        typer.echo(
+            f"同步完成: 快照 {result.snapshot_id}，版本 {result.version_label}，"
+            f"接口 {result.endpoint_count}"
+        )
+        typer.echo(
+            f"新增 {len(result.added)}，修改 {len(result.modified)}，"
+            f"删除 {len(result.removed)}，覆盖缺口 {len(result.coverage_gaps)}"
+        )
+        for label, items in (
+            ("新增", result.added),
+            ("修改", result.modified),
+            ("删除", result.removed),
+        ):
+            for item in items:
+                typer.echo(f"  {label}: {item}")
+        for gap in result.coverage_gaps:
+            typer.echo(f"  缺口: {gap.method} {gap.path} ({gap.change_status})")
+
+    _emit(_redacted_sync_payload(result), json_output, human)
+
+
+@apifox_app.command("config-save")
+@_handle_errors
+def apifox_config_save(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    apifox_project_id: Annotated[str, typer.Option("--apifox-project-id", help="Apifox 项目 ID")],
+    token: Annotated[
+        str | None,
+        typer.Option(
+            "--token",
+            help="Apifox 只读 Access Token；不传则隐藏式交互输入",
+            prompt=True,
+            hide_input=True,
+        ),
+    ] = None,
+    base_url: Annotated[str, typer.Option("--base-url", help="Apifox 服务地址")] = (
+        APIFOX_DEFAULT_BASE_URL
+    ),
+    json_output: JsonFlag = False,
+) -> None:
+    """保存 Apifox 配置到 instance/keys/（文件 0600，返回只含掩码）。"""
+    if not token:
+        raise QawError(VALIDATION_ERROR, "Apifox Access Token 不能为空", {"field": "token"})
+    with _db() as (cfg, _conn):
+        saved: ApifoxConfigOut = save_apifox_config(
+            cfg.keys_dir,
+            project_id,
+            project_id_apifox=apifox_project_id,
+            token=token,
+            base_url=base_url,
+        )
+
+    def human() -> None:
+        typer.echo(f"Apifox 配置已保存: 项目 {saved.project_id}，Apifox 项目 {saved.apifox_project_id}")
+        typer.echo(f"Token 掩码: {saved.token_masked}（明文仅存于 instance/keys/，0600）")
+
+    _emit(saved, json_output, human)
+
+
+@apifox_app.command("config-show")
+@_handle_errors
+def apifox_config_show(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """查看 Apifox 配置（只显示 Token 掩码）。"""
+    with _db() as (cfg, _conn):
+        saved = get_apifox_config(cfg.keys_dir, project_id)
+
+    def human() -> None:
+        if saved is None:
+            typer.echo("尚未配置 Apifox，请执行 qaw apifox config-save 保存。")
+            return
+        typer.echo(f"Apifox 项目: {saved.apifox_project_id}")
+        typer.echo(f"服务地址: {saved.base_url}")
+        typer.echo(f"Token 掩码: {saved.token_masked}")
+
+    _emit(saved, json_output, human)
+
+
+if __name__ == "__main__":
+    apifox_app()
diff --git a/qaw/interfaces/cli/main.py b/qaw/interfaces/cli/main.py
index 24cf85c..b3216f2 100644
--- a/qaw/interfaces/cli/main.py
+++ b/qaw/interfaces/cli/main.py
@@ -783,5 +783,14 @@ def draft_diff(
         typer.echo("草案尚未渲染，暂无 Diff；请先执行 qaw draft render。")
 
 
+# Phase 2B 接线：套件与 Apifox 子命令。必须放在文件末尾——suite_cli 从
+# 本模块导入 _db/_emit/_handle_errors，顶层导入会造成循环导入。
+from qaw.interfaces.cli.apifox_cli import apifox_app
+from qaw.interfaces.cli.suite_cli import suite_app
+
+app.add_typer(suite_app, name="suite")
+app.add_typer(apifox_app, name="apifox")
+
+
 if __name__ == "__main__":
     app()
diff --git a/qaw/interfaces/cli/suite_cli.py b/qaw/interfaces/cli/suite_cli.py
new file mode 100644
index 0000000..887182e
--- /dev/null
+++ b/qaw/interfaces/cli/suite_cli.py
@@ -0,0 +1,182 @@
+"""套件 CLI 子应用：list/create/run/show/delete。
+
+由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
+``app.add_typer(suite_app, name="suite")`` 接线，本模块不改 main.py。
+``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
+的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
+"""
+
+from __future__ import annotations
+
+import json
+from pathlib import Path
+from typing import Annotated, Any
+
+import typer
+
+from qaw.core import VALIDATION_ERROR, QawError, suite_service
+from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors
+
+suite_app = typer.Typer(help="无代码编排套件", no_args_is_help=True)
+
+
+def _load_steps_json(raw: str | None, steps_file: str | None) -> list[dict[str, Any]]:
+    """读取 --steps JSON 字符串或 --steps-file 文件内容。"""
+    if steps_file:
+        path = Path(steps_file).expanduser()
+        try:
+            raw = path.read_text(encoding="utf-8")
+        except OSError as exc:
+            raise QawError(VALIDATION_ERROR, f"步骤文件读取失败: {path}") from exc
+    if not raw:
+        raise QawError(VALIDATION_ERROR, "缺少套件步骤，请用 --steps 传入 JSON 数组或用 --steps-file 指定文件")
+    try:
+        payload = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        raise QawError(VALIDATION_ERROR, f"步骤 JSON 解析失败: {exc}") from exc
+    if not isinstance(payload, list):
+        raise QawError(VALIDATION_ERROR, "套件步骤必须是 JSON 数组")
+    return payload
+
+
+@suite_app.command("list")
+@_handle_errors
+def suite_list(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """列出指定项目的套件。"""
+    with _db() as (_, conn):
+        suites = suite_service.list_suites(conn, project_id)
+
+    def human() -> None:
+        if not suites:
+            typer.echo("暂无套件。")
+            return
+        for suite in suites:
+            typer.echo(
+                f"{suite.id}\t{suite.environment}\t{len(suite.steps)} 步\t"
+                f"{suite.name}\t{suite.updated_at}"
+            )
+
+    _emit(suites, json_output, human)
+
+
+@suite_app.command("create")
+@_handle_errors
+def suite_create(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    name: Annotated[str, typer.Option("--name", "-n", help="套件名称")],
+    environment: Annotated[str, typer.Option("--env", "-e", help="执行环境")],
+    steps: Annotated[str | None, typer.Option("--steps", help="步骤 JSON 数组字符串")] = None,
+    steps_file: Annotated[str | None, typer.Option("--steps-file", help="步骤 JSON 文件路径")] = None,
+    description: Annotated[str, typer.Option("--description", "-d", help="套件描述")] = "",
+    operator: Annotated[str, typer.Option("--operator", help="创建人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """创建套件（步骤经服务校验：recipe 须存在、target 非空）。"""
+    payload = _load_steps_json(steps, steps_file)
+    with _db() as (_, conn):
+        suite = suite_service.create_suite(
+            conn,
+            project_id,
+            name=name,
+            description=description,
+            environment=environment,
+            steps=payload,
+            created_by=operator,
+        )
+
+    def human() -> None:
+        typer.echo(f"套件已创建: {suite.id}（{suite.name}，{len(suite.steps)} 步，环境 {suite.environment}）")
+
+    _emit(suite, json_output, human)
+
+
+@suite_app.command("show")
+@_handle_errors
+def suite_show(
+    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """查看套件详情与步骤。"""
+    with _db() as (_, conn):
+        suite = suite_service.get_suite(conn, suite_id)
+
+    def human() -> None:
+        typer.echo(f"套件 {suite.id}: {suite.name}（环境 {suite.environment}）")
+        if suite.description:
+            typer.echo(f"描述: {suite.description}")
+        for index, step in enumerate(suite.steps, start=1):
+            ref = step.get("recipe_id") or step.get("target") or step.get("ref") or "-"
+            typer.echo(f"{index}. [{step.get('kind', '-')}] {step.get('name', ref)} -> {ref}")
+
+    _emit(suite, json_output, human)
+
+
+@suite_app.command("run")
+@_handle_errors
+def suite_run(
+    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
+    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
+    timeout: Annotated[float, typer.Option("--timeout", help="每步等待终态的超时（秒）")] = 120.0,
+    confirmed: Annotated[bool, typer.Option("--confirmed", help="确认执行危险 Recipe 步骤")] = False,
+    drive: Annotated[bool, typer.Option("--drive/--no-drive", help="在 CLI 进程内驱动 Worker 执行队列（默认开启）")] = True,
+    json_output: JsonFlag = False,
+) -> None:
+    """按序执行套件：每步等上一步到终态再入队下一步，失败步骤后停止。
+
+    默认在 CLI 进程内驱动 Worker（``--no-drive`` 则只入队轮询，
+    依赖外部已运行的 Worker）。
+    """
+    with _db() as (cfg, conn):
+        worker = None
+        drive_fn = None
+        if drive:
+            from qaw.core.worker import Worker
+
+            worker = Worker(cfg.db_path, runs_dir=cfg.runs_dir)
+            drive_fn = worker.run_once
+        try:
+            result = suite_service.run_suite(
+                conn,
+                suite_id,
+                operator=operator,
+                timeout_seconds=timeout,
+                drive=drive_fn,
+                confirmed=confirmed,
+            )
+        finally:
+            if worker is not None:
+                worker.close()
+
+    def human() -> None:
+        typer.echo(f"套件执行结果: {result.status}（{result.passed_steps}/{result.total_steps} 步通过）")
+        for step in result.steps:
+            typer.echo(
+                f"{step.index + 1}. [{step.kind}] {step.name} -> {step.status}"
+                + (f" run_id={step.run_id}" if step.run_id else "")
+                + (f" 错误: {step.error}" if step.error else "")
+            )
+        if result.message:
+            typer.echo(result.message)
+
+    _emit(result, json_output, human)
+    if result.status != "passed":
+        raise typer.Exit(code=1)
+
+
+@suite_app.command("delete")
+@_handle_errors
+def suite_delete(
+    suite_id: Annotated[str, typer.Argument(help="套件 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """删除套件（不删已产生的 runs 执行记录）。"""
+    with _db() as (_, conn):
+        suite_service.delete_suite(conn, suite_id)
+
+    def human() -> None:
+        typer.echo(f"套件 {suite_id} 已删除。")
+
+    _emit({"suite_id": suite_id, "deleted": True}, json_output, human)
diff --git a/qaw/interfaces/mcp/apifox_tools.py b/qaw/interfaces/mcp/apifox_tools.py
new file mode 100644
index 0000000..98ecec5
--- /dev/null
+++ b/qaw/interfaces/mcp/apifox_tools.py
@@ -0,0 +1,111 @@
+"""Apifox 在线同步 MCP 工具（Phase 2B）。
+
+由总协调人在 qaw/interfaces/mcp/server.py 中以
+``register_apifox_tools(mcp)`` 接线后生效，本模块不直接修改
+server.py。模块级函数与 server.py 的工具同款信封
+（{"ok": True, "data": ...} / {"ok": False, "error": ...}），
+直接调用与经 MCP 注册调用行为一致；本文件自带 _db/_execute，
+避免 import server.py 形成循环依赖。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+from collections.abc import Callable, Iterator
+from contextlib import contextmanager
+from typing import Any
+
+from pydantic import BaseModel
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError
+from qaw.core.apifox_service import (
+    APIFOX_DEFAULT_BASE_URL,
+    get_apifox_config,
+    sync_from_apifox,
+)
+from qaw.db import connect, init_db
+
+APIFOX_TOOL_NAMES = ("sync_apifox", "get_apifox_config_status")
+
+
+@contextmanager
+def _db() -> Iterator[tuple[WorkbenchConfig, sqlite3.Connection]]:
+    cfg = WorkbenchConfig.from_env()
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        yield cfg, conn
+    finally:
+        conn.close()
+
+
+def _jsonable(value: Any) -> Any:
+    if isinstance(value, BaseModel):
+        return value.model_dump(mode="json")
+    if isinstance(value, list):
+        return [_jsonable(item) for item in value]
+    if isinstance(value, dict):
+        return {key: _jsonable(item) for key, item in value.items()}
+    return value
+
+
+def _execute(action: Callable[[WorkbenchConfig, sqlite3.Connection], Any]) -> dict[str, Any]:
+    try:
+        with _db() as (cfg, conn):
+            data = action(cfg, conn)
+        return {"ok": True, "data": _jsonable(data)}
+    except QawError as exc:
+        return {"ok": False, "error": exc.to_dict()}
+    except Exception as exc:  # noqa: BLE001 - MCP 工具必须返回结构化错误而非崩溃
+        return {
+            "ok": False,
+            "error": {
+                "code": "INTERNAL_ERROR",
+                "message": f"内部错误：{exc}",
+                "details": {"type": type(exc).__name__},
+            },
+        }
+
+
+def sync_apifox(
+    project_id: str,
+    apifox_project_id: str = "",
+    token: str = "",
+    base_url: str = APIFOX_DEFAULT_BASE_URL,
+    timeout: float = 30,
+    version_label: str = "",
+) -> dict[str, Any]:
+    """从 Apifox 在线拉取 OpenAPI 并增量同步，返回快照 Diff 与覆盖率缺口。
+
+    apifox_project_id/token 为空时使用 instance/keys/ 下已保存的配置；
+    只读拉取，不写回 Apifox；返回结果不含 Token。
+    """
+    return _execute(
+        lambda cfg, conn: sync_from_apifox(
+            conn,
+            project_id,
+            project_id_apifox=apifox_project_id or None,
+            token=token or None,
+            base_url=base_url,
+            timeout=timeout,
+            keys_dir=cfg.keys_dir,
+            version_label=version_label or None,
+        )
+    )
+
+
+def get_apifox_config_status(project_id: str) -> dict[str, Any]:
+    """查看 Apifox 配置状态（只返回 Token 掩码，永不返回明文）。"""
+    return _execute(
+        lambda cfg, _conn: get_apifox_config(cfg.keys_dir, project_id)
+        or {"configured": False, "project_id": project_id}
+    )
+
+
+def register_apifox_tools(mcp: Any) -> Any:
+    """把 Apifox 同步工具注册到给定的 FastMCP 实例上，供 server.py 接线调用。"""
+    mcp.tool()(sync_apifox)
+    mcp.tool()(get_apifox_config_status)
+    return mcp
diff --git a/qaw/interfaces/mcp/server.py b/qaw/interfaces/mcp/server.py
index 3878976..090ed28 100644
--- a/qaw/interfaces/mcp/server.py
+++ b/qaw/interfaces/mcp/server.py
@@ -1,48 +1,66 @@
-"""QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。"""
+"""QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。
 
-from __future__ import annotations
+薄注册层：17 个工具函数的实现与定义全部在
+``qaw/interfaces/assistant/tool_registry.py``（与 Web 内嵌 AI 助手共用
+同一套工具函数、同一份定义），这里只把它们挂到 FastMCP 上，不复制
+任何工具行为。
+"""
 
-import sqlite3
-from collections.abc import Callable, Iterator
-from contextlib import contextmanager
-from typing import Any
+from __future__ import annotations
 
 from mcp.server.fastmcp import FastMCP
-from pydantic import BaseModel
 
-from qaw.config import WorkbenchConfig
-from qaw.core import (
-    QawError,
-    apifox_service,
-    catalog_service,
-    defect_service,
-    draft_service,
-    knowledge_service,
-    project_service,
-    recipe_service,
-    runner_service,
+from qaw.interfaces.assistant.tool_registry import (
+    TOOL_NAMES,
 )
-from qaw.db import connect, init_db
-
-TOOL_NAMES = (
-    "list_projects",
-    "sync_project_index",
-    "search_cases",
+from qaw.interfaces.assistant.tool_registry import (
+    create_defect_draft as _create_defect_draft,
+)
+from qaw.interfaces.assistant.tool_registry import (
+    get_api_coverage_gaps as _get_api_coverage_gaps,
+)
+from qaw.interfaces.assistant.tool_registry import (
+    get_case_detail as _get_case_detail,
+)
+from qaw.interfaces.assistant.tool_registry import (
+    get_endpoint_schema as _get_endpoint_schema,
+)
+from qaw.interfaces.assistant.tool_registry import get_run_result as _get_run_result
+from qaw.interfaces.assistant.tool_registry import list_capabilities as _list_capabilities
+from qaw.interfaces.assistant.tool_registry import list_projects as _list_projects
+from qaw.interfaces.assistant.tool_registry import list_recipes as _list_recipes
+from qaw.interfaces.assistant.tool_registry import query_knowledge as _query_knowledge
+from qaw.interfaces.assistant.tool_registry import render_and_check_draft as _render_and_check_draft
+from qaw.interfaces.assistant.tool_registry import run_pytest_scope as _run_pytest_scope
+from qaw.interfaces.assistant.tool_registry import run_recipe as _run_recipe
+from qaw.interfaces.assistant.tool_registry import save_knowledge as _save_knowledge
+from qaw.interfaces.assistant.tool_registry import search_cases as _search_cases
+from qaw.interfaces.assistant.tool_registry import search_endpoints as _search_endpoints
+from qaw.interfaces.assistant.tool_registry import submit_draft as _submit_draft
+from qaw.interfaces.assistant.tool_registry import sync_project_index as _sync_project_index
+
+__all__ = [
+    "TOOL_NAMES",
+    "create_defect_draft",
+    "get_api_coverage_gaps",
     "get_case_detail",
-    "search_endpoints",
     "get_endpoint_schema",
-    "get_api_coverage_gaps",
+    "get_run_result",
     "list_capabilities",
+    "list_projects",
     "list_recipes",
-    "run_recipe",
-    "run_pytest_scope",
-    "get_run_result",
-    "submit_draft",
-    "render_and_check_draft",
-    "create_defect_draft",
+    "main",
+    "mcp",
     "query_knowledge",
+    "render_and_check_draft",
+    "run_pytest_scope",
+    "run_recipe",
     "save_knowledge",
-)
+    "search_cases",
+    "search_endpoints",
+    "submit_draft",
+    "sync_project_index",
+]
 
 mcp = FastMCP(
     "qaw",
@@ -53,288 +71,35 @@
     ),
 )
 
-
-@contextmanager
-def _db() -> Iterator[sqlite3.Connection]:
-    cfg = WorkbenchConfig.from_env()
-    cfg.ensure_dirs()
-    conn = connect(cfg.db_path)
-    try:
-        init_db(conn)
-        yield conn
-    finally:
-        conn.close()
-
-
-def _jsonable(value: Any) -> Any:
-    if isinstance(value, BaseModel):
-        return value.model_dump(mode="json")
-    if isinstance(value, list):
-        return [_jsonable(item) for item in value]
-    if isinstance(value, dict):
-        return {key: _jsonable(item) for key, item in value.items()}
-    return value
-
-
-def _execute(action: Callable[[sqlite3.Connection], Any]) -> dict[str, Any]:
-    try:
-        with _db() as conn:
-            data = action(conn)
-        return {"ok": True, "data": _jsonable(data)}
-    except QawError as exc:
-        return {"ok": False, "error": exc.to_dict()}
-    except NotImplementedError as exc:
-        return {
-            "ok": False,
-            "error": {
-                "code": "NOT_IMPLEMENTED",
-                "message": f"该能力尚未实现（相关泳道仍在开发中）：{exc}",
-                "details": {},
-            },
-        }
-    except Exception as exc:  # noqa: BLE001 - MCP 工具必须返回结构化错误而非崩溃
-        return {
-            "ok": False,
-            "error": {
-                "code": "INTERNAL_ERROR",
-                "message": f"内部错误：{exc}",
-                "details": {"type": type(exc).__name__},
-            },
-        }
-
-
-@mcp.tool()
-def list_projects() -> dict[str, Any]:
-    """列出已挂载项目及允许环境。"""
-    return _execute(lambda conn: project_service.list_projects(conn))
-
-
-@mcp.tool()
-def sync_project_index(project_id: str, full: bool = False) -> dict[str, Any]:
-    """增量或全量扫描项目 pytest 用例与能力目录。"""
-    return _execute(
-        lambda conn: catalog_service.sync_project_index(conn, project_id, full=full)
-    )
-
-
-@mcp.tool()
-def search_cases(
-    project_id: str,
-    q: str = "",
-    module: str = "",
-    marker: str = "",
-    status: str = "",
-    limit: int = 50,
-    offset: int = 0,
-) -> dict[str, Any]:
-    """按关键词、模块、marker 或执行状态检索用例语义卡片。"""
-    return _execute(
-        lambda conn: catalog_service.search_cases(
-            conn,
-            project_id,
-            q=q,
-            module=module,
-            marker=marker,
-            status=status,
-            limit=limit,
-            offset=offset,
-        )
-    )
-
-
-@mcp.tool()
-def get_case_detail(project_id: str, case_id: str) -> dict[str, Any]:
-    """读取单条用例的语义卡片与精简源码片段。"""
-    return _execute(lambda conn: catalog_service.get_case_detail(conn, project_id, case_id))
-
-
-@mcp.tool()
-def search_endpoints(
-    project_id: str,
-    q: str = "",
-    folder: str = "",
-    change_status: str = "",
-) -> dict[str, Any]:
-    """按路径/目录/变更状态（added/modified）检索接口。"""
-    return _execute(
-        lambda conn: apifox_service.search_endpoints(
-            conn,
-            project_id,
-            q=q,
-            folder=folder,
-            change_status=change_status,
-        )
-    )
-
-
-@mcp.tool()
-def get_endpoint_schema(project_id: str, endpoint_id: str) -> dict[str, Any]:
-    """获取单个接口展开 $ref 后的请求/响应 Schema 与必填字段。"""
-    return _execute(
-        lambda conn: apifox_service.get_endpoint_schema(conn, project_id, endpoint_id)
-    )
-
-
-@mcp.tool()
-def get_api_coverage_gaps(project_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
-    """返回未覆盖或已变更待补测的接口列表。"""
-    return _execute(
-        lambda conn: apifox_service.get_coverage_gaps(conn, project_id, snapshot_id)
-    )
-
-
-@mcp.tool()
-def list_capabilities(project_id: str, q: str = "", kind: str = "") -> dict[str, Any]:
-    """查询项目已有 Service/Helper/Fixture 签名（写草案前必调）。"""
-    return _execute(
-        lambda conn: catalog_service.list_capabilities(conn, project_id, q=q, kind=kind)
-    )
-
-
-@mcp.tool()
-def list_recipes(project_id: str, category: str = "") -> dict[str, Any]:
-    """查询可用造数与工具脚本列表及其参数 Schema。"""
-    return _execute(
-        lambda conn: recipe_service.list_recipes(conn, project_id, category=category)
-    )
-
-
-@mcp.tool()
-def run_recipe(
-    project_id: str,
-    recipe_id: str,
-    env: str,
-    params: dict[str, Any] | None = None,
-    confirmed: bool = False,
-    operator: str = "mcp",
-) -> dict[str, Any]:
-    """校验参数与环境白名单后入队执行 Recipe，返回 run_id。"""
-    return _execute(
-        lambda conn: runner_service.enqueue_recipe_run(
-            conn,
-            project_id,
-            recipe_id=recipe_id,
-            env=env,
-            params=params or {},
-            operator=operator,
-            confirmed=confirmed,
-        )
-    )
-
-
-@mcp.tool()
-def run_pytest_scope(
-    project_id: str,
-    env: str,
-    targets: list[str],
-    markers: str = "",
-    operator: str = "mcp",
-) -> dict[str, Any]:
-    """按安全环境规则入队执行指定用例/目录/套件，返回 run_id。"""
-    return _execute(
-        lambda conn: runner_service.enqueue_pytest_run(
-            conn,
-            project_id,
-            env=env,
-            targets=targets,
-            markers=markers,
-            operator=operator,
-        )
-    )
-
-
-@mcp.tool()
-def get_run_result(run_id: str) -> dict[str, Any]:
-    """读取执行摘要、失败断言与脱敏 HTTP 轨迹。"""
-    return _execute(lambda conn: runner_service.get_run(conn, run_id))
-
-
-@mcp.tool()
-def submit_draft(
-    project_id: str,
-    draft_type: str,
-    spec: dict[str, Any],
-    created_by: str = "mcp",
-) -> dict[str, Any]:
-    """提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果。"""
-    return _execute(
-        lambda conn: draft_service.submit_draft(
-            conn,
-            project_id,
-            draft_type=draft_type,
-            spec=spec,
-            created_by=created_by,
-        )
-    )
-
-
-@mcp.tool()
-def render_and_check_draft(
-    draft_id: str,
-    run_smoke: bool = False,
-    env: str = "",
-) -> dict[str, Any]:
-    """触发模板渲染与 4 道质量门禁检查（仅预览，不改原仓库）。"""
-    return _execute(
-        lambda conn: draft_service.render_and_check_draft(
-            conn,
-            draft_id,
-            run_smoke=run_smoke,
-            env=env,
-        )
-    )
-
-
-@mcp.tool()
-def create_defect_draft(
-    project_id: str,
-    run_id: str,
-    nodeid: str,
-    title: str = "",
-    operator: str = "mcp",
-) -> dict[str, Any]:
-    """基于失败 run_id 自动组装带证据的缺陷草稿与回归建议。"""
-    return _execute(
-        lambda conn: defect_service.create_defect_from_run(
-            conn,
-            project_id,
-            run_id=run_id,
-            nodeid=nodeid,
-            title=title,
-            operator=operator,
-        )
-    )
-
-
-@mcp.tool()
-def query_knowledge(project_id: str, q: str = "", topic: str = "") -> dict[str, Any]:
-    """查询 .qa/ 跨会话知识库条目。"""
-    return _execute(
-        lambda conn: knowledge_service.query_knowledge(conn, project_id, q=q, topic=topic)
-    )
-
-
-@mcp.tool()
-def save_knowledge(
-    project_id: str,
-    topic: str,
-    title: str,
-    content_md: str,
-    tags: list[str],
-    verified_by: str,
-) -> dict[str, Any]:
-    """新增或更新一条经复核的跨会话知识库条目。"""
-    return _execute(
-        lambda conn: knowledge_service.save_knowledge(
-            conn,
-            project_id,
-            topic=topic,
-            title=title,
-            content_md=content_md,
-            tags=tags,
-            verified_by=verified_by,
-        )
-    )
+# 与 tool_registry 共用同一函数对象；@mcp.tool() 只做注册，不改行为。
+list_projects = mcp.tool()(_list_projects)
+sync_project_index = mcp.tool()(_sync_project_index)
+search_cases = mcp.tool()(_search_cases)
+get_case_detail = mcp.tool()(_get_case_detail)
+search_endpoints = mcp.tool()(_search_endpoints)
+get_endpoint_schema = mcp.tool()(_get_endpoint_schema)
+get_api_coverage_gaps = mcp.tool()(_get_api_coverage_gaps)
+list_capabilities = mcp.tool()(_list_capabilities)
+list_recipes = mcp.tool()(_list_recipes)
+run_recipe = mcp.tool()(_run_recipe)
+run_pytest_scope = mcp.tool()(_run_pytest_scope)
+get_run_result = mcp.tool()(_get_run_result)
+submit_draft = mcp.tool()(_submit_draft)
+render_and_check_draft = mcp.tool()(_render_and_check_draft)
+create_defect_draft = mcp.tool()(_create_defect_draft)
+query_knowledge = mcp.tool()(_query_knowledge)
+save_knowledge = mcp.tool()(_save_knowledge)
+
+# Phase 2B 扩展工具：TOOL_NAMES 仍为助手共用的 17 个核心工具（与
+# tool_registry.REGISTRY 保持一致）；套件 2 个与 Apifox 2 个工具另行
+# 注册，工具名分别见 SUITE_TOOL_NAMES 与 APIFOX_TOOL_NAMES。
+from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES, register_apifox_tools
+from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
+
+register_suite_tools(mcp)
+register_apifox_tools(mcp)
+
+__all__ += ["APIFOX_TOOL_NAMES", "SUITE_TOOL_NAMES"]
 
 
 def main() -> None:
diff --git a/qaw/interfaces/mcp/suite_tools.py b/qaw/interfaces/mcp/suite_tools.py
new file mode 100644
index 0000000..3f16625
--- /dev/null
+++ b/qaw/interfaces/mcp/suite_tools.py
@@ -0,0 +1,99 @@
+"""套件 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
+``register_suite_tools(mcp)`` 接线，本模块不改 server.py。
+
+工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
+``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
+未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+from collections.abc import Callable, Iterator
+from contextlib import contextmanager
+from typing import Any
+
+from pydantic import BaseModel
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, suite_service
+from qaw.db import connect, init_db
+
+SUITE_TOOL_NAMES = ("list_suites", "run_suite")
+
+
+@contextmanager
+def _db() -> Iterator[sqlite3.Connection]:
+    cfg = WorkbenchConfig.from_env()
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        yield conn
+    finally:
+        conn.close()
+
+
+def _jsonable(value: Any) -> Any:
+    if isinstance(value, BaseModel):
+        return value.model_dump(mode="json")
+    if isinstance(value, list):
+        return [_jsonable(item) for item in value]
+    if isinstance(value, dict):
+        return {key: _jsonable(item) for key, item in value.items()}
+    return value
+
+
+def _execute(action: Callable[[sqlite3.Connection], Any]) -> dict[str, Any]:
+    try:
+        with _db() as conn:
+            data = action(conn)
+        return {"ok": True, "data": _jsonable(data)}
+    except QawError as exc:
+        return {"ok": False, "error": exc.to_dict()}
+    except NotImplementedError as exc:
+        return {
+            "ok": False,
+            "error": {
+                "code": "NOT_IMPLEMENTED",
+                "message": f"该能力尚未实现（相关泳道仍在开发中）：{exc}",
+                "details": {},
+            },
+        }
+    except Exception as exc:  # noqa: BLE001 - MCP 工具必须返回结构化错误而非崩溃
+        return {
+            "ok": False,
+            "error": {
+                "code": "INTERNAL_ERROR",
+                "message": f"内部错误：{exc}",
+                "details": {"type": type(exc).__name__},
+            },
+        }
+
+
+def register_suite_tools(mcp: Any) -> None:
+    """在给定的 FastMCP 实例上注册套件工具（list_suites、run_suite）。"""
+
+    @mcp.tool()
+    def list_suites(project_id: str) -> dict[str, Any]:
+        """列出指定项目下的无代码编排套件。"""
+        return _execute(lambda conn: suite_service.list_suites(conn, project_id))
+
+    @mcp.tool()
+    def run_suite(
+        suite_id: str,
+        operator: str = "mcp",
+        timeout_seconds: float = 120.0,
+        confirmed: bool = False,
+    ) -> dict[str, Any]:
+        """按序执行套件：每步经执行队列入队，等上一步到终态再入队下一步；
+        失败步骤后停止并返回 failed 汇总。需外部 Worker 正在运行。"""
+        return _execute(
+            lambda conn: suite_service.run_suite(
+                conn,
+                suite_id,
+                operator=operator,
+                timeout_seconds=timeout_seconds,
+                confirmed=confirmed,
+            )
+        )
diff --git a/qaw/interfaces/web/app.py b/qaw/interfaces/web/app.py
index a0e5460..e14c21a 100644
--- a/qaw/interfaces/web/app.py
+++ b/qaw/interfaces/web/app.py
@@ -18,7 +18,18 @@
     render_error,
     wants_json,
 )
-from qaw.interfaces.web.routes import cases, dashboard, drafts, endpoints, recipes, runs
+from qaw.interfaces.web.routes import (
+    cases,
+    chat,
+    dashboard,
+    defects,
+    drafts,
+    endpoints,
+    knowledge,
+    recipes,
+    runs,
+    suites,
+)
 
 logger = logging.getLogger(__name__)
 
@@ -71,6 +82,10 @@ async def lifespan(app: FastAPI) -> AsyncIterator[None]:
     application.include_router(recipes.router)
     application.include_router(runs.router)
     application.include_router(drafts.router)
+    application.include_router(suites.router)
+    application.include_router(defects.router)
+    application.include_router(knowledge.router)
+    application.include_router(chat.router)
 
     @application.exception_handler(QawError)
     async def handle_qaw_error(request: Request, exc: QawError) -> Response:
diff --git a/qaw/interfaces/web/routes/cases.py b/qaw/interfaces/web/routes/cases.py
index ba3a7f7..e4bca4c 100644
--- a/qaw/interfaces/web/routes/cases.py
+++ b/qaw/interfaces/web/routes/cases.py
@@ -60,6 +60,7 @@ def cases_page(
         "case_total": (
             catalog_service.search_cases(conn, project.id, limit=1).total if project else 0
         ),
+        "envs": list(project.config.environments.keys()) if project else [],
     }
     if is_htmx(request) and request.headers.get("HX-History-Restore-Request") != "true":
         return render_partial(
diff --git a/qaw/interfaces/web/routes/chat.py b/qaw/interfaces/web/routes/chat.py
new file mode 100644
index 0000000..da30bd5
--- /dev/null
+++ b/qaw/interfaces/web/routes/chat.py
@@ -0,0 +1,117 @@
+"""AI 助手对话页面（/chat）：发送消息、选模型、展示 Tool Calling 明细。
+
+薄调用层：对话循环在 ``qaw/interfaces/assistant/service.py``，Key 存取在
+``key_store.py``，聊天记录落盘在 ``store.py``；路由只做表单解析、
+会话落盘与页面跳转。Key 明文永不进日志与页面，只显示掩码。
+"""
+
+from __future__ import annotations
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse
+
+from qaw.config import WorkbenchConfig
+from qaw.interfaces.assistant import (
+    OpenAICompatibleClient,
+    default_base_url,
+    default_model,
+    key_status,
+    list_sessions,
+    load_api_key,
+    load_session,
+    new_session_id,
+    run_chat,
+    save_api_key,
+    stored_to_model_messages,
+)
+from qaw.interfaces.assistant.service import NO_API_KEY_MESSAGE
+from qaw.interfaces.assistant.store import append_message
+from qaw.interfaces.assistant.tool_registry import list_tool_definitions
+from qaw.interfaces.web.common import DbConn, render_page, resolve_project
+
+router = APIRouter(prefix="/chat", tags=["chat"])
+
+#: 模型客户端构造入口（测试可 monkeypatch 为 Fake 客户端）。
+build_client = OpenAICompatibleClient
+
+
+def _config(request: Request) -> WorkbenchConfig:
+    return request.app.state.config
+
+
+@router.get("", response_class=HTMLResponse)
+def chat_page(
+    request: Request,
+    conn: DbConn,
+    session_id: str = "",
+    key_saved: int = 0,
+) -> HTMLResponse:
+    cfg = _config(request)
+    current_session_id = (session_id or "").strip()
+    session = None
+    if current_session_id:
+        try:
+            session = load_session(cfg, current_session_id)
+        except ValueError:
+            current_session_id = ""
+    return render_page(
+        request,
+        conn,
+        "chat.html",
+        current_project=resolve_project(conn, request),
+        key_status=key_status(cfg),
+        sessions=list_sessions(cfg),
+        session=session,
+        session_id=current_session_id,
+        base_url=default_base_url(),
+        model=default_model(),
+        tools=list_tool_definitions(),
+        key_saved=key_saved,
+    )
+
+
+@router.post("", response_class=HTMLResponse)
+async def send_message(request: Request) -> RedirectResponse:
+    cfg = _config(request)
+    form = await request.form()
+    message = str(form.get("message") or "").strip()
+    session_id = str(form.get("session_id") or "").strip() or new_session_id()
+    base_url = str(form.get("base_url") or "").strip() or default_base_url()
+    model = str(form.get("model") or "").strip() or default_model()
+    if not message:
+        return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)
+    append_message(cfg, session_id, {"role": "user", "content": message})
+    api_key = load_api_key(cfg)
+    if api_key is None:
+        append_message(
+            cfg,
+            session_id,
+            {"role": "assistant", "content": NO_API_KEY_MESSAGE, "tool_calls": []},
+        )
+        return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)
+    session = load_session(cfg, session_id)
+    history = stored_to_model_messages(session.get("messages") or [])
+    # 历史里最后一条就是刚追加的用户消息，run_chat 会自己再加一次，去掉它。
+    if history and history[-1].get("role") == "user":
+        history = history[:-1]
+    client = build_client(api_key, base_url=base_url, model=model)
+    try:
+        result = run_chat(client, message, history=history)
+    finally:
+        close = getattr(client, "close", None)
+        if callable(close):
+            close()
+    append_message(cfg, session_id, result.to_message())
+    return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)
+
+
+@router.post("/key")
+async def save_key(request: Request) -> RedirectResponse:
+    cfg = _config(request)
+    form = await request.form()
+    api_key = str(form.get("api_key") or "").strip()
+    if api_key:
+        # 只写 instance/keys/ 下文件（0600），明文不记录、不回显。
+        save_api_key(cfg, api_key)
+        return RedirectResponse("/chat?key_saved=1", status_code=303)
+    return RedirectResponse("/chat", status_code=303)
diff --git a/qaw/interfaces/web/routes/defects.py b/qaw/interfaces/web/routes/defects.py
new file mode 100644
index 0000000..fcc638d
--- /dev/null
+++ b/qaw/interfaces/web/routes/defects.py
@@ -0,0 +1,143 @@
+"""缺陷归因页面：缺陷列表、详情、回归重跑与 Bug 草稿生成。
+
+薄调用层：归因分类、证据组装、报告导出在 qaw/core/defect_service.py，
+回归重跑只通过 runner_service.enqueue_pytest_run 入队，路由内不写 SQL、
+不跑子进程、不直接写目标仓库。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse
+
+from qaw.core import VALIDATION_ERROR, QawError, defect_service, project_service, runner_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/defects", tags=["defects"])
+
+_CATEGORY_LABELS = {
+    "bug": "真实缺陷",
+    "env_block": "环境阻塞",
+    "flaky": "不稳定用例",
+    "spec_gap": "需求缺口",
+}
+
+_STATUS_LABELS = {
+    "open": "待处理",
+    "confirmed": "已确认",
+    "fixed": "已修复",
+    "closed": "已关闭",
+}
+
+
+def _require_project(conn: sqlite3.Connection, request: Request):
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    return project
+
+
+@router.get("", response_class=HTMLResponse)
+def defects_page(
+    request: Request,
+    conn: DbConn,
+    category: str = "",
+    status: str = "",
+) -> HTMLResponse:
+    project = resolve_project(conn, request)
+    defects = (
+        defect_service.list_defects(conn, project.id, category=category, status=status)
+        if project
+        else []
+    )
+    return render_page(
+        request,
+        conn,
+        "defects.html",
+        current_project=project,
+        defects=defects,
+        category=category,
+        status=status,
+        category_labels=_CATEGORY_LABELS,
+        status_labels=_STATUS_LABELS,
+    )
+
+
+@router.post("/from-run")
+async def create_defect_from_run_route(
+    request: Request,
+    conn: DbConn,
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    run_id = str(form.get("run_id") or "").strip()
+    nodeid = str(form.get("nodeid") or "").strip()
+    title = str(form.get("title") or "").strip()
+    if not run_id:
+        raise QawError(VALIDATION_ERROR, "请填写执行记录 ID（run_id），才能生成 Bug 草稿")
+    if not nodeid:
+        raise QawError(VALIDATION_ERROR, "请填写失败用例 nodeid，才能生成 Bug 草稿")
+    defect = defect_service.create_defect_from_run(
+        conn,
+        project.id,
+        run_id=run_id,
+        nodeid=nodeid,
+        title=title,
+        operator=current_operator(request),
+    )
+    return RedirectResponse(f"/defects/{defect.id}", status_code=303)
+
+
+@router.get("/{defect_id}", response_class=HTMLResponse)
+def defect_detail_page(
+    request: Request,
+    defect_id: str,
+    conn: DbConn,
+) -> HTMLResponse:
+    defect = defect_service.get_defect(conn, defect_id)
+    project = project_service.get_project(conn, defect.project_id)
+    envs = list(project.config.environments.keys())
+    return render_page(
+        request,
+        conn,
+        "defect_detail.html",
+        current_project=project,
+        defect=defect,
+        envs=envs,
+        category_labels=_CATEGORY_LABELS,
+        status_labels=_STATUS_LABELS,
+    )
+
+
+@router.post("/{defect_id}/rerun")
+async def rerun_regression_route(
+    request: Request,
+    defect_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    defect = defect_service.get_defect(conn, defect_id)
+    if not defect.regression_list:
+        raise QawError(VALIDATION_ERROR, "该缺陷暂无回归清单，无法重跑")
+    project = project_service.get_project(conn, defect.project_id)
+    form = await request.form()
+    env = str(form.get("env") or "").strip()
+    if not env:
+        envs = list(project.config.environments.keys())
+        if not envs:
+            raise QawError(VALIDATION_ERROR, "项目未声明任何执行环境，无法重跑回归清单")
+        env = envs[0]
+    run = runner_service.enqueue_pytest_run(
+        conn,
+        defect.project_id,
+        env=env,
+        targets=list(defect.regression_list),
+        operator=current_operator(request),
+    )
+    return RedirectResponse(f"/runs/{run.id}", status_code=303)
diff --git a/qaw/interfaces/web/routes/endpoints.py b/qaw/interfaces/web/routes/endpoints.py
index f01f2b6..4dc3189 100644
--- a/qaw/interfaces/web/routes/endpoints.py
+++ b/qaw/interfaces/web/routes/endpoints.py
@@ -1,4 +1,4 @@
-"""接口契约页面：导入 OpenAPI、检索、变更过滤与详情。"""
+"""接口契约页面：导入 OpenAPI、检索、变更过滤与详情、Apifox 在线同步。"""
 
 from __future__ import annotations
 
@@ -21,6 +21,21 @@
 router = APIRouter(prefix="/endpoints", tags=["endpoints"])
 
 
+def _apifox_context(request: Request, conn: DbConn, project_id: str | None):
+    """Apifox 配置（掩码视图）与最新快照的覆盖率缺口；损坏的配置文件降级为未配置。"""
+    if project_id is None:
+        return None, []
+    try:
+        config = apifox_service.get_apifox_config(request.app.state.config.keys_dir, project_id)
+    except QawError:
+        config = None
+    try:
+        gaps = apifox_service.get_coverage_gaps(conn, project_id)
+    except QawError:
+        gaps = []
+    return config, gaps
+
+
 @router.get("", response_class=HTMLResponse)
 def endpoints_page(
     request: Request,
@@ -31,6 +46,14 @@ def endpoints_page(
     imported: str = "",
     version: str = "",
     count: str = "",
+    synced: str = "",
+    sync_version: str = "",
+    sync_added: str = "",
+    sync_modified: str = "",
+    sync_removed: str = "",
+    sync_gaps: str = "",
+    sync_count: str = "",
+    config_saved: str = "",
 ) -> HTMLResponse:
     project = resolve_project(conn, request)
     endpoints = apifox_service.search_endpoints(
@@ -48,6 +71,9 @@ def endpoints_page(
             endpoints=endpoints,
             filters=filters,
         )
+    apifox_config, coverage_gaps = _apifox_context(
+        request, conn, project.id if project else None
+    )
     return render_page(
         request,
         conn,
@@ -58,6 +84,16 @@ def endpoints_page(
         imported=imported,
         imported_version=version,
         imported_count=count,
+        synced=synced,
+        sync_version=sync_version,
+        sync_added=sync_added,
+        sync_modified=sync_modified,
+        sync_removed=sync_removed,
+        sync_gaps=sync_gaps,
+        sync_count=sync_count,
+        config_saved=config_saved,
+        apifox_config=apifox_config,
+        coverage_gaps=coverage_gaps,
     )
 
 
@@ -94,6 +130,66 @@ async def import_endpoint_file(
     return RedirectResponse(f"{request.url_for('endpoints_page')}?{query}", status_code=303)
 
 
+@router.post("/apifox-config")
+def save_apifox_config_route(
+    request: Request,
+    conn: DbConn,
+    apifox_project_id: Annotated[str, Form()] = "",
+    access_token: Annotated[str, Form()] = "",
+    base_url: Annotated[str, Form()] = "",
+) -> RedirectResponse:
+    """保存 Apifox 配置（Token 明文只进 instance/keys/ 文件，页面只回显掩码）。"""
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    existing = apifox_service.get_apifox_config(request.app.state.config.keys_dir, project.id)
+    resolved_project_id = apifox_project_id.strip() or (
+        existing.apifox_project_id if existing else ""
+    )
+    resolved_base_url = base_url.strip() or (
+        existing.base_url if existing else apifox_service.APIFOX_DEFAULT_BASE_URL
+    )
+    # access_token 留空时复用已保存的 Token（服务层处理）；从未保存过则报中文错。
+    apifox_service.save_apifox_config(
+        request.app.state.config.keys_dir,
+        project.id,
+        project_id_apifox=resolved_project_id,
+        token=access_token.strip() or None,
+        base_url=resolved_base_url,
+    )
+    return RedirectResponse("/endpoints?config_saved=1", status_code=303)
+
+
+@router.post("/apifox-sync")
+def sync_from_apifox_route(
+    request: Request,
+    conn: DbConn,
+    version_label: Annotated[str, Form()] = "",
+) -> RedirectResponse:
+    """从 Apifox 在线同步：用已保存配置只读拉取，增量 Diff 后展示摘要与覆盖缺口。"""
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    result = apifox_service.sync_from_apifox(
+        conn,
+        project.id,
+        keys_dir=request.app.state.config.keys_dir,
+        version_label=version_label.strip() or None,
+    )
+    query = urlencode(
+        {
+            "synced": result.snapshot_id,
+            "sync_version": result.version_label,
+            "sync_added": len(result.added),
+            "sync_modified": len(result.modified),
+            "sync_removed": len(result.removed),
+            "sync_gaps": len(result.coverage_gaps),
+            "sync_count": result.endpoint_count,
+        }
+    )
+    return RedirectResponse(f"/endpoints?{query}", status_code=303)
+
+
 @router.get("/detail", response_class=HTMLResponse)
 def endpoint_detail(
     request: Request,
diff --git a/qaw/interfaces/web/routes/knowledge.py b/qaw/interfaces/web/routes/knowledge.py
new file mode 100644
index 0000000..def220a
--- /dev/null
+++ b/qaw/interfaces/web/routes/knowledge.py
@@ -0,0 +1,111 @@
+"""知识库页面：.qa/ 知识条目列表、关键词搜索与新建/编辑。
+
+薄调用层：检索与保存全部走 qaw/core/knowledge_service.py
+（query_knowledge / save_knowledge，底层为 knowledge_entries 表），
+路由只做表单解析与页面跳转，不直接读写 .qa/ 文件、不写 SQL。
+同主题同标题再次保存会更新原条目（服务层 upsert 语义）。
+"""
+
+from __future__ import annotations
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse
+
+from qaw.core import NOT_FOUND, VALIDATION_ERROR, QawError, knowledge_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/knowledge", tags=["knowledge"])
+
+_TOPIC_LABELS = {
+    "env_quirk": "环境特性",
+    "flaky_verdict": "不稳定判定",
+    "defect_pattern": "缺陷模式",
+    "contract_change": "契约变更",
+    "business_rule": "业务规则",
+}
+
+
+def _split_tags(raw: str) -> list[str]:
+    tags: list[str] = []
+    for part in raw.replace("、", ",").replace("，", ",").split(","):
+        value = part.strip()
+        if value and value not in tags:
+            tags.append(value)
+    return tags
+
+
+@router.get("", response_class=HTMLResponse)
+def knowledge_page(
+    request: Request,
+    conn: DbConn,
+    q: str = "",
+    topic: str = "",
+    edit_id: str = "",
+) -> HTMLResponse:
+    project = resolve_project(conn, request)
+    entries = (
+        knowledge_service.query_knowledge(conn, project.id, q=q.strip(), topic=topic.strip())
+        if project
+        else []
+    )
+    edit_entry = None
+    if edit_id:
+        for entry in entries:
+            if entry.id == edit_id:
+                edit_entry = entry
+                break
+        if edit_entry is None:
+            # 编辑目标可能不在当前搜索结果里，再查全量确认是否真的不存在。
+            all_entries = (
+                knowledge_service.query_knowledge(conn, project.id)
+                if project
+                else []
+            )
+            for entry in all_entries:
+                if entry.id == edit_id:
+                    edit_entry = entry
+                    break
+        if edit_entry is None:
+            raise QawError(NOT_FOUND, f"知识条目不存在: {edit_id}", {"entry_id": edit_id})
+    return render_page(
+        request,
+        conn,
+        "knowledge.html",
+        current_project=project,
+        entries=entries,
+        q=q,
+        topic=topic,
+        edit_entry=edit_entry,
+        topic_labels=_TOPIC_LABELS,
+    )
+
+
+@router.post("")
+async def save_knowledge_route(
+    request: Request,
+    conn: DbConn,
+) -> RedirectResponse:
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    form = await request.form()
+    topic = str(form.get("topic") or "").strip()
+    title = str(form.get("title") or "").strip()
+    content_md = str(form.get("content_md") or "")
+    tags = _split_tags(str(form.get("tags") or ""))
+    verified_by = str(form.get("verified_by") or "").strip() or current_operator(request)
+    knowledge_service.save_knowledge(
+        conn,
+        project.id,
+        topic=topic,
+        title=title,
+        content_md=content_md,
+        tags=tags,
+        verified_by=verified_by,
+    )
+    return RedirectResponse("/knowledge", status_code=303)
diff --git a/qaw/interfaces/web/routes/suites.py b/qaw/interfaces/web/routes/suites.py
new file mode 100644
index 0000000..51c23b6
--- /dev/null
+++ b/qaw/interfaces/web/routes/suites.py
@@ -0,0 +1,173 @@
+"""无代码编排套件页面：套件列表、新建/编辑、详情、一键执行与结果展示。
+
+薄调用层：全部业务逻辑在 qaw/core/suite_service.py，路由只做表单解析
+与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
+执行结果不另建表持久化：执行后重定向到详情页并把各步 run_id
+以 ``?run_ids=`` 查询串带回，详情页据此加载 runs 记录展示。
+"""
+
+from __future__ import annotations
+
+import json
+import sqlite3
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse
+
+from qaw.core import VALIDATION_ERROR, QawError, runner_service, suite_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/suites", tags=["suites"])
+
+
+def _require_project(conn: sqlite3.Connection, request: Request):
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    return project
+
+
+def _parse_steps_json(raw: str) -> list:
+    raw = (raw or "").strip()
+    if not raw:
+        raise QawError(VALIDATION_ERROR, "套件步骤不能为空，请粘贴步骤 JSON 数组")
+    try:
+        steps = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        raise QawError(VALIDATION_ERROR, f"步骤 JSON 解析失败: {exc}") from exc
+    if not isinstance(steps, list):
+        raise QawError(VALIDATION_ERROR, "套件步骤必须是 JSON 数组")
+    return steps
+
+
+@router.get("", response_class=HTMLResponse)
+def suites_page(request: Request, conn: DbConn) -> HTMLResponse:
+    project = resolve_project(conn, request)
+    suites = suite_service.list_suites(conn, project.id) if project else []
+    envs = list(project.config.environments.keys()) if project else []
+    return render_page(
+        request,
+        conn,
+        "suites.html",
+        current_project=project,
+        suites=suites,
+        envs=envs,
+    )
+
+
+@router.post("")
+async def create_suite_route(request: Request, conn: DbConn) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    suite = suite_service.create_suite(
+        conn,
+        project.id,
+        name=str(form.get("name") or ""),
+        description=str(form.get("description") or ""),
+        environment=str(form.get("environment") or "").strip(),
+        steps=_parse_steps_json(str(form.get("steps_json") or "")),
+        created_by=current_operator(request),
+    )
+    return RedirectResponse(f"/suites/{suite.id}", status_code=303)
+
+
+@router.post("/new")
+async def create_suite_from_cases(request: Request, conn: DbConn) -> RedirectResponse:
+    """从 /cases 页多选创建套件：选中的 nodeid 各为一个 pytest 步骤。"""
+    project = _require_project(conn, request)
+    form = await request.form()
+    targets = [value.strip() for value in form.getlist("targets") if str(value).strip()]
+    if not targets:
+        raise QawError(VALIDATION_ERROR, "请先在用例列表中勾选至少 1 条用例，再存为套件")
+    envs = list(project.config.environments.keys())
+    environment = str(form.get("environment") or "").strip() or (envs[0] if envs else "")
+    name = str(form.get("suite_name") or "").strip() or f"用例套件（{len(targets)} 条）"
+    steps = [{"kind": "pytest", "target": target} for target in targets]
+    suite = suite_service.create_suite(
+        conn,
+        project.id,
+        name=name,
+        description=f"从用例语义树勾选创建，共 {len(targets)} 条用例",
+        environment=environment,
+        steps=steps,
+        created_by=current_operator(request),
+    )
+    return RedirectResponse(f"/suites/{suite.id}", status_code=303)
+
+
+@router.get("/{suite_id}", response_class=HTMLResponse)
+def suite_detail_page(
+    request: Request,
+    suite_id: str,
+    conn: DbConn,
+    run_ids: str = "",
+) -> HTMLResponse:
+    suite = suite_service.get_suite(conn, suite_id)
+    project = resolve_project(conn, request)
+    envs = list(project.config.environments.keys()) if project else []
+    run_results = []
+    for run_id in [part.strip() for part in run_ids.split(",") if part.strip()]:
+        try:
+            run_results.append(runner_service.get_run(conn, run_id))
+        except QawError:
+            continue
+    return render_page(
+        request,
+        conn,
+        "suite_detail.html",
+        current_project=project,
+        suite=suite,
+        envs=envs,
+        steps_json=json.dumps(suite.steps, ensure_ascii=False, indent=2),
+        run_results=run_results,
+    )
+
+
+@router.post("/{suite_id}/edit")
+async def edit_suite_route(
+    request: Request,
+    suite_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    form = await request.form()
+    suite_service.update_suite(
+        conn,
+        suite_id,
+        name=str(form.get("name") or ""),
+        description=str(form.get("description") or ""),
+        environment=str(form.get("environment") or "").strip(),
+        steps=_parse_steps_json(str(form.get("steps_json") or "")),
+    )
+    return RedirectResponse(f"/suites/{suite_id}", status_code=303)
+
+
+@router.post("/{suite_id}/run")
+async def run_suite_route(
+    request: Request,
+    suite_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    form = await request.form()
+    confirmed = str(form.get("confirmed", "")).lower() in {"1", "true", "on"}
+    # 同步按序执行：每步等上一步到终态再入队下一步，由 Web 后台 Worker
+    # 执行任务；执行完重定向到详情页并带回各步 run_id 展示结果。
+    result = suite_service.run_suite(
+        conn,
+        suite_id,
+        operator=current_operator(request),
+        confirmed=confirmed,
+    )
+    run_ids = ",".join(step.run_id for step in result.steps if step.run_id)
+    suffix = f"?run_ids={run_ids}" if run_ids else ""
+    return RedirectResponse(f"/suites/{suite_id}{suffix}", status_code=303)
+
+
+@router.post("/{suite_id}/delete")
+def delete_suite_route(suite_id: str, conn: DbConn) -> RedirectResponse:
+    suite_service.delete_suite(conn, suite_id)
+    return RedirectResponse("/suites", status_code=303)
diff --git a/qaw/interfaces/web/templates/base.html b/qaw/interfaces/web/templates/base.html
index 84c9b60..f8925d1 100644
--- a/qaw/interfaces/web/templates/base.html
+++ b/qaw/interfaces/web/templates/base.html
@@ -24,6 +24,10 @@
       <a href="/recipes" class="nav-item {% if request.url.path.startswith('/recipes') %}active{% endif %}"><span class="nav-icon">⚙</span>造数与工具</a>
       <a href="/runs" class="nav-item {% if request.url.path.startswith('/runs') %}active{% endif %}"><span class="nav-icon">▶</span>执行台</a>
       <a href="/drafts" class="nav-item {% if request.url.path.startswith('/drafts') %}active{% endif %}"><span class="nav-icon">✎</span>草案工作台</a>
+      <a href="/suites" class="nav-item {% if request.url.path.startswith('/suites') %}active{% endif %}"><span class="nav-icon">▤</span>编排套件</a>
+      <a href="/defects" class="nav-item {% if request.url.path.startswith('/defects') %}active{% endif %}"><span class="nav-icon">⚠</span>缺陷归因</a>
+      <a href="/knowledge" class="nav-item {% if request.url.path.startswith('/knowledge') %}active{% endif %}"><span class="nav-icon">✦</span>知识库</a>
+      <a href="/chat" class="nav-item {% if request.url.path.startswith('/chat') %}active{% endif %}"><span class="nav-icon">✆</span>AI 助手</a>
     </nav>
     <div class="sidebar-foot">Phase 1 MVP · 本地单机</div>
   </aside>
diff --git a/qaw/interfaces/web/templates/cases.html b/qaw/interfaces/web/templates/cases.html
index f23758e..afd067d 100644
--- a/qaw/interfaces/web/templates/cases.html
+++ b/qaw/interfaces/web/templates/cases.html
@@ -4,7 +4,7 @@
 <div class="page-head">
   <div>
     <h1>用例语义树</h1>
-    <p class="subtitle">点击左侧产品与模块目录，结合关键词、marker 与最近状态检索用例。</p>
+    <p class="subtitle">点击左侧产品与模块目录，结合关键词、marker 与最近状态检索用例；勾选用例后可“去执行”，或点“存为套件”把选中的 nodeid 存为编排套件。</p>
   </div>
   {% if current_project %}
   <form method="post" action="/index/sync" class="inline-form">
diff --git a/qaw/interfaces/web/templates/chat.html b/qaw/interfaces/web/templates/chat.html
new file mode 100644
index 0000000..ea37e49
--- /dev/null
+++ b/qaw/interfaces/web/templates/chat.html
@@ -0,0 +1,122 @@
+{% extends "base.html" %}
+{% block title %}AI 助手 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>AI 助手</h1>
+    <p class="subtitle">内嵌对话助手：只能调用 {{ tools | length }} 个窄口工具（与 MCP 共用同一套定义），没有通用文件读写与 shell 工具；工具调用每步上限 8 步。</p>
+  </div>
+</div>
+
+{% if not key_status.configured %}
+  <div class="alert alert-warn">
+    <strong>未配置模型，不可用。</strong>
+    <p>请先在下方保存模型 Key（只存 instance/keys/ 下文件），或设置环境变量 QAW_MODEL_API_KEY；未配置前助手不会伪装能聊天。</p>
+  </div>
+{% else %}
+  <div class="alert alert-ok">
+    <strong>模型已配置</strong>（来源：{% if key_status.source == 'env' %}环境变量{% else %}Key 文件{% endif %}，Key：<code>{{ key_status.masked }}</code>）。
+  </div>
+{% endif %}
+{% if key_saved %}
+  <div class="alert alert-ok">模型 Key 已保存到 instance/keys/ 下文件（0600 权限），页面只显示掩码。</div>
+{% endif %}
+
+<section class="panel">
+  <div class="panel-head"><h2>模型配置</h2></div>
+  <form method="post" action="/chat/key" class="form-grid">
+    <div class="field">
+      <label>模型 Key <span class="required-mark">*</span></label>
+      <input type="password" name="api_key" autocomplete="off" placeholder="粘贴模型 Key（保存后只显示掩码）">
+      <p class="hint">只写入 instance/keys/model.key（0600），不存库、不进日志；当前：<code>{{ key_status.masked or '未配置' }}</code></p>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">保存 Key</button>
+    </div>
+  </form>
+</section>
+
+<div class="panel">
+  <div class="panel-head"><h2>对话</h2></div>
+  {% if sessions %}
+    <p class="muted">历史会话：
+      {% for item in sessions %}
+        <a href="/chat?session_id={{ item.session_id }}"><code>{{ item.session_id[:8] }}</code>{% if item.preview %} · {{ item.preview }}{% endif %}</a>{% if not loop.last %} | {% endif %}
+      {% endfor %}
+    </p>
+  {% endif %}
+
+  {% if session and session.messages %}
+    {% for msg in session.messages %}
+      <div class="panel" style="margin-bottom: 10px;">
+        <p><strong>{% if msg.role == 'user' %}你{% else %}助手{% endif %}</strong></p>
+        <p style="white-space: pre-wrap;">{{ msg.content }}</p>
+        {% if msg.links %}
+          <p>
+            {% for link in msg.links %}
+              <a class="btn btn-ghost" href="{{ link.url }}">{% if link.kind == 'draft' %}查看草案 {{ link.id }}{% else %}查看执行 {{ link.id }}{% endif %}</a>
+            {% endfor %}
+          </p>
+        {% endif %}
+        {% if msg.tool_calls %}
+          <details open>
+            <summary>工具调用（{{ msg.tool_calls | length }} 步）</summary>
+            {% for call in msg.tool_calls %}
+              <div style="margin-top: 8px;">
+                <p><code>{{ call.step }}. {{ call.tool_name }}</code>
+                  {% if call.ok %}<span class="badge badge-ok">成功</span>{% else %}<span class="badge badge-danger">失败</span>{% endif %}
+                </p>
+                <p class="muted">入参</p>
+                <pre>{{ call.arguments | pretty_json }}</pre>
+                <p class="muted">结果</p>
+                <pre>{{ call.result | pretty_json }}</pre>
+              </div>
+            {% endfor %}
+          </details>
+        {% endif %}
+        {% if msg.stopped_reason %}
+          <p class="muted">停止原因：<code>{{ msg.stopped_reason }}</code></p>
+        {% endif %}
+      </div>
+    {% endfor %}
+  {% else %}
+    <div class="empty-state slim">还没有消息。先确认模型已配置，再输入问题，例如“列出已挂载项目”。</div>
+  {% endif %}
+
+  <form method="post" action="/chat" class="form-grid">
+    <input type="hidden" name="session_id" value="{{ session_id }}">
+    <div class="field">
+      <label>模型服务地址（base_url）</label>
+      <input type="text" name="base_url" value="{{ base_url }}" placeholder="https://api.openai.com/v1">
+    </div>
+    <div class="field">
+      <label>模型（model）</label>
+      <input type="text" name="model" value="{{ model }}" placeholder="gpt-4o-mini">
+    </div>
+    <div class="field field-wide">
+      <label>消息 <span class="required-mark">*</span></label>
+      <textarea name="message" rows="3" required placeholder="例如：列出已挂载项目，并找出未覆盖的接口"></textarea>
+      <p class="hint">每轮工具调用上限 8 步；同一工具用相同参数连续失败 2 次会自动中断并说明原因。</p>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary" {% if not key_status.configured %}disabled title="未配置模型，不可用"{% endif %}>发送</button>
+    </div>
+  </form>
+</div>
+
+<section class="panel">
+  <div class="panel-head"><h2>可用工具（与 MCP 共用）</h2></div>
+  <table class="table compact">
+    <thead><tr><th>工具</th><th>说明</th><th>权限</th></tr></thead>
+    <tbody>
+    {% for tool in tools %}
+      <tr>
+        <td><code>{{ tool.name }}</code></td>
+        <td>{{ tool.description }}</td>
+        <td>{{ tool.permission }}</td>
+      </tr>
+    {% endfor %}
+    </tbody>
+  </table>
+</section>
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/defect_detail.html b/qaw/interfaces/web/templates/defect_detail.html
new file mode 100644
index 0000000..8c384c3
--- /dev/null
+++ b/qaw/interfaces/web/templates/defect_detail.html
@@ -0,0 +1,68 @@
+{% extends "base.html" %}
+{% block title %}缺陷 {{ defect.id }} · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>{{ defect.title }} <span class="badge {% if defect.category == 'env_block' %}badge-warn{% elif defect.category == 'bug' %}badge-danger{% elif defect.category == 'flaky' %}badge-info{% else %}badge-neutral{% endif %}">{{ category_labels.get(defect.category, defect.category) }}</span> <span class="badge {% if defect.status == 'fixed' or defect.status == 'closed' %}badge-ok{% elif defect.status == 'confirmed' %}badge-info{% else %}badge-neutral{% endif %}">{{ status_labels.get(defect.status, defect.status) }}</span></h1>
+    <p class="subtitle"><code>{{ defect.id }}</code>{% if defect.nodeid %} · 失败用例 <code>{{ defect.nodeid }}</code>{% endif %}{% if defect.run_id %} · 执行记录 <a href="/runs/{{ defect.run_id }}"><code>{{ defect.run_id }}</code></a>{% endif %}</p>
+  </div>
+  <div class="page-actions">
+    <a class="btn" href="/defects">← 返回缺陷列表</a>
+    {% if defect.run_id %}
+      <a class="btn" href="/runs/{{ defect.run_id }}/report.md">下载 Markdown 报告</a>
+    {% endif %}
+  </div>
+</div>
+
+<section class="panel">
+  <div class="panel-head"><h2>缺陷信息</h2></div>
+  <dl class="detail-list">
+    <dt>严重程度</dt><dd>{{ defect.severity }}</dd>
+    <dt>归因分类</dt><dd>{{ category_labels.get(defect.category, defect.category) }}（{{ defect.category }}）</dd>
+    <dt>状态</dt><dd>{{ status_labels.get(defect.status, defect.status) }}</dd>
+    <dt>负责人</dt><dd>{{ defect.owner or '-' }}</dd>
+    <dt>创建时间</dt><dd>{{ defect.created_at | localtime }}</dd>
+    <dt>更新时间</dt><dd>{{ defect.updated_at | localtime }}</dd>
+  </dl>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>根因分析</h2></div>
+  {% if defect.root_cause %}
+    <p>{{ defect.root_cause }}</p>
+  {% else %}
+    <div class="empty-state slim">暂未填写根因分析。</div>
+  {% endif %}
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>回归清单</h2><span class="muted">共 {{ defect.regression_list | length }} 条</span></div>
+  {% if not defect.regression_list %}
+    <div class="empty-state slim">暂无回归清单，无法重跑。</div>
+  {% else %}
+    <ul>
+      {% for nodeid in defect.regression_list %}
+        <li><code>{{ nodeid }}</code></li>
+      {% endfor %}
+    </ul>
+    <form method="post" action="/defects/{{ defect.id }}/rerun" class="inline-form">
+      <label class="inline-label">执行环境
+        <select name="env">
+          {% for env in envs %}<option value="{{ env }}">{{ env }}</option>{% else %}<option value="">未配置环境</option>{% endfor %}
+        </select>
+      </label>
+      <button type="submit" class="btn btn-primary">一键重跑回归清单</button>
+    </form>
+    <p class="hint">重跑只通过执行队列入队（pytest 任务），由 Worker 异步执行，不直接写目标仓库。</p>
+  {% endif %}
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>证据预览</h2><span class="muted">断言与 HTTP 轨迹已脱敏</span></div>
+  {% if defect.evidence_md %}
+    <pre class="code-block">{{ defect.evidence_md }}</pre>
+  {% else %}
+    <div class="empty-state slim">暂无证据。</div>
+  {% endif %}
+</section>
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/defects.html b/qaw/interfaces/web/templates/defects.html
new file mode 100644
index 0000000..4f48462
--- /dev/null
+++ b/qaw/interfaces/web/templates/defects.html
@@ -0,0 +1,78 @@
+{% extends "base.html" %}
+{% block title %}缺陷归因 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>缺陷归因与回归</h1>
+    <p class="subtitle">失败用例按环境阻塞 / 真实缺陷等归类，回归清单只通过执行队列重跑，绝不直接写目标仓库。</p>
+  </div>
+</div>
+
+{% if not current_project %}
+  <div class="empty-state panel">
+    <h2>暂无挂载项目</h2>
+    <p>请先执行 <code>qaw project add &lt;项目路径&gt;</code> 挂载项目。</p>
+  </div>
+{% else %}
+<section class="panel">
+  <div class="panel-head"><h2>一键生成 Bug 草稿</h2></div>
+  <form method="post" action="/defects/from-run" class="form-grid">
+    <div class="field">
+      <label>执行记录 ID <span class="required-mark">*</span></label>
+      <input type="text" name="run_id" required placeholder="如 run-finished">
+    </div>
+    <div class="field">
+      <label>失败用例 nodeid <span class="required-mark">*</span></label>
+      <input type="text" name="nodeid" required placeholder="如 tests/api/test_order.py::test_create">
+    </div>
+    <div class="field">
+      <label>缺陷标题（可选）</label>
+      <input type="text" name="title" placeholder="留空则自动生成“项目名 用例执行失败：nodeid”">
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">生成 Bug 草稿</button>
+    </div>
+  </form>
+  <p class="hint">生成时自动调用归因分类（环境阻塞 / 真实缺陷等），并组装断言与脱敏 HTTP 证据、回归清单；Markdown 报告可在缺陷详情页下载。</p>
+</section>
+
+<section class="panel">
+  <div class="panel-head">
+    <h2>缺陷列表</h2>
+    <span class="muted">共 {{ defects | length }} 条</span>
+  </div>
+  <div class="tab-row">
+    <a class="tab {% if not category %}active{% endif %}" href="/defects{% if status %}?status={{ status }}{% endif %}">全部分类</a>
+    {% for key, label in category_labels.items() %}
+      <a class="tab {% if category == key %}active{% endif %}" href="/defects?category={{ key }}{% if status %}&amp;status={{ status }}{% endif %}">{{ label }}</a>
+    {% endfor %}
+  </div>
+  <div class="tab-row">
+    <a class="tab {% if not status %}active{% endif %}" href="/defects{% if category %}?category={{ category }}{% endif %}">全部状态</a>
+    {% for key, label in status_labels.items() %}
+      <a class="tab {% if status == key %}active{% endif %}" href="/defects?status={{ key }}{% if category %}&amp;category={{ category }}{% endif %}">{{ label }}</a>
+    {% endfor %}
+  </div>
+  {% if not defects %}
+    <div class="empty-state slim">暂无缺陷，先在上方从失败执行记录生成一份 Bug 草稿，或用 MCP 创建。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>缺陷</th><th>归因分类</th><th>状态</th><th>失败用例</th><th>执行记录</th><th>负责人</th><th>更新时间</th></tr></thead>
+      <tbody>
+      {% for defect in defects %}
+        <tr>
+          <td><a href="/defects/{{ defect.id }}">{{ defect.title }}</a></td>
+          <td><span class="badge {% if defect.category == 'env_block' %}badge-warn{% elif defect.category == 'bug' %}badge-danger{% elif defect.category == 'flaky' %}badge-info{% else %}badge-neutral{% endif %}">{{ category_labels.get(defect.category, defect.category) }}</span></td>
+          <td><span class="badge {% if defect.status == 'fixed' or defect.status == 'closed' %}badge-ok{% elif defect.status == 'confirmed' %}badge-info{% else %}badge-neutral{% endif %}">{{ status_labels.get(defect.status, defect.status) }}</span></td>
+          <td><code>{{ defect.nodeid or '-' }}</code></td>
+          <td>{% if defect.run_id %}<a href="/runs/{{ defect.run_id }}"><code>{{ defect.run_id }}</code></a>{% else %}-{% endif %}</td>
+          <td>{{ defect.owner or '-' }}</td>
+          <td>{{ defect.updated_at | localtime }}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/endpoints.html b/qaw/interfaces/web/templates/endpoints.html
index 628986c..e6e43ef 100644
--- a/qaw/interfaces/web/templates/endpoints.html
+++ b/qaw/interfaces/web/templates/endpoints.html
@@ -14,6 +14,20 @@ <h1>接口契约与覆盖</h1>
 </div>
 {% endif %}
 
+{% if synced %}
+<div class="alert alert-ok">
+  Apifox 在线同步成功：版本 <strong>{{ sync_version }}</strong>，接口数 <strong>{{ sync_count }}</strong>，
+  新增 <strong>{{ sync_added }}</strong>，修改 <strong>{{ sync_modified }}</strong>，删除 <strong>{{ sync_removed }}</strong>，
+  覆盖缺口 <strong>{{ sync_gaps }}</strong>，快照 <code>{{ synced }}</code>。
+</div>
+{% endif %}
+
+{% if config_saved %}
+<div class="alert alert-ok">
+  Apifox 配置已保存。Token 只存于 instance/keys/（文件权限 0600），不写入数据库，页面只显示掩码。
+</div>
+{% endif %}
+
 <section class="panel">
   <div class="panel-head"><h2>导入 OpenAPI / Apifox</h2></div>
   <form method="post" action="/endpoints/import" enctype="multipart/form-data" class="form-grid import-form">
@@ -35,6 +49,50 @@ <h1>接口契约与覆盖</h1>
   </form>
 </section>
 
+<section class="panel">
+  <div class="panel-head"><h2>Apifox 在线同步</h2></div>
+  <p class="muted">只读拉取：POST /v1/projects/{Apifox 项目 ID}/export-openapi，不写回 Apifox；按快照增量 Diff，不清空重插。</p>
+  <form method="post" action="/endpoints/apifox-config" class="form-grid import-form">
+    <div class="field">
+      <label>Apifox 项目 ID <span class="required-mark">*</span></label>
+      <input type="text" name="apifox_project_id" placeholder="如 4051641" value="{{ apifox_config.apifox_project_id if apifox_config else '' }}">
+    </div>
+    <div class="field">
+      <label>Access Token（只读）</label>
+      <input type="password" name="access_token" placeholder="留空则保留已保存的 Token" autocomplete="off">
+      {% if apifox_config and apifox_config.has_token %}
+      <small class="muted">已配置 Token：<code>{{ apifox_config.token_masked }}</code>（仅显示掩码）</small>
+      {% else %}
+      <small class="muted">尚未配置 Token，保存后只显示掩码。</small>
+      {% endif %}
+    </div>
+    <div class="field">
+      <label>服务地址</label>
+      <input type="text" name="base_url" placeholder="https://api.apifox.com" value="{{ apifox_config.base_url if apifox_config else 'https://api.apifox.com' }}">
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn">保存 Apifox 配置</button>
+    </div>
+  </form>
+  <form method="post" action="/endpoints/apifox-sync" class="form-grid import-form">
+    <div class="field">
+      <label>同步版本标签（可选）</label>
+      <input type="text" name="version_label" placeholder="留空自动生成，如 apifox-20261206-120000">
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">在线同步</button>
+    </div>
+  </form>
+  {% if coverage_gaps %}
+  <div class="panel-head"><h2>覆盖率缺口（本次变更中尚未被用例覆盖）</h2></div>
+  <ul>
+    {% for gap in coverage_gaps %}
+    <li><code>{{ gap.method }} {{ gap.path }}</code> · {{ gap.change_status }} · {{ gap.summary or '' }}</li>
+    {% endfor %}
+  </ul>
+  {% endif %}
+</section>
+
 <section class="panel">
   <form
     class="filters"
diff --git a/qaw/interfaces/web/templates/knowledge.html b/qaw/interfaces/web/templates/knowledge.html
new file mode 100644
index 0000000..7f9b037
--- /dev/null
+++ b/qaw/interfaces/web/templates/knowledge.html
@@ -0,0 +1,99 @@
+{% extends "base.html" %}
+{% block title %}知识库 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>跨会话知识库</h1>
+    <p class="subtitle">沉淀环境特性、不稳定判定、缺陷模式、契约变更与业务规则，供后续归因与用例生成复用。同主题同标题再次保存会更新原条目。</p>
+  </div>
+</div>
+
+{% if not current_project %}
+  <div class="empty-state panel">
+    <h2>暂无挂载项目</h2>
+    <p>请先执行 <code>qaw project add &lt;项目路径&gt;</code> 挂载项目。</p>
+  </div>
+{% else %}
+<section class="panel">
+  <div class="panel-head"><h2>搜索知识库</h2></div>
+  <form method="get" action="/knowledge" class="form-grid">
+    <div class="field">
+      <label>关键词</label>
+      <input type="text" name="q" value="{{ q }}" placeholder="按标题或内容搜索">
+    </div>
+    <div class="field">
+      <label>主题</label>
+      <select name="topic">
+        <option value="">全部主题</option>
+        {% for key, label in topic_labels.items() %}
+          <option value="{{ key }}" {% if topic == key %}selected{% endif %}>{{ label }}</option>
+        {% endfor %}
+      </select>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">搜索</button>
+      <a class="btn" href="/knowledge">清空</a>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>{% if edit_entry %}编辑知识条目{% else %}新建知识条目{% endif %}</h2></div>
+  <form method="post" action="/knowledge" class="form-grid">
+    <div class="field">
+      <label>主题 <span class="required-mark">*</span></label>
+      <select name="topic" required>
+        {% for key, label in topic_labels.items() %}
+          <option value="{{ key }}" {% if edit_entry and edit_entry.topic == key %}selected{% endif %}>{{ label }}</option>
+        {% endfor %}
+      </select>
+    </div>
+    <div class="field">
+      <label>标题 <span class="required-mark">*</span></label>
+      <input type="text" name="title" required value="{{ edit_entry.title if edit_entry else '' }}" placeholder="如 订单创建前校验金额">
+    </div>
+    <div class="field">
+      <label>标签（逗号分隔）</label>
+      <input type="text" name="tags" value="{{ edit_entry.tags | join(', ') if edit_entry else '' }}" placeholder="如 env, timeout">
+    </div>
+    <div class="field">
+      <label>复核人</label>
+      <input type="text" name="verified_by" value="{{ edit_entry.verified_by if edit_entry else operator }}" placeholder="留空则使用当前操作人">
+    </div>
+    <div class="field field-wide">
+      <label>内容（Markdown） <span class="required-mark">*</span></label>
+      <textarea name="content_md" rows="6" required placeholder="写清楚现象、结论与复核依据">{{ edit_entry.content_md if edit_entry else '' }}</textarea>
+      {% if edit_entry %}<p class="hint">正在编辑条目 <code>{{ edit_entry.id }}</code>；保存后按主题 + 标题更新原条目。<a href="/knowledge">取消编辑</a></p>{% endif %}
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">{% if edit_entry %}保存修改{% else %}保存条目{% endif %}</button>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head">
+    <h2>知识条目</h2>
+    <span class="muted">共 {{ entries | length }} 条</span>
+  </div>
+  {% if not entries %}
+    <div class="empty-state slim">暂无知识条目，先在上方新建一条，或调整搜索条件。</div>
+  {% else %}
+    {% for entry in entries %}
+    <details class="case-result" open>
+      <summary>
+        <span class="badge badge-info">{{ topic_labels.get(entry.topic, entry.topic) }}</span>
+        <strong>{{ entry.title }}</strong>
+        <span class="muted">{{ entry.updated_at | localtime }}{% if entry.verified_by %} · 复核：{{ entry.verified_by }}{% endif %}</span>
+      </summary>
+      {% if entry.tags %}
+        <p class="muted">标签：{% for tag in entry.tags %}<code>{{ tag }}</code>{% if not loop.last %}、{% endif %}{% endfor %}</p>
+      {% endif %}
+      <pre class="code-block">{{ entry.content_md }}</pre>
+      <p><a class="btn" href="/knowledge?edit_id={{ entry.id }}">编辑条目</a></p>
+    </details>
+    {% endfor %}
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/partials/_case_cards.html b/qaw/interfaces/web/templates/partials/_case_cards.html
index 227b7d2..5e57287 100644
--- a/qaw/interfaces/web/templates/partials/_case_cards.html
+++ b/qaw/interfaces/web/templates/partials/_case_cards.html
@@ -32,6 +32,13 @@ <h3><a href="/cases/{{ case.id }}">{{ case.title }}</a></h3>
   <div class="selection-bar">
     <span>已勾选 <strong id="selected-count">0</strong> 条用例</span>
     <button type="submit" class="btn btn-primary">去执行 →</button>
+    <input type="text" name="suite_name" placeholder="套件名称（可选）" maxlength="120" aria-label="套件名称">
+    {% if envs %}
+    <select name="environment" aria-label="套件执行环境">
+      {% for env in envs %}<option value="{{ env }}">{{ env }}</option>{% endfor %}
+    </select>
+    {% endif %}
+    <button type="submit" formaction="/suites/new" formmethod="post" class="btn">存为套件</button>
   </div>
 </form>
 {% if filters.offset > 0 or page.total > (filters.limit + filters.offset) %}
diff --git a/qaw/interfaces/web/templates/suite_detail.html b/qaw/interfaces/web/templates/suite_detail.html
new file mode 100644
index 0000000..fb0c0f7
--- /dev/null
+++ b/qaw/interfaces/web/templates/suite_detail.html
@@ -0,0 +1,96 @@
+{% extends "base.html" %}
+{% from "macros.html" import run_status %}
+{% block title %}套件 {{ suite.name }} · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>套件详情</h1>
+    <p class="subtitle"><code>{{ suite.id }}</code> · 环境 <code>{{ suite.environment }}</code> · 创建人 {{ suite.created_by }} · 更新 {{ suite.updated_at | localtime }}</p>
+  </div>
+  <div class="page-actions">
+    <a class="btn" href="/suites">← 返回套件列表</a>
+  </div>
+</div>
+
+{% if run_results %}
+<section class="panel">
+  <div class="panel-head"><h2>最近一次执行结果</h2><span class="muted">共 {{ run_results | length }} 步</span></div>
+  <table class="table compact">
+    <thead><tr><th>步骤</th><th>类型</th><th>执行记录</th><th>结果</th><th>通过 / 失败 / 跳过</th></tr></thead>
+    <tbody>
+    {% for run in run_results %}
+      <tr>
+        <td>{{ loop.index }}</td>
+        <td>{{ run.run_type }}</td>
+        <td><a href="/runs/{{ run.id }}"><code>{{ run.id }}</code></a><div class="muted">{{ run.target_ref }}</div></td>
+        <td>{{ run_status(run.status) }}</td>
+        <td>{{ run.summary.passed }} / {{ run.summary.failed }} / {{ run.summary.skipped }}</td>
+      </tr>
+    {% endfor %}
+    </tbody>
+  </table>
+</section>
+{% endif %}
+
+<section class="panel">
+  <div class="panel-head"><h2>一键执行</h2></div>
+  <form method="post" action="/suites/{{ suite.id }}/run" class="inline-form">
+    <label class="checkbox-line"><input type="checkbox" name="confirmed" value="1"> 确认执行危险 Recipe 步骤（如有）</label>
+    <button type="submit" class="btn btn-primary">执行套件</button>
+  </form>
+  <p class="hint">按序执行：每步经执行队列入队，等上一步到终态（通过/失败/取消/错误）再入队下一步；失败步骤后停止。执行只通过队列调度，不直接写目标仓库。</p>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>步骤（共 {{ suite.steps | length }} 步）</h2></div>
+  {% if not suite.steps %}
+    <div class="empty-state slim">该套件暂无步骤。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>#</th><th>类型</th><th>引用</th><th>显示名</th><th>参数</th><th>失败时</th></tr></thead>
+      <tbody>
+      {% for step in suite.steps %}
+        <tr>
+          <td>{{ loop.index }}</td>
+          <td>{% if step.kind == 'recipe' %}Recipe{% else %}pytest{% endif %}</td>
+          <td><code>{{ step.recipe_id or step.target or step.ref or '-' }}</code></td>
+          <td>{{ step.name or '-' }}</td>
+          <td><code>{{ step.params | pretty_json if step.params else '-' }}</code></td>
+          <td>{% if step.stop_on_fail is false %}继续{% else %}停止{% endif %}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>编辑套件</h2></div>
+  <form method="post" action="/suites/{{ suite.id }}/edit" class="form-grid">
+    <div class="field">
+      <label>套件名称 <span class="required-mark">*</span></label>
+      <input type="text" name="name" required maxlength="120" value="{{ suite.name }}">
+    </div>
+    <div class="field">
+      <label>执行环境 <span class="required-mark">*</span></label>
+      <select name="environment" required>
+        {% for env in envs %}<option value="{{ env }}" {% if env == suite.environment %}selected{% endif %}>{{ env }}</option>{% endfor %}
+      </select>
+    </div>
+    <div class="field field-wide">
+      <label>描述</label>
+      <input type="text" name="description" maxlength="300" value="{{ suite.description }}">
+    </div>
+    <div class="field field-wide">
+      <label>步骤 JSON <span class="required-mark">*</span></label>
+      <textarea name="steps_json" rows="10" required class="code-block">{{ steps_json }}</textarea>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">保存修改</button>
+    </div>
+  </form>
+  <form method="post" action="/suites/{{ suite.id }}/delete" class="inline-form" onsubmit="return confirm('确认删除该套件？已产生的执行记录不受影响。')">
+    <button type="submit" class="btn btn-danger">删除套件</button>
+  </form>
+</section>
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/suites.html b/qaw/interfaces/web/templates/suites.html
new file mode 100644
index 0000000..8014daa
--- /dev/null
+++ b/qaw/interfaces/web/templates/suites.html
@@ -0,0 +1,74 @@
+{% extends "base.html" %}
+{% block title %}无代码编排套件 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>无代码编排套件</h1>
+    <p class="subtitle">把“Recipe 造数 + 多条 pytest 用例”串成套件，一键按序执行；失败步骤后停止。</p>
+  </div>
+</div>
+
+{% if not current_project %}
+  <div class="empty-state panel">
+    <h2>暂无挂载项目</h2>
+    <p>请先执行 <code>qaw project add &lt;项目路径&gt;</code> 挂载项目。</p>
+  </div>
+{% else %}
+<section class="panel">
+  <div class="panel-head"><h2>新建套件</h2></div>
+  <form method="post" action="/suites" class="form-grid">
+    <div class="field">
+      <label>套件名称 <span class="required-mark">*</span></label>
+      <input type="text" name="name" required maxlength="120" placeholder="如 下单全流程回归">
+    </div>
+    <div class="field">
+      <label>执行环境 <span class="required-mark">*</span></label>
+      <select name="environment" required>
+        {% for env in envs %}<option value="{{ env }}">{{ env }}</option>{% else %}<option value="">未配置环境</option>{% endfor %}
+      </select>
+    </div>
+    <div class="field field-wide">
+      <label>描述</label>
+      <input type="text" name="description" maxlength="300" placeholder="套件用途（可选）">
+    </div>
+    <div class="field field-wide">
+      <label>步骤 JSON <span class="required-mark">*</span></label>
+      <textarea name="steps_json" rows="8" required placeholder='[{"kind": "recipe", "recipe_id": "sample-seed-order", "params": {"amount": 100}}, {"kind": "pytest", "target": "tests/api/order/test_order_create.py::test_create_order_returns_created_status"}]'></textarea>
+      <p class="hint">每步为 recipe（recipe_id + params）或 pytest（target 为 nodeid 或目录，可加 name 显示名、stop_on_fail）；执行时按序入队，等上一步结束再入队下一步。</p>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">创建套件</button>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head">
+    <h2>套件列表</h2>
+    <span class="muted">共 {{ suites | length }} 个</span>
+  </div>
+  {% if not suites %}
+    <div class="empty-state slim">暂无套件，先在上方新建，或在“用例语义树”勾选用例后点“存为套件”。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>套件</th><th>环境</th><th>步骤</th><th>更新时间</th><th>操作</th></tr></thead>
+      <tbody>
+      {% for suite in suites %}
+        <tr>
+          <td><a href="/suites/{{ suite.id }}">{{ suite.name }}</a>{% if suite.description %}<div class="muted">{{ suite.description }}</div>{% endif %}</td>
+          <td><code>{{ suite.environment }}</code></td>
+          <td>{{ suite.steps | length }} 步</td>
+          <td>{{ suite.updated_at | localtime }}</td>
+          <td>
+            <form method="post" action="/suites/{{ suite.id }}/run" class="inline-form">
+              <button type="submit" class="btn btn-primary">执行</button>
+            </form>
+          </td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/playbooks/create_case_from_endpoint.md b/qaw/playbooks/create_case_from_endpoint.md
new file mode 100644
index 0000000..389bf8a
--- /dev/null
+++ b/qaw/playbooks/create_case_from_endpoint.md
@@ -0,0 +1,54 @@
+# Playbook：从接口生成用例草案（create_case_from_endpoint）
+
+> 目标：给定一个已同步的接口定义，生成一份 Spec-First 的 pytest 用例草案 spec，
+> 走草案状态机（提交 → 确认 → 渲染 → 门禁 → 采纳），门禁全绿且人工批准前不写仓库。
+
+## 适用场景
+
+- Apifox / OpenAPI 同步后出现新增或变更接口，需要补用例覆盖。
+- 覆盖率缺口清单里某个接口长期无用例，需要按模板快速起草。
+
+## Input Schema
+
+| 字段 | 类型 | 必填 | 说明 |
+| --- | --- | --- | --- |
+| endpoint_id | string | 是 | 接口 ID（endpoints.id），须已在接口契约页可见 |
+| project_id | string | 是 | 项目 ID（projects.id） |
+| case_title | string | 否 | 用例标题，留空则按“接口方法 + 路径 + 预期”自动生成 |
+| env | string | 否 | 试跑环境，默认项目第一个已声明环境；仅门禁通过后试跑时用 |
+| operator | string | 否 | 操作人，默认 `local` |
+
+## Output Schema
+
+| 字段 | 类型 | 说明 |
+| --- | --- | --- |
+| draft_id | string | 草案 ID（drafts.id），初始状态 `editing` |
+| draft_type | string | 固定为 `pytest_case` |
+| spec | object | 结构化草案：`target_file`、`function_name`、`title`、`action_call`（能力目录中的方法 + 参数）、`assertions`（表达式 + 提示） |
+| target_file | string | 目标用例文件，如 `tests/api/test_order.py` |
+| gate_report | object | 门禁报告：4 道机械门禁各自的通过情况与错误明细（渲染后才有） |
+| diff_text | string | 渲染后的 Unified Diff 预览（采纳前必须人工核对） |
+
+## 步骤
+
+1. 按 `endpoint_id` 取接口定义：方法、路径、请求／响应 Schema、必填字段。
+2. 查能力目录：优先复用已有封装（client／service 方法），禁止重复造轮子；
+   无现成能力时先在草案里标注缺口，不要凭空编造调用。
+3. 按请求 Schema 生成参数：必填字段全覆盖，边界值（空、超长、越界）各取一例；
+   断言只写响应 Schema 能支撑的表达式，禁止断言文档之外的字段。
+4. 提交草案（`draft_type=pytest_case`），在草案工作台确认 spec、渲染并跑 4 道门禁。
+5. 门禁全绿后人工核对 Diff，勾选批准再采纳写入仓库；门禁失败回编辑态改 spec 重跑。
+
+## 红线
+
+- 门禁全绿 + 人工确认前，严禁写目标仓库正式目录；先在临时暂存区跑通并展示 Diff。
+- 模板渲染用 `repr()` 序列化字符串／参数，禁裸拼；草案提交时校验 args 键名与断言表达式，
+  拦截 `eval`／`exec`／`__import__`。
+- 能力目录只索引公开具名函数／方法，跳过私有／魔法／局部函数。
+
+## 相关入口
+
+- 服务：`qaw/core/draft_service.py`（`submit_draft`、`render_and_check_draft`、`apply_draft`）
+- 服务：`qaw/core/catalog_service.py`（能力目录查询）
+- Web：`/endpoints/detail`、`/drafts`、`/drafts/{draft_id}`
+- MCP：`submit_draft`、`render_and_check_draft`、`apply_draft`
diff --git a/qaw/playbooks/sync_apifox_and_fill_gaps.md b/qaw/playbooks/sync_apifox_and_fill_gaps.md
new file mode 100644
index 0000000..ac32139
--- /dev/null
+++ b/qaw/playbooks/sync_apifox_and_fill_gaps.md
@@ -0,0 +1,53 @@
+# Playbook：同步 Apifox 并补齐覆盖缺口（sync_apifox_and_fill_gaps）
+
+> 目标：把 Apifox／OpenAPI 的最新接口快照同步进工作台，输出同步 Diff 与覆盖率缺口清单，
+> 再按缺口逐个起草用例。同步本身只做增量 Diff，不清空重插。
+
+## 适用场景
+
+- 接口文档发布新版本后，需要知道新增／变更／删除了哪些接口。
+- 覆盖率评审前，需要一份“哪些接口还没有用例”的缺口清单。
+
+## Input Schema
+
+| 字段 | 类型 | 必填 | 说明 |
+| --- | --- | --- | --- |
+| project_id | string | 是 | 项目 ID（projects.id） |
+| source_type | string | 否 | 快照来源：`apifox` 或 `openapi_file`，默认 `apifox` |
+| version_label | string | 是 | 本次快照版本标签，如 `v1.2.0`，用于增量 Diff 对照 |
+| file_path | string | 否 | `openapi_file` 来源时的本地文件路径；Apifox 来源时留空走在线拉取 |
+| operator | string | 否 | 操作人，默认 `local` |
+
+## Output Schema
+
+| 字段 | 类型 | 说明 |
+| --- | --- | --- |
+| snapshot_id | string | 本次快照 ID（api_snapshots.id） |
+| endpoint_count | integer | 本次快照接口总数 |
+| diff | object | 同步 Diff：`added`／`changed`／`removed` 三组接口清单（方法 + 路径 + 摘要） |
+| coverage_gaps | object[] | 覆盖率缺口清单，每条含 `endpoint_id`、`method`、`path`、`change_status`、`reason`（如“无关联用例”／“仅有旧版用例”） |
+| suggested_drafts | object[] | 建议起草的用例清单，每条含 `endpoint_id` 与建议标题，可直接转 `create_case_from_endpoint` |
+| diff_summary | object | Diff 汇总：新增／变更／删除的数量统计 |
+
+## 步骤
+
+1. 拉取或读取接口文档，生成快照（`snapshot_id`、`version_label`、接口总数、内容哈希）。
+2. 与上一版本快照做增量 Diff：只输出 added／changed／removed，不清空重插已有接口记录。
+3. 对照用例语义索引（`linked_endpoints`），逐接口判定覆盖状态，输出缺口清单；
+   变更接口即使有用例也列入缺口，标注“仅有旧版用例，需复核”。
+4. 缺口按“新增接口 → 变更接口 → 长期无用例接口”排序，逐条走
+   `create_case_from_endpoint` 起草用例草案。
+5. 同步结论写入知识库（`contract_change` 主题）：版本号、变更接口数、影响到的用例。
+
+## 红线
+
+- 同步按快照版本增量 Diff，禁清空重插；删除接口只标记 `removed`，不删历史用例关联。
+- 缺口清单以接口快照与用例索引为准，不凭印象补数。
+- 起草用例仍走草案状态机与 4 道门禁，门禁全绿 + 人工确认前不写仓库。
+
+## 相关入口
+
+- 服务：`qaw/core/apifox_service.py`（同步与 Diff）、`qaw/core/catalog_service.py`（用例索引）
+- Web：`/endpoints`（接口契约与覆盖）、`/cases`（用例语义树）
+- MCP：Apifox 同步相关工具（见 `qaw/interfaces/mcp/server.py`）
+- 关联 Playbook：`create_case_from_endpoint.md`
diff --git a/qaw/playbooks/triage_failure.md b/qaw/playbooks/triage_failure.md
new file mode 100644
index 0000000..5761a95
--- /dev/null
+++ b/qaw/playbooks/triage_failure.md
@@ -0,0 +1,54 @@
+# Playbook：失败用例归因（triage_failure）
+
+> 目标：对一次失败的 pytest 用例做归因，输出归因分类、证据与建议动作，
+> 沉淀结论到知识库。只读分析 + 可选入队重跑，不直接改目标仓库代码。
+
+## 适用场景
+
+- 执行台出现 failed / error 用例，需要判断是环境问题、真实缺陷还是不稳定用例。
+- 缺陷详情页需要根因分析与回归清单时，先跑本卡再落盘。
+
+## Input Schema
+
+| 字段 | 类型 | 必填 | 说明 |
+| --- | --- | --- | --- |
+| run_id | string | 是 | 失败所在的执行记录 ID（runs.id） |
+| nodeid | string | 是 | 失败用例的 pytest nodeid，如 `tests/api/test_order.py::test_create` |
+| project_id | string | 是 | 项目 ID（projects.id） |
+| operator | string | 否 | 操作人，默认 `local` |
+
+## Output Schema
+
+| 字段 | 类型 | 说明 |
+| --- | --- | --- |
+| category | string | 归因分类：`env_block`（环境阻塞）／`flaky`（不稳定用例）／`bug`（真实缺陷）／`spec_gap`（需求缺口） |
+| evidence_md | string | 证据 Markdown：执行摘要、失败断言、脱敏后的 HTTP 轨迹、错误摘要 |
+| root_cause | string | 根因分析（未确认时为空字符串，由人工补写） |
+| regression_list | string[] | 回归清单：同文件其他用例 nodeid，用于一键重跑 |
+| suggested_action | string | 建议动作：`retry_env`（修环境后重跑）／`create_defect`（生成 Bug 草稿）／`mark_flaky`（记不稳定判定入知识库）／`confirm_spec`（找产品确认需求） |
+| defect_id | string \| null | 已生成 Bug 草稿时的缺陷 ID，否则为空 |
+
+## 步骤
+
+1. 用 `run_id` + `nodeid` 取逐条结果（断言轨迹、HTTP 轨迹、错误摘要）。
+2. 调归因分类：错误含超时／连接拒绝等环境信号 → `env_block`；
+   断言失败且可稳定复现 → `bug`；偶发失败且知识库已有 `flaky_verdict` → `flaky`；
+   预期与需求描述冲突 → `spec_gap`，找产品确认。
+3. 证据必须脱敏：密钥、Token、Authorization 头一律打码后才落盘与展示。
+4. 需要 Bug 草稿时，调 `defect_service.create_defect_from_run` 生成，
+   详情页展示证据预览与 Markdown 报告导出链接（`/runs/{run_id}/report.md`）。
+5. 结论写入知识库（`save_knowledge`）：`flaky` 记 `flaky_verdict`，
+   环境问题记 `env_quirk`，重复出现的失败模式记 `defect_pattern`。
+
+## 红线
+
+- 只读分析：本卡不改目标仓库、不直接跑 pytest，只通过执行队列入队重跑。
+- 证据脱敏是强制项，未脱敏的证据不得写入缺陷与知识库。
+- 分类不是最终结论：`flaky` 须有复现记录或知识库依据支撑，不得仅凭一次失败断言。
+
+## 相关入口
+
+- 服务：`qaw/core/defect_service.py`（`create_defect_from_run`、`export_run_report_md`）
+- 服务：`qaw/core/knowledge_service.py`（`query_knowledge`、`save_knowledge`）
+- Web：`/defects`（列表／生成 Bug 草稿）、`/defects/{defect_id}`（详情／回归重跑）
+- MCP：`create_defect_draft`、`query_knowledge`、`save_knowledge`
diff --git a/tests/test_phase2b_apifox_sync.py b/tests/test_phase2b_apifox_sync.py
new file mode 100644
index 0000000..ba290eb
--- /dev/null
+++ b/tests/test_phase2b_apifox_sync.py
@@ -0,0 +1,601 @@
+"""Phase 2B Apifox 在线同步测试：Core 同步/Diff、配置存储、Web/CLI/MCP 薄层。
+
+只用 /tmp 临时数据目录；HTTP 全部用 httpx.MockTransport 伪造，
+不访问真实 Apifox；Token 全部为测试用假值。
+"""
+
+from __future__ import annotations
+
+import asyncio
+import json
+import logging
+import os
+import sqlite3
+import stat
+from pathlib import Path
+
+import httpx
+import pytest
+
+from qaw.core import QawError
+from qaw.core.apifox_service import (
+    get_apifox_config,
+    save_apifox_config,
+    sync_from_apifox,
+)
+from qaw.core.project_service import register_project
+from qaw.db import connect, init_db
+
+FIXTURES = Path(__file__).resolve().parent / "fixtures"
+SAMPLE_REPO = FIXTURES / "sample_repo"
+EXPORT_FIXTURE = FIXTURES / "apifox_export.json"
+
+FAKE_TOKEN = "apifox-test-token-abcdef123456"
+FAKE_APIFOX_PROJECT_ID = "123"
+
+
+def _connection(tmp_path: Path) -> tuple[sqlite3.Connection, str]:
+    conn = connect(tmp_path / "qaw.sqlite")
+    init_db(conn)
+    project = register_project(conn, str(SAMPLE_REPO))
+    return conn, project.id
+
+
+def _export_document() -> dict:
+    return json.loads(EXPORT_FIXTURE.read_text(encoding="utf-8"))
+
+
+def _transport(document: dict | None = None, status: int = 200, **kwargs) -> httpx.MockTransport:
+    def handler(request: httpx.Request) -> httpx.Response:
+        if "capture" in kwargs:
+            kwargs["capture"].append(request)
+        if document is None:
+            return httpx.Response(status, json={"message": "error"})
+        return httpx.Response(status, json=document)
+
+    return httpx.MockTransport(handler)
+
+
+def _sync(
+    conn: sqlite3.Connection,
+    project_id: str,
+    transport: httpx.MockTransport,
+    **kwargs,
+) -> object:
+    return sync_from_apifox(
+        conn,
+        project_id,
+        project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+        token=FAKE_TOKEN,
+        http_client=transport,
+        version_label=kwargs.pop("version_label", None) or "sync-test",
+        **kwargs,
+    )
+
+
+# ---------------------------------------------------------------------------
+# 在线同步：成功、Diff 分类、增量（禁清空重插）
+# ---------------------------------------------------------------------------
+
+
+def test_sync_posts_export_openapi_and_first_sync_all_added(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    captured: list[httpx.Request] = []
+    transport = _transport(_export_document(), capture=captured)
+    try:
+        result = _sync(conn, project_id, transport)
+        assert len(captured) == 1
+        request = captured[0]
+        assert request.method == "POST"
+        assert str(request.url) == (
+            "https://api.apifox.com/v1/projects/123/export-openapi"
+        )
+        assert request.headers["authorization"] == f"Bearer {FAKE_TOKEN}"
+        assert request.headers["x-apifox-api-version"] == "2024-03-28"
+        body = json.loads(request.content.decode("utf-8"))
+        assert body["scope"] == {"type": "ALL"}
+        assert body["oasVersion"] == "3.0"
+        assert body["exportFormat"] == "JSON"
+        assert body["options"]["includeApifoxExtensionProperties"] is True
+
+        assert result.endpoint_count == 3
+        assert set(result.added) == {
+            "POST /api/v1/orders",
+            "GET /api/v1/orders/{orderId}",
+            "POST /api/v1/wallet/recharge",
+        }
+        assert result.modified == []
+        assert result.removed == []
+        assert result.source_type == "apifox_url"
+        assert result.version_label == "sync-test"
+        # 覆盖率缺口联动：首版全部新增且无关联用例，缺口为 3 条。
+        assert len(result.coverage_gaps) == 3
+        assert {gap.path for gap in result.coverage_gaps} == {
+            "/api/v1/orders",
+            "/api/v1/orders/{orderId}",
+            "/api/v1/wallet/recharge",
+        }
+        row = conn.execute(
+            "SELECT source_type FROM api_snapshots WHERE id = ?",
+            (result.snapshot_id,),
+        ).fetchone()
+        assert row["source_type"] == "apifox_url"
+        assert FAKE_TOKEN not in json.dumps(result.model_dump(mode="json"))
+    finally:
+        conn.close()
+
+
+def test_sync_second_time_no_changes_and_no_gaps(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
+        second = _sync(conn, project_id, _transport(_export_document()), version_label="v2")
+        assert second.added == []
+        assert second.modified == []
+        assert second.removed == []
+        assert second.coverage_gaps == []
+        assert second.endpoint_count == 3
+    finally:
+        conn.close()
+
+
+def test_sync_modified_when_field_type_or_enum_changes(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
+        changed = _export_document()
+        changed["components"]["schemas"]["CreateOrderReq"]["properties"]["amount"] = {
+            "type": "integer"
+        }
+        changed["paths"]["/api/v1/wallet/recharge"]["post"]["requestBody"]["content"][
+            "application/json"
+        ]["schema"]["properties"]["channel"]["enum"] = ["vx"]
+        result = _sync(conn, project_id, _transport(changed), version_label="v2")
+        assert result.added == []
+        assert set(result.modified) == {
+            "POST /api/v1/orders",
+            "POST /api/v1/wallet/recharge",
+        }
+        assert result.removed == []
+        assert len(result.coverage_gaps) == 2
+    finally:
+        conn.close()
+
+
+def test_sync_removed_when_endpoint_disappears(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        _sync(conn, project_id, _transport(_export_document()), version_label="v1")
+        pruned = _export_document()
+        del pruned["paths"]["/api/v1/wallet/recharge"]
+        result = _sync(conn, project_id, _transport(pruned), version_label="v2")
+        assert result.added == []
+        assert result.modified == []
+        assert result.removed == ["POST /api/v1/wallet/recharge"]
+        assert result.coverage_gaps == []
+    finally:
+        conn.close()
+
+
+def test_sync_is_incremental_and_never_wipes_old_rows(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        first = _sync(conn, project_id, _transport(_export_document()), version_label="v1")
+        _sync(conn, project_id, _transport(_export_document()), version_label="v2")
+        pruned = _export_document()
+        del pruned["paths"]["/api/v1/wallet/recharge"]
+        _sync(conn, project_id, _transport(pruned), version_label="v3")
+        assert conn.execute("SELECT COUNT(*) FROM api_snapshots").fetchone()[0] == 3
+        # 3 + 3 + 2 行：旧快照的接口行全部保留，无清空重插。
+        assert conn.execute("SELECT COUNT(*) FROM endpoints").fetchone()[0] == 8
+        assert (
+            conn.execute(
+                "SELECT COUNT(*) FROM endpoints WHERE snapshot_id = ?",
+                (first.snapshot_id,),
+            ).fetchone()[0]
+            == 3
+        )
+    finally:
+        conn.close()
+
+
+# ---------------------------------------------------------------------------
+# 在线同步：失败一律中文错误
+# ---------------------------------------------------------------------------
+
+
+def test_sync_401_404_return_chinese_errors(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        with pytest.raises(QawError) as exc_401:
+            _sync(conn, project_id, _transport(None, status=401))
+        assert "未授权" in exc_401.value.message
+        assert "401" in exc_401.value.message
+        assert FAKE_TOKEN not in str(exc_401.value.message)
+        assert FAKE_TOKEN not in json.dumps(exc_401.value.details)
+
+        with pytest.raises(QawError) as exc_404:
+            _sync(conn, project_id, _transport(None, status=404))
+        assert "项目不存在" in exc_404.value.message
+        assert "404" in exc_404.value.message
+    finally:
+        conn.close()
+
+
+def test_sync_timeout_returns_chinese_error(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+
+    def handler(request: httpx.Request) -> httpx.Response:
+        raise httpx.ConnectTimeout("连接超时", request=request)
+
+    try:
+        with pytest.raises(QawError) as exc_info:
+            sync_from_apifox(
+                conn,
+                project_id,
+                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+                token=FAKE_TOKEN,
+                http_client=httpx.MockTransport(handler),
+                timeout=5,
+                version_label="timeout-test",
+            )
+        assert "超时" in exc_info.value.message
+        assert "5" in exc_info.value.message
+    finally:
+        conn.close()
+
+
+def test_sync_invalid_document_returns_chinese_error(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+
+    def bad_json_handler(request: httpx.Request) -> httpx.Response:
+        return httpx.Response(200, content=b"not json", headers={"Content-Type": "application/json"})
+
+    def no_paths_handler(request: httpx.Request) -> httpx.Response:
+        return httpx.Response(200, json={"openapi": "3.0.3", "info": {"title": "x"}})
+
+    try:
+        with pytest.raises(QawError) as exc_bad:
+            sync_from_apifox(
+                conn,
+                project_id,
+                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+                token=FAKE_TOKEN,
+                http_client=httpx.MockTransport(bad_json_handler),
+                version_label="bad",
+            )
+        assert "不是有效的 JSON" in exc_bad.value.message
+        with pytest.raises(QawError) as exc_paths:
+            sync_from_apifox(
+                conn,
+                project_id,
+                project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+                token=FAKE_TOKEN,
+                http_client=httpx.MockTransport(no_paths_handler),
+                version_label="bad",
+            )
+        assert "缺少 paths" in exc_paths.value.message
+    finally:
+        conn.close()
+
+
+def test_sync_without_config_or_credentials_errors_in_chinese(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    try:
+        with pytest.raises(QawError) as exc_info:
+            sync_from_apifox(
+                conn,
+                project_id,
+                keys_dir=tmp_path / "keys",
+                http_client=_transport(_export_document()),
+            )
+        assert "尚未配置 Apifox" in exc_info.value.message
+    finally:
+        conn.close()
+
+
+# ---------------------------------------------------------------------------
+# 配置存储：0600、只显掩码、Token 不落库、不进日志
+# ---------------------------------------------------------------------------
+
+
+def test_config_save_get_masked_0600_and_token_not_in_db(tmp_path: Path, caplog) -> None:
+    keys_dir = tmp_path / "keys"
+    with caplog.at_level(logging.INFO):
+        saved = save_apifox_config(
+            keys_dir,
+            "sample-shop",
+            project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+            token=FAKE_TOKEN,
+        )
+    target = keys_dir / "apifox-sample-shop.json"
+    assert target.is_file()
+    assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
+    assert saved.token_masked == "apif...3456"
+    assert saved.has_token is True
+    assert FAKE_TOKEN not in saved.token_masked
+
+    loaded = get_apifox_config(keys_dir, "sample-shop")
+    assert loaded is not None
+    assert loaded.token_masked == "apif...3456"
+    assert loaded.apifox_project_id == FAKE_APIFOX_PROJECT_ID
+    assert FAKE_TOKEN not in json.dumps(loaded.model_dump(mode="json"))
+    assert FAKE_TOKEN not in caplog.text
+
+    assert get_apifox_config(keys_dir, "missing-project") is None
+
+    conn, project_id = _connection(tmp_path)
+    try:
+        result = _sync(conn, project_id, _transport(_export_document()))
+        assert result.endpoint_count == 3
+        db_bytes = (tmp_path / "qaw.sqlite").read_bytes()
+        assert FAKE_TOKEN.encode() not in db_bytes
+    finally:
+        conn.close()
+
+
+def test_config_save_rejects_empty_token_and_bad_base_url(tmp_path: Path) -> None:
+    keys_dir = tmp_path / "keys"
+    with pytest.raises(QawError, match="Access Token 不能为空"):
+        save_apifox_config(keys_dir, "sample-shop", project_id_apifox="123", token="  ")
+    with pytest.raises(QawError, match="Apifox 项目 ID 不能为空"):
+        save_apifox_config(keys_dir, "sample-shop", project_id_apifox=" ", token=FAKE_TOKEN)
+    with pytest.raises(QawError, match="http"):
+        save_apifox_config(
+            keys_dir, "sample-shop", project_id_apifox="123", token=FAKE_TOKEN, base_url="ftp://x"
+        )
+
+
+def test_config_save_with_empty_token_reuses_saved_token(tmp_path: Path) -> None:
+    keys_dir = tmp_path / "keys"
+    save_apifox_config(keys_dir, "sample-shop", project_id_apifox="111", token=FAKE_TOKEN)
+    saved = save_apifox_config(keys_dir, "sample-shop", project_id_apifox="222", token=None)
+    assert saved.apifox_project_id == "222"
+    assert saved.token_masked == "apif...3456"
+
+
+def test_sync_uses_saved_config_when_no_token_passed(tmp_path: Path) -> None:
+    conn, project_id = _connection(tmp_path)
+    keys_dir = tmp_path / "keys"
+    save_apifox_config(
+        keys_dir, project_id, project_id_apifox=FAKE_APIFOX_PROJECT_ID, token=FAKE_TOKEN
+    )
+    try:
+        result = sync_from_apifox(
+            conn,
+            project_id,
+            keys_dir=keys_dir,
+            http_client=_transport(_export_document()),
+            version_label="from-config",
+        )
+        assert result.apifox_project_id == FAKE_APIFOX_PROJECT_ID
+        assert result.endpoint_count == 3
+        assert FAKE_TOKEN not in json.dumps(result.model_dump(mode="json"))
+    finally:
+        conn.close()
+
+
+# ---------------------------------------------------------------------------
+# Web：/endpoints 页的在线同步按钮与 Token 配置表单
+# ---------------------------------------------------------------------------
+
+
+def _seed_web_client(tmp_path: Path, monkeypatch):
+    from fastapi.testclient import TestClient
+
+    from qaw.config import WorkbenchConfig
+    from qaw.interfaces.web.app import create_app
+
+    cfg = WorkbenchConfig.from_env(tmp_path / "data")
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        register_project(conn, str(SAMPLE_REPO))
+    finally:
+        conn.close()
+    app = create_app(cfg, start_worker=False)
+    client = TestClient(app)
+    return client, cfg
+
+
+def test_web_endpoints_page_has_sync_button_and_config_form(tmp_path: Path, monkeypatch) -> None:
+    client, _cfg = _seed_web_client(tmp_path, monkeypatch)
+    with client:
+        page = client.get("/endpoints")
+        assert page.status_code == 200
+        assert "在线同步" in page.text
+        assert "/endpoints/apifox-sync" in page.text
+        assert "/endpoints/apifox-config" in page.text
+        assert "保存 Apifox 配置" in page.text
+        assert FAKE_TOKEN not in page.text
+
+
+def test_web_config_save_shows_only_mask_and_sync_route_200(
+    tmp_path: Path, monkeypatch
+) -> None:
+    from qaw.core import apifox_service
+
+    client, cfg = _seed_web_client(tmp_path, monkeypatch)
+    real_sync = apifox_service.sync_from_apifox
+    transport = _transport(_export_document())
+
+    def fake_sync(conn, project_id, **kwargs):
+        kwargs["http_client"] = transport
+        return real_sync(conn, project_id, **kwargs)
+
+    monkeypatch.setattr(apifox_service, "sync_from_apifox", fake_sync)
+    with client:
+        saved = client.post(
+            "/endpoints/apifox-config",
+            data={
+                "apifox_project_id": FAKE_APIFOX_PROJECT_ID,
+                "access_token": FAKE_TOKEN,
+                "base_url": "https://api.apifox.com",
+            },
+            follow_redirects=False,
+        )
+        assert saved.status_code == 303
+        assert saved.headers["location"] == "/endpoints?config_saved=1"
+        config_file = cfg.keys_dir / "apifox-sample-shop.json"
+        assert config_file.is_file()
+        assert stat.S_IMODE(os.stat(config_file).st_mode) == 0o600
+        page = client.get("/endpoints")
+        assert page.status_code == 200
+        assert "apif...3456" in page.text
+        assert FAKE_TOKEN not in page.text
+
+        synced = client.post("/endpoints/apifox-sync", data={}, follow_redirects=False)
+        assert synced.status_code == 303
+        assert "synced=" in synced.headers["location"]
+        assert "sync_added=3" in synced.headers["location"]
+        assert "sync_gaps=3" in synced.headers["location"]
+        result_page = client.get(synced.headers["location"])
+        assert result_page.status_code == 200
+        assert "在线同步成功" in result_page.text
+        assert "覆盖率缺口" in result_page.text
+        assert "/api/v1/orders" in result_page.text
+
+
+def test_web_sync_without_config_returns_chinese_error(tmp_path: Path, monkeypatch) -> None:
+    client, _cfg = _seed_web_client(tmp_path, monkeypatch)
+    with client:
+        response = client.post("/endpoints/apifox-sync", data={}, follow_redirects=False)
+        assert response.status_code == 400
+        assert "尚未配置 Apifox" in response.text
+        assert FAKE_TOKEN not in response.text
+
+
+# ---------------------------------------------------------------------------
+# CLI：qaw apifox sync / config-show（总协调人接线前直接测 apifox_app）
+# ---------------------------------------------------------------------------
+
+
+def _seed_cli_data(tmp_path: Path) -> Path:
+    data_dir = tmp_path / "data"
+    conn = connect(data_dir / "qaw.sqlite")
+    try:
+        init_db(conn)
+        register_project(conn, str(SAMPLE_REPO))
+    finally:
+        conn.close()
+    return data_dir
+
+
+def test_cli_apifox_sync_json(tmp_path: Path, monkeypatch) -> None:
+    from typer.testing import CliRunner
+
+    from qaw.core import apifox_service
+    from qaw.interfaces.cli import apifox_cli
+
+    data_dir = _seed_cli_data(tmp_path)
+    real_sync = apifox_service.sync_from_apifox
+    transport = _transport(_export_document())
+
+    def fake_sync(conn, project_id, **kwargs):
+        kwargs["http_client"] = transport
+        return real_sync(conn, project_id, **kwargs)
+
+    monkeypatch.setattr(apifox_cli, "sync_from_apifox", fake_sync)
+    result = CliRunner().invoke(
+        apifox_cli.apifox_app,
+        [
+            "sync",
+            "sample-shop",
+            "--apifox-project-id",
+            FAKE_APIFOX_PROJECT_ID,
+            "--token",
+            FAKE_TOKEN,
+            "--json",
+        ],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 0, result.output
+    payload = json.loads(result.output)
+    assert payload["endpoint_count"] == 3
+    assert len(payload["added"]) == 3
+    assert len(payload["coverage_gaps"]) == 3
+    assert FAKE_TOKEN not in result.output
+
+
+def test_cli_apifox_config_show_masked(tmp_path: Path) -> None:
+    from typer.testing import CliRunner
+
+    from qaw.interfaces.cli import apifox_cli
+
+    data_dir = _seed_cli_data(tmp_path)
+    keys_dir = data_dir / "keys"
+    save_apifox_config(
+        keys_dir, "sample-shop", project_id_apifox=FAKE_APIFOX_PROJECT_ID, token=FAKE_TOKEN
+    )
+    result = CliRunner().invoke(
+        apifox_cli.apifox_app,
+        ["config-show", "sample-shop", "--json"],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 0, result.output
+    payload = json.loads(result.output)
+    assert payload["token_masked"] == "apif...3456"
+    assert FAKE_TOKEN not in result.output
+
+
+# ---------------------------------------------------------------------------
+# MCP：register_apifox_tools 注册 sync_apifox
+# ---------------------------------------------------------------------------
+
+
+def test_mcp_register_apifox_tools_and_sync(tmp_path: Path, monkeypatch) -> None:
+    pytest.importorskip("mcp")
+    from mcp.server.fastmcp import FastMCP
+
+    from qaw.core import apifox_service
+    from qaw.interfaces.mcp import apifox_tools
+
+    data_dir = _seed_cli_data(tmp_path)
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+    mcp = FastMCP("test-apifox")
+    apifox_tools.register_apifox_tools(mcp)
+    tools = asyncio.run(mcp.list_tools())
+    names = {tool.name for tool in tools}
+    assert {"sync_apifox", "get_apifox_config_status"} <= names
+
+    real_sync = apifox_service.sync_from_apifox
+    transport = _transport(_export_document())
+
+    def fake_sync(conn, project_id, **kwargs):
+        kwargs["http_client"] = transport
+        return real_sync(conn, project_id, **kwargs)
+
+    monkeypatch.setattr(apifox_tools, "sync_from_apifox", fake_sync)
+    result = apifox_tools.sync_apifox(
+        "sample-shop",
+        apifox_project_id=FAKE_APIFOX_PROJECT_ID,
+        token=FAKE_TOKEN,
+    )
+    assert result["ok"] is True
+    assert result["data"]["endpoint_count"] == 3
+    assert len(result["data"]["added"]) == 3
+    assert FAKE_TOKEN not in json.dumps(result)
+
+    status = apifox_tools.get_apifox_config_status("sample-shop")
+    assert status["ok"] is True
+    assert status["data"]["configured"] is False
+
+
+def test_http_client_ignores_broken_proxy_env(tmp_path: Path, monkeypatch) -> None:
+    """环境代理变量含 httpx 无法解析的 NO_PROXY（如 [::1]）时，同步客户端
+    仍能构造，失败应为中文 QawError 而非 InvalidURL 导致的 500。"""
+    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1,[::1]")
+    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:3128")
+    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
+    conn, project_id = _connection(tmp_path)
+    with pytest.raises(QawError) as excinfo:
+        sync_from_apifox(
+            conn,
+            project_id,
+            project_id_apifox=FAKE_APIFOX_PROJECT_ID,
+            token=FAKE_TOKEN,
+            timeout=5,
+        )
+    assert "Apifox 同步失败" in str(excinfo.value) or "超时" in str(excinfo.value)
+    assert FAKE_TOKEN not in str(excinfo.value)
diff --git a/tests/test_phase2b_assistant.py b/tests/test_phase2b_assistant.py
new file mode 100644
index 0000000..ce3ca1f
--- /dev/null
+++ b/tests/test_phase2b_assistant.py
@@ -0,0 +1,609 @@
+"""Phase 2B 2.6 线测试：Web 内嵌 AI 助手。
+
+全部用 Fake 客户端 / httpx MockTransport，绝不用真实 Key、真实网络。
+工具调用走真实注册表（call_tool），但只调只读 / 本地 DB 工具。
+"""
+
+from __future__ import annotations
+
+import asyncio
+import json
+import stat
+from pathlib import Path
+
+import httpx
+import pytest
+from fastapi.testclient import TestClient
+
+pytest.importorskip("mcp")
+
+from qaw.config import WorkbenchConfig
+from qaw.interfaces.assistant import (
+    FORBIDDEN_TOOL_NAMES,
+    PERMISSION_LEVELS,
+    REGISTRY,
+    TOOL_NAMES,
+)
+from qaw.interfaces.assistant.client import (
+    ChatResponse,
+    ModelClientError,
+    OpenAICompatibleClient,
+)
+from qaw.interfaces.assistant.key_store import (
+    key_status,
+    load_api_key,
+    mask_api_key,
+    save_api_key,
+)
+from qaw.interfaces.assistant.service import (
+    ChatResult,
+    StepRecord,
+    find_result_links,
+    run_chat,
+    stored_to_model_messages,
+)
+from qaw.interfaces.assistant.store import (
+    list_sessions,
+    load_session,
+    new_session_id,
+    save_session,
+    validate_session_id,
+)
+from qaw.interfaces.assistant.tool_registry import (
+    call_tool,
+    list_tool_definitions,
+    to_openai_tools,
+)
+from qaw.interfaces.mcp import server as mcp_server
+from qaw.interfaces.web.app import create_app
+from qaw.interfaces.web.routes import chat as chat_routes
+
+SECRET_KEY = "sk-testkey1234"
+
+
+# ---------------------------------------------------------------------------
+# Fake 模型客户端
+# ---------------------------------------------------------------------------
+
+
+class FakeClient:
+    """按脚本返回模型响应的 Fake 客户端；脚本耗尽后返回默认收尾回答。"""
+
+    def __init__(self, responses: list[ChatResponse] | None = None) -> None:
+        self._responses = list(responses or [])
+        self.calls: list[tuple[list, list | None]] = []
+
+    def chat(self, messages, tools=None):
+        self.calls.append((messages, tools))
+        if self._responses:
+            return self._responses.pop(0)
+        return ChatResponse(content="完成")
+
+    def close(self) -> None:
+        pass
+
+
+def _tool_response(name: str, arguments: dict | None = None) -> ChatResponse:
+    return ChatResponse(
+        content=None,
+        tool_calls=[{"id": "call-1", "name": name, "arguments": arguments or {}}],
+    )
+
+
+class AlwaysToolClient:
+    """永远要求调 list_projects 的 Fake 客户端（用于 max_steps 上限测试）。"""
+
+    def __init__(self) -> None:
+        self.calls = 0
+
+    def chat(self, messages, tools=None):
+        self.calls += 1
+        return _tool_response("list_projects")
+
+    def close(self) -> None:
+        pass
+
+
+# ---------------------------------------------------------------------------
+# 工具注册表与 MCP 一致性
+# ---------------------------------------------------------------------------
+
+
+def test_registry_matches_mcp_tool_set() -> None:
+    tools = asyncio.run(mcp_server.mcp.list_tools())
+    mcp_names = {tool.name for tool in tools}
+    # 助手注册表覆盖 MCP 的 17 个核心工具；套件 2 个与 Apifox 2 个扩展
+    # 工具另行注册，不在注册表内，但同样挂在 MCP Server 上。
+    extension = set(mcp_server.SUITE_TOOL_NAMES) | set(mcp_server.APIFOX_TOOL_NAMES)
+    assert set(TOOL_NAMES) == mcp_names - extension
+    assert extension <= mcp_names
+    assert set(REGISTRY) == set(mcp_server.TOOL_NAMES)
+    assert len(TOOL_NAMES) == 17
+    assert len(REGISTRY) == 17
+
+
+def test_registry_shares_same_functions_as_mcp_server() -> None:
+    """助手与 MCP 调同一套工具函数对象，不是复制粘贴的第二份定义。"""
+    for name in TOOL_NAMES:
+        assert REGISTRY[name].func is getattr(mcp_server, f"_{name}"), name
+
+
+def test_registry_has_no_generic_file_or_shell_tools() -> None:
+    assert not (set(REGISTRY) & FORBIDDEN_TOOL_NAMES)
+    for name in REGISTRY:
+        assert "file" not in name and "bash" not in name and "shell" not in name
+
+
+def test_registry_definitions_have_schema_and_permission() -> None:
+    for definition in list_tool_definitions():
+        assert definition.description, definition.name
+        assert definition.permission in PERMISSION_LEVELS
+        assert definition.parameters["type"] == "object"
+        assert isinstance(definition.parameters["properties"], dict)
+        assert isinstance(definition.parameters["required"], list)
+    assert REGISTRY["list_projects"].parameters["required"] == []
+    assert REGISTRY["search_cases"].parameters["required"] == ["project_id"]
+    assert REGISTRY["run_pytest_scope"].parameters["required"] == [
+        "project_id",
+        "env",
+        "targets",
+    ]
+    assert REGISTRY["run_pytest_scope"].parameters["properties"]["targets"] == {
+        "type": "array",
+        "items": {"type": "string"},
+    }
+    assert REGISTRY["submit_draft"].permission == "write_repo"
+    assert REGISTRY["run_recipe"].permission == "exec_test"
+    assert REGISTRY["search_cases"].permission == "read"
+
+
+def test_openai_tools_shape() -> None:
+    tools = to_openai_tools()
+    assert len(tools) == 17
+    assert tools[0]["type"] == "function"
+    assert tools[0]["function"]["name"] == "list_projects"
+
+
+def test_call_tool_unknown_and_bad_arguments() -> None:
+    result = call_tool("read_file", {"path": "/etc/passwd"})
+    assert result["ok"] is False
+    assert result["error"]["code"] == "UNKNOWN_TOOL"
+    result = call_tool("list_projects", {"surprise": 1})
+    assert result["ok"] is False
+    assert result["error"]["code"] == "INVALID_ARGUMENTS"
+
+
+def test_mcp_tools_still_behave(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    assert mcp_server.list_projects() == {"ok": True, "data": []}
+    result = mcp_server.get_run_result("missing")
+    assert result["ok"] is False
+    assert result["error"]["code"] == "NOT_FOUND"
+
+
+# ---------------------------------------------------------------------------
+# 执行循环：max_steps / 连续失败中断
+# ---------------------------------------------------------------------------
+
+
+def test_max_steps_stops_after_eight(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    result = run_chat(AlwaysToolClient(), "列出项目")
+    assert result.steps_used == 8
+    assert len(result.steps) == 8
+    assert result.stopped_reason == "max_steps"
+    assert "8" in result.reply
+    assert all(step.tool_name == "list_projects" for step in result.steps)
+
+
+def test_repeated_same_tool_same_args_failure_interrupts(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    client = FakeClient(
+        [
+            _tool_response("get_run_result", {"run_id": "missing"}),
+            _tool_response("get_run_result", {"run_id": "missing"}),
+            ChatResponse(content="不该到达这里"),
+        ]
+    )
+    result = run_chat(client, "查一个不存在的执行记录")
+    assert result.stopped_reason == "repeated_tool_failure"
+    assert result.steps_used == 2
+    assert "连续" in result.reply and "失败" in result.reply
+    assert "get_run_result" in result.reply
+    assert len(client.calls) == 2  # 中断后不再调模型
+
+
+def test_one_failure_then_success_resets_counter(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    client = FakeClient(
+        [
+            _tool_response("get_run_result", {"run_id": "missing"}),
+            _tool_response("list_projects"),
+            ChatResponse(content="查到了"),
+        ]
+    )
+    result = run_chat(client, "先查错的，再列项目")
+    assert result.stopped_reason is None
+    assert result.reply == "查到了"
+    assert result.steps_used == 2
+    assert [step.ok for step in result.steps] == [False, True]
+
+
+def test_different_arguments_failures_do_not_interrupt(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    client = FakeClient(
+        [
+            _tool_response("get_run_result", {"run_id": "missing-a"}),
+            _tool_response("get_run_result", {"run_id": "missing-b"}),
+            ChatResponse(content="都查不到"),
+        ]
+    )
+    result = run_chat(client, "查两个不存在的执行记录")
+    assert result.stopped_reason is None
+    assert result.reply == "都查不到"
+    assert result.steps_used == 2
+
+
+def test_direct_answer_without_tools() -> None:
+    result = run_chat(FakeClient([ChatResponse(content="你好")]), "你好")
+    assert result.reply == "你好"
+    assert result.steps_used == 0
+    assert result.stopped_reason is None
+
+
+def test_no_client_means_explicitly_unavailable() -> None:
+    result = run_chat(None, "你好")
+    assert result.stopped_reason == "no_api_key"
+    assert "未配置模型，不可用" in result.reply
+
+
+def test_step_records_are_redacted(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    client = FakeClient(
+        [
+            _tool_response("get_run_result", {"run_id": "missing"}),
+            ChatResponse(content="done"),
+        ]
+    )
+    result = run_chat(client, "查记录")
+    assert result.steps[0].to_dict()["arguments"] == {"run_id": "missing"}
+    assert result.steps[0].result["ok"] is False
+
+
+# ---------------------------------------------------------------------------
+# 模型客户端：超时 60s、错误处理、不泄露 Key
+# ---------------------------------------------------------------------------
+
+
+def test_client_timeout_is_60_seconds() -> None:
+    client = OpenAICompatibleClient(SECRET_KEY)
+    assert client.timeout.read == 60.0
+    assert client.timeout.connect == 60.0
+    custom = OpenAICompatibleClient(SECRET_KEY, timeout=5.0)
+    assert custom.timeout.read == 5.0
+
+
+def test_client_timeout_error_is_chinese_and_key_free() -> None:
+    def _handler(request: httpx.Request) -> httpx.Response:
+        raise httpx.ReadTimeout("read timed out", request=request)
+
+    client = OpenAICompatibleClient(
+        SECRET_KEY, transport=httpx.MockTransport(_handler)
+    )
+    with pytest.raises(ModelClientError, match="超时"):
+        client.chat([{"role": "user", "content": "hi"}])
+
+
+def test_client_parses_tool_calls_and_never_returns_key() -> None:
+    seen: dict[str, str] = {}
+
+    def _handler(request: httpx.Request) -> httpx.Response:
+        seen["auth"] = request.headers.get("Authorization", "")
+        return httpx.Response(
+            200,
+            json={
+                "choices": [
+                    {
+                        "message": {
+                            "role": "assistant",
+                            "content": None,
+                            "tool_calls": [
+                                {
+                                    "id": "call-1",
+                                    "type": "function",
+                                    "function": {
+                                        "name": "list_projects",
+                                        "arguments": "{}",
+                                    },
+                                }
+                            ],
+                        }
+                    }
+                ]
+            },
+        )
+
+    client = OpenAICompatibleClient(
+        SECRET_KEY, transport=httpx.MockTransport(_handler)
+    )
+    response = client.chat([{"role": "user", "content": "列出项目"}])
+    assert seen["auth"] == f"Bearer {SECRET_KEY}"
+    assert response.has_tool_calls
+    assert response.tool_calls[0]["name"] == "list_projects"
+    assert SECRET_KEY not in json.dumps(response.tool_calls, ensure_ascii=False)
+    assert SECRET_KEY not in (response.content or "")
+
+
+def test_client_http_error_is_chinese() -> None:
+    def _handler(request: httpx.Request) -> httpx.Response:
+        return httpx.Response(401, json={"error": "bad key"})
+
+    client = OpenAICompatibleClient(
+        SECRET_KEY, transport=httpx.MockTransport(_handler)
+    )
+    with pytest.raises(ModelClientError, match="401"):
+        client.chat([{"role": "user", "content": "hi"}])
+
+
+def test_client_requires_key() -> None:
+    with pytest.raises(ValueError, match="Key"):
+        OpenAICompatibleClient("")
+
+
+# ---------------------------------------------------------------------------
+# Key 存储与脱敏
+# ---------------------------------------------------------------------------
+
+
+def _cfg(tmp_path: Path) -> WorkbenchConfig:
+    return WorkbenchConfig.from_env(tmp_path / "data")
+
+
+def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
+    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
+    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
+    cfg = _cfg(tmp_path)
+    path = save_api_key(cfg, SECRET_KEY)
+    assert path.is_file()
+    assert stat.S_IMODE(path.stat().st_mode) == 0o600
+    assert load_api_key(cfg) == SECRET_KEY
+    assert mask_api_key(SECRET_KEY) == "sk-****1234"
+    assert SECRET_KEY not in mask_api_key(SECRET_KEY)
+    status = key_status(cfg)
+    assert status["configured"] is True
+    assert status["source"] == "file"
+    assert status["masked"] == "sk-****1234"
+    assert SECRET_KEY not in json.dumps(status, ensure_ascii=False)
+
+
+def test_key_env_takes_precedence_over_file(tmp_path, monkeypatch) -> None:
+    cfg = _cfg(tmp_path)
+    save_api_key(cfg, "sk-filekey9999")
+    monkeypatch.setenv("QAW_MODEL_API_KEY", "sk-envkey0000")
+    assert load_api_key(cfg) == "sk-envkey0000"
+    assert key_status(cfg)["source"] == "env"
+    assert key_status(cfg)["masked"] == "sk-****0000"
+
+
+def test_key_status_unconfigured(tmp_path, monkeypatch) -> None:
+    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
+    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
+    cfg = _cfg(tmp_path)
+    assert load_api_key(cfg) is None
+    assert key_status(cfg) == {
+        "configured": False,
+        "source": None,
+        "masked": None,
+        "key_file": str(cfg.keys_dir / "model.key"),
+    }
+
+
+def test_save_empty_key_rejected(tmp_path) -> None:
+    with pytest.raises(ValueError, match="不能为空"):
+        save_api_key(_cfg(tmp_path), "   ")
+
+
+def test_mask_short_key() -> None:
+    assert mask_api_key("abc") == "****"
+    assert mask_api_key("") == ""
+    assert mask_api_key(None) == ""
+
+
+def test_chat_history_file_redacts_sensitive_values(tmp_path) -> None:
+    cfg = _cfg(tmp_path)
+    session_id = new_session_id()
+    save_session(
+        cfg,
+        session_id,
+        [
+            {"role": "user", "content": "hi"},
+            {
+                "role": "assistant",
+                "content": "done",
+                "tool_calls": [
+                    {
+                        "tool_name": "search_cases",
+                        "arguments": {"api_key": SECRET_KEY, "project_id": "demo"},
+                        "result": {"ok": True},
+                    }
+                ],
+            },
+        ],
+    )
+    path = cfg.data_dir / "chat" / f"{session_id}.json"
+    assert path.is_file()
+    assert stat.S_IMODE(path.stat().st_mode) == 0o600
+    assert SECRET_KEY not in path.read_text(encoding="utf-8")
+    assert load_session(cfg, session_id)["messages"][1]["tool_calls"][0]["arguments"][
+        "api_key"
+    ] == "***REDACTED***"
+
+
+# ---------------------------------------------------------------------------
+# 会话存储与结果链接
+# ---------------------------------------------------------------------------
+
+
+def test_session_id_is_uuid_and_validated() -> None:
+    session_id = new_session_id()
+    assert len(session_id) == 32
+    assert validate_session_id(session_id) == session_id
+    with pytest.raises(ValueError, match="无效的会话 ID"):
+        validate_session_id("../escape")
+    with pytest.raises(ValueError, match="无效的会话 ID"):
+        validate_session_id("")
+
+
+def test_session_roundtrip_and_listing(tmp_path) -> None:
+    cfg = _cfg(tmp_path)
+    session_id = new_session_id()
+    save_session(cfg, session_id, [{"role": "user", "content": "列出项目"}])
+    assert load_session(cfg, session_id)["messages"][0]["content"] == "列出项目"
+    assert load_session(cfg, "0" * 32)["messages"] == []
+    sessions = list_sessions(cfg)
+    assert len(sessions) == 1
+    assert sessions[0]["session_id"] == session_id
+    assert sessions[0]["preview"] == "列出项目"
+
+
+def test_find_result_links() -> None:
+    steps = [
+        StepRecord(
+            step=1,
+            tool_name="submit_draft",
+            arguments={},
+            result={"ok": True, "data": {"id": "draft-1"}},
+            ok=True,
+        ),
+        StepRecord(
+            step=2,
+            tool_name="run_recipe",
+            arguments={},
+            result={"ok": True, "data": {"id": "run-9"}},
+            ok=True,
+        ),
+        StepRecord(
+            step=3,
+            tool_name="get_run_result",
+            arguments={},
+            result={"ok": True, "data": {"run_id": "run-9"}},
+            ok=True,
+        ),
+    ]
+    links = find_result_links(steps)
+    assert {"kind": "draft", "id": "draft-1", "url": "/drafts/draft-1"} in links
+    assert {"kind": "run", "id": "run-9", "url": "/runs/run-9"} in links
+    assert len(links) == 2  # run-9 去重
+
+
+def test_stored_to_model_messages_roundtrip() -> None:
+    stored = [
+        {"role": "user", "content": "列出项目"},
+        {
+            "role": "assistant",
+            "content": "已列出",
+            "tool_calls": [
+                {
+                    "tool_name": "list_projects",
+                    "arguments": {},
+                    "result": {"ok": True, "data": []},
+                    "call_id": "call-1",
+                }
+            ],
+        },
+    ]
+    messages = stored_to_model_messages(stored)
+    assert [m["role"] for m in messages] == ["user", "assistant", "tool"]
+    assert messages[1]["tool_calls"][0]["function"]["name"] == "list_projects"
+
+
+# ---------------------------------------------------------------------------
+# Web /chat 页面
+# ---------------------------------------------------------------------------
+
+
+@pytest.fixture()
+def chat_client(tmp_path: Path, monkeypatch):
+    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
+    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
+    monkeypatch.delenv("QAW_MODEL_BASE_URL", raising=False)
+    monkeypatch.delenv("QAW_MODEL_MODEL", raising=False)
+    cfg = WorkbenchConfig.from_env(tmp_path / "data")
+    cfg.ensure_dirs()
+    app = create_app(cfg, start_worker=False)
+    app.include_router(chat_routes.router)
+    with TestClient(app) as test_client:
+        yield test_client, cfg
+
+
+def test_chat_page_200_and_unavailable_without_key(chat_client) -> None:
+    test_client, _ = chat_client
+    response = test_client.get("/chat")
+    assert response.status_code == 200
+    assert "AI 助手" in response.text
+    assert "未配置模型，不可用" in response.text
+
+
+def test_chat_save_key_masks_and_0600(chat_client) -> None:
+    test_client, cfg = chat_client
+    response = test_client.post(
+        "/chat/key", data={"api_key": SECRET_KEY}, follow_redirects=False
+    )
+    assert response.status_code == 303
+    key_file = cfg.keys_dir / "model.key"
+    assert key_file.is_file()
+    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
+    page = test_client.get("/chat")
+    assert "sk-****1234" in page.text
+    assert SECRET_KEY not in page.text
+
+
+def test_chat_post_without_key_shows_unavailable(chat_client) -> None:
+    test_client, cfg = chat_client
+    response = test_client.post(
+        "/chat", data={"message": "列出项目"}, follow_redirects=False
+    )
+    assert response.status_code == 303
+    page = test_client.get(response.headers["location"])
+    assert "未配置模型，不可用" in page.text
+    sessions = list_sessions(cfg)
+    assert len(sessions) == 1
+    messages = load_session(cfg, sessions[0]["session_id"])["messages"]
+    assert messages[0]["content"] == "列出项目"
+    assert "未配置模型，不可用" in messages[1]["content"]
+
+
+def test_chat_post_with_fake_client(chat_client, monkeypatch) -> None:
+    test_client, cfg = chat_client
+    save_api_key(cfg, SECRET_KEY)
+    monkeypatch.setenv("QAW_DATA_DIR", str(cfg.data_dir))
+    monkeypatch.setattr(
+        chat_routes,
+        "build_client",
+        lambda api_key, base_url=None, model=None: FakeClient(
+            [
+                _tool_response("list_projects"),
+                ChatResponse(content="已列出 0 个项目"),
+            ]
+        ),
+    )
+    response = test_client.post(
+        "/chat", data={"message": "列出项目"}, follow_redirects=False
+    )
+    assert response.status_code == 303
+    page = test_client.get(response.headers["location"])
+    assert page.status_code == 200
+    assert "已列出 0 个项目" in page.text
+    assert "list_projects" in page.text
+    sessions = list_sessions(cfg)
+    assert len(sessions) == 1
+    stored = load_session(cfg, sessions[0]["session_id"])["messages"]
+    assert stored[1]["tool_calls"][0]["tool_name"] == "list_projects"
+    assert SECRET_KEY not in json.dumps(stored, ensure_ascii=False)
+
+
+def test_chat_result_dataclass_helpers() -> None:
+    result = ChatResult(reply="hi", stopped_reason=None)
+    assert result.interrupted is False
+    assert result.to_message()["content"] == "hi"
+    assert ChatResult(reply="x", stopped_reason="max_steps").interrupted is True
diff --git a/tests/test_phase2b_defect_knowledge.py b/tests/test_phase2b_defect_knowledge.py
new file mode 100644
index 0000000..dcda929
--- /dev/null
+++ b/tests/test_phase2b_defect_knowledge.py
@@ -0,0 +1,405 @@
+"""Phase 2B 2.5 线：缺陷归因与知识库 Web 页面、回归重跑、Bug 草稿与 Playbooks 测试。
+
+只用 /tmp 下的临时数据目录与 tests/fixtures/sample_repo 的副本，绝不写夹具本身。
+app.py 的统一接线由总协调人负责，本文件测试内显式挂载 defects / knowledge 路由。
+"""
+
+from __future__ import annotations
+
+import json
+import shutil
+from datetime import UTC, datetime
+from pathlib import Path
+
+import pytest
+from fastapi.testclient import TestClient
+
+from qaw.config import WorkbenchConfig
+from qaw.core.defect_service import create_defect_from_run
+from qaw.core.knowledge_service import save_knowledge
+from qaw.db import connect, init_db
+from qaw.interfaces.web.app import create_app
+from qaw.interfaces.web.routes import defects as defects_routes
+from qaw.interfaces.web.routes import knowledge as knowledge_routes
+from qaw.models import EnvironmentConfig, ProjectConfig
+
+FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
+REPO_ROOT = Path(__file__).resolve().parent.parent
+PLAYBOOKS = [
+    "triage_failure.md",
+    "create_case_from_endpoint.md",
+    "sync_apifox_and_fill_gaps.md",
+]
+
+CONN_NODEID = "tests/test_fail.py::test_connection_error"
+OTHER_NODEID = "tests/test_fail.py::test_other"
+ASSERT_NODEID = "tests/test_fail.py::test_bad_assert"
+LONE_NODEID = "tests/test_lone.py::test_lone"
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _seed_project(db_path: Path, root_path: Path) -> None:
+    config = ProjectConfig(
+        id="demo",
+        name="演示项目",
+        environments={"test": EnvironmentConfig()},
+    )
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        with conn:
+            conn.execute(
+                """
+                INSERT INTO projects (
+                    id, name, root_path, adapter_type, config_json, last_synced_at, created_at
+                ) VALUES (?, ?, ?, ?, ?, NULL, ?)
+                """,
+                (
+                    config.id,
+                    config.name,
+                    str(root_path),
+                    "generic_pytest",
+                    config.model_dump_json(),
+                    _now(),
+                ),
+            )
+    finally:
+        conn.close()
+
+
+def _insert_run_case(conn, run_id: str, nodeid: str, outcome: str, failure_kind, error: str) -> None:
+    conn.execute(
+        """
+        INSERT INTO run_case_results (
+            run_id, nodeid, outcome, duration_ms, failure_kind, error_summary,
+            assertions_log, http_trace_json
+        ) VALUES (?, ?, ?, 10, ?, ?, '[]', '[]')
+        """,
+        (run_id, nodeid, outcome, failure_kind, error),
+    )
+
+
+def _insert_case_item(conn, nodeid: str, line_no: int) -> None:
+    conn.execute(
+        """
+        INSERT INTO case_items (
+            id, project_id, nodeid, file_path, line_no, module_path, title, file_sha256, updated_at
+        ) VALUES (?, 'demo', ?, 'tests/test_fail.py', ?, 'tests', ?, 'sha', ?)
+        """,
+        (f"demo::{nodeid}", nodeid, line_no, f"用例 {nodeid}", _now()),
+    )
+
+
+def _seed_runs_defects_knowledge(db_path: Path) -> dict[str, str]:
+    conn = connect(db_path)
+    try:
+        summary = json.dumps(
+            {"total": 3, "passed": 1, "failed": 2, "skipped": 0, "error": 0, "duration_ms": 10}
+        )
+        with conn:
+            conn.execute(
+                """
+                INSERT INTO runs (
+                    id, project_id, run_type, target_ref, environment, operator, lock_key,
+                    params_json, command_text, status, summary_json, output_json, log_path,
+                    created_at, started_at, finished_at
+                ) VALUES ('run-failed', 'demo', 'pytest', 'tests/test_fail.py', 'test', 'local',
+                          NULL, '{}', 'python -m pytest tests/test_fail.py', 'failed',
+                          ?, '{}', NULL, ?, ?, ?)
+                """,
+                (summary, _now(), _now(), _now()),
+            )
+            conn.execute(
+                """
+                INSERT INTO runs (
+                    id, project_id, run_type, target_ref, environment, operator, lock_key,
+                    params_json, command_text, status, summary_json, output_json, log_path,
+                    created_at, started_at, finished_at
+                ) VALUES ('run-lone', 'demo', 'pytest', 'tests/test_lone.py', 'test', 'local',
+                          NULL, '{}', 'python -m pytest tests/test_lone.py', 'failed',
+                          ?, '{}', NULL, ?, ?, ?)
+                """,
+                (
+                    json.dumps(
+                        {"total": 1, "passed": 0, "failed": 1, "skipped": 0,
+                         "error": 0, "duration_ms": 5}
+                    ),
+                    _now(),
+                    _now(),
+                    _now(),
+                ),
+            )
+        _insert_run_case(
+            conn, "run-failed", CONN_NODEID, "failed", "env_block", "connection refused"
+        )
+        _insert_run_case(conn, "run-failed", OTHER_NODEID, "passed", None, "")
+        _insert_run_case(
+            conn, "run-failed", ASSERT_NODEID, "failed", "assertion_fail", "assert 1 == 2"
+        )
+        _insert_run_case(conn, "run-lone", LONE_NODEID, "failed", "assertion_fail", "assert 1 == 2")
+        _insert_case_item(conn, CONN_NODEID, 1)
+        _insert_case_item(conn, OTHER_NODEID, 4)
+        _insert_case_item(conn, ASSERT_NODEID, 7)
+        conn.commit()
+
+        env_defect = create_defect_from_run(
+            conn, "demo", run_id="run-failed", nodeid=CONN_NODEID, operator="qa-user"
+        )
+        bug_defect = create_defect_from_run(
+            conn, "demo", run_id="run-failed", nodeid=ASSERT_NODEID, operator="qa-user"
+        )
+        lone_defect = create_defect_from_run(
+            conn, "demo", run_id="run-lone", nodeid=LONE_NODEID, operator="qa-user"
+        )
+        assert env_defect.category == "env_block"
+        assert bug_defect.category == "bug"
+        assert env_defect.regression_list == [OTHER_NODEID, ASSERT_NODEID]
+        assert lone_defect.regression_list == []
+
+        save_knowledge(
+            conn,
+            "demo",
+            topic="env_quirk",
+            title="测试环境偶发连接超时",
+            content_md="首次连接 staging 网关可能超时，重试一次即可。",
+            tags=["env", "timeout"],
+            verified_by="qa-user",
+        )
+        save_knowledge(
+            conn,
+            "demo",
+            topic="business_rule",
+            title="订单金额必须大于零",
+            content_md="创建订单前校验 amount > 0。",
+            tags=["order"],
+            verified_by="qa-user",
+        )
+        return {
+            "env_defect_id": env_defect.id,
+            "bug_defect_id": bug_defect.id,
+            "lone_defect_id": lone_defect.id,
+        }
+    finally:
+        conn.close()
+
+
+@pytest.fixture()
+def web_client(tmp_path: Path):
+    # 用 sample_repo 的副本做项目根目录，绝不写夹具本身。
+    repo_copy = tmp_path / "sample_repo"
+    shutil.copytree(FIXTURE_DIR / "sample_repo", repo_copy)
+    cfg = WorkbenchConfig.from_env(tmp_path / "data")
+    cfg.ensure_dirs()
+    _seed_project(cfg.db_path, repo_copy)
+    app = create_app(cfg, start_worker=False)
+    app.include_router(defects_routes.router)
+    app.include_router(knowledge_routes.router)
+    with TestClient(app) as test_client:
+        ids = _seed_runs_defects_knowledge(cfg.db_path)
+        yield test_client, cfg, ids
+
+
+def test_defects_and_knowledge_pages_return_200(web_client) -> None:
+    test_client, _cfg, _ids = web_client
+    defects = test_client.get("/defects")
+    assert defects.status_code == 200
+    assert "缺陷归因" in defects.text
+    assert "生成 Bug 草稿" in defects.text
+    assert CONN_NODEID in defects.text
+    assert ASSERT_NODEID in defects.text
+
+    knowledge = test_client.get("/knowledge")
+    assert knowledge.status_code == 200
+    assert "知识库" in knowledge.text
+    assert "测试环境偶发连接超时" in knowledge.text
+    assert "订单金额必须大于零" in knowledge.text
+
+
+def test_defects_filter_by_category_and_status(web_client) -> None:
+    test_client, _cfg, _ids = web_client
+    response = test_client.get("/defects", params={"category": "env_block"})
+    assert response.status_code == 200
+    assert CONN_NODEID in response.text
+    assert ASSERT_NODEID not in response.text
+
+    response = test_client.get("/defects", params={"category": "bug"})
+    assert response.status_code == 200
+    assert ASSERT_NODEID in response.text
+    assert CONN_NODEID not in response.text
+
+    response = test_client.get("/defects", params={"status": "open"})
+    assert response.status_code == 200
+    assert CONN_NODEID in response.text
+
+    response = test_client.get("/defects", params={"status": "fixed"})
+    assert response.status_code == 200
+    assert CONN_NODEID not in response.text
+    assert ASSERT_NODEID not in response.text
+
+
+def test_defect_detail_shows_evidence_root_cause_regression_and_report_link(web_client) -> None:
+    test_client, _cfg, ids = web_client
+    response = test_client.get(f"/defects/{ids['env_defect_id']}")
+    assert response.status_code == 200
+    assert "环境阻塞" in response.text
+    assert "执行摘要" in response.text
+    assert "回归清单" in response.text
+    assert OTHER_NODEID in response.text
+    assert "暂未填写根因分析" in response.text
+    assert "/runs/run-failed/report.md" in response.text
+    assert "一键重跑回归清单" in response.text
+
+
+def test_regression_rerun_enqueues_run_only(web_client) -> None:
+    test_client, cfg, ids = web_client
+    response = test_client.post(
+        f"/defects/{ids['env_defect_id']}/rerun",
+        data={"env": "test"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    assert response.headers["location"].startswith("/runs/")
+    run_id = response.headers["location"].removeprefix("/runs/")
+    detail = test_client.get(response.headers["location"])
+    assert detail.status_code == 200
+    conn = connect(cfg.db_path)
+    try:
+        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
+    finally:
+        conn.close()
+    assert row is not None
+    assert row["status"] == "queued"
+    assert row["run_type"] == "pytest"
+    assert OTHER_NODEID in row["target_ref"]
+    assert ASSERT_NODEID in row["target_ref"]
+
+
+def test_create_defect_from_run_via_web(web_client) -> None:
+    test_client, _cfg, _ids = web_client
+    response = test_client.post(
+        "/defects/from-run",
+        data={"run_id": "run-lone", "nodeid": LONE_NODEID, "title": "孤例失败复核"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    assert response.headers["location"].startswith("/defects/")
+    detail = test_client.get(response.headers["location"])
+    assert detail.status_code == 200
+    assert "孤例失败复核" in detail.text
+    assert "执行摘要" in detail.text
+    assert "/runs/run-lone/report.md" in detail.text
+
+
+def test_knowledge_search_by_keyword_and_topic(web_client) -> None:
+    test_client, _cfg, _ids = web_client
+    response = test_client.get("/knowledge", params={"q": "网关"})
+    assert response.status_code == 200
+    assert "测试环境偶发连接超时" in response.text
+    assert "订单金额必须大于零" not in response.text
+
+    response = test_client.get("/knowledge", params={"topic": "business_rule"})
+    assert response.status_code == 200
+    assert "订单金额必须大于零" in response.text
+    assert "测试环境偶发连接超时" not in response.text
+
+
+def test_knowledge_create_and_edit_via_web(web_client) -> None:
+    test_client, _cfg, _ids = web_client
+    response = test_client.post(
+        "/knowledge",
+        data={
+            "topic": "defect_pattern",
+            "title": "订单接口偶发 500",
+            "content_md": "重试后恢复，疑似下游超时。",
+            "tags": "order, flaky",
+            "verified_by": "qa-user",
+        },
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    listing = test_client.get("/knowledge", params={"q": "偶发 500"})
+    assert listing.status_code == 200
+    assert "订单接口偶发 500" in listing.text
+
+    # 同主题同标题再次保存应更新原条目（服务层 upsert 语义）。
+    response = test_client.post(
+        "/knowledge",
+        data={
+            "topic": "defect_pattern",
+            "title": "订单接口偶发 500",
+            "content_md": "已确认是下游超时，重试两次可恢复。",
+            "tags": "order",
+            "verified_by": "qa-lead",
+        },
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    listing = test_client.get("/knowledge", params={"q": "偶发 500"})
+    assert "已确认是下游超时" in listing.text
+
+
+def test_playbooks_exist_with_input_output_schema() -> None:
+    playbooks_dir = REPO_ROOT / "qaw" / "playbooks"
+    for name in PLAYBOOKS:
+        path = playbooks_dir / name
+        assert path.is_file(), name
+        text = path.read_text(encoding="utf-8")
+        assert "## Input Schema" in text, name
+        assert "## Output Schema" in text, name
+
+
+def test_invalid_inputs_return_chinese_errors(web_client) -> None:
+    test_client, _cfg, ids = web_client
+    cases = [
+        ("get", "/defects?category=not_a_category", "缺陷分类必须是"),
+        ("get", "/defects/defect-does-not-exist", "缺陷不存在"),
+        ("get", "/knowledge?topic=not_a_topic", "topic 必须是"),
+        ("get", "/knowledge?edit_id=entry-does-not-exist", "知识条目不存在"),
+    ]
+    for _method, path, marker in cases:
+        response = test_client.get(path)
+        assert response.status_code in {400, 404}, path
+        assert marker in response.text, path
+
+    response = test_client.post(
+        "/defects/from-run", data={"run_id": "run-failed", "nodeid": ""}, follow_redirects=False
+    )
+    assert response.status_code == 400
+    assert "nodeid" in response.text
+
+    response = test_client.post(
+        "/defects/from-run",
+        data={"run_id": "run-does-not-exist", "nodeid": CONN_NODEID},
+        follow_redirects=False,
+    )
+    assert response.status_code == 404
+    assert "执行记录不存在" in response.text
+
+    response = test_client.post(
+        f"/defects/{ids['lone_defect_id']}/rerun",
+        data={"env": "test"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 400
+    assert "暂无回归清单" in response.text
+
+    response = test_client.post(
+        "/knowledge",
+        data={"topic": "env_quirk", "title": "  ", "content_md": "空标题不应写入",
+              "tags": "", "verified_by": "qa-user"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 400
+    assert "标题不能为空" in response.text
+
+    response = test_client.post(
+        "/knowledge",
+        data={"topic": "not_a_topic", "title": "非法主题", "content_md": "不应写入",
+              "tags": "", "verified_by": "qa-user"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 400
+    assert "topic 必须是" in response.text
diff --git a/tests/test_phase2b_suites.py b/tests/test_phase2b_suites.py
new file mode 100644
index 0000000..5ef2e47
--- /dev/null
+++ b/tests/test_phase2b_suites.py
@@ -0,0 +1,498 @@
+"""Phase 2B 2.4 无代码编排套件（suites）测试。
+
+覆盖：套件 CRUD 与步骤校验正反例、按序执行（真实 Worker 驱动，
+样本仓库一律用 tests/fixtures/sample_repo 的副本，绝不写夹具本身）、
+失败步骤中断与 stop_on_fail=False 继续、等待超时、Web 页面与
+“存为套件”、CLI 子应用与 MCP 注册函数。全部测试只用 /tmp 下的
+临时数据目录。
+"""
+
+from __future__ import annotations
+
+import asyncio
+import json
+import shutil
+import sys
+from pathlib import Path
+from typing import Any
+
+import pytest
+from fastapi.testclient import TestClient
+from typer.testing import CliRunner
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, recipe_service, runner_service, suite_service
+from qaw.core.project_service import register_project
+from qaw.core.worker import Worker
+from qaw.db import connect, init_db
+from qaw.interfaces.cli.main import app as main_app
+from qaw.interfaces.cli.suite_cli import suite_app
+from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
+from qaw.interfaces.web.app import create_app
+
+FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
+SAMPLE_REPO = FIXTURE_DIR / "sample_repo"
+PROJECT_ID = "sample-shop"
+PASS_NODEID = "tests/api/order/test_order_create.py::test_create_order_returns_created_status"
+FAIL_NODEID = "tests/api/order/test_tmp_fail.py::test_tmp_fail"
+
+
+def _copy_sample_repo(tmp_path: Path, dirname: str = "repo") -> Path:
+    """复制样本仓库夹具并把 python_bin 指到当前解释器（系统 python3 无 pytest）。"""
+    repo_copy = tmp_path / dirname
+    shutil.copytree(SAMPLE_REPO, repo_copy)
+    config_path = repo_copy / ".qaw" / "project.yaml"
+    text = config_path.read_text(encoding="utf-8")
+    assert "python_bin: python3" in text
+    config_path.write_text(
+        text.replace("python_bin: python3", f"python_bin: {sys.executable}"),
+        encoding="utf-8",
+    )
+    return repo_copy
+
+
+def _seed_project(db_path: Path, repo_copy: Path) -> Any:
+    """在临时库中挂载样本项目并同步 Recipe，返回已打开的连接。"""
+    conn = connect(db_path)
+    init_db(conn)
+    register_project(conn, str(repo_copy))
+    assert recipe_service.sync_recipes(conn, PROJECT_ID) == 1
+    return conn
+
+
+@pytest.fixture()
+def env(tmp_path: Path):
+    repo_copy = _copy_sample_repo(tmp_path)
+    db_path = tmp_path / "data" / "qaw.sqlite"
+    conn = _seed_project(db_path, repo_copy)
+    runs_dir = tmp_path / "runs"
+    try:
+        yield {"conn": conn, "repo": repo_copy, "db_path": db_path, "runs_dir": runs_dir}
+    finally:
+        conn.close()
+
+
+def _steps_recipe_pytest() -> list[dict[str, Any]]:
+    return [
+        {"kind": "recipe", "recipe_id": "sample-seed-order", "params": {"amount": 100}},
+        {"kind": "pytest", "target": PASS_NODEID, "name": "创建订单"},
+    ]
+
+
+def _create_suite(env, steps: list[dict[str, Any]] | None = None, **kwargs: Any):
+    return suite_service.create_suite(
+        env["conn"],
+        PROJECT_ID,
+        name=kwargs.pop("name", "下单全流程"),
+        description=kwargs.pop("description", ""),
+        environment=kwargs.pop("environment", "test"),
+        steps=steps if steps is not None else _steps_recipe_pytest(),
+        created_by=kwargs.pop("created_by", "tester"),
+    )
+
+
+def _run_with_worker(env, suite_id: str, **kwargs: Any):
+    worker = Worker(env["db_path"], poll_interval=0.01, runs_dir=env["runs_dir"])
+    try:
+        return suite_service.run_suite(
+            env["conn"],
+            suite_id,
+            operator="tester",
+            timeout_seconds=kwargs.pop("timeout_seconds", 120.0),
+            drive=worker.run_once,
+            **kwargs,
+        )
+    finally:
+        worker.close()
+
+
+def test_create_list_get_update_delete(env) -> None:
+    conn = env["conn"]
+    # DESIGN §11.4 旧写法（type/ref/order）入库时归一化为 kind 写法。
+    suite = _create_suite(
+        env,
+        steps=[
+            {"order": 1, "type": "recipe", "ref": "sample-seed-order",
+             "params": {"amount": 100}, "stop_on_fail": True},
+            {"order": 2, "type": "pytest", "ref": PASS_NODEID,
+             "params": {}, "stop_on_fail": False},
+        ],
+    )
+    assert suite.id.startswith("suite-")
+    assert suite.steps[0] == {
+        "kind": "recipe",
+        "recipe_id": "sample-seed-order",
+        "params": {"amount": 100, "channel_order": ["vx", "zfb"]},
+        "name": "sample-seed-order",
+        "stop_on_fail": True,
+    }
+    assert suite.steps[1]["kind"] == "pytest"
+    assert suite.steps[1]["target"] == PASS_NODEID
+    assert suite.steps[1]["stop_on_fail"] is False
+
+    listed = suite_service.list_suites(conn, PROJECT_ID)
+    assert [item.id for item in listed] == [suite.id]
+
+    fetched = suite_service.get_suite(conn, suite.id)
+    assert fetched.name == "下单全流程"
+    assert fetched.environment == "test"
+
+    updated = suite_service.update_suite(
+        conn,
+        suite.id,
+        name="改名后的套件",
+        steps=[{"kind": "pytest", "target": PASS_NODEID}],
+    )
+    assert updated.name == "改名后的套件"
+    assert len(updated.steps) == 1
+    assert updated.steps[0]["kind"] == "pytest"
+
+    suite_service.delete_suite(conn, suite.id)
+    assert suite_service.list_suites(conn, PROJECT_ID) == []
+    with pytest.raises(QawError) as excinfo:
+        suite_service.get_suite(conn, suite.id)
+    assert excinfo.value.code == "NOT_FOUND"
+
+
+def test_create_validation_failures(env) -> None:
+    conn = env["conn"]
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, steps=[])
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, steps=[{"kind": "recipe", "recipe_id": "missing-recipe"}])
+    assert excinfo.value.code == "NOT_FOUND"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, steps=[{"kind": "pytest", "target": "  "}])
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, steps=[{"kind": "unknown", "target": PASS_NODEID}])
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, steps=[{"kind": "pytest"}])
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(
+            env,
+            steps=[{"kind": "recipe", "recipe_id": "sample-seed-order",
+                    "params": {"amount": "not-a-number"}}],
+        )
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, environment="prod")
+    assert excinfo.value.code == "ENV_FORBIDDEN"
+
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(env, name="   ")
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+    with pytest.raises(QawError) as excinfo:
+        suite_service.update_suite(conn, "missing", name="x")
+    assert excinfo.value.code == "NOT_FOUND"
+
+
+def test_run_suite_passes_in_order(env) -> None:
+    suite = _create_suite(env)
+    result = _run_with_worker(env, suite.id)
+    assert result.status == "passed"
+    assert result.total_steps == 2
+    assert result.passed_steps == 2
+    assert result.failed_step_index is None
+    assert [step.kind for step in result.steps] == ["recipe", "pytest"]
+    assert all(step.run_id for step in result.steps)
+    assert all(step.status == "passed" for step in result.steps)
+
+    # 顺序保证：第一步的结束时间不晚于第二步的创建时间。
+    first = runner_service.get_run(env["conn"], result.steps[0].run_id)
+    second = runner_service.get_run(env["conn"], result.steps[1].run_id)
+    assert first.finished_at is not None and second.created_at is not None
+    assert first.finished_at <= second.created_at
+    assert first.output.raw["order_id"] == "ORD-20261206-0001"
+    assert second.summary.passed == 1
+
+
+def _write_failing_test(repo: Path) -> None:
+    path = repo / "tests" / "api" / "order" / "test_tmp_fail.py"
+    path.write_text("def test_tmp_fail():\n    assert 1 == 2\n", encoding="utf-8")
+
+
+def test_run_suite_stops_on_failed_step(env) -> None:
+    _write_failing_test(env["repo"])
+    suite = _create_suite(
+        env,
+        steps=[
+            {"kind": "pytest", "target": FAIL_NODEID},
+            {"kind": "pytest", "target": PASS_NODEID},
+        ],
+    )
+    result = _run_with_worker(env, suite.id)
+    assert result.status == "failed"
+    assert result.failed_step_index == 0
+    assert len(result.steps) == 1
+    assert result.steps[0].status == "failed"
+    assert result.steps[0].run_id is not None
+    # 第二步未入队：整库只有失败那一步的一条 run。
+    assert len(runner_service.list_runs(env["conn"], PROJECT_ID)) == 1
+
+
+def test_run_suite_stop_on_fail_false_continues(env) -> None:
+    _write_failing_test(env["repo"])
+    suite = _create_suite(
+        env,
+        steps=[
+            {"kind": "pytest", "target": FAIL_NODEID, "stop_on_fail": False},
+            {"kind": "pytest", "target": PASS_NODEID},
+        ],
+    )
+    result = _run_with_worker(env, suite.id)
+    assert result.status == "failed"
+    assert result.failed_step_index == 0
+    assert len(result.steps) == 2
+    assert result.steps[0].status == "failed"
+    assert result.steps[1].status == "passed"
+
+
+def test_run_suite_timeout_without_worker(env) -> None:
+    suite = _create_suite(env, steps=[{"kind": "pytest", "target": PASS_NODEID}])
+    result = suite_service.run_suite(
+        env["conn"], suite.id, operator="tester", timeout_seconds=0.5
+    )
+    assert result.status == "failed"
+    assert result.steps[0].status == "error"
+    assert "超时" in result.steps[0].error
+    assert result.steps[0].run_id is not None
+    # 无 Worker 时 run 仍停留在 queued，未被执行。
+    assert runner_service.get_run(env["conn"], result.steps[0].run_id).status == "queued"
+
+
+@pytest.fixture()
+def client(tmp_path: Path):
+    repo_copy = _copy_sample_repo(tmp_path)
+    cfg = WorkbenchConfig.from_env(tmp_path / "data")
+    cfg.ensure_dirs()
+    conn = _seed_project(cfg.db_path, repo_copy)
+    conn.close()
+    app = create_app(cfg, start_worker=False)
+    # app.py 的路由接线由总协调人统一完成；测试在此手动挂载套件路由
+    # 以验证 suites.py 本身（与接线无关）。
+    from qaw.interfaces.web.routes import suites as suites_routes
+
+    app.include_router(suites_routes.router)
+    with TestClient(app) as test_client:
+        yield test_client, cfg, repo_copy
+
+
+def _seed_case_row(db_path: Path) -> None:
+    conn = connect(db_path)
+    try:
+        with conn:
+            conn.execute(
+                """
+                INSERT INTO case_items (
+                    id, project_id, nodeid, file_path, line_no, module_path, module_label,
+                    title, expected, notes, markers_json, fixtures_json, called_methods,
+                    assertions_json, linked_endpoints, file_sha256, last_status, flaky_score,
+                    updated_at
+                ) VALUES ('case-demo', 'sample-shop', ?, 'tests/api/order/test_order_create.py',
+                          1, 'tests/api/order', '订单', '创建订单成功', '', '', '[]', '[]', '[]',
+                          '[]', '[]', 'sha', 'unrun', 0.0, '2026-12-06T00:00:00+00:00')
+                """,
+                (PASS_NODEID,),
+            )
+    finally:
+        conn.close()
+
+
+def _seed_suite_via_db(db_path: Path) -> str:
+    conn = connect(db_path)
+    try:
+        suite = suite_service.create_suite(
+            conn,
+            PROJECT_ID,
+            name="Web 套件",
+            environment="test",
+            steps=_steps_recipe_pytest(),
+            created_by="tester",
+        )
+        return suite.id
+    finally:
+        conn.close()
+
+
+def test_web_suites_pages_and_create(client) -> None:
+    test_client, _cfg, _repo = client
+    response = test_client.get("/suites")
+    assert response.status_code == 200
+    assert "无代码编排套件" in response.text
+
+    response = test_client.post(
+        "/suites",
+        data={
+            "name": "页面新建套件",
+            "environment": "test",
+            "description": "页面创建",
+            "steps_json": json.dumps(_steps_recipe_pytest(), ensure_ascii=False),
+        },
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    detail = test_client.get(response.headers["location"])
+    assert detail.status_code == 200
+    assert "页面新建套件" in detail.text
+    assert "sample-seed-order" in detail.text
+    assert PASS_NODEID in detail.text
+
+
+def test_web_save_cases_as_suite(client) -> None:
+    test_client, cfg, _repo = client
+    _seed_case_row(cfg.db_path)
+    page = test_client.get("/cases")
+    assert page.status_code == 200
+    assert "存为套件" in page.text
+
+    response = test_client.post(
+        "/suites/new",
+        data={"targets": [PASS_NODEID], "suite_name": "勾选套件", "environment": "test"},
+        follow_redirects=False,
+    )
+    assert response.status_code == 303
+    detail = test_client.get(response.headers["location"])
+    assert detail.status_code == 200
+    assert "勾选套件" in detail.text
+    assert PASS_NODEID in detail.text
+
+
+def test_web_run_suite_shows_results(client) -> None:
+    test_client, cfg, _repo = client
+    suite_id = _seed_suite_via_db(cfg.db_path)
+    worker = Worker(cfg.db_path, poll_interval=0.01, runs_dir=cfg.runs_dir)
+    worker.start_background()
+    try:
+        response = test_client.post(f"/suites/{suite_id}/run", data={}, follow_redirects=False)
+        assert response.status_code == 303
+        location = response.headers["location"]
+        assert "run_ids=" in location
+        detail = test_client.get(location)
+        assert detail.status_code == 200
+        assert "/runs/" in detail.text
+        assert "通过" in detail.text
+    finally:
+        worker.stop()
+        worker.close()
+
+
+def test_cli_suite_commands(tmp_path: Path) -> None:
+    repo_copy = _copy_sample_repo(tmp_path)
+    data_dir = tmp_path / "cli-data"
+    env_vars = {"QAW_DATA_DIR": str(data_dir)}
+    runner = CliRunner()
+    added = runner.invoke(main_app, ["project", "add", str(repo_copy), "--json"], env=env_vars)
+    assert added.exit_code == 0, added.output
+    synced = runner.invoke(
+        main_app, ["recipe", "sync", PROJECT_ID, "--json"], env=env_vars
+    )
+    assert synced.exit_code == 0
+
+    steps_json = json.dumps(_steps_recipe_pytest(), ensure_ascii=False)
+    created = runner.invoke(
+        suite_app,
+        ["create", PROJECT_ID, "--name", "CLI 套件", "--env", "test",
+         "--steps", steps_json, "--json"],
+        env=env_vars,
+    )
+    assert created.exit_code == 0, created.output
+    suite_id = json.loads(created.output)["id"]
+
+    listed = runner.invoke(suite_app, ["list", PROJECT_ID, "--json"], env=env_vars)
+    assert listed.exit_code == 0
+    assert [item["id"] for item in json.loads(listed.output)] == [suite_id]
+
+    shown = runner.invoke(suite_app, ["show", suite_id], env=env_vars)
+    assert shown.exit_code == 0
+    assert "CLI 套件" in shown.output
+
+    run = runner.invoke(suite_app, ["run", suite_id, "--json"], env=env_vars)
+    assert run.exit_code == 0, run.output
+    assert json.loads(run.output)["status"] == "passed"
+
+    bad = runner.invoke(
+        suite_app,
+        ["create", PROJECT_ID, "--name", "坏套件", "--env", "test",
+         "--steps", '[{"kind": "recipe", "recipe_id": "missing"}]', "--json"],
+        env=env_vars,
+    )
+    assert bad.exit_code == 1
+    assert json.loads(bad.output)["error"]["code"] == "NOT_FOUND"
+
+    deleted = runner.invoke(suite_app, ["delete", suite_id, "--json"], env=env_vars)
+    assert deleted.exit_code == 0
+    assert json.loads(deleted.output)["deleted"] is True
+
+
+def _tool_payload(result: Any) -> dict[str, Any]:
+    """FastMCP call_tool 可能直接返回 dict，也可能返回
+    (内容块列表, 结构化 dict) 元组或内容块列表。"""
+    if isinstance(result, dict):
+        return result
+    if isinstance(result, tuple):
+        for item in result:
+            if isinstance(item, dict):
+                return item
+        result = result[0]
+    blocks = list(result)
+    assert blocks, "MCP 工具返回为空"
+    text = getattr(blocks[0], "text", "")
+    return json.loads(text)
+
+
+def test_mcp_suite_tools_register_and_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
+    pytest.importorskip("mcp")
+    from mcp.server.fastmcp import FastMCP
+
+    repo_copy = _copy_sample_repo(tmp_path)
+    data_dir = tmp_path / "mcp-data"
+    db_path = data_dir / "qaw.sqlite"
+    conn = _seed_project(db_path, repo_copy)
+    suite = suite_service.create_suite(
+        conn,
+        PROJECT_ID,
+        name="MCP 套件",
+        environment="test",
+        steps=_steps_recipe_pytest(),
+        created_by="tester",
+    )
+    conn.close()
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+
+    mcp = FastMCP("test-suites")
+    register_suite_tools(mcp)
+    assert set(SUITE_TOOL_NAMES) == {"list_suites", "run_suite"}
+    tools = asyncio.run(mcp.list_tools())
+    assert set(SUITE_TOOL_NAMES) <= {tool.name for tool in tools}
+
+    listed = _tool_payload(
+        asyncio.run(mcp.call_tool("list_suites", {"project_id": PROJECT_ID}))
+    )
+    assert listed["ok"] is True
+    assert [item["id"] for item in listed["data"]] == [suite.id]
+
+    worker = Worker(db_path, poll_interval=0.01, runs_dir=data_dir / "runs")
+    worker.start_background()
+    try:
+        run_result = _tool_payload(
+            asyncio.run(
+                mcp.call_tool("run_suite", {"suite_id": suite.id, "operator": "mcp"})
+            )
+        )
+    finally:
+        worker.stop()
+        worker.close()
+    assert run_result["ok"] is True
+    assert run_result["data"]["status"] == "passed"
+    assert run_result["data"]["total_steps"] == 2
```
