# Review Packet: main

- 对比范围: `origin/main..HEAD`
- 分支: `main`
- HEAD: `f6fbe5ca1975548169e88feecdb1a691c0e7192e`
- 生成时间: 2026-12-06T15:20:09Z

## 1. Git Log

```
f6fbe5c docs(交付): 补齐第二阶段复查证据与验收边界 (2026-12-06)
 README.md                                          |   2 +-
 docs/DESIGN.md                                     |  31 ++++----
 .../evidence/phase2b-review/assistant-tools.png    | Bin 0 -> 130917 bytes
 .../evidence/phase2b-review/defect-regression.png  | Bin 0 -> 128004 bytes
 .../evidence/phase2b-review/failed-run.png         | Bin 0 -> 164748 bytes
 .../evidence/phase2b-review/knowledge-edited.png   | Bin 0 -> 115790 bytes
 .../evidence/phase2b-review/regression-passed.png  | Bin 0 -> 160906 bytes
 .../evidence/phase2b-review/suite-passed.png       | Bin 0 -> 137794 bytes
 docs/deliveries/phase2b-review.md                  |  63 ++++++++++++++++
 docs/deliveries/phase2b.md                         |  80 +++++++++++----------
 qaw/core/knowledge_service.py                      |   2 +-
 qaw/core/suite_service.py                          |   3 +-
 qaw/interfaces/cli/suite_cli.py                    |   2 +-
 qaw/interfaces/mcp/server.py                       |   5 +-
 14 files changed, 131 insertions(+), 57 deletions(-)

8d2bf78 fix(页面): 修复套件详情长引用与参数列溢出 (2026-12-06)
 docs/deliveries/phase2b-review.md              | 6 ++++++
 qaw/interfaces/web/templates/suite_detail.html | 6 +++---
 2 files changed, 9 insertions(+), 3 deletions(-)

e7c45dd fix(打包): 将三张 Markdown 任务卡纳入安装包 (2026-12-06)
 docs/deliveries/phase2b-review.md | 25 +++++++++++++++++++++++++
 pyproject.toml                    |  2 +-
 2 files changed, 26 insertions(+), 1 deletion(-)

7a74fa8 fix(缺陷): 校验失败结果并补齐原用例回归目标 (2026-12-06)
 docs/deliveries/phase2b-review.md      | 14 +++++++
 qaw/core/defect_service.py             | 12 +++++-
 qaw/playbooks/triage_failure.md        |  2 +-
 tests/test_lane_b_defect_knowledge.py  |  4 +-
 tests/test_phase2b_defect_knowledge.py | 77 +++++++++++++++++++++++++++-------
 5 files changed, 88 insertions(+), 21 deletions(-)

47bd0d0 fix(接口): 保留重复同步后的未覆盖接口缺口 (2026-12-06)
 docs/deliveries/phase2b-review.md           | 15 +++++++++++++++
 qaw/core/apifox_service.py                  |  4 ++--
 qaw/interfaces/assistant/tool_registry.py   |  2 +-
 qaw/interfaces/web/templates/endpoints.html |  4 ++--
 tests/test_lane_a_apifox.py                 |  2 ++
 tests/test_phase2b_apifox_sync.py           | 12 ++++++++----
 6 files changed, 30 insertions(+), 9 deletions(-)

40b667e fix(凭证): 加密模型密钥与同步令牌并迁移旧配置 (2026-12-06)
 docs/deliveries/phase2b-review.md      | 21 +++++++++++
 pyproject.toml                         |  1 +
 qaw/core/apifox_service.py             | 44 ++++++----------------
 qaw/core/credentials.py                | 67 ++++++++++++++++++++++++++++++++++
 qaw/interfaces/assistant/key_store.py  | 20 +++++-----
 qaw/interfaces/web/templates/chat.html |  4 +-
 tests/test_phase2b_apifox_sync.py      | 14 +++++++
 tests/test_phase2b_assistant.py        | 20 ++++++++++
 uv.lock                                |  2 +
 9 files changed, 150 insertions(+), 43 deletions(-)

3862a39 fix(助手): 统一完整工具集并校验参数与人工确认边界 (2026-12-06)
 docs/deliveries/phase2b-review.md         |  15 ++++
 qaw/interfaces/assistant/client.py        |   9 ++-
 qaw/interfaces/assistant/service.py       |  42 +++++++++--
 qaw/interfaces/assistant/tool_registry.py | 114 +++++++++++++++++++++++++++---
 qaw/interfaces/mcp/apifox_tools.py        | 102 +-------------------------
 qaw/interfaces/mcp/server.py              |  25 +++++--
 qaw/interfaces/mcp/suite_tools.py         |  95 ++-----------------------
 qaw/interfaces/web/routes/chat.py         |   9 ++-
 qaw/interfaces/web/templates/chat.html    |   2 +-
 tests/test_phase2b_apifox_sync.py         |   2 +-
 tests/test_phase2b_assistant.py           |  89 +++++++++++++++++++++--
 11 files changed, 277 insertions(+), 227 deletions(-)

df545a3 fix(套件): 修复超时残留任务与页面阻塞并补齐步骤校验 (2026-12-06)
 docs/deliveries/phase2b-review.md   | 28 ++++++++++++++
 qaw/core/suite_service.py           | 45 +++++++++++++++++-----
 qaw/interfaces/web/routes/suites.py | 10 +++--
 tests/test_phase2b_suites.py        | 76 ++++++++++++++++++++++++++++++++++++-
 4 files changed, 143 insertions(+), 16 deletions(-)
```

## 2. Ruff & Pytest

```
$ .venv/bin/ruff check .
All checks passed!
ruff 退出码: 0
$ .venv/bin/pytest -q
........................................................................ [ 39%]
........................................................................ [ 78%]
.......................................                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.13/site-packages/fastapi/testclient.py:1
  /Users/silent/Code/QAWorkbench/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
183 passed, 1 warning in 16.72s
pytest 退出码: 0
```

## 3. Diff Stat

```
 README.md                                          |   2 +-
 docs/DESIGN.md                                     |  31 ++--
 .../evidence/phase2b-review/assistant-tools.png    | Bin 0 -> 130917 bytes
 .../evidence/phase2b-review/defect-regression.png  | Bin 0 -> 128004 bytes
 .../evidence/phase2b-review/failed-run.png         | Bin 0 -> 164748 bytes
 .../evidence/phase2b-review/knowledge-edited.png   | Bin 0 -> 115790 bytes
 .../evidence/phase2b-review/regression-passed.png  | Bin 0 -> 160906 bytes
 .../evidence/phase2b-review/suite-passed.png       | Bin 0 -> 137794 bytes
 docs/deliveries/phase2b-review.md                  | 187 +++++++++++++++++++++
 docs/deliveries/phase2b.md                         |  80 +++++----
 pyproject.toml                                     |   3 +-
 qaw/core/apifox_service.py                         |  48 ++----
 qaw/core/credentials.py                            |  67 ++++++++
 qaw/core/defect_service.py                         |  12 +-
 qaw/core/knowledge_service.py                      |   2 +-
 qaw/core/suite_service.py                          |  48 ++++--
 qaw/interfaces/assistant/client.py                 |   9 +-
 qaw/interfaces/assistant/key_store.py              |  20 ++-
 qaw/interfaces/assistant/service.py                |  42 ++++-
 qaw/interfaces/assistant/tool_registry.py          | 116 +++++++++++--
 qaw/interfaces/cli/suite_cli.py                    |   2 +-
 qaw/interfaces/mcp/apifox_tools.py                 | 102 +----------
 qaw/interfaces/mcp/server.py                       |  30 ++--
 qaw/interfaces/mcp/suite_tools.py                  |  95 +----------
 qaw/interfaces/web/routes/chat.py                  |   9 +-
 qaw/interfaces/web/routes/suites.py                |  10 +-
 qaw/interfaces/web/templates/chat.html             |   6 +-
 qaw/interfaces/web/templates/endpoints.html        |   4 +-
 qaw/interfaces/web/templates/suite_detail.html     |   6 +-
 qaw/playbooks/triage_failure.md                    |   2 +-
 tests/test_lane_a_apifox.py                        |   2 +
 tests/test_lane_b_defect_knowledge.py              |   4 +-
 tests/test_phase2b_apifox_sync.py                  |  28 ++-
 tests/test_phase2b_assistant.py                    | 109 +++++++++++-
 tests/test_phase2b_defect_knowledge.py             |  77 +++++++--
 tests/test_phase2b_suites.py                       |  76 ++++++++-
 uv.lock                                            |   2 +
 37 files changed, 854 insertions(+), 377 deletions(-)
```

## 4. Core Diff (排除测试夹具与锁文件)

```diff
diff --git a/README.md b/README.md
index 3712a1d..603f180 100644
--- a/README.md
+++ b/README.md
@@ -52,7 +52,7 @@ export QAW_DATA_DIR=instance
 .venv/bin/qaw-mcp
 ```
 
-当前边界：Phase 2 已全部交付——Phase 2A（草案流水线与脚手架，见 `docs/deliveries/phase2a-draft-pipeline.md`）与 Phase 2B（无代码编排套件 `/suites`、缺陷归因 `/defects`、知识库 `/knowledge`、Web AI 助手 `/chat`、Apifox 在线同步，见 `docs/deliveries/phase2b.md`）。MCP 工具共 21 个（17 个核心工具 + 套件 2 个 + Apifox 2 个）。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
+当前边界：Phase 2A 草案流水线与脚手架已交付，见 [对应报告](docs/deliveries/phase2a-draft-pipeline.md)。Phase 2B 已实现套件 `/suites`、缺陷 `/defects`、知识库 `/knowledge`、AI 助手 `/chat` 和 Apifox 在线同步；**2.5 的 `.qa/` 文件同步及完整缺陷分类仍待补齐**，逐项验收见 [Phase 2B 交付报告](docs/deliveries/phase2b.md) 与 [本次复查记录](docs/deliveries/phase2b-review.md)。MCP 与 Web 助手共用全部 21 个工具；保存到本地的模型 Key 和 Apifox Token 均加密，旧明文首次读取时自动迁移。备份实例时须保留完整 `instance/keys/`，以便主密钥与密文配对恢复。Phase 1 的 Recipe `regex` 输出格式仍未支持，详见第一批交付文档。
 
 ## 多人并行开发说明
 
diff --git a/docs/DESIGN.md b/docs/DESIGN.md
index 027e4c0..fe23599 100644
--- a/docs/DESIGN.md
+++ b/docs/DESIGN.md
@@ -31,7 +31,7 @@ flowchart TD
         APIFOX["Apifox / OpenAPI 解析与 Diff 引擎"]
         GEN["模板渲染器 + 4 道机械质量门禁"]
         QUEUE["异步任务队列与环境互斥锁 (Worker)"]
-        KB["知识库与 Playbooks 管理 (.qa/)"]
+        KB["知识库与 Playbooks 管理 (SQLite)"]
         DB[("SQLite (WAL 模式)")]
     end
 
@@ -97,7 +97,7 @@ QAWorkbench/
 │   │   ├── worker.py               # 单进程后台 Worker（轮询 SQLite 任务表并执行）
 │   │   ├── draft_service.py        # Spec-First 草案状态机、模板渲染、质量门禁、Diff 采纳落盘
 │   │   ├── defect_service.py       # 失败归因、缺陷草稿、回归清单、Markdown 报告导出
-│   │   └── knowledge_service.py    # .qa/ 知识库与精简 playbooks 读写
+│   │   └── knowledge_service.py    # SQLite 跨会话知识库读写
 │   ├── templates_code/             # 4 类代码生成 Jinja2 模板（给确定性渲染器用）
 │   │   ├── api_endpoint.py.j2
 │   │   ├── service_method.py.j2
@@ -539,28 +539,33 @@ AI 只需填写这份结构化 JSON（约 15 个字段），大幅降低弱模
 
 ## 8. 统一能力与接口清单（Web / CLI / MCP）
 
-### 8.1 MCP & CLI 窄口工具清单（核心 16 个工具）
+### 8.1 MCP & CLI 窄口工具清单（17 个核心工具 + 4 个扩展工具）
 
-以下工具同时注册到 `qaw` CLI、MCP Server 和 Phase 2 的 Web AI 助手中，权限分为 `read`（自动执行）、`exec_test`（测试环境可执行）、`write_repo`（必须经人工确认）：
+以下能力由 `qaw` CLI、MCP Server 和 Phase 2 的 Web AI 助手调用同一服务层；MCP 与助手共用全部 21 个工具函数。权限标签沿用注册表：`read` 用于查询，`exec_test` 用于索引、同步和测试执行，`write_repo` 用于工作台草案与知识条目写入。正式目标仓库的写入继续走人工采纳流程；助手中模型自传 `confirmed=true` 会返回 `CONFIRMATION_REQUIRED`。
 
 | 工具名 | 权限级别 | 功能与抗弱模型设计 |
 | :--- | :--- | :--- |
 | `list_projects` | `read` | 列出已挂载项目及允许环境 |
-| `sync_project_index` | `read` | 增量触发 AST 扫描用例与能力目录 |
+| `sync_project_index` | `exec_test` | 增量触发 AST 扫描用例与能力目录 |
 | `search_cases` | `read` | 按关键词/模块/marker/失败状态检索用例语义卡片 |
 | `get_case_detail` | `read` | 读取单条用例的语义卡片 + 精简源码片段 |
 | `search_endpoints` | `read` | 按路径/目录/变更状态（`added`/`modified`）查接口 |
 | `get_endpoint_schema` | `read` | 获取单个接口展开 `$ref` 后的精简 Schema 与必填字段 |
-| `get_api_coverage_gaps` | `read` | 返回未覆盖或已变更待补测的接口列表 |
+| `get_api_coverage_gaps` | `read` | 返回当前快照中尚未关联用例的接口；字段变更后的回归验收仍需单独确认 |
 | `list_capabilities` | `read` | 查询项目已有 Service/Helper/Fixture 签名（写草案前必调） |
 | `list_recipes` | `read` | 查询可用造数与工具脚本列表及其参数 Schema |
 | `run_recipe` | `exec_test` | 校验入参和环境白名单后执行造数，返回结构化提取结果 |
 | `run_pytest_scope` | `exec_test` | 按安全环境规则入队执行指定用例/目录/套件，返回 `run_id` |
 | `get_run_result` | `read` | 读取执行摘要、失败断言与脱敏 HTTP 轨迹 |
-| `submit_draft` | `read` | 提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果 |
+| `submit_draft` | `write_repo` | 提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果，保存于工作台 |
 | `render_and_check_draft` | `exec_test` | 触发模板渲染 + 4 道门禁检查（仅预览，不改原仓库） |
-| `create_defect_draft` | `read` | 基于失败 `run_id` 自动组装带证据的缺陷草稿与回归建议 |
-| `query_knowledge` / `save_knowledge` | `read` | 读写 `.qa/` 跨会话知识库（环境怪癖、Flaky 结论、业务规则） |
+| `create_defect_draft` | `write_repo` | 基于失败 `run_id` 自动组装带证据的缺陷草稿与回归建议，保存于工作台 |
+| `query_knowledge` | `read` | 查询 SQLite 跨会话知识库（环境怪癖、Flaky 结论、业务规则） |
+| `save_knowledge` | `write_repo` | 新增或更新经复核的 SQLite 知识条目；`.qa/` 文件同步待实现 |
+| `list_suites` | `read` | 列出指定项目的编排套件 |
+| `run_suite` | `exec_test` | 按序入队执行套件，需启动 Worker，危险 Recipe 需人工确认 |
+| `sync_apifox` | `exec_test` | 从 Apifox 只读导出 OpenAPI，在工作台保存快照与 Diff |
+| `get_apifox_config_status` | `read` | 查询 Apifox 配置状态，仅返回 Token 掩码 |
 
 > **关键安全红线**：MCP/CLI **故意不提供**“直接覆写仓库文件”的免审工具。`draft_service.apply_draft()` 必须由测试人员在 Web 页面点击确认，或在本地 CLI 显式带 `--approve` 交互确认后才写入目标仓库。
 
@@ -574,8 +579,8 @@ AI 只需填写这份结构化 JSON（约 15 个字段），大幅降低弱模
 4. **造数与工具中心 (`/recipes`)**：分类卡片展示，点开自动渲染参数表单，提交后右侧实时滚日志，结束后展示可一键复制的结果键值表。
 5. **执行台与报告 (`/runs`)**：队列状态、实时日志流、单条用例断言与 HTTP 轨迹展开、一键重跑失败用例、一键导出 Markdown 测试报告。
 6. **无代码草案与门禁工作台 (`/drafts`)**：查看 AI 或人工创建的中文草案表单、查看门禁 4 道检查结果、查看代码 Unified Diff、点击“采纳写入”。
-7. **缺陷归因与回归 (`/defects`)**：失败用例自动归类（环境阻塞 / Flaky / 真实缺陷）、证据预览、回归清单一键触发重跑。
-8. **知识库与 Playbooks (`/knowledge`)**：Markdown 卡片式维护 `.qa/` 经验条目与精简任务卡。
+7. **缺陷归因与回归 (`/defects`)**：失败用例归类、证据预览、回归清单一键触发重跑；当前自动分类为环境阻塞 / 真实缺陷，Flaky 与需求缺口的自动判断待补齐。
+8. **知识库与 Playbooks (`/knowledge`)**：Markdown 卡片式维护 SQLite 经验条目，附带精简任务卡；`.qa/` 文件同步待补齐。
 9. **AI 测试助手 (`/chat`，Phase 2)**：内嵌对话侧栏/全页，支持选模型（OpenAI 兼容或桥接本地 CLI）、展示每次 Tool Calling 的入参与结果、一键跳转生成的草案或运行记录。
 
 ---
@@ -585,7 +590,7 @@ AI 只需填写这份结构化 JSON（约 15 个字段），大幅降低弱模
 无需引入重型 RBAC、Redis 或 MySQL，通过 4 个轻量机制平滑过渡：
 
 1. **资产分层存储**：
-   - **走 Git 共享**：被测测试仓库、`.qaw/project.yaml`、`.qaw/recipes/*.yaml`、`.qa/` 知识库导出文件。
+   - **走 Git 共享**：被测测试仓库、`.qaw/project.yaml`、`.qaw/recipes/*.yaml`；`.qa/` 知识库导出文件待实现。
    - **走单机 SQLite（WAL）**：运行记录、索引缓存、任务队列、草案草稿。
 2. **极简操作人标识**：无密码登录，首次打开 Web 弹窗或右上角填写昵称（存于浏览器 Cookie），所有 `runs`、`drafts`、`defects` 自动记录 `operator`。
 3. **环境写操作互斥锁**：`worker.py` 在调度 `runs` 时，读取 `lock_key`（如 `vonci:test:write`）。只读任务可并发，同一环境的写/造数任务自动串行排队，避免 2–3 人同时跑导致测试账号数据打架。
@@ -610,6 +615,8 @@ AI 只需填写这份结构化 JSON（约 15 个字段），大幅降低弱模
 
 ### Phase 2：抗弱模型无代码生成 + Web AI 助手 + 缺陷闭环（预计 2~3 周）
 
+> <span style="color:#b91c1c">2026-12-06 复查状态：2.5 的 `.qa/` 文件同步和完整缺陷分类仍待补齐；真实模型与 Apifox 成功链路待配置凭据验收。下表保留目标 DoD，当前完成度与证据见 `docs/deliveries/phase2b.md` 和 `phase2b-review.md`。</span>
+
 | 序号 | 模块与任务 | 具体交付物 | 验收标准（DoD） |
 | :--- | :--- | :--- | :--- |
 | **2.1** | 能力目录索引 | `scan_capabilities` 实现 | 自动扫描 `services/`、`apis/`、`primitives/`，MCP `list_capabilities` 能精准按业务域返回已有方法签名 |
diff --git a/docs/deliveries/phase2b-review.md b/docs/deliveries/phase2b-review.md
new file mode 100644
index 0000000..465d771
--- /dev/null
+++ b/docs/deliveries/phase2b-review.md
@@ -0,0 +1,187 @@
+# Phase 2B 提交复查与整改记录
+
+- 日期：2026-12-06
+- 评审基线：`81f79b8`（Phase 2B 合并提交，相对第一父提交 `1eaf595`）
+- 基线验证：`.venv/bin/ruff check .` 通过；`.venv/bin/pytest` 为 167 passed、1 条既有 Starlette 弃用提示。
+- 复查范围：套件服务及三端入口、缺陷与知识库页面、助手工具调用、Apifox 同步、打包资源和交付声明。
+
+> <span style="color:#b91c1c">验收边界：原报告宣称 Phase 2 全部完成，但 `.qa/` 文件同步、完整缺陷归因和套件运行历史持久化仍有缺口。各项整改及剩余范围以本记录为准。</span>
+
+## 1. 套件编排
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P1 | Web `POST /suites/{id}/run`，Worker 尚未结束当前步骤 | `async` 路由直接执行同步轮询及 `time.sleep`，其他请求被阻塞 | 轮询交给线程池，原有 Worker 队列继续执行；并发静态资源请求测试覆盖 |
+| P1 | 无 Worker，步骤超时；该步骤 `stop_on_fail=false` | 当前 run 留在 queued，下一步仍入队；稍后启动 Worker 会执行已报告失败的操作 | 超时取消当前 run 并停止套件；验证 Worker 后启时没有遗留任务可领取 |
+| P2 | 只更新套件环境，test → staging，已有 Recipe 仅允许 test | 保存成功，运行到 Recipe 时才失败 | 更新环境时重新校验全部原有步骤，失败时保留旧配置 |
+| P2 | pytest 步骤 `params={"markers":["write"]}` | 创建成功，执行时静默把列表转为字符串；前置造数可能已执行 | 创建和执行前校验 pytest 参数及适配器环境限制 |
+| P2 | 当前项目 cookie 与套件所属项目不同，打开套件详情 | 环境选项取自 cookie 指向项目 | 环境与项目上下文取自套件所属项目 |
+
+复现与回归：
+
+```bash
+.venv/bin/pytest tests/test_phase2b_suites.py -q
+.venv/bin/ruff check .
+.venv/bin/pytest
+```
+
+新增的 4 个状态与参数回归在修复前全部失败；最终门禁结果见本记录末尾。
+
+## 2. AI 助手与 MCP
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P1 | `create_app(custom_config)` 配置独立数据目录，聊天调用 `list_projects` | 工具从进程 `QAW_DATA_DIR` 打开另一份库，返回空项目或其他实例数据 | 每轮工具调用通过 ContextVar 使用当前应用配置，线程池之间相互隔离 |
+| P1 | 模型调用 `run_recipe` / `run_suite` 并传 `confirmed=true` | 模型自行满足人工确认条件 | 聊天循环返回 `CONFIRMATION_REQUIRED`；危险操作转 Recipe 或套件页面确认 |
+| P1 | 模型生成参数 `params={"token":"<测试值>"}` | HTTP 客户端先脱敏，真实执行收到 `***REDACTED***` | 执行使用原始参数，展示、落盘和返回模型的结果继续脱敏 |
+| P2 | 聊天查套件或同步 Apifox | 助手 17 个工具，MCP 21 个工具 | 21 个工具全部使用同一个函数对象；去掉扩展工具重复的 DB/错误处理 |
+| P2 | 可空 `dict` / `str` 参数及 `targets="tests"` | PEP 604 Union 退成空 Schema，错误类型流入服务层 | Union 明确输出 `anyOf`，调用前按函数类型严格校验并返回结构化错误 |
+| P2 | 模型返回截断参数 JSON | 参数被替换成 `{}`，可能按默认值执行 | 保留解析错误，返回 `INVALID_ARGUMENTS`，本轮继续让模型修正 |
+| P2 | `POST /chat` 传 `session_id="../escape"` | 原始 ValueError 导致 500 | 路由转成中文 `QawError` 400；模型循环在线程池执行 |
+| P2 | 助手 `create_defect_draft` 返回缺陷 ID | 页面链接错误指向 `/drafts` | 按缺陷和套件类型分别指向 `/defects` 与 `/suites` |
+
+5 个新增复现在修复前全部失败；针对助手、MCP、Apifox、套件的 79 个测试已通过。
+
+## 3. 本地凭证加密
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P1 | Web 保存模型 Key 或 Apifox Access Token，读取 `instance/keys/` 对应文件 | 文件权限为 0600，但内容为明文，与 DESIGN §5.1 / §10 的加密要求有差距 | 两类凭证统一采用 Fernet 加密，原子替换写入；主密钥 `keys/master.key` 权限 0600，目录 0700 |
+| P2 | 升级后读取既有明文配置 | 原格式缺少迁移路径 | 首次读取自动迁移；环境变量仍优先；缺少或损坏主密钥返回中文结构化错误 |
+
+4 个加密与迁移断言在修复前全部失败。验证命令：
+
+```bash
+uv sync --locked --extra dev --extra mcp
+.venv/bin/pytest tests/test_phase2b_assistant.py tests/test_phase2b_apifox_sync.py -q
+```
+
+迁移、备份与恢复：
+
+- 安装本批依赖后正常启动工作台，首次读取旧模型 Key / Apifox 配置时自动加密。
+- 备份实例时保留完整 `instance/keys/` 目录；主密钥和密文文件必须配对恢复。
+- 读取密文时若主密钥缺失，保留文件并报告恢复路径；主密钥与凭证均受当前操作系统账号的文件权限保护。
+- 接口和页面继续只返回掩码；环境变量中的 Key 使用原有优先级，执行时解密，落盘、日志和展示继续脱敏。
+
+## 4. 接口覆盖缺口
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P2 | 无关联用例，连续同步同一份包含 3 个接口的 OpenAPI | 第二次 Diff 无变化，覆盖缺口从 3 变成 0；删除一个接口后，剩余两个未覆盖接口也消失 | 缺口按当前快照与用例关联计算，与 Diff 状态分开；第二次仍为 3，删除后为 2 |
+| P2 | 已有关联用例，重复导入同一份 Swagger，再清空 `linked_endpoints` | 未变化接口始终没有缺口 | 有关联时缺口为 0；清空关联后恢复为 1，指定不存在快照仍返回 NOT_FOUND |
+
+上述 4 个复现在修复前均失败。Web 缺口标题和助手工具说明同步改为“当前快照中尚未关联用例”，避免把静态关联计数表述成字段级回归验收。
+
+```bash
+.venv/bin/pytest tests/test_lane_a_apifox.py tests/test_phase2b_apifox_sync.py -q
+.venv/bin/ruff check .
+.venv/bin/pytest
+```
+
+## 5. 缺陷入口与回归重跑
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P2 | Web `POST /defects/from-run`，选择 `outcome=passed` 或 `skipped` 的 nodeid | 返回 303 并新增“用例执行失败”缺陷 | 服务层仅允许 failed / error；其余结果返回中文 400，缺陷表记录数保持原值；MCP 与助手复用同一校验 |
+| P1 | 缺陷详情点击重跑，失败用例在文件中还有其他用例 | 只重跑其他用例，原失败用例始终漏跑 | 回归清单首项包含原失败 nodeid，同文件关联项随后保留 |
+| P2 | 单用例文件生成缺陷，或读取历史上空清单的缺陷 | 页面没有重跑入口，提交重跑返回 400 | 单用例可以重跑；读取既有缺陷时补齐原 nodeid 并去重，无需改表或手工迁移 |
+
+6 个入口与重跑复现在修复前全部失败。验证直接检查队列中的 `params_json.targets`，确保原失败用例实际进入执行目标。
+
+```bash
+.venv/bin/pytest tests/test_lane_b_defect_knowledge.py tests/test_phase2b_defect_knowledge.py -q
+```
+
+## 6. 安装包任务卡资源
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P2 | `uv build --wheel --offline` 后检查 wheel 的 `qaw/playbooks/` | 包配置只包含 `*.yaml`，3 张 Markdown 任务卡全部遗漏；源码测试通过，安装包缺资源 | 包配置改为包含 `playbooks/*.md`，以实际 wheel 归档核验 3 张任务卡及其 Input / Output Schema |
+
+复现使用 `/tmp/qaw-phase2b-review-wheel-before/`，其中任务卡数量为 0；修复后使用独立输出目录重新构建。
+
+```bash
+uv build --wheel --offline --out-dir /tmp/qaw-phase2b-review-wheel
+.venv/bin/python - <<'PY'
+from pathlib import Path
+from zipfile import ZipFile
+
+wheel = next(Path("/tmp/qaw-phase2b-review-wheel").glob("*.whl"))
+with ZipFile(wheel) as archive:
+    names = sorted(name for name in archive.namelist() if name.startswith("qaw/playbooks/"))
+    assert len(names) == 3, names
+    for name in names:
+        text = archive.read(name).decode("utf-8")
+        assert "## Input Schema" in text and "## Output Schema" in text, name
+    print(wheel.name, names)
+PY
+```
+
+## 7. 浏览器复验发现的表格溢出
+
+| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
+| --- | --- | --- | --- |
+| P2 | 1200px 宽浏览器打开含 `tests/api/order/test_order_create.py::test_create_order_returns_created_status` 的套件详情 | 步骤引用连续长字符串撑开表格，显示名与参数列挤压，末列超出面板 | 引用与参数单元格复用现有 `preview` 换行样式，保留完整 nodeid 与执行链接 |
+
+## 8. 真实浏览器验收与复现步骤
+
+验收使用 sample_repo 的独立临时副本，数据目录、SQLite 与运行产物均保存在临时目录；真实 TestFramework 与产品接口保持原状。浏览器访问 `127.0.0.1:8804`，套件详情使用 1200px 宽窗口检查换行与列宽。
+
+| 操作 | 输入与实际结果 | 截图 |
+| --- | --- | --- |
+| 两步套件执行 | `suite-74fe585d5a09`，环境 `test`，先执行 `sample-seed-order`（`amount=100`、`channel_order=["vx","zfb"]`），再运行订单 pytest；run `40afffb5654f45ee90310dc86d98fd30` 通过 | [套件通过](evidence/phase2b-review/suite-passed.png) |
+| 注入断言失败 | 副本订单状态由 `CREATED` 改为 `REJECTED`，执行同一 nodeid；run `588b444e710e45f6b9aba927d0ccae30` 为 failed，页面保留实际值与预期值 | [失败证据](evidence/phase2b-review/failed-run.png) |
+| 创建缺陷 | 从失败运行创建缺陷，回归清单包含原始 `tests/api/order/test_order_create.py::test_create_order_returns_created_status` | [缺陷与回归目标](evidence/phase2b-review/defect-regression.png) |
+| 恢复并回归 | 副本恢复 `CREATED`，从缺陷页发起重跑；run `8251c6c7dae642e1a1e316bf996b5615` 通过 | [回归通过](evidence/phase2b-review/regression-passed.png) |
+| 编辑知识库 | 通过 `/knowledge` 编辑并保存条目，页面显示更新后的内容 | [知识条目](evidence/phase2b-review/knowledge-edited.png) |
+| 助手配置边界 | `/chat` 展示全部 21 个工具及模型未配置提示；真实模型调用待凭据验收 | [助手工具](evidence/phase2b-review/assistant-tools.png) |
+
+从仓库根目录准备独立验证实例：
+
+```bash
+uv sync --locked --extra dev --extra mcp
+export QAW_REVIEW_ROOT="$(mktemp -d /tmp/qaw-phase2b-review-XXXXXX)"
+export QAW_DATA_DIR="$QAW_REVIEW_ROOT/data"
+cp -R tests/fixtures/sample_repo "$QAW_REVIEW_ROOT/repo"
+.venv/bin/python - <<'PY'
+import os
+import sys
+from pathlib import Path
+
+config = Path(os.environ["QAW_REVIEW_ROOT"]) / "repo/.qaw/project.yaml"
+config.write_text(
+    config.read_text(encoding="utf-8").replace("python_bin: python3", f"python_bin: {sys.executable}"),
+    encoding="utf-8",
+)
+PY
+.venv/bin/qaw init
+.venv/bin/qaw project add "$QAW_REVIEW_ROOT/repo"
+.venv/bin/qaw index sync sample-shop
+.venv/bin/qaw web --host 127.0.0.1 --port 8804
+```
+
+浏览器选择 `sample-shop` → `/suites` 新建“Recipe + pytest”两步套件，使用上表参数与 nodeid → 执行并确认两步通过。随后仅在临时副本中修改订单夹具返回状态，执行失败后从运行页创建缺陷，恢复夹具再从缺陷页重跑。新实例会生成新的套件与运行 ID。Web 自带后台 Worker，终止该服务即可结束本次实例验证。
+
+## 9. 提交门禁与剩余验收边界
+
+```bash
+.venv/bin/ruff check .
+.venv/bin/pytest
+git diff --check
+```
+
+结果：Ruff `All checks passed!`，pytest **183 passed、1 warning**，Diff 空白检查通过。唯一 Warning 为 Phase 1 既有 `fastapi/testclient.py` 的 `StarletteDeprecationWarning`，新增 Warning 为 0。推前评审包会再次运行门禁并记录完整输出。
+
+本次修复已拆为 7 个中文提交：
+
+| 提交 | 内容 |
+| --- | --- |
+| `df545a3` | `fix(套件): 修复超时残留任务与页面阻塞并补齐步骤校验` |
+| `3862a39` | `fix(助手): 统一完整工具集并校验参数与人工确认边界` |
+| `40b667e` | `fix(凭证): 加密模型密钥与同步令牌并迁移旧配置` |
+| `47bd0d0` | `fix(接口): 保留重复同步后的未覆盖接口缺口` |
+| `7a74fa8` | `fix(缺陷): 校验失败结果并补齐原用例回归目标` |
+| `e7c45dd` | `fix(打包): 将三张 Markdown 任务卡纳入安装包` |
+| `8d2bf78` | `fix(页面): 修复套件详情长引用与参数列溢出` |
+
+剩余边界：`.qa/` 文件同步、Flaky / spec_gap 自动分类和套件级历史独立持久化尚未实现；真实模型与 Apifox 成功链路待有效凭据验收。步骤 run 已持久化，保留详情页 `?run_ids=` 刷新仍能回显结果。完整范围以 [Phase 2B 交付报告](phase2b.md) 为准。
diff --git a/docs/deliveries/phase2b.md b/docs/deliveries/phase2b.md
index 9890aeb..0691fba 100644
--- a/docs/deliveries/phase2b.md
+++ b/docs/deliveries/phase2b.md
@@ -2,67 +2,69 @@
 
 - 验收日期：2026-12-06
 - 基线提交：`1eaf595e2faa8e5fa7d9b8f02dc5d730f80e9286`（`main`，PR #2 评审包移入 `docs/changelog/` 之后）
-- 分支：`feat/phase-2b`
-- 本批结论：**Phase 2 全部 DoD 已闭合（2.4 / 2.5 / 2.6 + Apifox 在线同步）**；Phase 2A 已在 PR #1 合并，本批只做 2B。
+- 原交付分支：`feat/phase-2b`；复查基线：`81f79b8`，整改在 `main` 收口。
+- 本批结论：2.4 套件、2.5 缺陷与知识库页面、2.6 助手及 Apifox 同步已实现；**Phase 2 DoD 仍有未完成项**。本报告已按 2026-12-06 复查更新，逐项问题与截图见 [复查整改记录](phase2b-review.md)。
 - 工作方式：2.4 / 2.5 / 2.6 / Apifox 四条线并行实现、目录所有权隔离，最后由总协调人统一接线（`web/app.py`、`base.html`、`cli/main.py`、`mcp/server.py`）并联调。
 
+> <span style="color:#b91c1c">未完成项：2.5 的 `.qa/` 文件同步、Flaky / spec_gap 自动分类仍待实现；真实模型与 Apifox 成功链路待配置有效凭据验收。套件级历史尚无独立持久化。以下分别记录实现状态与实测边界。</span>
+
 ## 一、范围对照表（对照 DESIGN §10 Phase 2）
 
 | 序号 | DESIGN 对应 | 交付物 | 状态 |
 | :--- | :--- | :--- | :--- |
 | 2.4 | 无代码编排套件 | `qaw/core/suite_service.py` + `/suites` 页面 + `/cases` 存为套件 + `qaw suite` CLI + MCP `list_suites` / `run_suite` | 已完成 |
-| 2.5 | 缺陷归因、知识库与 Playbooks | `/defects`、`/knowledge` 页面 + `qaw/playbooks/` 3 张任务卡（`defect_service` / `knowledge_service` 为 Phase 1 已有，本批只补 Web 面与只读查询） | 已完成 |
-| 2.6 | Web 内嵌 AI 助手 | `qaw/interfaces/assistant/`（与 MCP 共用工具注册表）+ `/chat` 页面 | 已完成 |
-| 2.6 延伸 | Apifox 在线同步（§5.1 第 2 项） | `apifox_service.sync_from_apifox`（POST 导出接口）+ `/endpoints` 同步按钮 + `qaw apifox` CLI + MCP `sync_apifox` | 已完成 |
+| 2.5 | 缺陷归因、知识库与 Playbooks | `/defects`、`/knowledge`、3 张任务卡及 wheel 资源；回归包含原失败用例 | 部分完成：知识存 SQLite，`.qa/` 文件同步与完整自动分类待补 |
+| 2.6 | Web 内嵌 AI 助手 | `qaw/interfaces/assistant/`、`/chat`、与 MCP 共用全部 21 个工具、本地凭证加密 | 实现完成；真实模型调用待有效凭据验收 |
+| 2.6 延伸 | Apifox 在线同步（§5.1 第 2 项） | `apifox_service.sync_from_apifox`、Web / CLI / MCP 入口、快照与覆盖缺口 | 实现完成；Mock 契约与错误路径已测，真实成功链路待有效凭据验收 |
 
 ### DoD 检查表
 
 | DoD | 证据 |
 | :--- | :--- |
-| 2.4：页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行 | `tests/test_phase2b_suites.py` 11 个测试：真实 Worker 驱动的按序通过（断言第一步 `finished_at <=` 第二步 `created_at`）、失败步骤中断且第二步未入队、`stop_on_fail=False` 继续；Web 列表/新建/详情 200 与执行跳转 |
-| 2.4：套件 CRUD 与步骤校验 | 创建/更新时校验空步骤、未知 kind、不存在的 recipe（`NOT_FOUND`）、recipe 参数与环境白名单、非法环境（`ENV_FORBIDDEN`），均返回中文 `QawError` |
-| 2.5：失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告 | `tests/test_phase2b_defect_knowledge.py` 9 个测试：`/defects/from-run` 生成草稿并 303 跳详情页，详情页含 `evidence_md` 预览与回归清单；报告导出复用既有 `/runs/{id}/report.md`（`export_run_report_md`） |
+| 2.4：页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行 | `tests/test_phase2b_suites.py` 覆盖真实 Worker 按序执行、失败中断与继续；真实浏览器完成 Recipe + pytest 两步套件，截图见复查记录第 8 节 |
+| 2.4：套件 CRUD 与步骤校验 | 创建/更新时校验步骤、Recipe 参数、环境及 pytest 适配器限制；只改环境时重新校验原有步骤；超时取消当前任务并停止，Web 轮询交给线程池 |
+| 2.5：失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告 | `/defects/from-run` 仅允许 failed / error 记录生成草稿，详情包含证据与回归清单；报告复用 `/runs/{id}/report.md`；完整自动分类仍待补 |
 | 2.5：回归清单一键重跑 | 缺陷详情 `POST /defects/{id}/rerun` 仅调 `runner_service.enqueue_pytest_run` 入队，303 跳新 run；测试在 DB 核查新 run 为 `queued` 且 `target_ref` 含回归 nodeid |
-| 2.5：`.qa/` 知识条目可页面编辑并被 MCP 读取 | `/knowledge` 列表/搜索/新建·编辑（`save_knowledge` 同主题同标题 upsert）；MCP `query_knowledge` / `save_knowledge` 为 Phase 1 已有，未动。**注意**：知识库实际存储是 SQLite `knowledge_entries` 表，全仓无 `.qa/` 文件读写代码（见第四节已知限制 2） |
-| 2.5：Playbooks 精简任务卡 | `qaw/playbooks/` 3 张：`triage_failure`、`create_case_from_endpoint`、`sync_apifox_and_fill_gaps`，每张含 `## Input Schema` 与 `## Output Schema`；未做 3.2 的 `refactor_legacy_case` |
-| 2.6：支持配置 OpenAI 兼容模型（Key 加密存本地），浏览器直接聊天调用与 MCP 完全一致的工具集 | `tests/test_phase2b_assistant.py` 34 个测试：注册表与 MCP 工具集一致（17 个核心工具、同一函数对象、无通用文件读写/bash 工具）；`/chat` 页面 200 与 Fake 客户端发帖全流程 |
+| 2.5：`.qa/` 知识条目可页面编辑并被 MCP 读取 | 部分完成：Web 与 MCP 共用 SQLite `knowledge_entries`；真实浏览器已编辑并保存知识条目，`.qa/` 文件同步待补 |
+| 2.5：Playbooks 精简任务卡 | `triage_failure`、`create_case_from_endpoint`、`sync_apifox_and_fill_gaps` 均含 Input / Output Schema；实际 wheel 已检查包含全部 3 张；3.2 的 `refactor_legacy_case` 属后续范围 |
+| 2.6：支持配置 OpenAI 兼容模型（Key 加密存本地），浏览器直接聊天调用与 MCP 完全一致的工具集 | 注册表与 MCP 共用全部 21 个函数，Key / Token Fernet 加密、旧配置自动迁移，Fake 客户端覆盖工具循环；真实模型成功调用待验收 |
 | 2.6：执行循环上限与中断规则 | `MAX_STEPS = 8` 硬上限（按工具调用次数计）；同一工具+同一参数连续失败 2 次中断并返回中文原因；成功或换参即重置计数 |
 | Apifox：配置项目 ID + 只读 Token，一键拉取最新 OpenAPI JSON | `tests/test_phase2b_apifox_sync.py` 20 个测试；MockTransport 断言锁定 POST 契约（见第二节） |
 | Apifox：增量 Diff，禁清空重插 | 3 次同步后快照 3 行、接口行 8 行（旧行保留）；`added/modified/removed` 分类正确；代码中无任何 DELETE/TRUNCATE |
-| Apifox：同步后覆盖率缺口联动展示 | `sync_from_apifox` 返回 `coverage_gaps`（`get_coverage_gaps`）；`/endpoints` 页同步后展示 Diff 摘要与缺口列表 |
+| Apifox：同步后覆盖率缺口联动展示 | 缺口根据当前快照与用例关联计算，重复同步无 Diff 时仍保留未覆盖接口；页面展示 Diff 与缺口，字段级回归验收需单独确认 |
 | 三端薄调用层（Service First §1.2） | Web / CLI / MCP 共用同一服务层；新增的 CLI 子命令（`suite`、`apifox`）与 MCP 工具均为薄注册；对应测试见第四节 |
-| 每次提交前 Ruff + pytest 门禁 | 见第六节：`ruff check .` 全绿，`pytest` 167 passed |
+| 每次提交前 Ruff + pytest 门禁 | 见第五节及推前评审包：Ruff 通过，pytest 183 passed；既有 Warning 1，新增 0 |
 
 ## 二、四条线实现说明
 
 ### 2.4 无代码编排套件
 
 - 服务：`qaw/core/suite_service.py`。步骤格式 `{"kind": "recipe", "recipe_id", "params"}` / `{"kind": "pytest", "target", "name"}`，同时兼容 DESIGN §11.4 旧写法（入库前归一化）；`stop_on_fail` 默认 `True`。`SuiteOut` / `SuiteStepResult` / `SuiteRunResult` 定义在服务内（`models/` 冻结，不动它）。
-- 顺序执行：`worker.py` 没有“同步执行指定 run_id”的入口，服务层默认只做“入队 + 轮询 `get_run` 直到终态再入队下一步”，由外部 Worker（Web 后台 Worker 或 `qaw worker`）真正执行；无 Worker 时轮询到超时（默认 120s/步）返回 error 而非挂死。另设可选 `drive` 回调供无后台 Worker 的进程同步推进队列——CLI `suite run` 默认用它在进程内驱动 `Worker.run_once`（`--no-drive` 可关），Web/MCP 不传，依赖后台 Worker。
-- 套件运行结果不另建表持久化（schema 冻结）：Web 执行后重定向到详情页并以 `?run_ids=` 查询串带回各步 run_id。
+- 顺序执行：服务层入队后轮询 `get_run`，前一步结束后再入队下一步；Web 在线程池中等待，由后台 Worker 执行。无 Worker 时默认 120s/步超时，取消当前任务并始终停止套件，即使 `stop_on_fail=False`。CLI 默认通过 `drive=Worker.run_once` 驱动本地队列（`--no-drive` 可关）；MCP 依赖后台 Worker。
+- 各步骤 run 已持久化，套件级历史尚无独立表。Web 通过 `?run_ids=` 回显步骤结果，保留查询串刷新可继续显示，从列表重新进入则没有上次结果。
 - Web：`/suites` 列表/新建、`/suites/{id}` 详情/编辑/执行/删除；`/cases` 勾选后“存为套件”（`_case_cards.html` 勾选栏按钮，`formaction="/suites/new"`）。
 - CLI：`qaw suite list/create/run/show/delete`（`qaw/interfaces/cli/suite_cli.py`，`suite_app`）；MCP：`list_suites` / `run_suite`（`qaw/interfaces/mcp/suite_tools.py`，`register_suite_tools(mcp)`）。
 
 ### 2.5 缺陷归因与知识库收尾
 
-- 服务层复用 Phase 1：`defect_service`（`_infer_category`、`create_defect_from_run`、`export_run_report_md`）、`knowledge_service`（`query_knowledge` / `save_knowledge`）。本批仅在 `defect_service.py` 追加两个纯读函数 `list_defects`（按 category/status 过滤，非法值报中文错）与 `get_defect`（不存在报 `缺陷不存在`），已有函数一行未动——此前服务层没有缺陷列表/详情查询，路由按 Service First 不能写 SQL。
+- 服务层复用 `defect_service` 与 `knowledge_service`，补齐列表与详情查询。复查后仅 failed / error 用例可生成缺陷，回归清单首项始终包含原失败 nodeid，读取历史空清单时自动补齐并去重；知识存储仍为 SQLite。
 - Web：`GET /defects?category=&status=`（分类与状态双过滤）、`POST /defects/from-run`（需 `run_id` + `nodeid`，303 跳详情页）、`GET /defects/{id}`（证据预览、根因、回归清单）、`POST /defects/{id}/rerun`（回归重跑入队，303 跳新 run）；`GET /knowledge?q=&topic=&edit_id=`、`POST /knowledge`（新建/编辑，标签逗号分隔）。
 - Playbooks：`qaw/playbooks/triage_failure.md`、`create_case_from_endpoint.md`、`sync_apifox_and_fill_gaps.md`。
 
 ### 2.6 Web 内嵌 AI 助手
 
-- 包：`qaw/interfaces/assistant/`——`tool_registry.py`（17 个工具函数实现与定义，JSON Schema 由签名经 `inspect` + `get_type_hints` 派生）、`client.py`（OpenAI 兼容，httpx，单请求超时 60s，`trust_env=False`）、`service.py`（执行循环 + 结果链接提取）、`key_store.py`、`store.py`（聊天记录落盘 `instance/chat/` JSON）、`__init__.py`。
-- 工具共用方案：定义集中到 `tool_registry.py`，`qaw/interfaces/mcp/server.py` 改为薄注册层（只做 `mcp.tool()` 挂接，不复制工具行为）；测试断言 `REGISTRY[name].func is server._<name>`，证明是同一函数对象。权限级别：`read`（10 个）、`exec_test`（4 个）、`write_repo`（3 个）。**任务背景说 16 个工具，代码实际是 17 个**（`TOOL_NAMES` 与既有 MCP 测试均断言 17），本次按 17 个原样保留。
-- MCP 工具总数：核心 17 个 + 套件 2 个 + Apifox 2 个 = **21 个**。`TOOL_NAMES` 仍为 17 个核心工具（与助手注册表保持一致）；扩展工具另行注册，工具名见 `SUITE_TOOL_NAMES` / `APIFOX_TOOL_NAMES`。`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set` 已同步更新该口径。
-- Key：优先级环境变量 `QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）> `instance/keys/model.key` 文件；文件 0600、目录 0700；绝不存库、不进日志；展示只用掩码（前 3 位 + `****` + 后 4 位）；无 Key 时 `/chat` 与对话均明确显示“未配置模型，不可用”。
+- 包：`qaw/interfaces/assistant/` 包含工具注册表、OpenAI 兼容客户端、执行循环、凭证与聊天记录存储；客户端单请求超时 60s，`trust_env=False`。JSON Schema 支持可空类型，工具调用前严格校验参数类型，非法 JSON 返回结构化错误供模型修正。
+- 工具共用方案：`tool_registry.TOOL_NAMES` 包含全部 21 个工具，`CORE_TOOL_NAMES` 为核心 17 个；MCP 与助手调用同一个函数对象。权限分布：`read` 12 个、`exec_test` 6 个、`write_repo` 3 个。MCP 的 `server.TOOL_NAMES` 保留核心 17 个的兼容名称，实际注册数为 21。
+- 实例与确认边界：ContextVar 传递当前应用配置，避免工具访问其他实例；模型自传 `confirmed=true` 返回 `CONFIRMATION_REQUIRED`，危险操作转页面人工确认。
+- Key：环境变量 `QAW_MODEL_API_KEY`（回落 `OPENAI_API_KEY`）优先于本地文件；本地模型 Key 与 Apifox Token 统一 Fernet 加密，旧明文首次读取自动迁移。文件权限 0600、目录 0700；备份须保留完整 `instance/keys/`，使 `master.key` 与密文配对恢复；缺少主密钥返回中文恢复错误。配置展示只显掩码，无 Key 时页面显示“未配置模型，不可用”。
 - 聊天记录：`instance/chat/<会话 uuid>.json`，每条消息含 role/content/tool_calls（脱敏后），文件 0600；不建表（schema 冻结）。
-- 结果链接：`find_result_links` 从工具结果中提取 `draft_id` / `run_id`，模板渲染为 `/drafts/<id>`、`/runs/<id>` 跳转按钮。
+- 执行保留原始工具参数；展示、保存聊天记录与返回模型的结果继续脱敏。结果链接分别跳转草案、运行、缺陷和套件详情。
 
 ### Apifox 在线同步
 
 - 服务：`qaw/core/apifox_service.py` 新增 `sync_from_apifox` 与配置存储 `save_apifox_config` / `get_apifox_config`（返回掩码 `前4...后4`，如 `apif...3456`）。`import_openapi_file` 的 Diff/落库体抽为 `_import_document`，文件导入与在线同步共用同一函数。
 - **接口纠正（GET → POST）**：任务初稿写的是 GET，按“以 Apifox 官方 OpenAPI 文档为准”核查后纠正为 **`POST /v1/projects/{projectId}/export-openapi`**，请求头 `Authorization: Bearer <Token>` + `X-Apifox-Api-Version: 2024-03-28`，请求体 `{"scope": {"type": "ALL"}, "oasVersion": "3.0", "exportFormat": "JSON", "options": {"includeApifoxExtensionProperties": true, "addFoldersToTags": false}}`。依据：官方文档 `https://apifox-openapi.apifox.cn/`，基础地址 `https://api.apifox.com`；Apifox MCP Server、apifox-mcp-server、ApidogFetcher 三个独立实现均为同一 POST 路径；GET 无请求体，无法表达 scope/oasVersion/exportFormat。只做只读拉取，不做任何写回 Apifox 的操作。
-- 配置存储：`instance/keys/apifox-{project_id}.json`，`os.open(..., 0o600)` 创建 + `chmod 0600`，目录 0700；Token 不进库、不进日志（日志只记项目 ID/快照 ID/数量）、不进错误详情；Token 为空时复用已保存值。
+- 配置存储：`instance/keys/apifox-{project_id}.json`，Token 加密后原子替换写入，文件 0600、目录 0700；旧明文自动迁移，Token 为空时复用已保存值；页面与 MCP 只返回掩码。
 - 增量保证：逐项用既有 `_contract_modified` + `_latest_snapshot` 按 `(method, path)` 对比上一快照，只新增一个快照行与该快照下的接口行，旧快照/旧接口行全部保留；`removed` 仅出现在 Diff 摘要中，不删除旧行。`version_label` 未传时自动生成 `apifox-YYYYMMDD-HHMMSS`。
 - 代理环境修复（联调发现）：沙箱 `NO_PROXY` 含 httpx 0.29 无法解析的 `[::1]` 写法时，默认 `httpx.Client()` 构造即抛 `InvalidURL`，同步直接 500。`_resolve_http_client` 改为 `trust_env=False`（与助手客户端同款处理），失败一律转为中文 `QawError`；新增测试 `test_http_client_ignores_broken_proxy_env` 锁定该行为。
 - Web：`/endpoints` 页新增“Apifox 在线同步”区块（配置表单只显掩码 + “在线同步”按钮 + Diff 摘要 + 覆盖率缺口列表），路由 `POST /endpoints/apifox-config` 与 `POST /endpoints/apifox-sync`。
@@ -72,8 +74,7 @@
 
 - `qaw/interfaces/web/app.py`：`include_router(suites/defects/knowledge/chat)`；`templates/base.html` 导航加 `/suites`、`/defects`、`/knowledge`、`/chat` 入口。
 - `qaw/interfaces/cli/main.py`：文件末尾 `app.add_typer(suite_app, name="suite")` 与 `app.add_typer(apifox_app, name="apifox")`（必须放末尾：`suite_cli` 从本模块导入 `_db`/`_emit`/`_handle_errors`，顶层导入会循环导入）。
-- `qaw/interfaces/mcp/server.py`：调用 `register_suite_tools(mcp)` 与 `register_apifox_tools(mcp)`；`TOOL_NAMES` 保持 17 个核心工具（见 2.6 说明）。
-- 接线后修复 1 个测试：`tests/test_phase2b_assistant.py::test_registry_matches_mcp_tool_set`（注册表覆盖 17 个核心工具，扩展 4 个工具另行注册）；另去掉 `main.py` 接线处多余的 `# noqa: E402`（`E402` 未启用，ruff RUF100）。
+- `qaw/interfaces/mcp/server.py`：核心与套件 / Apifox 扩展注册均复用助手注册表的函数；测试覆盖全部 21 个工具及相同函数对象。
 
 ## 三、红线逐条验收
 
@@ -82,7 +83,7 @@
 - 套件执行只经 `runner_service.enqueue_*` 入队，不直接写目标仓库、不跑子进程；危险 Recipe 步骤需 `confirmed=True`。
 - 助手写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径（Phase 2A 红线不变）。
 - 缺陷回归重跑只入队，不直接写目标仓库。
-- 证据：套件测试中断言失败步骤后第二步未入队；全量 `pytest` 167 passed；页面验证见第四节。
+- 证据：套件测试中断言失败步骤后第二步未入队，超时取消后无遗留 queued 任务；最终全量 `pytest` 183 passed；页面验证见第四节。
 
 ### 红线 2：模板渲染用 repr()、禁裸拼
 
@@ -95,9 +96,9 @@
 | max_steps=8 硬上限 | `assistant/service.py` `MAX_STEPS = 8`（按工具调用次数计），超限返回中文说明；测试 Fake 客户端一直要求调工具，验证 8 步后停止 |
 | 单请求超时 60s | `assistant/client.py` httpx 超时 60s；测试 MockTransport 抛 `ReadTimeout` → 中文超时错误 |
 | 同工具同参数连错 2 次中断 | 执行循环计数，成功或换参即重置；测试断言中断且含中文原因（含工具名与底层错误信息） |
-| 仅窄口工具，与 MCP 同源 | 注册表 17 个工具与 MCP 同一函数对象；无通用文件读写/bash 工具（`FORBIDDEN_TOOL_NAMES` 断言） |
-| Key 只存 `instance/keys/`（0600）或环境变量 | `key_store.py`；测试断言 Key 文件 0600、目录 0700 |
-| 过 `redact.py` 脱敏，配置 UI 只显掩码 | 所有工具入参/出参、落盘消息经 `redact_dict`；`/chat` Key 配置保存后只显示掩码；无 Key 明确提示不可用 |
+| 仅窄口工具，与 MCP 同源 | 注册表 21 个工具与 MCP 同一函数对象；无通用文件读写/bash 工具（`FORBIDDEN_TOOL_NAMES` 断言） |
+| 本地凭证加密或通过环境变量读取 | 模型 Key 与 Apifox Token Fernet 加密，主密钥与密文 0600、目录 0700；覆盖旧明文迁移及主密钥丢失错误 |
+| 过 `redact.py` 脱敏，配置 UI 只显掩码 | 原始参数用于执行，展示、落盘及返回模型的结果脱敏；无 Key 明确提示不可用 |
 
 ### 红线 4：Apifox 同步按快照版本增量 Diff，禁清空重插
 
@@ -106,7 +107,7 @@
 
 ## 四、测试与页面验证
 
-### 单元 / 集成测试
+### 单元 / 集成测试（原交付基线）
 
 | 测试文件 | 数量 | 说明 |
 | :--- | :--- | :--- |
@@ -116,6 +117,8 @@
 | `tests/test_phase2b_apifox_sync.py` | 20 | Diff 三类、快照保留、401/404/超时/无效 JSON/无配置中文错、配置 0600 + 掩码 + Token 不落库/不进日志、Web/CLI/MCP、坏代理环境 |
 | 既有测试 | 93 | Phase 1（60）+ Phase 2A（33，含合并前修复新增 6 个）回归全过 |
 
+上表为 `81f79b8` 的 167 条基线记录。本次增加超时取消、参数与环境边界、助手实例及确认边界、凭证加密迁移、覆盖缺口与缺陷回归等验证，最终为 **183 passed**；最终命令与结果见第五节及推前评审包。
+
 ### 真实启动页面验证（2026-12-06，`qaw web` 端口 8803，数据目录 `/tmp/qaw-2b-ui/data`，目标项目为 `tests/fixtures/sample_repo` 的 `/tmp` 副本）
 
 - 全部页面 200：`/`、`/suites`、`/defects`、`/knowledge`、`/chat`、`/endpoints`、`/cases`、`/drafts`、`/runs`。
@@ -126,17 +129,20 @@
 - Apifox：无配置时同步 400 中文错“未配置 Apifox，请先在接口页面保存 Apifox 项目 ID 与 Access Token”；保存假配置后页面只显掩码 `apif...3456` 与项目 ID；有假配置同步时曾返回 500（坏代理环境，见第二节修复），修复并重启后返回 400 中文网络错误（沙箱直连被 egress 代理拦截，属环境限制；MockTransport 测试已锁定真实 POST 契约与成功 Diff）。
 - 服务器验证后已停止，端口确认关闭；测试数据只在 `/tmp`。
 
+### 本地真实浏览器复验（2026-12-06）
+
+在独立临时数据目录、sample_repo 副本及 `127.0.0.1:8804` 完成真实浏览器操作：Recipe + pytest 两步套件通过 → 注入订单状态断言失败 → 创建缺陷并确认原 nodeid → 恢复夹具并回归通过 → 编辑知识条目 → 检查助手全部 21 个工具与无模型配置提示。1200px 宽套件表格溢出已修复。6 张截图、实际 run_id、复现步骤见 [复查记录第 8 节](phase2b-review.md#8-真实浏览器验收与复现步骤)。
+
 ### 已知限制（本批不修）
 
 1. **三分类名不副实**：`defect_service._infer_category` 只返回 `env_block` / `bug`，永远产生不了 `flaky` / `spec_gap`，而 `DefectCategory` 模型有 4 个值；`flaky` 判定缺失（未用 `flaky_score` 或重试历史）。建议后续补 flaky 判定规则。
-2. **知识库并非 `.qa/` 文件**：`knowledge_service`（及 MCP docstring）自称“.qa/ 知识库”，实际是 SQLite `knowledge_entries` 表读写，全仓无 `.qa/` 文件读写代码。Web 层按服务实现走了 DB，未另造文件层；是否补 `.qa/` 文件同步待用户定。
+2. **`.qa/` 文件同步待实现**：当前 Web / MCP 共用 SQLite `knowledge_entries`；README、DESIGN 与服务说明已按实际存储收口，2.5 仍为部分完成。
 3. **`_ENV_BLOCK_KEYWORDS` 过宽**：含 `connect` / `connection` 子串，断言/错误文本里提到连接字样即判环境阻塞，易误分类；`timeout` 同理。
 4. **`failure_kind` 是受限 Literal**：自由形式的异常名（如 `ConnectionError`）会被 Pydantic 拒绝。
-5. **`_default_regression_list` 边缘情况**：无 `::` 的 nodeid 回退查询会得到空串比对。
+5. **回归范围基于静态关联**：原失败 nodeid 已始终包含在清单中，关联项主要来自同文件或已索引用例；跨模块业务依赖需要人工补充。
 6. **Apifox 同步依赖直连**：客户端 `trust_env=False` 不走环境代理；在必须走代理才能出网的环境需另配（当前实现无代理配置项）。
-7. **助手工具集不含套件/Apifox 扩展工具**：`/chat` 助手可调 17 个核心工具，`list_suites` / `run_suite` / `sync_apifox` / `get_apifox_config_status` 只注册在 MCP Server 上，未进助手注册表；如需助手也能编排套件/同步 Apifox，需把扩展工具纳入 `tool_registry`。
-8. **套件运行结果不持久化**：依赖 `?run_ids=` 查询串回显，刷新详情页后步骤结果不再展示（schema 冻结，未建表）。
-9. 本次验证为 HTTP 级真实启动验证，非真实浏览器视觉测试（云端浏览器无法访问本机 `127.0.0.1`）；如需视觉检查，请在本地 Mac 从 `feat/phase-2b` 分支跑 `qaw web`。
+7. **外部成功链路待验收**：真实模型和 Apifox 的有效凭据尚未配置；当前证据为 Mock 成功契约、真实页面和配置缺失 / 网络错误路径。
+8. **套件级历史未独立持久化**：步骤 run 已入库；保留 `?run_ids=` 刷新可继续显示，从列表重新打开详情则无上次步骤结果。
 
 ## 五、门禁结果
 
@@ -144,11 +150,11 @@
 $ .venv/bin/ruff check .
 All checks passed!
 
-$ .venv/bin/python -m pytest -q
-167 passed, 1 warning in 27.91s
+$ .venv/bin/pytest
+183 passed, 1 warning
 ```
 
-基线 93 + 新增 74（套件 11、缺陷/知识库 9、助手 34、Apifox 20）。剩余 1 条 Warning 为 Phase 1 已有的 fastapi/testclient Starlette 弃用提示。
+原交付基线为 167 条，本次复查后为 183 条。剩余 1 条 Warning 为 Phase 1 已有的 `fastapi/testclient.py` Starlette 弃用提示，新增 Warning 为 0。提交前再次执行门禁；完整输出见 [推前评审包](../changelog/review_packet_phase2b-review.md)。
 
 ## 六、未动契约
 
diff --git a/pyproject.toml b/pyproject.toml
index fee3f4c..48011ee 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -8,6 +8,7 @@ version = "0.1.0"
 description = "Independent AI-ready QA workbench for API contracts, pytest catalogs, data seeding recipes, and gated code generation."
 requires-python = ">=3.11"
 dependencies = [
+  "cryptography>=44",
   "fastapi>=0.115,<1",
   "uvicorn>=0.30,<1",
   "jinja2>=3.1,<4",
@@ -34,7 +35,7 @@ include = ["qaw*"]
 qaw = [
   "db/*.sql",
   "templates_code/*.j2",
-  "playbooks/*.yaml",
+  "playbooks/*.md",
   "interfaces/web/templates/**/*.html",
   "interfaces/web/static/*",
 ]
diff --git a/qaw/core/apifox_service.py b/qaw/core/apifox_service.py
index 700a489..4e435b0 100644
--- a/qaw/core/apifox_service.py
+++ b/qaw/core/apifox_service.py
@@ -24,7 +24,6 @@ from __future__ import annotations
 import hashlib
 import json
 import logging
-import os
 import re
 import sqlite3
 import uuid
@@ -36,6 +35,7 @@ import httpx
 import yaml
 from pydantic import BaseModel, Field
 
+from qaw.core.credentials import decrypt_secret, encrypt_secret, is_encrypted, write_private
 from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
 from qaw.core.project_service import get_project
 from qaw.core.redact import redact_text
@@ -640,7 +640,7 @@ def save_apifox_config(
     token: str | None = None,
     base_url: str = APIFOX_DEFAULT_BASE_URL,
 ) -> ApifoxConfigOut:
-    """保存 Apifox 项目 ID + 只读 Access Token 到 instance/keys/ 下文件（0600）。
+    """保存 Apifox 项目 ID + 加密的只读 Access Token 到 instance/keys/（0600）。
 
     Token 不写入数据库、不写入日志；返回的视图只含掩码。
     token 为空时复用已保存的 Token（用于只改项目 ID 的场景）；
@@ -661,27 +661,13 @@ def save_apifox_config(
     if not base.startswith(("http://", "https://")):
         raise QawError(VALIDATION_ERROR, "Apifox 服务地址必须是 http(s) URL", {"field": "base_url"})
     keys_path = Path(keys_dir)
-    keys_path.mkdir(parents=True, exist_ok=True)
-    try:
-        os.chmod(keys_path, 0o700)
-    except OSError:
-        pass
     target = _apifox_config_path(keys_path, project_id)
     payload = {
         "project_id_apifox": apifox_project_id,
-        "access_token": resolved_token,
+        "access_token": encrypt_secret(keys_path, resolved_token),
         "base_url": base,
     }
-    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
-    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
-    try:
-        os.write(fd, raw)
-    finally:
-        os.close(fd)
-    try:
-        os.chmod(target, 0o600)
-    except OSError:
-        pass
+    write_private(target, json.dumps(payload, ensure_ascii=False, indent=2))
     logger.info("Apifox 配置已保存: project_id=%s apifox_project_id=%s", project_id, apifox_project_id)
     return ApifoxConfigOut(
         project_id=project_id,
@@ -697,21 +683,11 @@ def get_apifox_config(keys_dir: Path | str, project_id: str) -> ApifoxConfigOut
     target = _apifox_config_path(keys_dir, project_id)
     if not target.is_file():
         return None
-    try:
-        payload = json.loads(target.read_text(encoding="utf-8"))
-    except (OSError, json.JSONDecodeError) as exc:
-        raise QawError(
-            VALIDATION_ERROR,
-            "Apifox 配置文件损坏，请重新保存 Apifox 配置",
-            {"error": redact_text(str(exc))},
-        ) from exc
-    if not isinstance(payload, dict) or not payload.get("project_id_apifox"):
-        raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
-    token = str(payload.get("access_token") or "")
+    apifox_project_id, token, base_url = _load_apifox_credentials(keys_dir, project_id)
     return ApifoxConfigOut(
         project_id=project_id,
-        apifox_project_id=str(payload["project_id_apifox"]),
-        base_url=str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL),
+        apifox_project_id=apifox_project_id,
+        base_url=base_url,
         token_masked=mask_apifox_token(token),
         has_token=bool(token),
     )
@@ -738,12 +714,16 @@ def _load_apifox_credentials(
     if not isinstance(payload, dict):
         raise QawError(VALIDATION_ERROR, "Apifox 配置文件损坏，请重新保存 Apifox 配置")
     apifox_project_id = str(payload.get("project_id_apifox") or "").strip()
-    token = str(payload.get("access_token") or "").strip()
+    stored_token = str(payload.get("access_token") or "").strip()
+    token = decrypt_secret(Path(keys_dir), stored_token)
     if not apifox_project_id or not token:
         raise QawError(
             VALIDATION_ERROR,
             "Apifox 配置不完整，请重新保存 Apifox 项目 ID 与 Access Token",
         )
+    if not is_encrypted(stored_token):
+        payload["access_token"] = encrypt_secret(Path(keys_dir), token)
+        write_private(target, json.dumps(payload, ensure_ascii=False, indent=2))
     return apifox_project_id, token, str(payload.get("base_url") or APIFOX_DEFAULT_BASE_URL)
 
 
@@ -1003,7 +983,7 @@ def get_coverage_gaps(
     project_id: str,
     snapshot_id: str | None = None,
 ) -> list[CoverageGap]:
-    """计算未覆盖或本次变更待补测的接口清单。"""
+    """计算指定快照中尚未关联用例的接口清单。"""
     get_project(conn, project_id)
     if snapshot_id is None:
         snapshot = _latest_snapshot(conn, project_id)
@@ -1024,7 +1004,7 @@ def get_coverage_gaps(
     rows = conn.execute(
         """
         SELECT * FROM endpoints
-        WHERE project_id = ? AND snapshot_id = ? AND change_status IN ('added', 'modified')
+        WHERE project_id = ? AND snapshot_id = ?
         ORDER BY path, method, id
         """,
         (project_id, snapshot_id),
diff --git a/qaw/core/credentials.py b/qaw/core/credentials.py
new file mode 100644
index 0000000..e47ff50
--- /dev/null
+++ b/qaw/core/credentials.py
@@ -0,0 +1,67 @@
+"""实例凭证加密与受限权限写入。"""
+
+from __future__ import annotations
+
+import os
+import tempfile
+from pathlib import Path
+
+from cryptography.fernet import Fernet, InvalidToken
+
+from qaw.core.errors import VALIDATION_ERROR, QawError
+
+_PREFIX = "fernet:"
+
+
+def write_private(path: Path, text: str) -> None:
+    path.parent.mkdir(parents=True, exist_ok=True)
+    os.chmod(path.parent, 0o700)
+    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
+    try:
+        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
+            stream.write(text)
+        os.replace(temporary, path)
+    finally:
+        if os.path.exists(temporary):
+            os.unlink(temporary)
+
+
+def _cipher(keys_dir: Path, *, create: bool) -> Fernet:
+    keys_dir.mkdir(parents=True, exist_ok=True)
+    os.chmod(keys_dir, 0o700)
+    master = keys_dir / "master.key"
+    if create and not master.exists():
+        descriptor, temporary = tempfile.mkstemp(dir=keys_dir)
+        try:
+            with os.fdopen(descriptor, "wb") as stream:
+                stream.write(Fernet.generate_key())
+            try:
+                os.link(temporary, master)
+            except FileExistsError:
+                pass
+        finally:
+            os.unlink(temporary)
+    try:
+        key = master.read_bytes()
+        os.chmod(master, 0o600)
+        return Fernet(key)
+    except (OSError, ValueError) as exc:
+        raise QawError(VALIDATION_ERROR, "实例凭证主密钥缺失或损坏，请恢复 keys/master.key") from exc
+
+
+def encrypt_secret(keys_dir: Path, value: str) -> str:
+    return _PREFIX + _cipher(keys_dir, create=True).encrypt(value.encode("utf-8")).decode("ascii")
+
+
+def decrypt_secret(keys_dir: Path, value: str) -> str:
+    if not value.startswith(_PREFIX):
+        return value
+    cipher = _cipher(keys_dir, create=False)
+    try:
+        return cipher.decrypt(value[len(_PREFIX):].encode("ascii")).decode("utf-8")
+    except (InvalidToken, UnicodeError) as exc:
+        raise QawError(VALIDATION_ERROR, "凭证解密失败，请恢复匹配的主密钥或重新保存配置") from exc
+
+
+def is_encrypted(value: str) -> bool:
+    return value.startswith(_PREFIX)
diff --git a/qaw/core/defect_service.py b/qaw/core/defect_service.py
index d02d1aa..4e48a10 100644
--- a/qaw/core/defect_service.py
+++ b/qaw/core/defect_service.py
@@ -88,7 +88,7 @@ def _default_regression_list(conn: sqlite3.Connection, project_id: str, run_id:
         (project_id, file_path, nodeid),
     ).fetchall()
     if rows:
-        return [row["nodeid"] for row in rows]
+        return [nodeid, *[row["nodeid"] for row in rows]]
     rows = conn.execute(
         """
         SELECT nodeid
@@ -99,7 +99,7 @@ def _default_regression_list(conn: sqlite3.Connection, project_id: str, run_id:
         """,
         (run_id, nodeid, file_path),
     ).fetchall()
-    return [row["nodeid"] for row in rows]
+    return list(dict.fromkeys([nodeid, *[row["nodeid"] for row in rows]]))
 
 
 def _infer_category(case_result: RunCaseResultOut) -> str:
@@ -216,6 +216,12 @@ def create_defect_from_run(
             {"run_id": run_id, "nodeid": nodeid},
         )
     case_result = _parse_case_result(case_row)
+    if case_result.outcome not in {"failed", "error"}:
+        raise QawError(
+            VALIDATION_ERROR,
+            "只有失败或错误的用例结果才能生成缺陷草稿",
+            {"run_id": run_id, "nodeid": nodeid, "outcome": case_result.outcome},
+        )
     project_row = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
     project_name = project_row["name"] if project_row is not None else project_id
     defect_title = title.strip() or f"{project_name} 用例执行失败：{nodeid}"
@@ -253,6 +259,8 @@ def _defect_out_from_row(row: Any) -> DefectOut:
     regression_data = _load_json(row["regression_list"], [])
     if not isinstance(regression_data, list):
         regression_data = []
+    if row["nodeid"]:
+        regression_data = list(dict.fromkeys([row["nodeid"], *regression_data]))
     return DefectOut(
         id=row["id"],
         project_id=row["project_id"],
diff --git a/qaw/core/knowledge_service.py b/qaw/core/knowledge_service.py
index 71eb7ca..be6cf24 100644
--- a/qaw/core/knowledge_service.py
+++ b/qaw/core/knowledge_service.py
@@ -1,4 +1,4 @@
-"""跨会话知识库（.qa/）服务。"""
+"""基于工作台 SQLite 的跨会话知识库服务。"""
 
 from __future__ import annotations
 
diff --git a/qaw/core/suite_service.py b/qaw/core/suite_service.py
index 3187abb..d4bbc1b 100644
--- a/qaw/core/suite_service.py
+++ b/qaw/core/suite_service.py
@@ -21,8 +21,8 @@ Phase 2B 2.4 实现范围：
 Worker（Web 控制台后台 Worker 或 ``qaw worker``）真正执行任务。
 调用方如需在没有后台 Worker 的进程里同步跑完套件，可传 ``drive``
 回调（例如 ``Worker(db_path).run_once``，CLI 就是这么做的），
-服务在每次轮询前调用它推进队列；``drive`` 抛错不中断轮询，
-最终由超时统一报错。
+服务在每次轮询前调用它推进队列；驱动失败或等待超时会取消当前
+任务并停止套件，避免遗留任务在稍后启动的 Worker 中执行。
 """
 
 from __future__ import annotations
@@ -127,7 +127,7 @@ def _normalize_step(raw: Any, index: int) -> dict[str, Any]:
             f"{label}的类型无效: {kind or '（空）'}，合法值: recipe / pytest",
             {"step_index": index, "kind": kind},
         )
-    params = raw.get("params") or {}
+    params = raw.get("params", {})
     if not isinstance(params, dict):
         raise QawError(
             VALIDATION_ERROR,
@@ -163,6 +163,12 @@ def _normalize_step(raw: Any, index: int) -> dict[str, Any]:
             f"{label}缺少 pytest 执行目标 target",
             {"step_index": index},
         )
+    if set(params) - {"markers"} or not isinstance(params.get("markers", ""), str):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{label}的 pytest 参数仅支持字符串 markers",
+            {"step_index": index},
+        )
     return {
         "kind": "pytest",
         "target": target,
@@ -182,9 +188,18 @@ def validate_steps(
     recipe、recipe 参数/环境不合法时均抛 QawError。返回归一化后的步骤。"""
     if not isinstance(steps, list) or not steps:
         raise QawError(VALIDATION_ERROR, "套件至少需要 1 个步骤", {"field": "steps"})
+    project = get_project(conn, project_id)
+    _require_env(project_id, environment, list(project.config.environments))
     normalized = [_normalize_step(raw, index) for index, raw in enumerate(steps)]
+    project_row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
     for step in normalized:
-        if step["kind"] != "recipe":
+        if step["kind"] == "pytest":
+            runner_service.build_pytest_argv(
+                project_row,
+                env=environment,
+                targets=[step["target"]],
+                markers=step["params"].get("markers", ""),
+            )
             continue
         # 校验 recipe 存在、环境白名单与参数 Schema，并用补齐默认值后的
         # 干净参数替换原 params，保证执行时与单跑 recipe 的校验一致。
@@ -286,8 +301,10 @@ def update_suite(
         _require_env(suite.project_id, environment, list(project.config.environments.keys()))
         clean_env = environment
     normalized = suite.steps
-    if steps is not None:
-        normalized = validate_steps(conn, suite.project_id, clean_env, steps)
+    if steps is not None or environment is not None:
+        normalized = validate_steps(
+            conn, suite.project_id, clean_env, suite.steps if steps is None else steps
+        )
     with conn:
         conn.execute(
             """
@@ -335,8 +352,9 @@ def _wait_for_run(
         if drive is not None:
             try:
                 drive()
-            except Exception:  # noqa: BLE001, S110 - 驱动队列失败不直接中断：继续轮询，超时后统一报超时错误，避免一次瞬时失败就误判整步失败。
-                pass
+            except (QawError, OSError, sqlite3.Error, RuntimeError) as exc:
+                runner_service.cancel_run(conn, run_id)
+                return "error", f"Worker 驱动失败: {exc}"
         try:
             detail = runner_service.get_run(conn, run_id)
         except QawError as exc:
@@ -345,10 +363,17 @@ def _wait_for_run(
         if last_status in _TERMINAL_STATUSES:
             return last_status, ""
         if time.monotonic() >= deadline:
+            try:
+                runner_service.cancel_run(conn, run_id)
+            except QawError:
+                detail = runner_service.get_run(conn, run_id)
+                if detail.status in _TERMINAL_STATUSES:
+                    return detail.status, ""
+                raise
             return (
                 "error",
                 (
-                    f"等待执行结果超时（{timeout_seconds:g} 秒），run 仍为 {last_status}；"
+                    f"等待执行结果超时（{timeout_seconds:g} 秒），已取消当前任务并停止套件；"
                     "请确认 Worker 正在运行（qaw worker 或 Web 控制台后台 Worker）"
                 ),
             )
@@ -387,7 +412,8 @@ def run_suite(
 
     失败步骤（入队失败、执行 failed/error/cancelled、等待超时）后，
     若该步 ``stop_on_fail`` 为 True 则立即停止并返回 failed 汇总；
-    为 False 则继续执行后续步骤，但整轮汇总仍为 failed。
+    为 False 则继续执行后续步骤，但整轮汇总仍为 failed；
+    等待超时或 Worker 驱动出错时取消当前任务并始终停止套件。
     危险 Recipe 步骤需调用方传 ``confirmed=True``，否则入队失败。
     本函数只入队与轮询，不直接执行命令、不写目标仓库。
     """
@@ -462,7 +488,7 @@ def run_suite(
         if status != "passed":
             if first_failed_index is None:
                 first_failed_index = index
-            if step["stop_on_fail"]:
+            if step["stop_on_fail"] or error:
                 return _failed_result(
                     suite,
                     results,
diff --git a/qaw/interfaces/assistant/client.py b/qaw/interfaces/assistant/client.py
index f555461..4b14e55 100644
--- a/qaw/interfaces/assistant/client.py
+++ b/qaw/interfaces/assistant/client.py
@@ -15,7 +15,7 @@ from typing import Any
 
 import httpx
 
-from qaw.core.redact import redact_dict, redact_text
+from qaw.core.redact import redact_text
 
 logger = logging.getLogger(__name__)
 
@@ -116,18 +116,21 @@ class OpenAICompatibleClient:
         for call in message.get("tool_calls") or []:
             function = call.get("function") or {}
             raw_args = function.get("arguments") or "{}"
+            argument_error = ""
             try:
                 arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
             except json.JSONDecodeError:
                 arguments = {}
+                argument_error = "工具参数必须为合法 JSON 对象"
             if not isinstance(arguments, dict):
                 arguments = {}
+                argument_error = "工具参数必须为合法 JSON 对象"
             tool_calls.append(
                 {
                     "id": str(call.get("id") or ""),
                     "name": str(function.get("name") or ""),
-                    # 入参先脱敏再向上传递，日志与落盘都不见明文敏感值。
-                    "arguments": redact_dict(arguments),
+                    "arguments": arguments,
+                    "argument_error": argument_error,
                 }
             )
         content = message.get("content")
diff --git a/qaw/interfaces/assistant/key_store.py b/qaw/interfaces/assistant/key_store.py
index 1fc43ba..2a14740 100644
--- a/qaw/interfaces/assistant/key_store.py
+++ b/qaw/interfaces/assistant/key_store.py
@@ -1,4 +1,4 @@
-"""模型 Key 配置：只存 instance/keys/ 下文件（0600）或环境变量。
+"""模型 Key 配置：加密存入 instance/keys/（0600）或使用环境变量。
 
 - 绝不存库、不进日志；读取与展示一律经掩码或 ``qaw.core.redact``。
 - 优先级：环境变量 ``QAW_MODEL_API_KEY``（回落 ``OPENAI_API_KEY``）
@@ -12,6 +12,7 @@ import os
 from pathlib import Path
 
 from qaw.config import WorkbenchConfig
+from qaw.core.credentials import decrypt_secret, encrypt_secret, is_encrypted, write_private
 
 DEFAULT_KEY_NAME = "model"
 ENV_KEY_VARS = ("QAW_MODEL_API_KEY", "OPENAI_API_KEY")
@@ -38,7 +39,7 @@ def load_api_key(
     name: str = DEFAULT_KEY_NAME,
     env: dict[str, str] | None = None,
 ) -> str | None:
-    """读 Key：先环境变量，后 Key 文件；都没有返回 None（不抛异常）。"""
+    """读 Key：先环境变量，后加密文件；旧明文自动迁移，缺少凭证返回 None。"""
     environ = os.environ if env is None else env
     for var in ENV_KEY_VARS:
         value = (environ.get(var) or "").strip()
@@ -49,7 +50,12 @@ def load_api_key(
         value = path.read_text(encoding="utf-8").strip()
     except OSError:
         return None
-    return value or None
+    if not value:
+        return None
+    secret = decrypt_secret(config.keys_dir, value)
+    if not is_encrypted(value):
+        save_api_key(config, secret, name)
+    return secret
 
 
 def key_source(
@@ -85,7 +91,7 @@ def save_api_key(
     api_key: str,
     name: str = DEFAULT_KEY_NAME,
 ) -> Path:
-    """把 Key 写进 instance/keys/ 下文件，权限 0600，目录 0700。
+    """把 Key 加密写进 instance/keys/ 下文件，权限 0600，目录 0700。
 
     调用方不得记录 ``api_key`` 明文；返回值只是路径。
     """
@@ -94,9 +100,5 @@ def save_api_key(
         raise ValueError("模型 Key 不能为空")
     config.ensure_dirs()
     path = key_file_path(config, name)
-    path.write_text(key + "\n", encoding="utf-8")
-    try:
-        os.chmod(path, 0o600)
-    except OSError:
-        pass
+    write_private(path, encrypt_secret(config.keys_dir, key) + "\n")
     return path
diff --git a/qaw/interfaces/assistant/service.py b/qaw/interfaces/assistant/service.py
index 14e8311..444b323 100644
--- a/qaw/interfaces/assistant/service.py
+++ b/qaw/interfaces/assistant/service.py
@@ -10,13 +10,15 @@ from __future__ import annotations
 
 import json
 import logging
+from contextlib import nullcontext
 from dataclasses import dataclass, field
 from typing import Any
 
+from qaw.config import WorkbenchConfig
 from qaw.core.redact import redact_dict
 
 from .client import ChatResponse, ModelClientError
-from .tool_registry import call_tool, to_openai_tools
+from .tool_registry import call_tool, to_openai_tools, use_config
 
 logger = logging.getLogger(__name__)
 
@@ -89,7 +91,7 @@ class ChatResult:
 
 
 def _canonical_arguments(arguments: dict[str, Any]) -> str:
-    return json.dumps(redact_dict(arguments), ensure_ascii=False, sort_keys=True, default=str)
+    return json.dumps(arguments, ensure_ascii=False, sort_keys=True, default=str)
 
 
 def run_chat(
@@ -98,6 +100,7 @@ def run_chat(
     history: list[dict[str, Any]] | None = None,
     max_steps: int = MAX_STEPS,
     system_prompt: str = SYSTEM_PROMPT,
+    config: WorkbenchConfig | None = None,
 ) -> ChatResult:
     """执行一轮带工具调用的对话。
 
@@ -148,6 +151,10 @@ def run_chat(
                 steps_used=len(steps),
             )
 
+        calls = [
+            {**call, "id": call.get("id") or f"call-{len(steps) + index + 1}"}
+            for index, call in enumerate(response.tool_calls)
+        ]
         messages.append(
             {
                 "role": "assistant",
@@ -163,17 +170,33 @@ def run_chat(
                             ),
                         },
                     }
-                    for i, call in enumerate(response.tool_calls)
+                    for i, call in enumerate(calls)
                 ],
             }
         )
         interrupted_reason: str | None = None
-        for call in response.tool_calls:
+        for call in calls:
             if len(steps) >= max_steps:
                 break
             tool_name = str(call.get("name") or "")
             arguments = dict(call.get("arguments") or {})
-            result = call_tool(tool_name, arguments)
+            if call.get("argument_error"):
+                result = {
+                    "ok": False,
+                    "error": {"code": "INVALID_ARGUMENTS", "message": call["argument_error"], "details": {}},
+                }
+            elif tool_name in {"run_recipe", "run_suite"} and arguments.get("confirmed"):
+                result = {
+                    "ok": False,
+                    "error": {
+                        "code": "CONFIRMATION_REQUIRED",
+                        "message": "危险操作请在 Recipe 或套件页面人工确认后执行",
+                        "details": {},
+                    },
+                }
+            else:
+                with use_config(config) if config is not None else nullcontext():
+                    result = call_tool(tool_name, arguments)
             redacted_args = redact_dict(arguments)
             redacted_result = redact_dict(result)
             ok = bool(result.get("ok"))
@@ -287,7 +310,7 @@ def stored_to_model_messages(stored: list[dict[str, Any]]) -> list[dict[str, Any
     return messages
 
 
-_DRAFT_TOOLS = {"submit_draft", "render_and_check_draft", "create_defect_draft"}
+_DRAFT_TOOLS = {"submit_draft", "render_and_check_draft"}
 _RUN_TOOLS = {"run_recipe", "run_pytest_scope", "get_run_result"}
 
 
@@ -301,7 +324,8 @@ def find_result_links(steps: list[StepRecord]) -> list[dict[str, str]]:
         if not item_id or (kind, item_id) in seen:
             return
         seen.add((kind, item_id))
-        url = f"/drafts/{item_id}" if kind == "draft" else f"/runs/{item_id}"
+        prefix = {"draft": "/drafts", "run": "/runs", "defect": "/defects", "suite": "/suites"}[kind]
+        url = f"{prefix}/{item_id}"
         links.append({"kind": kind, "id": item_id, "url": url})
 
     def _walk(value: Any) -> None:
@@ -326,4 +350,8 @@ def find_result_links(steps: list[StepRecord]) -> list[dict[str, str]]:
                 _add("draft", data["id"])
             elif step.tool_name in _RUN_TOOLS:
                 _add("run", data["id"])
+            elif step.tool_name == "create_defect_draft":
+                _add("defect", data["id"])
+        if step.tool_name == "run_suite" and isinstance(data, dict) and data.get("suite_id"):
+            _add("suite", data["suite_id"])
     return links
diff --git a/qaw/interfaces/assistant/tool_registry.py b/qaw/interfaces/assistant/tool_registry.py
index a5abefd..4157591 100644
--- a/qaw/interfaces/assistant/tool_registry.py
+++ b/qaw/interfaces/assistant/tool_registry.py
@@ -1,6 +1,6 @@
 """窄口工具注册表：MCP 与 Web 内嵌 AI 助手共用的唯一工具定义来源。
 
-单一事实来源：17 个工具函数的实现（签名、中文 docstring、底层调用）
+单一事实来源：21 个工具函数的实现（签名、中文 docstring、底层调用）
 只定义在这里。``qaw/interfaces/mcp/server.py`` 只做薄注册（把这里的函数
 挂到 FastMCP 上），助手经 ``call_tool`` / ``to_openai_tools`` 调用同一套
 函数、同一份 JSON Schema 定义，不存在第二份复制粘贴的定义。
@@ -22,10 +22,12 @@ import sqlite3
 import typing
 from collections.abc import Callable, Iterator
 from contextlib import contextmanager
+from contextvars import ContextVar
 from dataclasses import dataclass, field
+from types import UnionType
 from typing import Any, get_args, get_origin
 
-from pydantic import BaseModel
+from pydantic import BaseModel, TypeAdapter, ValidationError
 
 from qaw.config import WorkbenchConfig
 from qaw.core import (
@@ -38,9 +40,25 @@ from qaw.core import (
     project_service,
     recipe_service,
     runner_service,
+    suite_service,
 )
 from qaw.db import connect, init_db
 
+_CONFIG: ContextVar[WorkbenchConfig | None] = ContextVar("qaw_tool_config", default=None)
+
+
+def current_config() -> WorkbenchConfig:
+    return _CONFIG.get() or WorkbenchConfig.from_env()
+
+
+@contextmanager
+def use_config(config: WorkbenchConfig) -> Iterator[None]:
+    token = _CONFIG.set(config)
+    try:
+        yield
+    finally:
+        _CONFIG.reset(token)
+
 # ---------------------------------------------------------------------------
 # 工具实现：与原 MCP server.py 完全一致的行为（信封、错误结构不变）
 # ---------------------------------------------------------------------------
@@ -48,7 +66,7 @@ from qaw.db import connect, init_db
 
 @contextmanager
 def _db() -> Iterator[sqlite3.Connection]:
-    cfg = WorkbenchConfig.from_env()
+    cfg = current_config()
     cfg.ensure_dirs()
     conn = connect(cfg.db_path)
     try:
@@ -162,7 +180,7 @@ def get_endpoint_schema(project_id: str, endpoint_id: str) -> dict[str, Any]:
 
 
 def get_api_coverage_gaps(project_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
-    """返回未覆盖或已变更待补测的接口列表。"""
+    """返回指定快照中尚未关联用例的接口列表。"""
     return _execute(
         lambda conn: apifox_service.get_coverage_gaps(conn, project_id, snapshot_id)
     )
@@ -284,7 +302,7 @@ def create_defect_draft(
 
 
 def query_knowledge(project_id: str, q: str = "", topic: str = "") -> dict[str, Any]:
-    """查询 .qa/ 跨会话知识库条目。"""
+    """查询工作台 SQLite 跨会话知识库条目。"""
     return _execute(
         lambda conn: knowledge_service.query_knowledge(conn, project_id, q=q, topic=topic)
     )
@@ -312,11 +330,61 @@ def save_knowledge(
     )
 
 
+def list_suites(project_id: str) -> dict[str, Any]:
+    """列出指定项目下的无代码编排套件。"""
+    return _execute(lambda conn: suite_service.list_suites(conn, project_id))
+
+
+def run_suite(
+    suite_id: str,
+    operator: str = "mcp",
+    timeout_seconds: float = 120.0,
+    confirmed: bool = False,
+) -> dict[str, Any]:
+    """按序入队执行套件，等待各步结果；需要已启动的 Worker。"""
+    return _execute(
+        lambda conn: suite_service.run_suite(
+            conn, suite_id, operator=operator, timeout_seconds=timeout_seconds, confirmed=confirmed
+        )
+    )
+
+
+def sync_apifox(
+    project_id: str,
+    apifox_project_id: str = "",
+    token: str = "",
+    base_url: str = "",
+    timeout: float = 30,
+    version_label: str = "",
+) -> dict[str, Any]:
+    """从 Apifox 只读拉取 OpenAPI，返回快照 Diff 和覆盖缺口。"""
+    return _execute(
+        lambda conn: apifox_service.sync_from_apifox(
+            conn,
+            project_id,
+            project_id_apifox=apifox_project_id or None,
+            token=token or None,
+            base_url=base_url or None,
+            timeout=timeout,
+            keys_dir=current_config().keys_dir,
+            version_label=version_label or None,
+        )
+    )
+
+
+def get_apifox_config_status(project_id: str) -> dict[str, Any]:
+    """读取 Apifox 配置状态，仅返回 Token 掩码。"""
+    return _execute(
+        lambda conn: apifox_service.get_apifox_config(current_config().keys_dir, project_id)
+        or {"configured": False, "project_id": project_id}
+    )
+
+
 # ---------------------------------------------------------------------------
 # 注册表：工具名 / 中文描述 / JSON Schema / 权限级别
 # ---------------------------------------------------------------------------
 
-TOOL_NAMES = (
+CORE_TOOL_NAMES = (
     "list_projects",
     "sync_project_index",
     "search_cases",
@@ -335,6 +403,12 @@ TOOL_NAMES = (
     "query_knowledge",
     "save_knowledge",
 )
+TOOL_NAMES = CORE_TOOL_NAMES + (
+    "list_suites",
+    "run_suite",
+    "sync_apifox",
+    "get_apifox_config_status",
+)
 
 PERMISSIONS: dict[str, str] = {
     "list_projects": "read",
@@ -354,6 +428,10 @@ PERMISSIONS: dict[str, str] = {
     "create_defect_draft": "write_repo",
     "query_knowledge": "read",
     "save_knowledge": "write_repo",
+    "list_suites": "read",
+    "run_suite": "exec_test",
+    "sync_apifox": "exec_test",
+    "get_apifox_config_status": "read",
 }
 
 PERMISSION_LEVELS = ("read", "exec_test", "write_repo")
@@ -385,11 +463,10 @@ def _annotation_to_schema(annotation: Any) -> dict[str, Any]:
     if annotation is inspect.Parameter.empty or annotation is Any:
         return {}
     origin = get_origin(annotation)
-    if origin is typing.Union:
-        args = [a for a in get_args(annotation) if a is not type(None)]
-        if len(args) == 1:
-            return _annotation_to_schema(args[0])
-        return {"anyOf": [_annotation_to_schema(a) for a in args]}
+    if origin in (typing.Union, UnionType):
+        return {"anyOf": [_annotation_to_schema(item) for item in get_args(annotation)]}
+    if annotation is type(None):
+        return {"type": "null"}
     if annotation is str:
         return {"type": "string"}
     if annotation is int:
@@ -511,6 +588,23 @@ def call_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, A
                 "details": {"tool": name, "unknown_arguments": unknown},
             },
         }
+    try:
+        hints = typing.get_type_hints(definition.func)
+        signature = inspect.signature(definition.func)
+        for parameter in signature.parameters.values():
+            if parameter.name in args:
+                TypeAdapter(hints[parameter.name]).validate_python(args[parameter.name], strict=True)
+            elif parameter.default is inspect.Parameter.empty:
+                raise TypeError(f"缺少必填参数 {parameter.name}")
+    except (ValidationError, TypeError) as exc:
+        if isinstance(exc, ValidationError):
+            details = [{"field": item["loc"], "message": item["msg"]} for item in exc.errors()]
+        else:
+            details = [{"message": str(exc)}]
+        return {
+            "ok": False,
+            "error": {"code": "INVALID_ARGUMENTS", "message": f"工具 {name} 参数校验失败", "details": details},
+        }
     try:
         return definition.func(**args)
     except TypeError as exc:
diff --git a/qaw/interfaces/cli/suite_cli.py b/qaw/interfaces/cli/suite_cli.py
index 887182e..9dad906 100644
--- a/qaw/interfaces/cli/suite_cli.py
+++ b/qaw/interfaces/cli/suite_cli.py
@@ -74,7 +74,7 @@ def suite_create(
     operator: Annotated[str, typer.Option("--operator", help="创建人")] = "local",
     json_output: JsonFlag = False,
 ) -> None:
-    """创建套件（步骤经服务校验：recipe 须存在、target 非空）。"""
+    """创建套件（校验步骤目标、参数、环境及适配器限制）。"""
     payload = _load_steps_json(steps, steps_file)
     with _db() as (_, conn):
         suite = suite_service.create_suite(
diff --git a/qaw/interfaces/mcp/apifox_tools.py b/qaw/interfaces/mcp/apifox_tools.py
index 98ecec5..8aefadd 100644
--- a/qaw/interfaces/mcp/apifox_tools.py
+++ b/qaw/interfaces/mcp/apifox_tools.py
@@ -1,111 +1,13 @@
-"""Apifox 在线同步 MCP 工具（Phase 2B）。
+"""注册与 Web 助手共用的 Apifox 工具。"""
 
-由总协调人在 qaw/interfaces/mcp/server.py 中以
-``register_apifox_tools(mcp)`` 接线后生效，本模块不直接修改
-server.py。模块级函数与 server.py 的工具同款信封
-（{"ok": True, "data": ...} / {"ok": False, "error": ...}），
-直接调用与经 MCP 注册调用行为一致；本文件自带 _db/_execute，
-避免 import server.py 形成循环依赖。
-"""
-
-from __future__ import annotations
-
-import sqlite3
-from collections.abc import Callable, Iterator
-from contextlib import contextmanager
 from typing import Any
 
-from pydantic import BaseModel
-
-from qaw.config import WorkbenchConfig
-from qaw.core import QawError
-from qaw.core.apifox_service import (
-    APIFOX_DEFAULT_BASE_URL,
-    get_apifox_config,
-    sync_from_apifox,
-)
-from qaw.db import connect, init_db
+from qaw.interfaces.assistant.tool_registry import get_apifox_config_status, sync_apifox
 
 APIFOX_TOOL_NAMES = ("sync_apifox", "get_apifox_config_status")
 
 
-@contextmanager
-def _db() -> Iterator[tuple[WorkbenchConfig, sqlite3.Connection]]:
-    cfg = WorkbenchConfig.from_env()
-    cfg.ensure_dirs()
-    conn = connect(cfg.db_path)
-    try:
-        init_db(conn)
-        yield cfg, conn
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
-def _execute(action: Callable[[WorkbenchConfig, sqlite3.Connection], Any]) -> dict[str, Any]:
-    try:
-        with _db() as (cfg, conn):
-            data = action(cfg, conn)
-        return {"ok": True, "data": _jsonable(data)}
-    except QawError as exc:
-        return {"ok": False, "error": exc.to_dict()}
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
-def sync_apifox(
-    project_id: str,
-    apifox_project_id: str = "",
-    token: str = "",
-    base_url: str = APIFOX_DEFAULT_BASE_URL,
-    timeout: float = 30,
-    version_label: str = "",
-) -> dict[str, Any]:
-    """从 Apifox 在线拉取 OpenAPI 并增量同步，返回快照 Diff 与覆盖率缺口。
-
-    apifox_project_id/token 为空时使用 instance/keys/ 下已保存的配置；
-    只读拉取，不写回 Apifox；返回结果不含 Token。
-    """
-    return _execute(
-        lambda cfg, conn: sync_from_apifox(
-            conn,
-            project_id,
-            project_id_apifox=apifox_project_id or None,
-            token=token or None,
-            base_url=base_url,
-            timeout=timeout,
-            keys_dir=cfg.keys_dir,
-            version_label=version_label or None,
-        )
-    )
-
-
-def get_apifox_config_status(project_id: str) -> dict[str, Any]:
-    """查看 Apifox 配置状态（只返回 Token 掩码，永不返回明文）。"""
-    return _execute(
-        lambda cfg, _conn: get_apifox_config(cfg.keys_dir, project_id)
-        or {"configured": False, "project_id": project_id}
-    )
-
-
 def register_apifox_tools(mcp: Any) -> Any:
-    """把 Apifox 同步工具注册到给定的 FastMCP 实例上，供 server.py 接线调用。"""
     mcp.tool()(sync_apifox)
     mcp.tool()(get_apifox_config_status)
     return mcp
diff --git a/qaw/interfaces/mcp/server.py b/qaw/interfaces/mcp/server.py
index 090ed28..2956887 100644
--- a/qaw/interfaces/mcp/server.py
+++ b/qaw/interfaces/mcp/server.py
@@ -1,6 +1,6 @@
 """QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。
 
-薄注册层：17 个工具函数的实现与定义全部在
+薄注册层：21 个工具函数的实现与定义全部在
 ``qaw/interfaces/assistant/tool_registry.py``（与 Web 内嵌 AI 助手共用
 同一套工具函数、同一份定义），这里只把它们挂到 FastMCP 上，不复制
 任何工具行为。
@@ -11,7 +11,7 @@ from __future__ import annotations
 from mcp.server.fastmcp import FastMCP
 
 from qaw.interfaces.assistant.tool_registry import (
-    TOOL_NAMES,
+    CORE_TOOL_NAMES as TOOL_NAMES,
 )
 from qaw.interfaces.assistant.tool_registry import (
     create_defect_draft as _create_defect_draft,
@@ -19,6 +19,7 @@ from qaw.interfaces.assistant.tool_registry import (
 from qaw.interfaces.assistant.tool_registry import (
     get_api_coverage_gaps as _get_api_coverage_gaps,
 )
+from qaw.interfaces.assistant.tool_registry import get_apifox_config_status as _get_apifox_config_status
 from qaw.interfaces.assistant.tool_registry import (
     get_case_detail as _get_case_detail,
 )
@@ -29,14 +30,17 @@ from qaw.interfaces.assistant.tool_registry import get_run_result as _get_run_re
 from qaw.interfaces.assistant.tool_registry import list_capabilities as _list_capabilities
 from qaw.interfaces.assistant.tool_registry import list_projects as _list_projects
 from qaw.interfaces.assistant.tool_registry import list_recipes as _list_recipes
+from qaw.interfaces.assistant.tool_registry import list_suites as _list_suites
 from qaw.interfaces.assistant.tool_registry import query_knowledge as _query_knowledge
 from qaw.interfaces.assistant.tool_registry import render_and_check_draft as _render_and_check_draft
 from qaw.interfaces.assistant.tool_registry import run_pytest_scope as _run_pytest_scope
 from qaw.interfaces.assistant.tool_registry import run_recipe as _run_recipe
+from qaw.interfaces.assistant.tool_registry import run_suite as _run_suite
 from qaw.interfaces.assistant.tool_registry import save_knowledge as _save_knowledge
 from qaw.interfaces.assistant.tool_registry import search_cases as _search_cases
 from qaw.interfaces.assistant.tool_registry import search_endpoints as _search_endpoints
 from qaw.interfaces.assistant.tool_registry import submit_draft as _submit_draft
+from qaw.interfaces.assistant.tool_registry import sync_apifox as _sync_apifox
 from qaw.interfaces.assistant.tool_registry import sync_project_index as _sync_project_index
 
 __all__ = [
@@ -90,16 +94,22 @@ create_defect_draft = mcp.tool()(_create_defect_draft)
 query_knowledge = mcp.tool()(_query_knowledge)
 save_knowledge = mcp.tool()(_save_knowledge)
 
-# Phase 2B 扩展工具：TOOL_NAMES 仍为助手共用的 17 个核心工具（与
-# tool_registry.REGISTRY 保持一致）；套件 2 个与 Apifox 2 个工具另行
-# 注册，工具名分别见 SUITE_TOOL_NAMES 与 APIFOX_TOOL_NAMES。
-from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES, register_apifox_tools
-from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
+from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES
+from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES
 
-register_suite_tools(mcp)
-register_apifox_tools(mcp)
+list_suites = mcp.tool()(_list_suites)
+run_suite = mcp.tool()(_run_suite)
+sync_apifox = mcp.tool()(_sync_apifox)
+get_apifox_config_status = mcp.tool()(_get_apifox_config_status)
 
-__all__ += ["APIFOX_TOOL_NAMES", "SUITE_TOOL_NAMES"]
+__all__ += [
+    "APIFOX_TOOL_NAMES",
+    "SUITE_TOOL_NAMES",
+    "get_apifox_config_status",
+    "list_suites",
+    "run_suite",
+    "sync_apifox",
+]
 
 
 def main() -> None:
diff --git a/qaw/interfaces/mcp/suite_tools.py b/qaw/interfaces/mcp/suite_tools.py
index 3f16625..f19b8dc 100644
--- a/qaw/interfaces/mcp/suite_tools.py
+++ b/qaw/interfaces/mcp/suite_tools.py
@@ -1,99 +1,12 @@
-"""套件 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
-``register_suite_tools(mcp)`` 接线，本模块不改 server.py。
+"""注册与 Web 助手共用的套件工具。"""
 
-工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
-``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
-未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
-"""
-
-from __future__ import annotations
-
-import sqlite3
-from collections.abc import Callable, Iterator
-from contextlib import contextmanager
 from typing import Any
 
-from pydantic import BaseModel
-
-from qaw.config import WorkbenchConfig
-from qaw.core import QawError, suite_service
-from qaw.db import connect, init_db
+from qaw.interfaces.assistant.tool_registry import list_suites, run_suite
 
 SUITE_TOOL_NAMES = ("list_suites", "run_suite")
 
 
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
 def register_suite_tools(mcp: Any) -> None:
-    """在给定的 FastMCP 实例上注册套件工具（list_suites、run_suite）。"""
-
-    @mcp.tool()
-    def list_suites(project_id: str) -> dict[str, Any]:
-        """列出指定项目下的无代码编排套件。"""
-        return _execute(lambda conn: suite_service.list_suites(conn, project_id))
-
-    @mcp.tool()
-    def run_suite(
-        suite_id: str,
-        operator: str = "mcp",
-        timeout_seconds: float = 120.0,
-        confirmed: bool = False,
-    ) -> dict[str, Any]:
-        """按序执行套件：每步经执行队列入队，等上一步到终态再入队下一步；
-        失败步骤后停止并返回 failed 汇总。需外部 Worker 正在运行。"""
-        return _execute(
-            lambda conn: suite_service.run_suite(
-                conn,
-                suite_id,
-                operator=operator,
-                timeout_seconds=timeout_seconds,
-                confirmed=confirmed,
-            )
-        )
+    mcp.tool()(list_suites)
+    mcp.tool()(run_suite)
diff --git a/qaw/interfaces/web/routes/chat.py b/qaw/interfaces/web/routes/chat.py
index da30bd5..a345a8a 100644
--- a/qaw/interfaces/web/routes/chat.py
+++ b/qaw/interfaces/web/routes/chat.py
@@ -9,8 +9,10 @@ from __future__ import annotations
 
 from fastapi import APIRouter, Request
 from fastapi.responses import HTMLResponse, RedirectResponse
+from starlette.concurrency import run_in_threadpool
 
 from qaw.config import WorkbenchConfig
+from qaw.core import VALIDATION_ERROR, QawError
 from qaw.interfaces.assistant import (
     OpenAICompatibleClient,
     default_base_url,
@@ -23,6 +25,7 @@ from qaw.interfaces.assistant import (
     run_chat,
     save_api_key,
     stored_to_model_messages,
+    validate_session_id,
 )
 from qaw.interfaces.assistant.service import NO_API_KEY_MESSAGE
 from qaw.interfaces.assistant.store import append_message
@@ -76,6 +79,10 @@ async def send_message(request: Request) -> RedirectResponse:
     form = await request.form()
     message = str(form.get("message") or "").strip()
     session_id = str(form.get("session_id") or "").strip() or new_session_id()
+    try:
+        validate_session_id(session_id)
+    except ValueError as exc:
+        raise QawError(VALIDATION_ERROR, "无效的会话 ID，请从助手页面新建会话") from exc
     base_url = str(form.get("base_url") or "").strip() or default_base_url()
     model = str(form.get("model") or "").strip() or default_model()
     if not message:
@@ -96,7 +103,7 @@ async def send_message(request: Request) -> RedirectResponse:
         history = history[:-1]
     client = build_client(api_key, base_url=base_url, model=model)
     try:
-        result = run_chat(client, message, history=history)
+        result = await run_in_threadpool(run_chat, client, message, history=history, config=cfg)
     finally:
         close = getattr(client, "close", None)
         if callable(close):
diff --git a/qaw/interfaces/web/routes/suites.py b/qaw/interfaces/web/routes/suites.py
index 51c23b6..ba0b890 100644
--- a/qaw/interfaces/web/routes/suites.py
+++ b/qaw/interfaces/web/routes/suites.py
@@ -13,8 +13,9 @@ import sqlite3
 
 from fastapi import APIRouter, Request
 from fastapi.responses import HTMLResponse, RedirectResponse
+from starlette.concurrency import run_in_threadpool
 
-from qaw.core import VALIDATION_ERROR, QawError, runner_service, suite_service
+from qaw.core import VALIDATION_ERROR, QawError, project_service, runner_service, suite_service
 from qaw.interfaces.web.common import (
     DbConn,
     current_operator,
@@ -108,8 +109,8 @@ def suite_detail_page(
     run_ids: str = "",
 ) -> HTMLResponse:
     suite = suite_service.get_suite(conn, suite_id)
-    project = resolve_project(conn, request)
-    envs = list(project.config.environments.keys()) if project else []
+    project = project_service.get_project(conn, suite.project_id)
+    envs = list(project.config.environments.keys())
     run_results = []
     for run_id in [part.strip() for part in run_ids.split(",") if part.strip()]:
         try:
@@ -156,7 +157,8 @@ async def run_suite_route(
     confirmed = str(form.get("confirmed", "")).lower() in {"1", "true", "on"}
     # 同步按序执行：每步等上一步到终态再入队下一步，由 Web 后台 Worker
     # 执行任务；执行完重定向到详情页并带回各步 run_id 展示结果。
-    result = suite_service.run_suite(
+    result = await run_in_threadpool(
+        suite_service.run_suite,
         conn,
         suite_id,
         operator=current_operator(request),
diff --git a/qaw/interfaces/web/templates/chat.html b/qaw/interfaces/web/templates/chat.html
index ea37e49..4b69b29 100644
--- a/qaw/interfaces/web/templates/chat.html
+++ b/qaw/interfaces/web/templates/chat.html
@@ -19,7 +19,7 @@
   </div>
 {% endif %}
 {% if key_saved %}
-  <div class="alert alert-ok">模型 Key 已保存到 instance/keys/ 下文件（0600 权限），页面只显示掩码。</div>
+  <div class="alert alert-ok">模型 Key 已加密保存到 instance/keys/ 下文件（0600 权限），页面只显示掩码。</div>
 {% endif %}
 
 <section class="panel">
@@ -28,7 +28,7 @@
     <div class="field">
       <label>模型 Key <span class="required-mark">*</span></label>
       <input type="password" name="api_key" autocomplete="off" placeholder="粘贴模型 Key（保存后只显示掩码）">
-      <p class="hint">只写入 instance/keys/model.key（0600），不存库、不进日志；当前：<code>{{ key_status.masked or '未配置' }}</code></p>
+      <p class="hint">加密保存在 instance/keys/model.key（0600）；当前：<code>{{ key_status.masked or '未配置' }}</code></p>
     </div>
     <div class="field field-action">
       <button type="submit" class="btn btn-primary">保存 Key</button>
@@ -54,7 +54,7 @@
         {% if msg.links %}
           <p>
             {% for link in msg.links %}
-              <a class="btn btn-ghost" href="{{ link.url }}">{% if link.kind == 'draft' %}查看草案 {{ link.id }}{% else %}查看执行 {{ link.id }}{% endif %}</a>
+              <a class="btn btn-ghost" href="{{ link.url }}">{% if link.kind == 'draft' %}查看草案{% elif link.kind == 'defect' %}查看缺陷{% elif link.kind == 'suite' %}查看套件{% else %}查看执行{% endif %} {{ link.id }}</a>
             {% endfor %}
           </p>
         {% endif %}
diff --git a/qaw/interfaces/web/templates/endpoints.html b/qaw/interfaces/web/templates/endpoints.html
index e6e43ef..9178350 100644
--- a/qaw/interfaces/web/templates/endpoints.html
+++ b/qaw/interfaces/web/templates/endpoints.html
@@ -24,7 +24,7 @@
 
 {% if config_saved %}
 <div class="alert alert-ok">
-  Apifox 配置已保存。Token 只存于 instance/keys/（文件权限 0600），不写入数据库，页面只显示掩码。
+  Apifox 配置已保存。Token 加密存于 instance/keys/（文件权限 0600），页面只显示掩码。
 </div>
 {% endif %}
 
@@ -84,7 +84,7 @@
     </div>
   </form>
   {% if coverage_gaps %}
-  <div class="panel-head"><h2>覆盖率缺口（本次变更中尚未被用例覆盖）</h2></div>
+  <div class="panel-head"><h2>覆盖率缺口（当前快照中尚未关联用例）</h2></div>
   <ul>
     {% for gap in coverage_gaps %}
     <li><code>{{ gap.method }} {{ gap.path }}</code> · {{ gap.change_status }} · {{ gap.summary or '' }}</li>
diff --git a/qaw/interfaces/web/templates/suite_detail.html b/qaw/interfaces/web/templates/suite_detail.html
index fb0c0f7..7a5ba49 100644
--- a/qaw/interfaces/web/templates/suite_detail.html
+++ b/qaw/interfaces/web/templates/suite_detail.html
@@ -22,7 +22,7 @@
       <tr>
         <td>{{ loop.index }}</td>
         <td>{{ run.run_type }}</td>
-        <td><a href="/runs/{{ run.id }}"><code>{{ run.id }}</code></a><div class="muted">{{ run.target_ref }}</div></td>
+        <td class="preview"><a href="/runs/{{ run.id }}"><code>{{ run.id }}</code></a><div class="muted">{{ run.target_ref }}</div></td>
         <td>{{ run_status(run.status) }}</td>
         <td>{{ run.summary.passed }} / {{ run.summary.failed }} / {{ run.summary.skipped }}</td>
       </tr>
@@ -53,9 +53,9 @@
         <tr>
           <td>{{ loop.index }}</td>
           <td>{% if step.kind == 'recipe' %}Recipe{% else %}pytest{% endif %}</td>
-          <td><code>{{ step.recipe_id or step.target or step.ref or '-' }}</code></td>
+          <td class="preview"><code>{{ step.recipe_id or step.target or step.ref or '-' }}</code></td>
           <td>{{ step.name or '-' }}</td>
-          <td><code>{{ step.params | pretty_json if step.params else '-' }}</code></td>
+          <td class="preview"><code>{{ step.params | pretty_json if step.params else '-' }}</code></td>
           <td>{% if step.stop_on_fail is false %}继续{% else %}停止{% endif %}</td>
         </tr>
       {% endfor %}
diff --git a/qaw/playbooks/triage_failure.md b/qaw/playbooks/triage_failure.md
index 5761a95..6c3c10e 100644
--- a/qaw/playbooks/triage_failure.md
+++ b/qaw/playbooks/triage_failure.md
@@ -24,7 +24,7 @@
 | category | string | 归因分类：`env_block`（环境阻塞）／`flaky`（不稳定用例）／`bug`（真实缺陷）／`spec_gap`（需求缺口） |
 | evidence_md | string | 证据 Markdown：执行摘要、失败断言、脱敏后的 HTTP 轨迹、错误摘要 |
 | root_cause | string | 根因分析（未确认时为空字符串，由人工补写） |
-| regression_list | string[] | 回归清单：同文件其他用例 nodeid，用于一键重跑 |
+| regression_list | string[] | 回归清单：原失败用例与同文件关联用例 nodeid，原失败用例排首位，用于一键重跑 |
 | suggested_action | string | 建议动作：`retry_env`（修环境后重跑）／`create_defect`（生成 Bug 草稿）／`mark_flaky`（记不稳定判定入知识库）／`confirm_spec`（找产品确认需求） |
 | defect_id | string \| null | 已生成 Bug 草稿时的缺陷 ID，否则为空 |
 
diff --git a/tests/test_lane_a_apifox.py b/tests/test_lane_a_apifox.py
index a037429..6221088 100644
--- a/tests/test_lane_a_apifox.py
+++ b/tests/test_lane_a_apifox.py
@@ -291,6 +291,8 @@ definitions:
             ),
         )
         assert get_coverage_gaps(conn, project_id) == []
+        import_openapi_file(conn, project_id, str(path), "swagger-v2")
+        assert get_coverage_gaps(conn, project_id) == []
 
         conn.execute("UPDATE case_items SET linked_endpoints = '[]'")
         gaps = get_coverage_gaps(conn, project_id)
diff --git a/tests/test_lane_b_defect_knowledge.py b/tests/test_lane_b_defect_knowledge.py
index ca23aa2..921923b 100644
--- a/tests/test_lane_b_defect_knowledge.py
+++ b/tests/test_lane_b_defect_knowledge.py
@@ -234,7 +234,7 @@ def test_create_defect_and_export_report_with_redacted_evidence(tmp_path: Path)
         assert defect.run_id == run_id
         assert defect.nodeid == failed.nodeid
         assert "用例执行失败" in defect.title
-        assert defect.regression_list == [other.nodeid]
+        assert defect.regression_list == [failed.nodeid, other.nodeid]
         assert "## 执行摘要" in defect.evidence_md
         assert "## 失败断言" in defect.evidence_md
         assert "## HTTP 轨迹（已脱敏）" in defect.evidence_md
@@ -284,7 +284,7 @@ def test_create_defect_uses_bug_category_for_assertion_failure(tmp_path: Path) -
             nodeid=failed.nodeid,
         )
         assert defect.category == "bug"
-        assert defect.regression_list == []
+        assert defect.regression_list == [failed.nodeid]
         assert defect.evidence_md
     finally:
         conn.close()
diff --git a/tests/test_phase2b_apifox_sync.py b/tests/test_phase2b_apifox_sync.py
index ba290eb..b5d9fff 100644
--- a/tests/test_phase2b_apifox_sync.py
+++ b/tests/test_phase2b_apifox_sync.py
@@ -125,7 +125,7 @@ def test_sync_posts_export_openapi_and_first_sync_all_added(tmp_path: Path) -> N
         conn.close()
 
 
-def test_sync_second_time_no_changes_and_no_gaps(tmp_path: Path) -> None:
+def test_sync_second_time_keeps_uncovered_endpoints(tmp_path: Path) -> None:
     conn, project_id = _connection(tmp_path)
     try:
         _sync(conn, project_id, _transport(_export_document()), version_label="v1")
@@ -133,7 +133,8 @@ def test_sync_second_time_no_changes_and_no_gaps(tmp_path: Path) -> None:
         assert second.added == []
         assert second.modified == []
         assert second.removed == []
-        assert second.coverage_gaps == []
+        assert len(second.coverage_gaps) == 3
+        assert {gap.change_status for gap in second.coverage_gaps} == {"unchanged"}
         assert second.endpoint_count == 3
     finally:
         conn.close()
@@ -157,7 +158,7 @@ def test_sync_modified_when_field_type_or_enum_changes(tmp_path: Path) -> None:
             "POST /api/v1/wallet/recharge",
         }
         assert result.removed == []
-        assert len(result.coverage_gaps) == 2
+        assert len(result.coverage_gaps) == 3
     finally:
         conn.close()
 
@@ -172,7 +173,10 @@ def test_sync_removed_when_endpoint_disappears(tmp_path: Path) -> None:
         assert result.added == []
         assert result.modified == []
         assert result.removed == ["POST /api/v1/wallet/recharge"]
-        assert result.coverage_gaps == []
+        assert {gap.path for gap in result.coverage_gaps} == {
+            "/api/v1/orders",
+            "/api/v1/orders/{orderId}",
+        }
     finally:
         conn.close()
 
@@ -310,6 +314,7 @@ def test_config_save_get_masked_0600_and_token_not_in_db(tmp_path: Path, caplog)
         )
     target = keys_dir / "apifox-sample-shop.json"
     assert target.is_file()
+    assert FAKE_TOKEN not in target.read_text(encoding="utf-8")
     assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
     assert saved.token_masked == "apif...3456"
     assert saved.has_token is True
@@ -354,6 +359,19 @@ def test_config_save_with_empty_token_reuses_saved_token(tmp_path: Path) -> None
     assert saved.token_masked == "apif...3456"
 
 
+def test_legacy_apifox_token_is_migrated(tmp_path: Path) -> None:
+    keys_dir = tmp_path / "keys"
+    keys_dir.mkdir()
+    path = keys_dir / "apifox-sample-shop.json"
+    path.write_text(json.dumps({
+        "project_id_apifox": "123",
+        "access_token": FAKE_TOKEN,
+        "base_url": "https://api.apifox.com",
+    }), encoding="utf-8")
+    assert get_apifox_config(keys_dir, "sample-shop").token_masked == "apif...3456"
+    assert FAKE_TOKEN not in path.read_text(encoding="utf-8")
+
+
 def test_sync_uses_saved_config_when_no_token_passed(tmp_path: Path) -> None:
     conn, project_id = _connection(tmp_path)
     keys_dir = tmp_path / "keys"
@@ -566,7 +584,7 @@ def test_mcp_register_apifox_tools_and_sync(tmp_path: Path, monkeypatch) -> None
         kwargs["http_client"] = transport
         return real_sync(conn, project_id, **kwargs)
 
-    monkeypatch.setattr(apifox_tools, "sync_from_apifox", fake_sync)
+    monkeypatch.setattr(apifox_service, "sync_from_apifox", fake_sync)
     result = apifox_tools.sync_apifox(
         "sample-shop",
         apifox_project_id=FAKE_APIFOX_PROJECT_ID,
diff --git a/tests/test_phase2b_assistant.py b/tests/test_phase2b_assistant.py
index ce3ca1f..88c3c01 100644
--- a/tests/test_phase2b_assistant.py
+++ b/tests/test_phase2b_assistant.py
@@ -112,14 +112,12 @@ class AlwaysToolClient:
 def test_registry_matches_mcp_tool_set() -> None:
     tools = asyncio.run(mcp_server.mcp.list_tools())
     mcp_names = {tool.name for tool in tools}
-    # 助手注册表覆盖 MCP 的 17 个核心工具；套件 2 个与 Apifox 2 个扩展
-    # 工具另行注册，不在注册表内，但同样挂在 MCP Server 上。
     extension = set(mcp_server.SUITE_TOOL_NAMES) | set(mcp_server.APIFOX_TOOL_NAMES)
-    assert set(TOOL_NAMES) == mcp_names - extension
+    assert set(TOOL_NAMES) == mcp_names
     assert extension <= mcp_names
-    assert set(REGISTRY) == set(mcp_server.TOOL_NAMES)
-    assert len(TOOL_NAMES) == 17
-    assert len(REGISTRY) == 17
+    assert set(mcp_server.TOOL_NAMES) <= set(REGISTRY)
+    assert len(TOOL_NAMES) == 21
+    assert len(REGISTRY) == 21
 
 
 def test_registry_shares_same_functions_as_mcp_server() -> None:
@@ -159,7 +157,7 @@ def test_registry_definitions_have_schema_and_permission() -> None:
 
 def test_openai_tools_shape() -> None:
     tools = to_openai_tools()
-    assert len(tools) == 17
+    assert len(tools) == 21
     assert tools[0]["type"] == "function"
     assert tools[0]["function"]["name"] == "list_projects"
 
@@ -334,6 +332,53 @@ def test_client_parses_tool_calls_and_never_returns_key() -> None:
     assert SECRET_KEY not in (response.content or "")
 
 
+def test_client_keeps_execution_arguments_and_reports_invalid_json() -> None:
+    responses = [
+        '{"project_id":"demo","params":{"token":"fixture-value"}}',
+        '{"project_id":',
+    ]
+
+    def handler(request: httpx.Request) -> httpx.Response:
+        return httpx.Response(200, json={"choices": [{"message": {
+            "tool_calls": [{
+                "id": "call-1",
+                "function": {"name": "run_recipe", "arguments": responses.pop(0)},
+            }],
+        }}]})
+
+    client = OpenAICompatibleClient(SECRET_KEY, transport=httpx.MockTransport(handler))
+    try:
+        response = client.chat([])
+        assert response.tool_calls[0]["arguments"]["params"]["token"] == "fixture-value"
+        response = client.chat([])
+        assert response.tool_calls[0]["argument_error"]
+    finally:
+        client.close()
+
+
+def test_tool_arguments_require_types_and_optional_schemas() -> None:
+    assert REGISTRY["run_recipe"].parameters["properties"]["params"]["anyOf"] == [
+        {"type": "object"}, {"type": "null"},
+    ]
+    assert REGISTRY["get_api_coverage_gaps"].parameters["properties"]["snapshot_id"]["anyOf"] == [
+        {"type": "string"}, {"type": "null"},
+    ]
+    result = call_tool("run_pytest_scope", {"project_id": "demo", "env": "test", "targets": "tests"})
+    assert result["error"]["code"] == "INVALID_ARGUMENTS"
+
+
+def test_loop_refuses_model_supplied_confirmation(tmp_path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
+    client = FakeClient([
+        _tool_response("run_recipe", {
+            "project_id": "demo", "recipe_id": "dangerous", "env": "test", "confirmed": True,
+        }),
+        ChatResponse(content="请在执行页面确认"),
+    ])
+    result = run_chat(client, "执行清理")
+    assert result.steps[0].result["error"]["code"] == "CONFIRMATION_REQUIRED"
+
+
 def test_client_http_error_is_chinese() -> None:
     def _handler(request: httpx.Request) -> httpx.Response:
         return httpx.Response(401, json={"error": "bad key"})
@@ -366,6 +411,7 @@ def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
     path = save_api_key(cfg, SECRET_KEY)
     assert path.is_file()
     assert stat.S_IMODE(path.stat().st_mode) == 0o600
+    assert SECRET_KEY not in path.read_text(encoding="utf-8")
     assert load_api_key(cfg) == SECRET_KEY
     assert mask_api_key(SECRET_KEY) == "sk-****1234"
     assert SECRET_KEY not in mask_api_key(SECRET_KEY)
@@ -376,6 +422,25 @@ def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
     assert SECRET_KEY not in json.dumps(status, ensure_ascii=False)
 
 
+def test_legacy_model_key_is_migrated_and_master_key_is_required(tmp_path, monkeypatch) -> None:
+    from qaw.core import QawError
+
+    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
+    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
+    cfg = _cfg(tmp_path)
+    cfg.ensure_dirs()
+    path = cfg.keys_dir / "model.key"
+    path.write_text(SECRET_KEY, encoding="utf-8")
+    assert load_api_key(cfg) == SECRET_KEY
+    assert SECRET_KEY not in path.read_text(encoding="utf-8")
+    master = cfg.keys_dir / "master.key"
+    assert stat.S_IMODE(master.stat().st_mode) == 0o600
+    master.unlink()
+    with pytest.raises(QawError, match="主密钥"):
+        load_api_key(cfg)
+    assert not master.exists()
+
+
 def test_key_env_takes_precedence_over_file(tmp_path, monkeypatch) -> None:
     cfg = _cfg(tmp_path)
     save_api_key(cfg, "sk-filekey9999")
@@ -602,6 +667,36 @@ def test_chat_post_with_fake_client(chat_client, monkeypatch) -> None:
     assert SECRET_KEY not in json.dumps(stored, ensure_ascii=False)
 
 
+def test_chat_tools_use_app_config_instead_of_process_default(chat_client, tmp_path, monkeypatch) -> None:
+    test_client, cfg = chat_client
+    save_api_key(cfg, SECRET_KEY)
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path / "unrelated"))
+    from qaw.core.project_service import register_project
+    from qaw.db import connect
+
+    conn = connect(cfg.db_path)
+    try:
+        register_project(conn, str(Path(__file__).parent / "fixtures" / "sample_repo"))
+    finally:
+        conn.close()
+    monkeypatch.setattr(chat_routes, "build_client", lambda *args, **kwargs: FakeClient([
+        _tool_response("list_projects"), ChatResponse(content="已查询"),
+    ]))
+    response = test_client.post("/chat", data={"message": "列出项目"})
+    assert response.status_code == 200
+    session = list_sessions(cfg)[0]
+    stored = load_session(cfg, session["session_id"])["messages"]
+    projects = stored[1]["tool_calls"][0]["result"]["data"]
+    assert [project["id"] for project in projects] == ["sample-shop"]
+
+
+def test_chat_rejects_invalid_session_id(chat_client) -> None:
+    test_client, _cfg = chat_client
+    response = test_client.post("/chat", data={"message": "你好", "session_id": "../escape"})
+    assert response.status_code == 400
+    assert "会话 ID" in response.text
+
+
 def test_chat_result_dataclass_helpers() -> None:
     result = ChatResult(reply="hi", stopped_reason=None)
     assert result.interrupted is False
diff --git a/tests/test_phase2b_defect_knowledge.py b/tests/test_phase2b_defect_knowledge.py
index dcda929..91226cf 100644
--- a/tests/test_phase2b_defect_knowledge.py
+++ b/tests/test_phase2b_defect_knowledge.py
@@ -156,9 +156,6 @@ def _seed_runs_defects_knowledge(db_path: Path) -> dict[str, str]:
         )
         assert env_defect.category == "env_block"
         assert bug_defect.category == "bug"
-        assert env_defect.regression_list == [OTHER_NODEID, ASSERT_NODEID]
-        assert lone_defect.regression_list == []
-
         save_knowledge(
             conn,
             "demo",
@@ -253,10 +250,17 @@ def test_defect_detail_shows_evidence_root_cause_regression_and_report_link(web_
     assert "一键重跑回归清单" in response.text
 
 
-def test_regression_rerun_enqueues_run_only(web_client) -> None:
+@pytest.mark.parametrize(
+    ("defect_key", "targets"),
+    [
+        ("env_defect_id", [CONN_NODEID, OTHER_NODEID, ASSERT_NODEID]),
+        ("lone_defect_id", [LONE_NODEID]),
+    ],
+)
+def test_regression_rerun_enqueues_run_only(web_client, defect_key, targets) -> None:
     test_client, cfg, ids = web_client
     response = test_client.post(
-        f"/defects/{ids['env_defect_id']}/rerun",
+        f"/defects/{ids[defect_key]}/rerun",
         data={"env": "test"},
         follow_redirects=False,
     )
@@ -273,8 +277,57 @@ def test_regression_rerun_enqueues_run_only(web_client) -> None:
     assert row is not None
     assert row["status"] == "queued"
     assert row["run_type"] == "pytest"
-    assert OTHER_NODEID in row["target_ref"]
-    assert ASSERT_NODEID in row["target_ref"]
+    assert json.loads(row["params_json"])["targets"] == targets
+
+
+@pytest.mark.parametrize("stored_targets", [[], [OTHER_NODEID, ASSERT_NODEID]])
+def test_regression_rerun_includes_original_for_legacy_defects(web_client, stored_targets) -> None:
+    test_client, cfg, ids = web_client
+    conn = connect(cfg.db_path)
+    try:
+        with conn:
+            conn.execute(
+                "UPDATE defects SET regression_list = ? WHERE id = ?",
+                (json.dumps(stored_targets), ids["env_defect_id"]),
+            )
+        page = test_client.get(f"/defects/{ids['env_defect_id']}")
+        assert page.status_code == 200
+        assert "一键重跑回归清单" in page.text
+        response = test_client.post(
+            f"/defects/{ids['env_defect_id']}/rerun",
+            data={"env": "test"},
+            follow_redirects=False,
+        )
+        assert response.status_code == 303
+        run_id = response.headers["location"].removeprefix("/runs/")
+        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
+        assert row["status"] == "queued"
+        assert json.loads(row["params_json"])["targets"] == [CONN_NODEID, *stored_targets]
+    finally:
+        conn.close()
+
+
+@pytest.mark.parametrize("outcome", ["passed", "skipped"])
+def test_create_defect_rejects_non_failed_outcomes(web_client, outcome) -> None:
+    test_client, cfg, _ids = web_client
+    conn = connect(cfg.db_path)
+    try:
+        with conn:
+            conn.execute(
+                "UPDATE run_case_results SET outcome = ? WHERE run_id = ? AND nodeid = ?",
+                (outcome, "run-failed", OTHER_NODEID),
+            )
+        before = conn.execute("SELECT COUNT(*) FROM defects").fetchone()[0]
+        response = test_client.post(
+            "/defects/from-run",
+            data={"run_id": "run-failed", "nodeid": OTHER_NODEID},
+            follow_redirects=False,
+        )
+        assert response.status_code == 400
+        assert "只有失败或错误的用例结果才能生成缺陷草稿" in response.text
+        assert conn.execute("SELECT COUNT(*) FROM defects").fetchone()[0] == before
+    finally:
+        conn.close()
 
 
 def test_create_defect_from_run_via_web(web_client) -> None:
@@ -352,7 +405,7 @@ def test_playbooks_exist_with_input_output_schema() -> None:
 
 
 def test_invalid_inputs_return_chinese_errors(web_client) -> None:
-    test_client, _cfg, ids = web_client
+    test_client, _cfg, _ids = web_client
     cases = [
         ("get", "/defects?category=not_a_category", "缺陷分类必须是"),
         ("get", "/defects/defect-does-not-exist", "缺陷不存在"),
@@ -378,14 +431,6 @@ def test_invalid_inputs_return_chinese_errors(web_client) -> None:
     assert response.status_code == 404
     assert "执行记录不存在" in response.text
 
-    response = test_client.post(
-        f"/defects/{ids['lone_defect_id']}/rerun",
-        data={"env": "test"},
-        follow_redirects=False,
-    )
-    assert response.status_code == 400
-    assert "暂无回归清单" in response.text
-
     response = test_client.post(
         "/knowledge",
         data={"topic": "env_quirk", "title": "  ", "content_md": "空标题不应写入",
diff --git a/tests/test_phase2b_suites.py b/tests/test_phase2b_suites.py
index 5ef2e47..c8e4dca 100644
--- a/tests/test_phase2b_suites.py
+++ b/tests/test_phase2b_suites.py
@@ -13,6 +13,7 @@ import asyncio
 import json
 import shutil
 import sys
+import threading
 from pathlib import Path
 from typing import Any
 
@@ -267,8 +268,47 @@ def test_run_suite_timeout_without_worker(env) -> None:
     assert result.steps[0].status == "error"
     assert "超时" in result.steps[0].error
     assert result.steps[0].run_id is not None
-    # 无 Worker 时 run 仍停留在 queued，未被执行。
-    assert runner_service.get_run(env["conn"], result.steps[0].run_id).status == "queued"
+    assert runner_service.get_run(env["conn"], result.steps[0].run_id).status == "cancelled"
+    worker = Worker(env["db_path"], runs_dir=env["runs_dir"])
+    try:
+        assert worker.run_once() is False
+    finally:
+        worker.close()
+
+
+def test_update_environment_revalidates_existing_recipe_steps(env) -> None:
+    suite = _create_suite(env)
+    with pytest.raises(QawError) as excinfo:
+        suite_service.update_suite(env["conn"], suite.id, environment="staging")
+    assert excinfo.value.code == "ENV_FORBIDDEN"
+    assert suite_service.get_suite(env["conn"], suite.id).environment == "test"
+
+
+def test_timeout_stops_before_next_step_even_when_continue_is_selected(env) -> None:
+    suite = _create_suite(
+        env,
+        steps=[
+            {"kind": "pytest", "target": PASS_NODEID, "stop_on_fail": False},
+            {"kind": "pytest", "target": PASS_NODEID},
+        ],
+    )
+    result = suite_service.run_suite(env["conn"], suite.id, timeout_seconds=0.01)
+    assert result.status == "failed"
+    assert len(result.steps) == 1
+    assert len(runner_service.list_runs(env["conn"], PROJECT_ID)) == 1
+
+
+def test_invalid_pytest_step_is_rejected_before_recipe_runs(env) -> None:
+    with pytest.raises(QawError) as excinfo:
+        _create_suite(
+            env,
+            steps=[
+                {"kind": "recipe", "recipe_id": "sample-seed-order"},
+                {"kind": "pytest", "target": PASS_NODEID, "params": {"markers": ["write"]}},
+            ],
+        )
+    assert excinfo.value.code == "VALIDATION_ERROR"
+    assert runner_service.list_runs(env["conn"], PROJECT_ID) == []
 
 
 @pytest.fixture()
@@ -387,6 +427,38 @@ def test_web_run_suite_shows_results(client) -> None:
         worker.close()
 
 
+def test_web_suite_wait_keeps_other_requests_responsive(client, monkeypatch) -> None:
+    test_client, cfg, _repo = client
+    suite_id = _seed_suite_via_db(cfg.db_path)
+    entered = threading.Event()
+    release = threading.Event()
+
+    def waiting_run(*args, **kwargs):
+        entered.set()
+        release.wait(1)
+        return suite_service.SuiteRunResult(suite_id=suite_id, project_id=PROJECT_ID)
+
+    monkeypatch.setattr(suite_service, "run_suite", waiting_run)
+
+    async def scenario():
+        import httpx
+
+        transport = httpx.ASGITransport(app=test_client.app)
+        async with httpx.AsyncClient(transport=transport, base_url="http://test") as session:
+            operation = asyncio.create_task(session.post(f"/suites/{suite_id}/run"))
+            try:
+                while not entered.is_set():
+                    await asyncio.sleep(0.001)
+                response = await session.get("/static/app.css")
+                assert response.status_code == 200
+                assert not operation.done()
+            finally:
+                release.set()
+                await operation
+
+    asyncio.run(scenario())
+
+
 def test_cli_suite_commands(tmp_path: Path) -> None:
     repo_copy = _copy_sample_repo(tmp_path)
     data_dir = tmp_path / "cli-data"
```
