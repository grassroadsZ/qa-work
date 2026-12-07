# QAWorkbench

完全独立、单栈轻量的软件测试工程师工作台（Python + FastAPI + Jinja2 + HTMX + SQLite），面向 1 人本地起步到 2–3 人小团队协作。

完整架构、12 张 SQLite 表定义、适配器协议、抗弱模型门禁状态机与多人并行分工，请先阅读 [docs/DESIGN.md](docs/DESIGN.md)。Phase 1 的实测证据与验收边界见 [docs/deliveries/phase1-mvp.md](docs/deliveries/phase1-mvp.md)。给测试人员的操作手册见 [docs/USER_GUIDE.md](docs/USER_GUIDE.md)。

## 快速开始（Phase 0 共享底座）

```bash
# 安装依赖（推荐使用 uv）
uv sync --extra dev --extra mcp

# 运行底座校验测试
.venv/bin/pytest
```

## 第一批已交付（Phase 1 MVP 全链路）

- **泳道 A**：`GenericPytestAdapter` AST 增量扫描、项目挂载、OpenAPI/Apifox 导入与 Diff、用例/能力索引、Recipe 注册与参数校验、内置测试原语。
- **泳道 B**：pytest/Recipe 统一队列、单进程 Worker、环境写锁、实时日志、JUnit 结果解析、缺陷证据与 Markdown 报告、知识库读写。
- **泳道 C**：Web 控制台（仪表盘/接口/用例/造数/执行台）、`qaw` CLI、`qaw-mcp` MCP Server（17 个工具）。

### 本地启动

```bash
export QAW_DATA_DIR=instance

.venv/bin/qaw init
.venv/bin/qaw project add /path/to/your-pytest-repo
.venv/bin/qaw index sync <project_id>
.venv/bin/qaw endpoint import <project_id> /path/to/openapi.json --version v1
.venv/bin/qaw recipe sync <project_id>

# TestFramework 专用适配器（无需在其仓库内新增 .qaw 配置）
.venv/bin/qaw project add ~/Code/TestFramework --adapter testframework
.venv/bin/qaw index sync testframework --full

# pytest 入队（执行前需启动 Worker）
.venv/bin/qaw run pytest <project_id> --env test -t tests/api/order/test_order_create.py

# Web 控制台（默认 http://127.0.0.1:8800）
.venv/bin/qaw web

# 仅用 CLI/MCP 时，另开一个终端启动执行队列 Worker
.venv/bin/qaw worker
```

### MCP 接入

```bash
# 供 Codex / Claude Code 等 MCP 客户端以 stdio 方式启动
.venv/bin/qaw-mcp
```

当前边界：Phase 2 已全部交付——Phase 2A（草案流水线与脚手架，见 `docs/deliveries/phase2a-draft-pipeline.md`）与 Phase 2B（无代码编排套件 `/suites`、缺陷归因 `/defects`、知识库 `/knowledge`、Web AI 助手 `/chat`、Apifox 在线同步，见 `docs/deliveries/phase2b.md`）。通用工作台在分支 `feat/general-workbench`（未合并，见 `docs/deliveries/general-workbench.md`）：需求以 Markdown 文档存于挂载项目的 `.qaw/requirements/` 下，需求 → 可执行用例 → 接口自动化测试工程打通，另有打分入口与 AI 编写/调整闭环（REST `/api/agent` + MCP，工作台自身不提供 AI 能力，落盘须显式 `approved: true`）。MCP 工具共 40 个（17 个核心工具 + 套件 3 个 + Apifox 2 个 + 需求 5 个 + 需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个）。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。

## 通用工作台（分支 `feat/general-workbench`，未合并）

- **需求即文档**：需求存于挂载项目 `.qaw/requirements/<slug>/index.md`（YAML frontmatter + 固定小节 + 业务规则表），跟随仓库走 Git；`qaw requirement import` 可把文档导入数据库做快照（幂等，不改 `schema.sql`）。
- **需求 → 用例**：`qaw requirement-case generate` 按规则逐条生成可执行用例（正向 + 边界），以草案形式进 `/drafts` 走 4 道门禁与人工确认落盘；导出 Markdown / JSON / CSV。
- **用例 → 接口自动化测试工程**：`qaw apitest export` 生成可独立运行的 pytest 工程（真实 httpx 调用 + conftest + README），门禁通过后打包 zip 下载。
- **打分与 AI 闭环**：打分入口见 `/api/scoring` 与 `qaw/skills/case_scoring/`；AI 编写/调整闭环见 `/api/agent` 与 `qaw/skills/api_case_authoring/`（读需求 → 生成 → 提交 → 门禁 → 采纳 → 执行 → 读归因 → 调整 → 重跑 → 导出，全程可无人工点击；需求文档只读不写，落盘须显式批准）。两份 skill 均为 `1.0.0`，服务端校验声明的 `skill_version`（见 `docs/deliveries/general-workbench.md` §十一）。
- **追溯矩阵与升版影响**：`/requirements/traceability` 展示需求 × 用例/代码/缺陷/最近结果/覆盖状态/套件；需求升版后关联用例标 `needs_review`、已生成代码标 `stale`，影响清单落 `impact/v<版本>.md`（见指南 §14）。

## 多人并行开发说明

Phase 0 共享底座已冻结在当前仓库中，请严格按 [docs/DESIGN.md](docs/DESIGN.md) 第 11 节的分工与目录所有权并行开发：

- **泳道 A（资产解析与项目适配）**：`qaw/adapters/`、`qaw/primitives/`、`qaw/core/{project,apifox,catalog,recipe}_service.py`
- **泳道 B（执行队列、门禁与智能层）**：`qaw/core/{runner,draft,defect,knowledge}_service.py`、`qaw/core/worker.py`、`qaw/templates_code/`、`qaw/playbooks/`、`qaw/interfaces/assistant/`
- **泳道 C（Web / CLI / MCP 三端入口）**：`qaw/interfaces/{web,cli,mcp}/`

### 契约变更约定
- `qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py` 为共享契约，如需改动请单独提小型 `chore/contract-*` PR 并同步其他泳道。
- 合并前必须通过：
  ```bash
  .venv/bin/ruff check .
  .venv/bin/pytest
  ```
- 每完成一个子任务即提交一次，提交信息统一使用中文：`<类型>(<范围>): <中文摘要>`，例如 `fix(适配器): 补齐业务标签解析`；类型使用 `feat`、`fix`、`test`、`docs` 或 `chore`。
- 每批交付都需将 Markdown 验收文档提交到 `docs/deliveries/`，并在每次提交前通过上述 Ruff 与 pytest 门禁。

### 推前评审包
每次 push 之前，先在仓库根目录生成一份评审包，检查无误后再提交推送：
```bash
bash scripts/review_packet.sh
git add docs/changelog/review_packet_<分支>.md
git commit -m 'docs(评审): 更新评审包'
git push
```
脚本默认对比 `main..HEAD`，输出到 `docs/changelog/review_packet_<分支>.md`，内含 Git Log、Ruff 与 pytest 结果、Diff Stat 与核心 Diff（已排除 `uv.lock`、`tests/fixtures/*`、`docs/deliveries/evidence/*`）。脚本不自动提交或推送，评审包必须由人确认后再进本次推送。可用 `--base`、`--output` 覆盖默认基准与输出路径。
