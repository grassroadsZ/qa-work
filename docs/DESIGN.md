# QAWorkbench 完整架构与研发实施详细设计方案

> **文档受众**：负责落地开发的初级研发工程师及协作 AI 编码助手。  
> **核心目标**：构建一个**完全独立、单栈轻量（Python + FastAPI + Jinja2 + HTMX + SQLite）、可交付给任意项目使用**的测试工程师工作台。测试人员尽量不写代码；工作台所有核心操作均可被 Agent（CLI / MCP / 内嵌助手）驱动，且在底层 AI 模型能力不稳定时依然保持确定性与工程质量。

---

## 1. 总体架构与核心原则

### 1.1 四条架构铁律（研发必须严格遵守）

1. **Core 与业务仓库彻底解耦**：工作台核心代码禁止写死任何具体业务仓库（如 `TestFramework`）的目录名、产品名或框架逻辑；所有差异通过 `ProjectAdapter` 插件与声明式配置（`.qaw/project.yaml`）接入。
2. **Service First，三端共享**：所有业务逻辑只写在 `qaw/core/` 服务层；Web 页面（FastAPI + HTMX）、CLI（Typer）、MCP Server 全部只是薄调用层，**严禁在路由或页面里写 SQL 或业务规则**。
3. **代码管确定性，AI 只做窄口填空**：流程推进（状态机）、环境隔离、代码模板渲染、质量门禁、参数校验全部由确定性 Python 代码执行；AI 只通过强校验的工具读取精简上下文、输出结构化草案或归因结论。
4. **代码即事实源（Code as Source of Truth）**：挂载已有 pytest 仓库时，工作台不替代 Git 管理脚本，也不将旧用例转存为平台私有格式；SQLite 仅保存索引缓存、执行历史、草案状态、接口快照、造数记录与知识库。

### 1.2 系统分层架构图

```mermaid
flowchart TD
    subgraph UI["统一入口层 (Thin Interfaces)"]
        WEB["Web 控制台 (FastAPI + Jinja2 + HTMX)"]
        CLI["命令行 (qaw CLI)"]
        MCP["MCP Server (供外部 Agent 调用)"]
        CHAT["Web 内嵌 AI 助手 (Phase 2)"]
    end

    subgraph CORE["工作台通用核心层 (qaw/core)"]
        SVC["Core Services (统一业务门面)"]
        SM["Workflow State Machine (确定性状态机)"]
        APIFOX["Apifox / OpenAPI 解析与 Diff 引擎"]
        GEN["模板渲染器 + 4 道机械质量门禁"]
        QUEUE["异步任务队列与环境互斥锁 (Worker)"]
        KB["知识库与 Playbooks 管理 (SQLite)"]
        DB[("SQLite (WAL 模式)")]
    end

    subgraph ADAPTER["项目适配器层 (qaw/adapters)"]
        A_GEN["GenericPytestAdapter (原位挂载任意 pytest 仓库)"]
        A_MINI["BuiltinScaffoldAdapter (无框架新项目极简脚手架)"]
        A_EXT["ExternalPluginAdapter (如 TestFramework 专属插件)"]
    end

    WEB --> SVC
    CLI --> SVC
    MCP --> SVC
    CHAT --> SVC

    SVC --> SM
    SVC --> APIFOX
    SVC --> GEN
    SVC --> QUEUE
    SVC --> KB
    SVC --> DB

    QUEUE --> ADAPTER
    GEN --> ADAPTER
    SVC --> ADAPTER
```

---

## 2. 推荐项目目录结构

建议在 `QAWorkbench` 仓库中直接按以下结构重建（取代原有 `qaw` 骨架）：

```text
QAWorkbench/
├── pyproject.toml                  # 依赖管理：fastapi, uvicorn, jinja2, typer, pydantic, mcp, pyyaml, httpx, ruff
├── qaw/
│   ├── __init__.py
│   ├── config.py                   # 全局配置（工作台数据目录、端口、模型配置引用）
│   ├── db/
│   │   ├── connection.py           # SQLite 连接工厂（强制开启 WAL、foreign_keys=ON、busy_timeout）
│   │   ├── schema.sql              # 完整建表语句（幂等 IF NOT EXISTS）
│   │   └── migrations.py           # 轻量版本表迁移（schema_version）
│   ├── models/                     # 全局 Pydantic 数据模型（强类型输入输出契约）
│   │   ├── project.py
│   │   ├── endpoint.py
│   │   ├── case.py
│   │   ├── recipe.py
│   │   ├── run.py
│   │   ├── draft.py
│   │   └── defect.py
│   ├── adapters/                   # 项目适配器（隔离外部仓库差异）
│   │   ├── base.py                 # ProjectAdapter 抽象基类（Protocol/ABC）
│   │   ├── generic_pytest.py       # 通用 pytest 原位挂载适配器（AST 扫描 + 安全运行）
│   │   ├── builtin_scaffold.py     # 新项目内置极简脚手架生成器与适配器
│   │   └── plugins/
│   │       └── testframework.py    # TestFramework 专属插件（可选加载，发版可剥离）
│   ├── core/                       # 核心业务服务层（所有写操作在事务内完成）
│   │   ├── project_service.py      # 项目注册、加载 .qaw/project.yaml、切换项目
│   │   ├── apifox_service.py       # OpenAPI/Apifox 导入、标准化、版本 Diff、覆盖率计算
│   │   ├── catalog_service.py      # 用例 AST 索引同步、能力目录（services/helpers）索引、全文搜索
│   │   ├── recipe_service.py       # 造数与非 Case 脚本注册、Schema 校验、表单生成、执行与结果提取
│   │   ├── runner_service.py       # 执行任务入队、环境互斥锁、实时日志流、结果解析入库
│   │   ├── worker.py               # 单进程后台 Worker（轮询 SQLite 任务表并执行）
│   │   ├── draft_service.py        # Spec-First 草案状态机、模板渲染、质量门禁、Diff 采纳落盘
│   │   ├── defect_service.py       # 失败归因、缺陷草稿、回归清单、Markdown 报告导出
│   │   └── knowledge_service.py    # SQLite 跨会话知识库读写
│   ├── templates_code/             # 4 类代码生成 Jinja2 模板（给确定性渲染器用）
│   │   ├── api_endpoint.py.j2
│   │   ├── service_method.py.j2
│   │   ├── pytest_case.py.j2
│   │   └── recipe_script.py.j2
│   ├── primitives/                 # 内置标准测试原语库（供新项目脚手架复用）
│   │   ├── faker_cn.py             # 合规身份证/手机号/姓名/银行卡生成器
│   │   ├── polling.py              # 有界轮询 wait_until（禁止裸 sleep）
│   │   └── http_client.py          # 极简受管 HTTP Client + 断言辅助
│   ├── playbooks/                  # 吸收 qa-skills 精华的精简任务卡（带固定输入输出 Schema）
│   │   ├── requirement_split.yaml
│   │   ├── case_design.yaml
│   │   ├── failure_triage.yaml
│   │   └── refactor_legacy_case.yaml
│   └── interfaces/
│       ├── web/                    # FastAPI + Jinja2 + HTMX 单体控制台
│       │   ├── app.py
│       │   ├── routes/             # projects, endpoints, cases, recipes, runs, drafts, defects, knowledge, chat
│       │   ├── templates/          # 内嵌 HTML 模板（base.html + 各页面 + HTMX partials）
│       │   └── static/             # 极简 CSS + htmx.min.js（本地静态托管，不依赖外网 CDN）
│       ├── cli/
│       │   └── main.py             # `qaw` 命令行入口
│       ├── mcp/
│       │   └── server.py           # MCP Server（stdio / SSE，复用 Core Services）
│       └── assistant/              # Phase 2：Web 内嵌 AI 对话助手（复用同一套 Tool 定义）
│           ├── tool_registry.py    # MCP 与 Web 助手共享的工具元数据与调用路由
│           ├── llm_client.py       # OpenAI 兼容协议客户端 + 本地 CLI Agent 桥接
│           └── chat_service.py     # 对话会话管理与 Tool Calling 循环
├── tests/                          # 单元测试 + 集成测试（覆盖 Core、AST、Diff、状态机、门禁）
└── instance/                       # 运行时本地数据（不入 Git）：qaw.sqlite、runs/、keys/
```

---

## 3. SQLite 完整数据模型（`qaw/db/schema.sql`）

所有连接必须执行 `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;`。核心表共 12 张，覆盖全部三个阶段：

```sql
-- 1. 挂载的项目配置
CREATE TABLE IF NOT EXISTS projects (
    id              TEXT PRIMARY KEY,          -- 稳定 slug，如 "vonci-tf"
    name            TEXT NOT NULL,
    root_path       TEXT NOT NULL,             -- 本地仓库绝对路径
    adapter_type    TEXT NOT NULL,             -- generic_pytest | builtin_scaffold | testframework
    config_json     TEXT NOT NULL,             -- 解析后的 .qaw/project.yaml 快照
    last_synced_at  TEXT,
    created_at      TEXT NOT NULL
);

-- 2. 接口文档版本快照（Apifox / OpenAPI）
CREATE TABLE IF NOT EXISTS api_snapshots (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_type     TEXT NOT NULL,             -- apifox_file | apifox_url | openapi_file
    version_label   TEXT NOT NULL,             -- 如 "2026-12-06-v1"
    raw_sha256      TEXT NOT NULL,
    endpoint_count  INTEGER NOT NULL DEFAULT 0,
    diff_summary    TEXT,                      -- 与上一版本的 JSON Diff 摘要
    created_at      TEXT NOT NULL
);

-- 3. 标准化接口定义（最新或指定版本）
CREATE TABLE IF NOT EXISTS endpoints (
    id              TEXT PRIMARY KEY,          -- "{snapshot_id}:{method}:{path}"
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    snapshot_id     TEXT NOT NULL REFERENCES api_snapshots(id) ON DELETE CASCADE,
    method          TEXT NOT NULL,             -- GET/POST/PUT/DELETE
    path            TEXT NOT NULL,             -- 如 /api/v1/order/create
    folder          TEXT NOT NULL DEFAULT '',  -- Apifox 目录树路径
    summary         TEXT NOT NULL DEFAULT '',
    request_schema  TEXT NOT NULL DEFAULT '{}',-- 归一化 JSON Schema（query/path/body）
    response_schema TEXT NOT NULL DEFAULT '{}',
    required_fields TEXT NOT NULL DEFAULT '[]',-- 必填字段列表（供弱模型直接读取）
    tags_json       TEXT NOT NULL DEFAULT '[]',
    change_status   TEXT NOT NULL DEFAULT 'unchanged' -- added | modified | unchanged
);
CREATE INDEX IF NOT EXISTS idx_endpoints_proj_path ON endpoints(project_id, method, path);

-- 4. 用例语义索引（AST 静态扫描产出，代码为唯一事实源）
CREATE TABLE IF NOT EXISTS case_items (
    id              TEXT PRIMARY KEY,          -- "{project_id}::{nodeid}"
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    nodeid          TEXT NOT NULL,             -- pytest nodeid
    file_path       TEXT NOT NULL,             -- 相对仓库路径
    line_no         INTEGER NOT NULL,
    module_path     TEXT NOT NULL,             -- 业务目录路径（如 vonci/client/content）
    module_label    TEXT NOT NULL DEFAULT '',  -- 中文目录名（来自 catalog.yaml 或配置）
    title           TEXT NOT NULL,             -- 函数 docstring 首行中文结论
    expected        TEXT NOT NULL DEFAULT '',  -- 预期结果段
    notes           TEXT NOT NULL DEFAULT '',  -- 备注段
    markers_json    TEXT NOT NULL DEFAULT '[]',
    fixtures_json   TEXT NOT NULL DEFAULT '[]',
    called_methods  TEXT NOT NULL DEFAULT '[]',-- AST 提取的 service/api 调用名
    assertions_json TEXT NOT NULL DEFAULT '[]',-- AST 提取的断言表达式与失败提示
    linked_endpoints TEXT NOT NULL DEFAULT '[]',-- 关联的接口 path 列表（用于覆盖率）
    file_sha256     TEXT NOT NULL,             -- 增量扫描依据
    last_status     TEXT DEFAULT 'unrun',      -- passed | failed | skipped | unrun
    flaky_score     REAL NOT NULL DEFAULT 0.0, -- 近期重跑波动率
    updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cases_proj_mod ON case_items(project_id, module_path);

-- 5. 项目能力目录（供 AI 复用，禁止重复造轮子）
CREATE TABLE IF NOT EXISTS capabilities (
    id              TEXT PRIMARY KEY,          -- "{project_id}:{module}.{qualname}"
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind            TEXT NOT NULL,             -- service_method | api_entry | helper_primitive | fixture
    module_name     TEXT NOT NULL,
    symbol_name     TEXT NOT NULL,             -- 如 ContentAppService.agreement
    signature       TEXT NOT NULL,             -- 参数签名
    summary         TEXT NOT NULL DEFAULT '',  -- 中文 docstring
    file_path       TEXT NOT NULL,
    line_no         INTEGER NOT NULL,
    is_write_op     INTEGER NOT NULL DEFAULT 0,
    updated_at      TEXT NOT NULL
);

-- 6. 造数与非 Case 工具脚本注册表（Recipe）
CREATE TABLE IF NOT EXISTS recipes (
    id              TEXT PRIMARY KEY,          -- 如 "vonci-create-funded-user"
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,             -- 中文展示名
    category        TEXT NOT NULL DEFAULT 'seed', -- seed(造数) | cleanup(清理) | probe(探测) | flow(业务流)
    description     TEXT NOT NULL DEFAULT '',
    exec_type       TEXT NOT NULL,             -- python_script | pytest_nodeid | python_callable
    entrypoint      TEXT NOT NULL,             -- 脚本路径 / nodeid / module:func
    allowed_envs    TEXT NOT NULL DEFAULT '[]',-- 允许执行的环境白名单
    params_schema   TEXT NOT NULL DEFAULT '{}',-- JSON Schema（用于 Web 自动渲染表单 & MCP 校验）
    output_spec     TEXT NOT NULL DEFAULT '{}',-- 结果提取规则（JSON 路径或正则）
    is_dangerous    INTEGER NOT NULL DEFAULT 0,-- 1 表示执行前需人工二次确认
    source_file     TEXT NOT NULL,             -- 对应 YAML 文件路径
    updated_at      TEXT NOT NULL
);

-- 7. 统一执行任务队列与历史（覆盖 pytest 执行 + Recipe 造数执行）
CREATE TABLE IF NOT EXISTS runs (
    id              TEXT PRIMARY KEY,          -- UUID 或时间戳短 ID
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    run_type        TEXT NOT NULL,             -- pytest | recipe | gate_check
    target_ref      TEXT NOT NULL,             -- nodeid 列表/目录/suite_id/recipe_id
    environment     TEXT NOT NULL,
    operator        TEXT NOT NULL DEFAULT 'local', -- 操作人标识（Phase 3 多人区分）
    lock_key        TEXT,                      -- 环境互斥锁键，如 "{project_id}:{env}:write"
    params_json     TEXT NOT NULL DEFAULT '{}',
    command_text    TEXT NOT NULL DEFAULT '',  -- 实际执行的完整命令（可审计）
    status          TEXT NOT NULL,             -- queued | running | passed | failed | cancelled | error
    summary_json    TEXT NOT NULL DEFAULT '{}',-- {total, passed, failed, skipped, duration_ms}
    output_json     TEXT NOT NULL DEFAULT '{}',-- Recipe 提取出的结构化结果（如 order_id, mobile）
    log_path        TEXT,                      -- 本地实时日志文件路径
    created_at      TEXT NOT NULL,
    started_at      TEXT,
    finished_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status, created_at);

-- 8. 单条用例执行明细（含请求/断言轨迹）
CREATE TABLE IF NOT EXISTS run_case_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    nodeid          TEXT NOT NULL,
    outcome         TEXT NOT NULL,             -- passed | failed | skipped | error
    duration_ms     INTEGER NOT NULL DEFAULT 0,
    failure_kind    TEXT,                      -- env_block | assertion_fail | flaky | script_error | unknown
    error_summary   TEXT NOT NULL DEFAULT '',
    assertions_log  TEXT NOT NULL DEFAULT '[]',-- 结构化断言轨迹
    http_trace_json TEXT NOT NULL DEFAULT '[]' -- 脱敏后的关键请求/响应摘要
);

-- 9. 无代码编排套件（升级自原有 scripts YAML）
CREATE TABLE IF NOT EXISTS suites (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    environment     TEXT NOT NULL,
    steps_json      TEXT NOT NULL,             -- 有序步骤：[{type: "recipe"|"pytest", ref: "...", params: {...}}]
    created_by      TEXT NOT NULL DEFAULT 'local',
    updated_at      TEXT NOT NULL
);

-- 10. Spec-First 代码生成草案（抗弱模型核心状态机表）
CREATE TABLE IF NOT EXISTS drafts (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    draft_type      TEXT NOT NULL,             -- pytest_case | recipe | service_method | refactor_case
    status          TEXT NOT NULL,             -- editing | confirmed | rendered | gate_failed | gate_passed | applied | rejected
    spec_json       TEXT NOT NULL,             -- 强 Schema 校验后的中文结构化草案
    rendered_files  TEXT NOT NULL DEFAULT '{}',-- {relative_path: code_content}
    diff_text       TEXT NOT NULL DEFAULT '',  -- 与目标仓库现有文件的 Unified Diff
    gate_report     TEXT NOT NULL DEFAULT '{}',-- 4 道门禁检查明细与报错
    created_by      TEXT NOT NULL DEFAULT 'local',
    updated_at      TEXT NOT NULL
);

-- 11. 缺陷与失败归因记录
CREATE TABLE IF NOT EXISTS defects (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    run_id          TEXT REFERENCES runs(id),
    nodeid          TEXT,
    title           TEXT NOT NULL,
    severity        TEXT NOT NULL DEFAULT 'P2',-- P0 | P1 | P2 | P3
    category        TEXT NOT NULL DEFAULT 'bug', -- bug | env_block | flaky | spec_gap
    status          TEXT NOT NULL DEFAULT 'open', -- open | confirmed | fixed | closed
    evidence_md     TEXT NOT NULL DEFAULT '',  -- 自动汇总的请求、断言、DB 证据
    root_cause      TEXT NOT NULL DEFAULT '',
    regression_list TEXT NOT NULL DEFAULT '[]',-- 建议回归的 nodeid 列表
    owner           TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

-- 12. 跨会话知识库（承接 qa-memory）
CREATE TABLE IF NOT EXISTS knowledge_entries (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    topic           TEXT NOT NULL,             -- env_quirk | flaky_verdict | defect_pattern | contract_change | business_rule
    title           TEXT NOT NULL,
    content_md      TEXT NOT NULL,
    tags_json       TEXT NOT NULL DEFAULT '[]',
    verified_by     TEXT NOT NULL DEFAULT '',
    updated_at      TEXT NOT NULL
);
```

---

## 4. 项目适配器协议与 `.qaw/project.yaml` 规范

### 4.1 适配器接口契约（`qaw/adapters/base.py`）

初级研发实现任何适配器都只需实现以下 6 个方法：

```python
class ProjectAdapter(Protocol):
    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        """校验仓库路径、Python 解释器、目录配置是否可用，返回错误列表。"""

    def scan_cases(self, root: Path, config: ProjectConfig, known_hashes: dict[str, str]) -> list[CaseItem]:
        """基于 AST 增量扫描测试文件，提取 docstring、marker、fixture、service 调用、断言。"""

    def scan_capabilities(self, root: Path, config: ProjectConfig) -> list[CapabilityItem]:
        """扫描 services/、apis/、helpers/ 中的可复用方法签名与中文注释，构建能力目录。"""

    def build_pytest_command(self, root: Path, config: ProjectConfig, req: PytestRunRequest) -> list[str]:
        """按产品/环境强约束拼装 pytest 命令（强制注入 env、排除默认屏蔽 marker、附加报告参数）。"""

    def run_quality_gates(self, root: Path, config: ProjectConfig, files: dict[str, str]) -> GateReport:
        """在临时沙箱或 dry-run 中依次执行：ruff -> pytest --collect-only -> 风格检查 -> 可选单条试跑。"""

    def sync_api_code(self, root: Path, config: ProjectConfig, snapshot_path: Path) -> SyncResult:
        """可选：将工作台导入的 OpenAPI 快照同步到仓库代码层（无此能力返回 skipped）。"""
```

### 4.2 通用项目声明文件（`.qaw/project.yaml`）

任何其他 pytest 仓库，只要在根目录（或工作台配置区）提供这份 YAML，即可**零代码迁移原位挂载**：

```yaml
project:
  id: demo-shop-api
  name: 电商接口自动化
  adapter: generic_pytest          # generic_pytest | builtin_scaffold | testframework
  python_bin: .venv/bin/python     # 支持相对仓库路径

discovery:
  case_dirs: ["tests/api", "tests/flows"]
  capability_dirs: ["services", "utils"]
  recipe_dirs: [".qaw/recipes"]
  catalog_file: ".qaw/catalog.yaml" # 可选：目录中文名映射

environments:
  test:
    pytest_args: ["--env", "test"]
    default_exclude_markers: ["ui", "defect", "manual_only"]
    parallel_args: ["-n", "4", "--dist", "loadgroup"]
    allow_write: true
  staging:
    pytest_args: ["--env", "staging"]
    default_exclude_markers: ["ui", "defect", "stateful"]
    allow_write: false             # 写操作与造数在此环境会被代码硬拦截

gates:
  ruff_enabled: true
  collect_only: true
  forbid_raw_sleep: true           # AST 检查：禁止在 case 中直接调用 time.sleep
  require_docstring_title: true    # AST 检查：用例函数必须有中文首行标题
  require_assertion: true          # AST 检查：禁止无断言或条件分支空通过
```

> **如何接入你们现有的 `~/Code/TestFramework`？**  
> 在 `qaw/adapters/plugins/testframework.py` 中继承 `GenericPytestAdapter`，只覆写 3 处特化逻辑：
> 1. 强绑定双产品环境隔离（选 `cases/vonci/` 强制 `--env test`，选 `cases/maslow/` 强制 `--env maslow`，禁止混跑整个 `cases/`）；
> 2. 质量门禁直接透传 `--case-style=error --assertion-guard=error`（复用你们已有的 🔒 检查）；
> 3. `sync_api_code()` 可选调用 `TestFramework` 现有的 `import-endpoints`。  
> 打包交付给外部团队时，直接不打包 `plugins/testframework.py` 即可。

> **Phase 1 落地补充**：TestFramework 仓库无需新增 `.qaw/project.yaml`；执行
> `qaw project add ~/Code/TestFramework --adapter testframework` 时，适配器会内置加载
> `cases/vonci`、`cases/maslow`、`cases/catalog.yaml` 与 `config/{test,maslow}.yaml` 的默认配置。

---

## 5. Apifox / OpenAPI 内置解析与 Diff 引擎

### 5.1 支持的导入方式
1. **文件上传 / 本地路径导入（Phase 1）**：支持 Apifox 导出的 OpenAPI 3.0/3.1 JSON/YAML 及标准 Swagger 2.0。
2. **Apifox 在线同步（Phase 2）**：配置项目 ID + 只读 Access Token（加密存于 `instance/keys/`），一键拉取最新 OpenAPI JSON。

### 5.2 标准化与版本 Diff 规则（全部由代码确定性计算）
- **目录树提取**：优先读取 Apifox 扩展字段 `x-apifox-folder`，缺失时回退到 OpenAPI `tags[0]`。
- **必填字段展开**：递归解析 `$ref`，把请求体/Query 的必填字段拍平成 `["userId", "items[].skuId", "amount"]` 存入 `endpoints.required_fields`，弱模型无需自己解析复杂 `$ref`。
- **增量 Diff**：按 `(method, path)` 对比上一快照，自动标记：
  - `added`：新增接口；
  - `modified`：必填参数增删、字段类型变化、枚举值变化；
  - `removed`：已下线接口（提示关联用例需核查）。
- **静态覆盖率映射**：通过 AST 扫描用例调用的 API/Service 路径，或人工/AI 绑定 `linked_endpoints`，在页面直接列出 **“本次变更中尚未被用例覆盖的接口清单”**。

---

## 6. 造数与非 Case 脚本中心（Recipe 规范）

解决日常“业务流兼职造数 + 独立工具脚本难以复用”的痛点。所有造数脚本、清理脚本、探测脚本统一注册为 YAML Recipe：

### 6.1 Recipe YAML 示例（`.qaw/recipes/vonci_funded_user.yaml`）

```yaml
id: vonci-create-funded-user
name: 造一个已开户并入金的测试用户
category: seed                     # seed | cleanup | probe | flow
description: 自动完成注册、KYC、两级审核开户，并按渠道降级顺序完成测试环境入金。
exec_type: python_script           # python_script | pytest_nodeid | python_callable
entrypoint: scripts/vonci/ensure_funded_user.py
allowed_envs: ["test"]
is_dangerous: false

params:
  - name: amount
    label: 入金金额 (USDT)
    type: number
    default: 100
    required: true
    min: 1
    max: 100000
  - name: channel_order
    label: 充值渠道优先顺序
    type: array
    default: ["vx", "zfb"]
    enum: ["vx", "zfb", "bsc_dev"]
    description: 造数前置容错：优先走第一个可用渠道，失败自动降级。
  - name: need_kyc
    label: 是否自动通过 KYC
    type: boolean
    default: true

output:
  format: json_stdout_last_line    # 约定脚本最后一行打印 JSON，如 {"mobile":"...","user_id":123}
  expose_fields:
    - key: mobile
      label: 手机号
    - key: user_id
      label: 用户 ID
    - key: trade_account_id
      label: 交易账户 ID
    - key: actual_channel
      label: 实际入金渠道
```

### 6.2 双端复用效果
- **Web 端（测试人员）**：根据 `params` 自动生成中文表单（数字框、多选下拉、开关），填完点“运行”，下方实时滚动日志，结束后高亮展示 `expose_fields` 带一键复制按钮。
- **Agent 端（CLI / MCP）**：暴露 `list_recipes` 和 `run_recipe(recipe_id, env, params)`，入参先过 Pydantic 校验，不允许越过 `allowed_envs`。

> **关于业务降级场景的工程约定**：
> - **造数前置容错**（如上述 `channel_order: ["vx", "zfb"]`）：封装进具名 Recipe 或 Service 方法，明确标注为造数工具，AI 只调用不自己手写降级分支。
> - **验证降级功能本身**：拆为独立线性用例（1. 主渠道正常走主渠道；2. 主渠道不可用时显式断言降级到备渠道），严禁在断言用例里静默降级吞异常。

---

## 7. 抗弱模型的无代码生成流水线（状态机 + 模板 + 门禁）

测试人员在页面或对话中提出“给这个接口补 3 条用例”时，系统强制按以下确定性状态机推进，**任何能力的 AI 都不允许绕过状态机直接写最终测试代码**：

```mermaid
stateDiagram-v2
    [*] --> editing: 1. AI 查接口契约 + 能力目录，提交 Draft JSON
    editing --> editing: Pydantic 校验失败（返回精确字段错误）
    editing --> confirmed: 2. 测试人员在页面审阅/修改中文草案并点击确认
    confirmed --> rendered: 3. 确定性 Jinja2 引擎渲染为标准 Python 代码
    rendered --> gate_failed: 4. 4 道机械质量门禁任一不通过
    gate_failed --> editing: 自动带门禁报错回退给 AI 修正草案
    rendered --> gate_passed: 4 道门禁全绿
    gate_passed --> applied: 5. 展示 Unified Diff，人工点击「采纳写入仓库」
    applied --> [*]
```

### 7.1 结构化用例草案 Schema（`draft.spec_json`）

AI 只需填写这份结构化 JSON（约 15 个字段），大幅降低弱模型出错概率：

```json
{
  "target_file": "cases/vonci/client/api/content/test_agreement.py",
  "function_name": "test_service_agreement_returns_active_content",
  "title": "查询已发布的协议键应返回有效协议正文。",
  "expected": "接口返回成功，且协议键与请求一致、正文非空。",
  "notes": "仅查询线上已有只读协议，不产生写操作。",
  "markers": ["rest", "integration", "vonci", "readonly"],
  "fixtures": ["existing_user_content"],
  "setup_calls": [],
  "action_call": {
    "assign_to": "data",
    "capability": "existing_user_content.agreement",
    "args": {"key": "serviceAgreement"},
    "expect_mode": "ok"
  },
  "assertions": [
    {
      "expr": "data.agree_key == 'serviceAgreement'",
      "message": "返回的协议键必须与请求的 serviceAgreement 一致"
    },
    {
      "expr": "bool(data.content)",
      "message": "有效协议正文不能为空"
    }
  ]
}
```

### 7.2 4 道机械质量门禁（`run_quality_gates`）

代码落盘前自动按顺序执行，任一失败即阻断并输出结构化报错：
1. **静态风格门禁**：运行 `ruff check`（校验语法、未用导入、格式）。
2. **安全与反模式 AST 门禁**：扫描生成代码，拦截裸 `time.sleep`、无断言用例、空 `except: pass`、条件分支跳过断言、未登记在能力目录的非法导入。
3. **Pytest 收集门禁**：运行 `pytest <target_file> --collect-only`（挂载 `TestFramework` 时自动带 `--case-style=error --assertion-guard=error`）。
4. **单条真实试跑门禁（可选开关）**：在指定测试环境实际执行该单条用例，记录真实断言轨迹，供人工采纳前参考。

---

## 8. 统一能力与接口清单（Web / CLI / MCP）

### 8.1 MCP & CLI 窄口工具清单（17 个核心工具 + 4 个扩展工具）

以下能力由 `qaw` CLI、MCP Server 和 Phase 2 的 Web AI 助手调用同一服务层；MCP 与助手共用全部 21 个工具函数。权限标签沿用注册表：`read` 用于查询，`exec_test` 用于索引、同步和测试执行，`write_repo` 用于工作台草案与知识条目写入。正式目标仓库的写入继续走人工采纳流程；助手中模型自传 `confirmed=true` 会返回 `CONFIRMATION_REQUIRED`。

| 工具名 | 权限级别 | 功能与抗弱模型设计 |
| :--- | :--- | :--- |
| `list_projects` | `read` | 列出已挂载项目及允许环境 |
| `sync_project_index` | `exec_test` | 增量触发 AST 扫描用例与能力目录 |
| `search_cases` | `read` | 按关键词/模块/marker/失败状态检索用例语义卡片 |
| `get_case_detail` | `read` | 读取单条用例的语义卡片 + 精简源码片段 |
| `search_endpoints` | `read` | 按路径/目录/变更状态（`added`/`modified`）查接口 |
| `get_endpoint_schema` | `read` | 获取单个接口展开 `$ref` 后的精简 Schema 与必填字段 |
| `get_api_coverage_gaps` | `read` | 返回当前快照中尚未关联用例的接口；字段变更后的回归验收仍需单独确认 |
| `list_capabilities` | `read` | 查询项目已有 Service/Helper/Fixture 签名（写草案前必调） |
| `list_recipes` | `read` | 查询可用造数与工具脚本列表及其参数 Schema |
| `run_recipe` | `exec_test` | 校验入参和环境白名单后执行造数，返回结构化提取结果 |
| `run_pytest_scope` | `exec_test` | 按安全环境规则入队执行指定用例/目录/套件，返回 `run_id` |
| `get_run_result` | `read` | 读取执行摘要、失败断言与脱敏 HTTP 轨迹 |
| `submit_draft` | `write_repo` | 提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果，保存于工作台 |
| `render_and_check_draft` | `exec_test` | 触发模板渲染 + 4 道门禁检查（仅预览，不改原仓库） |
| `create_defect_draft` | `write_repo` | 基于失败 `run_id` 自动组装带证据的缺陷草稿与回归建议，保存于工作台 |
| `query_knowledge` | `read` | 查询 SQLite 跨会话知识库（环境怪癖、Flaky 结论、业务规则） |
| `save_knowledge` | `write_repo` | 新增或更新经复核的 SQLite 知识条目；`.qa/` 文件同步待实现 |
| `list_suites` | `read` | 列出指定项目的编排套件 |
| `run_suite` | `exec_test` | 按序入队执行套件，需启动 Worker，危险 Recipe 需人工确认 |
| `sync_apifox` | `exec_test` | 从 Apifox 只读导出 OpenAPI，在工作台保存快照与 Diff |
| `get_apifox_config_status` | `read` | 查询 Apifox 配置状态，仅返回 Token 掩码 |

> **关键安全红线**：MCP/CLI **故意不提供**“直接覆写仓库文件”的免审工具。`draft_service.apply_draft()` 必须由测试人员在 Web 页面点击确认，或在本地 CLI 显式带 `--approve` 交互确认后才写入目标仓库。

### 8.2 Web 控制台页面清单（FastAPI + Jinja2 + HTMX）

全站无前端打包，采用左侧固定导航 + 右侧工作区布局，实时日志采用 SSE（`EventSource`）：

1. **总览仪表盘 (`/`)**：项目切换、用例总数/通过率、最近接口变更缺口、运行中任务队列、快捷造数入口。
2. **接口契约与覆盖 (`/endpoints`)**：Apifox/OpenAPI 导入按钮、目录树、版本 Diff 高亮（新增/修改字段）、覆盖状态筛选、一键“发起补用例草案”。
3. **用例语义树 (`/cases`)**：按产品/模块树形展示中文标题、预期结果、marker、调用链与历史状态；支持关键词搜索、多选勾选后一键运行或存为编排套件。
4. **造数与工具中心 (`/recipes`)**：分类卡片展示，点开自动渲染参数表单，提交后右侧实时滚日志，结束后展示可一键复制的结果键值表。
5. **执行台与报告 (`/runs`)**：队列状态、实时日志流、单条用例断言与 HTTP 轨迹展开、一键重跑失败用例、一键导出 Markdown 测试报告。
6. **无代码草案与门禁工作台 (`/drafts`)**：查看 AI 或人工创建的中文草案表单、查看门禁 4 道检查结果、查看代码 Unified Diff、点击“采纳写入”。
7. **缺陷归因与回归 (`/defects`)**：失败用例归类、证据预览、回归清单一键触发重跑；当前自动分类为环境阻塞 / 真实缺陷，Flaky 与需求缺口的自动判断待补齐。
8. **知识库与 Playbooks (`/knowledge`)**：Markdown 卡片式维护 SQLite 经验条目，附带精简任务卡；`.qa/` 文件同步待补齐。
9. **AI 测试助手 (`/chat`，Phase 2)**：内嵌对话侧栏/全页，支持选模型（OpenAI 兼容或桥接本地 CLI）、展示每次 Tool Calling 的入参与结果、一键跳转生成的草案或运行记录。

---

## 9. 1 人本地 → 2–3 人小团队协作演进设计

无需引入重型 RBAC、Redis 或 MySQL，通过 4 个轻量机制平滑过渡：

1. **资产分层存储**：
   - **走 Git 共享**：被测测试仓库、`.qaw/project.yaml`、`.qaw/recipes/*.yaml`；`.qa/` 知识库导出文件待实现。
   - **走单机 SQLite（WAL）**：运行记录、索引缓存、任务队列、草案草稿。
2. **极简操作人标识**：无密码登录，首次打开 Web 弹窗或右上角填写昵称（存于浏览器 Cookie），所有 `runs`、`drafts`、`defects` 自动记录 `operator`。
3. **环境写操作互斥锁**：`worker.py` 在调度 `runs` 时，读取 `lock_key`（如 `vonci:test:write`）。只读任务可并发，同一环境的写/造数任务自动串行排队，避免 2–3 人同时跑导致测试账号数据打架。
4. **内网单机部署**：Phase 3 只需把 `uvicorn --host 0.0.0.0 --port 8800` 跑在团队共享测试机（或某人电脑），配合 `--operator-required` 开关即可 3 人同时访问。

---

## 10. 分阶段研发实施计划与验收标准（交给初级研发按表推进）

### Phase 1：单人止痛 MVP + 通用挂载 + CLI/MCP（预计 2~3 周）

| 序号 | 模块与任务 | 具体交付物 | 验收标准（DoD） |
| :--- | :--- | :--- | :--- |
| **1.1** | 数据库与项目骨架 | `qaw/db/`、`qaw/models/`、`pyproject.toml` | 单条命令初始化 `instance/qaw.sqlite`，WAL 模式生效，单元测试覆盖所有表 CRUD |
| **1.2** | 通用 Pytest 适配器 + AST 扫描器 | `generic_pytest.py` + `catalog_service.py` | 指向任意 pytest 仓库能增量提取中文标题、预期结果、marker、调用链与断言；500 文件全量扫描 < 5s，增量 < 0.5s |
| **1.3** | `TestFramework` 专属插件 | `plugins/testframework.py` | 挂载 `~/Code/TestFramework` 正确识别 Vonci/Maslow 树、`catalog.yaml`，禁止混跑双产品 |
| **1.4** | Apifox / OpenAPI 解析与 Diff | `apifox_service.py` | 导入 Apifox OpenAPI JSON 正确生成目录树、展开必填字段；导入两版文件准确输出新增/修改接口 Diff |
| **1.5** | 造数 Recipe 中心 | `recipe_service.py` + 示例 YAML | 注册至少 3 个真实造数/工具脚本，Web 自动渲染表单并执行，成功提取并展示 `output_json` |
| **1.6** | 异步执行器与 Worker | `runner_service.py` + `worker.py` | 支持勾选多条用例或 Recipe 入队，环境写锁生效，Web 端通过 SSE 看到实时日志与结构化断言结果 |
| **1.7** | Web MVP 页面 | `interfaces/web/`（首页、接口、用例树、造数、执行台） | 浏览器无刷新搜索 2k 用例、点选运行、表单造数、查看历史报告全流程跑通 |
| **1.8** | CLI 与 MCP Server | `interfaces/cli/` + `interfaces/mcp/` | 在 Claude Code / Codex / Antigravity 中挂载 `qaw-mcp`，通过对话完成“查用例 → 查接口变更 → 调造数 → 跑 pytest”全链路 |

### Phase 2：抗弱模型无代码生成 + Web AI 助手 + 缺陷闭环（预计 2~3 周）

> <span style="color:#b91c1c">2026-12-06 复查状态：2.5 的 `.qa/` 文件同步和完整缺陷分类仍待补齐；真实模型与 Apifox 成功链路待配置凭据验收。下表保留目标 DoD，当前完成度与证据见 `docs/deliveries/phase2b.md` 和 `phase2b-review.md`。</span>

| 序号 | 模块与任务 | 具体交付物 | 验收标准（DoD） |
| :--- | :--- | :--- | :--- |
| **2.1** | 能力目录索引 | `scan_capabilities` 实现 | 自动扫描 `services/`、`apis/`、`primitives/`，MCP `list_capabilities` 能精准按业务域返回已有方法签名 |
| **2.2** | 4 类模板与确定性渲染器 | `templates_code/*.j2` + `draft_service.py` | 输入 `draft.spec_json` 能 100% 确定性渲染出合规 Python 代码；单测覆盖正反例 |
| **2.3** | 4 道机械质量门禁与状态机 | `run_quality_gates` + `/drafts` 页面 | 故意提交带 `time.sleep` 或无断言的草案会被门禁拦截并返回中文报错；门禁全绿后可预览 Diff 并一键写入 |
| **2.4** | 无代码编排套件与新项目脚手架 | `suites` + `builtin_scaffold.py` + `primitives/` | 能在页面把“Recipe 造数 + 多条 pytest 用例”串成套件一键执行；能为空目录一键初始化新项目并跑通首条用例 |
| **2.5** | 缺陷归因、知识库与 Playbooks | `defect_service.py`、`knowledge_service.py`、`playbooks/` | 失败用例自动生成带 HTTP/断言证据的 Bug 草稿与 Markdown 报告；`.qa/` 知识条目可页面编辑并被 MCP 读取 |
| **2.6** | Web 内嵌 AI 助手 | `interfaces/assistant/` + `/chat` 页面 | 支持配置 OpenAI 兼容模型（Key 加密存本地），在浏览器直接聊天调用与 MCP 完全一致的工具集 |

### Phase 3：2–3 人内网共享与稳定性治理（预计 1 周）

| 序号 | 模块与任务 | 具体交付物 | 验收标准（DoD） |
| :--- | :--- | :--- | :--- |
| **3.1** | 多人标识与并发互斥 | 操作人 Cookie + Worker 写锁优化 | 3 个浏览器同时操作同一内网实例，只读任务并发、同环境写任务有序排队不报错 |
| **3.2** | Flaky 稳定性统计与旧脚本渐进重构 | `flaky_score` 计算 + `refactor_legacy_case` Playbook | 自动标记近期“失败后重跑变绿”的用例；支持对任意旧用例一键生成标准模板重构草案并走门禁审核 |
| **3.3** | 独立打包与交付文档 | 一键启动脚本 + 外部项目接入指南 | 剥离 `plugins/testframework.py` 后，在另一台干净机器挂载全新 pytest 仓库，10 分钟内完成部署并跑通 |

---

## 11. 多人并行开发拆分方案与接口契约补充

> **重要结论**：**不要直接把 Phase 1 / 2 / 3 按时间阶段分给 3 个人并行**（因为 Phase 2/3 重度依赖 Phase 1 的数据库与服务层，硬拆会导致大量等待和 Git 冲突）。  
> **正确做法**：先用 **1~2 天冻结「Phase 0 共享底座」**，然后按**垂直泳道（目录所有权完全隔离）**拆给 2~3 名初级研发并行开发，按周汇合联调。

### 11.1 先冻结 Phase 0 共享底座（并行开发前置条件，约 1~2 天）

在任何人开始写业务代码前，必须由负责人（或 AI 辅助）先提交并合并到 `main` 分支：
1. `qaw/db/schema.sql`、`qaw/db/connection.py`（12 张表建表 + WAL 连接工厂，后续严禁随意改列名）；
2. `qaw/models/*.py`（所有入参/出参 Pydantic 模型）；
3. `qaw/adapters/base.py`（`ProjectAdapter` 抽象协议 + `FakeProjectAdapter` 测试桩）；
4. `qaw/core/*_service.py` 的**空壳函数签名**（先抛 `NotImplementedError`）与统一异常类 `qaw/core/errors.py`；
5. `tests/fixtures/`（1 份脱敏的示例 Apifox OpenAPI JSON + 1 个含 5 条用例和 2 个脚本的迷你演示 pytest 仓库 `tests/fixtures/sample_repo/`）。

### 11.2 三条并行开发泳道（文件所有权严格隔离）

Phase 0 合并后，2~3 名研发按泳道并行，**每人只修改自己名下目录，禁止越界改他人文件**：

```mermaid
flowchart LR
    P0["Phase 0: 冻结底座 (1~2天)\nschema.sql + models + 抽象契约 + sample_repo"]
    P0 --> T1["泳道 A: 资产与适配引擎\nadapters/ + apifox + catalog + recipe"]
    P0 --> T2["泳道 B: 执行、门禁与AI流水线\nrunner + worker + draft + templates + defect + knowledge + assistant"]
    P0 --> T3["泳道 C: 三端交互与协作\ninterfaces/web + interfaces/cli + interfaces/mcp"]
    T1 --> M1["里程碑 1 联调 (第 2 周末)\nMVP 全链路跑通"]
    T2 --> M1
    T3 --> M1
    M1 --> M2["里程碑 2 联调 (第 4 周末)\n无代码生成 + Web AI 助手"]
    M2 --> M3["里程碑 3 收口 (第 5 周)\n多人共享 + 独立打包"]
```

| 泳道 | 推荐人数 | 独占负责目录（文件所有权） | 涵盖原 Phase 任务 | 独立验收方式（不等别人） |
| :--- | :--- | :--- | :--- | :--- |
| **泳道 A：资产解析与项目适配** | 1 人 | `qaw/adapters/`、`qaw/primitives/`、`qaw/core/project_service.py`、`apifox_service.py`、`catalog_service.py`、`recipe_service.py` | 1.2, 1.3, 1.4, 1.5, 2.1, 2.4(脚手架) | 用 `sample_repo` 和测试 OpenAPI JSON 跑通全套单测与 CLI 冒烟 |
| **泳道 B：执行队列、无代码门禁与智能层** | 1 人 | `qaw/core/runner_service.py`、`worker.py`、`draft_service.py`、`defect_service.py`、`knowledge_service.py`、`qaw/templates_code/`、`qaw/playbooks/`、`qaw/interfaces/assistant/` | 1.6, 2.2, 2.3, 2.4(套件), 2.5, 2.6, 3.1(写锁), 3.2 | 使用 `FakeProjectAdapter` 和 `sample_repo` 独立验证队列、门禁拦截、Diff 渲染和助手工具调用 |
| **泳道 C：Web 控制台、CLI 与 MCP 入口** | 1 人 | `qaw/interfaces/web/`、`qaw/interfaces/cli/`、`qaw/interfaces/mcp/` | 1.7, 1.8, 3.1(操作人 Cookie), 3.3(打包) | 初期对接 `FakeServices` / 预置 SQLite 种子数据把全部页面、HTMX 交互、SSE 流和 MCP 协议调通，联调时切换真实 Service |

> **若只有 2 人开发**：将泳道 A + B 的核心后端拆成“解析+造数”与“执行+门禁”，Web/CLI/MCP 页面由两人各自认领对应模块的路由与 HTML 模板（路由按 `routes/*.py` 和 `templates/<module>/` 分文件，天然无冲突）。

---

### 11.3 冻结的核心 Service 方法签名契约（避免联调参数对不上）

所有 Service 函数遵循统一约定：**第一个参数为 `conn: sqlite3.Connection`**，读操作只查不写，写操作由调用方或服务内部在 `with conn:` 短事务内提交；业务失败统一抛出 `qaw/core/errors.py` 中定义的 `QawError(code, message, details=None)`。

```python
# qaw/core/errors.py
class QawError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None): ...
# 标准错误码：NOT_FOUND | VALIDATION_ERROR | ENV_FORBIDDEN | GATE_FAILED | LOCK_BUSY | ADAPTER_ERROR

# 1. project_service.py
def register_project(conn, root_path: str, adapter_type: str | None = None) -> ProjectOut: ...
def list_projects(conn) -> list[ProjectOut]: ...
def get_project(conn, project_id: str) -> ProjectOut: ...

# 2. apifox_service.py
def import_openapi_file(conn, project_id: str, file_path: str, version_label: str) -> SnapshotDiffOut: ...
def search_endpoints(conn, project_id: str, *, q: str = "", folder: str = "", change_status: str = "") -> list[EndpointSummary]: ...
def get_endpoint_schema(conn, project_id: str, endpoint_id: str) -> EndpointDetail: ...
def get_coverage_gaps(conn, project_id: str, snapshot_id: str | None = None) -> list[CoverageGap]: ...

# 3. catalog_service.py
def sync_project_index(conn, project_id: str, *, full: bool = False) -> SyncIndexResult: ...
def search_cases(conn, project_id: str, *, q: str = "", module: str = "", marker: str = "", status: str = "", limit: int = 50, offset: int = 0) -> PagedCases: ...
def get_case_detail(conn, project_id: str, case_id: str) -> CaseDetail: ...
def list_capabilities(conn, project_id: str, *, q: str = "", kind: str = "") -> list[CapabilityOut]: ...

# 4. recipe_service.py
def sync_recipes(conn, project_id: str) -> int: ...
def list_recipes(conn, project_id: str, *, category: str = "") -> list[RecipeOut]: ...
def validate_recipe_params(conn, project_id: str, recipe_id: str, env: str, params: dict) -> dict: ...

# 5. runner_service.py
def enqueue_pytest_run(conn, project_id: str, *, env: str, targets: list[str], markers: str = "", operator: str = "local") -> RunOut: ...
def enqueue_recipe_run(conn, project_id: str, *, recipe_id: str, env: str, params: dict, operator: str = "local", confirmed: bool = False) -> RunOut: ...
def get_run(conn, run_id: str) -> RunDetail: ...
def list_runs(conn, project_id: str, *, limit: int = 30) -> list[RunOut]: ...
def cancel_run(conn, run_id: str) -> RunOut: ...

# 6. draft_service.py
def submit_draft(conn, project_id: str, *, draft_type: str, spec: dict, created_by: str = "local") -> DraftOut: ...
def confirm_draft(conn, draft_id: str, *, spec_patch: dict | None = None, operator: str = "local") -> DraftOut: ...
def render_and_check_draft(conn, draft_id: str, *, run_smoke: bool = False, env: str = "") -> DraftOut: ...
def apply_draft(conn, draft_id: str, *, operator: str, approved: bool = False) -> ApplyResult: ...

# 7. defect_service.py & knowledge_service.py
def create_defect_from_run(conn, project_id: str, *, run_id: str, nodeid: str, title: str = "", operator: str = "local") -> DefectOut: ...
def export_run_report_md(conn, run_id: str) -> str: ...
def query_knowledge(conn, project_id: str, *, q: str = "", topic: str = "") -> list[KnowledgeOut]: ...
def save_knowledge(conn, project_id: str, *, topic: str, title: str, content_md: str, tags: list[str], verified_by: str) -> KnowledgeOut: ...
```

---

### 11.4 核心 JSON 字段精确 Schema 约定（禁止各泳道自造字段名）

数据库中的 6 个关键 JSON 列必须严格使用以下结构，确保泳道 A/B 写入的数据能被泳道 C 直接渲染：

1. **`runs.summary_json`**（执行汇总）：
   ```json
   {"total": 12, "passed": 10, "failed": 1, "skipped": 1, "error": 0, "duration_ms": 8420}
   ```
2. **`runs.output_json`**（Recipe 造数提取结果）：
   ```json
   {"fields": [{"key": "mobile", "label": "手机号", "value": "13800001234"}], "raw": {"mobile": "13800001234"}}
   ```
3. **`run_case_results.assertions_log`**（单条用例断言轨迹）：
   ```json
   [{"expr": "data.status == 2", "passed": true, "actual": "2", "message": "入金必须到账"}]
   ```
4. **`run_case_results.http_trace_json`**（脱敏后的 HTTP 轨迹）：
   ```json
   [{"method": "POST", "url": "/api/v1/deposit", "status_code": 200, "duration_ms": 145, "req_preview": "{...}", "resp_preview": "{...}"}]
   ```
5. **`drafts.gate_report`**（4 道机械门禁结果）：
   ```json
   {
     "passed": false,
     "gates": [
       {"name": "ruff", "passed": true, "errors": []},
       {"name": "ast_guard", "passed": false, "errors": [{"line": 18, "rule": "forbid_raw_sleep", "message": "禁止在用例中直接调用 time.sleep，请改用 wait_until"}]},
       {"name": "pytest_collect", "passed": true, "errors": []},
       {"name": "smoke_run", "passed": null, "errors": []}
     ]
   }
   ```
6. **`suites.steps_json`**（无代码套件编排步骤）：
   ```json
   [
     {"order": 1, "type": "recipe", "ref": "vonci-create-funded-user", "params": {"amount": 100}, "stop_on_fail": true},
     {"order": 2, "type": "pytest", "ref": "cases/vonci/flows/api/wallet/test_withdraw.py", "params": {}, "stop_on_fail": false}
   ]
   ```

---

### 11.5 脱敏规则与安全边界（统一写在 `qaw/core/redact.py`）

所有泳道共用同一个 `redact_text()` / `redact_dict()` 工具，强制覆盖：
- **敏感键名（不区分大小写）**：`authorization`, `token`, `access_token`, `refresh_token`, `password`, `passwd`, `secret`, `api_key`, `cookie`, `set-cookie`, `private_key` → 统一替换为 `"***REDACTED***"`。
- **敏感正则**：Bearer Token、JWT（`eyJ...`）、数据库连接串中的密码段。
- **落盘红线**：模型 API Key 和 Apifox Token 绝不写入 `qaw.sqlite` 或日志，仅存于 `instance/keys/`（文件权限 `0600`），数据库中只存脱敏预览（如 `sk-...a1b2`）。

---

### 11.6 Git 并行协作与联调节奏

- **分支策略**：主干保护 `main`；每人按泳道拉特性分支（`feat/track-a-*`、`feat/track-b-*`、`feat/track-c-*`），**小步 PR（每 2~3 天合并一次）**，禁止攒两周代码一次性大合并。
- **提交规范**：每完成一个子任务即提交，使用中文摘要和 `<类型>(<范围>): <中文摘要>` 格式；类型限用 `feat`、`fix`、`test`、`docs`、`chore`，例如 `fix(适配器): 补齐业务标签解析`。
- **批次验收**：每个阶段或批次须把 Markdown 交付与验收文档提交到 `docs/deliveries/`；每次提交前运行 `.venv/bin/ruff check .` 和 `.venv/bin/pytest` 并确认通过。
- **契约变更流程**：若某条泳道确实需要修改 `schema.sql` 或 `models/*.py`，必须单独提一个极小的 `chore/contract-*` PR，经其他泳道确认合并后再各自 `rebase`。
- **PR 自动准入门禁**：每次合并前必须本地跑通 `ruff check .` 和 `pytest tests/`，确保自己泳道的单测全绿。

---

## 12. 给初级研发的编码红线（防踩坑清单）

1. **禁止在 Web 路由里直接 `subprocess.run`**：所有 pytest/脚本执行必须进 `runs` 表由 `worker.py` 异步调度，防止阻塞 FastAPI 事件循环和丢失日志。
2. **禁止拼接 shell 字符串执行命令**：全部使用 `subprocess.Popen(argv_list, shell=False)`，防止参数注入和跨平台转义问题。
3. **禁止在 SQLite 事务内执行耗时 IO**：HTTP 请求、子进程执行、大模型调用必须在事务外完成，拿到结果后再开短事务写库。
4. **所有对外输出与日志必须脱敏**：Token、Password、Authorization Header、Cookie 在入库和写日志前统一经过 `qaw/core/redact.py` 过滤。
5. **所有 MCP / Web 接口入参必须走 Pydantic 校验**：遇到非法参数统一抛出 `QawError` 并返回清晰的中文错误提示（告诉调用方/弱模型“缺什么、合法值是什么”），绝不抛原始 Python 堆栈给前端或 AI。
6. **内置静态资源离线可用**：`htmx.min.js` 和基础 CSS 直接放入 `qaw/interfaces/web/static/`，保证内网无外网环境也能正常打开。

