# QAWorkbench Phase 1 MVP 交付与验收报告

- 验收日期：2026-12-06
- 代码路径：`/Users/silent/Code/QAWorkbench`
- 真实项目：`/Users/silent/Code/TestFramework`
- 运行环境：macOS arm64，Python 3.13.11
- 本批结论：评审提出的 4 项整改已全部落地；Phase 1 完整 DoD 仍有部分项未闭合，见下方红色声明。

> <span style="color:#c00">**🔴 红色未完成项：1.1 的“所有表 CRUD”回归仍缺少 `suites`、`drafts` 两张 Phase 2 表的独立覆盖；1.5 只注册了 1 个示例 Recipe，尚未达到 3 个真实造数/工具脚本；1.7 的真实浏览器 2k 用例 E2E 尚未执行。上述项目不得在对外材料中表述为“Phase 1 全部完成”。**</span>

## 一、范围对照表

| 序号 | DoD 摘要 | 状态 | 证据或延期原因 |
| :--- | :--- | :--- | :--- |
| 1.1 | 单命令初始化数据库、WAL 生效、所有表 CRUD 有单测 | 部分完成 | `qaw init` 已实测；12 张表创建和 WAL 由 `tests/test_phase0_foundation.py` 验证；核心业务表 CRUD 分散在 A/B/C 泳道测试中。`suites`、`drafts` 属 Phase 2 能力，当前草案服务为契约桩，尚无独立 CRUD 回归。 |
| 1.2 | 通用 pytest AST 扫描，全量 `<5s`、增量 `<0.5s` | 已完成 | TestFramework 456 个文件、1495 条用例：纯 AST 全量 1419.1ms，增量 112.6ms；CLI 全链路（含 SQLite upsert）全量 1532ms、增量 449ms。 |
| 1.3 | TestFramework 专属插件，识别双产品树与 `catalog.yaml`，禁止混跑 | 已完成 | 新增 `qaw/adapters/plugins/testframework.py`，真实仓库挂载通过；Vonci/Maslow 混合目标、错误环境、整个 `cases/` 均被结构化拦截；169 个中文目录映射，无未映射用例。 |
| 1.4 | Apifox/OpenAPI 导入、目录树、必填字段与版本 Diff | 已完成 | `tests/test_lane_a_apifox.py` 覆盖 OpenAPI 3.x、Swagger 2.0、`$ref`、allOf、数组必填路径与 added/modified/removed Diff；示例接口导入生成 2 条接口。 |
| 1.5 | 至少 3 个真实造数/工具脚本，Web 表单执行并展示 `output_json` | 部分完成 | Recipe 注册、参数校验、Web 表单、Worker 执行和 `output_json` 展示链路已打通；示例 `sample-seed-order` 实测通过。仓库内只有 1 个示例 Recipe，TestFramework 的真实脚本尚未整理成 3 个可注册 Recipe。 |
| 1.6 | 统一队列、Worker、写锁、SSE 日志、结构化结果 | 已完成 | `tests/test_lane_b_runner_worker.py` 覆盖环境校验、写锁排队、Worker 执行/取消、JUnit 解析和 Recipe 输出；`tests/test_lane_c_web.py` 覆盖 SSE 响应头和日志流。 |
| 1.7 | Web MVP 五页、无刷新搜索、点选运行、造数表单、历史报告 | 部分完成 | 五个页面在真实 TestFramework 数据下均返回 200；HTMX 搜索、跑批表单、SSE、报告下载由测试客户端覆盖，真实仓库 1495 条用例可用。真实浏览器对 2k 级数据量的 E2E 与人工交互复验尚未执行。 |
| 1.8 | CLI/MCP 完成“查用例 → 查接口变更 → 调造数 → 跑 pytest”链路 | 已完成 | 新增 `qaw run pytest` CLI 入队命令；CLI 实测完成项目挂载、索引、OpenAPI 导入、Recipe 同步/执行、pytest 入队与 Worker 执行；MCP stdio 实测握手成功，17 个工具可见，`list_projects` 正常返回。外部宿主的 MCP 配置属于接入步骤，见本地指南。 |

## 二、门禁与测试结果

```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/pytest -q
54 passed, 1 warning in 5.06s
```

说明：

- `pyproject.toml` 已增加 `norecursedirs = ["tests/fixtures"]`，示例仓库中的 `test_order_create.py` 不再被工作台单测收集。
- 测试数从 55 变为 54 是排除夹具用例后的预期结果；`PytestUnknownMarkWarning` 已消失。
- 剩余 1 条 Warning 来自 `fastapi/testclient.py` 的 Starlette/httpx 弃用提示，本批未改动第三方依赖边界。

## 三、真实仓库扫描与隔离验证

### 3.1 挂载与索引

```bash
export QAW_DATA_DIR=$(mktemp -d)
.venv/bin/qaw init
.venv/bin/qaw project add ~/Code/TestFramework --adapter testframework
/usr/bin/time -p .venv/bin/qaw index sync testframework --full --json
/usr/bin/time -p .venv/bin/qaw index sync testframework --json
```

实测结果：

```json
{
  "project_id": "testframework",
  "scanned_files": 456,
  "upserted_cases": 1495,
  "removed_cases": 0,
  "upserted_capabilities": 2169,
  "duration_ms": 1532
}
real 1.71

{
  "project_id": "testframework",
  "scanned_files": 456,
  "upserted_cases": 0,
  "removed_cases": 0,
  "upserted_capabilities": 0,
  "duration_ms": 449
}
real 0.62
```

数据库落盘结果：

```text
case_items 1495
capabilities 2169
labeled_modules 169
missing_labels 0
```

### 3.2 纯 AST 性能

```bash
.venv/bin/python - <<'PY'
import time
from pathlib import Path
from qaw.adapters.plugins.testframework import TestFrameworkAdapter, default_project_config

root = Path.home() / "Code" / "TestFramework"
config = default_project_config()
adapter = TestFrameworkAdapter()

started = time.perf_counter()
cases = adapter.scan_cases(root, config, {})
full_ms = (time.perf_counter() - started) * 1000

known = {item.file_path: item.file_sha256 for item in cases}
started = time.perf_counter()
incremental = adapter.scan_cases(root, config, known)
incremental_ms = (time.perf_counter() - started) * 1000

print(len(cases), round(full_ms, 1), len(incremental), round(incremental_ms, 1))
print(len({item.module_label for item in cases}), sum(not item.module_label for item in cases))
PY
```

实测结果：

```text
cases=1495 full_ms=1419.1 incremental_cases=0 incremental_ms=112.6 labels=169 missing_labels=0
```

### 3.3 双产品隔离

```text
runner_adapter TestFrameworkAdapter
test env_flag True case_style True assertion_guard True
maslow env_flag True case_style True assertion_guard True
blocked test ENV_FORBIDDEN
blocked maslow ENV_FORBIDDEN
blocked test VALIDATION_ERROR
```

覆盖场景：

- `cases/vonci/...` 对应 `--env=test`。
- `cases/maslow/...` 对应 `--env=maslow`。
- Vonci 与 Maslow 目标同时出现时返回 `ENV_FORBIDDEN`。
- 产品与环境错配时返回 `ENV_FORBIDDEN`。
- 目标为整个 `cases/` 时返回 `VALIDATION_ERROR`。
- 命令固定追加 `--case-style=error --assertion-guard=error`，并清掉外部重复的托管参数。

## 四、CLI、Web、MCP 验收

### 4.1 CLI

示例项目链路：

```bash
export QAW_DATA_DIR=$(mktemp -d)
.venv/bin/qaw init
.venv/bin/qaw project add tests/fixtures/sample_repo --json
.venv/bin/qaw index sync sample-shop --json
.venv/bin/qaw endpoint import sample-shop tests/fixtures/sample_apifox_openapi.json --version v1 --json
.venv/bin/qaw recipe sync sample-shop --json
.venv/bin/qaw run pytest sample-shop --env test -t tests/api/order/test_order_create.py --json
.venv/bin/qaw worker --once
```

实测摘要：

```text
index sync: scanned_files=1, upserted_cases=1, upserted_capabilities=2
endpoint import: endpoint_count=2, added=2
recipe sync: synced=1
run pytest: status=queued, command_text=python3 -m pytest tests/api/order/test_order_create.py -m 'not ui and not defect'
worker: 已执行 1 个任务
run show: status=passed, total=1, passed=1, failed=0
```

Recipe 执行实测：

```text
status=passed
fields=order_id, actual_channel
raw={"order_id":"ORD-20261206-0001","amount":10.0,"actual_channel":"vx"}
```

TestFramework 入队实测命令：

```text
.venv/bin/python -m pytest cases/vonci/probes/test_banner_service_probe.py \
  -m 'not ui and not defect' --env=test --case-style=error --assertion-guard=error
```

### 4.2 Web

使用真实 TestFramework 索引库启动 `create_app(cfg, start_worker=False)`，页面响应：

```text
/ 200
/endpoints 200
/cases 200
/recipes 200
/runs 200
```

用例检索实测 `q=Banner` 返回 8 条，首条 `module_label=运营 Banner`，用例标题为中文，证明目录映射和 AST 标题提取已进入 Web 数据层。

### 4.3 MCP

实际通过 stdio 启动 `.venv/bin/qaw-mcp` 并完成 MCP 握手：

```text
tools 17 has_list_projects True
list_projects True 1
```

另通过 MCP 工具函数实测：

```text
list_projects True ['testframework']
search_cases True 8 运营 Banner
run_pytest_scope True queued test
get_run_result True queued
```

## 五、已知限制与技术债

1. `RecipeOutputSpec.format` 仍包含 `regex`，`Worker._extract_recipe_output` 当前只实现 `json_stdout_last_line` 与 `raw`。Phase 1 将其视为明确未支持分支，Phase 2 需补齐模式字段、实现与文档口径。
2. 1.5 未达到 3 个真实 Recipe 的 DoD；TestFramework 现有脚本需要逐个确认参数、危险级别、环境白名单和最后一行 JSON 输出约定。
3. 1.7 的 Web 验收停留在 FastAPI TestClient 与 HTMX 请求层；真实浏览器对 2k 级数据量的搜索、勾选、表单与 SSE 长时间交互未执行。
4. 1.1 的 `suites`、`drafts` 表已建表，但对应服务属于 Phase 2，缺少完整 CRUD 回归。
5. TestFramework 真实业务用例未执行。该仓库用例会连接 test/maslow 环境并产生数据，本批只验证挂载、扫描、命令隔离和入队，不触碰真实业务写操作。
6. `fastapi/testclient.py` 仍产生 1 条第三方弃用 Warning，本批无新增工作台 Warning。
7. `builtin_scaffold` 适配器、`draft_service`、模板渲染、`/drafts`、Web AI 助手均属 Phase 2，当前为契约桩或未实现。
8. MCP 的 Claude Code、Codex、Antigravity 宿主接入未写入仓库；协议层已实测，宿主配置需按下方指南在客户端侧完成。

## 六、本地启动与接入指南

### 6.1 从零启动

前置条件：

- Python `>=3.11`
- `uv` 已安装
- 目标 pytest 仓库本地可读

```bash
cd /path/to/QAWorkbench
uv sync --extra dev --extra mcp

export QAW_DATA_DIR="$PWD/instance"
.venv/bin/qaw init

# 通用 pytest 仓库
.venv/bin/qaw project add /path/to/pytest-repo
.venv/bin/qaw index sync <project_id>

# TestFramework 专用仓库
.venv/bin/qaw project add ~/Code/TestFramework --adapter testframework
.venv/bin/qaw index sync testframework --full
```

启动 Web 控制台与 Worker：

```bash
.venv/bin/qaw web
.venv/bin/qaw worker
```

Web 默认地址：`http://127.0.0.1:8800`。

### 6.2 MCP 接入

在 MCP 客户端的配置中使用绝对路径：

```json
{
  "mcpServers": {
    "qaw": {
      "command": "/path/to/QAWorkbench/.venv/bin/qaw-mcp",
      "env": {
        "QAW_DATA_DIR": "/path/to/QAWorkbench/instance"
      }
    }
  }
}
```

启动后先调用 `list_projects` 获取 `project_id`，再按需使用 `search_cases`、`search_endpoints`、`run_recipe`、`run_pytest_scope` 与 `get_run_result`。

### 6.3 提交前门禁

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

门禁要求：

- `ruff` 0 警告。
- `pytest` 全绿。
- 新增 Warning 为 0；第三方既有 Warning 需在交付记录中说明。
