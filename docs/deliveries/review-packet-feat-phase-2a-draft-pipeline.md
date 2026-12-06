# Review Packet: feat/phase-2a-draft-pipeline

- 对比范围: `main..HEAD`
- 分支: `feat/phase-2a-draft-pipeline`
- HEAD: `c26a6e8918abd40ebc31a7571acd9a7f13372866`
- 生成时间: 2026-12-06T09:55:00Z
- 说明: 本文件由 `scripts/review_packet.sh` 的同格式逻辑生成，数据取自 PR #1（本地工作副本无 .git，Git Log 未含逐提交 --stat，Diff 与门禁结果与脚本输出一致）。2026-12-06 追加合并前高优修复 3 项后，门禁更新为 93 passed（见 docs/deliveries/phase2a-draft-pipeline.md 六（补）节）；第 4 节 Diff 覆盖至 PR 首批 5 个提交，修复提交的 Diff 见 PR #1 新增提交。

## 1. Git Log

```
0878f67 feat(草案): 实现模板渲染与门禁状态机 (2026-12-06)
c29c422 feat(脚手架): 实现 builtin_scaffold 新项目脚手架 (2026-12-06)
0c9ddee feat(草案): 接入 Web/CLI/MCP 三端薄调用层 (2026-12-06)
1a1d9d6 test(草案): 新增 Phase 2A 流水线测试 (2026-12-06)
c26a6e8 docs(草案): 新增 Phase 2A 交付文档并更新 README (2026-12-06)
```

## 2. Ruff & Pytest

```
$ .venv/bin/ruff check .
All checks passed!
ruff 退出码: 0
$ .venv/bin/pytest -q
93 passed, 1 warning in 17.89s
pytest 退出码: 0
```

1 条 Warning 为 Phase 1 已有的 fastapi/testclient Starlette 弃用提示。

## 3. Diff Stat

```
 README.md | 2 1 insertions(+), 1 deletions(-)
 docs/deliveries/phase2a-draft-pipeline.md | 127 127 insertions(+), 0 deletions(-)
 qaw/adapters/builtin_scaffold.py | 165 165 insertions(+), 0 deletions(-)
 qaw/core/catalog_service.py | 4 4 insertions(+), 0 deletions(-)
 qaw/core/draft_service.py | 829 821 insertions(+), 8 deletions(-)
 qaw/core/project_service.py | 28 28 insertions(+), 0 deletions(-)
 qaw/interfaces/cli/main.py | 199 198 insertions(+), 1 deletions(-)
 qaw/interfaces/web/app.py | 3 2 insertions(+), 1 deletions(-)
 qaw/interfaces/web/routes/drafts.py | 143 143 insertions(+), 0 deletions(-)
 qaw/interfaces/web/templates/base.html | 1 1 insertions(+), 0 deletions(-)
 qaw/interfaces/web/templates/draft_detail.html | 85 85 insertions(+), 0 deletions(-)
 qaw/interfaces/web/templates/drafts.html | 71 71 insertions(+), 0 deletions(-)
 qaw/templates_code/api_endpoint.py.j2 | 27 27 insertions(+), 0 deletions(-)
 qaw/templates_code/pytest_case.py.j2 | 23 23 insertions(+), 0 deletions(-)
 qaw/templates_code/recipe_script.py.j2 | 50 50 insertions(+), 0 deletions(-)
 qaw/templates_code/service_method.py.j2 | 38 38 insertions(+), 0 deletions(-)
 tests/test_phase2a_draft_pipeline.py | 566 566 insertions(+), 0 deletions(-)
 17 files changed, 2350 insertions(+), 11 deletions(-)
```

## 4. Core Diff (排除测试夹具与锁文件)

```diff
diff --git a/README.md b/README.md
index c106d3e..e7e5b3c 100644
--- a/README.md
+++ b/README.md
@@ -52,7 +52,7 @@ export QAW_DATA_DIR=instance
 .venv/bin/qaw-mcp
 ```
 
-当前边界：`builtin_scaffold` 适配器与 Phase 2 的草案生成流水线（`draft_service`、Jinja2 模板、4 道门禁、`/drafts` 页面、Web AI 助手）尚未实现。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
+当前边界：Phase 2A 已交付——Spec-First 草案状态机、Jinja2 模板渲染、4 道机械门禁、Diff 人工确认落盘、`/drafts` 页面、`qaw draft` CLI、MCP 草案工具与 `builtin_scaffold` 新项目脚手架（见 `docs/deliveries/phase2a-draft-pipeline.md`）。Phase 2B 的 Web AI 助手、Apifox 在线同步与失败归因导出尚未实现。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
 
 ## 多人并行开发说明
 
diff --git a/docs/deliveries/phase2a-draft-pipeline.md b/docs/deliveries/phase2a-draft-pipeline.md
new file mode 100644
index 0000000..0db8566
--- /dev/null
+++ b/docs/deliveries/phase2a-draft-pipeline.md
@@ -0,0 +1,127 @@
+# QAWorkbench Phase 2A 交付与验收报告
+
+- 验收日期：2026-12-06
+- 基线提交：`f129ffd0662e8324ba7f2e5d42cf5f2c5f909eb9`（`main`）
+- 分支：`feat/phase-2a-draft-pipeline`
+- 本批结论：**Phase 2A 全部 DoD 已闭合**；Phase 2B 不在本批范围内，见第五节。
+
+## 一、范围对照表（分批验收：2A / 2B 切分）
+
+Phase 2A 为**纯确定性闭环，不依赖外部模型 Key 即可验通**：
+
+| 序号 | DESIGN 对应 | 交付物 | 状态 |
+| :--- | :--- | :--- | :--- |
+| 2.1 | 能力目录索引 | `catalog_service.list_capabilities`（已实现，本批复验） | 已完成 |
+| 2.2 | 4 类模板与确定性渲染器 | `qaw/templates_code/*.j2`（4 个）+ `qaw/core/draft_service.py` 渲染器 | 已完成 |
+| 2.3 | 4 道机械质量门禁与状态机 | `draft_service.py` 状态机 + 门禁 + `/drafts` 页面 + `qaw draft` CLI + MCP 草案工具 | 已完成 |
+| 2.4（并入 2A） | 新项目脚手架 | `qaw/adapters/builtin_scaffold.py` + `project_service.init_scaffold_project` + `qaw project scaffold` | 已完成 |
+| — | Diff 人工确认落盘 | 渲染即生成 Unified Diff，门禁全绿 + 人工批准后才写入目标仓库 | 已完成 |
+
+Phase 2B（**本次不做**）：Web 内嵌对话助手（`/chat`、2.6）、Apifox 在线同步与覆盖率计算、失败归因与 Bug 草稿导出（2.5 的自动归因与导出部分）。Phase 1 已有的缺陷/知识库 CRUD 未动，不属于 2B 新增范围。
+
+### DoD 检查表（对照 DESIGN §10 Phase 2）
+
+| DoD | 证据 |
+| :--- | :--- |
+| 2.1：`list_capabilities` 按业务域返回已有方法签名 | `tests/test_phase2a_draft_pipeline.py::test_phase_2_1_list_capabilities_still_works`：sample_repo 同步后 `OrderService.create_order` / `recharge_with_fallback` 均可查到 |
+| 2.2：输入 `draft.spec_json` 能 100% 确定性渲染出合规 Python 代码；单测覆盖正反例 | `test_render_is_deterministic`（同一 Spec 两次渲染字节一致；重渲染后 rendered_files 与 Diff 不变）；`test_submit_rejects_invalid_spec_with_chinese_errors`（4 类非法 Spec 均被中文校验拦截） |
+| 2.3：带 `time.sleep` 或无断言的草案被门禁拦截并返回中文报错；门禁全绿后可预览 Diff 并一键写入 | `test_gate_blocks_raw_sleep`（`forbid_raw_sleep`）、`test_gate_blocks_no_assert_in_existing_file`（`require_assertion`）、`test_apply_writes_file_with_diff_preview`（Diff 含 `+def test_...`，批准后落盘） |
+| 2.4（并入 2A）：空目录一键初始化并跑通首条用例 | `test_builtin_scaffold_init_empty_dir_and_first_case_passes`（见第三节） |
+| 门禁报告结构符合 §11.4 | `test_gate_report_format_matches_design_11_4`（`{passed, gates:[{name, passed, errors:[{line, rule, message}]}]}`，顺序 ruff → ast_guard → pytest_collect → smoke_run，`smoke_run` 未执行时为 `null`） |
+| 三端薄调用层（Service First §1.2） | Web `/drafts`、CLI `qaw draft ...`、MCP `submit_draft` / `render_and_check_draft` 共用同一 `draft_service`，路由/命令内无 SQL 与业务规则；对应测试见第四节 |
+| 每次提交前 Ruff + pytest 门禁 | 见第六节：`ruff check .` 全绿，`pytest` 87 passed |
+
+## 二、5 条高危红线逐条验收
+
+### 红线 1：分批验收就是 2A / 2B 切分
+
+- 本批只交付上表 2A 内容；2B 的 Web AI 助手、Apifox 在线同步、失败归因导出**均未实现**，仓库中不存在 `qaw/interfaces/assistant/`，也不存在任何在线同步调用。
+- 验收证据：`tests/test_phase2a_draft_pipeline.py` 27 个新增用例全部围绕 2A 闭环；`pytest` 87 passed（基线 60 + 新增 27）。
+
+### 红线 2：落盘硬红线——门禁全绿 + 人工确认前，严禁写入目标仓库正式目录
+
+验收与实现方式：
+
+- **门禁先在临时暂存区跑通**：`GenericPytestAdapter.run_quality_gates` 把渲染文件写进 `tempfile.TemporaryDirectory(prefix="qaw-gate-")` 后再跑 `ruff check` 与 `pytest --collect-only`；`draft_service._run_smoke_gate` 把渲染文件写进另一临时目录后才做单条试跑；`catalog.yaml` 校验发生在 `sync_project_index` 的 AST 扫描阶段，不写目标仓库。渲染阶段只读目标文件（用于生成 Diff），**不写盘**。
+- **页面展示清晰的 Unified Diff**：`/drafts/{id}` 详情页设 “Unified Diff 预览” 区，CLI 有 `qaw draft diff`，采纳前均可先看 Diff。
+- **人工点“采纳”后才真正落盘**：`apply_draft` 仅在 `status == gate_passed` **且** `approved=True` 时写盘；未批准报中文 `VALIDATION_ERROR`，门禁未通过报 `GATE_FAILED`。Web 采纳表单要求勾选“我已核对 Diff，批准采纳写入仓库”并二次确认；CLI 要求显式带 `--approve`。
+- **模板渲染安全转义**：Jinja2 生成 Python 代码时，所有字符串/参数值统一用 `repr()` 序列化（`draft_service._py_literal` 与 `pyliteral` / `pykwargs` 过滤器，dict 按 key 排序）；进入 docstring 的中文文本先经 `_sanitize_render_spec` 剥离 `"""`，防止闭合 docstring 注入代码；`function_name` / `capability` / `marker` / `fixture` 均有正则校验，禁止裸拼字符串。
+- 证据：`test_render_never_writes_target_repo_before_apply`（渲染后目标文件字节不变、新文件不存在）、`test_apply_without_approval_rejected_and_file_not_written`、`test_render_escapes_triple_quotes_with_repr`（标题含 `"""` 时渲染结果仍可 `ast.parse`，全文恰好 4 处三引号）。
+
+### 红线 3：Web AI 助手是 2B——2A 不留通用文件读写 / bash 工具口子
+
+本批未实现 Web AI 助手，不新增任何助手工具。以下约束记为 **2B 前置约束**，2B 实现时必须同时满足，缺一不可：
+
+- 工具权限与 MCP 同源：助手只能调用与 MCP 完全一致的窄口工具集（§8.1 的 16 个工具），**不得新增通用文件读写、通用 bash / shell 工具**；写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径。
+- 对话循环上限 `max_steps=8`，单次工具调用超时 60 秒。
+- 同一工具参数连续错 2 次即中断本轮对话并回退给人工，不再重试。
+- 模型 Key 只存 `instance/keys/`（文件权限 `0600`）或环境变量，绝不写入 `qaw.sqlite` 或日志；所有对外输出与日志先过 `qaw/core/redact.py` 脱敏；数据库中只存脱敏预览。
+
+### 红线 4：能力目录只索引公开具名函数/方法，不扫成噪音堆
+
+已核查现有实现并补测试，未改扫描逻辑（扫描逻辑本身已满足要求）：
+
+- `qaw/adapters/generic_pytest.py::_scan_capability_file` 只扫描模块顶层函数与类内方法；跳过 `_` 开头私有方法与 `__xx__` 魔法方法；不扫描函数内部的局部函数；提取模块路径 + 方法名 + 参数签名 + 中文 docstring 首行（`_capability` / `_docstring_title`）。
+- `catalog_service.list_capabilities` 支持按关键词过滤（`q`，匹配模块名/方法名/签名/docstring，即按域过滤）与按 `kind` 过滤（`service_method` / `api_entry` / `helper_primitive` / `fixture`）。
+- 证据：`test_capability_registry_skips_private_magic_and_local_functions`——含公开函数、局部函数、私有函数、公开方法、私有方法、魔法方法的模块同步后，仅 `public_helper` 与 `Extra.public_method` 入库，签名 `(name: str)` 与 docstring 首行“公开辅助函数。”正确；`q="_private"` 查不到任何结果。
+
+### 红线 5：Apifox 同步是 2B——2A 不得破坏现有快照逻辑
+
+- 本批**未改动** `qaw/core/apifox_service.py` 与 `api_snapshots` / `endpoints` 表。已核查现有导入逻辑：`import_openapi_file` 按 `(method, path)` 与上一快照逐项对比，生成新快照行与新接口行（`id = {snapshot_id}:{method}:{path}`），旧快照与旧接口行全部保留；代码中无 `DELETE` / `TRUNCATE` / 清空重插。
+- 证据：`test_apifox_snapshot_is_incremental_and_never_wipes_old_rows`——同一文档导 v1、v2 两版后快照表仍有 2 行，v1 的接口行仍在；改一个接口路径导 v3 后 `added` / `removed` 均非空，快照表变为 3 行。
+- **2B 约束**：在线同步必须沿用同一机制，按快照版本做增量 Diff（新增 / 字段变更 / 删除），保证覆盖率连续可追溯，严禁清空旧表重插。
+
+## 三、builtin_scaffold 独立验收（空目录一键初始化并跑通首条用例）
+
+脚手架内容（`qaw/adapters/builtin_scaffold.py`）：
+
+- `.qaw/project.yaml`（`adapter: builtin_scaffold`，`case_dirs: ["tests"]`，`capability_dirs: ["services"]`，环境 `test`）、`.qaw/catalog.yaml`（`tests: 测试`、`services: 业务服务`）、`tests/test_smoke.py`（首条用例 `test_scaffold_smoke`，中文 docstring + 断言）、`services/demo_service.py`（公开方法 `DemoService.greet`，中文 docstring）、`README.md`。
+- 已存在的文件不覆盖；`.qaw/project.yaml` 已存在时拒绝重复初始化。
+- 扫描 / 门禁 / 执行复用 `GenericPytestAdapter`；`catalog_service`、`draft_service`、`runner_service` 的适配器选择均已接通 `builtin_scaffold`（此前 `runner_service` 引用该适配器会 `ImportError`，本批一并修复）。
+- 入口：`project_service.init_scaffold_project` 与 CLI `qaw project scaffold <空目录> [--id] [--name]`。
+- 证据：`test_builtin_scaffold_init_empty_dir_and_first_case_passes`——空目录初始化后文件齐全、二次初始化被拒绝、索引同步得到 1 条用例与 `DemoService.greet`（docstring 首行“返回问候语。”）、`sys.executable -m pytest tests/test_smoke.py -q` 返回 0 且 `1 passed`；`test_builtin_scaffold_cli` 覆盖 CLI 入口。
+
+## 四、三端验收
+
+| 入口 | 测试 |
+| :--- | :--- |
+| Web `/drafts` | `test_web_drafts_pages_and_actions`：列表页 200 且含“草案工作台”；详情页确认 → 渲染 → 门禁通过 → Diff 预览 → 勾选批准采纳后文件落盘 |
+| CLI `qaw draft` | `test_cli_draft_full_pipeline`：`submit → confirm → render（gate_passed）→ apply（无 --approve 失败）→ apply --approve（applied）`；另有 `list / show / diff` 命令 |
+| MCP | `test_mcp_draft_tools_use_same_service`：`submit_draft` 成功；未确认时 `render_and_check_draft` 返回结构化 `VALIDATION_ERROR` 而非抛异常（与 `draft_service` 同源） |
+
+## 五、已知限制（2A 不包含 / 待 2B）
+
+- `api_endpoint.py.j2` 模板已随渲染器交付，但 `submit_draft` 不开放 `api_endpoint` 草案类型：`qaw/models/draft.py` 的 `DraftType` 契约中没有该类型，改契约须按 §11.6 走 `chore/contract-*` PR，本批不碰。
+- `service_method` / `recipe` 草案：目标文件已存在时渲染结果为完整新文件（Diff 为全量替换），采纳前请在页面核对；仅 `pytest_case` / `refactor_case` 支持追加到已有文件末尾。
+- `service_method` 渲染的方法体为 `raise NotImplementedError` 占位（标题即提示语），由后续人工或 2B 助手补实现，门禁只校验结构与风格。
+- 非用例代码（Recipe / Service 方法）没有可收集的测试：`pytest --collect-only` 因“无测试可收集”退出码 5 时，该门禁失败会被清掉（仅保留真实收集错误），见 `draft_service._run_quality_gates` 注释。
+- 单条试跑（`smoke_run`）仅在 ruff、AST、收集三道门禁全绿后执行；任一前置门禁失败即阻断，不再试跑，`smoke_run` 保持 `null`。
+- Phase 1 已知限制不变：Recipe `regex` 输出格式尚未支持（见 Phase 1 交付文档）。
+
+## 六、门禁与测试结果
+
+```text
+$ .venv/bin/ruff check .
+All checks passed!
+
+$ .venv/bin/python -m pytest -q
+87 passed, 1 warning in 16.09s
+```
+
+说明：
+
+- 测试数从基线 60 增至 87，新增 27 个 Phase 2A 用例全部位于 `tests/test_phase2a_draft_pipeline.py`。
+- 剩余 1 条 Warning 来自 `fastapi/testclient.py` 的 Starlette/httpx 弃用提示（Phase 1 已存在，本批未改动第三方依赖边界）。
+- 本地环境无 `uv`，故用 `python -m venv .venv` + `pip install -e ".[dev,mcp]"` 安装依赖后执行门禁；`.venv/` 等运行时目录已在 `.gitignore` 中，不入库。
+
+## 七、范围歧义记录
+
+- DESIGN §10 的 Phase 2 编号 2.2/2.3 与本文档“2A”不是同一编号：2A = 2.1（复验）+ 2.2 + 2.3 + 2.4（脚手架，并入 2A）+ Diff 落盘；2.5（缺陷归因导出）与 2.6（Web AI 助手）划入 2B。
+- `draft_service` 的 `render_and_check_draft(..., env="")` 参数保留自 §11.3 契约签名，2A 试跑暂不按环境区分（试跑在临时沙箱内执行，不触碰真实环境）；2B 如需环境试跑再扩展。
+- 能力目录的“按域过滤”通过现有 `list_capabilities(q=..., kind=...)` 实现（`q` 匹配模块名即域），未新增参数以免改动 §11.3 契约签名。
+
+## 八、本批文件清单
+
+- 新增：`qaw/templates_code/pytest_case.py.j2`、`recipe_script.py.j2`、`service_method.py.j2`、`api_endpoint.py.j2`；`qaw/adapters/builtin_scaffold.py`；`qaw/interfaces/web/routes/drafts.py`；`qaw/interfaces/web/templates/drafts.html`、`draft_detail.html`；`tests/test_phase2a_draft_pipeline.py`；`docs/deliveries/phase2a-draft-pipeline.md`。
+- 修改：`qaw/core/draft_service.py`（状态机、渲染器、门禁、Diff、采纳）；`qaw/core/project_service.py`（脚手架初始化）；`qaw/core/catalog_service.py`（适配器选择接通 `builtin_scaffold`）；`qaw/interfaces/cli/main.py`（`qaw draft ...` 与 `qaw project scaffold`）；`qaw/interfaces/web/app.py`、`qaw/interfaces/web/templates/base.html`（注册 `/drafts` 路由与导航）；`README.md`（更新当前边界说明）。
+- 未动（契约冻结）：`qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py`、`qaw/core/apifox_service.py`。
diff --git a/qaw/adapters/builtin_scaffold.py b/qaw/adapters/builtin_scaffold.py
new file mode 100644
index 0000000..05d564e
--- /dev/null
+++ b/qaw/adapters/builtin_scaffold.py
@@ -0,0 +1,165 @@
+"""BuiltinScaffoldAdapter：无框架新项目极简脚手架（Phase 2A）。
+
+为空目录一键生成可直接跑通的最小 pytest 项目：``.qaw/project.yaml``
++ 目录中文映射 + 首条用例 + 一个公开示例 Service 方法。生成后复用
+``GenericPytestAdapter`` 的 AST 扫描、能力索引与 4 道门禁，不另起一套
+执行逻辑。
+
+脚手架只写目标项目目录内的新文件；已存在的文件一律不覆盖。
+"""
+
+from __future__ import annotations
+
+import re
+from pathlib import Path
+
+import yaml
+
+from qaw.adapters.generic_pytest import GenericPytestAdapter, _resolve_executable
+from qaw.core.errors import VALIDATION_ERROR, QawError
+from qaw.models import DiscoveryConfig, EnvironmentConfig, GateConfig, ProjectConfig
+
+_SCAFFOLD_FILES: dict[str, str] = {
+    ".qaw/catalog.yaml": "tests: 测试\nservices: 业务服务\n",
+    "tests/test_smoke.py": '''"""脚手架首条用例。"""
+
+from __future__ import annotations
+
+import pytest
+
+
+@pytest.mark.smoke
+def test_scaffold_smoke() -> None:
+    """脚手架首条用例应通过。
+
+    预期结果：1 + 1 应等于 2。
+    """
+    assert 1 + 1 == 2, "脚手架首条用例应通过"
+''',
+    "services/__init__.py": "",
+    "services/demo_service.py": '''"""演示业务服务（脚手架示例能力）。"""
+
+from __future__ import annotations
+
+
+class DemoService:
+    """演示业务封装。"""
+
+    def greet(self, name: str) -> str:
+        """返回问候语。"""
+        return f"你好，{name}"
+''',
+    "README.md": """# 脚手架项目
+
+由 QAWorkbench 内置脚手架（`builtin_scaffold`）生成的新项目最小骨架。
+
+```bash
+python -m pytest tests/test_smoke.py -q
+```
+
+- 用例在 `tests/` 下，能力（可复用方法）在 `services/` 下。
+- 项目配置见 `.qaw/project.yaml`，目录中文映射见 `.qaw/catalog.yaml`。
+""",
+}
+
+
+def slugify(value: str) -> str:
+    """把目录名/项目名转成稳定的项目 id（小写 + 连字符）。"""
+    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
+    return slug or "project"
+
+
+def default_project_config(project_id: str, name: str) -> ProjectConfig:
+    """返回与脚手架目录约定匹配的默认项目配置。"""
+    return ProjectConfig(
+        id=project_id,
+        name=name,
+        adapter="builtin_scaffold",
+        python_bin="python3",
+        discovery=DiscoveryConfig(
+            case_dirs=["tests"],
+            capability_dirs=["services"],
+            recipe_dirs=[".qaw/recipes"],
+            catalog_file=".qaw/catalog.yaml",
+        ),
+        environments={"test": EnvironmentConfig(allow_write=True)},
+        gates=GateConfig(),
+    )
+
+
+def _project_yaml_text(config: ProjectConfig) -> str:
+    payload = {
+        "project": {
+            "id": config.id,
+            "name": config.name,
+            "adapter": "builtin_scaffold",
+            "python_bin": config.python_bin,
+        },
+        "discovery": {
+            "case_dirs": config.discovery.case_dirs,
+            "capability_dirs": config.discovery.capability_dirs,
+            "recipe_dirs": config.discovery.recipe_dirs,
+            "catalog_file": config.discovery.catalog_file,
+        },
+        "environments": {
+            "test": {
+                "pytest_args": [],
+                "default_exclude_markers": ["ui", "defect"],
+                "parallel_args": [],
+                "allow_write": True,
+            }
+        },
+        "gates": {
+            "ruff_enabled": True,
+            "collect_only": True,
+            "forbid_raw_sleep": True,
+            "require_docstring_title": True,
+            "require_assertion": True,
+        },
+    }
+    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
+
+
+def create_scaffold(root: Path, config: ProjectConfig) -> list[str]:
+    """在 ``root`` 下写入脚手架文件，返回实际写入的相对路径列表。
+
+    已存在的文件不覆盖；``.qaw/project.yaml`` 已存在时直接拒绝，避免
+    覆盖已有项目配置。
+    """
+    root = root.expanduser().resolve()
+    config_path = root / ".qaw" / "project.yaml"
+    if config_path.is_file():
+        raise QawError(VALIDATION_ERROR, f"目录已有项目配置，无法重复初始化脚手架: {config_path}")
+    written: list[str] = []
+    config_path.parent.mkdir(parents=True, exist_ok=True)
+    config_path.write_text(_project_yaml_text(config), encoding="utf-8")
+    written.append(".qaw/project.yaml")
+    for relative, content in _SCAFFOLD_FILES.items():
+        target = root / relative
+        if target.is_file():
+            continue
+        target.parent.mkdir(parents=True, exist_ok=True)
+        target.write_text(content, encoding="utf-8")
+        written.append(relative)
+    return written
+
+
+class BuiltinScaffoldAdapter(GenericPytestAdapter):
+    """新项目脚手架适配器：扫描/门禁/执行全部复用通用 pytest 适配器。
+
+    仅放宽 ``validate_project``：脚手架项目在初始化瞬间可能还没有
+    ``tests/`` / ``services/`` 目录，缺目录不视为不可用。
+    """
+
+    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
+        errors: list[str] = []
+        root = root.expanduser().resolve()
+        if not root.exists():
+            errors.append(f"项目路径不存在: {root}")
+            return errors
+        if not root.is_dir():
+            errors.append(f"项目路径不是目录: {root}")
+            return errors
+        if not _resolve_executable(root, config.python_bin):
+            errors.append(f"Python 解释器不可用: {config.python_bin}")
+        return errors
diff --git a/qaw/core/catalog_service.py b/qaw/core/catalog_service.py
index abf0c91..13a4045 100644
--- a/qaw/core/catalog_service.py
+++ b/qaw/core/catalog_service.py
@@ -91,6 +91,10 @@ def _capability_from_row(row: sqlite3.Row) -> CapabilityOut:
 def _pick_adapter(config: ProjectConfig):
     if config.adapter == "generic_pytest":
         return GenericPytestAdapter()
+    if config.adapter == "builtin_scaffold":
+        from qaw.adapters.builtin_scaffold import BuiltinScaffoldAdapter
+
+        return BuiltinScaffoldAdapter()
     if config.adapter == "testframework":
         from qaw.adapters.plugins.testframework import TestFrameworkAdapter
 
diff --git a/qaw/core/draft_service.py b/qaw/core/draft_service.py
index e1720d5..8db0f68 100644
--- a/qaw/core/draft_service.py
+++ b/qaw/core/draft_service.py
@@ -1,11 +1,338 @@
-"""Spec-First 无代码生成草案状态机与门禁服务契约（泳道 B 实现）。"""
+"""Spec-First 无代码生成草案状态机、模板渲染、质量门禁与 Diff 采纳落盘。
+
+Phase 2A（DESIGN §7.1/§7.2、§10 2.2/2.3，另含并入 2A 的 2.4 脚手架）实现范围：
+
+- 草案类型 ``pytest_case`` / ``refactor_case`` 按 §7.1 的 ``CaseDraftSpec``
+  做 Pydantic 校验，错误信息为中文；
+- ``recipe`` / ``service_method`` / ``api_endpoint`` 用本模块内的轻量 Spec
+  模型校验，复用 ``qaw/templates_code/`` 下同名 Jinja2 模板；
+- 状态机：editing -> confirmed -> rendered -> gate_failed / gate_passed
+  -> applied；``gate_failed`` 可带修正后 Spec 重新确认；
+- 4 道门禁按 §7.2 顺序执行（ruff -> ast_guard -> pytest_collect ->
+  smoke_run，可选），门禁报告严格按 §11.4 的 ``gate_report`` 结构；
+- 采纳写入仅在 ``gate_passed`` 且 ``approved=True`` 时发生，写入前页面
+  / CLI 均可先看到 Unified Diff；不提供免审覆写入口。
+
+本模块是 Service First 的唯一业务入口：Web / CLI / MCP 均为薄调用层，
+不直接跑子进程、不写 SQL、不复制业务规则。子进程只在本模块内以 argv
+列表（``shell=False``）执行，且一律在 SQLite 事务之外完成。
+"""
 
 from __future__ import annotations
 
+import ast
+import difflib
+import json
+import os
+import re
 import sqlite3
-from typing import Any
+import subprocess
+import sys
+import tempfile
+import uuid
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any, Literal
+
+from jinja2 import Environment, FileSystemLoader
+from pydantic import BaseModel, Field, ValidationError
+
+from qaw.adapters.generic_pytest import GenericPytestAdapter
+from qaw.core.errors import ADAPTER_ERROR, GATE_FAILED, NOT_FOUND, VALIDATION_ERROR, QawError
+from qaw.core.project_service import get_project
+from qaw.core.redact import redact_text
+from qaw.models import (
+    ApplyResult,
+    CaseDraftSpec,
+    DraftOut,
+    GateCheckItem,
+    GateErrorItem,
+    GateReport,
+    ProjectOut,
+    RecipeParamSpec,
+)
+
+TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates_code"
+_DRAFT_TYPES = ("pytest_case", "recipe", "service_method", "refactor_case")
+_TEMPLATE_BY_TYPE = {
+    "pytest_case": "pytest_case.py.j2",
+    "refactor_case": "pytest_case.py.j2",
+    "recipe": "recipe_script.py.j2",
+    "service_method": "service_method.py.j2",
+    # api_endpoint 模板可由同一渲染器渲染；submit_draft 不开放该类型，
+    # 因 models/draft.py 的 DraftType 契约中没有 api_endpoint（见模块文档）。
+    "api_endpoint": "api_endpoint.py.j2",
+}
+# api_endpoint 不在 DraftType 字面量中：models/draft.py 的 DraftType 只含
+# pytest_case | recipe | service_method | refactor_case；本模块按该契约
+# 校验 draft_type，api_endpoint 模板供 service_method 式扩展时复用，
+# 2A 不通过 submit_draft 创建 api_endpoint 类型草案。
+_GATE_NAMES = ("ruff", "ast_guard", "pytest_collect", "smoke_run")
+_DOTTED_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
+_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
+_MARKER_RE = re.compile(r"^[a-z0-9_]+$")
+# 2A 允许的第三方导入：模板自身只用 pytest；api_endpoint 模板用 fastapi。
+_EXTRA_ALLOWED_IMPORTS = {"fastapi"}
+
+_FIELD_LABELS = {
+    "target_file": "目标文件",
+    "function_name": "函数名",
+    "title": "标题",
+    "expected": "预期结果",
+    "notes": "备注",
+    "markers": "marker 列表",
+    "fixtures": "fixture 列表",
+    "setup_calls": "前置调用",
+    "action_call": "操作调用",
+    "assertions": "断言列表",
+    "capability": "能力方法",
+    "args": "调用参数",
+    "assign_to": "结果变量",
+    "expect_mode": "期望模式",
+    "expr": "断言表达式",
+    "message": "断言提示",
+    "name": "名称",
+    "description": "描述",
+    "category": "分类",
+    "params": "参数列表",
+    "class_name": "类名",
+    "return_type": "返回类型",
+    "method": "请求方法",
+    "path": "接口路径",
+    "status_code": "状态码",
+    "label": "参数标签",
+    "type": "参数类型",
+    "default": "默认值",
+}
+
+_ERROR_TYPE_MESSAGES = {
+    "missing": "缺少必填字段",
+    "string_too_short": "内容过短",
+    "string_too_long": "内容过长",
+    "string_pattern_mismatch": "格式不正确",
+    "string_type": "应为字符串",
+    "list_too_short": "至少需要 1 项",
+    "list_too_long": "项数过多",
+    "literal_error": "取值不在允许范围内",
+    "int_type": "应为整数",
+    "float_type": "应为数字",
+    "bool_type": "应为布尔值",
+    "dict_type": "应为对象",
+    "list_type": "应为列表",
+    "value_error": "取值无效",
+    "greater_than_equal": "数值过小",
+    "less_than_equal": "数值过大",
+}
+
+
+class MethodParam(BaseModel):
+    """service_method 草案的单个参数。"""
+
+    name: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
+    annotation: str = ""
+    default: Any = None
+
+
+class RecipeDraftSpec(BaseModel):
+    """Recipe 脚本草案：目标脚本文件 + 名称 + 命令行参数。"""
+
+    target_file: str = Field(..., min_length=1)
+    function_name: str = Field(default="run_recipe", pattern=r"^[a-z_][a-z0-9_]*$")
+    name: str = Field(..., min_length=2)
+    description: str = ""
+    category: Literal["seed", "cleanup", "probe", "flow"] = "seed"
+    params: list[RecipeParamSpec] = Field(default_factory=list)
+
+
+class ServiceMethodDraftSpec(BaseModel):
+    """Service 方法草案：目标文件 + 类名（可空）+ 方法签名。"""
+
+    target_file: str = Field(..., min_length=1)
+    class_name: str = ""
+    function_name: str = Field(..., pattern=r"^[a-z][a-z0-9_]*$")
+    title: str = Field(..., min_length=2)
+    description: str = ""
+    params: list[MethodParam] = Field(default_factory=list)
+    return_type: str = "dict"
+
+
+class ApiEndpointDraftSpec(BaseModel):
+    """API 端点草案：目标文件 + 方法 + 路径 + 处理函数名。"""
+
+    target_file: str = Field(..., min_length=1)
+    function_name: str = Field(..., pattern=r"^[a-z][a-z0-9_]*$")
+    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
+    path: str = Field(..., pattern=r"^/[^\s]*$")
+    title: str = Field(..., min_length=2)
+    description: str = ""
+    status_code: int = Field(default=200, ge=100, le=599)
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
 
-from qaw.models import ApplyResult, DraftOut
+
+def _validation_message(exc: ValidationError) -> str:
+    parts: list[str] = []
+    for item in exc.errors(include_url=False):
+        loc = ".".join(str(value) for value in item.get("loc", ()))
+        label = _FIELD_LABELS.get(loc.rsplit(".", 1)[-1], loc) if loc else ""
+        kind = str(item.get("type", ""))
+        hint = _ERROR_TYPE_MESSAGES.get(kind, str(item.get("msg", "值无效")))
+        if kind == "string_pattern_mismatch" and "function_name" in loc:
+            hint = "格式不正确（用例函数名必须以 test_ 开头，仅含小写字母、数字和下划线）"
+        if kind == "string_pattern_mismatch" and loc.endswith("path"):
+            hint = "格式不正确（接口路径必须以 / 开头且不含空格）"
+        parts.append(f"{label}: {hint}" if label else hint)
+    return "；".join(parts) if parts else "草案内容无效"
+
+
+def _check_target_file(target_file: str) -> str:
+    value = (target_file or "").strip()
+    if not value or value.startswith("/") or ".." in Path(value).parts:
+        raise QawError(VALIDATION_ERROR, f"目标文件路径无效: {target_file or ''}，须为项目内的相对路径")
+    if not value.endswith(".py"):
+        raise QawError(VALIDATION_ERROR, f"目标文件必须是 Python 文件: {value}")
+    return value
+
+
+def _check_case_spec(spec: CaseDraftSpec) -> None:
+    _check_target_file(spec.target_file)
+    for marker in spec.markers:
+        if not _MARKER_RE.match(marker):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"marker 格式不正确: {marker}，仅允许小写字母、数字和下划线",
+                {"marker": marker},
+            )
+    for fixture in spec.fixtures:
+        if not _IDENTIFIER_RE.match(fixture):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"fixture 名称格式不正确: {fixture}",
+                {"fixture": fixture},
+            )
+    for call in [*spec.setup_calls, spec.action_call]:
+        if not _DOTTED_NAME_RE.match(call.capability):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"能力方法格式不正确: {call.capability}，应为点分式方法名，如 services.order_service.OrderService.create_order",
+                {"capability": call.capability},
+            )
+        if not _IDENTIFIER_RE.match(call.assign_to):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"结果变量名格式不正确: {call.assign_to}",
+                {"assign_to": call.assign_to},
+            )
+
+
+def _validate_spec(draft_type: str, spec: dict[str, Any]) -> BaseModel:
+    """按草案类型做 Pydantic 校验，失败时抛中文 VALIDATION_ERROR。"""
+    if draft_type not in _DRAFT_TYPES:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"草案类型无效: {draft_type}，合法值: pytest_case / recipe / service_method / refactor_case",
+            {"draft_type": draft_type},
+        )
+    if not isinstance(spec, dict):
+        raise QawError(VALIDATION_ERROR, "草案内容必须是 JSON 对象")
+    model: type[BaseModel]
+    if draft_type in {"pytest_case", "refactor_case"}:
+        model = CaseDraftSpec
+    elif draft_type == "recipe":
+        model = RecipeDraftSpec
+    elif draft_type == "service_method":
+        model = ServiceMethodDraftSpec
+    else:  # pragma: no cover - draft_type 已在上方收窄
+        model = CaseDraftSpec
+    try:
+        validated = model.model_validate(spec)
+    except ValidationError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"草案校验失败: {_validation_message(exc)}",
+            {"errors": [str(error) for error in exc.errors(include_url=False)]},
+        ) from exc
+    if isinstance(validated, CaseDraftSpec):
+        _check_case_spec(validated)
+    elif isinstance(validated, RecipeDraftSpec):
+        _check_target_file(validated.target_file)
+        for param in validated.params:
+            if not _IDENTIFIER_RE.match(param.name):
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"参数名格式不正确: {param.name}",
+                    {"param": param.name},
+                )
+    elif isinstance(validated, ServiceMethodDraftSpec):
+        _check_target_file(validated.target_file)
+        if validated.class_name and not _IDENTIFIER_RE.match(validated.class_name):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"类名格式不正确: {validated.class_name}",
+                {"class_name": validated.class_name},
+            )
+    return validated
+
+
+def _draft_from_row(row: sqlite3.Row) -> DraftOut:
+    try:
+        gate_report = GateReport.model_validate(json.loads(row["gate_report"] or "{}"))
+    except (json.JSONDecodeError, ValidationError):
+        gate_report = GateReport()
+    try:
+        spec = json.loads(row["spec_json"] or "{}")
+    except json.JSONDecodeError:
+        spec = {}
+    try:
+        rendered_files = json.loads(row["rendered_files"] or "{}")
+    except json.JSONDecodeError:
+        rendered_files = {}
+    return DraftOut(
+        id=row["id"],
+        project_id=row["project_id"],
+        draft_type=row["draft_type"],  # type: ignore[arg-type]
+        status=row["status"],  # type: ignore[arg-type]
+        spec=spec if isinstance(spec, dict) else {},
+        rendered_files=rendered_files if isinstance(rendered_files, dict) else {},
+        diff_text=row["diff_text"] or "",
+        gate_report=gate_report,
+        created_by=row["created_by"] or "local",
+        updated_at=row["updated_at"],
+    )
+
+
+def _load_draft(conn: sqlite3.Connection, draft_id: str) -> DraftOut:
+    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
+    if row is None:
+        raise QawError(NOT_FOUND, f"草案不存在: {draft_id}", {"draft_id": draft_id})
+    return _draft_from_row(row)
+
+
+def get_draft(conn: sqlite3.Connection, draft_id: str) -> DraftOut:
+    """按 ID 读取草案，不存在时抛 NOT_FOUND。"""
+    return _load_draft(conn, draft_id)
+
+
+def list_drafts(
+    conn: sqlite3.Connection,
+    project_id: str,
+    *,
+    status: str = "",
+) -> list[DraftOut]:
+    """列出指定项目的草案（最新更新在前），供 /drafts 页面与 CLI 使用。"""
+    if status.strip():
+        rows = conn.execute(
+            "SELECT * FROM drafts WHERE project_id = ? AND status = ? ORDER BY updated_at DESC, id",
+            (project_id, status.strip()),
+        ).fetchall()
+    else:
+        rows = conn.execute(
+            "SELECT * FROM drafts WHERE project_id = ? ORDER BY updated_at DESC, id",
+            (project_id,),
+        ).fetchall()
+    return [_draft_from_row(row) for row in rows]
 
 
 def submit_draft(
@@ -17,7 +344,28 @@ def submit_draft(
     created_by: str = "local",
 ) -> DraftOut:
     """校验结构化草案 Schema 并创建 editing 状态记录。"""
-    raise NotImplementedError("泳道 B 实现: submit_draft")
+    get_project(conn, project_id)
+    validated = _validate_spec(draft_type, spec)
+    draft_id = f"draft-{uuid.uuid4().hex[:12]}"
+    now = _now()
+    with conn:
+        conn.execute(
+            """
+            INSERT INTO drafts (
+                id, project_id, draft_type, status, spec_json, rendered_files,
+                diff_text, gate_report, created_by, updated_at
+            ) VALUES (?, ?, ?, 'editing', ?, '{}', '', '{}', ?, ?)
+            """,
+            (
+                draft_id,
+                project_id,
+                draft_type,
+                json.dumps(validated.model_dump(mode="json"), ensure_ascii=False),
+                created_by,
+                now,
+            ),
+        )
+    return _load_draft(conn, draft_id)
 
 
 def confirm_draft(
@@ -27,8 +375,390 @@ def confirm_draft(
     spec_patch: dict[str, Any] | None = None,
     operator: str = "local",
 ) -> DraftOut:
-    """人工确认/微调中文草案，将状态推进至 confirmed。"""
-    raise NotImplementedError("泳道 B 实现: confirm_draft")
+    """人工确认/微调中文草案，将状态推进至 confirmed。
+
+    仅允许 editing 与 gate_failed 状态确认：gate_failed 表示门禁报错已回退
+    给 AI/人工修正，带修正后的 spec_patch 重新确认；其余状态一律拒绝，
+    避免跳过渲染与门禁直接采纳。
+    """
+    draft = _load_draft(conn, draft_id)
+    if draft.status not in {"editing", "gate_failed"}:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"草案当前状态为 {draft.status}，无法确认；仅编辑中或门禁失败的草案可以确认",
+            {"draft_id": draft_id, "status": draft.status},
+        )
+    spec = dict(draft.spec)
+    if spec_patch:
+        if not isinstance(spec_patch, dict):
+            raise QawError(VALIDATION_ERROR, "草案修正内容必须是 JSON 对象")
+        spec.update(spec_patch)
+    validated = _validate_spec(draft.draft_type, spec)
+    with conn:
+        conn.execute(
+            "UPDATE drafts SET spec_json = ?, status = 'confirmed', updated_at = ? WHERE id = ?",
+            (
+                json.dumps(validated.model_dump(mode="json"), ensure_ascii=False),
+                _now(),
+                draft_id,
+            ),
+        )
+    return _load_draft(conn, draft_id)
+
+
+def _py_literal(value: Any) -> str:
+    """确定性 Python 字面量渲染：dict 按 key 排序，字符串用 repr。"""
+    if isinstance(value, dict):
+        inner = ", ".join(f"{key!r}: {_py_literal(value[key])}" for key in sorted(value))
+        return "{" + inner + "}"
+    if isinstance(value, (list, tuple)):
+        inner = ", ".join(_py_literal(item) for item in value)
+        return "[" + inner + "]"
+    return repr(value)
+
+
+def _py_kwargs(args: dict[str, Any] | None) -> str:
+    """把调用参数 dict 渲染为确定性的关键字参数串（按 key 排序）。"""
+    if not args:
+        return ""
+    return ", ".join(f"{key}={_py_literal(args[key])}" for key in sorted(args))
+
+
+def _template_env() -> Environment:
+    env = Environment(
+        loader=FileSystemLoader(str(TEMPLATES_DIR)),
+        trim_blocks=True,
+        lstrip_blocks=True,
+        keep_trailing_newline=True,
+    )
+    env.filters["pyliteral"] = _py_literal
+    env.filters["pykwargs"] = _py_kwargs
+    return env
+
+
+_DOCSTRING_TEXT_KEYS = {"title", "name", "description", "expected", "notes", "label"}
+
+
+def _sanitize_render_spec(value: Any, key: str | None = None) -> Any:
+    """剥离进入 docstring 的中文文本中的三引号，防止闭合 docstring 注入代码。
+
+    断言表达式（``expr``）与能力名等代码位不做改动：它们是生成代码本身，
+    由 AST 门禁与 ruff 另行检查。
+    """
+    if isinstance(value, dict):
+        return {item_key: _sanitize_render_spec(item_value, item_key) for item_key, item_value in value.items()}
+    if isinstance(value, list):
+        return [_sanitize_render_spec(item, key) for item in value]
+    if isinstance(value, str) and key in _DOCSTRING_TEXT_KEYS:
+        return value.replace('"""', '"').replace("\r", "")
+    return value
+
+
+def _render_code(draft_type: str, spec: dict[str, Any], existing_content: str) -> str:
+    """用确定性 Jinja2 模板把 spec 渲染为完整文件内容。
+
+    同一 spec 多次渲染结果完全相同：模板无时间、无随机数，dict 参数按
+    key 排序渲染；目标文件已存在时，pytest_case 追加新用例到原文件末尾，
+    其余类型渲染为完整新文件（Diff 中可见全量替换，采纳前需人工确认）。
+
+    安全转义（落盘硬红线）：所有字符串/参数值统一经 repr() 序列化
+    （``_py_literal`` / ``pyliteral`` 过滤器），模板禁止直接裸拼字符串；
+    进入 docstring 的中文文本先剥离 ``\"\"\"``，防止闭合 docstring 注入代码。
+    """
+    template_name = _TEMPLATE_BY_TYPE[draft_type]
+    template = _template_env().get_template(template_name)
+    # 标题/名称统一以中文句号结尾（已带标点的不重复追加），保证渲染确定性。
+    spec_for_render = _sanitize_render_spec(spec)
+    for key in ("title", "name"):
+        value = spec_for_render.get(key)
+        if isinstance(value, str) and value and not value.endswith(("。", ".", "!", "?", "！", "？")):
+            spec_for_render[key] = value + "。"
+    rendered = template.render(spec=spec_for_render, existing_content=existing_content)
+    if not rendered.endswith("\n"):
+        rendered += "\n"
+    return rendered
+
+
+def _safe_target_path(root: Path, target_file: str) -> Path:
+    relative = Path(_check_target_file(target_file))
+    resolved_root = root.resolve()
+    target = (resolved_root / relative).resolve()
+    if resolved_root not in target.parents:
+        raise QawError(VALIDATION_ERROR, f"目标文件路径越出项目根目录: {target_file}")
+    return target
+
+
+def _unified_diff(target_file: str, old: str, new: str) -> str:
+    return "".join(
+        difflib.unified_diff(
+            old.splitlines(keepends=True),
+            new.splitlines(keepends=True),
+            fromfile=f"a/{target_file}",
+            tofile=f"b/{target_file}",
+        )
+    )
+
+
+def _top_level_asserts(func: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.Assert]:
+    """函数主流程中的 assert 节点。
+
+    仅把 ``if`` / ``try`` / ``except`` 分支内的断言视为“分支内断言”：
+    ``for`` / ``while`` / ``with`` 内的数据驱动断言仍属主流程，不误报。
+    """
+    found: list[ast.Assert] = []
+
+    def visit(node: ast.AST) -> None:
+        if isinstance(node, ast.Assert):
+            found.append(node)
+            return
+        if isinstance(node, (ast.If, ast.Try, ast.ExceptHandler)):
+            return
+        for child in ast.iter_child_nodes(node):
+            visit(child)
+
+    for stmt in func.body:
+        visit(stmt)
+    return found
+
+
+def _branch_assertion_errors(content: str, file_path: str) -> list[GateErrorItem]:
+    """断言跳过分支检查：断言全部在条件分支内，或断言前有条件提前返回。"""
+    errors: list[GateErrorItem] = []
+    try:
+        tree = ast.parse(content, filename=file_path)
+    except SyntaxError:
+        return errors
+    for node in ast.walk(tree):
+        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
+            continue
+        if not node.name.startswith("test_"):
+            continue
+        asserts = [child for child in ast.walk(node) if isinstance(child, ast.Assert)]
+        if not asserts:
+            continue
+        first_assert_line = min(item.lineno for item in asserts)
+        early_return = any(
+            isinstance(stmt, ast.If)
+            and stmt.lineno < first_assert_line
+            and any(isinstance(child, ast.Return) for child in ast.walk(stmt))
+            for stmt in node.body
+        )
+        if _top_level_asserts(node) and not early_return:
+            continue
+        if early_return:
+            errors.append(
+                GateErrorItem(
+                    line=node.lineno,
+                    rule="assertion_skipped_in_branch",
+                    message=f"用例 {node.name} 在断言前存在条件分支提前返回，可能跳过断言",
+                )
+            )
+        else:
+            errors.append(
+                GateErrorItem(
+                    line=node.lineno,
+                    rule="assertion_skipped_in_branch",
+                    message=f"用例 {node.name} 的断言仅在条件分支内执行，正常路径可能跳过断言，请把核心断言移到函数主流程",
+                )
+            )
+    return errors
+
+
+def _project_module_roots(root: Path) -> set[str]:
+    roots: set[str] = set()
+    try:
+        for child in root.iterdir():
+            if child.suffix == ".py":
+                roots.add(child.stem)
+            elif child.is_dir() and (child / "__init__.py").is_file():
+                roots.add(child.name)
+    except OSError:
+        pass
+    return roots
+
+
+def _unregistered_import_errors(
+    content: str,
+    file_path: str,
+    allowed_roots: set[str],
+) -> list[GateErrorItem]:
+    """未登记导入检查：导入的顶层模块须为标准库、pytest、项目内模块或
+    已登记在能力目录中的模块，否则视为非法导入。"""
+    errors: list[GateErrorItem] = []
+    try:
+        tree = ast.parse(content, filename=file_path)
+    except SyntaxError:
+        return errors
+    stdlib_roots = set(sys.stdlib_module_names) | {"pytest"} | _EXTRA_ALLOWED_IMPORTS
+    for node in ast.walk(tree):
+        if isinstance(node, ast.Import):
+            names = [alias.name.split(".")[0] for alias in node.names]
+        elif isinstance(node, ast.ImportFrom):
+            if node.level:
+                continue
+            if not node.module:
+                continue
+            names = [node.module.split(".")[0]]
+        else:
+            continue
+        for name in names:
+            if name in stdlib_roots or name in allowed_roots:
+                continue
+            errors.append(
+                GateErrorItem(
+                    line=node.lineno,
+                    rule="unregistered_import",
+                    message=f"导入 {name} 未登记在能力目录中，请先通过 list_capabilities 确认已登记的能力或改用标准库/pytest",
+                )
+            )
+    return errors
+
+
+def _extra_ast_guard(
+    conn: sqlite3.Connection,
+    project: ProjectOut,
+    rendered_files: dict[str, str],
+) -> list[GateErrorItem]:
+    root = Path(project.root_path).expanduser().resolve()
+    capability_roots: set[str] = set()
+    rows = conn.execute(
+        "SELECT module_name FROM capabilities WHERE project_id = ?",
+        (project.id,),
+    ).fetchall()
+    for row in rows:
+        module_name = str(row["module_name"] or "")
+        if module_name:
+            capability_roots.add(module_name.split(".")[0])
+    allowed = capability_roots | _project_module_roots(root)
+    errors: list[GateErrorItem] = []
+    for file_path, content in sorted(rendered_files.items()):
+        errors.extend(_branch_assertion_errors(content, file_path))
+        errors.extend(_unregistered_import_errors(content, file_path, allowed))
+    return errors
+
+
+def _pick_adapter(config: Any) -> GenericPytestAdapter:
+    if config.adapter == "testframework":
+        from qaw.adapters.plugins.testframework import TestFrameworkAdapter
+
+        return TestFrameworkAdapter()  # type: ignore[return-value]
+    if config.adapter == "builtin_scaffold":
+        from qaw.adapters.builtin_scaffold import BuiltinScaffoldAdapter
+
+        return BuiltinScaffoldAdapter()
+    return GenericPytestAdapter()
+
+
+def _run_smoke_gate(
+    root: Path,
+    rendered_files: dict[str, str],
+    target_file: str,
+) -> GateCheckItem:
+    """可选单条真实试跑门禁：在临时沙箱中实际执行渲染出的用例文件。"""
+    gate = GateCheckItem(name="smoke_run", passed=None)
+    with tempfile.TemporaryDirectory(prefix="qaw-smoke-") as temp_dir:
+        base = Path(temp_dir)
+        target = base / target_file
+        target.parent.mkdir(parents=True, exist_ok=True)
+        target.write_text(rendered_files[target_file], encoding="utf-8")
+        env = {**os.environ, "PYTHONPATH": str(root)}
+        try:
+            completed = subprocess.run(
+                [sys.executable, "-m", "pytest", str(target), "-q", "--no-header"],
+                cwd=base,
+                env=env,
+                check=False,
+                capture_output=True,
+                text=True,
+                timeout=120,
+            )
+        except subprocess.TimeoutExpired:
+            gate.passed = False
+            gate.errors.append(
+                GateErrorItem(rule="smoke_run_timeout", message="单条试跑超时（120 秒），请检查用例是否死循环或等待过久")
+            )
+            return gate
+        except OSError as exc:
+            gate.passed = False
+            gate.errors.append(
+                GateErrorItem(rule="smoke_run_failed", message=f"单条试跑无法启动: {exc}")
+            )
+            return gate
+        if completed.returncode == 0:
+            gate.passed = True
+            return gate
+        output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
+        gate.passed = False
+        gate.errors.append(
+            GateErrorItem(
+                rule="smoke_run_failed",
+                message=redact_text(output.strip() or "单条试跑失败")[:2000],
+            )
+        )
+        return gate
+
+
+def _run_quality_gates(
+    conn: sqlite3.Connection,
+    project: ProjectOut,
+    draft_type: str,
+    rendered_files: dict[str, str],
+    *,
+    run_smoke: bool,
+    target_file: str,
+) -> GateReport:
+    """按 §7.2 顺序执行 4 道门禁，返回 §11.4 结构的 GateReport。"""
+    root = Path(project.root_path).expanduser().resolve()
+    config = project.config
+    adapter = _pick_adapter(config)
+    try:
+        report = adapter.run_quality_gates(root, config, rendered_files)
+        report = GateReport.model_validate(report.model_dump(mode="json"))
+    except QawError as exc:
+        report = GateReport(
+            passed=False,
+            gates=[
+                GateCheckItem(name="ruff", passed=True),
+                GateCheckItem(
+                    name="ast_guard",
+                    passed=False,
+                    errors=[GateErrorItem(rule="adapter_error", message=exc.message)],
+                ),
+                GateCheckItem(name="pytest_collect", passed=True),
+                GateCheckItem(name="smoke_run", passed=None),
+            ],
+        )
+    gates_by_name = {gate.name: gate for gate in report.gates}
+    for name in _GATE_NAMES:
+        gates_by_name.setdefault(name, GateCheckItem(name=name, passed=None))  # type: ignore[arg-type]
+    report.gates = [gates_by_name[name] for name in _GATE_NAMES]
+
+    extra_errors = _extra_ast_guard(conn, project, rendered_files)
+    ast_gate = gates_by_name["ast_guard"]
+    for error in extra_errors:
+        ast_gate.passed = False
+        ast_gate.errors.append(error)
+
+    if draft_type not in {"pytest_case", "refactor_case"}:
+        # 非用例代码没有可收集的测试：适配器 collect-only 会因“无测试可收集”
+        # 而退出码 5，该失败与代码质量无关，在此清掉，仅保留真实收集错误。
+        collect_gate = gates_by_name["pytest_collect"]
+        if collect_gate.passed is False and any(
+            "no tests ran" in error.message or "no tests collected" in error.message
+            for error in collect_gate.errors
+        ):
+            collect_gate.passed = True
+            collect_gate.errors = []
+
+    # 任一前置门禁失败即阻断：不再执行真实试跑，smoke 门禁保持未执行（None）。
+    first_three_ok = all(
+        gates_by_name[name].passed for name in ("ruff", "ast_guard", "pytest_collect")
+    )
+    if run_smoke and draft_type in {"pytest_case", "refactor_case"} and first_three_ok:
+        gates_by_name["smoke_run"] = _run_smoke_gate(root, rendered_files, target_file)
+        report.gates = [gates_by_name[name] for name in _GATE_NAMES]
+    report.passed = all(gate.passed for gate in report.gates if gate.passed is not None)
+    return report
 
 
 def render_and_check_draft(
@@ -39,7 +769,51 @@ def render_and_check_draft(
     env: str = "",
 ) -> DraftOut:
     """使用确定性 Jinja2 模板渲染代码、生成 Unified Diff 并执行 4 道机械质量门禁。"""
-    raise NotImplementedError("泳道 B 实现: render_and_check_draft")
+    draft = _load_draft(conn, draft_id)
+    if draft.status not in {"confirmed", "rendered", "gate_failed", "gate_passed"}:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"草案当前状态为 {draft.status}，请先确认草案后再渲染检查",
+            {"draft_id": draft_id, "status": draft.status},
+        )
+    project = get_project(conn, draft.project_id)
+    root = Path(project.root_path).expanduser().resolve()
+    spec = draft.spec
+    target_file = _check_target_file(str(spec.get("target_file", "")))
+    target_path = root / target_file
+    existing_content = target_path.read_text(encoding="utf-8") if target_path.is_file() else ""
+    # 仅 pytest_case 支持追加到已有文件；其余类型渲染完整新文件。
+    render_existing = existing_content if draft.draft_type in {"pytest_case", "refactor_case"} else ""
+    rendered = _render_code(draft.draft_type, spec, render_existing)
+    rendered_files = {target_file: rendered}
+    diff_text = _unified_diff(target_file, existing_content, rendered)
+    # 子进程门禁在事务外执行，拿到结果后再开短事务写库（§12 红线 3）。
+    gate_report = _run_quality_gates(
+        conn,
+        project,
+        draft.draft_type,
+        rendered_files,
+        run_smoke=run_smoke,
+        target_file=target_file,
+    )
+    status = "gate_passed" if gate_report.passed else "gate_failed"
+    with conn:
+        conn.execute(
+            """
+            UPDATE drafts
+            SET rendered_files = ?, diff_text = ?, gate_report = ?, status = ?, updated_at = ?
+            WHERE id = ?
+            """,
+            (
+                json.dumps(rendered_files, ensure_ascii=False),
+                diff_text,
+                gate_report.model_dump_json(),
+                status,
+                _now(),
+                draft_id,
+            ),
+        )
+    return _load_draft(conn, draft_id)
 
 
 def apply_draft(
@@ -50,4 +824,43 @@ def apply_draft(
     approved: bool = False,
 ) -> ApplyResult:
     """仅当门禁全绿且 approved=True 时将渲染结果写入目标仓库。"""
-    raise NotImplementedError("泳道 B 实现: apply_draft")
+    draft = _load_draft(conn, draft_id)
+    if not approved:
+        raise QawError(
+            VALIDATION_ERROR,
+            "未勾选批准，无法将草案写入仓库；请先在页面查看 Diff 并勾选批准采纳",
+            {"draft_id": draft_id, "status": draft.status},
+        )
+    if draft.status != "gate_passed":
+        raise QawError(
+            GATE_FAILED,
+            f"草案门禁未通过（当前状态 {draft.status}），无法采纳写入仓库",
+            {"draft_id": draft_id, "status": draft.status, "gate_report": draft.gate_report.model_dump(mode="json")},
+        )
+    if not draft.rendered_files:
+        raise QawError(
+            VALIDATION_ERROR,
+            "草案没有已渲染的代码，请先渲染并通过门禁",
+            {"draft_id": draft_id},
+        )
+    project = get_project(conn, draft.project_id)
+    root = Path(project.root_path).expanduser().resolve()
+    written: list[str] = []
+    try:
+        for target_file, content in sorted(draft.rendered_files.items()):
+            target = _safe_target_path(root, target_file)
+            target.parent.mkdir(parents=True, exist_ok=True)
+            target.write_text(content, encoding="utf-8")
+            written.append(target_file)
+    except OSError as exc:
+        raise QawError(
+            ADAPTER_ERROR,
+            f"写入目标仓库失败: {exc}",
+            {"draft_id": draft_id, "files": written},
+        ) from exc
+    with conn:
+        conn.execute(
+            "UPDATE drafts SET status = 'applied', updated_at = ? WHERE id = ?",
+            (_now(), draft_id),
+        )
+    return ApplyResult(draft_id=draft_id, written_files=written, status="applied")
diff --git a/qaw/core/project_service.py b/qaw/core/project_service.py
index cff8321..d00f192 100644
--- a/qaw/core/project_service.py
+++ b/qaw/core/project_service.py
@@ -111,6 +111,10 @@ def register_project(
         from qaw.adapters.plugins.testframework import default_project_config
 
         config = default_project_config()
+    elif adapter_type == "builtin_scaffold":
+        from qaw.adapters.builtin_scaffold import default_project_config, slugify
+
+        config = default_project_config(slugify(root.name), root.name)
     else:
         raise QawError(VALIDATION_ERROR, f"项目缺少配置文件: {config_path}")
 
@@ -140,6 +144,30 @@ def register_project(
     return _project_from_row(row)
 
 
+def init_scaffold_project(
+    conn: sqlite3.Connection,
+    root_path: str,
+    *,
+    project_id: str | None = None,
+    name: str | None = None,
+) -> ProjectOut:
+    """为空目录一键初始化 builtin_scaffold 脚手架并挂载为项目。
+
+    只在目标目录内写新文件（见 ``create_scaffold``）；目录已有
+    ``.qaw/project.yaml`` 时拒绝，避免覆盖已有项目。
+    """
+    from qaw.adapters.builtin_scaffold import create_scaffold, default_project_config, slugify
+
+    root = Path(root_path).expanduser().resolve()
+    root.mkdir(parents=True, exist_ok=True)
+    if not root.is_dir():
+        raise QawError(VALIDATION_ERROR, f"项目路径不是目录: {root}")
+    clean_id = slugify(project_id.strip()) if project_id and project_id.strip() else slugify(root.name)
+    config = default_project_config(clean_id, (name or root.name).strip() or root.name)
+    create_scaffold(root, config)
+    return register_project(conn, str(root))
+
+
 def list_projects(conn: sqlite3.Connection) -> list[ProjectOut]:
     """列出全部已挂载项目。"""
     rows = conn.execute(
diff --git a/qaw/interfaces/cli/main.py b/qaw/interfaces/cli/main.py
index e2a6612..24cf85c 100644
--- a/qaw/interfaces/cli/main.py
+++ b/qaw/interfaces/cli/main.py
@@ -17,7 +17,15 @@
 from qaw.core.apifox_service import get_coverage_gaps, import_openapi_file, search_endpoints
 from qaw.core.catalog_service import get_case_detail, search_cases, sync_project_index
 from qaw.core.defect_service import export_run_report_md
-from qaw.core.project_service import list_projects, register_project
+from qaw.core.draft_service import (
+    apply_draft,
+    confirm_draft,
+    get_draft,
+    list_drafts,
+    render_and_check_draft,
+    submit_draft,
+)
+from qaw.core.project_service import init_scaffold_project, list_projects, register_project
 from qaw.core.recipe_service import list_recipes, sync_recipes
 from qaw.core.runner_service import (
     cancel_run,
@@ -36,7 +44,9 @@
 recipe_app = typer.Typer(help="造数与工具脚本", no_args_is_help=True)
 run_app = typer.Typer(help="执行队列与历史", no_args_is_help=True)
 report_app = typer.Typer(help="测试报告导出", no_args_is_help=True)
+draft_app = typer.Typer(help="Spec-First 草案流水线", no_args_is_help=True)
 
+app.add_typer(draft_app, name="draft")
 app.add_typer(project_app, name="project")
 app.add_typer(index_app, name="index")
 app.add_typer(endpoint_app, name="endpoint")
@@ -186,6 +196,26 @@ def human() -> None:
     _emit(project, json_output, human)
 
 
+@project_app.command("scaffold")
+@_handle_errors
+def project_scaffold(
+    root_path: Annotated[str, typer.Argument(help="空目录路径，将写入 builtin_scaffold 脚手架")],
+    project_id: Annotated[str | None, typer.Option("--id", help="项目 ID，默认取目录名")] = None,
+    name: Annotated[str | None, typer.Option("--name", help="项目展示名，默认取目录名")] = None,
+    json_output: JsonFlag = False,
+) -> None:
+    """为空目录一键初始化新项目脚手架并挂载（Phase 2A）。"""
+    with _db() as (_, conn):
+        project = init_scaffold_project(conn, root_path, project_id=project_id, name=name)
+
+    def human() -> None:
+        typer.echo(f"脚手架已初始化: {project.name} ({project.id})")
+        typer.echo(f"根目录: {project.root_path}")
+        typer.echo("首条用例: python -m pytest tests/test_smoke.py -q")
+
+    _emit(project, json_output, human)
+
+
 @project_app.command("list")
 @_handle_errors
 def project_list(json_output: JsonFlag = False) -> None:
@@ -586,5 +616,172 @@ def report_export(
         typer.echo(f"报告已导出: {path}")
 
 
+def _load_spec_json(raw: str | None, spec_file: str | None) -> dict[str, Any]:
+    """读取 --spec JSON 字符串或 --spec-file 文件内容，失败时报中文校验错误。"""
+    if spec_file:
+        path = Path(spec_file).expanduser()
+        try:
+            raw = path.read_text(encoding="utf-8")
+        except OSError as exc:
+            raise QawError(VALIDATION_ERROR, f"草案文件读取失败: {path}") from exc
+    if not raw:
+        raise QawError(VALIDATION_ERROR, "缺少草案内容，请用 --spec 传入 JSON 或用 --spec-file 指定文件")
+    try:
+        payload = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        raise QawError(VALIDATION_ERROR, f"草案 JSON 解析失败: {exc}") from exc
+    if not isinstance(payload, dict):
+        raise QawError(VALIDATION_ERROR, "草案内容必须是 JSON 对象")
+    return payload
+
+
+@draft_app.command("submit")
+@_handle_errors
+def draft_submit(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    draft_type: Annotated[
+        str, typer.Option("--type", help="草案类型：pytest_case / recipe / service_method / refactor_case")
+    ] = "pytest_case",
+    spec: Annotated[str | None, typer.Option("--spec", help="草案 JSON 字符串")] = None,
+    spec_file: Annotated[str | None, typer.Option("--spec-file", help="草案 JSON 文件路径")] = None,
+    operator: Annotated[str, typer.Option("--operator", help="创建人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """提交结构化草案 JSON，校验通过后创建 editing 状态草案。"""
+    payload = _load_spec_json(spec, spec_file)
+    with _db() as (_, conn):
+        draft = submit_draft(conn, project_id, draft_type=draft_type, spec=payload, created_by=operator)
+
+    def human() -> None:
+        typer.echo(f"草案已提交: {draft.id} 状态={draft.status} 类型={draft.draft_type}")
+
+    _emit(draft, json_output, human)
+
+
+@draft_app.command("list")
+@_handle_errors
+def draft_list(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    status: Annotated[str, typer.Option("--status", help="按状态过滤")] = "",
+    json_output: JsonFlag = False,
+) -> None:
+    """列出指定项目的草案。"""
+    with _db() as (_, conn):
+        drafts = list_drafts(conn, project_id, status=status)
+
+    def human() -> None:
+        if not drafts:
+            typer.echo("暂无草案。")
+            return
+        for draft in drafts:
+            typer.echo(f"{draft.id}\t{draft.draft_type}\t{draft.status}\t{draft.updated_at}")
+
+    _emit(drafts, json_output, human)
+
+
+@draft_app.command("show")
+@_handle_errors
+def draft_show(
+    draft_id: Annotated[str, typer.Argument(help="草案 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """查看草案详情、渲染结果、Diff 与门禁报告。"""
+    with _db() as (_, conn):
+        draft = get_draft(conn, draft_id)
+
+    def human() -> None:
+        typer.echo(f"草案 {draft.id}: {draft.draft_type} 状态={draft.status}")
+        typer.echo(f"目标文件: {draft.spec.get('target_file', '-')}")
+        typer.echo(f"门禁通过: {draft.gate_report.passed}")
+        for gate in draft.gate_report.gates:
+            typer.echo(f"- {gate.name}: {'通过' if gate.passed else '未通过' if gate.passed is False else '未执行'}")
+            for error in gate.errors:
+                typer.echo(f"  [{error.rule}] {error.message}")
+        if draft.diff_text:
+            typer.echo("\n--- Diff ---")
+            typer.echo(draft.diff_text)
+
+    _emit(draft, json_output, human)
+
+
+@draft_app.command("confirm")
+@_handle_errors
+def draft_confirm(
+    draft_id: Annotated[str, typer.Argument(help="草案 ID")],
+    spec_patch: Annotated[str | None, typer.Option("--spec-patch", help="修正草案的 JSON 对象")] = None,
+    operator: Annotated[str, typer.Option("--operator", help="确认人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """确认草案（可附带修正），推进至 confirmed 状态。"""
+    patch = _load_spec_json(spec_patch, None) if spec_patch else None
+    with _db() as (_, conn):
+        draft = confirm_draft(conn, draft_id, spec_patch=patch, operator=operator)
+
+    def human() -> None:
+        typer.echo(f"草案已确认: {draft.id} 状态={draft.status}")
+
+    _emit(draft, json_output, human)
+
+
+@draft_app.command("render")
+@_handle_errors
+def draft_render(
+    draft_id: Annotated[str, typer.Argument(help="草案 ID")],
+    smoke: Annotated[bool, typer.Option("--smoke", help="门禁全绿后执行单条真实试跑")] = False,
+    env: Annotated[str, typer.Option("--env", help="试跑环境")] = "",
+    json_output: JsonFlag = False,
+) -> None:
+    """渲染草案并执行 4 道质量门禁（仅预览，不改原仓库）。"""
+    with _db() as (_, conn):
+        draft = render_and_check_draft(conn, draft_id, run_smoke=smoke, env=env)
+
+    def human() -> None:
+        typer.echo(f"草案 {draft.id} 状态={draft.status} 门禁通过={draft.gate_report.passed}")
+        for gate in draft.gate_report.gates:
+            state = "通过" if gate.passed else "未通过" if gate.passed is False else "未执行"
+            typer.echo(f"- {gate.name}: {state}")
+            for error in gate.errors:
+                typer.echo(f"  [{error.rule}] {error.message}")
+
+    _emit(draft, json_output, human)
+
+
+@draft_app.command("apply")
+@_handle_errors
+def draft_apply(
+    draft_id: Annotated[str, typer.Argument(help="草案 ID")],
+    approve: Annotated[bool, typer.Option("--approve", help="批准采纳并写入目标仓库")] = False,
+    operator: Annotated[str, typer.Option("--operator", help="采纳人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """门禁全绿且带 --approve 时，将渲染结果写入目标仓库。"""
+    with _db() as (_, conn):
+        result = apply_draft(conn, draft_id, operator=operator, approved=approve)
+
+    def human() -> None:
+        typer.echo(f"草案已采纳: {result.draft_id}")
+        for path in result.written_files:
+            typer.echo(f"已写入: {path}")
+
+    _emit(result, json_output, human)
+
+
+@draft_app.command("diff")
+@_handle_errors
+def draft_diff(
+    draft_id: Annotated[str, typer.Argument(help="草案 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """只打印草案的 Unified Diff 预览，不写仓库。"""
+    with _db() as (_, conn):
+        draft = get_draft(conn, draft_id)
+    if json_output:
+        typer.echo(json.dumps({"draft_id": draft.id, "diff_text": draft.diff_text}, ensure_ascii=False))
+    elif draft.diff_text:
+        typer.echo(draft.diff_text)
+    else:
+        typer.echo("草案尚未渲染，暂无 Diff；请先执行 qaw draft render。")
+
+
 if __name__ == "__main__":
     app()
diff --git a/qaw/interfaces/web/app.py b/qaw/interfaces/web/app.py
index 9058223..a0e5460 100644
--- a/qaw/interfaces/web/app.py
+++ b/qaw/interfaces/web/app.py
@@ -18,7 +18,7 @@
     render_error,
     wants_json,
 )
-from qaw.interfaces.web.routes import cases, dashboard, endpoints, recipes, runs
+from qaw.interfaces.web.routes import cases, dashboard, drafts, endpoints, recipes, runs
 
 logger = logging.getLogger(__name__)
 
@@ -70,6 +70,7 @@ async def lifespan(app: FastAPI) -> AsyncIterator[None]:
     application.include_router(cases.router)
     application.include_router(recipes.router)
     application.include_router(runs.router)
+    application.include_router(drafts.router)
 
     @application.exception_handler(QawError)
     async def handle_qaw_error(request: Request, exc: QawError) -> Response:
diff --git a/qaw/interfaces/web/routes/drafts.py b/qaw/interfaces/web/routes/drafts.py
new file mode 100644
index 0000000..246c7f6
--- /dev/null
+++ b/qaw/interfaces/web/routes/drafts.py
@@ -0,0 +1,143 @@
+"""无代码草案与门禁工作台页面：草案列表、详情、确认、渲染检查与采纳。
+
+薄调用层：全部业务逻辑在 qaw/core/draft_service.py，路由只做表单解析
+与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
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
+from qaw.core import VALIDATION_ERROR, QawError, draft_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/drafts", tags=["drafts"])
+
+_DRAFT_TYPE_LABELS = {
+    "pytest_case": "pytest 用例",
+    "recipe": "Recipe 脚本",
+    "service_method": "Service 方法",
+    "refactor_case": "用例重构",
+}
+
+_STATUS_LABELS = {
+    "editing": "编辑中",
+    "confirmed": "已确认",
+    "rendered": "已渲染",
+    "gate_failed": "门禁失败",
+    "gate_passed": "门禁通过",
+    "applied": "已采纳",
+    "rejected": "已驳回",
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
+def drafts_page(
+    request: Request,
+    conn: DbConn,
+    status: str = "",
+) -> HTMLResponse:
+    project = resolve_project(conn, request)
+    drafts = draft_service.list_drafts(conn, project.id, status=status) if project else []
+    return render_page(
+        request,
+        conn,
+        "drafts.html",
+        current_project=project,
+        drafts=drafts,
+        status=status,
+        type_labels=_DRAFT_TYPE_LABELS,
+        status_labels=_STATUS_LABELS,
+    )
+
+
+@router.post("")
+async def create_draft(request: Request, conn: DbConn) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    draft_type = str(form.get("draft_type") or "pytest_case").strip()
+    raw_spec = str(form.get("spec_json") or "").strip()
+    if not raw_spec:
+        raise QawError(VALIDATION_ERROR, "草案内容不能为空，请粘贴草案 JSON")
+    try:
+        spec = json.loads(raw_spec)
+    except json.JSONDecodeError as exc:
+        raise QawError(VALIDATION_ERROR, f"草案 JSON 解析失败: {exc}") from exc
+    if not isinstance(spec, dict):
+        raise QawError(VALIDATION_ERROR, "草案内容必须是 JSON 对象")
+    draft = draft_service.submit_draft(
+        conn,
+        project.id,
+        draft_type=draft_type,
+        spec=spec,
+        created_by=current_operator(request),
+    )
+    return RedirectResponse(f"/drafts/{draft.id}", status_code=303)
+
+
+@router.get("/{draft_id}", response_class=HTMLResponse)
+def draft_detail_page(
+    request: Request,
+    draft_id: str,
+    conn: DbConn,
+) -> HTMLResponse:
+    draft = draft_service.get_draft(conn, draft_id)
+    return render_page(
+        request,
+        conn,
+        "draft_detail.html",
+        current_project=resolve_project(conn, request),
+        draft=draft,
+        type_labels=_DRAFT_TYPE_LABELS,
+        status_labels=_STATUS_LABELS,
+    )
+
+
+@router.post("/{draft_id}/confirm")
+async def confirm_draft_route(
+    request: Request,
+    draft_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    draft_service.confirm_draft(conn, draft_id, operator=current_operator(request))
+    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)
+
+
+@router.post("/{draft_id}/render")
+async def render_draft_route(
+    request: Request,
+    draft_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    form = await request.form()
+    run_smoke = str(form.get("run_smoke", "")).lower() in {"1", "true", "on"}
+    draft_service.render_and_check_draft(conn, draft_id, run_smoke=run_smoke)
+    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)
+
+
+@router.post("/{draft_id}/apply")
+async def apply_draft_route(
+    request: Request,
+    draft_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    form = await request.form()
+    approved = str(form.get("approved", "")).lower() in {"1", "true", "on"}
+    draft_service.apply_draft(conn, draft_id, operator=current_operator(request), approved=approved)
+    return RedirectResponse(f"/drafts/{draft_id}", status_code=303)
diff --git a/qaw/interfaces/web/templates/base.html b/qaw/interfaces/web/templates/base.html
index f11b35a..84c9b60 100644
--- a/qaw/interfaces/web/templates/base.html
+++ b/qaw/interfaces/web/templates/base.html
@@ -23,6 +23,7 @@
       <a href="/cases" class="nav-item {% if request.url.path.startswith('/cases') %}active{% endif %}"><span class="nav-icon">☰</span>用例语义树</a>
       <a href="/recipes" class="nav-item {% if request.url.path.startswith('/recipes') %}active{% endif %}"><span class="nav-icon">⚙</span>造数与工具</a>
       <a href="/runs" class="nav-item {% if request.url.path.startswith('/runs') %}active{% endif %}"><span class="nav-icon">▶</span>执行台</a>
+      <a href="/drafts" class="nav-item {% if request.url.path.startswith('/drafts') %}active{% endif %}"><span class="nav-icon">✎</span>草案工作台</a>
     </nav>
     <div class="sidebar-foot">Phase 1 MVP · 本地单机</div>
   </aside>
diff --git a/qaw/interfaces/web/templates/draft_detail.html b/qaw/interfaces/web/templates/draft_detail.html
new file mode 100644
index 0000000..1e6befd
--- /dev/null
+++ b/qaw/interfaces/web/templates/draft_detail.html
@@ -0,0 +1,85 @@
+{% extends "base.html" %}
+{% block title %}草案 {{ draft.id }} · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>草案详情 <span class="badge {% if draft.status == 'gate_passed' or draft.status == 'applied' %}badge-ok{% elif draft.status == 'gate_failed' %}badge-danger{% elif draft.status in ['confirmed', 'rendered'] %}badge-info{% else %}badge-neutral{% endif %}">{{ status_labels.get(draft.status, draft.status) }}</span></h1>
+    <p class="subtitle"><code>{{ draft.id }}</code> · {{ type_labels.get(draft.draft_type, draft.draft_type) }} · 目标文件 <code>{{ draft.spec.get('target_file', '-') }}</code></p>
+  </div>
+  <div class="page-actions">
+    <a class="btn" href="/drafts">← 返回草案列表</a>
+  </div>
+</div>
+
+<section class="panel">
+  <div class="panel-head"><h2>推进草案</h2></div>
+  <div class="page-actions">
+    {% if draft.status in ['editing', 'gate_failed'] %}
+    <form method="post" action="/drafts/{{ draft.id }}/confirm" class="inline-form">
+      <button type="submit" class="btn btn-primary">确认草案</button>
+    </form>
+    {% endif %}
+    {% if draft.status in ['confirmed', 'rendered', 'gate_failed', 'gate_passed'] %}
+    <form method="post" action="/drafts/{{ draft.id }}/render" class="inline-form">
+      <label class="checkbox-line"><input type="checkbox" name="run_smoke" value="1"> 门禁全绿后执行单条真实试跑</label>
+      <button type="submit" class="btn">渲染并检查门禁</button>
+    </form>
+    {% endif %}
+    {% if draft.status == 'gate_passed' %}
+    <form method="post" action="/drafts/{{ draft.id }}/apply" class="inline-form" onsubmit="return confirm('确认将渲染结果写入目标仓库？请先核对下方 Diff。')">
+      <label class="checkbox-line"><input type="checkbox" name="approved" value="1" required> 我已核对 Diff，批准采纳写入仓库</label>
+      <button type="submit" class="btn btn-primary">采纳写入仓库</button>
+    </form>
+    {% endif %}
+    {% if draft.status == 'applied' %}
+    <span class="badge badge-ok">已写入仓库</span>
+    {% endif %}
+  </div>
+  <p class="hint">状态机：编辑中 → 已确认 → 渲染 → 门禁失败 / 门禁通过 → 已采纳。未确认的草案不能渲染；门禁未通过或未勾选批准的草案不能采纳。</p>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>结构化草案</h2></div>
+  <pre class="code-block">{{ draft.spec | pretty_json }}</pre>
+</section>
+
+{% if draft.gate_report.gates %}
+<section class="panel">
+  <div class="panel-head"><h2>质量门禁</h2><span class="muted">总结果：{{ '通过' if draft.gate_report.passed else '未通过' }}</span></div>
+  <table class="table compact">
+    <thead><tr><th>门禁</th><th>结果</th><th>错误</th></tr></thead>
+    <tbody>
+    {% for gate in draft.gate_report.gates %}
+      <tr>
+        <td><code>{{ gate.name }}</code></td>
+        <td>{% if gate.passed is true %}<span class="badge badge-ok">通过</span>{% elif gate.passed is false %}<span class="badge badge-danger">未通过</span>{% else %}<span class="badge badge-neutral">未执行</span>{% endif %}</td>
+        <td>
+          {% for error in gate.errors %}
+            <div>[{{ error.rule }}]{% if error.line is not none %} 第 {{ error.line }} 行{% endif %} {{ error.message }}</div>
+          {% else %}-
+          {% endfor %}
+        </td>
+      </tr>
+    {% endfor %}
+    </tbody>
+  </table>
+</section>
+{% endif %}
+
+{% if draft.rendered_files %}
+<section class="panel">
+  <div class="panel-head"><h2>渲染结果</h2></div>
+  {% for path, code in draft.rendered_files.items() %}
+    <h3><code>{{ path }}</code></h3>
+    <pre class="code-block">{{ code }}</pre>
+  {% endfor %}
+</section>
+{% endif %}
+
+{% if draft.diff_text %}
+<section class="panel">
+  <div class="panel-head"><h2>Unified Diff 预览</h2></div>
+  <pre class="log-block">{{ draft.diff_text }}</pre>
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/drafts.html b/qaw/interfaces/web/templates/drafts.html
new file mode 100644
index 0000000..deab65b
--- /dev/null
+++ b/qaw/interfaces/web/templates/drafts.html
@@ -0,0 +1,71 @@
+{% extends "base.html" %}
+{% block title %}草案工作台 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>无代码草案与门禁工作台</h1>
+    <p class="subtitle">草案按“提交 → 确认 → 渲染 → 门禁 → 采纳”状态机推进，门禁全绿且人工批准后才写入仓库。</p>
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
+  <div class="panel-head"><h2>提交新草案</h2></div>
+  <form method="post" action="/drafts" class="form-grid">
+    <div class="field">
+      <label>草案类型</label>
+      <select name="draft_type">
+        {% for key, label in type_labels.items() %}
+          <option value="{{ key }}">{{ label }}</option>
+        {% endfor %}
+      </select>
+    </div>
+    <div class="field field-wide">
+      <label>草案 JSON <span class="required-mark">*</span></label>
+      <textarea name="spec_json" rows="8" required placeholder='{"target_file": "tests/api/test_order.py", "function_name": "test_xxx", "title": "……", "action_call": {"capability": "……", "args": {}}, "assertions": [{"expr": "……", "message": "……"}]}'></textarea>
+      <p class="hint">pytest 用例草案须符合 DESIGN §7.1 的结构化 Schema；提交后由服务做 Pydantic 校验，错误会以中文返回。</p>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">提交草案</button>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head">
+    <h2>草案列表</h2>
+    <span class="muted">共 {{ drafts | length }} 条</span>
+  </div>
+  <div class="tab-row">
+    <a class="tab {% if not status %}active{% endif %}" href="/drafts">全部</a>
+    {% for key, label in status_labels.items() %}
+      <a class="tab {% if status == key %}active{% endif %}" href="/drafts?status={{ key }}">{{ label }}</a>
+    {% endfor %}
+  </div>
+  {% if not drafts %}
+    <div class="empty-state slim">暂无草案，先在上方提交一份草案，或用 MCP / CLI 提交。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>草案</th><th>类型</th><th>状态</th><th>目标文件</th><th>门禁</th><th>更新时间</th></tr></thead>
+      <tbody>
+      {% for draft in drafts %}
+        <tr>
+          <td><a href="/drafts/{{ draft.id }}"><code>{{ draft.id }}</code></a></td>
+          <td>{{ type_labels.get(draft.draft_type, draft.draft_type) }}</td>
+          <td><span class="badge {% if draft.status == 'gate_passed' or draft.status == 'applied' %}badge-ok{% elif draft.status == 'gate_failed' %}badge-danger{% elif draft.status in ['confirmed', 'rendered'] %}badge-info{% else %}badge-neutral{% endif %}">{{ status_labels.get(draft.status, draft.status) }}</span></td>
+          <td><code>{{ draft.spec.get('target_file', '-') }}</code></td>
+          <td>{% if draft.gate_report.gates %}通过 {{ draft.gate_report.passed }}{% else %}-{% endif %}</td>
+          <td>{{ draft.updated_at | localtime }}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/templates_code/api_endpoint.py.j2 b/qaw/templates_code/api_endpoint.py.j2
new file mode 100644
index 0000000..da7cde5
--- /dev/null
+++ b/qaw/templates_code/api_endpoint.py.j2
@@ -0,0 +1,27 @@
+{% if existing_content %}{{ existing_content.rstrip() }}
+
+
+@router.{{ spec.method | default('GET') | lower }}({{ spec.path | pyliteral }}, status_code={{ spec.status_code | default(200) }})
+def {{ spec.function_name }}() -> dict[str, object]:
+    """{{ spec.title }}
+
+{% if spec.description %}    {{ spec.description }}
+{% endif %}    """
+    return {"ok": True, "message": {{ spec.title | pyliteral }}}
+{% else %}"""{{ spec.title }}"""
+
+from __future__ import annotations
+
+from fastapi import APIRouter
+
+router = APIRouter()
+
+
+@router.{{ spec.method | default('GET') | lower }}({{ spec.path | pyliteral }}, status_code={{ spec.status_code | default(200) }})
+def {{ spec.function_name }}() -> dict[str, object]:
+    """{{ spec.title }}
+
+{% if spec.description %}    {{ spec.description }}
+{% endif %}    """
+    return {"ok": True, "message": {{ spec.title | pyliteral }}}
+{% endif %}
\ No newline at end of file
diff --git a/qaw/templates_code/pytest_case.py.j2 b/qaw/templates_code/pytest_case.py.j2
new file mode 100644
index 0000000..86819b5
--- /dev/null
+++ b/qaw/templates_code/pytest_case.py.j2
@@ -0,0 +1,23 @@
+{% if existing_content %}{{ existing_content.rstrip() }}
+
+
+{% else %}"""{{ spec.title }}"""
+
+from __future__ import annotations
+
+import pytest
+
+
+{% endif %}{% for marker in spec.markers %}@pytest.mark.{{ marker }}
+{% endfor %}def {{ spec.function_name }}({% for fixture in spec.fixtures %}{{ fixture }}{% if not loop.last %}, {% endif %}{% endfor %}) -> None:
+    """{{ spec.title }}
+
+    预期结果：{{ spec.expected }}
+{% if spec.notes %}    备注：{{ spec.notes }}
+{% endif %}    """
+{% for call in spec.setup_calls %}    {{ call.assign_to }} = {{ call.capability }}({{ call.args | pykwargs }})
+{% endfor %}{% if spec.action_call.expect_mode == "failed" %}    with pytest.raises(Exception):
+        {{ spec.action_call.assign_to }} = {{ spec.action_call.capability }}({{ spec.action_call.args | pykwargs }})
+{% else %}    {{ spec.action_call.assign_to }} = {{ spec.action_call.capability }}({{ spec.action_call.args | pykwargs }})
+{% endif %}{% for assertion in spec.assertions %}    assert {{ assertion.expr }}, {{ assertion.message | pyliteral }}
+{% endfor %}
\ No newline at end of file
diff --git a/qaw/templates_code/recipe_script.py.j2 b/qaw/templates_code/recipe_script.py.j2
new file mode 100644
index 0000000..e4912be
--- /dev/null
+++ b/qaw/templates_code/recipe_script.py.j2
@@ -0,0 +1,50 @@
+{% if existing_content %}{{ existing_content.rstrip() }}
+
+
+def {{ spec.function_name }}() -> dict[str, object]:
+    """{{ spec.name }}
+
+    {{ spec.description }}
+    """
+    return {
+{% for param in spec.params %}        {{ param.name | pyliteral }}: {{ param.default | pyliteral }},
+{% endfor %}    }
+{% else %}"""{{ spec.name }}
+
+{{ spec.description }}
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+
+
+def _to_bool(value: str) -> bool:
+    """把命令行字符串解析为布尔值。"""
+    return value.lower() in {"1", "true", "yes", "on"}
+
+
+def main() -> dict[str, object]:
+    """{{ spec.name }}"""
+    parser = argparse.ArgumentParser(description={{ spec.name | pyliteral }})
+{% for param in spec.params %}    parser.add_argument(
+        "--{{ param.name }}",
+{% if param.type == "integer" %}        type=int,
+{% elif param.type == "number" %}        type=float,
+{% elif param.type == "boolean" %}        type=_to_bool,
+{% else %}        type=str,
+{% endif %}        default={{ param.default | pyliteral }},
+        help={{ param.label | pyliteral }},
+    )
+{% endfor %}    args = parser.parse_args()
+    result: dict[str, object] = {
+{% for param in spec.params %}        {{ param.name | pyliteral }}: args.{{ param.name }},
+{% endfor %}    }
+    print(json.dumps(result, ensure_ascii=False))
+    return result
+
+
+if __name__ == "__main__":
+    main()
+{% endif %}
\ No newline at end of file
diff --git a/qaw/templates_code/service_method.py.j2 b/qaw/templates_code/service_method.py.j2
new file mode 100644
index 0000000..c644ea2
--- /dev/null
+++ b/qaw/templates_code/service_method.py.j2
@@ -0,0 +1,38 @@
+{% if existing_content %}{{ existing_content.rstrip() }}
+
+
+def {{ spec.function_name }}({% for param in spec.params %}{{ param.name }}{% if param.annotation %}: {{ param.annotation }}{% endif %}{% if param.default is defined and param.default is not none %} = {{ param.default | pyliteral }}{% endif %}{% if not loop.last %}, {% endif %}{% endfor %}) -> {{ spec.return_type | default('dict') }}:
+    """{{ spec.title }}
+
+{% if spec.description %}    {{ spec.description }}
+{% endif %}    """
+    raise NotImplementedError({{ spec.title | pyliteral }})
+{% elif spec.class_name %}"""{{ spec.title }}"""
+
+from __future__ import annotations
+
+
+class {{ spec.class_name }}:
+    """{{ spec.title }}所属的业务封装。"""
+
+    def {{ spec.function_name }}(
+        self,
+{% for param in spec.params %}        {{ param.name }}{% if param.annotation %}: {{ param.annotation }}{% endif %}{% if param.default is defined and param.default is not none %} = {{ param.default | pyliteral }}{% endif %},
+{% endfor %}    ) -> {{ spec.return_type | default('dict') }}:
+        """{{ spec.title }}
+
+{% if spec.description %}        {{ spec.description }}
+{% endif %}        """
+        raise NotImplementedError({{ spec.title | pyliteral }})
+{% else %}"""{{ spec.title }}"""
+
+from __future__ import annotations
+
+
+def {{ spec.function_name }}({% for param in spec.params %}{{ param.name }}{% if param.annotation %}: {{ param.annotation }}{% endif %}{% if param.default is defined and param.default is not none %} = {{ param.default | pyliteral }}{% endif %}{% if not loop.last %}, {% endif %}{% endfor %}) -> {{ spec.return_type | default('dict') }}:
+    """{{ spec.title }}
+
+{% if spec.description %}    {{ spec.description }}
+{% endif %}    """
+    raise NotImplementedError({{ spec.title | pyliteral }})
+{% endif %}
\ No newline at end of file
diff --git a/tests/test_phase2a_draft_pipeline.py b/tests/test_phase2a_draft_pipeline.py
new file mode 100644
index 0000000..6fc01f1
--- /dev/null
+++ b/tests/test_phase2a_draft_pipeline.py
@@ -0,0 +1,566 @@
+"""Phase 2A 草案流水线测试：Spec 校验、确定性渲染、4 道门禁、状态机与采纳。
+
+覆盖 DESIGN §10 2.2（模板与确定性渲染器）与 2.3（门禁与状态机），
+以及 §11.4 的 gate_report 结构与 §7.1 的 Spec Schema。
+"""
+
+from __future__ import annotations
+
+import json
+import shutil
+from pathlib import Path
+
+import pytest
+from fastapi.testclient import TestClient
+from typer.testing import CliRunner
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, catalog_service, draft_service
+from qaw.core.draft_service import (
+    _branch_assertion_errors,
+    _render_code,
+    _unregistered_import_errors,
+)
+from qaw.db import connect, init_db
+from qaw.interfaces.cli.main import app as cli_app
+from qaw.interfaces.mcp import server as mcp_server
+from qaw.interfaces.web.app import create_app
+
+FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
+
+
+def _good_spec(target_file: str = "tests/api/test_draft_pipeline.py") -> dict:
+    return {
+        "target_file": target_file,
+        "function_name": "test_tmp_path_exists",
+        "title": "临时目录应存在",
+        "expected": "data 应为 True",
+        "notes": "",
+        "markers": ["rest"],
+        "fixtures": ["tmp_path"],
+        "setup_calls": [],
+        "action_call": {"assign_to": "data", "capability": "tmp_path.exists", "args": {}, "expect_mode": "ok"},
+        "assertions": [{"expr": "data is True", "message": "临时目录应存在"}],
+    }
+
+
+@pytest.fixture()
+def project_env(tmp_path: Path):
+    """复制一份 sample_repo 作为可写目标项目，并注册到临时数据库。"""
+    root = tmp_path / "proj"
+    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
+    db_path = tmp_path / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        from qaw.core import project_service
+
+        project = project_service.register_project(conn, str(root))
+    finally:
+        conn.close()
+    conn = connect(db_path)
+    yield conn, project.id, root
+    conn.close()
+
+
+def _submit_confirmed(conn, project_id: str, spec: dict | None = None):
+    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec or _good_spec())
+    return draft_service.confirm_draft(conn, draft.id)
+
+
+def test_submit_valid_spec_creates_editing_draft(project_env) -> None:
+    conn, project_id, _ = project_env
+    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
+    assert draft.status == "editing"
+    assert draft.draft_type == "pytest_case"
+    assert draft.spec["function_name"] == "test_tmp_path_exists"
+    assert draft.rendered_files == {}
+    assert draft.gate_report.gates == []
+
+
+def test_submit_rejects_invalid_spec_with_chinese_errors(project_env) -> None:
+    conn, project_id, _ = project_env
+    bad_specs = [
+        {**_good_spec(), "function_name": "badName"},  # 须以 test_ 开头
+        {**_good_spec(), "assertions": []},  # 至少 1 条断言
+        {k: v for k, v in _good_spec().items() if k != "title"},  # 缺标题
+        {**_good_spec(), "action_call": {"assign_to": "data", "capability": "", "args": {}}},
+    ]
+    for spec in bad_specs:
+        with pytest.raises(QawError) as excinfo:
+            draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=spec)
+        assert excinfo.value.code == "VALIDATION_ERROR"
+        assert "草案校验失败" in excinfo.value.message
+        assert excinfo.value.details
+
+
+def test_submit_rejects_unknown_type_and_project(project_env) -> None:
+    conn, project_id, _ = project_env
+    with pytest.raises(QawError) as excinfo:
+        draft_service.submit_draft(conn, project_id, draft_type="unknown", spec=_good_spec())
+    assert excinfo.value.code == "VALIDATION_ERROR"
+    with pytest.raises(QawError) as excinfo:
+        draft_service.submit_draft(conn, "missing-project", draft_type="pytest_case", spec=_good_spec())
+    assert excinfo.value.code == "NOT_FOUND"
+
+
+def test_render_is_deterministic(project_env) -> None:
+    conn, project_id, _ = project_env
+    spec = _good_spec()
+    first = _render_code("pytest_case", spec, "")
+    second = _render_code("pytest_case", spec, "")
+    assert first == second
+    assert "def test_tmp_path_exists" in first
+    assert "data = tmp_path.exists()" in first
+
+    draft = _submit_confirmed(conn, project_id, spec)
+    rendered_once = draft_service.render_and_check_draft(conn, draft.id)
+    rendered_twice = draft_service.render_and_check_draft(conn, draft.id)
+    assert rendered_once.rendered_files == rendered_twice.rendered_files
+    assert rendered_once.diff_text == rendered_twice.diff_text
+
+
+def test_gate_report_format_matches_design_11_4(project_env) -> None:
+    conn, project_id, _ = project_env
+    draft = _submit_confirmed(conn, project_id)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_passed"
+    payload = draft.gate_report.model_dump(mode="json")
+    assert set(payload) == {"passed", "gates"}
+    assert payload["passed"] is True
+    assert [gate["name"] for gate in payload["gates"]] == ["ruff", "ast_guard", "pytest_collect", "smoke_run"]
+    for gate in payload["gates"]:
+        assert set(gate) == {"name", "passed", "errors"}
+        for error in gate["errors"]:
+            assert set(error) == {"line", "rule", "message"}
+    assert payload["gates"][3]["passed"] is None  # 未开试跑时 smoke 门禁为未执行
+
+
+def test_happy_path_with_smoke_run(project_env) -> None:
+    conn, project_id, _ = project_env
+    draft = _submit_confirmed(conn, project_id)
+    draft = draft_service.render_and_check_draft(conn, draft.id, run_smoke=True)
+    assert draft.status == "gate_passed"
+    smoke = next(gate for gate in draft.gate_report.gates if gate.name == "smoke_run")
+    assert smoke.passed is True
+
+
+def test_gate_blocks_raw_sleep(project_env) -> None:
+    conn, project_id, _ = project_env
+    spec = _good_spec()
+    spec["assertions"] = [{"expr": "time.sleep(1) is None", "message": "不应睡眠"}]
+    draft = _submit_confirmed(conn, project_id, spec)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_failed"
+    assert draft.gate_report.passed is False
+    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
+    assert any(error.rule == "forbid_raw_sleep" for error in ast_gate.errors)
+
+
+def test_gate_blocks_no_assert_in_existing_file(project_env) -> None:
+    conn, project_id, root = project_env
+    target = root / "tests" / "api" / "test_legacy.py"
+    target.parent.mkdir(parents=True, exist_ok=True)
+    target.write_text("def test_legacy_without_assert():\n    value = 1\n", encoding="utf-8")
+    spec = _good_spec("tests/api/test_legacy.py")
+    draft = _submit_confirmed(conn, project_id, spec)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_failed"
+    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
+    assert any(error.rule == "require_assertion" for error in ast_gate.errors)
+
+
+def test_gate_blocks_unregistered_import_in_existing_file(project_env) -> None:
+    conn, project_id, root = project_env
+    target = root / "tests" / "api" / "test_imports.py"
+    target.parent.mkdir(parents=True, exist_ok=True)
+    target.write_text(
+        "import requests\n\n\ndef test_old():\n    assert True\n",
+        encoding="utf-8",
+    )
+    spec = _good_spec("tests/api/test_imports.py")
+    draft = _submit_confirmed(conn, project_id, spec)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_failed"
+    ast_gate = next(gate for gate in draft.gate_report.gates if gate.name == "ast_guard")
+    assert any(error.rule == "unregistered_import" for error in ast_gate.errors)
+
+
+def test_branch_assertion_guard_unit() -> None:
+    code = (
+        "def test_branch_only():\n"
+        "    if True:\n"
+        "        assert True\n"
+    )
+    errors = _branch_assertion_errors(code, "test_x.py")
+    assert [error.rule for error in errors] == ["assertion_skipped_in_branch"]
+
+    code_ok = "def test_main_flow():\n    assert True\n    if True:\n        assert True\n"
+    assert _branch_assertion_errors(code_ok, "test_x.py") == []
+
+    code_early_return = (
+        "def test_early_return():\n"
+        "    if True:\n"
+        "        return\n"
+        "    assert True\n"
+    )
+    assert _branch_assertion_errors(code_early_return, "test_x.py")
+
+
+def test_unregistered_import_guard_unit() -> None:
+    errors = _unregistered_import_errors("import requests\nimport pytest\n", "test_x.py", set())
+    assert [error.rule for error in errors] == ["unregistered_import"]
+    assert _unregistered_import_errors("import pytest\nfrom pathlib import Path\n", "test_x.py", set()) == []
+
+
+def test_state_machine_illegal_transitions(project_env) -> None:
+    conn, project_id, _ = project_env
+    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
+    # 未确认不能渲染
+    with pytest.raises(QawError) as excinfo:
+        draft_service.render_and_check_draft(conn, draft.id)
+    assert excinfo.value.code == "VALIDATION_ERROR"
+    # 未确认不能采纳（先校验批准，再校验门禁）
+    with pytest.raises(QawError) as excinfo:
+        draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)
+    assert excinfo.value.code == "GATE_FAILED"
+    # 确认后不能再次确认
+    draft_service.confirm_draft(conn, draft.id)
+    with pytest.raises(QawError) as excinfo:
+        draft_service.confirm_draft(conn, draft.id)
+    assert excinfo.value.code == "VALIDATION_ERROR"
+
+
+def test_gate_failed_can_be_fixed_and_reconfirmed(project_env) -> None:
+    conn, project_id, _ = project_env
+    spec = _good_spec()
+    spec["assertions"] = [{"expr": "time.sleep(1) is None", "message": "不应睡眠"}]
+    draft = _submit_confirmed(conn, project_id, spec)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_failed"
+    draft = draft_service.confirm_draft(
+        conn,
+        draft.id,
+        spec_patch={"assertions": [{"expr": "data is True", "message": "临时目录应存在"}]},
+    )
+    assert draft.status == "confirmed"
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_passed"
+
+
+def test_apply_without_approval_rejected_and_file_not_written(project_env) -> None:
+    conn, project_id, root = project_env
+    draft = _submit_confirmed(conn, project_id)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_passed"
+    assert "+def test_tmp_path_exists" in draft.diff_text
+    with pytest.raises(QawError) as excinfo:
+        draft_service.apply_draft(conn, draft.id, operator="tester", approved=False)
+    assert excinfo.value.code == "VALIDATION_ERROR"
+    assert not (root / "tests" / "api" / "test_draft_pipeline.py").exists()
+
+
+def test_apply_writes_file_with_diff_preview(project_env) -> None:
+    conn, project_id, root = project_env
+    draft = _submit_confirmed(conn, project_id)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    result = draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)
+    assert result.status == "applied"
+    assert result.written_files == ["tests/api/test_draft_pipeline.py"]
+    target = root / "tests" / "api" / "test_draft_pipeline.py"
+    assert target.is_file()
+    assert "def test_tmp_path_exists" in target.read_text(encoding="utf-8")
+    assert draft_service.get_draft(conn, draft.id).status == "applied"
+    with pytest.raises(QawError):
+        draft_service.apply_draft(conn, draft.id, operator="tester", approved=True)
+
+
+def test_list_and_get_draft(project_env) -> None:
+    conn, project_id, _ = project_env
+    draft = draft_service.submit_draft(conn, project_id, draft_type="pytest_case", spec=_good_spec())
+    assert [item.id for item in draft_service.list_drafts(conn, project_id)] == [draft.id]
+    assert draft_service.list_drafts(conn, project_id, status="gate_passed") == []
+    assert draft_service.get_draft(conn, draft.id).id == draft.id
+    with pytest.raises(QawError) as excinfo:
+        draft_service.get_draft(conn, "missing-draft")
+    assert excinfo.value.code == "NOT_FOUND"
+
+
+def test_recipe_and_service_method_render_and_pass_gates(project_env) -> None:
+    conn, project_id, _ = project_env
+    recipe = draft_service.submit_draft(
+        conn,
+        project_id,
+        draft_type="recipe",
+        spec={
+            "target_file": "scripts/seed_demo.py",
+            "name": "造一条演示数据",
+            "description": "演示造数脚本",
+            "params": [{"name": "amount", "label": "金额", "type": "number", "default": 100, "required": True}],
+        },
+    )
+    recipe = draft_service.confirm_draft(conn, recipe.id)
+    recipe = draft_service.render_and_check_draft(conn, recipe.id)
+    assert recipe.status == "gate_passed"
+    assert "argparse" in recipe.rendered_files["scripts/seed_demo.py"]
+
+    method = draft_service.submit_draft(
+        conn,
+        project_id,
+        draft_type="service_method",
+        spec={
+            "target_file": "services/demo_service.py",
+            "class_name": "DemoService",
+            "function_name": "create_demo",
+            "title": "创建演示数据",
+            "params": [{"name": "amount", "annotation": "float"}],
+            "return_type": "dict",
+        },
+    )
+    method = draft_service.confirm_draft(conn, method.id)
+    method = draft_service.render_and_check_draft(conn, method.id)
+    assert method.status == "gate_passed"
+    assert "class DemoService" in method.rendered_files["services/demo_service.py"]
+    # 同一 Spec 两次渲染结果相同
+    assert _render_code("service_method", method.spec, "") == method.rendered_files["services/demo_service.py"]
+
+
+def test_phase_2_1_list_capabilities_still_works(project_env) -> None:
+    conn, project_id, _ = project_env
+    catalog_service.sync_project_index(conn, project_id, full=True)
+    caps = catalog_service.list_capabilities(conn, project_id, q="OrderService")
+    assert {cap.symbol_name for cap in caps} == {
+        "OrderService.create_order",
+        "OrderService.recharge_with_fallback",
+    }
+
+
+def test_cli_draft_full_pipeline(tmp_path: Path) -> None:
+    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
+    runner = CliRunner()
+    sample_repo = tmp_path / "proj"
+    shutil.copytree(FIXTURE_DIR / "sample_repo", sample_repo)
+    assert runner.invoke(cli_app, ["project", "add", str(sample_repo), "--json"], env=env).exit_code == 0
+    spec_path = tmp_path / "spec.json"
+    spec_path.write_text(json.dumps(_good_spec()), encoding="utf-8")
+    submitted = runner.invoke(
+        cli_app, ["draft", "submit", "sample-shop", "--spec-file", str(spec_path), "--json"], env=env
+    )
+    assert submitted.exit_code == 0, submitted.output
+    draft_id = json.loads(submitted.output)["id"]
+    assert runner.invoke(cli_app, ["draft", "confirm", draft_id, "--json"], env=env).exit_code == 0
+    rendered = runner.invoke(cli_app, ["draft", "render", draft_id, "--json"], env=env)
+    assert rendered.exit_code == 0, rendered.output
+    assert json.loads(rendered.output)["status"] == "gate_passed"
+    no_approve = runner.invoke(cli_app, ["draft", "apply", draft_id, "--json"], env=env)
+    assert no_approve.exit_code == 1
+    applied = runner.invoke(cli_app, ["draft", "apply", draft_id, "--approve", "--json"], env=env)
+    assert applied.exit_code == 0, applied.output
+    assert json.loads(applied.output)["status"] == "applied"
+
+
+def test_web_drafts_pages_and_actions(tmp_path: Path) -> None:
+    cfg = WorkbenchConfig.from_env(tmp_path / "data")
+    cfg.ensure_dirs()
+    root = tmp_path / "proj"
+    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        from qaw.core import project_service
+
+        project_service.register_project(conn, str(root))
+        draft = draft_service.submit_draft(conn, "sample-shop", draft_type="pytest_case", spec=_good_spec())
+    finally:
+        conn.close()
+    app = create_app(cfg, start_worker=False)
+    with TestClient(app) as client:
+        listing = client.get("/drafts")
+        assert listing.status_code == 200
+        assert "草案工作台" in listing.text
+        assert draft.id in listing.text
+
+        detail = client.get(f"/drafts/{draft.id}")
+        assert detail.status_code == 200
+        assert "确认草案" in detail.text
+
+        confirmed = client.post(f"/drafts/{draft.id}/confirm", follow_redirects=False)
+        assert confirmed.status_code == 303
+        rendered = client.post(f"/drafts/{draft.id}/render", data={}, follow_redirects=False)
+        assert rendered.status_code == 303
+        detail = client.get(f"/drafts/{draft.id}")
+        assert detail.status_code == 200
+        assert "门禁通过" in detail.text
+        assert "Unified Diff 预览" in detail.text
+
+        applied = client.post(f"/drafts/{draft.id}/apply", data={"approved": "1"}, follow_redirects=False)
+        assert applied.status_code == 303
+        assert (root / "tests" / "api" / "test_draft_pipeline.py").is_file()
+
+
+def test_mcp_draft_tools_use_same_service(tmp_path: Path, monkeypatch) -> None:
+    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path / "data"))
+    root = tmp_path / "proj"
+    shutil.copytree(FIXTURE_DIR / "sample_repo", root)
+    conn = connect(Path(str(tmp_path / "data")) / "qaw.sqlite")
+    try:
+        init_db(conn)
+        from qaw.core import project_service
+
+        project_service.register_project(conn, str(root))
+    finally:
+        conn.close()
+    submitted = mcp_server.submit_draft(project_id="sample-shop", draft_type="pytest_case", spec=_good_spec())
+    assert submitted["ok"] is True
+    draft_id = submitted["data"]["id"]
+    rendered = mcp_server.render_and_check_draft(draft_id=draft_id)
+    # 未确认不能渲染：MCP 应返回结构化错误而非抛异常
+    assert rendered["ok"] is False
+    assert rendered["error"]["code"] == "VALIDATION_ERROR"
+
+
+def test_builtin_scaffold_init_empty_dir_and_first_case_passes(tmp_path: Path) -> None:
+    import subprocess
+    import sys
+
+    from qaw.core.project_service import init_scaffold_project
+
+    root = tmp_path / "new-proj"
+    conn = connect(tmp_path / "qaw.sqlite")
+    try:
+        init_db(conn)
+        project = init_scaffold_project(conn, str(root))
+        assert project.id == "new-proj"
+        assert project.adapter_type == "builtin_scaffold"
+        assert (root / ".qaw" / "project.yaml").is_file()
+        assert (root / "tests" / "test_smoke.py").is_file()
+        assert (root / "services" / "demo_service.py").is_file()
+        # 二次初始化应拒绝，避免覆盖已有项目配置
+        with pytest.raises(QawError):
+            init_scaffold_project(conn, str(root))
+        result = catalog_service.sync_project_index(conn, project.id, full=True)
+        assert result.upserted_cases == 1
+        caps = catalog_service.list_capabilities(conn, project.id, q="DemoService")
+        assert [cap.symbol_name for cap in caps] == ["DemoService.greet"]
+        assert caps[0].summary == "返回问候语。"
+        completed = subprocess.run(
+            [sys.executable, "-m", "pytest", "tests/test_smoke.py", "-q"],
+            cwd=root,
+            check=False,
+            capture_output=True,
+            text=True,
+            timeout=120,
+        )
+        assert completed.returncode == 0, completed.stdout + completed.stderr
+        assert "1 passed" in completed.stdout
+    finally:
+        conn.close()
+
+
+def test_builtin_scaffold_cli(tmp_path: Path) -> None:
+    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
+    runner = CliRunner()
+    result = runner.invoke(
+        cli_app, ["project", "scaffold", str(tmp_path / "proj"), "--json"], env=env
+    )
+    assert result.exit_code == 0, result.output
+    payload = json.loads(result.output)
+    assert payload["id"] == "proj"
+    assert payload["adapter_type"] == "builtin_scaffold"
+    assert (tmp_path / "proj" / "tests" / "test_smoke.py").is_file()
+
+
+def test_capability_registry_skips_private_magic_and_local_functions(project_env) -> None:
+    conn, project_id, root = project_env
+    extra = root / "services" / "extra.py"
+    extra.write_text(
+        '"""能力过滤验证模块。"""\n\n\n'
+        "def public_helper(name: str) -> str:\n"
+        '    """公开辅助函数。"""\n'
+        "    def _local_inner() -> None:\n"
+        "        pass\n"
+        "    return name\n\n\n"
+        "def _private_helper() -> None:\n"
+        "    pass\n\n\n"
+        "class Extra:\n"
+        '    """额外服务。"""\n\n'
+        "    def public_method(self) -> None:\n"
+        '        """公开方法。"""\n\n'
+        "    def _private_method(self) -> None:\n"
+        "        pass\n\n"
+        "    def __magic__(self) -> None:\n"
+        "        pass\n",
+        encoding="utf-8",
+    )
+    catalog_service.sync_project_index(conn, project_id, full=True)
+    caps = catalog_service.list_capabilities(conn, project_id, q="extra")
+    symbols = {cap.symbol_name for cap in caps}
+    assert symbols == {"public_helper", "Extra.public_method"}
+    helper = next(cap for cap in caps if cap.symbol_name == "public_helper")
+    assert helper.module_name == "services.extra"
+    assert helper.signature == "(name: str)"
+    assert helper.summary == "公开辅助函数。"
+    # 按关键词/域过滤：模块名关键词应命中，私有符号查不到
+    assert catalog_service.list_capabilities(conn, project_id, q="_private") == []
+    assert catalog_service.list_capabilities(conn, project_id, q="services.extra")
+
+
+def test_apifox_snapshot_is_incremental_and_never_wipes_old_rows(project_env) -> None:
+    from qaw.core import apifox_service
+
+    conn, project_id, _ = project_env
+    fixture = FIXTURE_DIR / "sample_apifox_openapi.json"
+    first = apifox_service.import_openapi_file(conn, project_id, str(fixture), "v1")
+    assert first.endpoint_count >= 1
+    # 同一份文档再导一版：旧快照与旧接口行必须保留，新版全部为 unchanged
+    second = apifox_service.import_openapi_file(conn, project_id, str(fixture), "v2")
+    assert second.added == [] and second.removed == [] and second.modified == []
+    rows = conn.execute(
+        "SELECT id, version_label FROM api_snapshots WHERE project_id = ? ORDER BY version_label",
+        (project_id,),
+    ).fetchall()
+    assert [row["version_label"] for row in rows] == ["v1", "v2"]
+    old_rows = conn.execute(
+        "SELECT COUNT(*) FROM endpoints WHERE snapshot_id = ?", (first.snapshot_id,)
+    ).fetchone()[0]
+    assert old_rows == first.endpoint_count
+    # 改一个接口路径再导一版：应出现 added/removed，旧快照仍可追溯
+    doc = json.loads(fixture.read_text(encoding="utf-8"))
+    paths = doc["paths"]
+    old_path = next(iter(paths))
+    paths["/api/v1/orders-v2"] = paths.pop(old_path)
+    import tempfile
+
+    changed_path = Path(tempfile.mkdtemp()) / "openapi-v3.json"
+    changed_path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
+    third = apifox_service.import_openapi_file(conn, project_id, str(changed_path), "v3")
+    assert third.added and third.removed
+    assert (
+        conn.execute("SELECT COUNT(*) FROM api_snapshots WHERE project_id = ?", (project_id,)).fetchone()[0]
+        == 3
+    )
+
+
+def test_render_never_writes_target_repo_before_apply(project_env) -> None:
+    conn, project_id, root = project_env
+    target = root / "tests" / "api" / "order" / "test_order_create.py"
+    before = target.read_text(encoding="utf-8")
+    draft = _submit_confirmed(conn, project_id)
+    draft = draft_service.render_and_check_draft(conn, draft.id)
+    assert draft.status == "gate_passed"
+    assert target.read_text(encoding="utf-8") == before
+    assert not (root / "tests" / "api" / "test_draft_pipeline.py").exists()
+
+
+def test_render_escapes_triple_quotes_with_repr(project_env) -> None:
+    import ast
+
+    spec = _good_spec()
+    spec["title"] = '标题含 """ 注入尝试'
+    spec["assertions"] = [{"expr": "data is True", "message": '提示含 "双引号" 与 \'单引号\''}]
+    rendered = _render_code("pytest_case", spec, "")
+    tree = ast.parse(rendered)
+    assert tree is not None
+    # 标题里的三引号已被剥离：全文恰好只有文件头与函数 docstring 两组三引号
+    assert rendered.count('"""') == 4
+    assert "data is True" in rendered
```
