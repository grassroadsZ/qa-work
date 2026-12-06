# QAWorkbench Phase 2A 交付与验收报告

- 验收日期：2026-12-06
- 基线提交：`f129ffd0662e8324ba7f2e5d42cf5f2c5f909eb9`（`main`）
- 分支：`feat/phase-2a-draft-pipeline`
- 本批结论：**Phase 2A 全部 DoD 已闭合**；Phase 2B 不在本批范围内，见第五节。

## 一、范围对照表（分批验收：2A / 2B 切分）

Phase 2A 为**纯确定性闭环，不依赖外部模型 Key 即可验通**：

| 序号 | DESIGN 对应 | 交付物 | 状态 |
| :--- | :--- | :--- | :--- |
| 2.1 | 能力目录索引 | `catalog_service.list_capabilities`（已实现，本批复验） | 已完成 |
| 2.2 | 4 类模板与确定性渲染器 | `qaw/templates_code/*.j2`（4 个）+ `qaw/core/draft_service.py` 渲染器 | 已完成 |
| 2.3 | 4 道机械质量门禁与状态机 | `draft_service.py` 状态机 + 门禁 + `/drafts` 页面 + `qaw draft` CLI + MCP 草案工具 | 已完成 |
| 2.4（并入 2A） | 新项目脚手架 | `qaw/adapters/builtin_scaffold.py` + `project_service.init_scaffold_project` + `qaw project scaffold` | 已完成 |
| — | Diff 人工确认落盘 | 渲染即生成 Unified Diff，门禁全绿 + 人工批准后才写入目标仓库 | 已完成 |

Phase 2B（**本次不做**）：Web 内嵌对话助手（`/chat`、2.6）、Apifox 在线同步与覆盖率计算、失败归因与 Bug 草稿导出（2.5 的自动归因与导出部分）。Phase 1 已有的缺陷/知识库 CRUD 未动，不属于 2B 新增范围。

### DoD 检查表（对照 DESIGN §10 Phase 2）

| DoD | 证据 |
| :--- | :--- |
| 2.1：`list_capabilities` 按业务域返回已有方法签名 | `tests/test_phase2a_draft_pipeline.py::test_phase_2_1_list_capabilities_still_works`：sample_repo 同步后 `OrderService.create_order` / `recharge_with_fallback` 均可查到 |
| 2.2：输入 `draft.spec_json` 能 100% 确定性渲染出合规 Python 代码；单测覆盖正反例 | `test_render_is_deterministic`（同一 Spec 两次渲染字节一致；重渲染后 rendered_files 与 Diff 不变）；`test_submit_rejects_invalid_spec_with_chinese_errors`（4 类非法 Spec 均被中文校验拦截） |
| 2.3：带 `time.sleep` 或无断言的草案被门禁拦截并返回中文报错；门禁全绿后可预览 Diff 并一键写入 | `test_gate_blocks_raw_sleep`（`forbid_raw_sleep`）、`test_gate_blocks_no_assert_in_existing_file`（`require_assertion`）、`test_apply_writes_file_with_diff_preview`（Diff 含 `+def test_...`，批准后落盘） |
| 2.4（并入 2A）：空目录一键初始化并跑通首条用例 | `test_builtin_scaffold_init_empty_dir_and_first_case_passes`（见第三节） |
| 门禁报告结构符合 §11.4 | `test_gate_report_format_matches_design_11_4`（`{passed, gates:[{name, passed, errors:[{line, rule, message}]}]}`，顺序 ruff → ast_guard → pytest_collect → smoke_run，`smoke_run` 未执行时为 `null`） |
| 三端薄调用层（Service First §1.2） | Web `/drafts`、CLI `qaw draft ...`、MCP `submit_draft` / `render_and_check_draft` 共用同一 `draft_service`，路由/命令内无 SQL 与业务规则；对应测试见第四节 |
| 每次提交前 Ruff + pytest 门禁 | 见第六节：`ruff check .` 全绿，`pytest` 87 passed |

## 二、5 条高危红线逐条验收

### 红线 1：分批验收就是 2A / 2B 切分

- 本批只交付上表 2A 内容；2B 的 Web AI 助手、Apifox 在线同步、失败归因导出**均未实现**，仓库中不存在 `qaw/interfaces/assistant/`，也不存在任何在线同步调用。
- 验收证据：`tests/test_phase2a_draft_pipeline.py` 27 个新增用例全部围绕 2A 闭环；`pytest` 87 passed（基线 60 + 新增 27）。

### 红线 2：落盘硬红线——门禁全绿 + 人工确认前，严禁写入目标仓库正式目录

验收与实现方式：

- **门禁先在临时暂存区跑通**：`GenericPytestAdapter.run_quality_gates` 把渲染文件写进 `tempfile.TemporaryDirectory(prefix="qaw-gate-")` 后再跑 `ruff check` 与 `pytest --collect-only`；`draft_service._run_smoke_gate` 把渲染文件写进另一临时目录后才做单条试跑；`catalog.yaml` 校验发生在 `sync_project_index` 的 AST 扫描阶段，不写目标仓库。渲染阶段只读目标文件（用于生成 Diff），**不写盘**。
- **页面展示清晰的 Unified Diff**：`/drafts/{id}` 详情页设 “Unified Diff 预览” 区，CLI 有 `qaw draft diff`，采纳前均可先看 Diff。
- **人工点“采纳”后才真正落盘**：`apply_draft` 仅在 `status == gate_passed` **且** `approved=True` 时写盘；未批准报中文 `VALIDATION_ERROR`，门禁未通过报 `GATE_FAILED`。Web 采纳表单要求勾选“我已核对 Diff，批准采纳写入仓库”并二次确认；CLI 要求显式带 `--approve`。
- **模板渲染安全转义**：Jinja2 生成 Python 代码时，所有字符串/参数值统一用 `repr()` 序列化（`draft_service._py_literal` 与 `pyliteral` / `pykwargs` 过滤器，dict 按 key 排序）；进入 docstring 的中文文本先经 `_sanitize_render_spec` 剥离 `"""`，防止闭合 docstring 注入代码；`function_name` / `capability` / `marker` / `fixture` 均有正则校验，禁止裸拼字符串。
- 证据：`test_render_never_writes_target_repo_before_apply`（渲染后目标文件字节不变、新文件不存在）、`test_apply_without_approval_rejected_and_file_not_written`、`test_render_escapes_triple_quotes_with_repr`（标题含 `"""` 时渲染结果仍可 `ast.parse`，全文恰好 4 处三引号）。

### 红线 3：Web AI 助手是 2B——2A 不留通用文件读写 / bash 工具口子

本批未实现 Web AI 助手，不新增任何助手工具。以下约束记为 **2B 前置约束**，2B 实现时必须同时满足，缺一不可：

- 工具权限与 MCP 同源：助手只能调用与 MCP 完全一致的窄口工具集（§8.1 的 16 个工具），**不得新增通用文件读写、通用 bash / shell 工具**；写仓库仍只能走 `draft_service.apply_draft` 的 Diff + 人工批准路径。
- 对话循环上限 `max_steps=8`，单次工具调用超时 60 秒。
- 同一工具参数连续错 2 次即中断本轮对话并回退给人工，不再重试。
- 模型 Key 只存 `instance/keys/`（文件权限 `0600`）或环境变量，绝不写入 `qaw.sqlite` 或日志；所有对外输出与日志先过 `qaw/core/redact.py` 脱敏；数据库中只存脱敏预览。

### 红线 4：能力目录只索引公开具名函数/方法，不扫成噪音堆

已核查现有实现并补测试，未改扫描逻辑（扫描逻辑本身已满足要求）：

- `qaw/adapters/generic_pytest.py::_scan_capability_file` 只扫描模块顶层函数与类内方法；跳过 `_` 开头私有方法与 `__xx__` 魔法方法；不扫描函数内部的局部函数；提取模块路径 + 方法名 + 参数签名 + 中文 docstring 首行（`_capability` / `_docstring_title`）。
- `catalog_service.list_capabilities` 支持按关键词过滤（`q`，匹配模块名/方法名/签名/docstring，即按域过滤）与按 `kind` 过滤（`service_method` / `api_entry` / `helper_primitive` / `fixture`）。
- 证据：`test_capability_registry_skips_private_magic_and_local_functions`——含公开函数、局部函数、私有函数、公开方法、私有方法、魔法方法的模块同步后，仅 `public_helper` 与 `Extra.public_method` 入库，签名 `(name: str)` 与 docstring 首行“公开辅助函数。”正确；`q="_private"` 查不到任何结果。

### 红线 5：Apifox 同步是 2B——2A 不得破坏现有快照逻辑

- 本批**未改动** `qaw/core/apifox_service.py` 与 `api_snapshots` / `endpoints` 表。已核查现有导入逻辑：`import_openapi_file` 按 `(method, path)` 与上一快照逐项对比，生成新快照行与新接口行（`id = {snapshot_id}:{method}:{path}`），旧快照与旧接口行全部保留；代码中无 `DELETE` / `TRUNCATE` / 清空重插。
- 证据：`test_apifox_snapshot_is_incremental_and_never_wipes_old_rows`——同一文档导 v1、v2 两版后快照表仍有 2 行，v1 的接口行仍在；改一个接口路径导 v3 后 `added` / `removed` 均非空，快照表变为 3 行。
- **2B 约束**：在线同步必须沿用同一机制，按快照版本做增量 Diff（新增 / 字段变更 / 删除），保证覆盖率连续可追溯，严禁清空旧表重插。

## 三、builtin_scaffold 独立验收（空目录一键初始化并跑通首条用例）

脚手架内容（`qaw/adapters/builtin_scaffold.py`）：

- `.qaw/project.yaml`（`adapter: builtin_scaffold`，`case_dirs: ["tests"]`，`capability_dirs: ["services"]`，环境 `test`）、`.qaw/catalog.yaml`（`tests: 测试`、`services: 业务服务`）、`tests/test_smoke.py`（首条用例 `test_scaffold_smoke`，中文 docstring + 断言）、`services/demo_service.py`（公开方法 `DemoService.greet`，中文 docstring）、`README.md`。
- 已存在的文件不覆盖；`.qaw/project.yaml` 已存在时拒绝重复初始化。
- 扫描 / 门禁 / 执行复用 `GenericPytestAdapter`；`catalog_service`、`draft_service`、`runner_service` 的适配器选择均已接通 `builtin_scaffold`（此前 `runner_service` 引用该适配器会 `ImportError`，本批一并修复）。
- 入口：`project_service.init_scaffold_project` 与 CLI `qaw project scaffold <空目录> [--id] [--name]`。
- 证据：`test_builtin_scaffold_init_empty_dir_and_first_case_passes`——空目录初始化后文件齐全、二次初始化被拒绝、索引同步得到 1 条用例与 `DemoService.greet`（docstring 首行“返回问候语。”）、`sys.executable -m pytest tests/test_smoke.py -q` 返回 0 且 `1 passed`；`test_builtin_scaffold_cli` 覆盖 CLI 入口。

## 四、三端验收

| 入口 | 测试 |
| :--- | :--- |
| Web `/drafts` | `test_web_drafts_pages_and_actions`：列表页 200 且含“草案工作台”；详情页确认 → 渲染 → 门禁通过 → Diff 预览 → 勾选批准采纳后文件落盘 |
| CLI `qaw draft` | `test_cli_draft_full_pipeline`：`submit → confirm → render（gate_passed）→ apply（无 --approve 失败）→ apply --approve（applied）`；另有 `list / show / diff` 命令 |
| MCP | `test_mcp_draft_tools_use_same_service`：`submit_draft` 成功；未确认时 `render_and_check_draft` 返回结构化 `VALIDATION_ERROR` 而非抛异常（与 `draft_service` 同源） |

## 五、已知限制（2A 不包含 / 待 2B）

- `api_endpoint.py.j2` 模板已随渲染器交付，但 `submit_draft` 不开放 `api_endpoint` 草案类型：`qaw/models/draft.py` 的 `DraftType` 契约中没有该类型，改契约须按 §11.6 走 `chore/contract-*` PR，本批不碰。
- `service_method` / `recipe` 草案：目标文件已存在时渲染结果为完整新文件（Diff 为全量替换），采纳前请在页面核对；仅 `pytest_case` / `refactor_case` 支持追加到已有文件末尾。
- `service_method` 渲染的方法体为 `raise NotImplementedError` 占位（标题即提示语），由后续人工或 2B 助手补实现，门禁只校验结构与风格。
- 非用例代码（Recipe / Service 方法）没有可收集的测试：`pytest --collect-only` 因“无测试可收集”退出码 5 时，该门禁失败会被清掉（仅保留真实收集错误），见 `draft_service._run_quality_gates` 注释。
- 单条试跑（`smoke_run`）仅在 ruff、AST、收集三道门禁全绿后执行；任一前置门禁失败即阻断，不再试跑，`smoke_run` 保持 `null`。
- Phase 1 已知限制不变：Recipe `regex` 输出格式尚未支持（见 Phase 1 交付文档）。

## 六、门禁与测试结果

```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/python -m pytest -q
93 passed, 1 warning in 17.89s
```

说明：

- 测试数从基线 60 增至 93，新增 33 个 Phase 2A 用例全部位于 `tests/test_phase2a_draft_pipeline.py`（27 个首批 + 6 个合并前高优修复用例，见下节）。

## 六（补）、合并前高优修复（评审反馈，3 项）

1. **试跑/收集用错解释器**：`draft_service._run_smoke_gate` 与 `GenericPytestAdapter.run_quality_gates` 的 `--collect-only` 原先用工作台自身的 `sys.executable`，挂载 TestFramework 这类独立 `.venv` 项目时会 `ModuleNotFoundError`。已改为共用新函数 `_resolve_project_python(root, config.python_bin)`：带目录的配置（如 `.venv/bin/python`、绝对路径）解析为项目内解释器；裸名配置（如示例项目的 `python3`）用工作台 venv 的 `sys.executable`，避免 `shutil.which` 命中无 pytest 的系统 Python。验证：假解释器标记测试证实 smoke 与收集门禁确实调用了项目配置的解释器。
2. **校验与转义缺口**：`_check_case_spec` 在提交时校验 `args` 键名须符合标识符规则，并用 `ast.parse(expr, mode="eval")` 校验每条断言表达式，非法时直接返回中文 `VALIDATION_ERROR`；`_py_kwargs` 渲染时再防一层；`_extra_ast_guard` 新增拦截 `eval` / `exec` / `__import__`（规则 `forbid_eval_exec_import`）；`_sanitize_render_spec` 对末尾 `"` 补空格、末尾 `\` 再补一个反斜杠（源码 `"\\"` 即一个反斜杠，无转义警告），单行 `title` / `name` 中的换行替换为空格。
3. **Web 页内修正草案**：`gate_failed` / `editing` 状态的详情页现渲染可编辑 `<textarea name="spec_json">`，确认路由解析后以 `spec_patch` 传入 `confirm_draft`；其余状态仍为只读展示。已用真实启动的 Web 验证：坏草案门禁失败 → 页面改断言 → 确认 → 重渲染 → 门禁通过。

本节改动文件：`qaw/core/draft_service.py`、`qaw/adapters/generic_pytest.py`、`qaw/interfaces/web/routes/drafts.py`、`qaw/interfaces/web/templates/draft_detail.html`、`tests/test_phase2a_draft_pipeline.py`（新增 6 个用例）。
- 剩余 1 条 Warning 来自 `fastapi/testclient.py` 的 Starlette/httpx 弃用提示（Phase 1 已存在，本批未改动第三方依赖边界）。
- 本地环境无 `uv`，故用 `python -m venv .venv` + `pip install -e ".[dev,mcp]"` 安装依赖后执行门禁；`.venv/` 等运行时目录已在 `.gitignore` 中，不入库。

## 七、范围歧义记录

- DESIGN §10 的 Phase 2 编号 2.2/2.3 与本文档“2A”不是同一编号：2A = 2.1（复验）+ 2.2 + 2.3 + 2.4（脚手架，并入 2A）+ Diff 落盘；2.5（缺陷归因导出）与 2.6（Web AI 助手）划入 2B。
- `draft_service` 的 `render_and_check_draft(..., env="")` 参数保留自 §11.3 契约签名，2A 试跑暂不按环境区分（试跑在临时沙箱内执行，不触碰真实环境）；2B 如需环境试跑再扩展。
- 能力目录的“按域过滤”通过现有 `list_capabilities(q=..., kind=...)` 实现（`q` 匹配模块名即域），未新增参数以免改动 §11.3 契约签名。

## 八、本批文件清单

- 新增：`qaw/templates_code/pytest_case.py.j2`、`recipe_script.py.j2`、`service_method.py.j2`、`api_endpoint.py.j2`；`qaw/adapters/builtin_scaffold.py`；`qaw/interfaces/web/routes/drafts.py`；`qaw/interfaces/web/templates/drafts.html`、`draft_detail.html`；`tests/test_phase2a_draft_pipeline.py`；`docs/deliveries/phase2a-draft-pipeline.md`。
- 修改：`qaw/core/draft_service.py`（状态机、渲染器、门禁、Diff、采纳）；`qaw/core/project_service.py`（脚手架初始化）；`qaw/core/catalog_service.py`（适配器选择接通 `builtin_scaffold`）；`qaw/interfaces/cli/main.py`（`qaw draft ...` 与 `qaw project scaffold`）；`qaw/interfaces/web/app.py`、`qaw/interfaces/web/templates/base.html`（注册 `/drafts` 路由与导航）；`README.md`（更新当前边界说明）。
- 未动（契约冻结）：`qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、`qaw/core/errors.py`、`qaw/core/apifox_service.py`。
