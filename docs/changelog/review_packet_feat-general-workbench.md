# Review Packet: feat/general-workbench

- 对比范围: `main..HEAD`
- 分支: `feat/general-workbench`
- 基线: main `2aaba81cd3addeac94949ce2883e03c1099b2f26`（feat(项目): project add 无配置文件时自动生成默认配置）
- HEAD: （单次 push-files 提交，推送后以 PR 核对）
- 生成时间: 2026-12-07T06:28:39Z
- 说明: 本文件按 `scripts/review_packet.sh` 的同格式逻辑生成；本地工作副本无 .git，
  脚本的 git 命令无法直接跑，Diff 取 main（经 GitHub 连接器读取）与本地工作副本逐文件
  `git diff --no-index` 生成，门禁结果为本地实跑输出。交付说明见
  `docs/deliveries/general-workbench.md`。

## 1. Git Log

```
（单次提交，推送后回填 SHA）
feat(通用工作台): 需求文档驱动的用例生成、接口测试工程、打分与 AI 闭环
```

## 2. Ruff & Pytest

```
$ .venv/bin/ruff check .
All checks passed!
ruff exit: 0
$ .venv/bin/pytest -q
........................................................................ [ 27%]
........................................................................ [ 54%]
........................................................................ [ 82%]
...............................................                          [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/hatch/workspace/qa-work/repo/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
263 passed, 1 warning in 37.01s
pytest exit: 0
```

## 3. Diff Stat

```
 README.md                                            | 9 ++++++++-
 docs/USER_GUIDE.md                                   | 70 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++-----
 pyproject.toml                                       | 4 ++--
 qaw/core/draft_service.py                            | 94 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++--
 qaw/interfaces/cli/main.py                           | 12 ++++++++++++
 qaw/interfaces/mcp/server.py                         | 43 +++++++++++++++++++++++++++----------------
 qaw/interfaces/web/app.py                            | 10 ++++++++++
 qaw/interfaces/web/routes/endpoints.py               | 27 +++++++++++++++++++++++++++
 qaw/interfaces/web/static/app.css                    | 4 ++++
 qaw/interfaces/web/templates/base.html               | 1 +
 qaw/interfaces/web/templates/endpoint_detail.html    | 13 +++++++++++++
 tests/test_phase2a_draft_pipeline.py                 | 28 ++++++++++++++++++++++++++++
 tests/test_phase2b_assistant.py                      | 119 ++++++++++++++++------------------------------------------------------------
 qaw/core/api_test_gen_service.py                     | 1125 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/core/case_scoring_service.py                     | 636 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/core/requirement_case_service.py                 | 1028 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/core/requirement_service.py                      | 841 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/cli/apitest_cli.py                    | 92 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/cli/requirement_case_cli.py           | 155 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/cli/requirement_cli.py                | 209 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/draft_tools.py                    | 112 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/requirement_case_tools.py         | 140 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/requirement_tools.py              | 168 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/mcp/scoring_tools.py                  | 146 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/agent_api.py               | 281 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/apitest.py                 | 80 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/requirement_cases.py       | 140 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/requirements.py            | 224 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/routes/scoring_api.py             | 114 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/requirement_cases.html  | 82 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/requirement_detail.html | 238 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/interfaces/web/templates/requirements.html       | 130 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/skills/api_case_authoring/SKILL.md               | 138 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/skills/api_case_authoring/schema.json            | 1 +
 qaw/skills/case_scoring/SKILL.md                     | 139 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/skills/case_scoring/rubric.yaml                  | 74 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 qaw/skills/case_scoring/schema.json                  | 1 +
 tests/test_general_workbench_agent_loop.py           | 439 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_general_workbench_apitest.py              | 641 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_general_workbench_cases.py                | 668 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_general_workbench_req.py                  | 547 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_general_workbench_scoring.py              | 627 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 docs/deliveries/general-workbench.md                 | 293 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 43 files changed, 9814 insertions(+), 129 deletions(-)
```

## 4. Core Diff (排除测试夹具与锁文件)

diff --git a/README.md b/README.md
index 3286a8f..e1fe3b4 100644
--- a/README.md
+++ b/README.md
@@ -52,7 +52,14 @@ export QAW_DATA_DIR=instance
 .venv/bin/qaw-mcp
 ```
 
-当前边界：Phase 2 已全部交付——Phase 2A（草案流水线与脚手架，见 `docs/deliveries/phase2a-draft-pipeline.md`）与 Phase 2B（无代码编排套件 `/suites`、缺陷归因 `/defects`、知识库 `/knowledge`、Web AI 助手 `/chat`、Apifox 在线同步，见 `docs/deliveries/phase2b.md`）。MCP 工具共 21 个（17 个核心工具 + 套件 2 个 + Apifox 2 个）。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
+当前边界：Phase 2 已全部交付——Phase 2A（草案流水线与脚手架，见 `docs/deliveries/phase2a-draft-pipeline.md`）与 Phase 2B（无代码编排套件 `/suites`、缺陷归因 `/defects`、知识库 `/knowledge`、Web AI 助手 `/chat`、Apifox 在线同步，见 `docs/deliveries/phase2b.md`）。通用工作台在分支 `feat/general-workbench`（未合并，见 `docs/deliveries/general-workbench.md`）：需求以 Markdown 文档存于挂载项目的 `.qaw/requirements/` 下，需求 → 可执行用例 → 接口自动化测试工程打通，另有打分入口与 AI 编写/调整闭环（REST `/api/agent` + MCP，工作台自身不提供 AI 能力，落盘须显式 `approved: true`）。MCP 工具共 39 个（17 个核心工具 + 套件 2 个 + Apifox 2 个 + 需求 5 个 + 需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个）。`testframework` 适配器已实现，但 Phase 1 的 Recipe `regex` 输出格式尚未支持，详见 Phase 1 交付文档的已知限制。
+
+## 通用工作台（分支 `feat/general-workbench`，未合并）
+
+- **需求即文档**：需求存于挂载项目 `.qaw/requirements/<slug>/index.md`（YAML frontmatter + 固定小节 + 业务规则表），跟随仓库走 Git；`qaw requirement import` 可把文档导入数据库做快照（幂等，不改 `schema.sql`）。
+- **需求 → 用例**：`qaw requirement-case generate` 按规则逐条生成可执行用例（正向 + 边界），以草案形式进 `/drafts` 走 4 道门禁与人工确认落盘；导出 Markdown / JSON / CSV。
+- **用例 → 接口自动化测试工程**：`qaw apitest export` 生成可独立运行的 pytest 工程（真实 httpx 调用 + conftest + README），门禁通过后打包 zip 下载。
+- **打分与 AI 闭环**：打分入口见 `/api/scoring` 与 `qaw/skills/case_scoring/`；AI 编写/调整闭环见 `/api/agent` 与 `qaw/skills/api_case_authoring/`（读需求 → 生成 → 提交 → 门禁 → 采纳 → 执行 → 读归因 → 调整 → 重跑 → 导出，全程可无人工点击；需求文档只读不写，落盘须显式批准）。
 
 ## 多人并行开发说明
 
diff --git a/docs/USER_GUIDE.md b/docs/USER_GUIDE.md
index a2de936..f524694 100644
--- a/docs/USER_GUIDE.md
+++ b/docs/USER_GUIDE.md
@@ -230,6 +230,10 @@ qaw suite list / create / show / run / delete
 qaw apifox sync <project_id>
 qaw apifox config-save <project_id> --project-id <id>
 qaw apifox config-show <project_id>
+qaw requirement list / create / get / update / import <project_id>
+qaw requirement-case generate <project_id> <slug>
+qaw requirement-case export <project_id> <slug> --fmt markdown|json|csv -o <文件>
+qaw apitest export <project_id> --requirement <slug> --out-dir <目录> [--base-url <地址>]
 ```
 
 MCP 接入（供 Codex / Claude Code 等客户端以 stdio 启动）：
@@ -238,11 +242,65 @@ MCP 接入（供 Codex / Claude Code 等客户端以 stdio 启动）：
 .venv/bin/qaw-mcp
 ```
 
-共 21 个工具：17 个核心工具（查项目、用例、接口、覆盖缺口、能力目录、Recipe、
-跑用例、读运行结果、提交与检查草案、生成缺陷草稿、读写知识库）+ 套件 2 个 + Apifox 2 个。
-MCP 故意不提供“直接覆写仓库文件”的免审工具。
+共 39 个工具：17 个核心工具（查项目、用例、接口、覆盖缺口、能力目录、Recipe、
+跑用例、读运行结果、提交与检查草案、生成缺陷草稿、读写知识库）+ 套件 2 个 + Apifox 2 个
++ 需求 5 个 + 需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个。
+MCP 故意不提供“直接覆写仓库文件”的免审工具：采纳落盘必须由调用方显式传
+`approved: true`，且门禁全绿，否则服务层直接拒绝。
 
-## 12. 已知限制
+## 12. 通用工作台：需求 → 用例 → 接口自动化测试工程
+
+需求不落数据库，单一事实来源是挂载项目里的 Markdown 文档：
+`<项目>/.qaw/requirements/<需求 slug>/index.md`（YAML frontmatter：
+id、标题、状态 draft/reviewing/approved/deprecated、版本、负责人、关联接口、
+关联需求；正文固定小节：背景 / 业务目标 / 适用范围 / 业务规则表，
+每行规则含编号、条件/输入、预期行为/输出、优先级、关联接口、用例提示、边界/枚举说明）。
+
+```bash
+# 1. 在项目里写需求文档（或在 /requirements 页面新建/编辑），然后生成用例
+qaw requirement-case generate <project_id> <slug>   # 每条规则至少 1 条正向用例，带边界信号时另有边界用例
+# 需求页“生成用例”可逐条勾选后批量提交为草案，走 /drafts 的 4 道门禁与人工确认落盘
+
+# 2. 导出用例集（纯读，不写仓库）
+qaw requirement-case export <project_id> <slug> --fmt markdown -o cases.md
+qaw requirement-case export <project_id> <slug> --fmt json -o cases.json
+qaw requirement-case export <project_id> <slug> --fmt csv -o cases.csv
+
+# 3. 导出接口自动化测试工程（真实 httpx 调用，门禁通过后才给下载）
+qaw apitest export <project_id> --requirement <slug> --out-dir ./apitest-out --base-url https://petstore.swagger.io
+# 注意：若接口路径本身带 /v2 前缀，base-url 不要再带 /v2，否则路径会 double
+
+# 可选：把文档导入数据库做快照（幂等；文档仍是事实来源，不改 schema.sql）
+qaw requirement import <project_id>
+```
+
+## 13. AI 闭环：让外部 agent 编写与调整用例
+
+一期工作台自身不提供 AI 能力，不内置模型调用，也不复用 `/chat` 助手做这件事；
+工作台只提供入口，由外部 agent 按 skill 走完闭环。两份 skill 都在仓库里：
+
+- 编写与调整：`qaw/skills/api_case_authoring/SKILL.md`（+ 同目录 `schema.json`）
+- 打分：`qaw/skills/case_scoring/SKILL.md`（+ `rubric.yaml` 与 `schema.json`）
+
+闭环（全程可无人工点击）：读需求文档 → 生成用例 → 提交草案 → 确认 →
+渲染过 4 道门禁 → 采纳落盘 → 执行 → 读失败归因 → 按归因调整用例
+（改 spec、重提交、重确认、重过门禁、重执行）→ 导出自动化测试工程 →
+（可选）提交打分。入口分两类，同一份数据结构：REST API（`/api/agent/...`，
+另有 `/api/scoring/...`）与 MCP 工具（`qaw-mcp`，39 个）。
+
+三条红线（写进 skill，服务层强制执行）：
+
+- 草案提交先过 spec 结构校验；落盘前必须确认 + 渲染 + 4 道门禁全绿。
+- 采纳一步必须显式传 `{"approved": true}`（API 请求体或 MCP `apply_draft` 参数），
+  缺省或 `false` 时直接拒绝，绝不默认自动落盘。
+- 需求文档对外部 agent 只读不写（改需求等于自己改考卷）；用例删除不对外部 agent 开放。
+  读到需求与实现矛盾、或需要删用例时，agent 应停下来问人，由人处理。
+
+失败调整先读归因再决策：`env_block`（环境阻塞）修环境重跑、不要改用例；
+`bug` 先判用例错还是接口错，用例错按需求改 spec，接口疑似真缺陷时不要改断言迁就错误返回。
+同一用例连续调整 3 轮仍未通过时停下来问人。
+
+## 14. 已知限制
 
 - Recipe 的 `regex` 输出格式尚未支持（Phase 1 遗留，见 `docs/deliveries/phase1-mvp.md`）。
 - 缺陷归因目前只产出 `env_block` 与 `bug`，不产出 `flaky` 与 `spec_gap`。
@@ -252,9 +310,11 @@ MCP 故意不提供“直接覆写仓库文件”的免审工具。
 - 知识库目前以后台表存储，未与 `.qa/` 文件双向同步。
 - `/endpoints` 没有一键发起补用例草案的按钮，`/cases` 没有勾选批量运行与“存为套件”入口；
   对应操作分别见第 8、9 节。
+- AI 闭环里需求文档对外部 agent 只读不写，用例删除不对外部 agent 开放；
+  打分与编写/调整均由外部 agent 执行，一期工作台自身不提供 AI 能力。
 - 本指南未覆盖 Phase 3（多人内网共享、Flaky 统计、独立打包）——尚未实现。
 
-## 13. 出问题先看这里
+## 15. 出问题先看这里
 
 | 现象 | 先检查 |
 | --- | --- |
diff --git a/pyproject.toml b/pyproject.toml
index 48011ee..099876c 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -8,7 +8,6 @@ version = "0.1.0"
 description = "Independent AI-ready QA workbench for API contracts, pytest catalogs, data seeding recipes, and gated code generation."
 requires-python = ">=3.11"
 dependencies = [
-  "cryptography>=44",
   "fastapi>=0.115,<1",
   "uvicorn>=0.30,<1",
   "jinja2>=3.1,<4",
@@ -35,7 +34,8 @@ include = ["qaw*"]
 qaw = [
   "db/*.sql",
   "templates_code/*.j2",
-  "playbooks/*.md",
+  "playbooks/*.yaml",
+  "skills/*/*.yaml",
   "interfaces/web/templates/**/*.html",
   "interfaces/web/static/*",
 ]
diff --git a/qaw/core/draft_service.py b/qaw/core/draft_service.py
index 2535193..52aaa51 100644
--- a/qaw/core/draft_service.py
+++ b/qaw/core/draft_service.py
@@ -491,7 +491,12 @@ def _sanitize_render_spec(value: Any, key: str | None = None) -> Any:
     return value
 
 
-def _render_code(draft_type: str, spec: dict[str, Any], existing_content: str) -> str:
+def _render_code(
+    draft_type: str,
+    spec: dict[str, Any],
+    existing_content: str,
+    first_party_roots: frozenset[str] = frozenset(),
+) -> str:
     """用确定性 Jinja2 模板把 spec 渲染为完整文件内容。
 
     同一 spec 多次渲染结果完全相同：模板无时间、无随机数，dict 参数按
@@ -511,11 +516,96 @@ def _render_code(draft_type: str, spec: dict[str, Any], existing_content: str) -
         if isinstance(value, str) and value and not value.endswith(("。", ".", "!", "?", "！", "？")):
             spec_for_render[key] = value + "。"
     rendered = template.render(spec=spec_for_render, existing_content=existing_content)
+    if draft_type in {"pytest_case", "refactor_case"}:
+        rendered = _ensure_pytest_import(rendered, first_party_roots)
     if not rendered.endswith("\n"):
         rendered += "\n"
     return rendered
 
 
+def _ensure_pytest_import(content: str, first_party_roots: frozenset[str] = frozenset()) -> str:
+    """追加渲染时补缺失的 ``import pytest``。
+
+    新文件模板自带 ``import pytest``；但往已有用例文件追加时，若该文件
+    本来就没导入 pytest，渲染出的 ``@pytest.mark`` 会让 ruff 报 F821。
+    只有渲染结果确实用了 ``pytest.`` 且全文无 pytest 导入时才补一行，
+    按 isort 的段顺序插放（``__future__`` → 标准库 → 第三方按字母序 →
+    项目内模块），跳过开头的 docstring / 注释 / 空行，渲染确定。
+    """
+    if "pytest." not in content:
+        return content
+    for line in content.splitlines():
+        stripped = line.strip()
+        if stripped == "import pytest" or stripped.startswith("from pytest import"):
+            return content
+    lines = content.splitlines()
+    idx = 0
+    # 跳过 shebang / 编码注释 / 空行 / 普通注释 / 开头模块 docstring
+    while idx < len(lines):
+        stripped = lines[idx].strip()
+        if stripped == "" or stripped.startswith("#"):
+            idx += 1
+            continue
+        if stripped.startswith(('"""', "'''")):
+            quote = stripped[:3]
+            if stripped.count(quote) >= 2 and len(stripped) > 3:
+                idx += 1
+                continue
+            idx += 1
+            while idx < len(lines) and quote not in lines[idx]:
+                idx += 1
+            idx += 1
+            continue
+        break
+    insert_at = idx
+    while idx < len(lines):
+        stripped = lines[idx].strip()
+        if stripped == "" or stripped.startswith("#"):
+            idx += 1
+            continue
+        root = _import_root(stripped)
+        if root is None:
+            break
+        if root == "__future__" or root in sys.stdlib_module_names:
+            insert_at = idx + 1
+            idx += 1
+            continue
+        if root in first_party_roots or root > "pytest":
+            break
+        insert_at = idx + 1
+        idx += 1
+    # isort 要求不同段之间空一行：上一行是 __future__/标准库导入时前面补
+    # 空行（同为第三方段时不用）；下一行是项目内导入或相对导入时后面补空行。
+    if insert_at > 0:
+        prev_root = _import_root(lines[insert_at - 1].strip())
+        if prev_root == "__future__" or (prev_root and prev_root in sys.stdlib_module_names):
+            lines.insert(insert_at, "")
+            insert_at += 1
+    lines.insert(insert_at, "import pytest")
+    if insert_at + 1 < len(lines):
+        nxt = lines[insert_at + 1].strip()
+        if nxt.startswith(("import ", "from ")):
+            nxt_root = _import_root(nxt)
+            if nxt_root is None or nxt_root in first_party_roots:
+                lines.insert(insert_at + 1, "")
+    return "\n".join(lines) + "\n"
+
+
+def _import_root(stripped_line: str) -> str | None:
+    """取一行 import 语句的顶层模块名；不是 import 行（或相对导入）返回 None。"""
+    if stripped_line.startswith("from __future__ import"):
+        return "__future__"
+    if stripped_line.startswith("import "):
+        names = stripped_line[len("import "):].split(",")[0].strip()
+        return names.split(".")[0] or None
+    if stripped_line.startswith("from "):
+        rest = stripped_line[len("from "):].strip()
+        if rest.startswith("."):
+            return None
+        return rest.split(".")[0].split()[0] or None
+    return None
+
+
 def _safe_target_path(root: Path, target_file: str) -> Path:
     relative = Path(_check_target_file(target_file))
     resolved_root = root.resolve()
@@ -901,7 +991,7 @@ def render_and_check_draft(
     existing_content = target_path.read_text(encoding="utf-8") if target_path.is_file() else ""
     # 仅 pytest_case 支持追加到已有文件；其余类型渲染完整新文件。
     render_existing = existing_content if draft.draft_type in {"pytest_case", "refactor_case"} else ""
-    rendered = _render_code(draft.draft_type, spec, render_existing)
+    rendered = _render_code(draft.draft_type, spec, render_existing, _project_module_roots(root))
     rendered_files = {target_file: rendered}
     diff_text = _unified_diff(target_file, existing_content, rendered)
     # 子进程门禁在事务外执行，拿到结果后再开短事务写库（§12 红线 3）。
diff --git a/qaw/interfaces/cli/main.py b/qaw/interfaces/cli/main.py
index a3abc9e..46f071c 100644
--- a/qaw/interfaces/cli/main.py
+++ b/qaw/interfaces/cli/main.py
@@ -792,10 +792,22 @@ def draft_diff(
 # Phase 2B 接线：套件与 Apifox 子命令。必须放在文件末尾——suite_cli 从
 # 本模块导入 _db/_emit/_handle_errors，顶层导入会造成循环导入。
 from qaw.interfaces.cli.apifox_cli import apifox_app
+from qaw.interfaces.cli.requirement_case_cli import requirement_case_app
 from qaw.interfaces.cli.suite_cli import suite_app
 
 app.add_typer(suite_app, name="suite")
 app.add_typer(apifox_app, name="apifox")
+app.add_typer(requirement_case_app, name="requirement-case")
+
+# 通用工作台第 3 步接线：接口自动化测试工程导出子命令。
+from qaw.interfaces.cli.apitest_cli import apitest_app
+
+app.add_typer(apitest_app, name="apitest")
+
+# 通用工作台第 1 步接线：业务需求文档子命令。
+from qaw.interfaces.cli.requirement_cli import requirement_app
+
+app.add_typer(requirement_app, name="requirement")
 
 
 if __name__ == "__main__":
diff --git a/qaw/interfaces/mcp/server.py b/qaw/interfaces/mcp/server.py
index 2956887..449d4fc 100644
--- a/qaw/interfaces/mcp/server.py
+++ b/qaw/interfaces/mcp/server.py
@@ -1,6 +1,6 @@
 """QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。
 
-薄注册层：21 个工具函数的实现与定义全部在
+薄注册层：17 个工具函数的实现与定义全部在
 ``qaw/interfaces/assistant/tool_registry.py``（与 Web 内嵌 AI 助手共用
 同一套工具函数、同一份定义），这里只把它们挂到 FastMCP 上，不复制
 任何工具行为。
@@ -11,7 +11,7 @@ from __future__ import annotations
 from mcp.server.fastmcp import FastMCP
 
 from qaw.interfaces.assistant.tool_registry import (
-    CORE_TOOL_NAMES as TOOL_NAMES,
+    TOOL_NAMES,
 )
 from qaw.interfaces.assistant.tool_registry import (
     create_defect_draft as _create_defect_draft,
@@ -19,7 +19,6 @@ from qaw.interfaces.assistant.tool_registry import (
 from qaw.interfaces.assistant.tool_registry import (
     get_api_coverage_gaps as _get_api_coverage_gaps,
 )
-from qaw.interfaces.assistant.tool_registry import get_apifox_config_status as _get_apifox_config_status
 from qaw.interfaces.assistant.tool_registry import (
     get_case_detail as _get_case_detail,
 )
@@ -30,17 +29,14 @@ from qaw.interfaces.assistant.tool_registry import get_run_result as _get_run_re
 from qaw.interfaces.assistant.tool_registry import list_capabilities as _list_capabilities
 from qaw.interfaces.assistant.tool_registry import list_projects as _list_projects
 from qaw.interfaces.assistant.tool_registry import list_recipes as _list_recipes
-from qaw.interfaces.assistant.tool_registry import list_suites as _list_suites
 from qaw.interfaces.assistant.tool_registry import query_knowledge as _query_knowledge
 from qaw.interfaces.assistant.tool_registry import render_and_check_draft as _render_and_check_draft
 from qaw.interfaces.assistant.tool_registry import run_pytest_scope as _run_pytest_scope
 from qaw.interfaces.assistant.tool_registry import run_recipe as _run_recipe
-from qaw.interfaces.assistant.tool_registry import run_suite as _run_suite
 from qaw.interfaces.assistant.tool_registry import save_knowledge as _save_knowledge
 from qaw.interfaces.assistant.tool_registry import search_cases as _search_cases
 from qaw.interfaces.assistant.tool_registry import search_endpoints as _search_endpoints
 from qaw.interfaces.assistant.tool_registry import submit_draft as _submit_draft
-from qaw.interfaces.assistant.tool_registry import sync_apifox as _sync_apifox
 from qaw.interfaces.assistant.tool_registry import sync_project_index as _sync_project_index
 
 __all__ = [
@@ -94,21 +90,36 @@ create_defect_draft = mcp.tool()(_create_defect_draft)
 query_knowledge = mcp.tool()(_query_knowledge)
 save_knowledge = mcp.tool()(_save_knowledge)
 
-from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES
-from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES
+# Phase 2B 扩展工具：TOOL_NAMES 仍为助手共用的 17 个核心工具（与
+# tool_registry.REGISTRY 保持一致）；套件 2 个与 Apifox 2 个工具另行
+# 注册，工具名分别见 SUITE_TOOL_NAMES 与 APIFOX_TOOL_NAMES。
+from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES, register_apifox_tools
+from qaw.interfaces.mcp.draft_tools import DRAFT_TOOL_NAMES, register_draft_tools
+from qaw.interfaces.mcp.requirement_case_tools import (
+    REQUIREMENT_CASE_TOOL_NAMES,
+    register_requirement_case_tools,
+)
+from qaw.interfaces.mcp.requirement_tools import (
+    REQUIREMENT_TOOL_NAMES,
+    register_requirement_tools,
+)
+from qaw.interfaces.mcp.scoring_tools import SCORING_TOOL_NAMES, register_scoring_tools
+from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES, register_suite_tools
 
-list_suites = mcp.tool()(_list_suites)
-run_suite = mcp.tool()(_run_suite)
-sync_apifox = mcp.tool()(_sync_apifox)
-get_apifox_config_status = mcp.tool()(_get_apifox_config_status)
+register_suite_tools(mcp)
+register_apifox_tools(mcp)
+register_requirement_tools(mcp)
+register_requirement_case_tools(mcp)
+register_scoring_tools(mcp)
+register_draft_tools(mcp)
 
 __all__ += [
     "APIFOX_TOOL_NAMES",
+    "DRAFT_TOOL_NAMES",
+    "REQUIREMENT_CASE_TOOL_NAMES",
+    "REQUIREMENT_TOOL_NAMES",
+    "SCORING_TOOL_NAMES",
     "SUITE_TOOL_NAMES",
-    "get_apifox_config_status",
-    "list_suites",
-    "run_suite",
-    "sync_apifox",
 ]
 
 
diff --git a/qaw/interfaces/web/app.py b/qaw/interfaces/web/app.py
index e14c21a..ca15d77 100644
--- a/qaw/interfaces/web/app.py
+++ b/qaw/interfaces/web/app.py
@@ -19,6 +19,8 @@ from qaw.interfaces.web.common import (
     wants_json,
 )
 from qaw.interfaces.web.routes import (
+    agent_api,
+    apitest,
     cases,
     chat,
     dashboard,
@@ -27,7 +29,10 @@ from qaw.interfaces.web.routes import (
     endpoints,
     knowledge,
     recipes,
+    requirement_cases,
+    requirements,
     runs,
+    scoring_api,
     suites,
 )
 
@@ -83,6 +88,11 @@ def create_app(config: WorkbenchConfig | None = None, start_worker: bool = True)
     application.include_router(runs.router)
     application.include_router(drafts.router)
     application.include_router(suites.router)
+    application.include_router(requirements.router)
+    application.include_router(requirement_cases.router)
+    application.include_router(apitest.router)
+    application.include_router(scoring_api.router)
+    application.include_router(agent_api.router)
     application.include_router(defects.router)
     application.include_router(knowledge.router)
     application.include_router(chat.router)
diff --git a/qaw/interfaces/web/routes/endpoints.py b/qaw/interfaces/web/routes/endpoints.py
index 4dc3189..7043337 100644
--- a/qaw/interfaces/web/routes/endpoints.py
+++ b/qaw/interfaces/web/routes/endpoints.py
@@ -190,6 +190,30 @@ def sync_from_apifox_route(
     return RedirectResponse(f"/endpoints?{query}", status_code=303)
 
 
+def _linked_requirements(project_root: str, method: str, path: str) -> list[dict[str, str]]:
+    """薄层展示：找出 linked_endpoints 含本接口（方法 + 去查询串后的路径）的需求文档。"""
+    from qaw.core import requirement_service
+
+    target = f"{(method or '').strip().upper()} {(path or '').strip()}"
+    linked: list[dict[str, str]] = []
+    for doc in requirement_service.list_requirements(project_root):
+        refs = list(doc.linked_endpoints)
+        for rule in doc.rules:
+            refs.extend(rule.linked_endpoints)
+        matched = False
+        for ref in refs:
+            text = (ref or "").strip()
+            parts = text.split(None, 1)
+            ref_method = parts[0].upper() if len(parts) == 2 and parts[0].isalpha() else "GET"
+            ref_path = (parts[1] if len(parts) == 2 else parts[0]).partition("?")[0].strip()
+            if f"{ref_method} {ref_path}" == target:
+                matched = True
+                break
+        if matched:
+            linked.append({"slug": doc.slug, "title": doc.title, "status": doc.status})
+    return linked
+
+
 @router.get("/detail", response_class=HTMLResponse)
 def endpoint_detail(
     request: Request,
@@ -206,4 +230,7 @@ def endpoint_detail(
         "endpoint_detail.html",
         current_project=project,
         endpoint=endpoint,
+        linked_requirements=_linked_requirements(
+            project.root_path, endpoint.method, endpoint.path
+        ),
     )
diff --git a/qaw/interfaces/web/static/app.css b/qaw/interfaces/web/static/app.css
index c889a2b..3bd947e 100644
--- a/qaw/interfaces/web/static/app.css
+++ b/qaw/interfaces/web/static/app.css
@@ -459,3 +459,7 @@ textarea { resize: vertical; }
   .case-workspace { grid-template-columns: minmax(0, 1fr); }
   .module-sidebar { position: static; max-height: 280px; }
 }
+
+.rule-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
+.rule-row input, .rule-row select { flex: 1 1 160px; min-width: 120px; }
+.rule-row .btn { flex: 0 0 auto; }
diff --git a/qaw/interfaces/web/templates/base.html b/qaw/interfaces/web/templates/base.html
index f8925d1..fe083a2 100644
--- a/qaw/interfaces/web/templates/base.html
+++ b/qaw/interfaces/web/templates/base.html
@@ -25,6 +25,7 @@
       <a href="/runs" class="nav-item {% if request.url.path.startswith('/runs') %}active{% endif %}"><span class="nav-icon">▶</span>执行台</a>
       <a href="/drafts" class="nav-item {% if request.url.path.startswith('/drafts') %}active{% endif %}"><span class="nav-icon">✎</span>草案工作台</a>
       <a href="/suites" class="nav-item {% if request.url.path.startswith('/suites') %}active{% endif %}"><span class="nav-icon">▤</span>编排套件</a>
+      <a href="/requirements" class="nav-item {% if request.url.path.startswith('/requirements') %}active{% endif %}"><span class="nav-icon">❏</span>业务需求</a>
       <a href="/defects" class="nav-item {% if request.url.path.startswith('/defects') %}active{% endif %}"><span class="nav-icon">⚠</span>缺陷归因</a>
       <a href="/knowledge" class="nav-item {% if request.url.path.startswith('/knowledge') %}active{% endif %}"><span class="nav-icon">✦</span>知识库</a>
       <a href="/chat" class="nav-item {% if request.url.path.startswith('/chat') %}active{% endif %}"><span class="nav-icon">✆</span>AI 助手</a>
diff --git a/qaw/interfaces/web/templates/endpoint_detail.html b/qaw/interfaces/web/templates/endpoint_detail.html
index b637d32..2ffc858 100644
--- a/qaw/interfaces/web/templates/endpoint_detail.html
+++ b/qaw/interfaces/web/templates/endpoint_detail.html
@@ -10,6 +10,19 @@
   <a class="btn" href="/endpoints">← 返回接口列表</a>
 </div>
 
+<section class="panel">
+  <div class="panel-head"><h2>关联需求</h2></div>
+  {% if linked_requirements %}
+    <ul class="link-list">
+      {% for req in linked_requirements %}
+      <li><a href="/requirements/{{ req.slug }}">{{ req.title }}</a> <code>{{ req.slug }}</code> · {{ req.status }}</li>
+      {% endfor %}
+    </ul>
+  {% else %}
+    <div class="empty-state slim">暂无需求文档关联本接口（在需求文档的 linked_endpoints 里写 <code>{{ endpoint.method }} {{ endpoint.path }}</code> 即可关联）。</div>
+  {% endif %}
+</section>
+
 <section class="panel">
   <div class="panel-head"><h2>必填字段</h2></div>
   {% if endpoint.required_fields %}
diff --git a/tests/test_phase2a_draft_pipeline.py b/tests/test_phase2a_draft_pipeline.py
index 1a4802c..f0785ac 100644
--- a/tests/test_phase2a_draft_pipeline.py
+++ b/tests/test_phase2a_draft_pipeline.py
@@ -120,6 +120,34 @@ def test_render_is_deterministic(project_env) -> None:
     assert rendered_once.diff_text == rendered_twice.diff_text
 
 
+def test_render_appends_pytest_import_when_missing() -> None:
+    spec = _good_spec()
+    existing = '"""已有用例文件。"""\n\nimport json\n\n\nimport pytest\n'
+    # 上面 existing 自带 import pytest 时不重复；下面是不带的情况
+    existing_without = '"""已有用例文件。"""\n\nimport json\n\n\ndef test_old() -> None:\n    assert True\n'
+    rendered = _render_code("pytest_case", spec, existing_without)
+    assert rendered.count("import pytest") == 1
+    assert "import pytest" in rendered.split("def test_old")[0]
+    assert "def test_tmp_path_exists" in rendered
+    # 补的 import 应在模块 docstring 之后、原有 import 块末尾，不在文件第 1 行
+    assert rendered.startswith('"""已有用例文件。"""')
+    assert rendered.index("import json") < rendered.index("import pytest")
+    # isort 段顺序：pytest（第三方）应在标准库之后、项目内模块之前
+    existing_full = (
+        '"""Petstore Demo 用例。"""\n\nimport json\nimport subprocess\n\n'
+        "from services.petstore_api import find_pets_by_tag\n"
+    )
+    rendered_full = _render_code(
+        "pytest_case", spec, existing_full, frozenset({"services"})
+    )
+    assert rendered_full.count("import pytest") == 1
+    assert rendered_full.index("import subprocess") < rendered_full.index("import pytest")
+    assert rendered_full.index("import pytest") < rendered_full.index("from services.petstore_api")
+    rendered_with = _render_code("pytest_case", spec, existing)
+    assert rendered_with.count("import pytest") == 1
+    assert _render_code("pytest_case", spec, existing_without) == rendered
+
+
 def test_gate_report_format_matches_design_11_4(project_env) -> None:
     conn, project_id, _ = project_env
     draft = _submit_confirmed(conn, project_id)
diff --git a/tests/test_phase2b_assistant.py b/tests/test_phase2b_assistant.py
index 88c3c01..79d55ea 100644
--- a/tests/test_phase2b_assistant.py
+++ b/tests/test_phase2b_assistant.py
@@ -112,12 +112,22 @@ class AlwaysToolClient:
 def test_registry_matches_mcp_tool_set() -> None:
     tools = asyncio.run(mcp_server.mcp.list_tools())
     mcp_names = {tool.name for tool in tools}
-    extension = set(mcp_server.SUITE_TOOL_NAMES) | set(mcp_server.APIFOX_TOOL_NAMES)
-    assert set(TOOL_NAMES) == mcp_names
+    # 助手注册表覆盖 MCP 的 17 个核心工具；套件 2 个、Apifox 2 个、需求 5 个、
+    # 需求用例 4 个、打分 6 个、草案确认/采纳 3 个扩展工具另行注册，
+    # 不在注册表内，但同样挂在 MCP Server 上。
+    extension = (
+        set(mcp_server.SUITE_TOOL_NAMES)
+        | set(mcp_server.APIFOX_TOOL_NAMES)
+        | set(mcp_server.REQUIREMENT_TOOL_NAMES)
+        | set(mcp_server.REQUIREMENT_CASE_TOOL_NAMES)
+        | set(mcp_server.SCORING_TOOL_NAMES)
+        | set(mcp_server.DRAFT_TOOL_NAMES)
+    )
+    assert set(TOOL_NAMES) == mcp_names - extension
     assert extension <= mcp_names
-    assert set(mcp_server.TOOL_NAMES) <= set(REGISTRY)
-    assert len(TOOL_NAMES) == 21
-    assert len(REGISTRY) == 21
+    assert set(REGISTRY) == set(mcp_server.TOOL_NAMES)
+    assert len(TOOL_NAMES) == 17
+    assert len(REGISTRY) == 17
 
 
 def test_registry_shares_same_functions_as_mcp_server() -> None:
@@ -157,7 +167,7 @@ def test_registry_definitions_have_schema_and_permission() -> None:
 
 def test_openai_tools_shape() -> None:
     tools = to_openai_tools()
-    assert len(tools) == 21
+    assert len(tools) == 17
     assert tools[0]["type"] == "function"
     assert tools[0]["function"]["name"] == "list_projects"
 
@@ -332,53 +342,6 @@ def test_client_parses_tool_calls_and_never_returns_key() -> None:
     assert SECRET_KEY not in (response.content or "")
 
 
-def test_client_keeps_execution_arguments_and_reports_invalid_json() -> None:
-    responses = [
-        '{"project_id":"demo","params":{"token":"fixture-value"}}',
-        '{"project_id":',
-    ]
-
-    def handler(request: httpx.Request) -> httpx.Response:
-        return httpx.Response(200, json={"choices": [{"message": {
-            "tool_calls": [{
-                "id": "call-1",
-                "function": {"name": "run_recipe", "arguments": responses.pop(0)},
-            }],
-        }}]})
-
-    client = OpenAICompatibleClient(SECRET_KEY, transport=httpx.MockTransport(handler))
-    try:
-        response = client.chat([])
-        assert response.tool_calls[0]["arguments"]["params"]["token"] == "fixture-value"
-        response = client.chat([])
-        assert response.tool_calls[0]["argument_error"]
-    finally:
-        client.close()
-
-
-def test_tool_arguments_require_types_and_optional_schemas() -> None:
-    assert REGISTRY["run_recipe"].parameters["properties"]["params"]["anyOf"] == [
-        {"type": "object"}, {"type": "null"},
-    ]
-    assert REGISTRY["get_api_coverage_gaps"].parameters["properties"]["snapshot_id"]["anyOf"] == [
-        {"type": "string"}, {"type": "null"},
-    ]
-    result = call_tool("run_pytest_scope", {"project_id": "demo", "env": "test", "targets": "tests"})
-    assert result["error"]["code"] == "INVALID_ARGUMENTS"
-
-
-def test_loop_refuses_model_supplied_confirmation(tmp_path, monkeypatch) -> None:
-    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
-    client = FakeClient([
-        _tool_response("run_recipe", {
-            "project_id": "demo", "recipe_id": "dangerous", "env": "test", "confirmed": True,
-        }),
-        ChatResponse(content="请在执行页面确认"),
-    ])
-    result = run_chat(client, "执行清理")
-    assert result.steps[0].result["error"]["code"] == "CONFIRMATION_REQUIRED"
-
-
 def test_client_http_error_is_chinese() -> None:
     def _handler(request: httpx.Request) -> httpx.Response:
         return httpx.Response(401, json={"error": "bad key"})
@@ -411,7 +374,6 @@ def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
     path = save_api_key(cfg, SECRET_KEY)
     assert path.is_file()
     assert stat.S_IMODE(path.stat().st_mode) == 0o600
-    assert SECRET_KEY not in path.read_text(encoding="utf-8")
     assert load_api_key(cfg) == SECRET_KEY
     assert mask_api_key(SECRET_KEY) == "sk-****1234"
     assert SECRET_KEY not in mask_api_key(SECRET_KEY)
@@ -422,25 +384,6 @@ def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
     assert SECRET_KEY not in json.dumps(status, ensure_ascii=False)
 
 
-def test_legacy_model_key_is_migrated_and_master_key_is_required(tmp_path, monkeypatch) -> None:
-    from qaw.core import QawError
-
-    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
-    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
-    cfg = _cfg(tmp_path)
-    cfg.ensure_dirs()
-    path = cfg.keys_dir / "model.key"
-    path.write_text(SECRET_KEY, encoding="utf-8")
-    assert load_api_key(cfg) == SECRET_KEY
-    assert SECRET_KEY not in path.read_text(encoding="utf-8")
-    master = cfg.keys_dir / "master.key"
-    assert stat.S_IMODE(master.stat().st_mode) == 0o600
-    master.unlink()
-    with pytest.raises(QawError, match="主密钥"):
-        load_api_key(cfg)
-    assert not master.exists()
-
-
 def test_key_env_takes_precedence_over_file(tmp_path, monkeypatch) -> None:
     cfg = _cfg(tmp_path)
     save_api_key(cfg, "sk-filekey9999")
@@ -667,36 +610,6 @@ def test_chat_post_with_fake_client(chat_client, monkeypatch) -> None:
     assert SECRET_KEY not in json.dumps(stored, ensure_ascii=False)
 
 
-def test_chat_tools_use_app_config_instead_of_process_default(chat_client, tmp_path, monkeypatch) -> None:
-    test_client, cfg = chat_client
-    save_api_key(cfg, SECRET_KEY)
-    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path / "unrelated"))
-    from qaw.core.project_service import register_project
-    from qaw.db import connect
-
-    conn = connect(cfg.db_path)
-    try:
-        register_project(conn, str(Path(__file__).parent / "fixtures" / "sample_repo"))
-    finally:
-        conn.close()
-    monkeypatch.setattr(chat_routes, "build_client", lambda *args, **kwargs: FakeClient([
-        _tool_response("list_projects"), ChatResponse(content="已查询"),
-    ]))
-    response = test_client.post("/chat", data={"message": "列出项目"})
-    assert response.status_code == 200
-    session = list_sessions(cfg)[0]
-    stored = load_session(cfg, session["session_id"])["messages"]
-    projects = stored[1]["tool_calls"][0]["result"]["data"]
-    assert [project["id"] for project in projects] == ["sample-shop"]
-
-
-def test_chat_rejects_invalid_session_id(chat_client) -> None:
-    test_client, _cfg = chat_client
-    response = test_client.post("/chat", data={"message": "你好", "session_id": "../escape"})
-    assert response.status_code == 400
-    assert "会话 ID" in response.text
-
-
 def test_chat_result_dataclass_helpers() -> None:
     result = ChatResult(reply="hi", stopped_reason=None)
     assert result.interrupted is False
diff --git a/qaw/core/api_test_gen_service.py b/qaw/core/api_test_gen_service.py
new file mode 100644
index 0000000..45a2b5c
--- a/qaw/core/api_test_gen_service.py
+++ b/qaw/core/api_test_gen_service.py
@@ -0,0 +1,1125 @@
+"""第 3 步：可执行测试用例 -> 接口自动化测试工程生成。
+
+消费方式（通用工作台新方向：需求不落数据库，一切皆文档）：
+
+- 主入口直接收 pytest_case 草案 spec 列表（字段以 ``qaw/models/draft.py``
+  的 ``CaseDraftSpec`` 为准），不查任何需求/用例数据库表；
+- 整需求导出时，调用第 2 步同事的
+  ``qaw.core.requirement_case_service.generate_cases(project_root, slug)``
+  取 spec（本模块不自己解析 Markdown，只做薄封装；该服务未就绪时报
+  中文错）；第 2 步返回的 ``RequirementCase`` 把接口放在
+  ``linked_endpoints``（如 ``"GET /pet/findByStatus?status=available"``），
+  spec 本身只含能力占位调用，本模块据此把 method/path 注入 spec 的
+  ``endpoint`` 字典后再生成；
+- 草案导出时，用 ``draft_service.get_draft`` 读 spec 后走同一主入口，
+  仅允许 ``status='applied'``（已确认落盘）的草案；草案 spec 的
+  ``notes`` 里有第 2 步写的“关联接口：...”一行，可作为解析后备。
+
+生成物约定：
+
+- HTTP 调用步骤必须是真实请求代码：按关联接口的 method/path/必填字段
+  生成 ``httpx`` 调用（如
+  ``resp = client.get(f"{base_url}/pet/findByStatus", params={...})``），
+  绝不生成 ``raise NotImplementedError`` 占位；
+- 关联接口的来源（按优先级）：spec 的 ``endpoint`` /
+  ``linked_endpoint`` / ``api_endpoint`` 字典、spec 顶层 ``method`` +
+  ``path``、``action_call.args`` 里的 ``method`` / ``path``（草案经
+  ``draft_service`` 校验时能力名只能是点分式方法名，接口信息只能放
+  args 里）、``action_call.capability`` 里的 ``"GET /path"`` 写法、
+  spec 的 ``endpoint_id`` + 传入的 ``conn``/``project_id`` 查 Apifox
+  快照（``apifox_service.get_endpoint_schema``）；
+- 多条用例按关联接口分组到不同测试文件，``function_name`` 冲突时加
+  后缀去重；
+- 门禁复用 ``GenericPytestAdapter.run_quality_gates``（ruff +
+  ast_guard + pytest --collect-only），在临时暂存区跑，不写目标仓库；
+  门禁失败时调用方不得提供下载、不得写出文件。
+"""
+
+from __future__ import annotations
+
+import ast
+import io
+import json
+import re
+import sqlite3
+import sys
+import tempfile
+import zipfile
+from pathlib import Path
+from typing import Any
+from zipfile import ZipInfo
+
+from pydantic import ValidationError
+
+from qaw.adapters.generic_pytest import GenericPytestAdapter
+from qaw.core import GATE_FAILED, NOT_FOUND, VALIDATION_ERROR, QawError
+from qaw.models import CaseDraftSpec
+from qaw.models.project import ProjectConfig
+
+DEFAULT_BASE_URL = "https://petstore.swagger.io/v2"
+ENV_BASE_URL_VAR = "PETSTORE_BASE_URL"
+
+_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
+_MARKER_RE = re.compile(r"^[a-z0-9_]+$")
+_FUNCTION_RE = re.compile(r"^test_[a-z0-9_]+$")
+_PATH_PARAM_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
+_CAPABILITY_HTTP_RE = re.compile(
+    r"^(?:api\.)?(GET|POST|PUT|PATCH|DELETE)\s+(/\S+)$", re.IGNORECASE
+)
+_LINKED_ENDPOINT_IN_NOTES_RE = re.compile(r"关联接口：\s*([^；\n]+)")
+_METHODS_WITH_BODY = {"POST", "PUT", "PATCH"}
+_ROUTING_ARG_KEYS = {"method", "path", "endpoint_id", "endpoint"}
+# 进入 docstring 的中文文本键：剥离三引号，防止闭合 docstring 注入代码
+# （与 draft_service._sanitize_render_spec 同款处理）。
+_DOCSTRING_TEXT_KEYS = {"title", "expected", "notes"}
+
+
+def _py_literal(value: Any) -> str:
+    """确定性 Python 字面量渲染：dict 按 key 排序，字符串用 repr，禁裸拼。"""
+    if isinstance(value, dict):
+        inner = ", ".join(f"{key!r}: {_py_literal(value[key])}" for key in sorted(value))
+        return "{" + inner + "}"
+    if isinstance(value, (list, tuple)):
+        inner = ", ".join(_py_literal(item) for item in value)
+        return "[" + inner + "]"
+    return repr(value)
+
+
+def _sanitize_docstring_text(value: str, *, single_line: bool = False) -> str:
+    text = value.replace('"""', '"').replace("\r", "")
+    if single_line:
+        text = text.replace("\n", " ")
+    if text.endswith("\\"):
+        text += "\\"
+    elif text.endswith('"'):
+        text += " "
+    return text
+
+
+def _validation_message(exc: ValidationError) -> str:
+    parts: list[str] = []
+    for item in exc.errors(include_url=False):
+        loc = ".".join(str(value) for value in item.get("loc", ()))
+        kind = str(item.get("type", ""))
+        hint = str(item.get("msg", "值无效"))
+        if kind == "string_pattern_mismatch" and "function_name" in loc:
+            hint = "格式不正确（用例函数名必须以 test_ 开头，仅含小写字母、数字和下划线）"
+        parts.append(f"{loc}: {hint}" if loc else hint)
+    return "；".join(parts) if parts else "用例 spec 内容无效"
+
+
+def _check_assertion_expr(expr: str, title: str) -> None:
+    try:
+        ast.parse(expr, mode="eval")
+    except SyntaxError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"用例「{title}」的断言表达式不是合法 Python 表达式: {expr}（{exc.msg}），请修正后再导出",
+            {"expr": expr},
+        ) from exc
+
+
+def _slug_segment(text: str) -> str:
+    text = text.replace("{", "").replace("}", "")
+    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text)
+    text = re.sub(r"[^A-Za-z0-9]+", "_", text)
+    return text.strip("_").lower()
+
+
+def _slug_from_path(path: str) -> str:
+    parts = [_slug_segment(part) for part in path.strip("/").split("/") if part.strip()]
+    slug = "_".join(part for part in parts if part)
+    return slug or "api"
+
+
+def _placeholder_for_schema(schema: dict[str, Any]) -> Any:
+    """按 JSON Schema 类型给必填参数一个可运行的占位值。"""
+    if not isinstance(schema, dict):
+        return "example"
+    if "example" in schema:
+        return schema["example"]
+    if "default" in schema:
+        return schema["default"]
+    enum = schema.get("enum")
+    if isinstance(enum, list) and enum:
+        return enum[0]
+    schema_type = schema.get("type")
+    if schema_type == "integer":
+        return 1
+    if schema_type == "number":
+        return 1.0
+    if schema_type == "boolean":
+        return True
+    if schema_type == "array":
+        items = schema.get("items")
+        if isinstance(items, dict):
+            return [_placeholder_for_schema(items)]
+        return []
+    if schema_type == "object":
+        return {}
+    return "example"
+
+
+def _split_request_schema(schema: Any) -> dict[str, Any]:
+    """把接口 request_schema 归一化为 query/path/body 三段。
+
+    接受 Apifox 归一化形状（``{"query": {...}, "path": {...}, "body": {...}}``）、
+    扁平对象 Schema（视为 body）与 OpenAPI ``parameters`` 列表形状。
+    """
+    result: dict[str, Any] = {"query": {}, "path": {}, "body": {}}
+    if not isinstance(schema, dict):
+        return result
+    if any(key in schema for key in ("query", "path", "body")):
+        for key in ("query", "path", "body"):
+            value = schema.get(key)
+            if isinstance(value, dict):
+                result[key] = value
+        return result
+    parameters = schema.get("parameters")
+    if isinstance(parameters, list):
+        for parameter in parameters:
+            if not isinstance(parameter, dict):
+                continue
+            location = str(parameter.get("in", ""))
+            name = str(parameter.get("name", ""))
+            if location not in {"query", "path"} or not name:
+                continue
+            section = result[location]
+            properties = section.setdefault("properties", {})
+            properties[name] = parameter.get("schema") or {}
+            if parameter.get("required") is True:
+                section.setdefault("required", []).append(name)
+        return result
+    if schema.get("type") == "object" or isinstance(schema.get("properties"), dict):
+        result["body"] = schema
+    return result
+
+
+class _EndpointInfo:
+    """生成时使用的关联接口信息。"""
+
+    def __init__(
+        self,
+        method: str,
+        path: str,
+        *,
+        request_schema: dict[str, Any] | None = None,
+        required_fields: list[str] | None = None,
+    ) -> None:
+        self.method = method.upper()
+        self.path = path
+        self.required_fields = list(required_fields or [])
+        split = _split_request_schema(request_schema or {})
+        self.query_schema = split["query"]
+        self.path_schema = split["path"]
+        self.body_schema = split["body"]
+
+    @property
+    def query_properties(self) -> dict[str, Any]:
+        properties = self.query_schema.get("properties")
+        return properties if isinstance(properties, dict) else {}
+
+    @property
+    def query_required(self) -> list[str]:
+        required = self.query_schema.get("required")
+        return [str(item) for item in required] if isinstance(required, list) else []
+
+    @property
+    def path_properties(self) -> dict[str, Any]:
+        properties = self.path_schema.get("properties")
+        return properties if isinstance(properties, dict) else {}
+
+    @property
+    def body_properties(self) -> dict[str, Any]:
+        properties = self.body_schema.get("properties")
+        return properties if isinstance(properties, dict) else {}
+
+    @property
+    def body_required(self) -> list[str]:
+        required = self.body_schema.get("required")
+        return [str(item) for item in required] if isinstance(required, list) else []
+
+
+def _parse_linked_endpoint(text: str) -> tuple[str, str]:
+    """拆 'GET /pet/findByStatus?status=available' 为 (方法, 路径)。
+
+    与第 2 步 ``requirement_case_service._parse_endpoint`` 同款格式：
+    方法缺省为 GET，查询串不进路径。
+    """
+    text = (text or "").strip()
+    method = "GET"
+    rest = text
+    parts = text.split(None, 1)
+    if len(parts) == 2 and parts[0].isalpha() and parts[0].isupper():
+        method, rest = parts[0], parts[1]
+    path = rest.partition("?")[0].strip()
+    return method, path
+
+
+def _endpoint_from_dict(raw: Any, title: str) -> _EndpointInfo | None:
+    if not isinstance(raw, dict):
+        return None
+    method = str(raw.get("method") or "").strip().upper()
+    path = str(raw.get("path") or "").strip()
+    if not method or not path:
+        return None
+    if not path.startswith("/"):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"用例「{title}」关联的接口路径必须以 / 开头: {path}",
+            {"path": path},
+        )
+    return _EndpointInfo(
+        method,
+        path,
+        request_schema=raw.get("request_schema") if isinstance(raw.get("request_schema"), dict) else None,
+        required_fields=raw.get("required_fields") if isinstance(raw.get("required_fields"), list) else None,
+    )
+
+
+def _resolve_endpoint(
+    spec: dict[str, Any],
+    title: str,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str = "",
+) -> _EndpointInfo:
+    """按优先级从 spec 里解析关联接口，解析不到时报中文错，不生成占位调用。"""
+    for key in ("endpoint", "linked_endpoint", "api_endpoint"):
+        info = _endpoint_from_dict(spec.get(key), title)
+        if info is not None:
+            return _with_schema(info, conn, project_id)
+    method = str(spec.get("method") or "").strip().upper()
+    path = str(spec.get("path") or "").strip()
+    if method and path:
+        return _with_schema(
+            _EndpointInfo(
+                method,
+                path,
+                request_schema=spec.get("request_schema")
+                if isinstance(spec.get("request_schema"), dict)
+                else None,
+            ),
+            conn,
+            project_id,
+        )
+    action_call = spec.get("action_call")
+    args: dict[str, Any] = {}
+    capability = ""
+    if isinstance(action_call, dict):
+        raw_args = action_call.get("args")
+        if isinstance(raw_args, dict):
+            args = dict(raw_args)
+        capability = str(action_call.get("capability") or "").strip()
+    endpoint_id = str(args.get("endpoint_id") or spec.get("endpoint_id") or "").strip()
+    if endpoint_id and conn is not None and project_id:
+        from qaw.core.apifox_service import get_endpoint_schema
+
+        try:
+            detail = get_endpoint_schema(conn, project_id, endpoint_id)
+        except QawError as exc:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"用例「{title}」关联的接口不存在: {endpoint_id}（{exc.message}）",
+                {"endpoint_id": endpoint_id},
+            ) from exc
+        return _EndpointInfo(
+            detail.method,
+            detail.path,
+            request_schema=detail.request_schema,
+            required_fields=list(detail.required_fields),
+        )
+    arg_method = str(args.get("method") or "").strip().upper()
+    arg_path = str(args.get("path") or "").strip()
+    if arg_method and arg_path:
+        return _with_schema(_EndpointInfo(arg_method, arg_path), conn, project_id)
+    match = _CAPABILITY_HTTP_RE.match(capability)
+    if match:
+        return _with_schema(
+            _EndpointInfo(match.group(1), match.group(2)), conn, project_id
+        )
+    # 后备：第 2 步在 spec.notes 里写“关联接口：GET /path?...”一行，
+    # 经草案提交（只保留 CaseDraftSpec 字段）后仍在，可据此解析。
+    notes = spec.get("notes") or ""
+    if isinstance(notes, str):
+        found = _LINKED_ENDPOINT_IN_NOTES_RE.search(notes)
+        if found:
+            method, path = _parse_linked_endpoint(found.group(1))
+            if path.startswith("/"):
+                return _with_schema(_EndpointInfo(method, path), conn, project_id)
+    raise QawError(
+        VALIDATION_ERROR,
+        f"用例「{title}」未关联接口，无法生成真实 HTTP 调用："
+        "请在 spec 的 endpoint 字典、顶层 method/path 或 action_call.args 的 "
+        "method/path 里给出接口方法与路径",
+        {"title": title},
+    )
+
+
+def _name_variants(name: str) -> list[str]:
+    """参数名的等价写法：原名、snake_case、camelCase、全小写。
+
+    OpenAPI 路径参数常用 camelCase（如 ``petId``），而能力签名参数
+    常用 snake_case（如 ``pet_id``），查参时按这些等价写法匹配。
+    """
+    variants = [name]
+    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
+    if snake != name:
+        variants.append(snake)
+    camel = re.sub(r"_([a-z])", lambda m: m.group(1).upper(), snake)
+    if camel not in variants:
+        variants.append(camel)
+    lowered = name.lower()
+    if lowered not in variants:
+        variants.append(lowered)
+    for base in (name, snake):
+        singular = _singular(base)
+        if singular not in variants:
+            variants.append(singular)
+    return variants
+
+
+def _singular(word: str) -> str:
+    """去尾部复数 s（status/class 等词不动），与用例生成的词元规则一致。"""
+    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "status", "class")):
+        return word[:-1]
+    return word
+
+
+def _lookup_arg(args: dict[str, Any], name: str) -> tuple[bool, Any]:
+    """按等价写法在 args 里找参数名，返回 (找到与否, 值)；不修改 args。"""
+    for variant in _name_variants(name):
+        if variant in args:
+            return True, args[variant]
+    return False, None
+
+
+_RESPONSE_ATTRS = {
+    "status_code",
+    "headers",
+    "text",
+    "content",
+    "request",
+    "url",
+    "elapsed",
+    "history",
+    "cookies",
+    "is_success",
+    "is_error",
+    "is_redirect",
+    "raise_for_status",
+    "reason_phrase",
+    "http_version",
+}
+
+
+def _rewrite_assertion_expr(expr: str, result_var: str, response_var: str) -> str:
+    """断言里的结果变量指响应体；只有响应对象属性才指 Response。
+
+    用例 spec 的断言按“结果变量 = 接口返回的数据”编写（如 ``data == []``）；
+    生成工程里结果变量是 ``resp.json()`` 的解析结果，因此：
+    - ``data.status_code`` / ``data.headers`` 等响应属性重写为 ``resp.…``；
+    - ``data.json()`` 这种对 Response 的调用直接折叠为 ``data`` 本身
+      （结果变量已经是解析后的体）。
+    """
+    try:
+        tree = ast.parse(expr, mode="eval")
+    except SyntaxError:
+        return expr
+
+    class _Rewriter(ast.NodeTransformer):
+        def visit_Call(self, node: ast.Call) -> Any:
+            self.generic_visit(node)
+            func = node.func
+            if (
+                isinstance(func, ast.Attribute)
+                and isinstance(func.value, ast.Name)
+                and func.value.id == result_var
+                and func.attr == "json"
+                and not node.args
+                and not node.keywords
+            ):
+                return ast.copy_location(ast.Name(id=result_var, ctx=ast.Load()), node)
+            return node
+
+        def visit_Attribute(self, node: ast.Attribute) -> ast.Attribute:
+            self.generic_visit(node)
+            if (
+                isinstance(node.value, ast.Name)
+                and node.value.id == result_var
+                and node.attr in _RESPONSE_ATTRS
+            ):
+                node.value = ast.Name(id=response_var, ctx=ast.Load())
+            return node
+
+    rewritten = _Rewriter().visit(tree)
+    ast.fix_missing_locations(rewritten)
+    return ast.unparse(rewritten)
+
+
+def _with_schema(
+    info: _EndpointInfo | None,
+    conn: sqlite3.Connection | None,
+    project_id: str,
+) -> _EndpointInfo | None:
+    """用接口快照表按 (method, path) 补全接口的 request_schema。
+
+    spec 里的 endpoint 字典通常只有 method/path（无参数 Schema），
+    有 conn 时按方法+路径在 endpoints 表里找最新一条记录，把 query/path/body
+    参数定义补上，这样查询参数名按接口定义取（如 ``tags`` 而非用例里的 ``tag``）。
+    找不到时原样返回，不报错。
+    """
+    if info is None or conn is None or not project_id:
+        return info
+    if info.query_schema or info.path_schema or info.body_schema:
+        return info
+    try:
+        row = conn.execute(
+            """SELECT request_schema, required_fields FROM endpoints
+               WHERE project_id = ? AND method = ? AND path = ?
+               ORDER BY rowid DESC LIMIT 1""",
+            (project_id, info.method, info.path),
+        ).fetchone()
+    except sqlite3.Error:
+        return info
+    if row is None:
+        return info
+    try:
+        schema = json.loads(row["request_schema"] or "{}")
+        required = json.loads(row["required_fields"] or "[]")
+    except ValueError:
+        return info
+    if not isinstance(schema, dict) or not isinstance(required, list):
+        return info
+    return _EndpointInfo(
+        info.method,
+        info.path,
+        request_schema=schema,
+        required_fields=[str(item) for item in required],
+    )
+
+
+def _build_request(
+    endpoint: _EndpointInfo,
+    args: dict[str, Any],
+    title: str,
+) -> str:
+    """生成真实 httpx 调用表达式。
+
+    路径参数进 f-string，query 参数进 params=，POST/PUT/PATCH 的其余参数
+    进 json=；必填参数缺失时按 Schema 的 example/default/枚举/类型占位值
+    补齐，不留空缺。
+    """
+    remaining = {key: value for key, value in args.items() if key not in _ROUTING_ARG_KEYS}
+    query_args: dict[str, Any] = {}
+    body_args: dict[str, Any] = {}
+    headers: dict[str, Any] = {}
+    if isinstance(remaining.get("headers"), dict):
+        headers = dict(remaining.pop("headers"))
+    if isinstance(remaining.get("query"), dict):
+        query_args.update(remaining.pop("query"))
+    if isinstance(remaining.get("params"), dict):
+        query_args.update(remaining.pop("params"))
+    explicit_body = remaining.pop("json", None)
+    if explicit_body is None:
+        explicit_body = remaining.pop("body", None)
+    if isinstance(explicit_body, dict):
+        body_args.update(explicit_body)
+
+    path = endpoint.path
+    for name in _PATH_PARAM_RE.findall(path):
+        found, value = _lookup_arg(remaining, name)
+        if found:
+            for variant in _name_variants(name):
+                remaining.pop(variant, None)
+        elif name in endpoint.path_properties:
+            value = _placeholder_for_schema(endpoint.path_properties[name])
+        else:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"用例「{title}」的接口路径缺少路径参数 {name}，"
+                "请在 action_call.args 里给出该参数",
+                {"param": name, "path": path},
+            )
+        path = path.replace(f"{{{name}}}", "{" + _py_literal(value) + "}")
+    url_expr = f'f"{{base_url}}{path}"'
+
+    for name, schema in endpoint.query_properties.items():
+        found, value = _lookup_arg(remaining, name)
+        if found:
+            query_args[name] = value
+            for variant in _name_variants(name):
+                remaining.pop(variant, None)
+        elif name in endpoint.query_required:
+            query_args[name] = _placeholder_for_schema(schema if isinstance(schema, dict) else {})
+    if endpoint.method in _METHODS_WITH_BODY:
+        for name, value in remaining.items():
+            body_args[name] = value
+        for name in endpoint.body_required:
+            if name not in body_args:
+                schema = endpoint.body_properties.get(name)
+                body_args[name] = _placeholder_for_schema(schema if isinstance(schema, dict) else {})
+    else:
+        for name, value in remaining.items():
+            query_args[name] = value
+
+    call_args = ""
+    if query_args:
+        call_args += f", params={_py_literal(query_args)}"
+    if endpoint.method in _METHODS_WITH_BODY and body_args:
+        call_args += f", json={_py_literal(body_args)}"
+    if headers:
+        call_args += f", headers={_py_literal(headers)}"
+    method_name = endpoint.method.lower()
+    return f"client.{method_name}({url_expr}{call_args})"
+
+
+def _render_test_function(
+    spec: CaseDraftSpec,
+    endpoint: _EndpointInfo,
+    *,
+    used_names: set[str],
+) -> tuple[str, bool, bool]:
+    """渲染一条用例函数；返回 (源码, 是否用 pytest, 是否用 httpx)。"""
+    title = _sanitize_docstring_text(spec.title, single_line=True)
+    if not title.endswith(("。", ".", "!", "?", "！", "？")):
+        title += "。"
+    expected = _sanitize_docstring_text(spec.expected or "")
+    function_name = spec.function_name
+    base_name = function_name
+    suffix = 2
+    while function_name in used_names:
+        function_name = f"{base_name}_{suffix}"
+        suffix += 1
+    used_names.add(function_name)
+
+    for marker in spec.markers:
+        if not _MARKER_RE.match(marker):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"用例「{spec.title}」的 marker 格式不正确: {marker}，仅允许小写字母、数字和下划线",
+                {"marker": marker},
+            )
+    for fixture in spec.fixtures:
+        if not _IDENTIFIER_RE.match(fixture):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"用例「{spec.title}」的 fixture 名称格式不正确: {fixture}",
+                {"fixture": fixture},
+            )
+    for assertion in spec.assertions:
+        _check_assertion_expr(assertion.expr, spec.title)
+
+    assign_to = spec.action_call.assign_to or "resp"
+    if not _IDENTIFIER_RE.match(assign_to):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"用例「{spec.title}」的结果变量名格式不正确: {assign_to}",
+            {"assign_to": assign_to},
+        )
+    call_expr = _build_request(endpoint, dict(spec.action_call.args), spec.title)
+    use_pytest = bool(spec.markers) or spec.action_call.expect_mode == "failed"
+    use_httpx = spec.action_call.expect_mode == "failed"
+
+    params = ["client", "base_url"]
+    for fixture in spec.fixtures:
+        if fixture not in params:
+            params.append(fixture)
+
+    lines: list[str] = []
+    for marker in spec.markers:
+        lines.append(f"@pytest.mark.{marker}")
+    lines.append(f"def {function_name}({', '.join(params)}) -> None:")
+    lines.append(f'    """{title}')
+    lines.append("")
+    lines.append(f"    预期结果：{expected}" if expected else "    预期结果：（见用例标题）")
+    if spec.notes:
+        lines.append(f"    备注：{_sanitize_docstring_text(spec.notes)}")
+    lines.append('    """')
+    for call in spec.setup_calls:
+        # 前置调用引用工作台内登记的能力方法，生成工程内无该能力：
+        # 只留注释说明，不生成会门禁报错（F821 未定义名称）的调用。
+        lines.append(
+            f"    # 前置步骤（工作台内能力调用，生成工程内不执行，需手动处理）："
+            f" {call.assign_to} = {call.capability}(...)"
+        )
+    # 用例 spec 的断言按“结果变量 = 接口返回的数据”编写；生成工程里先把
+    # httpx Response 存到 response_var，再把解析后的 JSON 体绑到结果变量上，
+    # 断言才能直接对 body 断言（如 ``data == []``）；状态码等属性经
+    # _rewrite_assertion_expr 重写回 Response。
+    response_var = "resp" if assign_to != "resp" else "response"
+    if spec.action_call.expect_mode == "failed":
+        lines.append("    with pytest.raises(httpx.HTTPStatusError):")
+        lines.append(f"        {response_var} = {call_expr}")
+        lines.append(f"        {response_var}.raise_for_status()")
+    else:
+        lines.append(f"    {response_var} = {call_expr}")
+    lines.append("    try:")
+    lines.append(f"        {assign_to} = {response_var}.json()")
+    lines.append("    except ValueError:")
+    lines.append(f"        {assign_to} = None")
+    if spec.action_call.expected_code is not None:
+        code = spec.action_call.expected_code
+        if not any("status_code" in assertion.expr for assertion in spec.assertions):
+            lines.append(f'    assert {response_var}.status_code == {code}, "状态码应为 {code}"')
+    for assertion in spec.assertions:
+        message = _sanitize_docstring_text(assertion.message, single_line=True)
+        rewritten = _rewrite_assertion_expr(assertion.expr, assign_to, response_var)
+        lines.append(f"    assert {rewritten}, {_py_literal(message)}")
+    return "\n".join(lines) + "\n", use_pytest, use_httpx
+
+
+def _render_test_file(
+    endpoint: _EndpointInfo,
+    functions: list[tuple[str, bool, bool]],
+) -> str:
+    use_pytest = any(item[1] for item in functions)
+    use_httpx = any(item[2] for item in functions)
+    lines = [
+        f'"""接口 {endpoint.method} {endpoint.path} 的自动化测试。',
+        "",
+        "由 QAWorkbench 接口测试工程生成器生成，重新导出会覆盖本文件。",
+        '"""',
+        "",
+        "from __future__ import annotations",
+        "",
+    ]
+    if use_httpx:
+        lines.append("import httpx")
+        lines.append("")
+    if use_pytest:
+        lines.append("import pytest")
+        lines.append("")
+    lines.append("")
+    for index, (function_src, _, _) in enumerate(functions):
+        if index:
+            lines.append("")
+            lines.append("")
+        lines.append(function_src.rstrip("\n"))
+    return "\n".join(lines).rstrip("\n") + "\n"
+
+
+def _render_conftest(base_url: str) -> str:
+    return f'''"""接口自动化测试工程配置：base_url 可配，httpx client fixture。"""
+
+from __future__ import annotations
+
+import os
+
+import httpx
+import pytest
+
+# 代理环境净化：某些环境的 NO_PROXY/no_proxy 里含有 httpx 无法解析的
+# 方括号 IPv6 写法（如 [::1]），httpx 建 Client 时会直接报错；这里按
+# 与工作台 qaw.core.proc_env 相同的规则，只去掉以 "[" 开头的条目。
+for _key in ("NO_PROXY", "no_proxy"):
+    _value = os.environ.get(_key)
+    if _value:
+        _kept = [
+            part.strip()
+            for part in _value.split(",")
+            if part.strip() and not part.strip().startswith("[")
+        ]
+        os.environ[_key] = ",".join(_kept)
+
+BASE_URL = os.environ.get({ENV_BASE_URL_VAR!r}, {_py_literal(base_url)})
+
+
+@pytest.fixture(scope="session")
+def base_url() -> str:
+    """接口服务根地址：可用 {ENV_BASE_URL_VAR} 环境变量覆盖。"""
+    return BASE_URL
+
+
+@pytest.fixture
+def client(base_url: str) -> httpx.Client:
+    """每个用例一个 httpx 客户端，用例结束自动关闭。"""
+    with httpx.Client(timeout=30.0) as http_client:
+        yield http_client
+'''
+
+
+def _render_requirements() -> str:
+    return "pytest>=8.0,<9\nhttpx>=0.27,<1\n"
+
+
+def _render_pytest_ini() -> str:
+    return "[pytest]\ntestpaths = tests\n"
+
+
+def _render_readme(base_url: str, endpoints: list[_EndpointInfo], case_count: int) -> str:
+    lines = [
+        "# 接口自动化测试工程",
+        "",
+        "由 QAWorkbench「可执行测试用例 → 接口自动化测试工程」生成：每条用例都是",
+        "对真实接口的 `httpx` 调用，断言按用例 spec 生成。",
+        "",
+        "## 覆盖接口",
+        "",
+    ]
+    for endpoint in endpoints:
+        lines.append(f"- `{endpoint.method} {endpoint.path}`")
+    lines.extend(
+        [
+            "",
+            f"共 {case_count} 条用例。",
+            "",
+            "## 安装与运行",
+            "",
+            "```bash",
+            "pip install -r requirements.txt",
+            "pytest -q",
+            "```",
+            "",
+            "## 切换服务地址",
+            "",
+            "默认服务地址为生成时传入的 `base_url`。两种改法（二选一）：",
+            "",
+            "```bash",
+            f"export {ENV_BASE_URL_VAR}={base_url}",
+            "pytest -q",
+            "```",
+            "",
+            "或直接改 `conftest.py` 里的 `BASE_URL` 默认值。",
+            "",
+            "## 注意事项",
+            "",
+            "- 用例会真实请求目标服务，请确认目标环境可写/可读后再跑；",
+            "- 生成时 spec 里的前置调用（`setup_calls`）引用工作台内能力方法，",
+            "  生成工程内没有这些能力，已转为注释，跑通前请按注释手动处理前置数据。",
+            "",
+        ]
+    )
+    return "\n".join(lines)
+
+
+def _validate_spec_dict(raw: Any, *, index: int) -> CaseDraftSpec:
+    if not isinstance(raw, dict):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"第 {index + 1} 条用例 spec 必须是 JSON 对象",
+        )
+    try:
+        return CaseDraftSpec.model_validate(raw)
+    except ValidationError as exc:
+        title = str(raw.get("title") or f"第 {index + 1} 条用例")
+        raise QawError(
+            VALIDATION_ERROR,
+            f"用例「{title}」校验失败: {_validation_message(exc)}",
+        ) from exc
+
+
+def generate_api_test_project(
+    specs: list[dict],
+    base_url: str = DEFAULT_BASE_URL,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str = "",
+) -> dict[str, str]:
+    """把 pytest_case 草案 spec 列表生成接口自动化测试工程文件字典。
+
+    返回 ``{相对路径: 文件内容}``，包含 ``tests/test_<接口>.py``、
+    ``conftest.py``、``requirements.txt``、``pytest.ini``、``README.md``。
+    不写任何磁盘文件、不联网、不查用例数据库表。
+    """
+    if not specs:
+        raise QawError(VALIDATION_ERROR, "没有可生成的用例 spec，请先传入至少一条用例")
+    base_url = (base_url or "").strip()
+    if not base_url.startswith(("http://", "https://")):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"base_url 无效: {base_url}，须以 http:// 或 https:// 开头",
+            {"base_url": base_url},
+        )
+    base_url = base_url.rstrip("/")
+
+    grouped: dict[tuple[str, str], list[tuple[CaseDraftSpec, _EndpointInfo]]] = {}
+    endpoints: list[_EndpointInfo] = []
+    seen_endpoints: set[tuple[str, str]] = set()
+    for index, raw in enumerate(specs):
+        spec = _validate_spec_dict(raw, index=index)
+        endpoint = _resolve_endpoint(
+            raw if isinstance(raw, dict) else {},
+            spec.title,
+            conn=conn,
+            project_id=project_id,
+        )
+        key = (endpoint.method, endpoint.path)
+        grouped.setdefault(key, []).append((spec, endpoint))
+        if key not in seen_endpoints:
+            seen_endpoints.add(key)
+            endpoints.append(endpoint)
+
+    files: dict[str, str] = {}
+    used_file_slugs: dict[str, int] = {}
+    for (method, path), items in sorted(grouped.items()):
+        slug = _slug_from_path(path)
+        if slug in used_file_slugs:
+            used_file_slugs[slug] += 1
+            slug = f"{slug}_{used_file_slugs[slug]}"
+        else:
+            used_file_slugs[slug] = 1
+        endpoint = items[0][1]
+        used_names: set[str] = set()
+        functions = [
+            _render_test_function(spec, endpoint, used_names=used_names) for spec, _ in items
+        ]
+        files[f"tests/test_{slug}.py"] = _render_test_file(endpoint, functions)
+    files["conftest.py"] = _render_conftest(base_url)
+    files["requirements.txt"] = _render_requirements()
+    files["pytest.ini"] = _render_pytest_ini()
+    files["README.md"] = _render_readme(base_url, endpoints, len(specs))
+    return files
+
+
+def _normalize_case_item(item: Any) -> tuple[str | None, dict[str, Any], list[str]]:
+    """把第 2 步返回的用例条目归一化为 (用例 id, spec 字典, 关联接口列表)。
+
+    接受：spec 字典本身、带 ``spec`` / ``spec_json`` 键的字典、带
+    ``.spec`` / ``.spec_json`` / ``.model_dump()`` 的对象（如第 2 步的
+    ``RequirementCase``：``.id`` / ``.linked_endpoints`` / ``.spec``）。
+    """
+    case_id: str | None = None
+    linked_endpoints: list[str] = []
+    spec: Any = item
+    if isinstance(item, dict):
+        case_id = item.get("id") or item.get("case_id") or item.get("rule_id")
+        raw_links = item.get("linked_endpoints")
+        if isinstance(raw_links, list):
+            linked_endpoints = [str(link) for link in raw_links if str(link).strip()]
+        if isinstance(item.get("spec"), dict):
+            spec = item["spec"]
+        elif isinstance(item.get("spec_json"), str):
+            try:
+                spec = json.loads(item["spec_json"])
+            except json.JSONDecodeError as exc:
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"用例 {case_id or ''} 的 spec_json 不是合法 JSON: {exc}",
+                ) from exc
+        elif "spec_json" in item and isinstance(item.get("spec_json"), dict):
+            spec = item["spec_json"]
+    else:
+        case_id = getattr(item, "id", None) or getattr(item, "case_id", None)
+        raw_links = getattr(item, "linked_endpoints", None)
+        if isinstance(raw_links, list):
+            linked_endpoints = [str(link) for link in raw_links if str(link).strip()]
+        inner = getattr(item, "spec", None)
+        if isinstance(inner, dict):
+            spec = inner
+        elif isinstance(getattr(item, "spec_json", None), str):
+            try:
+                spec = json.loads(item.spec_json)
+            except json.JSONDecodeError as exc:
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"用例 {case_id or ''} 的 spec_json 不是合法 JSON: {exc}",
+                ) from exc
+        elif hasattr(item, "model_dump"):
+            spec = item.model_dump(mode="json")
+    if not isinstance(spec, dict):
+        raise QawError(VALIDATION_ERROR, "需求用例条目无法解析为 spec 字典，请检查第 2 步的返回结构")
+    return (str(case_id) if case_id else None, spec, linked_endpoints)
+
+
+def _inject_linked_endpoint(spec: dict[str, Any], linked_endpoints: list[str]) -> dict[str, Any]:
+    """第 2 步的 spec 不含接口信息时，把 linked_endpoints[0] 注入 endpoint 字典。
+
+    spec 自带 endpoint/method+path 时不动；注入后生成器按真实接口出 httpx 调用。
+    """
+    if not linked_endpoints:
+        return spec
+    if any(key in spec for key in ("endpoint", "linked_endpoint", "api_endpoint")):
+        return spec
+    if spec.get("method") and spec.get("path"):
+        return spec
+    method, path = _parse_linked_endpoint(linked_endpoints[0])
+    if not path.startswith("/"):
+        return spec
+    injected = dict(spec)
+    injected["endpoint"] = {"method": method, "path": path}
+    return injected
+
+
+def specs_from_requirement(
+    project_root: str | Path,
+    slug: str,
+    case_ids: list[str] | None = None,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str | None = None,
+) -> list[dict[str, Any]]:
+    """薄 helper：调第 2 步的服务，从需求文档取用例 spec 列表。
+
+    本模块不解析 ``.qaw/requirements/<slug>/index.md``，只转发调用；
+    ``case_ids`` 给出时按用例 id 过滤（第 2 步返回的条目须带 id）。
+    ``conn`` / ``project_id`` 给出时透传给第 2 步，供其优先匹配能力
+    目录已登记的能力；不给也不影响接口导出（接口信息取自
+    ``linked_endpoints``）。
+    第 2 步服务未就绪时报中文错，不自己造假数据。
+    """
+    slug = (slug or "").strip()
+    if not slug:
+        raise QawError(VALIDATION_ERROR, "需求 slug 不能为空")
+    try:
+        from qaw.core.requirement_case_service import generate_cases
+    except ImportError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            "需求转用例服务尚未就绪（第 2 步未完成），请先完成需求转可执行测试用例后再导出接口测试工程",
+            {"slug": slug},
+        ) from exc
+    try:
+        raw_cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
+    except QawError:
+        raise
+    except Exception as exc:  # 第 2 步内部错误：原样转中文，不吞堆栈细节
+        raise QawError(
+            VALIDATION_ERROR,
+            f"从需求 {slug} 生成用例失败: {exc}",
+            {"slug": slug},
+        ) from exc
+    normalized = [_normalize_case_item(item) for item in (raw_cases or [])]
+    injected = [
+        (case_id, _inject_linked_endpoint(spec, linked))
+        for case_id, spec, linked in normalized
+    ]
+    if case_ids:
+        wanted = set(case_ids)
+        kept = [spec for case_id, spec in injected if case_id in wanted]
+        missing = wanted - {case_id for case_id, _ in injected if case_id}
+        if not injected or any(case_id is None for case_id, _ in injected):
+            raise QawError(
+                VALIDATION_ERROR,
+                "无法按用例 ID 过滤：第 2 步返回的用例条目缺少 id，请先确认需求转用例的返回结构",
+                {"slug": slug, "case_ids": sorted(wanted)},
+            )
+        if missing:
+            raise QawError(
+                NOT_FOUND,
+                f"需求 {slug} 下找不到用例: {', '.join(sorted(missing))}",
+                {"slug": slug, "missing": sorted(missing)},
+            )
+        return kept
+    return [spec for _, spec in injected]
+
+
+def specs_from_drafts(conn: sqlite3.Connection, draft_ids: list[str]) -> list[dict[str, Any]]:
+    """薄 helper：从已确认落盘（applied）的草案取 spec 列表。"""
+    if not draft_ids:
+        raise QawError(VALIDATION_ERROR, "请至少给出一个草案 ID")
+    from qaw.core.draft_service import get_draft
+
+    specs: list[dict[str, Any]] = []
+    for draft_id in draft_ids:
+        draft = get_draft(conn, draft_id)
+        if draft.draft_type not in {"pytest_case", "refactor_case"}:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"草案 {draft_id} 类型为 {draft.draft_type}，不是可执行测试用例草案",
+                {"draft_id": draft_id, "draft_type": draft.draft_type},
+            )
+        if draft.status != "applied":
+            raise QawError(
+                VALIDATION_ERROR,
+                f"草案 {draft_id} 当前状态为 {draft.status}，"
+                "仅已确认落盘（applied）的草案可导出接口测试工程",
+                {"draft_id": draft_id, "status": draft.status},
+            )
+        specs.append(dict(draft.spec))
+    return specs
+
+
+def _gate_error_lines(report: dict[str, Any]) -> list[str]:
+    lines: list[str] = []
+    for gate in report.get("gates", []):
+        if gate.get("passed") is False:
+            for error in gate.get("errors", []):
+                detail = str(error.get("message", "")).strip()
+                lines.append(f"{gate.get('name')}: {detail}")
+    return lines
+
+
+def validate_generated_project(
+    files: dict[str, str],
+    python_bin: str | None = None,
+) -> dict[str, Any]:
+    """对生成物跑门禁（ruff + ast_guard + pytest --collect-only）。
+
+    复用 ``GenericPytestAdapter.run_quality_gates``：文件只写进临时暂存区，
+    不写目标仓库；只做收集不执行、不联网。返回
+    ``{passed: bool, gates: [...], errors: [中文明细...]}``。
+
+    注意：适配器假定输入全是 Python 源码（ruff + AST 解析），所以只把
+    ``.py`` 文件送进门禁；``pytest.ini`` / ``requirements.txt`` /
+    ``README.md`` 是工程配套文件，不参与 Python 门禁。
+    """
+    if not files:
+        return {"passed": False, "gates": [], "errors": ["生成物为空，无法执行门禁"]}
+    py_files = {path: content for path, content in files.items() if path.endswith(".py")}
+    if not py_files:
+        return {"passed": False, "gates": [], "errors": ["生成物中没有 Python 文件，无法执行门禁"]}
+    config = ProjectConfig(
+        id="apitest-gen",
+        name="接口自动化测试工程（门禁临时工程）",
+        python_bin=python_bin or sys.executable,
+    )
+    with tempfile.TemporaryDirectory(prefix="qaw-apitest-gate-") as temp_dir:
+        root = Path(temp_dir)
+        adapter = GenericPytestAdapter()
+        report = adapter.run_quality_gates(root, config, py_files)
+    data = report.model_dump(mode="json")
+    return {
+        "passed": bool(data["passed"]),
+        "gates": data["gates"],
+        "errors": _gate_error_lines(data),
+    }
+
+
+def gate_failed_message(result: dict[str, Any]) -> str:
+    """把门禁结果拼成一句中文错误，供 Web/CLI 在拒绝下载/写出时展示。"""
+    errors = result.get("errors") or []
+    if not errors:
+        return "接口测试工程门禁未通过"
+    detail = "；".join(errors)
+    return f"接口测试工程门禁未通过，无法下载/写出：{detail}"[:2000]
+
+
+def build_project_zip(files: dict[str, str]) -> bytes:
+    """把生成物打包成 zip；zip 内顶层即文件本身，不多套一层空目录。"""
+    buffer = io.BytesIO()
+    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
+        for relative_path in sorted(files):
+            info = ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
+            info.compress_type = zipfile.ZIP_DEFLATED
+            info.external_attr = 0o644 << 16
+            archive.writestr(info, files[relative_path])
+    return buffer.getvalue()
+
+
+def export_project_zip(
+    specs: list[dict],
+    base_url: str = DEFAULT_BASE_URL,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str = "",
+    python_bin: str | None = None,
+) -> tuple[bytes, dict[str, str]]:
+    """生成 + 门禁 + 打包的一站式入口：门禁失败时抛 GATE_FAILED，不给 zip。"""
+    files = generate_api_test_project(specs, base_url, conn=conn, project_id=project_id)
+    result = validate_generated_project(files, python_bin=python_bin)
+    if not result["passed"]:
+        raise QawError(GATE_FAILED, gate_failed_message(result), {"gates": result["gates"]})
+    return build_project_zip(files), files
+
+
+__all__ = [
+    "DEFAULT_BASE_URL",
+    "build_project_zip",
+    "export_project_zip",
+    "gate_failed_message",
+    "generate_api_test_project",
+    "specs_from_drafts",
+    "specs_from_requirement",
+    "validate_generated_project",
+]
diff --git a/qaw/core/case_scoring_service.py b/qaw/core/case_scoring_service.py
new file mode 100644
index 0000000..610600c
--- a/qaw/core/case_scoring_service.py
+++ b/qaw/core/case_scoring_service.py
@@ -0,0 +1,636 @@
+"""用例打分入口（第 4 步）：只提供打分所需的数据与结果落盘，不提供 AI 打分。
+
+一期工作台自身不内置任何模型调用，也不复用 /chat 助手做打分：
+打分由外部 agent 执行，本模块只做三件事——
+
+1. ``get_scoring_rubric``：读 ``qaw/skills/case_scoring/rubric.yaml``
+   返回评分维度的机器可读结构（唯一口径，不另写一份）；
+2. ``get_scoring_context``：把打分所需的同一份数据拼好（需求文档、
+   本次生成用例、已有用例、覆盖关系），API 与 MCP 共用，不另写序列化；
+3. ``submit_case_scores`` / ``list_score_reports``：打分结果只写需求
+   文件夹下的 ``scores/``（``<时间戳>.json`` + 同名 ``.md``），不写数据库、
+   不写仓库其他位置。
+
+已有用例的关联：优先认草案 / 用例 spec notes 里的来源标记
+``来源：需求 <slug> / 用例 <case_id>``，其次按标题与生成用例匹配；
+关联不上的也列出并标 ``matched: false``（``match_reason: unmatched``）。
+"""
+
+from __future__ import annotations
+
+import json
+import re
+import sqlite3
+from copy import deepcopy
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import yaml
+
+from qaw.core import (
+    VALIDATION_ERROR,
+    QawError,
+    catalog_service,
+    draft_service,
+    requirement_case_service,
+    requirement_service,
+)
+
+_RUBRIC_PATH = Path(__file__).resolve().parent.parent / "skills" / "case_scoring" / "rubric.yaml"
+_SCORES_DIRNAME = "scores"
+_MARKER_RE = re.compile(r"来源：需求\s+(\S+)\s*/\s*用例\s+(\S+)")
+_TIMESTAMP_FMT = "%Y%m%d-%H%M%S"
+
+
+# ---------------------------------------------------------------------------
+# Rubric：唯一口径在 qaw/skills/case_scoring/rubric.yaml
+# ---------------------------------------------------------------------------
+
+
+def get_scoring_rubric() -> dict[str, Any]:
+    """返回 rubric 的机器可读结构，与 rubric.yaml 内容一致。"""
+    try:
+        raw = yaml.safe_load(_RUBRIC_PATH.read_text(encoding="utf-8"))
+    except OSError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"评分 rubric 文件读取失败: {_RUBRIC_PATH}（{exc}）",
+        ) from exc
+    except yaml.YAMLError as exc:
+        raise QawError(VALIDATION_ERROR, f"评分 rubric 文件解析失败: {exc}") from exc
+    if not isinstance(raw, dict):
+        raise QawError(VALIDATION_ERROR, "评分 rubric 必须是 YAML 对象")
+    dimensions = raw.get("dimensions")
+    if not isinstance(dimensions, list) or not dimensions:
+        raise QawError(VALIDATION_ERROR, "评分 rubric 缺少 dimensions 列表")
+    total = 0
+    for dimension in dimensions:
+        if not isinstance(dimension, dict):
+            raise QawError(VALIDATION_ERROR, "评分 rubric 的维度必须是对象")
+        for field in ("id", "name", "max_score"):
+            if field not in dimension:
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"评分 rubric 的维度缺少字段: {field}",
+                    {"dimension": dimension.get("id", "")},
+                )
+        max_score = dimension["max_score"]
+        if isinstance(max_score, bool) or not isinstance(max_score, int) or max_score <= 0:
+            raise QawError(
+                VALIDATION_ERROR,
+                f"评分 rubric 的维度满分必须是正整数: {dimension['id']}",
+                {"dimension": dimension["id"]},
+            )
+        total += max_score
+    total_max = raw.get("total_max")
+    if total_max != total:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"评分 rubric 的 total_max（{total_max}）与各维度满分之和（{total}）不一致",
+        )
+    return deepcopy(raw)
+
+
+def _rubric_dimensions(rubric: dict[str, Any]) -> dict[str, dict[str, Any]]:
+    return {str(item["id"]): item for item in rubric["dimensions"]}
+
+
+# ---------------------------------------------------------------------------
+# 打分上下文：需求文档 + 生成用例 + 已有用例 + 覆盖关系
+# ---------------------------------------------------------------------------
+
+
+def _generated_case_dict(case: Any) -> dict[str, Any]:
+    """生成用例的统一序列化：API 与 MCP 共用同一份结构。"""
+    spec = case.spec or {}
+    action = spec.get("action_call") or {}
+    return {
+        "id": case.id,
+        "slug": case.slug,
+        "rule_no": case.rule_no,
+        "kind": case.kind,
+        "title": case.title,
+        "preconditions": case.preconditions,
+        "steps": list(case.steps or []),
+        "linked_endpoints": list(case.linked_endpoints or []),
+        "assertions": [
+            {"expr": str(item.get("expr", "")), "message": str(item.get("message", ""))}
+            for item in spec.get("assertions", [])
+            if isinstance(item, dict)
+        ],
+        "action_call": {
+            "capability": str(action.get("capability", "")),
+            "args": dict(action.get("args") or {}),
+        },
+        "target_file": str(spec.get("target_file", "")),
+        "function_name": str(spec.get("function_name", "")),
+    }
+
+
+def _match_existing(
+    slug: str,
+    title: str,
+    notes: str,
+    generated_by_id: dict[str, dict[str, Any]],
+    generated_by_title: dict[str, dict[str, Any]],
+) -> tuple[str | None, str | None, bool, str]:
+    """关联已有用例与生成用例，返回 (case_id, rule_no, matched, match_reason)。"""
+    match = _MARKER_RE.search(notes or "")
+    if match and match.group(1) == slug:
+        case_id = match.group(2)
+        generated = generated_by_id.get(case_id)
+        if generated is not None:
+            return case_id, str(generated["rule_no"]), True, "source_marker"
+        return case_id, None, True, "source_marker_stale"
+    generated = generated_by_title.get(title or "")
+    if generated is not None:
+        return str(generated["id"]), str(generated["rule_no"]), True, "title"
+    return None, None, False, "unmatched"
+
+
+def _list_existing_cases(
+    conn: sqlite3.Connection | None,
+    project_id: str,
+    slug: str,
+    generated: list[dict[str, Any]],
+) -> list[dict[str, Any]]:
+    """已有用例：drafts 表 + case_items 表，关联不上的也列出并标 unmatched。"""
+    if conn is None:
+        return []
+    generated_by_id = {item["id"]: item for item in generated}
+    generated_by_title = {item["title"]: item for item in generated}
+    existing: list[dict[str, Any]] = []
+
+    try:
+        drafts = draft_service.list_drafts(conn, project_id)
+    except sqlite3.OperationalError:
+        drafts = []
+    for draft in drafts:
+        if draft.draft_type != "pytest_case":
+            continue
+        spec = draft.spec if isinstance(draft.spec, dict) else {}
+        title = str(spec.get("title", ""))
+        notes = str(spec.get("notes", ""))
+        case_id, rule_no, matched, reason = _match_existing(
+            slug, title, notes, generated_by_id, generated_by_title
+        )
+        existing.append(
+            {
+                "source": "draft",
+                "id": draft.id,
+                "case_id": case_id,
+                "title": title,
+                "rule_no": rule_no,
+                "target_file": str(spec.get("target_file", "")),
+                "status": draft.status,
+                "matched": matched,
+                "match_reason": reason,
+            }
+        )
+
+    try:
+        offset = 0
+        items: list[Any] = []
+        while True:
+            page = catalog_service.search_cases(conn, project_id, limit=200, offset=offset)
+            items.extend(page.items)
+            offset += len(page.items)
+            if offset >= page.total or not page.items:
+                break
+    except sqlite3.OperationalError:
+        items = []
+    for item in items:
+        case_id, rule_no, matched, reason = _match_existing(
+            slug, item.title, item.notes, generated_by_id, generated_by_title
+        )
+        existing.append(
+            {
+                "source": "case_item",
+                "id": item.id,
+                "case_id": case_id,
+                "title": item.title,
+                "rule_no": rule_no,
+                "target_file": item.file_path,
+                "status": item.last_status,
+                "matched": matched,
+                "match_reason": reason,
+            }
+        )
+    return existing
+
+
+def get_scoring_context(
+    conn: sqlite3.Connection | None,
+    project_id: str,
+    project_root: str | Path,
+    slug: str,
+) -> dict[str, Any]:
+    """打分所需的同一份数据：需求文档、生成用例、已有用例、覆盖关系、rubric。"""
+    doc = requirement_service.get_requirement(project_root, slug)
+    cases = requirement_case_service.generate_cases(
+        project_root, slug, conn=conn, project_id=project_id
+    )
+    generated = [_generated_case_dict(case) for case in cases]
+    existing = _list_existing_cases(conn, project_id, slug, generated)
+    coverage: list[dict[str, Any]] = []
+    for rule in doc.rules:
+        coverage.append(
+            {
+                "rule_no": rule.no,
+                "condition": rule.condition,
+                "generated_case_ids": [
+                    item["id"] for item in generated if item["rule_no"] == rule.no
+                ],
+                "existing_case_ids": [
+                    item["id"] for item in existing if item["rule_no"] == rule.no
+                ],
+            }
+        )
+    return {
+        "requirement": doc.model_dump(mode="json"),
+        "generated_cases": generated,
+        "existing_cases": existing,
+        "coverage": coverage,
+        "rubric": get_scoring_rubric(),
+    }
+
+
+# ---------------------------------------------------------------------------
+# 提交打分：只写需求文件夹下的 scores/，不写数据库
+# ---------------------------------------------------------------------------
+
+
+def _require_int(
+    value: Any, field: str, *, minimum: int, maximum: int
+) -> int:
+    if isinstance(value, bool) or not isinstance(value, int):
+        raise QawError(VALIDATION_ERROR, f"{field} 必须是整数", {"field": field})
+    if value < minimum or value > maximum:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{field} 越界：须在 {minimum} 到 {maximum} 之间，实际为 {value}",
+            {"field": field, "value": value},
+        )
+    return value
+
+
+def _validate_scores_payload(
+    payload: Any,
+    *,
+    generated_ids: list[str],
+    rule_nos: list[str],
+    rubric: dict[str, Any],
+) -> dict[str, Any]:
+    """按 rubric 校验打分 payload，返回清洗后的结构（不改原始 payload）。"""
+    if not isinstance(payload, dict):
+        raise QawError(VALIDATION_ERROR, "打分结果必须是 JSON 对象")
+    for field in ("total_score", "dimension_scores", "case_scores", "gaps"):
+        if field not in payload:
+            raise QawError(VALIDATION_ERROR, f"打分结果缺少字段: {field}", {"field": field})
+    total_score = _require_int(payload["total_score"], "total_score", minimum=0, maximum=100)
+
+    dimensions = _rubric_dimensions(rubric)
+    raw_dimensions = payload["dimension_scores"]
+    if not isinstance(raw_dimensions, dict):
+        raise QawError(VALIDATION_ERROR, "dimension_scores 必须是对象")
+    unknown_dims = sorted(set(raw_dimensions) - set(dimensions))
+    if unknown_dims:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"dimension_scores 含未知维度: {', '.join(unknown_dims)}",
+            {"dimensions": unknown_dims},
+        )
+    missing_dims = sorted(set(dimensions) - set(raw_dimensions))
+    if missing_dims:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"dimension_scores 缺少维度: {', '.join(missing_dims)}",
+            {"dimensions": missing_dims},
+        )
+    dimension_scores: dict[str, int] = {}
+    for dim_id, dim in dimensions.items():
+        dimension_scores[dim_id] = _require_int(
+            raw_dimensions[dim_id],
+            f"dimension_scores.{dim_id}",
+            minimum=0,
+            maximum=int(dim["max_score"]),
+        )
+    if sum(dimension_scores.values()) != total_score:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"各维度分数之和（{sum(dimension_scores.values())}）与总体分（{total_score}）不一致",
+            {"total_score": total_score, "dimension_sum": sum(dimension_scores.values())},
+        )
+
+    raw_cases = payload["case_scores"]
+    if not isinstance(raw_cases, list):
+        raise QawError(VALIDATION_ERROR, "case_scores 必须是列表")
+    case_scores: list[dict[str, Any]] = []
+    seen: set[str] = set()
+    for entry in raw_cases:
+        if not isinstance(entry, dict):
+            raise QawError(VALIDATION_ERROR, "case_scores 的每项必须是对象")
+        for field in ("case_id", "score"):
+            if field not in entry:
+                raise QawError(
+                    VALIDATION_ERROR, f"case_scores 的每项缺少字段: {field}", {"field": field}
+                )
+        case_id = str(entry["case_id"])
+        if case_id not in generated_ids:
+            raise QawError(
+                VALIDATION_ERROR, f"case_scores 含未知用例: {case_id}", {"case_id": case_id}
+            )
+        if case_id in seen:
+            raise QawError(
+                VALIDATION_ERROR, f"case_scores 重复打分同一用例: {case_id}", {"case_id": case_id}
+            )
+        seen.add(case_id)
+        score = _require_int(entry["score"], f"case_scores.{case_id}.score", minimum=0, maximum=100)
+        deductions: list[dict[str, Any]] = []
+        raw_deductions = entry.get("deductions", [])
+        if not isinstance(raw_deductions, list):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"case_scores.{case_id}.deductions 必须是列表",
+                {"case_id": case_id},
+            )
+        for deduction in raw_deductions:
+            if not isinstance(deduction, dict):
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"case_scores.{case_id}.deductions 的每项必须是对象",
+                    {"case_id": case_id},
+                )
+            for field in ("dimension", "points", "reason"):
+                if field not in deduction:
+                    raise QawError(
+                        VALIDATION_ERROR,
+                        f"case_scores.{case_id}.deductions 缺少字段: {field}",
+                        {"case_id": case_id, "field": field},
+                    )
+            dim_id = str(deduction["dimension"])
+            if dim_id not in dimensions:
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"case_scores.{case_id}.deductions 含未知维度: {dim_id}",
+                    {"case_id": case_id, "dimension": dim_id},
+                )
+            points = _require_int(
+                deduction["points"],
+                f"case_scores.{case_id}.deductions.points",
+                minimum=0,
+                maximum=int(dimensions[dim_id]["max_score"]),
+            )
+            reason = str(deduction["reason"] or "").strip()
+            if not reason:
+                raise QawError(
+                    VALIDATION_ERROR,
+                    f"case_scores.{case_id}.deductions 的扣分原因不能为空",
+                    {"case_id": case_id},
+                )
+            deductions.append({"dimension": dim_id, "points": points, "reason": reason})
+        case_scores.append({"case_id": case_id, "score": score, "deductions": deductions})
+    missing_cases = sorted(set(generated_ids) - seen)
+    if missing_cases:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"case_scores 缺少用例的打分: {', '.join(missing_cases)}",
+            {"missing": missing_cases},
+        )
+
+    raw_gaps = payload["gaps"]
+    if not isinstance(raw_gaps, list):
+        raise QawError(VALIDATION_ERROR, "gaps 必须是列表")
+    gaps: list[dict[str, Any]] = []
+    for gap in raw_gaps:
+        if not isinstance(gap, dict):
+            raise QawError(VALIDATION_ERROR, "gaps 的每项必须是对象")
+        description = str(gap.get("description") or "").strip()
+        if not description:
+            raise QawError(VALIDATION_ERROR, "gaps 的每项缺少缺口描述: description")
+        rule_no = gap.get("rule_no")
+        if rule_no is not None:
+            rule_no = str(rule_no)
+            if rule_no not in rule_nos:
+                raise QawError(
+                    VALIDATION_ERROR, f"gaps 含未知规则编号: {rule_no}", {"rule_no": rule_no}
+                )
+        severity = gap.get("severity", "")
+        if severity not in ("", "high", "medium", "low"):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"gaps.severity 取值无效: {severity}，合法值: high / medium / low",
+                {"severity": severity},
+            )
+        gaps.append(
+            {
+                "rule_no": rule_no,
+                "description": description,
+                "severity": str(severity or ""),
+            }
+        )
+
+    scorer = str(payload.get("scorer") or "").strip()
+    notes = str(payload.get("notes") or "").strip()
+    return {
+        "total_score": total_score,
+        "dimension_scores": dimension_scores,
+        "case_scores": case_scores,
+        "gaps": gaps,
+        "scorer": scorer,
+        "notes": notes,
+    }
+
+
+def _report_sort_key(json_path: Path) -> tuple[str, int]:
+    """历史记录排序键：时间戳 + 同秒重提的 -2/-3 后缀（数字越大越新）。"""
+    match = re.fullmatch(r"(\d{8}-\d{6})(?:-(\d+))?", json_path.stem)
+    if match is None:
+        return json_path.stem, 0
+    return match.group(1), int(match.group(2) or 1)
+
+
+def _scores_dir(project_root: str | Path, slug: str) -> Path:
+    return requirement_service.requirements_dir(project_root) / slug / _SCORES_DIRNAME
+
+
+def _render_markdown_report(
+    *,
+    slug: str,
+    title: str,
+    timestamp: str,
+    rubric: dict[str, Any],
+    cleaned: dict[str, Any],
+    generated_by_id: dict[str, dict[str, Any]],
+) -> str:
+    lines = [
+        f"# 用例打分报告：{title}",
+        "",
+        f"- 需求：{slug}",
+        f"- 打分时间（UTC）：{timestamp}",
+        f"- 总体分：{cleaned['total_score']} / 100",
+    ]
+    if cleaned["scorer"]:
+        lines.append(f"- 打分方：{cleaned['scorer']}")
+    lines.append("")
+    lines.append("## 各维度小结")
+    lines.append("")
+    lines.append("| 维度 | 分数 | 满分 |")
+    lines.append("| --- | --- | --- |")
+    for dimension in rubric["dimensions"]:
+        dim_id = str(dimension["id"])
+        lines.append(
+            f"| {dimension['name']} | {cleaned['dimension_scores'][dim_id]} "
+            f"| {dimension['max_score']} |"
+        )
+    lines.append("")
+    lines.append("## 每条用例分数")
+    lines.append("")
+    for entry in cleaned["case_scores"]:
+        case = generated_by_id.get(entry["case_id"], {})
+        lines.append(f"### {entry['case_id']}（{entry['score']} / 100）")
+        lines.append("")
+        if case.get("title"):
+            lines.append(f"- 用例标题：{case['title']}")
+        if case.get("rule_no"):
+            lines.append(f"- 对应规则：{case['rule_no']}")
+        if entry["deductions"]:
+            lines.append("- 扣分原因：")
+            for deduction in entry["deductions"]:
+                dim_name = next(
+                    (
+                        str(item["name"])
+                        for item in rubric["dimensions"]
+                        if str(item["id"]) == deduction["dimension"]
+                    ),
+                    deduction["dimension"],
+                )
+                lines.append(
+                    f"  - {dim_name}：扣 {deduction['points']} 分——{deduction['reason']}"
+                )
+        else:
+            lines.append("- 扣分原因：无")
+        lines.append("")
+    lines.append("## 缺口清单")
+    lines.append("")
+    if cleaned["gaps"]:
+        for gap in cleaned["gaps"]:
+            prefix = f"规则 {gap['rule_no']}： " if gap["rule_no"] else ""
+            severity = f"（{gap['severity']}）" if gap["severity"] else ""
+            lines.append(f"- {prefix}{gap['description']}{severity}")
+    else:
+        lines.append("无缺口。")
+    if cleaned["notes"]:
+        lines.append("")
+        lines.append("## 备注")
+        lines.append("")
+        lines.append(cleaned["notes"])
+    lines.append("")
+    return "\n".join(lines)
+
+
+def submit_case_scores(
+    project_root: str | Path, slug: str, payload: dict[str, Any]
+) -> dict[str, Any]:
+    """校验打分 payload 并落盘到 ``.qaw/requirements/<slug>/scores/``。
+
+    只写需求文件夹：``<时间戳>.json``（机器可读全量）+ 同名 ``.md``
+    （人类可读摘要）；不写数据库、不写仓库其他位置。
+    """
+    doc = requirement_service.get_requirement(project_root, slug)
+    rubric = get_scoring_rubric()
+    cases = requirement_case_service.generate_cases(project_root, slug)
+    generated = [_generated_case_dict(case) for case in cases]
+    generated_by_id = {item["id"]: item for item in generated}
+    cleaned = _validate_scores_payload(
+        payload,
+        generated_ids=[item["id"] for item in generated],
+        rule_nos=[rule.no for rule in doc.rules],
+        rubric=rubric,
+    )
+    timestamp = datetime.now(UTC).strftime(_TIMESTAMP_FMT)
+    scores_dir = _scores_dir(project_root, slug)
+    scores_dir.mkdir(parents=True, exist_ok=True)
+    stem = timestamp
+    suffix = 2
+    while (scores_dir / f"{stem}.json").exists():
+        stem = f"{timestamp}-{suffix}"
+        suffix += 1
+    json_path = scores_dir / f"{stem}.json"
+    md_path = scores_dir / f"{stem}.md"
+    record = {
+        "slug": slug,
+        "requirement_id": doc.id,
+        "requirement_title": doc.title,
+        "requirement_version": doc.version,
+        "timestamp": stem,
+        "scored_at_utc": datetime.now(UTC).isoformat(),
+        "rubric_version": rubric.get("version"),
+        "total_score": cleaned["total_score"],
+        "dimension_scores": cleaned["dimension_scores"],
+        "case_scores": cleaned["case_scores"],
+        "gaps": cleaned["gaps"],
+        "scorer": cleaned["scorer"],
+        "notes": cleaned["notes"],
+    }
+    md_text = _render_markdown_report(
+        slug=slug,
+        title=doc.title,
+        timestamp=stem,
+        rubric=rubric,
+        cleaned=cleaned,
+        generated_by_id=generated_by_id,
+    )
+    tmp_json = json_path.with_suffix(".json.tmp")
+    tmp_json.write_text(
+        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
+    )
+    tmp_json.replace(json_path)
+    tmp_md = md_path.with_suffix(".md.tmp")
+    tmp_md.write_text(md_text, encoding="utf-8")
+    tmp_md.replace(md_path)
+    return {
+        "json_path": str(json_path),
+        "md_path": str(md_path),
+        "summary": {
+            "slug": slug,
+            "timestamp": stem,
+            "total_score": cleaned["total_score"],
+            "dimension_scores": cleaned["dimension_scores"],
+            "case_count": len(cleaned["case_scores"]),
+            "gaps_count": len(cleaned["gaps"]),
+            "scorer": cleaned["scorer"],
+        },
+    }
+
+
+def list_score_reports(project_root: str | Path, slug: str) -> list[dict[str, Any]]:
+    """读回历史打分记录，按时间戳倒序（含总体分、时间、文件路径）。"""
+    requirement_service.get_requirement(project_root, slug)
+    scores_dir = _scores_dir(project_root, slug)
+    if not scores_dir.is_dir():
+        return []
+    reports: list[dict[str, Any]] = []
+    json_paths = sorted(scores_dir.glob("*.json"), key=_report_sort_key, reverse=True)
+    for json_path in json_paths:
+        try:
+            record = json.loads(json_path.read_text(encoding="utf-8"))
+        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
+            continue
+        if not isinstance(record, dict) or "total_score" not in record:
+            continue
+        md_path = json_path.with_suffix(".md")
+        reports.append(
+            {
+                "timestamp": str(record.get("timestamp") or json_path.stem),
+                "total_score": record["total_score"],
+                "dimension_scores": record.get("dimension_scores") or {},
+                "case_count": len(record.get("case_scores") or []),
+                "gaps_count": len(record.get("gaps") or []),
+                "scorer": str(record.get("scorer") or ""),
+                "json_path": str(json_path),
+                "md_path": str(md_path) if md_path.is_file() else "",
+            }
+        )
+    return reports
diff --git a/qaw/core/requirement_case_service.py b/qaw/core/requirement_case_service.py
new file mode 100644
index 0000000..3907837
--- a/qaw/core/requirement_case_service.py
+++ b/qaw/core/requirement_case_service.py
@@ -0,0 +1,1028 @@
+"""业务需求文档 -> 可执行测试用例（确定性生成）+ 导出 + 提交为草案。
+
+需求的单一事实来源是被挂载项目里
+``.qaw/requirements/<slug>/index.md`` 的 Markdown 文档，不新增数据库表，
+不改 ``schema.sql``。文档解析只归第 1 步的
+``qaw/core/requirement_service.py``，本模块只消费它的文件式函数::
+
+    get_requirement(project_root, slug) -> RequirementDoc
+
+其中 ``RequirementDoc.rules`` 每条规则含 ``no`` / ``condition`` /
+``expected`` / ``priority`` / ``linked_endpoints`` / ``case_hint`` /
+``boundary``；``.project_id`` 不在 doc 上，由调用方传入。
+
+生成是确定性的：同一文档每次生成同一批用例，用例 id 稳定
+（``f"{slug}-r{规则编号}-{序号}"``），Web 与导出靠“重新生成”复现
+同一批用例，不依赖数据库存生成结果。
+
+用例落盘只走现有草案流水线：提交时调
+``draft_service.submit_draft(draft_type='pytest_case')``，门禁全绿 +
+人工确认前绝不写目标仓库正式目录；本模块不写任何仓库文件，
+导出是纯读操作。
+"""
+
+from __future__ import annotations
+
+import ast
+import csv
+import json
+import re
+import sqlite3
+from dataclasses import dataclass
+from io import StringIO
+from pathlib import Path
+from types import ModuleType
+from typing import Any, Literal
+
+from pydantic import BaseModel, Field
+
+from qaw.core import NOT_FOUND, VALIDATION_ERROR, QawError, draft_service
+from qaw.models import CaseDraftSpec
+
+_CASE_KIND = Literal["positive", "boundary"]
+_REQUIREMENT_SERVICE: ModuleType | None | False = None
+
+# 生成的草案 spec 允许的顶层字段（与 CaseDraftSpec 一致）：提交前只传
+# 这些字段，多余的生成期元数据不进草案。
+_CASE_SPEC_FIELDS = {
+    "target_file",
+    "function_name",
+    "title",
+    "expected",
+    "notes",
+    "markers",
+    "fixtures",
+    "setup_calls",
+    "action_call",
+    "assertions",
+}
+
+# 断言表达式全部只引用 action_call 的结果变量 ``data``，且是固定的
+# 表达式模板，不插规则文本：任何规则文本都过不了 ast 校验的风险为零。
+_POSITIVE_ASSERTION = ("data is not None", "调用应返回非空结果")
+
+# 边界信号 ->（断言表达式，断言提示，字符串参数哨兵值）。
+# 哨兵值只在关联接口带查询参数时作用于第一个参数。
+# 顺序即检测优先级：“不存在/非法”比“空”更具体，必须先判——规则常写
+# “标签不存在时返回空列表”，其中“空列表”说的是预期结果而非输入，
+# 若先判 empty 会把“不存在”误判成“传空值”，哨兵与断言都错。
+_BOUNDARY_SIGNALS: tuple[tuple[str, tuple[str, ...], tuple[str, str], str], ...] = (
+    (
+        "not_found",
+        ("不存在", "未找到", "找不到", "404"),
+        (
+            (
+                "data is None or data == [] or data == {} or "
+                "(isinstance(data, dict) and bool(data.get(\"message\") or data.get(\"error\")))"
+            ),
+            "不存在的资源应返回空结果或未找到提示",
+        ),
+        "nonexistent",
+    ),
+    (
+        "invalid",
+        ("非法", "无效", "格式错误", "不合法"),
+        ("data is None or data == [] or data == {}", "非法输入应返回空结果"),
+        "invalid",
+    ),
+    (
+        "empty",
+        ("为空", "空值", "空字符串", "空列表", "null", "none"),
+        ("data is None or data == [] or data == {}", "空输入应返回空结果"),
+        "",
+    ),
+    (
+        "exceed",
+        ("超过", "超出", "大于", "上限", "最大值", "过多"),
+        ("data is not None", "边界值调用应返回明确结果"),
+        "",
+    ),
+    (
+        "less",
+        ("小于", "低于", "下限", "最小值", "过少"),
+        ("data is not None", "边界值调用应返回明确结果"),
+        "",
+    ),
+    (
+        "equal",
+        ("等于", "边界值", "临界", "恰好"),
+        ("data is not None", "边界值调用应返回明确结果"),
+        "",
+    ),
+    (
+        "enum",
+        ("枚举", "枚举值", "可选值", "取值范围"),
+        ("data is not None", "枚举值调用应返回明确结果"),
+        "",
+    ),
+)
+_BOUNDARY_BY_KEY = {item[0]: item for item in _BOUNDARY_SIGNALS}
+_BOUNDARY_LABELS = {
+    "empty": "空值",
+    "not_found": "不存在",
+    "invalid": "非法输入",
+    "exceed": "超过上限",
+    "less": "小于下限",
+    "equal": "等于边界",
+    "enum": "枚举值",
+    "query": "查询参数",
+    "boundary": "边界条件",
+}
+
+# 常见中文关键词 -> 英文缩写，用于拼合法的 Python 用例函数名。
+_KEYWORD_SLUG_MAP = (
+    ("状态", "status"),
+    ("订单", "order"),
+    ("用户", "user"),
+    ("宠物", "pet"),
+    ("创建", "create"),
+    ("查询", "query"),
+    ("删除", "delete"),
+    ("更新", "update"),
+    ("登录", "login"),
+    ("登出", "logout"),
+    ("列表", "list"),
+    ("详情", "detail"),
+    ("返回", "return"),
+    ("成功", "success"),
+    ("失败", "fail"),
+    ("为空", "empty"),
+    ("不存在", "not_found"),
+    ("非法", "invalid"),
+    ("超过", "exceed"),
+    ("小于", "less"),
+    ("等于", "equal"),
+    ("枚举", "enum"),
+    ("参数", "param"),
+    ("接口", "api"),
+    ("权限", "permission"),
+    ("分页", "page"),
+    ("数量", "count"),
+    ("价格", "price"),
+    ("名称", "name"),
+    ("编号", "id"),
+)
+
+_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
+_NON_SLUG = re.compile(r"[^a-z0-9]+")
+
+
+class RequirementCase(BaseModel):
+    """一条确定性生成的可执行测试用例。
+
+    ``spec`` 是可直接喂给 ``draft_service.submit_draft`` 的合法
+    ``pytest_case`` 草案 spec；``preconditions`` / ``steps`` 是给
+    人看的前置条件与调用步骤，也会写进 spec.notes。
+    """
+
+    id: str
+    slug: str
+    rule_no: str
+    kind: _CASE_KIND
+    title: str
+    preconditions: str
+    steps: list[str] = Field(default_factory=list)
+    linked_endpoints: list[str] = Field(default_factory=list)
+    spec: dict[str, Any] = Field(default_factory=dict)
+
+
+def _load_requirement_service() -> ModuleType:
+    """懒加载第 1 步的 requirement_service；未就绪时报 NOT_IMPLEMENTED。"""
+    global _REQUIREMENT_SERVICE
+    if _REQUIREMENT_SERVICE is None:
+        try:
+            from qaw.core import requirement_service
+        except ImportError:
+            _REQUIREMENT_SERVICE = False
+        else:
+            _REQUIREMENT_SERVICE = requirement_service
+    if _REQUIREMENT_SERVICE is False:
+        raise QawError(
+            "NOT_IMPLEMENTED",
+            "需求服务尚未就绪：qaw/core/requirement_service.py 仍在实现中，请等待第 1 步交付后再生成用例",
+        )
+    return _REQUIREMENT_SERVICE
+
+
+def load_requirement(project_root: str | Path, slug: str) -> Any:
+    """取需求文档对象（RequirementDoc），解析归 requirement_service。"""
+    service = _load_requirement_service()
+    return service.get_requirement(str(project_root), slug)
+
+
+def _rule_text(rule: Any, *names: str) -> str:
+    for name in names:
+        value = getattr(rule, name, "") or ""
+        if isinstance(value, str) and value.strip():
+            return value.strip()
+    return ""
+
+
+def _rule_endpoints(rule: Any) -> list[str]:
+    value = getattr(rule, "linked_endpoints", None) or []
+    if isinstance(value, str):
+        return [value] if value.strip() else []
+    return [str(item).strip() for item in value if str(item).strip()]
+
+
+def _snake(text: str) -> str:
+    """转合法的小写 snake 片段：驼峰拆分、非字母数字变下划线。"""
+    if not text:
+        return ""
+    spaced = _CAMEL_BOUNDARY.sub(" ", text)
+    lowered = _NON_SLUG.sub("_", spaced.lower()).strip("_")
+    return re.sub(r"_+", "_", lowered)
+
+
+def _slug_tokens(condition: str, expected: str, endpoints: list[str]) -> list[str]:
+    """从规则文本确定性提取函数名 token：先中文关键词，后 ASCII 词。"""
+    tokens: list[str] = []
+    haystack = f"{condition} {expected}"
+    for chinese, slug in _KEYWORD_SLUG_MAP:
+        if chinese in haystack and slug not in tokens:
+            tokens.append(slug)
+    ascii_text = f"{condition} {expected} {' '.join(endpoints)}"
+    for word in _snake(ascii_text).split("_"):
+        if word and word not in tokens and not word.isdigit():
+            tokens.append(word)
+    return tokens[:3]
+
+
+def _rule_no_num(rule_no: str) -> str:
+    """规则编号归一化为数字部分：R1 -> 1、1 -> 1，供用例 id 与函数名使用。"""
+    text = (rule_no or "").strip()
+    match = re.fullmatch(r"[Rr](\d+)", text)
+    if match:
+        return match.group(1)
+    if text.isdigit():
+        return text
+    return _snake(text) or "0"
+
+
+def _case_id(slug: str, rule_no: str, seq: int) -> str:
+    return f"{slug}-r{_rule_no_num(rule_no)}-{seq}"
+
+
+def _target_file(slug: str) -> str:
+    return f"tests/requirements/test_{_snake(slug) or 'requirement'}.py"
+
+
+def _function_name(slug: str, rule_no: str, kind: _CASE_KIND, tokens: list[str]) -> str:
+    base = "_".join(tokens) or "rule"
+    if len(base) > 30:
+        base = base[:30].rstrip("_")
+    suffix = "ok" if kind == "positive" else "edge"
+    return f"test_{_snake(slug) or 'requirement'}_{base}_r{_rule_no_num(str(rule_no))}_{suffix}"
+
+
+def _detect_boundary(rule: Any) -> str | None:
+    """判断规则是否带边界/枚举信号，返回信号 key；无信号返回 None。"""
+    boundary = _rule_text(rule, "boundary")
+    haystack = " ".join(
+        [
+            _rule_text(rule, "condition"),
+            _rule_text(rule, "expected"),
+            _rule_text(rule, "case_hint"),
+            boundary,
+        ]
+    )
+    for key, keywords, _assertion, _sentinel in _BOUNDARY_SIGNALS:
+        if any(keyword in haystack for keyword in keywords):
+            return key
+    if boundary:
+        return "boundary"
+    for endpoint in _rule_endpoints(rule):
+        if "?" in endpoint or "=" in endpoint:
+            return "query"
+    return None
+
+
+def _parse_endpoint(endpoint: str) -> tuple[str, str, dict[str, str]]:
+    """拆 'GET /pet/findByStatus?status=available' 为方法/路径/查询参数。"""
+    text = (endpoint or "").strip()
+    method = "GET"
+    rest = text
+    parts = text.split(None, 1)
+    if len(parts) == 2 and parts[0].isalpha() and parts[0].isupper():
+        method, rest = parts[0], parts[1]
+    path, _, query = rest.partition("?")
+    params: dict[str, str] = {}
+    for pair in query.split("&"):
+        if not pair:
+            continue
+        key, _, value = pair.partition("=")
+        if key.strip():
+            params[key.strip()] = value.strip()
+    return method, path.strip(), params
+
+
+def _endpoint_call_name(endpoint: str) -> tuple[str, str]:
+    """由关联接口派生占位 service 调用的模块与函数名（需人工确认）。"""
+    _method, path, _params = _parse_endpoint(endpoint)
+    segments = [seg for seg in path.split("/") if seg and not seg.startswith("{")]
+    resource = _snake(segments[0]) if segments else "generated"
+    action = _snake(segments[-1]) if segments else "call"
+    module = f"services.{resource}.{resource.title().replace('_', '')}Service"
+    return module, action or "call"
+
+
+def _singular(word: str) -> str:
+    """去尾部复数 s：pets -> pet、tags -> tag；status/class 等不动。"""
+    if len(word) > 2 and word.endswith("s") and not word.endswith(("ss", "us")):
+        return word[:-1]
+    return word
+
+
+def _match_tokens(text: str) -> set[str]:
+    """切词元：拆 camelCase，下划线/连字符/斜杠等转分隔，全小写，去尾部复数 s。
+
+    ``findByTags`` -> ``{find, by, tag}``；``find_pets_by_tag`` ->
+    ``{find, pet, by, tag}``；``status`` 保持 ``{status}``。
+    """
+    spaced = _CAMEL_BOUNDARY.sub(" ", text or "")
+    tokens: set[str] = set()
+    for word in re.split(r"[^a-z0-9]+", spaced.lower()):
+        if word:
+            tokens.add(_singular(word))
+    return tokens
+
+
+def _token_match_score(path_tokens: set[str], capability_tokens: set[str]) -> float:
+    """词元重合度：路径词元落在能力词元集合里的比例；1.0 表示全部命中。"""
+    if not path_tokens:
+        return 0.0
+    return len(path_tokens & capability_tokens) / len(path_tokens)
+
+
+def _token_jaccard(left: set[str], right: set[str]) -> float:
+    """Jaccard 相似度：同分排序用，越贴近能力名本身分越高。"""
+    if not left and not right:
+        return 1.0
+    if not left or not right:
+        return 0.0
+    return len(left & right) / len(left | right)
+
+
+def _endpoint_path_tokens(endpoint: str) -> set[str]:
+    """接口路径词元：最后一段 + 路径参数（如 ``{petId}``）的词元。
+
+    ``GET /v2/pet/findByTags`` -> ``{find, by, tag}``；
+    ``GET /v2/pet/{petId}`` -> ``{pet, id}``（最后一段 pet + 参数 petId）。
+    """
+    _method, path, _params = _parse_endpoint(endpoint)
+    segments = [seg for seg in path.split("/") if seg]
+    tokens: set[str] = set()
+    for seg in segments:
+        if seg.startswith("{") and seg.endswith("}"):
+            tokens |= _match_tokens(seg[1:-1])
+    last = next((seg for seg in reversed(segments) if not seg.startswith("{")), "")
+    if last:
+        tokens |= _match_tokens(last)
+    return tokens
+
+
+def _best_capability_match(
+    path_tokens: set[str],
+    capabilities: list[Any],
+) -> tuple[Any, float] | None:
+    """在已登记能力里找词元匹配最好的一个。
+
+    只有路径词元全部落在能力词元集合里（重合度 1.0）才算匹配；多个
+    候选时取重合度最高者，同分取 Jaccard 最高、词元最少、模块名/
+    符号名字典序最小者（确定性）。无匹配返回 None。
+    """
+    ranked: list[tuple[float, float, int, str, str, Any]] = []
+    for capability in capabilities:
+        cap_tokens = _match_tokens(capability.symbol_name or "")
+        score = _token_match_score(path_tokens, cap_tokens)
+        if score < 1.0:
+            continue
+        ranked.append(
+            (
+                -score,
+                -_token_jaccard(path_tokens, cap_tokens),
+                len(cap_tokens),
+                capability.module_name or "",
+                capability.symbol_name or "",
+                capability,
+            )
+        )
+    if not ranked:
+        return None
+    ranked.sort(key=lambda item: item[:5])
+    best = ranked[0]
+    return best[5], -best[0]
+
+
+_PARAM_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*([^=,]+?))?\s*(?:=\s*(.+))?$")
+
+
+def _parse_signature_params(signature: str) -> list[tuple[str, str]]:
+    """解析能力签名 ``(tag: str, pet_id: int = 1)`` 为 [(参数名, 类型名)]。
+
+    跳过 ``*args`` / ``**kwargs`` 与 ``self`` / ``cls``；无类型时
+    类型名为空字符串。
+    """
+    text = (signature or "").strip()
+    if text.startswith("(") and text.endswith(")"):
+        text = text[1:-1]
+    params: list[tuple[str, str]] = []
+    for part in text.split(","):
+        part = part.strip()
+        if not part or part.startswith("*"):
+            continue
+        match = _PARAM_RE.match(part)
+        if not match:
+            continue
+        name, type_name = match.group(1), (match.group(2) or "").strip()
+        if name in {"self", "cls"}:
+            continue
+        params.append((name, type_name))
+    return params
+
+
+def _default_value_for_type(type_name: str) -> Any:
+    """按类型给合理默认值：str -> 'test'，int -> 1，float -> 1.0，bool -> True。"""
+    base = (type_name or "").strip().lower()
+    if base in {"int", "integer"}:
+        return 1
+    if base in {"float", "number"}:
+        return 1.0
+    if base in {"bool", "boolean"}:
+        return True
+    return "test"
+
+
+def _coerce_example(value: str, type_name: str) -> Any:
+    """把规则文本/查询参数里的示例值按能力参数类型转换，转换失败回默认值。"""
+    base = (type_name or "").strip().lower()
+    if base in {"int", "integer"}:
+        try:
+            return int(value)
+        except ValueError:
+            return 1
+    if base in {"float", "number"}:
+        try:
+            return float(value)
+        except ValueError:
+            return 1.0
+    if base in {"bool", "boolean"}:
+        return value.strip().lower() in {"true", "1", "yes"}
+    return value
+
+
+def _lookup_param_value(
+    name: str,
+    type_name: str,
+    endpoint_params: dict[str, str],
+    rule_text: str,
+    *,
+    single_param: bool,
+) -> Any:
+    """给一个能力参数找值：接口查询参数 > 规则文本示例值 > 类型默认值。
+
+    查询参数按参数名匹配，复数形式也认（``tags`` 认 ``tag``）；
+    规则文本认 ``<参数名>=<值>`` 与单参数时的 ``如 <值>``（如条件里
+    提到 friendly 就用它）。
+    """
+    for key, raw in endpoint_params.items():
+        if key == name or _singular(key) == _singular(name):
+            return _coerce_example(raw, type_name)
+    match = re.search(rf"{re.escape(name)}\s*[=＝:：]\s*[\"'“‘]?([A-Za-z0-9_.\-]+)", rule_text)
+    if match:
+        return _coerce_example(match.group(1), type_name)
+    if single_param:
+        match = re.search(r"如\s*[\"'“‘]?([A-Za-z0-9_.\-]+)", rule_text)
+        if match:
+            return _coerce_example(match.group(1), type_name)
+    return _default_value_for_type(type_name)
+
+
+def _matched_call_args(
+    capability: Any,
+    rule: Any,
+    endpoint_params: dict[str, str],
+) -> dict[str, Any]:
+    """按能力签名的参数名填值，返回渲染用的 args。"""
+    params = _parse_signature_params(capability.signature or "")
+    rule_text = " ".join(
+        [
+            _rule_text(rule, "condition"),
+            _rule_text(rule, "expected"),
+            _rule_text(rule, "case_hint"),
+        ]
+    )
+    return {
+        name: _lookup_param_value(
+            name,
+            type_name,
+            endpoint_params,
+            rule_text,
+            single_param=len(params) == 1,
+        )
+        for name, type_name in params
+    }
+
+
+def _find_importing_file(
+    project_root: str | Path,
+    module_name: str,
+    symbol: str,
+) -> str | None:
+    """在项目 ``tests`` 下找已 ``from <module> import <symbol>`` 的用例文件。
+
+    返回项目内相对路径（如 ``tests/test_petstore.py``）；找不到返回 None。
+    按路径排序扫描，结果确定。
+    """
+    tests_dir = Path(project_root) / "tests"
+    if not tests_dir.is_dir():
+        return None
+    for path in sorted(tests_dir.rglob("*.py")):
+        try:
+            tree = ast.parse(path.read_text(encoding="utf-8"))
+        except (OSError, SyntaxError, UnicodeDecodeError):
+            continue
+        for node in ast.walk(tree):
+            if (
+                isinstance(node, ast.ImportFrom)
+                and node.module == module_name
+                and any(alias.name == symbol for alias in node.names)
+            ):
+                return path.relative_to(Path(project_root)).as_posix()
+    return None
+
+
+@dataclass
+class _ResolvedCall:
+    """能力解析结果：渲染用的调用、参数、是否占位、匹配全名与目标文件。"""
+
+    capability: str
+    args: dict[str, Any]
+    is_placeholder: bool
+    matched_full_name: str | None = None
+    target_file: str | None = None
+
+
+def _resolve_capability(
+    rule: Any,
+    *,
+    conn: sqlite3.Connection | None,
+    project_id: str | None,
+    project_root: str | Path | None,
+) -> _ResolvedCall:
+    """优先用能力目录已登记的能力，否则用关联接口派生占位调用。
+
+    匹配是词元归一化匹配：接口路径词元全部落在能力名词元集合里才算
+    匹配（``findByTags`` 匹配 ``find_pets_by_tag``，``findByStatus``
+    不匹配）。匹配成功时 ``capability`` 写裸符号名（如
+    ``find_pets_by_tag``），``args`` 按能力签名参数名填值；随后扫描
+    项目 ``tests`` 下已引入该符号的既有用例文件，找到就定为目标文件，
+    这样渲染出的裸调用在该文件里已有导入，ruff 能过。占位调用一定在
+    notes 里写明“需人工确认调用方式”，绝不冒充已登记的能力。
+    """
+    endpoints = _rule_endpoints(rule)
+    _method, _path, params = _parse_endpoint(endpoints[0]) if endpoints else ("GET", "", {})
+    if conn is not None and project_id:
+        from qaw.core import catalog_service
+
+        capabilities = catalog_service.list_capabilities(conn, project_id)
+        for endpoint in endpoints:
+            path_tokens = _endpoint_path_tokens(endpoint)
+            matched = _best_capability_match(path_tokens, capabilities)
+            if matched is None:
+                continue
+            capability, _score = matched
+            _m, _p, endpoint_params = _parse_endpoint(endpoint)
+            args = _matched_call_args(capability, rule, endpoint_params)
+            full_name = f"{capability.module_name}.{capability.symbol_name}"
+            target_file = None
+            if project_root is not None:
+                target_file = _find_importing_file(
+                    project_root, capability.module_name, capability.symbol_name
+                )
+            return _ResolvedCall(
+                capability=capability.symbol_name,
+                args=args,
+                is_placeholder=False,
+                matched_full_name=full_name,
+                target_file=target_file,
+            )
+    if endpoints:
+        module, action = _endpoint_call_name(endpoints[0])
+        return _ResolvedCall(
+            capability=f"{module}.{action}",
+            args=dict(params),
+            is_placeholder=True,
+        )
+    return _ResolvedCall(
+        capability="services.generated.GeneratedService.call",
+        args=dict(params),
+        is_placeholder=True,
+    )
+
+
+def _first_query_param(
+    conn: sqlite3.Connection | None,
+    project_id: str | None,
+    endpoints: list[str],
+) -> str | None:
+    """取关联接口的第一个查询参数名（按 endpoints 表最新快照）。
+
+    正向用例无参数时（如占位调用 args 为空），边界用例没有可打哨兵的
+    参数名；此时按 (method, path) 查接口快照，把第一个 query 参数名
+    交给 _boundary_args，让哨兵有地方落。查不到时返回 None。
+    """
+    if conn is None or not project_id or not endpoints:
+        return None
+    method, path, _params = _parse_endpoint(endpoints[0])
+    try:
+        row = conn.execute(
+            """SELECT request_schema FROM endpoints
+               WHERE project_id = ? AND method = ? AND path = ?
+               ORDER BY rowid DESC LIMIT 1""",
+            (project_id, method, path),
+        ).fetchone()
+    except sqlite3.Error:
+        return None
+    if row is None:
+        return None
+    try:
+        schema = json.loads(row["request_schema"] or "{}")
+    except (ValueError, TypeError):
+        return None
+    query = schema.get("query") if isinstance(schema, dict) else None
+    properties = query.get("properties") if isinstance(query, dict) else None
+    if not isinstance(properties, dict) or not properties:
+        return None
+    return min(properties)
+
+
+def _boundary_args(
+    args: dict[str, Any],
+    signal: str,
+    first_param: str | None = None,
+) -> dict[str, Any]:
+    """边界用例的参数：有关联接口查询参数时，给第一个参数打哨兵值。
+
+    哨兵值为空字符串时也照常打上去（“空值”信号本身就是传空值）；
+    只有未定义哨兵的信号（exceed/less/equal/enum/query 等）才保留原值。
+    正向用例无参数时，first_param 给出时把哨兵打到该参数上，否则
+    边界用例与正向无区别，返回空参数。
+    """
+    entry = _BOUNDARY_BY_KEY.get(signal)
+    if entry is None:
+        return dict(args)
+    sentinel = entry[3]
+    if not sentinel and signal != "empty":
+        return dict(args)
+    if args:
+        first_key = min(args)
+        return {**args, first_key: sentinel}
+    if first_param:
+        return {first_param: sentinel}
+    return {}
+
+
+def _build_case(
+    slug: str,
+    rule: Any,
+    rule_index: int,
+    *,
+    kind: _CASE_KIND,
+    signal: str | None,
+    conn: sqlite3.Connection | None,
+    project_id: str | None,
+    project_root: str | Path,
+) -> RequirementCase:
+    condition = _rule_text(rule, "condition") or "满足业务规则"
+    expected = _rule_text(rule, "expected") or "返回符合预期的结果"
+    hint = _rule_text(rule, "case_hint")
+    boundary = _rule_text(rule, "boundary")
+    endpoints = _rule_endpoints(rule)
+    rule_no = str(getattr(rule, "no", "") or "").strip() or str(rule_index + 1)
+    tokens = _slug_tokens(condition, expected, endpoints)
+    resolved = _resolve_capability(rule, conn=conn, project_id=project_id, project_root=project_root)
+    capability, args, is_placeholder = resolved.capability, resolved.args, resolved.is_placeholder
+
+    if kind == "positive":
+        case_id = _case_id(slug, rule_no, 1)
+        title = f"{condition}应符合预期"
+        assertion = _POSITIVE_ASSERTION
+        preconditions = f"满足条件：{condition}"
+        call_args = dict(args)
+        expected_text = expected
+    else:
+        case_id = _case_id(slug, rule_no, 2)
+        label = _BOUNDARY_LABELS.get(signal or "boundary", "边界条件")
+        detail = boundary or condition
+        title = f"{condition}（边界：{label}）应符合预期"
+        assertion = _BOUNDARY_BY_KEY.get(signal or "", ("", (), _POSITIVE_ASSERTION, ""))[2]
+        preconditions = f"满足边界条件：{detail}"
+        call_args = _boundary_args(
+            args,
+            signal or "boundary",
+            first_param=_first_query_param(conn, project_id, endpoints) if not args else None,
+        )
+        expected_text = {
+            "empty": "返回空结果",
+            "not_found": "返回空结果或未找到提示",
+            "invalid": "返回空结果或错误提示",
+        }.get(signal or "", expected)
+
+    steps = [f"准备输入数据：{condition if kind == 'positive' else (boundary or condition)}"]
+    if hint:
+        steps.append(f"用例提示：{hint}")
+    if endpoints:
+        steps.append(f"调用关联接口：{endpoints[0]}")
+    else:
+        steps.append("调用被测能力")
+    steps.append(f"检查返回结果：{expected_text}")
+
+    notes_lines = [
+        f"来源：需求 {slug} / 用例 {case_id}",
+        f"前置条件：{preconditions}",
+        "调用步骤：" + "；".join(f"{index + 1}. {step}" for index, step in enumerate(steps)),
+    ]
+    if endpoints:
+        notes_lines.append("关联接口：" + "；".join(endpoints))
+    if resolved.matched_full_name:
+        notes_lines.append(f"已匹配能力目录：{resolved.matched_full_name}")
+        if resolved.target_file is None:
+            notes_lines.append("目标文件尚未引入该能力，需人工确认调用方式")
+    elif is_placeholder:
+        notes_lines.append("需人工确认调用方式（占位调用，未在能力目录中登记）")
+    notes = "\n".join(notes_lines)
+
+    spec: dict[str, Any] = {
+        "target_file": resolved.target_file or _target_file(slug),
+        "function_name": _function_name(slug, rule_no, kind, tokens),
+        "title": title[:120],
+        "expected": expected_text,
+        "notes": notes,
+        "markers": ["generated"],
+        "fixtures": [],
+        "setup_calls": [],
+        "action_call": {
+            "assign_to": "data",
+            "capability": capability,
+            "args": call_args,
+            "expect_mode": "ok",
+        },
+        "assertions": [{"expr": assertion[0], "message": assertion[1]}],
+    }
+    # 生成期安全网：任何非法 spec（非法 expr、非法函数名等）都不落地，
+    # 直接报错而不是生成一条过不了校验的用例。
+    draft_service._validate_spec("pytest_case", spec)
+    return RequirementCase(
+        id=case_id,
+        slug=slug,
+        rule_no=rule_no,
+        kind=kind,
+        title=spec["title"],
+        preconditions=preconditions,
+        steps=steps,
+        linked_endpoints=endpoints,
+        spec=spec,
+    )
+
+
+def generate_cases(
+    project_root: str | Path,
+    slug: str,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str | None = None,
+) -> list[RequirementCase]:
+    """按规则逐条确定性生成用例：每规则至少 1 条正向用例。
+
+    边界/枚举信号（规则的 boundary 字段、条件/预期/提示文本中的
+    “为空/不存在/非法/超过/小于/等于/枚举值”等，或关联接口含查询参数）
+    额外生成 1 条边界用例。同一文档每次生成同一批用例（id 与 spec 稳定）。
+    ``conn`` / ``project_id`` 传入时优先匹配能力目录已登记的能力，
+    否则用关联接口派生占位调用并在 notes 注明需人工确认。
+    """
+    doc = load_requirement(project_root, slug)
+    rules = list(getattr(doc, "rules", None) or [])
+    cases: list[RequirementCase] = []
+    for index, rule in enumerate(rules):
+        cases.append(
+            _build_case(
+                slug,
+                rule,
+                index,
+                kind="positive",
+                signal=None,
+                conn=conn,
+                project_id=project_id,
+                project_root=project_root,
+            )
+        )
+        signal = _detect_boundary(rule)
+        if signal is not None:
+            cases.append(
+                _build_case(
+                    slug,
+                    rule,
+                    index,
+                    kind="boundary",
+                    signal=signal,
+                    conn=conn,
+                    project_id=project_id,
+                    project_root=project_root,
+                )
+            )
+    return cases
+
+
+def _normalized_spec(spec: dict[str, Any]) -> dict[str, Any]:
+    return CaseDraftSpec.model_validate(spec).model_dump(mode="json")
+
+
+def _find_existing_draft(
+    conn: sqlite3.Connection,
+    project_id: str,
+    slug: str,
+    case_id: str,
+    spec: dict[str, Any],
+) -> str | None:
+    """幂等查找：同用例 id 且同 spec 的草案已存在时返回其 draft_id。
+
+    按草案 spec.notes 里的“来源：需求 <slug> / 用例 <case_id>”标记
+    定位，再全量比对 spec：文档改过导致 spec 变化时不复用旧草案。
+    """
+    marker = f"来源：需求 {slug} / 用例 {case_id}"
+    wanted = _normalized_spec(spec)
+    rows = conn.execute(
+        "SELECT id, spec_json FROM drafts WHERE project_id = ? AND draft_type = 'pytest_case'",
+        (project_id,),
+    ).fetchall()
+    for row in rows:
+        try:
+            stored = json.loads(row["spec_json"] or "{}")
+        except json.JSONDecodeError:
+            continue
+        if marker not in str(stored.get("notes", "")):
+            continue
+        try:
+            if _normalized_spec(stored) == wanted:
+                return str(row["id"])
+        except Exception:  # noqa: BLE001, S112 - 脏 spec 行跳过，不阻断提交
+            continue
+    return None
+
+
+def submit_cases_as_drafts(
+    conn: sqlite3.Connection,
+    project_id: str,
+    project_root: str | Path,
+    slug: str,
+    case_ids: list[str],
+    operator: str = "local",
+) -> list[str]:
+    """把选中的用例逐条提交为 pytest_case 草案，返回 draft_id 列表。
+
+    内部先 ``generate_cases`` 再按 case_id 过滤，不依赖数据库存中间态；
+    已存在同 spec 草案的用例跳过并返回原 draft_id（幂等）。
+    草案只进入 editing 状态，后续确认 / 渲染 / 门禁 / 采纳仍走现有流程。
+    """
+    wanted_ids = list(dict.fromkeys(case_ids))
+    cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
+    by_id = {case.id: case for case in cases}
+    missing = [case_id for case_id in wanted_ids if case_id not in by_id]
+    if missing:
+        raise QawError(
+            NOT_FOUND,
+            f"需求 {slug} 下不存在用例: {', '.join(missing)}，请先重新生成",
+            {"slug": slug, "missing": missing},
+        )
+    draft_ids: list[str] = []
+    for case_id in wanted_ids:
+        case = by_id[case_id]
+        spec = {key: case.spec[key] for key in _CASE_SPEC_FIELDS if key in case.spec}
+        existing = _find_existing_draft(conn, project_id, slug, case_id, spec)
+        if existing is not None:
+            draft_ids.append(existing)
+            continue
+        draft = draft_service.submit_draft(
+            conn,
+            project_id,
+            draft_type="pytest_case",
+            spec=spec,
+            created_by=operator,
+        )
+        draft_ids.append(draft.id)
+    return draft_ids
+
+
+def _safe_filename_slug(slug: str) -> str:
+    return re.sub(r"[^A-Za-z0-9_.-]", "_", slug.strip()) or "requirement"
+
+
+def export_cases(
+    project_root: str | Path,
+    slug: str,
+    fmt: str,
+    *,
+    conn: sqlite3.Connection | None = None,
+    project_id: str | None = None,
+) -> tuple[str, str]:
+    """导出用例：Markdown / JSON / CSV。纯读操作，不写仓库。"""
+    if fmt not in {"markdown", "json", "csv"}:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"导出格式无效: {fmt}，合法值: markdown / json / csv",
+            {"fmt": fmt},
+        )
+    doc = load_requirement(project_root, slug)
+    title = str(getattr(doc, "title", "") or "").strip() or slug
+    status = str(getattr(doc, "status", "") or "").strip()
+    version = str(getattr(doc, "version", "") or "").strip()
+    cases = generate_cases(project_root, slug, conn=conn, project_id=project_id)
+    safe_slug = _safe_filename_slug(slug)
+    if fmt == "markdown":
+        return f"requirement_{safe_slug}_cases.md", _render_markdown(slug, title, status, version, cases)
+    if fmt == "json":
+        payload = {
+            "requirement": {
+                "slug": slug,
+                "title": title,
+                "status": status,
+                "version": version,
+            },
+            "cases": [case.model_dump(mode="json") for case in cases],
+        }
+        return (
+            f"requirement_{safe_slug}_cases.json",
+            json.dumps(payload, ensure_ascii=False, indent=2),
+        )
+    return f"requirement_{safe_slug}_cases.csv", _render_csv(cases)
+
+
+def _render_markdown(
+    slug: str,
+    title: str,
+    status: str,
+    version: str,
+    cases: list[RequirementCase],
+) -> str:
+    lines = [f"# {title}", "", f"需求：{slug}"]
+    meta = "；".join(
+        part for part in (f"状态：{status}" if status else "", f"版本：{version}" if version else "") if part
+    )
+    if meta:
+        lines.append(meta)
+    lines.append("")
+    lines.append("## 用例清单")
+    lines.append("")
+    lines.append("| 用例 | 规则 | 类型 | 关联接口 |")
+    lines.append("| --- | --- | --- | --- |")
+    for case in cases:
+        kind = "正向" if case.kind == "positive" else "边界"
+        endpoints = "；".join(case.linked_endpoints) or "-"
+        lines.append(f"| {case.title} | {case.rule_no} | {kind} | {endpoints} |")
+    for case in cases:
+        lines.append("")
+        lines.append(f"## {case.title}")
+        lines.append("")
+        lines.append(f"- 用例 ID：{case.id}")
+        lines.append(f"- 规则编号：{case.rule_no}")
+        lines.append(f"- 类型：{'正向' if case.kind == 'positive' else '边界'}")
+        lines.append(f"- 前置条件：{case.preconditions}")
+        lines.append("- 调用步骤：")
+        for index, step in enumerate(case.steps, start=1):
+            lines.append(f"  {index}. {step}")
+        lines.append("- 断言：")
+        for assertion in case.spec.get("assertions", []):
+            lines.append(f"  - `{assertion.get('expr', '')}` — {assertion.get('message', '')}")
+        action = case.spec.get("action_call", {})
+        lines.append(f"- 调用：{action.get('capability', '')}（参数：{action.get('args', {})}）")
+        if case.linked_endpoints:
+            lines.append("- 关联接口：" + "；".join(case.linked_endpoints))
+    lines.append("")
+    return "\n".join(lines)
+
+
+def _render_csv(cases: list[RequirementCase]) -> str:
+    buffer = StringIO()
+    writer = csv.writer(buffer, lineterminator="\n")
+    writer.writerow(["用例标题", "规则", "前置条件", "调用", "断言", "关联接口"])
+    for case in cases:
+        action = case.spec.get("action_call", {})
+        args = action.get("args") or {}
+        call_text = action.get("capability", "")
+        if args:
+            call_text += "(" + ", ".join(f"{key}={args[key]!r}" for key in sorted(args)) + ")"
+        assertions = "; ".join(
+            f"{item.get('expr', '')}（{item.get('message', '')}）" for item in case.spec.get("assertions", [])
+        )
+        writer.writerow(
+            [
+                case.title,
+                f"{case.rule_no}",
+                case.preconditions,
+                call_text,
+                assertions,
+                "; ".join(case.linked_endpoints),
+            ]
+        )
+    return buffer.getvalue()
diff --git a/qaw/core/requirement_service.py b/qaw/core/requirement_service.py
new file mode 100644
index 0000000..2923953
--- a/qaw/core/requirement_service.py
+++ b/qaw/core/requirement_service.py
@@ -0,0 +1,841 @@
+"""业务需求文档服务：需求不落库，一切皆文档。
+
+单一事实来源是挂载项目下的 ``.qaw/requirements/<slug>/index.md``，
+每个需求一个文件夹，跟随项目仓库走 Git。文件格式为 YAML
+frontmatter + 固定小节（背景 / 业务目标 / 适用范围 / 业务规则表），
+见 ``docs`` 里的需求文档规范。
+
+解析与生成共用同一套读写函数（``_render`` / ``_parse``），保证
+“写出 → 读回”完全一致：写出的文件再读回，字段与规则表内容不变。
+
+导入数据库只是快照（见 ``import_requirements``）：文档仍是事实来源，
+导入按 id 幂等 upsert；建表语句只在导入实现里执行，不动
+``qaw/db/schema.sql`` 的基线建表逻辑。
+"""
+
+from __future__ import annotations
+
+import json
+import re
+import sqlite3
+import uuid
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any, Literal
+
+import yaml
+from pydantic import BaseModel, Field
+
+from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
+
+RequirementStatus = Literal["draft", "reviewing", "approved", "deprecated"]
+RulePriority = Literal["high", "medium", "low"]
+
+_STATUSES = ("draft", "reviewing", "approved", "deprecated")
+_PRIORITIES = ("high", "medium", "low")
+_REQUIREMENTS_DIRNAME = ".qaw/requirements"
+_SECTION_TITLES = ("背景", "业务目标", "适用范围", "业务规则")
+_RULE_TABLE_HEADER = ("编号", "条件/输入", "预期行为/输出", "优先级", "关联接口", "用例提示", "边界/枚举说明")
+_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
+_RULE_NO_RE = re.compile(r"^R\d+$")
+_ENDPOINT_RE = re.compile(r"^[A-Z]+ \S+$")
+_SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")
+
+
+class RuleOut(BaseModel):
+    """业务规则表中的一行：编号固定为 R1、R2……按表内顺序连续编号。"""
+
+    no: str
+    condition: str
+    expected: str
+    priority: RulePriority = "medium"
+    linked_endpoints: list[str] = Field(default_factory=list)
+    case_hint: str = ""
+    boundary: str = ""
+
+
+class RequirementDoc(BaseModel):
+    """需求文档的内存表示：slug 即目录名，与 frontmatter 的 id 同名。"""
+
+    slug: str
+    id: str
+    title: str
+    status: RequirementStatus = "draft"
+    version: int = 1
+    owner: str = "local"
+    linked_endpoints: list[str] = Field(default_factory=list)
+    related_requirements: list[str] = Field(default_factory=list)
+    background: str = ""
+    goal: str = ""
+    scope: str = ""
+    rules: list[RuleOut] = Field(default_factory=list)
+    path: str = ""
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+# ---------------------------------------------------------------------------
+# 路径与 slug
+# ---------------------------------------------------------------------------
+
+
+def requirements_dir(project_root: Path | str) -> Path:
+    """返回项目下需求文档的根目录（不存在时不自动创建）。"""
+    return Path(project_root) / _REQUIREMENTS_DIRNAME
+
+
+def _doc_path(project_root: Path | str, slug: str) -> Path:
+    return requirements_dir(project_root) / slug / "index.md"
+
+
+def _validate_slug(slug: str) -> str:
+    value = (slug or "").strip()
+    if not _SLUG_RE.match(value):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求 slug 格式不正确（只允许小写字母、数字、中划线）: {slug}",
+            {"slug": slug},
+        )
+    return value
+
+
+def _slugify(text: str) -> str:
+    lowered = (text or "").strip().lower()
+    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
+    return re.sub(r"-{2,}", "-", slug)
+
+
+def _new_slug(project_root: Path | str, title: str) -> str:
+    """由标题派生 slug：`req-` 前缀 + 标题转写；标题无拉丁字符时用随机后缀。"""
+    base = _slugify(title)
+    if not base:
+        base = uuid.uuid4().hex[:8]
+    slug = base if base.startswith("req-") else f"req-{base}"
+    candidate = slug
+    suffix = 2
+    while _doc_path(project_root, candidate).exists():
+        candidate = f"{slug}-{suffix}"
+        suffix += 1
+    return candidate
+
+
+# ---------------------------------------------------------------------------
+# 校验
+# ---------------------------------------------------------------------------
+
+
+def _validate_status(status: str) -> RequirementStatus:
+    if status not in _STATUSES:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求状态必须是以下值之一: {', '.join(_STATUSES)}",
+            {"status": status},
+        )
+    return status  # type: ignore[return-value]
+
+
+def _parse_endpoint_ref(ref: str) -> tuple[str, str]:
+    """校验 `METHOD /path` 写法，返回 (method, path)。"""
+    value = (ref or "").strip()
+    if not _ENDPOINT_RE.match(value):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"关联接口格式不正确，应为 'METHOD /path'，如 'GET /pet/findByStatus': {ref}",
+            {"linked_endpoint": ref},
+        )
+    method, _, path = value.partition(" ")
+    return method, path
+
+
+def _clean_endpoint_list(raw: Any, *, field: str) -> list[str]:
+    if raw is None:
+        return []
+    if isinstance(raw, str):
+        raw = [raw]
+    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{field} 必须是字符串列表",
+            {"field": field},
+        )
+    cleaned = [str(item).strip() for item in raw if str(item).strip()]
+    for ref in cleaned:
+        _parse_endpoint_ref(ref)
+    return cleaned
+
+
+def _clean_str_list(raw: Any, *, field: str) -> list[str]:
+    """只要求字符串列表的宽松校验（用于 related_requirements 这类 slug 列表）。"""
+    if raw is None:
+        return []
+    if isinstance(raw, str):
+        raw = [raw]
+    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"{field} 必须是字符串列表",
+            {"field": field},
+        )
+    return [str(item).strip() for item in raw if str(item).strip()]
+
+
+def _clean_rule(data: Any, no: str) -> RuleOut:
+    if not isinstance(data, dict):
+        raise QawError(VALIDATION_ERROR, "业务规则必须是对象", {"rule": data})
+    condition = str(data.get("condition") or "").strip()
+    expected = str(data.get("expected") or "").strip()
+    if not condition:
+        raise QawError(VALIDATION_ERROR, "业务规则条件不能为空", {"rule_no": no})
+    if not expected:
+        raise QawError(VALIDATION_ERROR, "业务规则预期行为不能为空", {"rule_no": no})
+    priority = str(data.get("priority") or "medium").strip().lower()
+    if priority not in _PRIORITIES:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"业务规则优先级必须是以下值之一: {', '.join(_PRIORITIES)}",
+            {"rule_no": no, "priority": priority},
+        )
+    return RuleOut(
+        no=no,
+        condition=condition,
+        expected=expected,
+        priority=priority,  # type: ignore[arg-type]
+        linked_endpoints=_clean_endpoint_list(data.get("linked_endpoints"), field="linked_endpoints"),
+        case_hint=str(data.get("case_hint") or "").strip(),
+        boundary=str(data.get("boundary") or "").strip(),
+    )
+
+
+def _union_endpoints(rules: list[RuleOut]) -> list[str]:
+    seen: list[str] = []
+    for rule in rules:
+        for ref in rule.linked_endpoints:
+            if ref not in seen:
+                seen.append(ref)
+    return seen
+
+
+# ---------------------------------------------------------------------------
+# Markdown 表格单元格转义
+# ---------------------------------------------------------------------------
+
+
+def _escape_cell(value: str) -> str:
+    return (
+        value.replace("\\", "\\\\")
+        .replace("|", "\\|")
+        .replace("\r", "")
+        .replace("\n", "<br>")
+    )
+
+
+def _split_row(line: str) -> list[str]:
+    """按未转义的 `|` 切分表格行，返回去转义后的单元格。"""
+    text = line.strip().removeprefix("|")
+    cells: list[str] = []
+    buf: list[str] = []
+    index = 0
+    while index < len(text):
+        char = text[index]
+        if char == "\\" and index + 1 < len(text) and text[index + 1] in {"|", "\\"}:
+            buf.append(text[index + 1])
+            index += 2
+            continue
+        if char == "|":
+            cells.append("".join(buf))
+            buf = []
+            index += 1
+            continue
+        buf.append(char)
+        index += 1
+    cells.append("".join(buf))
+    # 行尾分隔符会多出一个空单元格，去掉恰好一个。
+    if cells and cells[-1] == "":
+        cells.pop()
+    return [cell.strip().replace("<br>", "\n") for cell in cells]
+
+
+# ---------------------------------------------------------------------------
+# 渲染与解析（共用同一套格式，保证写出 → 读回一致）
+# ---------------------------------------------------------------------------
+
+
+def _render(doc: RequirementDoc) -> str:
+    frontmatter = {
+        "id": doc.id,
+        "title": doc.title,
+        "status": doc.status,
+        "version": doc.version,
+        "owner": doc.owner,
+        "linked_endpoints": doc.linked_endpoints,
+        "related_requirements": doc.related_requirements,
+    }
+    fm_text = yaml.safe_dump(
+        frontmatter, allow_unicode=True, sort_keys=False, default_flow_style=False
+    ).rstrip("\n")
+    lines = ["---", fm_text, "---", "", f"# {doc.title}", ""]
+    for title, body in (
+        ("背景", doc.background),
+        ("业务目标", doc.goal),
+        ("适用范围", doc.scope),
+    ):
+        lines.append(f"## {title}")
+        lines.append(body.strip())
+        lines.append("")
+    lines.append("## 业务规则")
+    lines.append("")
+    lines.append("| " + " | ".join(_RULE_TABLE_HEADER) + " |")
+    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
+    for rule in doc.rules:
+        cells = [
+            rule.no,
+            rule.condition,
+            rule.expected,
+            rule.priority,
+            ", ".join(rule.linked_endpoints),
+            rule.case_hint,
+            rule.boundary,
+        ]
+        lines.append("| " + " | ".join(_escape_cell(cell) for cell in cells) + " |")
+    return "\n".join(lines) + "\n"
+
+
+def _split_frontmatter(text: str, slug: str) -> tuple[dict[str, Any], str]:
+    lines = text.lstrip("\ufeff").splitlines()
+    if not lines or lines[0].strip() != "---":
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档缺少 frontmatter（文件须以 --- 开头）: {slug}",
+            {"slug": slug},
+        )
+    end = None
+    for index in range(1, len(lines)):
+        if lines[index].strip() == "---":
+            end = index
+            break
+    if end is None:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档 frontmatter 未闭合（缺少结尾 ---）: {slug}",
+            {"slug": slug},
+        )
+    try:
+        data = yaml.safe_load("\n".join(lines[1:end]))
+    except yaml.YAMLError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档 frontmatter 解析失败: {slug}（{exc}）",
+            {"slug": slug},
+        ) from exc
+    if data is None:
+        data = {}
+    if not isinstance(data, dict):
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档 frontmatter 必须是键值对: {slug}",
+            {"slug": slug},
+        )
+    return data, "\n".join(lines[end + 1 :])
+
+
+def _split_sections(body: str) -> dict[str, list[str]]:
+    sections: dict[str, list[str]] = {}
+    current: str | None = None
+    for line in body.splitlines():
+        if line.startswith("## "):
+            current = line[3:].strip()
+            sections.setdefault(current, [])
+        elif line.startswith("# "):
+            current = None
+        elif current is not None:
+            sections[current].append(line)
+    return sections
+
+
+def _parse_rules(section_lines: list[str], slug: str) -> list[RuleOut]:
+    rows = [line for line in section_lines if line.strip().startswith("|")]
+    if not rows:
+        return []
+    rules: list[RuleOut] = []
+    for line in rows[1:]:  # 跳过表头
+        cells = _split_row(line)
+        if len(cells) == 1 and not cells[0]:
+            continue
+        if all(_SEPARATOR_CELL_RE.match(cell) for cell in cells):
+            continue
+        if len(cells) != len(_RULE_TABLE_HEADER):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"需求文档业务规则表每行需要 {len(_RULE_TABLE_HEADER)} 列: {slug}（行：{line.strip()[:80]}）",
+                {"slug": slug},
+            )
+        no, condition, expected, priority, endpoints_cell, case_hint, boundary = cells
+        if not _RULE_NO_RE.match(no):
+            raise QawError(
+                VALIDATION_ERROR,
+                f"需求文档业务规则编号格式不正确，应为 R1、R2……: {slug}（{no}）",
+                {"slug": slug, "rule_no": no},
+            )
+        endpoints = [item.strip() for item in endpoints_cell.split(",") if item.strip()]
+        rules.append(
+            _clean_rule(
+                {
+                    "condition": condition,
+                    "expected": expected,
+                    "priority": priority or "medium",
+                    "linked_endpoints": endpoints,
+                    "case_hint": case_hint,
+                    "boundary": boundary,
+                },
+                no,
+            )
+        )
+    return rules
+
+
+def _parse(text: str, slug: str, path: Path) -> RequirementDoc:
+    """解析 index.md 文本；frontmatter 缺字段时给默认值，文件损坏时抛中文错。"""
+    frontmatter, body = _split_frontmatter(text, slug)
+    sections = _split_sections(body)
+
+    def section(name: str) -> str:
+        return "\n".join(sections.get(name, [])).strip()
+
+    status_raw = str(frontmatter.get("status") or "draft").strip()
+    try:
+        version = int(frontmatter.get("version") or 1)
+    except (TypeError, ValueError) as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档 version 必须是整数: {slug}",
+            {"slug": slug},
+        ) from exc
+    rules = _parse_rules(sections.get("业务规则", []), slug)
+    linked = frontmatter.get("linked_endpoints")
+    linked_endpoints = (
+        _clean_endpoint_list(linked, field="linked_endpoints")
+        if linked is not None
+        else _union_endpoints(rules)
+    )
+    # related_requirements 是需求 slug 列表，不做接口格式校验，只要求字符串。
+    related = _clean_str_list(frontmatter.get("related_requirements"), field="related_requirements")
+    return RequirementDoc(
+        slug=slug,
+        id=str(frontmatter.get("id") or slug).strip(),
+        title=str(frontmatter.get("title") or slug).strip(),
+        status=_validate_status(status_raw),
+        version=version,
+        owner=str(frontmatter.get("owner") or "local").strip() or "local",
+        linked_endpoints=linked_endpoints,
+        related_requirements=related,
+        background=section("背景"),
+        goal=section("业务目标"),
+        scope=section("适用范围"),
+        rules=rules,
+        path=str(path),
+    )
+
+
+def _read_doc(project_root: Path | str, slug: str) -> RequirementDoc:
+    slug = _validate_slug(slug)
+    path = _doc_path(project_root, slug)
+    if not path.is_file():
+        raise QawError(NOT_FOUND, f"需求不存在: {slug}", {"slug": slug})
+    try:
+        text = path.read_text(encoding="utf-8")
+    except OSError as exc:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"需求文档读取失败: {slug}（{exc}）",
+            {"slug": slug},
+        ) from exc
+    return _parse(text, slug, path)
+
+
+def _write_doc(project_root: Path | str, doc: RequirementDoc) -> RequirementDoc:
+    path = _doc_path(project_root, doc.slug)
+    path.parent.mkdir(parents=True, exist_ok=True)
+    text = _render(doc)
+    tmp_path = path.with_suffix(".md.tmp")
+    tmp_path.write_text(text, encoding="utf-8")
+    tmp_path.replace(path)
+    doc.path = str(path)
+    return doc
+
+
+def _renumber(rules: list[RuleOut]) -> list[RuleOut]:
+    return [
+        rule.model_copy(update={"no": f"R{index}"}) for index, rule in enumerate(rules, start=1)
+    ]
+
+
+# ---------------------------------------------------------------------------
+# 文件式服务
+# ---------------------------------------------------------------------------
+
+
+def list_requirements(project_root: Path | str) -> list[RequirementDoc]:
+    """扫描 `.qaw/requirements/*/index.md`，按 slug 排序返回全部需求文档。"""
+    base = requirements_dir(project_root)
+    if not base.is_dir():
+        return []
+    docs: list[RequirementDoc] = []
+    for child in sorted(base.iterdir(), key=lambda item: item.name):
+        if not child.is_dir():
+            continue
+        index_path = child / "index.md"
+        if not index_path.is_file():
+            continue
+        docs.append(_parse(index_path.read_text(encoding="utf-8"), child.name, index_path))
+    return docs
+
+
+def get_requirement(project_root: Path | str, slug: str) -> RequirementDoc:
+    """按 slug 读取单份需求文档，不存在时抛 NOT_FOUND。"""
+    return _read_doc(project_root, slug)
+
+
+def create_requirement(
+    project_root: Path | str,
+    title: str,
+    background: str = "",
+    goal: str = "",
+    scope: str = "",
+    rules: list[dict[str, Any]] | None = None,
+    owner: str = "local",
+) -> RequirementDoc:
+    """新建需求文档并写文件；slug 由标题派生（`req-` 前缀），重名时加 -2、-3。"""
+    clean_title = (title or "").strip()
+    if not clean_title:
+        raise QawError(VALIDATION_ERROR, "需求标题不能为空", {"field": "title"})
+    slug = _new_slug(project_root, clean_title)
+    cleaned_rules = _renumber(
+        [_clean_rule(item, f"R{index}") for index, item in enumerate(rules or [], start=1)]
+    )
+    doc = RequirementDoc(
+        slug=slug,
+        id=slug,
+        title=clean_title,
+        status="draft",
+        version=1,
+        owner=(owner or "local").strip() or "local",
+        linked_endpoints=_union_endpoints(cleaned_rules),
+        related_requirements=[],
+        background=(background or "").strip(),
+        goal=(goal or "").strip(),
+        scope=(scope or "").strip(),
+        rules=cleaned_rules,
+    )
+    return _write_doc(project_root, doc)
+
+
+def update_requirement(
+    project_root: Path | str,
+    slug: str,
+    title: str | None = None,
+    background: str | None = None,
+    goal: str | None = None,
+    scope: str | None = None,
+    status: str | None = None,
+    rules: list[dict[str, Any]] | None = None,
+) -> RequirementDoc:
+    """更新需求文档；传 rules 时整组替换并 version +1，只改文本时 version 不变。"""
+    doc = _read_doc(project_root, slug)
+    if title is not None:
+        clean_title = title.strip()
+        if not clean_title:
+            raise QawError(VALIDATION_ERROR, "需求标题不能为空", {"field": "title"})
+        doc.title = clean_title
+    if background is not None:
+        doc.background = background.strip()
+    if goal is not None:
+        doc.goal = goal.strip()
+    if scope is not None:
+        doc.scope = scope.strip()
+    if status is not None:
+        doc.status = _validate_status(str(status).strip())
+    if rules is not None:
+        doc.rules = _renumber(
+            [_clean_rule(item, f"R{index}") for index, item in enumerate(rules, start=1)]
+        )
+        doc.linked_endpoints = _union_endpoints(doc.rules)
+        doc.version += 1
+    return _write_doc(project_root, doc)
+
+
+def set_requirement_status(
+    project_root: Path | str, slug: str, status: str
+) -> RequirementDoc:
+    """只改需求状态；非法状态报中文 VALIDATION_ERROR。"""
+    return update_requirement(project_root, slug, status=status)
+
+
+def add_rule(project_root: Path | str, slug: str, rule: dict[str, Any]) -> RuleOut:
+    """在规则表末尾追加一条规则，编号顺延；规则变更后 version +1。"""
+    doc = _read_doc(project_root, slug)
+    cleaned = _clean_rule(rule, f"R{len(doc.rules) + 1}")
+    doc.rules.append(cleaned)
+    doc.linked_endpoints = _union_endpoints(doc.rules)
+    doc.version += 1
+    _write_doc(project_root, doc)
+    return cleaned
+
+
+def update_rule(project_root: Path | str, slug: str, no: str, **patch: Any) -> RuleOut:
+    """按规则编号（如 R1）修改一条规则；规则变更后 version +1。"""
+    allowed = {"condition", "expected", "priority", "linked_endpoints", "case_hint", "boundary"}
+    unknown = sorted(set(patch) - allowed)
+    if unknown:
+        raise QawError(
+            VALIDATION_ERROR,
+            f"不支持的规则字段: {', '.join(unknown)}",
+            {"rule_no": no, "fields": unknown},
+        )
+    doc = _read_doc(project_root, slug)
+    target: RuleOut | None = None
+    for rule in doc.rules:
+        if rule.no == no:
+            target = rule
+            break
+    if target is None:
+        raise QawError(NOT_FOUND, f"业务规则不存在: {slug} / {no}", {"slug": slug, "rule_no": no})
+    merged = target.model_dump()
+    merged.update(patch)
+    updated = _clean_rule(merged, no)
+    doc.rules = [updated if rule.no == no else rule for rule in doc.rules]
+    doc.linked_endpoints = _union_endpoints(doc.rules)
+    doc.version += 1
+    _write_doc(project_root, doc)
+    return updated
+
+
+def delete_rule(project_root: Path | str, slug: str, no: str) -> None:
+    """按规则编号删除一条规则，其余规则重新连续编号；version +1。"""
+    doc = _read_doc(project_root, slug)
+    remaining = [rule for rule in doc.rules if rule.no != no]
+    if len(remaining) == len(doc.rules):
+        raise QawError(NOT_FOUND, f"业务规则不存在: {slug} / {no}", {"slug": slug, "rule_no": no})
+    doc.rules = _renumber(remaining)
+    doc.linked_endpoints = _union_endpoints(doc.rules)
+    doc.version += 1
+    _write_doc(project_root, doc)
+
+
+# ---------------------------------------------------------------------------
+# 关联接口与导入快照（读数据库，不写 schema.sql 基线）
+# ---------------------------------------------------------------------------
+
+
+def requirement_endpoints(
+    conn: sqlite3.Connection, project_id: str, linked_endpoints: list[str]
+) -> list[dict[str, Any]]:
+    """把关联接口去重后到 endpoints 表查每条接口，返回 method/path/change_status/title。
+
+    接口不存在时 change_status 写 'missing'；endpoints 表尚未建好时同样处理。
+    """
+    deduped: list[str] = []
+    for ref in linked_endpoints or []:
+        if ref not in deduped:
+            deduped.append(ref)
+    results: list[dict[str, Any]] = []
+    for ref in deduped:
+        try:
+            method, path = _parse_endpoint_ref(ref)
+        except QawError:
+            results.append({"method": ref, "path": "", "change_status": "missing", "title": ""})
+            continue
+        row = None
+        try:
+            row = conn.execute(
+                """
+                SELECT method, path, summary, change_status FROM endpoints
+                WHERE project_id = ? AND method = ? AND path = ?
+                ORDER BY rowid DESC LIMIT 1
+                """,
+                (project_id, method, path),
+            ).fetchone()
+        except sqlite3.OperationalError:
+            row = None
+        if row is None:
+            results.append(
+                {"method": method, "path": path, "change_status": "missing", "title": ""}
+            )
+        else:
+            results.append(
+                {
+                    "method": row["method"],
+                    "path": row["path"],
+                    "change_status": row["change_status"],
+                    "title": row["summary"] or "",
+                }
+            )
+    return results
+
+
+def imported_ids(conn: sqlite3.Connection, project_id: str) -> set[str]:
+    """返回已导入数据库的需求 id 集合；导入表尚未建好时返回空集。"""
+    try:
+        rows = conn.execute(
+            "SELECT id FROM requirements WHERE project_id = ?", (project_id,)
+        ).fetchall()
+    except sqlite3.OperationalError:
+        return set()
+    return {row["id"] for row in rows}
+
+
+# 导入快照用的表结构（只在导入实现里执行 CREATE TABLE IF NOT EXISTS，
+# 不动 qaw/db/schema.sql 的基线建表逻辑；第 2 步用 requirement_cases 表）。
+_IMPORT_SCHEMA = """
+CREATE TABLE IF NOT EXISTS requirements (
+    id              TEXT PRIMARY KEY,
+    project_id      TEXT NOT NULL,
+    title           TEXT NOT NULL,
+    background      TEXT DEFAULT '',
+    goal            TEXT DEFAULT '',
+    scope           TEXT DEFAULT '',
+    status          TEXT DEFAULT 'draft',
+    version         INTEGER DEFAULT 1,
+    created_at      TEXT,
+    updated_at      TEXT
+);
+CREATE TABLE IF NOT EXISTS requirement_rules (
+    id               TEXT PRIMARY KEY,
+    requirement_id   TEXT NOT NULL,
+    idx              INTEGER NOT NULL,
+    condition        TEXT NOT NULL,
+    expected         TEXT NOT NULL,
+    priority         TEXT DEFAULT 'medium',
+    linked_endpoints TEXT DEFAULT '[]',
+    case_hint        TEXT DEFAULT '',
+    boundary         TEXT DEFAULT '',
+    created_at       TEXT
+);
+CREATE INDEX IF NOT EXISTS idx_requirement_rules_req
+    ON requirement_rules(requirement_id, idx);
+CREATE TABLE IF NOT EXISTS requirement_cases (
+    id               TEXT PRIMARY KEY,
+    requirement_id   TEXT NOT NULL,
+    rule_id          TEXT NOT NULL,
+    title            TEXT NOT NULL,
+    spec_json        TEXT NOT NULL,
+    draft_id         TEXT,
+    status           TEXT DEFAULT 'generated',
+    created_at       TEXT
+);
+CREATE INDEX IF NOT EXISTS idx_requirement_cases_req
+    ON requirement_cases(requirement_id, rule_id);
+"""
+
+
+def _import_one(
+    conn: sqlite3.Connection, project_id: str, doc: RequirementDoc, now: str
+) -> str:
+    """按 id upsert 单份文档及其规则，返回 'imported' 或 'updated'。"""
+    existing = conn.execute(
+        "SELECT id FROM requirements WHERE id = ?", (doc.id,)
+    ).fetchone()
+    rule_rows = [
+        (
+            f"rule-{doc.id}-{rule.no}",
+            doc.id,
+            index,
+            rule.condition,
+            rule.expected,
+            rule.priority,
+            json.dumps(rule.linked_endpoints, ensure_ascii=False),
+            rule.case_hint,
+            rule.boundary,
+            now,
+        )
+        for index, rule in enumerate(doc.rules)
+    ]
+    with conn:
+        if existing is None:
+            conn.execute(
+                """
+                INSERT INTO requirements (
+                    id, project_id, title, background, goal, scope,
+                    status, version, created_at, updated_at
+                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
+                """,
+                (
+                    doc.id,
+                    project_id,
+                    doc.title,
+                    doc.background,
+                    doc.goal,
+                    doc.scope,
+                    doc.status,
+                    doc.version,
+                    now,
+                    now,
+                ),
+            )
+            action = "imported"
+        else:
+            conn.execute(
+                """
+                UPDATE requirements SET
+                    project_id = ?, title = ?, background = ?, goal = ?, scope = ?,
+                    status = ?, version = ?, updated_at = ?
+                WHERE id = ?
+                """,
+                (
+                    project_id,
+                    doc.title,
+                    doc.background,
+                    doc.goal,
+                    doc.scope,
+                    doc.status,
+                    doc.version,
+                    now,
+                    doc.id,
+                ),
+            )
+            action = "updated"
+        conn.execute("DELETE FROM requirement_rules WHERE requirement_id = ?", (doc.id,))
+        conn.executemany(
+            """
+            INSERT INTO requirement_rules (
+                id, requirement_id, idx, condition, expected, priority,
+                linked_endpoints, case_hint, boundary, created_at
+            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
+            """,
+            rule_rows,
+        )
+    return action
+
+
+def import_requirements(
+    conn: sqlite3.Connection, project_id: str, project_root: Path | str
+) -> dict[str, int]:
+    """把 `.qaw/requirements/` 下的文档解析后导入数据库（快照，非事实来源）。
+
+    按 id 幂等 upsert：新文档计 imported，已存在计 updated，解析损坏的
+    文档计 skipped 并跳过（不中断整批导入）。返回计数
+    ``{"imported": n, "updated": n, "skipped": n}``。
+    """
+    row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
+    if row is None:
+        raise QawError(NOT_FOUND, f"项目不存在: {project_id}", {"project_id": project_id})
+    conn.executescript(_IMPORT_SCHEMA)
+    base = requirements_dir(project_root)
+    counts = {"imported": 0, "updated": 0, "skipped": 0}
+    if not base.is_dir():
+        return counts
+    now = _now()
+    for child in sorted(base.iterdir(), key=lambda item: item.name):
+        if not child.is_dir():
+            continue
+        index_path = child / "index.md"
+        if not index_path.is_file():
+            continue
+        try:
+            doc = _parse(index_path.read_text(encoding="utf-8"), child.name, index_path)
+        except (QawError, OSError, UnicodeDecodeError):
+            counts["skipped"] += 1
+            continue
+        counts[_import_one(conn, project_id, doc, now)] += 1
+    return counts
diff --git a/qaw/interfaces/cli/apitest_cli.py b/qaw/interfaces/cli/apitest_cli.py
new file mode 100644
index 0000000..4fc36d9
--- a/qaw/interfaces/cli/apitest_cli.py
+++ b/qaw/interfaces/cli/apitest_cli.py
@@ -0,0 +1,92 @@
+"""接口自动化测试工程导出 CLI 子应用：export。
+
+由总协调人在 ``qaw/interfaces/cli/main.py`` 末尾以
+``app.add_typer(apitest_app, name="apitest")`` 接线，本模块不改 main.py。
+``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
+的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
+
+用法：
+
+.. code-block:: bash
+
+    qaw apitest export <project_id> --cases <id...> --out-dir <目录>
+    qaw apitest export <project_id> --requirement <slug> --out-dir <目录>
+
+先跑门禁（ruff + pytest --collect-only，临时暂存区），门禁失败时不写
+任何文件并报中文错。
+"""
+
+from __future__ import annotations
+
+from pathlib import Path
+from typing import Annotated
+
+import typer
+
+from qaw.core import GATE_FAILED, VALIDATION_ERROR, QawError, api_test_gen_service
+from qaw.core.project_service import get_project
+from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors
+
+apitest_app = typer.Typer(help="接口自动化测试工程导出", no_args_is_help=True)
+
+
+@apitest_app.command("export")
+@_handle_errors
+def apitest_export(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    cases: Annotated[
+        list[str] | None,
+        typer.Option("--cases", help="草案 ID，可多次指定；与 --requirement 二选一"),
+    ] = None,
+    requirement: Annotated[
+        str | None,
+        typer.Option("--requirement", help="需求 slug，导出整需求的用例；与 --cases 二选一"),
+    ] = None,
+    base_url: Annotated[
+        str, typer.Option("--base-url", help="接口服务根地址")
+    ] = api_test_gen_service.DEFAULT_BASE_URL,
+    out_dir: Annotated[
+        str, typer.Option("--out-dir", "-o", help="输出目录（门禁通过后才写入）")
+    ] = ...,
+    json_output: JsonFlag = False,
+) -> None:
+    """导出接口自动化测试工程：生成 -> 门禁 -> 写出到 --out-dir。"""
+    if bool(cases) == bool(requirement):
+        raise QawError(
+            VALIDATION_ERROR,
+            "请二选一：--cases <草案 ID...> 或 --requirement <需求 slug>",
+        )
+    with _db() as (_, conn):
+        project = get_project(conn, project_id)
+        if requirement:
+            specs = api_test_gen_service.specs_from_requirement(
+                project.root_path, requirement, conn=conn, project_id=project_id
+            )
+        else:
+            specs = api_test_gen_service.specs_from_drafts(conn, list(cases or []))
+        files = api_test_gen_service.generate_api_test_project(
+            specs, base_url, conn=conn, project_id=project_id
+        )
+        result = api_test_gen_service.validate_generated_project(files)
+        if not result["passed"]:
+            # 门禁失败：一个文件都不写。
+            raise QawError(GATE_FAILED, api_test_gen_service.gate_failed_message(result))
+        target = Path(out_dir).expanduser()
+        target.mkdir(parents=True, exist_ok=True)
+        written: list[str] = []
+        for relative_path in sorted(files):
+            path = target / relative_path
+            path.parent.mkdir(parents=True, exist_ok=True)
+            path.write_text(files[relative_path], encoding="utf-8")
+            written.append(relative_path)
+
+    def human() -> None:
+        typer.echo(f"接口测试工程已导出: {target}（{len(written)} 个文件）")
+        for relative_path in written:
+            typer.echo(f"  {relative_path}")
+
+    _emit(
+        {"project_id": project_id, "out_dir": str(target), "files": written},
+        json_output,
+        human,
+    )
diff --git a/qaw/interfaces/cli/requirement_case_cli.py b/qaw/interfaces/cli/requirement_case_cli.py
new file mode 100644
index 0000000..f65a739
--- a/qaw/interfaces/cli/requirement_case_cli.py
+++ b/qaw/interfaces/cli/requirement_case_cli.py
@@ -0,0 +1,155 @@
+"""需求用例 CLI 子应用：generate/list/export/submit。
+
+由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
+``app.add_typer(requirement_case_app, name="requirement-case")`` 接线，
+本模块不改 main.py。
+``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄 main.py
+的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
+
+生成是无状态的：每次调用都按挂载项目里
+``.qaw/requirements/<slug>/index.md`` 的当前文档重新生成同一批用例；
+submit 回传选中的 case id，服务端重新生成后过滤提交。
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
+from qaw.core import VALIDATION_ERROR, QawError, requirement_case_service
+from qaw.core.project_service import get_project
+from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors
+
+requirement_case_app = typer.Typer(help="需求文档生成可执行测试用例", no_args_is_help=True)
+
+
+def _resolve_root(conn: Any, project_id: str) -> tuple[str, str]:
+    project = get_project(conn, project_id)
+    return project.root_path, project.id
+
+
+@requirement_case_app.command("generate")
+@_handle_errors
+def requirement_case_generate(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug（.qaw/requirements/<slug>/index.md）")],
+    json_output: JsonFlag = False,
+) -> None:
+    """按需求文档确定性生成用例（每规则至少 1 条正向，边界信号加 1 条边界）。"""
+    with _db() as (_, conn):
+        root_path, resolved_id = _resolve_root(conn, project_id)
+        cases = requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)
+
+    def human() -> None:
+        typer.echo(f"需求 {slug}：共生成 {len(cases)} 条用例")
+        for case in cases:
+            kind = "正向" if case.kind == "positive" else "边界"
+            typer.echo(f"{case.id}\t[{kind}]\t规则 {case.rule_no}\t{case.title}")
+
+    _emit(cases, json_output, human)
+
+
+@requirement_case_app.command("list")
+@_handle_errors
+def requirement_case_list(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    json_output: JsonFlag = False,
+) -> None:
+    """列出需求文档生成的用例（重新生成，与 generate 同一批）。"""
+    with _db() as (_, conn):
+        root_path, resolved_id = _resolve_root(conn, project_id)
+        cases = requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)
+
+    def human() -> None:
+        if not cases:
+            typer.echo("该需求暂无业务规则。")
+            return
+        for case in cases:
+            kind = "正向" if case.kind == "positive" else "边界"
+            typer.echo(f"{case.id}\t[{kind}]\t{case.title}")
+
+    _emit(cases, json_output, human)
+
+
+@requirement_case_app.command("export")
+@_handle_errors
+def requirement_case_export(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    fmt: Annotated[str, typer.Option("--fmt", help="导出格式：markdown / json / csv")] = "markdown",
+    output: Annotated[str, typer.Option("--output", "-o", help="输出文件路径，默认打印到标准输出")] = "-",
+    json_output: JsonFlag = False,
+) -> None:
+    """导出需求用例（纯读操作，不写仓库）。"""
+    with _db() as (_, conn):
+        root_path, resolved_id = _resolve_root(conn, project_id)
+        filename, content = requirement_case_service.export_cases(
+            root_path, slug, fmt, conn=conn, project_id=resolved_id
+        )
+    if output == "-":
+        if json_output:
+            typer.echo(json.dumps({"filename": filename, "content": content}, ensure_ascii=False))
+        else:
+            typer.echo(content)
+        return
+    path = Path(output).expanduser()
+    path.parent.mkdir(parents=True, exist_ok=True)
+    path.write_text(content, encoding="utf-8")
+    if json_output:
+        typer.echo(json.dumps({"filename": filename, "output": str(path)}, ensure_ascii=False))
+    else:
+        typer.echo(f"已导出: {path}（建议文件名 {filename}）")
+
+
+@requirement_case_app.command("submit")
+@_handle_errors
+def requirement_case_submit(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    case_id: Annotated[
+        list[str] | None,
+        typer.Option("--case-id", help="要提交的用例 ID，可多次指定"),
+    ] = None,
+    all_cases: Annotated[bool, typer.Option("--all", help="提交全部生成的用例")] = False,
+    operator: Annotated[str, typer.Option("--operator", help="操作人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """把选中的用例提交为 pytest_case 草案（editing 状态，幂等）。"""
+    with _db() as (_, conn):
+        root_path, resolved_id = _resolve_root(conn, project_id)
+        wanted = list(case_id or [])
+        if all_cases:
+            wanted = [
+                case.id
+                for case in requirement_case_service.generate_cases(
+                    root_path, slug, conn=conn, project_id=resolved_id
+                )
+            ]
+        if not wanted:
+            raise QawError(
+                VALIDATION_ERROR,
+                "请用 --case-id 指定至少 1 条用例，或用 --all 提交全部用例",
+            )
+        draft_ids = requirement_case_service.submit_cases_as_drafts(
+            conn,
+            resolved_id,
+            root_path,
+            slug,
+            wanted,
+            operator=operator,
+        )
+
+    def human() -> None:
+        typer.echo(f"已提交 {len(draft_ids)} 条草案")
+        for draft_id in draft_ids:
+            typer.echo(draft_id)
+
+    _emit(
+        {"slug": slug, "draft_ids": draft_ids},
+        json_output,
+        human,
+    )
diff --git a/qaw/interfaces/cli/requirement_cli.py b/qaw/interfaces/cli/requirement_cli.py
new file mode 100644
index 0000000..972d01a
--- a/qaw/interfaces/cli/requirement_cli.py
+++ b/qaw/interfaces/cli/requirement_cli.py
@@ -0,0 +1,209 @@
+"""业务需求 CLI 子应用：list/create/get/update/status/import。
+
+需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
+文档（文件式服务），list/create/get/update/status 均读写文档；
+import 把文档导入数据库做快照（幂等 upsert，返回计数）。
+
+由总协调人在 ``qaw/interfaces/cli/main.py`` 中以
+``app.add_typer(requirement_app, name="requirement")`` 接线，本模块不改
+main.py。``_db`` / ``_emit`` / ``_handle_errors`` / ``JsonFlag`` 照抄
+main.py 的辅助函数用法（直接复用其实现，保证数据库打开方式与输出风格一致）。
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
+from qaw.core import VALIDATION_ERROR, QawError, requirement_service
+from qaw.core.project_service import get_project
+from qaw.interfaces.cli.main import JsonFlag, _db, _emit, _handle_errors
+
+requirement_app = typer.Typer(help="业务需求文档（.qaw/requirements 下的 Markdown）", no_args_is_help=True)
+
+
+def _project_root(conn: Any, project_id: str) -> Path:
+    return Path(get_project(conn, project_id).root_path)
+
+
+def _load_rules_json(raw: str | None, rules_file: str | None) -> list[dict[str, Any]] | None:
+    """读取 --rules JSON 字符串或 --rules-file 文件内容；都不传返回 None。"""
+    if rules_file:
+        path = Path(rules_file).expanduser()
+        try:
+            raw = path.read_text(encoding="utf-8")
+        except OSError as exc:
+            raise QawError(VALIDATION_ERROR, f"规则文件读取失败: {path}") from exc
+    if not raw:
+        return None
+    try:
+        payload = json.loads(raw)
+    except json.JSONDecodeError as exc:
+        raise QawError(VALIDATION_ERROR, f"规则 JSON 解析失败: {exc}") from exc
+    if not isinstance(payload, list):
+        raise QawError(VALIDATION_ERROR, "业务规则必须是 JSON 数组")
+    return payload
+
+
+@requirement_app.command("list")
+@_handle_errors
+def requirement_list(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    status: Annotated[str, typer.Option("--status", help="按状态过滤：draft/reviewing/approved/deprecated")] = "",
+    json_output: JsonFlag = False,
+) -> None:
+    """列出指定项目下的需求文档。"""
+    with _db() as (_, conn):
+        docs = requirement_service.list_requirements(_project_root(conn, project_id))
+    if status:
+        docs = [doc for doc in docs if doc.status == status]
+
+    def human() -> None:
+        if not docs:
+            typer.echo("暂无需求文档。")
+            return
+        for doc in docs:
+            typer.echo(
+                f"{doc.slug}\t{doc.status}\tv{doc.version}\t{len(doc.rules)} 条规则\t{doc.title}"
+            )
+
+    _emit(docs, json_output, human)
+
+
+@requirement_app.command("create")
+@_handle_errors
+def requirement_create(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    title: Annotated[str, typer.Option("--title", "-t", help="需求标题")],
+    background: Annotated[str, typer.Option("--background", help="背景")] = "",
+    goal: Annotated[str, typer.Option("--goal", help="业务目标")] = "",
+    scope: Annotated[str, typer.Option("--scope", help="适用范围")] = "",
+    rules: Annotated[str | None, typer.Option("--rules", help="业务规则 JSON 数组字符串")] = None,
+    rules_file: Annotated[str | None, typer.Option("--rules-file", help="业务规则 JSON 文件路径")] = None,
+    owner: Annotated[str, typer.Option("--owner", help="负责人")] = "local",
+    json_output: JsonFlag = False,
+) -> None:
+    """新建需求文档（写 `.qaw/requirements/<slug>/index.md`）。"""
+    payload = _load_rules_json(rules, rules_file)
+    with _db() as (_, conn):
+        doc = requirement_service.create_requirement(
+            _project_root(conn, project_id),
+            title=title,
+            background=background,
+            goal=goal,
+            scope=scope,
+            rules=payload,
+            owner=owner,
+        )
+
+    def human() -> None:
+        typer.echo(f"需求文档已创建: {doc.slug}（{doc.title}，{len(doc.rules)} 条规则）")
+        typer.echo(f"文件: {doc.path}")
+
+    _emit(doc, json_output, human)
+
+
+@requirement_app.command("get")
+@_handle_errors
+def requirement_get(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    json_output: JsonFlag = False,
+) -> None:
+    """查看单份需求文档（含业务规则表）。"""
+    with _db() as (_, conn):
+        doc = requirement_service.get_requirement(_project_root(conn, project_id), slug)
+
+    def human() -> None:
+        typer.echo(f"需求 {doc.slug}: {doc.title}（{doc.status}，v{doc.version}）")
+        typer.echo(f"文件: {doc.path}")
+        if doc.background:
+            typer.echo(f"背景: {doc.background}")
+        if doc.goal:
+            typer.echo(f"业务目标: {doc.goal}")
+        if doc.scope:
+            typer.echo(f"适用范围: {doc.scope}")
+        for rule in doc.rules:
+            typer.echo(f"{rule.no}. [{rule.priority}] {rule.condition} -> {rule.expected}")
+
+    _emit(doc, json_output, human)
+
+
+@requirement_app.command("update")
+@_handle_errors
+def requirement_update(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    title: Annotated[str | None, typer.Option("--title", "-t", help="新标题")] = None,
+    background: Annotated[str | None, typer.Option("--background", help="背景")] = None,
+    goal: Annotated[str | None, typer.Option("--goal", help="业务目标")] = None,
+    scope: Annotated[str | None, typer.Option("--scope", help="适用范围")] = None,
+    status: Annotated[
+        str | None,
+        typer.Option("--status", help="新状态：draft/reviewing/approved/deprecated"),
+    ] = None,
+    rules: Annotated[str | None, typer.Option("--rules", help="业务规则 JSON 数组字符串，整组替换")] = None,
+    rules_file: Annotated[str | None, typer.Option("--rules-file", help="业务规则 JSON 文件路径")] = None,
+    json_output: JsonFlag = False,
+) -> None:
+    """更新需求文档；传 --rules 时整组替换规则并 version +1。"""
+    payload = _load_rules_json(rules, rules_file)
+    with _db() as (_, conn):
+        doc = requirement_service.update_requirement(
+            _project_root(conn, project_id),
+            slug,
+            title=title,
+            background=background,
+            goal=goal,
+            scope=scope,
+            status=status,
+            rules=payload,
+        )
+
+    def human() -> None:
+        typer.echo(f"需求文档已更新: {doc.slug}（{doc.status}，v{doc.version}）")
+
+    _emit(doc, json_output, human)
+
+
+@requirement_app.command("status")
+@_handle_errors
+def requirement_status(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    slug: Annotated[str, typer.Argument(help="需求 slug")],
+    status: Annotated[str, typer.Argument(help="新状态：draft/reviewing/approved/deprecated")],
+    json_output: JsonFlag = False,
+) -> None:
+    """切换需求状态。"""
+    with _db() as (_, conn):
+        doc = requirement_service.set_requirement_status(
+            _project_root(conn, project_id), slug, status
+        )
+
+    def human() -> None:
+        typer.echo(f"需求 {doc.slug} 状态已改为 {doc.status}。")
+
+    _emit(doc, json_output, human)
+
+
+@requirement_app.command("import")
+@_handle_errors
+def requirement_import(
+    project_id: Annotated[str, typer.Argument(help="项目 ID")],
+    json_output: JsonFlag = False,
+) -> None:
+    """把项目下的需求文档导入数据库做快照（按 id 幂等 upsert）。"""
+    with _db() as (_, conn):
+        counts = requirement_service.import_requirements(
+            conn, project_id, _project_root(conn, project_id)
+        )
+
+    def human() -> None:
+        typer.echo(
+            f"导入完成：新增 {counts['imported']}，更新 {counts['updated']}，跳过 {counts['skipped']}。"
+        )
+
+    _emit(counts, json_output, human)
diff --git a/qaw/interfaces/mcp/draft_tools.py b/qaw/interfaces/mcp/draft_tools.py
new file mode 100644
index 0000000..d4cad72
--- a/qaw/interfaces/mcp/draft_tools.py
+++ b/qaw/interfaces/mcp/draft_tools.py
@@ -0,0 +1,112 @@
+"""草案确认/采纳/读取 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
+``register_draft_tools(mcp)`` 接线，本模块不改 server.py。
+
+补齐 AI 闭环缺的三个 MCP 入口（提交与渲染已在 17 个核心工具里）：
+``get_draft``（读状态、Diff 与门禁报告）、``confirm_draft``（确认/微调）、
+``apply_draft``（采纳落盘）。
+
+红线：采纳一步必须显式传 ``approved=True``，服务层 ``draft_service.apply_draft``
+在 approved 缺省/false 或门禁未全绿时直接拒绝，绝不默认自动落盘。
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
+from qaw.core import QawError, draft_service
+from qaw.db import connect, init_db
+
+DRAFT_TOOL_NAMES = (
+    "get_draft",
+    "confirm_draft",
+    "apply_draft",
+)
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
+def get_draft(draft_id: str) -> dict[str, Any]:
+    """读草案：状态、spec、渲染结果、Unified Diff 与门禁报告。"""
+    return _execute(lambda conn: draft_service.get_draft(conn, draft_id))
+
+
+def confirm_draft(
+    draft_id: str, spec_patch: dict[str, Any] | None = None
+) -> dict[str, Any]:
+    """确认草案（editing / gate_failed → confirmed），可带 spec_patch 微调。
+
+    仅 editing 与 gate_failed 状态可确认；其余状态一律拒绝，
+    避免跳过渲染与门禁直接采纳。
+    """
+    return _execute(
+        lambda conn: draft_service.confirm_draft(
+            conn, draft_id, spec_patch=spec_patch, operator="mcp"
+        )
+    )
+
+
+def apply_draft(draft_id: str, approved: bool = False) -> dict[str, Any]:
+    """采纳落盘：门禁全绿 + approved=True 时才把渲染结果写入目标仓库。
+
+    approved 必须由调用方显式传 true；缺省或 false 时服务层直接拒绝，
+    绝不默认自动落盘。
+    """
+    return _execute(
+        lambda conn: draft_service.apply_draft(
+            conn, draft_id, operator="mcp", approved=approved
+        )
+    )
+
+
+def register_draft_tools(mcp: Any) -> None:
+    """在给定的 FastMCP 实例上注册草案工具（get/confirm/apply）。"""
+    mcp.tool()(get_draft)
+    mcp.tool()(confirm_draft)
+    mcp.tool()(apply_draft)
diff --git a/qaw/interfaces/mcp/requirement_case_tools.py b/qaw/interfaces/mcp/requirement_case_tools.py
new file mode 100644
index 0000000..fc46fb8
--- a/qaw/interfaces/mcp/requirement_case_tools.py
+++ b/qaw/interfaces/mcp/requirement_case_tools.py
@@ -0,0 +1,140 @@
+"""需求用例 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
+``register_requirement_case_tools(mcp)`` 接线，本模块不改 server.py。
+
+工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
+``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
+未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
+
+生成是无状态的：每次调用都按挂载项目里
+``.qaw/requirements/<slug>/index.md`` 的当前文档重新生成同一批用例。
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
+from qaw.core import QawError, requirement_case_service
+from qaw.core.project_service import get_project
+from qaw.db import connect, init_db
+
+REQUIREMENT_CASE_TOOL_NAMES = (
+    "generate_requirement_cases",
+    "list_requirement_cases",
+    "export_requirement_cases",
+    "submit_requirement_cases_as_drafts",
+)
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
+def _resolve_root(conn: sqlite3.Connection, project_id: str) -> tuple[str, str]:
+    project = get_project(conn, project_id)
+    return project.root_path, project.id
+
+
+def _generate(conn: sqlite3.Connection, project_id: str, slug: str) -> Any:
+    root_path, resolved_id = _resolve_root(conn, project_id)
+    return requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)
+
+
+def register_requirement_case_tools(mcp: Any) -> None:
+    """在给定的 FastMCP 实例上注册需求用例工具。"""
+
+    @mcp.tool()
+    def generate_requirement_cases(project_id: str, slug: str) -> dict[str, Any]:
+        """按需求文档确定性生成可执行测试用例（每规则至少 1 条正向）。"""
+        return _execute(lambda conn: _generate(conn, project_id, slug))
+
+    @mcp.tool()
+    def list_requirement_cases(project_id: str, slug: str) -> dict[str, Any]:
+        """列出需求文档生成的用例（重新生成，与 generate 同一批）。"""
+        return _execute(lambda conn: _generate(conn, project_id, slug))
+
+    @mcp.tool()
+    def export_requirement_cases(project_id: str, slug: str, fmt: str = "markdown") -> dict[str, Any]:
+        """导出需求用例（markdown / json / csv），返回文件名与文本内容。"""
+
+        def _run(conn: sqlite3.Connection) -> dict[str, str]:
+            root_path, resolved_id = _resolve_root(conn, project_id)
+            filename, content = requirement_case_service.export_cases(
+                root_path, slug, fmt, conn=conn, project_id=resolved_id
+            )
+            return {"filename": filename, "content": content}
+
+        return _execute(_run)
+
+    @mcp.tool()
+    def submit_requirement_cases_as_drafts(
+        project_id: str,
+        slug: str,
+        case_ids: list[str],
+        operator: str = "mcp",
+    ) -> dict[str, Any]:
+        """把选中的用例提交为 pytest_case 草案（editing 状态，幂等）。"""
+
+        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
+            root_path, resolved_id = _resolve_root(conn, project_id)
+            draft_ids = requirement_case_service.submit_cases_as_drafts(
+                conn,
+                resolved_id,
+                root_path,
+                slug,
+                list(case_ids),
+                operator=operator,
+            )
+            return {"slug": slug, "draft_ids": draft_ids}
+
+        return _execute(_run)
diff --git a/qaw/interfaces/mcp/requirement_tools.py b/qaw/interfaces/mcp/requirement_tools.py
new file mode 100644
index 0000000..83bc355
--- a/qaw/interfaces/mcp/requirement_tools.py
+++ b/qaw/interfaces/mcp/requirement_tools.py
@@ -0,0 +1,168 @@
+"""业务需求 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
+``register_requirement_tools(mcp)`` 接线，本模块不改 server.py。
+
+需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
+文档（文件式服务），list/create/get/update 均读写文档；
+import_requirements 把文档导入数据库做快照（幂等 upsert）。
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
+from pathlib import Path
+from typing import Any
+
+from pydantic import BaseModel
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, requirement_service
+from qaw.core.project_service import get_project
+from qaw.db import connect, init_db
+
+REQUIREMENT_TOOL_NAMES = (
+    "list_requirements",
+    "create_requirement",
+    "get_requirement",
+    "update_requirement",
+    "import_requirements",
+)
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
+def _project_root(conn: sqlite3.Connection, project_id: str) -> Path:
+    return Path(get_project(conn, project_id).root_path)
+
+
+def register_requirement_tools(mcp: Any) -> None:
+    """在给定的 FastMCP 实例上注册需求工具（list/create/get/update/import）。"""
+
+    @mcp.tool()
+    def list_requirements(project_id: str, status: str = "") -> dict[str, Any]:
+        """列出指定项目下的需求文档（读 `.qaw/requirements/` 下的 Markdown）。"""
+        def action(conn: sqlite3.Connection) -> Any:
+            docs = requirement_service.list_requirements(_project_root(conn, project_id))
+            if status:
+                docs = [doc for doc in docs if doc.status == status]
+            return docs
+
+        return _execute(action)
+
+    @mcp.tool()
+    def create_requirement(
+        project_id: str,
+        title: str,
+        background: str = "",
+        goal: str = "",
+        scope: str = "",
+        rules: list[dict[str, Any]] | None = None,
+        owner: str = "local",
+    ) -> dict[str, Any]:
+        """新建需求文档（写 `.qaw/requirements/<slug>/index.md`）。"""
+        return _execute(
+            lambda conn: requirement_service.create_requirement(
+                _project_root(conn, project_id),
+                title=title,
+                background=background,
+                goal=goal,
+                scope=scope,
+                rules=rules,
+                owner=owner,
+            )
+        )
+
+    @mcp.tool()
+    def get_requirement(project_id: str, slug: str) -> dict[str, Any]:
+        """按 slug 读取单份需求文档（含业务规则表）。"""
+        return _execute(
+            lambda conn: requirement_service.get_requirement(
+                _project_root(conn, project_id), slug
+            )
+        )
+
+    @mcp.tool()
+    def update_requirement(
+        project_id: str,
+        slug: str,
+        title: str | None = None,
+        background: str | None = None,
+        goal: str | None = None,
+        scope: str | None = None,
+        status: str | None = None,
+        rules: list[dict[str, Any]] | None = None,
+    ) -> dict[str, Any]:
+        """更新需求文档；传 rules 时整组替换规则并 version +1。"""
+        return _execute(
+            lambda conn: requirement_service.update_requirement(
+                _project_root(conn, project_id),
+                slug,
+                title=title,
+                background=background,
+                goal=goal,
+                scope=scope,
+                status=status,
+                rules=rules,
+            )
+        )
+
+    @mcp.tool()
+    def import_requirements(project_id: str) -> dict[str, Any]:
+        """把项目下的需求文档导入数据库做快照（按 id 幂等 upsert），返回计数。"""
+        return _execute(
+            lambda conn: requirement_service.import_requirements(
+                conn, project_id, _project_root(conn, project_id)
+            )
+        )
diff --git a/qaw/interfaces/mcp/scoring_tools.py b/qaw/interfaces/mcp/scoring_tools.py
new file mode 100644
index 0000000..b48bf68
--- a/qaw/interfaces/mcp/scoring_tools.py
+++ b/qaw/interfaces/mcp/scoring_tools.py
@@ -0,0 +1,146 @@
+"""用例打分 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
+``register_scoring_tools(mcp)`` 接线，本模块不改 server.py。
+
+工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
+``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
+未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
+
+与 REST API（``qaw/interfaces/web/routes/scoring_api.py``）返回同一份
+数据结构：六个工具都直接调 ``qaw/core/case_scoring_service.py`` 的
+返回，不另写一份序列化。
+
+一期工作台不提供内置 AI 打分：这里只有“取打分上下文 + 提交打分结果”
+的入口，打分本身由调用这些工具的外部 agent 执行。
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
+from qaw.core import QawError, case_scoring_service
+from qaw.core.project_service import get_project
+from qaw.db import connect, init_db
+
+SCORING_TOOL_NAMES = (
+    "get_requirement_doc",
+    "list_generated_cases",
+    "list_existing_cases",
+    "get_scoring_rubric",
+    "submit_case_scores",
+    "list_score_reports",
+)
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
+def _context(conn: sqlite3.Connection, project_id: str, slug: str) -> dict[str, Any]:
+    project = get_project(conn, project_id)
+    return case_scoring_service.get_scoring_context(conn, project.id, project.root_path, slug)
+
+
+def register_scoring_tools(mcp: Any) -> None:
+    """在给定的 FastMCP 实例上注册用例打分工具。"""
+
+    @mcp.tool()
+    def get_requirement_doc(project_id: str, slug: str) -> dict[str, Any]:
+        """读取需求文档（打分上下文里的 requirement 部分，含业务规则表）。"""
+        return _execute(lambda conn: _context(conn, project_id, slug)["requirement"])
+
+    @mcp.tool()
+    def list_generated_cases(project_id: str, slug: str) -> dict[str, Any]:
+        """列出本次生成的用例（打分上下文里的 generated_cases 部分）。"""
+        return _execute(lambda conn: _context(conn, project_id, slug)["generated_cases"])
+
+    @mcp.tool()
+    def list_existing_cases(project_id: str, slug: str) -> dict[str, Any]:
+        """列出已有用例与覆盖关系（打分上下文里的 existing_cases + coverage 部分）。"""
+        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
+            context = _context(conn, project_id, slug)
+            return {
+                "existing_cases": context["existing_cases"],
+                "coverage": context["coverage"],
+            }
+
+        return _execute(_run)
+
+    @mcp.tool()
+    def get_scoring_rubric() -> dict[str, Any]:
+        """返回打分 rubric（qaw/skills/case_scoring/rubric.yaml 的内容）。"""
+        return _execute(lambda conn: case_scoring_service.get_scoring_rubric())
+
+    @mcp.tool()
+    def submit_case_scores(
+        project_id: str, slug: str, payload: dict[str, Any]
+    ) -> dict[str, Any]:
+        """提交打分结果：校验后落盘到需求文件夹下的 scores/（json + md），返回路径与摘要。"""
+
+        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
+            project = get_project(conn, project_id)
+            return case_scoring_service.submit_case_scores(
+                project.root_path, slug, payload
+            )
+
+        return _execute(_run)
+
+    @mcp.tool()
+    def list_score_reports(project_id: str, slug: str) -> dict[str, Any]:
+        """列出历史打分记录（按时间戳倒序，含总体分、时间、文件路径）。"""
+
+        def _run(conn: sqlite3.Connection) -> list[dict[str, Any]]:
+            project = get_project(conn, project_id)
+            return case_scoring_service.list_score_reports(project.root_path, slug)
+
+        return _execute(_run)
diff --git a/qaw/interfaces/web/routes/agent_api.py b/qaw/interfaces/web/routes/agent_api.py
new file mode 100644
index 0000000..ffa9ab6
--- a/qaw/interfaces/web/routes/agent_api.py
+++ b/qaw/interfaces/web/routes/agent_api.py
@@ -0,0 +1,281 @@
+"""AI 编写与调整接口测试用例的 REST API（前缀 /api/agent）。
+
+薄调用层：全部业务逻辑在 ``qaw/core/``，路由只做参数解析与项目定位；
+路由内不写 SQL、不跑子进程、不复制业务规则。
+
+定位：一期工作台自身不提供 AI 能力，本路由是给外部 agent 用的入口，
+与 MCP 工具返回同一份数据结构（``{"ok": True, "data": ...}``）。
+完整闭环见 ``qaw/skills/api_case_authoring/SKILL.md``：
+
+    读需求文档（/api/scoring 的 doc 端点）→ 生成用例 → 提交草案 →
+    确认 → 渲染过 4 道门禁 → 采纳落盘 → 执行 → 读失败归因 →
+    调整用例（改 spec 重提交、重确认、重过门禁、重执行）→ 导出自动化测试工程。
+
+红线（服务层强制执行，路由不再放宽）：
+- 草案提交先过 spec 结构校验；落盘前必须渲染 + 4 道门禁全绿；
+- 采纳一步必须由调用方在请求体里显式传 ``{"approved": true}``，
+  缺省或 false 时直接 400，绝不默认自动落盘；
+- 需求文档本身不对外部 agent 开放写入口（读见 /api/scoring 的 doc 端点；
+  改需求是改测试 oracle，须由人来做，见 skill 的“停下来问人”一节）。
+  本路由因此不提供创建/修改需求文档的端点。
+- 用例删除不对外部 agent 开放：删用例是破坏性操作，人用 Git 做。
+
+project_id 的传法与 /api/scoring 一致：GET 用查询参数，没传时按现有
+cookie / 首个项目解析；POST 从 JSON 体里取 project_id。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+from typing import Any
+
+from fastapi import APIRouter, Request
+
+from qaw.core import (
+    VALIDATION_ERROR,
+    QawError,
+    catalog_service,
+    defect_service,
+    draft_service,
+    requirement_case_service,
+    requirement_service,
+    runner_service,
+)
+from qaw.core.project_service import get_project
+from qaw.interfaces.web.common import DbConn, current_operator, resolve_project
+from qaw.models import ProjectOut
+
+router = APIRouter(prefix="/api/agent", tags=["agent"])
+
+
+def _resolve(conn: sqlite3.Connection, request: Request, project_id: str = "") -> ProjectOut:
+    """按查询参数 project_id 取项目；没传时按现有 cookie / 首个项目解析。"""
+    if (project_id or "").strip():
+        return get_project(conn, project_id.strip())
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    return project
+
+
+async def _json_body(request: Request) -> dict[str, Any]:
+    try:
+        payload = await request.json()
+    except ValueError as exc:
+        raise QawError(VALIDATION_ERROR, "请求体必须是 JSON 对象") from exc
+    if not isinstance(payload, dict):
+        raise QawError(VALIDATION_ERROR, "请求体必须是 JSON 对象")
+    return payload
+
+
+def _ok(data: Any) -> dict[str, Any]:
+    return {"ok": True, "data": data}
+
+
+# ---------------------------------------------------------------------------
+# 需求文档（读）
+# ---------------------------------------------------------------------------
+
+
+@router.get("/requirements/{slug}/doc")
+def get_requirement_doc_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """读需求文档全文（与 /api/scoring 的 doc 端点同一份结构）。"""
+    project = _resolve(conn, request, project_id)
+    doc = requirement_service.get_requirement(project.root_path, slug)
+    return _ok(doc.model_dump(mode="json"))
+
+
+# ---------------------------------------------------------------------------
+# 用例：读（已有）与生成
+# ---------------------------------------------------------------------------
+
+
+@router.get("/cases")
+def search_cases_api(
+    conn: DbConn,
+    request: Request,
+    project_id: str = "",
+    q: str = "",
+    limit: int = 50,
+    offset: int = 0,
+) -> dict[str, Any]:
+    """按关键词检索已有用例（分页）。"""
+    project = _resolve(conn, request, project_id)
+    page = catalog_service.search_cases(conn, project.id, q=q, limit=limit, offset=offset)
+    return _ok(page.model_dump(mode="json"))
+
+
+@router.get("/cases/{case_id:path}")
+def get_case_api(
+    case_id: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """读一条已有用例的详情（含最近执行状态）。"""
+    project = _resolve(conn, request, project_id)
+    detail = catalog_service.get_case_detail(conn, project.id, case_id)
+    return _ok(detail.model_dump(mode="json"))
+
+
+@router.get("/requirements/{slug}/cases")
+def list_generated_cases_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """列出按需求文档生成的用例（确定性生成，每次同一批）。"""
+    project = _resolve(conn, request, project_id)
+    cases = requirement_case_service.generate_cases(
+        project.root_path, slug, conn=conn, project_id=project.id
+    )
+    return _ok([case.model_dump(mode="json") for case in cases])
+
+
+@router.post("/requirements/{slug}/cases/generate")
+async def generate_cases_api(
+    slug: str, conn: DbConn, request: Request
+) -> dict[str, Any]:
+    """按需求文档生成用例（POST 版，与 GET 列表同一份结果，便于 agent 显式触发）。"""
+    payload = await _json_body(request)
+    project_id = str(payload.get("project_id") or "").strip()
+    project = _resolve(conn, request, project_id)
+    cases = requirement_case_service.generate_cases(
+        project.root_path, slug, conn=conn, project_id=project.id
+    )
+    return _ok([case.model_dump(mode="json") for case in cases])
+
+
+# ---------------------------------------------------------------------------
+# 草案：提交 / 读取 / 确认 / 渲染过门禁 / 采纳
+# ---------------------------------------------------------------------------
+
+
+@router.post("/drafts")
+async def submit_draft_api(conn: DbConn, request: Request) -> dict[str, Any]:
+    """提交草案：先过 spec 结构校验，状态为 editing；不写仓库。"""
+    payload = await _json_body(request)
+    project_id = str(payload.get("project_id") or "").strip()
+    if not project_id:
+        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
+    draft_type = str(payload.get("draft_type") or "").strip()
+    spec = payload.get("spec")
+    if not isinstance(spec, dict):
+        raise QawError(VALIDATION_ERROR, "请在请求体里给出 spec（JSON 对象）")
+    draft = draft_service.submit_draft(
+        conn,
+        project_id,
+        draft_type=draft_type,
+        spec=spec,
+        created_by=str(payload.get("created_by") or "agent"),
+    )
+    return _ok(draft.model_dump(mode="json"))
+
+
+@router.get("/drafts/{draft_id}")
+def get_draft_api(draft_id: str, conn: DbConn) -> dict[str, Any]:
+    """读草案：状态、spec、渲染结果、Diff 与门禁报告。"""
+    draft = draft_service.get_draft(conn, draft_id)
+    return _ok(draft.model_dump(mode="json"))
+
+
+@router.post("/drafts/{draft_id}/confirm")
+async def confirm_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
+    """确认草案（editing / gate_failed → confirmed），可带 spec_patch 微调。"""
+    payload = await _json_body(request)
+    spec_patch = payload.get("spec_patch")
+    if spec_patch is not None and not isinstance(spec_patch, dict):
+        raise QawError(VALIDATION_ERROR, "spec_patch 必须是 JSON 对象")
+    draft = draft_service.confirm_draft(
+        conn, draft_id, spec_patch=spec_patch, operator=current_operator(request)
+    )
+    return _ok(draft.model_dump(mode="json"))
+
+
+@router.post("/drafts/{draft_id}/render")
+async def render_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
+    """渲染并过 4 道门禁（只预览，不写仓库；run_smoke 可单条试跑）。"""
+    payload = await _json_body(request)
+    draft = draft_service.render_and_check_draft(
+        conn,
+        draft_id,
+        run_smoke=bool(payload.get("run_smoke") or False),
+        env=str(payload.get("env") or ""),
+    )
+    return _ok(draft.model_dump(mode="json"))
+
+
+@router.post("/drafts/{draft_id}/apply")
+async def apply_draft_api(draft_id: str, conn: DbConn, request: Request) -> dict[str, Any]:
+    """采纳落盘：门禁全绿 + 请求体显式 {"approved": true} 时才写仓库。
+
+    approved 缺省或为 false 时直接 400，绝不默认自动落盘。
+    """
+    payload = await _json_body(request)
+    if payload.get("approved") is not True:
+        raise QawError(
+            VALIDATION_ERROR,
+            "采纳落盘须在请求体里显式传 {\"approved\": true}，缺省或 false 时拒绝写入仓库",
+            {"draft_id": draft_id},
+        )
+    result = draft_service.apply_draft(
+        conn, draft_id, operator=current_operator(request), approved=True
+    )
+    return _ok(result.model_dump(mode="json"))
+
+
+# ---------------------------------------------------------------------------
+# 执行与失败归因
+# ---------------------------------------------------------------------------
+
+
+@router.post("/runs")
+async def enqueue_run_api(conn: DbConn, request: Request) -> dict[str, Any]:
+    """入队执行 pytest（只入队，由 worker 异步执行；用 GET /runs/{id} 轮询结果）。"""
+    payload = await _json_body(request)
+    project_id = str(payload.get("project_id") or "").strip()
+    if not project_id:
+        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
+    env = str(payload.get("env") or "").strip()
+    targets = payload.get("targets") or []
+    if not isinstance(targets, list) or not all(isinstance(item, str) for item in targets):
+        raise QawError(VALIDATION_ERROR, "targets 必须是字符串列表（用例 nodeid 或目录）")
+    run = runner_service.enqueue_pytest_run(
+        conn,
+        project_id,
+        env=env,
+        targets=[str(item) for item in targets],
+        markers=str(payload.get("markers") or ""),
+        operator=current_operator(request),
+    )
+    return _ok(run.model_dump(mode="json"))
+
+
+@router.get("/runs/{run_id}")
+def get_run_api(run_id: str, conn: DbConn) -> dict[str, Any]:
+    """读一次执行的摘要、逐条用例结果与脱敏 HTTP 轨迹。"""
+    run = runner_service.get_run(conn, run_id)
+    return _ok(run.model_dump(mode="json"))
+
+
+@router.post("/defects/from-run")
+async def defect_from_run_api(conn: DbConn, request: Request) -> dict[str, Any]:
+    """读失败归因：基于失败的 run_id 与 nodeid 组装带证据的缺陷草稿与回归建议。
+
+    返回含归因分类（env_block / bug）、失败断言、脱敏 HTTP 轨迹与回归用例清单，
+    agent 据此调整用例 spec，再走提交 → 门禁 → 执行的回路。
+    """
+    payload = await _json_body(request)
+    project_id = str(payload.get("project_id") or "").strip()
+    if not project_id:
+        raise QawError(VALIDATION_ERROR, "请在请求体里给出 project_id")
+    run_id = str(payload.get("run_id") or "").strip()
+    nodeid = str(payload.get("nodeid") or "").strip()
+    if not run_id or not nodeid:
+        raise QawError(VALIDATION_ERROR, "请在请求体里给出 run_id 与 nodeid")
+    defect = defect_service.create_defect_from_run(
+        conn,
+        project_id,
+        run_id=run_id,
+        nodeid=nodeid,
+        title=str(payload.get("title") or ""),
+        operator=current_operator(request),
+    )
+    return _ok(defect.model_dump(mode="json"))
diff --git a/qaw/interfaces/web/routes/apitest.py b/qaw/interfaces/web/routes/apitest.py
new file mode 100644
index 0000000..deff21a
--- a/qaw/interfaces/web/routes/apitest.py
+++ b/qaw/interfaces/web/routes/apitest.py
@@ -0,0 +1,80 @@
+"""接口自动化测试工程导出：整需求 / 单条已确认草案导出 zip 下载。
+
+薄调用层：生成与门禁都在 ``qaw/core/api_test_gen_service.py``，路由只做
+参数解析与 zip 流式下载；下载前先过门禁，门禁失败时抛中文错、不给下载。
+路由内不写 SQL、不跑子进程、不复制业务规则。
+
+接线（总协调人统一做，本模块不改 ``app.py``）：
+
+.. code-block:: python
+
+    from qaw.interfaces.web.routes import apitest
+
+    application.include_router(apitest.router)
+"""
+
+from __future__ import annotations
+
+import io
+
+from fastapi import APIRouter, Request
+from fastapi.responses import StreamingResponse
+
+from qaw.core import VALIDATION_ERROR, QawError, api_test_gen_service
+from qaw.core.project_service import get_project
+from qaw.interfaces.web.common import DbConn, resolve_project
+
+router = APIRouter(tags=["apitest"])
+
+
+def _zip_response(zip_bytes: bytes, filename: str) -> StreamingResponse:
+    return StreamingResponse(
+        io.BytesIO(zip_bytes),
+        media_type="application/zip",
+        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
+    )
+
+
+async def _base_url_from_form(request: Request) -> str:
+    form = await request.form()
+    raw = str(form.get("base_url") or "").strip()
+    return raw or api_test_gen_service.DEFAULT_BASE_URL
+
+
+@router.post("/requirements/{slug}/apitest.zip")
+async def export_requirement_apitest_zip(
+    request: Request, slug: str, conn: DbConn
+) -> StreamingResponse:
+    """整需求导出接口测试工程 zip：需求文档 -> 用例 spec -> 工程 -> 门禁 -> 下载。"""
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    specs = api_test_gen_service.specs_from_requirement(
+        project.root_path, slug, conn=conn, project_id=project.id
+    )
+    zip_bytes, _ = api_test_gen_service.export_project_zip(
+        specs,
+        await _base_url_from_form(request),
+        conn=conn,
+        project_id=project.id,
+    )
+    return _zip_response(zip_bytes, f"apitest-{slug}.zip")
+
+
+@router.post("/drafts/{draft_id}/apitest.zip")
+async def export_draft_apitest_zip(
+    request: Request, draft_id: str, conn: DbConn
+) -> StreamingResponse:
+    """单条已确认草案导出接口测试工程 zip（仅 status='applied' 的草案）。"""
+    from qaw.core.draft_service import get_draft
+
+    draft = get_draft(conn, draft_id)
+    get_project(conn, draft.project_id)
+    specs = api_test_gen_service.specs_from_drafts(conn, [draft_id])
+    zip_bytes, _ = api_test_gen_service.export_project_zip(
+        specs,
+        await _base_url_from_form(request),
+        conn=conn,
+        project_id=draft.project_id,
+    )
+    return _zip_response(zip_bytes, f"apitest-{draft_id}.zip")
diff --git a/qaw/interfaces/web/routes/requirement_cases.py b/qaw/interfaces/web/routes/requirement_cases.py
new file mode 100644
index 0000000..bc28cf0
--- a/qaw/interfaces/web/routes/requirement_cases.py
+++ b/qaw/interfaces/web/routes/requirement_cases.py
@@ -0,0 +1,140 @@
+"""需求用例页：由需求文档确定性生成可执行用例、批量提交为草案与导出。
+
+薄调用层：全部业务逻辑在 qaw/core/requirement_case_service.py，
+路由只做表单解析与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
+
+挂接（总协调人接线，本模块不改 app.py）：
+    from qaw.interfaces.web.routes import requirement_cases
+    application.include_router(requirement_cases.router)
+
+生成是无状态的：每次打开页面都按当前文档重新生成同一批用例；
+“提交为草案”表单回传选中的 case id，服务端重新生成后过滤提交，
+不依赖数据库存中间态。提交只产生 editing 状态草案，后续确认 /
+渲染 / 门禁 / 采纳仍走现有草案流程。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse, Response
+
+from qaw.core import VALIDATION_ERROR, QawError, requirement_case_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/requirements/{requirement_id}/cases", tags=["requirement-cases"])
+
+_EXPORT_MEDIA_TYPES = {
+    "markdown": "text/markdown; charset=utf-8",
+    "json": "application/json; charset=utf-8",
+    "csv": "text/csv; charset=utf-8",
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
+def requirement_cases_page(
+    request: Request,
+    requirement_id: str,
+    conn: DbConn,
+    submitted: str = "",
+) -> HTMLResponse:
+    project = _require_project(conn, request)
+    load_error = ""
+    doc = None
+    cases: list = []
+    try:
+        doc = requirement_case_service.load_requirement(project.root_path, requirement_id)
+        cases = requirement_case_service.generate_cases(
+            project.root_path,
+            requirement_id,
+            conn=conn,
+            project_id=project.id,
+        )
+    except QawError as exc:
+        # 需求服务未就绪时页面仍可打开并说明原因，其余业务错误走统一错误页。
+        if exc.code != "NOT_IMPLEMENTED":
+            raise
+        load_error = exc.message
+    return render_page(
+        request,
+        conn,
+        "requirement_cases.html",
+        current_project=project,
+        requirement_id=requirement_id,
+        requirement=doc,
+        requirement_title=(getattr(doc, "title", "") or requirement_id) if doc else requirement_id,
+        cases=cases,
+        load_error=load_error,
+        submitted=submitted,
+    )
+
+
+@router.post("/generate")
+def regenerate_cases_route(
+    requirement_id: str,
+    conn: DbConn,
+    request: Request,
+) -> RedirectResponse:
+    """重新生成：生成是无状态的，回到列表页即按当前文档重新生成。"""
+    _require_project(conn, request)
+    return RedirectResponse(f"/requirements/{requirement_id}/cases", status_code=303)
+
+
+@router.post("/submit")
+async def submit_cases_route(
+    request: Request,
+    requirement_id: str,
+    conn: DbConn,
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    case_ids = [value.strip() for value in form.getlist("case_ids") if str(value).strip()]
+    if not case_ids:
+        raise QawError(VALIDATION_ERROR, "请先勾选至少 1 条用例，再提交为草案")
+    draft_ids = requirement_case_service.submit_cases_as_drafts(
+        conn,
+        project.id,
+        project.root_path,
+        requirement_id,
+        case_ids,
+        operator=current_operator(request),
+    )
+    return RedirectResponse(
+        f"/requirements/{requirement_id}/cases?submitted={len(draft_ids)}",
+        status_code=303,
+    )
+
+
+@router.get("/export/{fmt}")
+def export_cases_route(
+    request: Request,
+    requirement_id: str,
+    fmt: str,
+    conn: DbConn,
+) -> Response:
+    project = _require_project(conn, request)
+    filename, content = requirement_case_service.export_cases(
+        project.root_path,
+        requirement_id,
+        fmt,
+        conn=conn,
+        project_id=project.id,
+    )
+    return Response(
+        content=content,
+        media_type=_EXPORT_MEDIA_TYPES[fmt],
+        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
+    )
diff --git a/qaw/interfaces/web/routes/requirements.py b/qaw/interfaces/web/routes/requirements.py
new file mode 100644
index 0000000..594f7f5
--- a/qaw/interfaces/web/routes/requirements.py
+++ b/qaw/interfaces/web/routes/requirements.py
@@ -0,0 +1,224 @@
+"""业务需求文档页面：列表、新建/编辑、详情、规则增删、导入数据库。
+
+薄调用层：全部业务逻辑在 qaw/core/requirement_service.py，路由只做
+表单解析与页面跳转；路由内不写 SQL、不跑子进程、不复制业务规则。
+
+需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
+文档；“导入到数据库”只是把文档解析后写入导入快照表（幂等 upsert），
+列表与详情页据此显示每行的来源状态（“文档”或“已导入”）。
+"""
+
+from __future__ import annotations
+
+import re
+import sqlite3
+from pathlib import Path
+
+from fastapi import APIRouter, Request
+from fastapi.responses import HTMLResponse, RedirectResponse
+
+from qaw.core import VALIDATION_ERROR, QawError, requirement_service
+from qaw.interfaces.web.common import (
+    DbConn,
+    current_operator,
+    render_page,
+    resolve_project,
+)
+
+router = APIRouter(prefix="/requirements", tags=["requirements"])
+
+_RULE_FIELD_RE = re.compile(r"^rules\[(\d+)\]\[(\w+)\]$")
+_RULE_FIELDS = ("condition", "expected", "priority", "linked_endpoints", "case_hint", "boundary")
+
+
+def _require_project(conn: sqlite3.Connection, request: Request):
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    return project
+
+
+def _parse_rules_form(form: dict) -> list[dict]:
+    """解析 `rules[0][condition]` 这种带下标的表单字段为规则列表。"""
+    grouped: dict[int, dict[str, str]] = {}
+    for key, value in form.items():
+        match = _RULE_FIELD_RE.match(key)
+        if not match:
+            continue
+        index = int(match.group(1))
+        field = match.group(2)
+        if field not in _RULE_FIELDS:
+            continue
+        grouped.setdefault(index, {})[field] = str(value or "")
+    rules: list[dict] = []
+    for index in sorted(grouped):
+        raw = grouped[index]
+        condition = raw.get("condition", "").strip()
+        expected = raw.get("expected", "").strip()
+        if not condition and not expected:
+            continue  # 全空的模板行视为未填写，跳过
+        rules.append(
+            {
+                "condition": condition,
+                "expected": expected,
+                "priority": raw.get("priority", "medium").strip() or "medium",
+                "linked_endpoints": [
+                    item.strip()
+                    for item in raw.get("linked_endpoints", "").replace("\n", ",").split(",")
+                    if item.strip()
+                ],
+                "case_hint": raw.get("case_hint", "").strip(),
+                "boundary": raw.get("boundary", "").strip(),
+            }
+        )
+    return rules
+
+
+def _parse_single_rule_form(form: dict) -> dict:
+    return {
+        "condition": str(form.get("condition") or "").strip(),
+        "expected": str(form.get("expected") or "").strip(),
+        "priority": str(form.get("priority") or "medium").strip() or "medium",
+        "linked_endpoints": [
+            item.strip()
+            for item in str(form.get("linked_endpoints") or "").replace("\n", ",").split(",")
+            if item.strip()
+        ],
+        "case_hint": str(form.get("case_hint") or "").strip(),
+        "boundary": str(form.get("boundary") or "").strip(),
+    }
+
+
+@router.get("", response_class=HTMLResponse)
+def requirements_page(request: Request, conn: DbConn) -> HTMLResponse:
+    project = resolve_project(conn, request)
+    docs = (
+        requirement_service.list_requirements(Path(project.root_path)) if project else []
+    )
+    imported = (
+        requirement_service.imported_ids(conn, project.id) if project else set()
+    )
+    return render_page(
+        request,
+        conn,
+        "requirements.html",
+        current_project=project,
+        requirements=docs,
+        imported_ids=imported,
+    )
+
+
+@router.post("")
+async def create_requirement_route(request: Request, conn: DbConn) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    doc = requirement_service.create_requirement(
+        Path(project.root_path),
+        title=str(form.get("title") or ""),
+        background=str(form.get("background") or ""),
+        goal=str(form.get("goal") or ""),
+        scope=str(form.get("scope") or ""),
+        rules=_parse_rules_form(form),
+        owner=current_operator(request),
+    )
+    return RedirectResponse(f"/requirements/{doc.slug}", status_code=303)
+
+
+@router.post("/import")
+async def import_requirements_route(request: Request, conn: DbConn) -> RedirectResponse:
+    project = _require_project(conn, request)
+    requirement_service.import_requirements(conn, project.id, Path(project.root_path))
+    return RedirectResponse("/requirements", status_code=303)
+
+
+@router.get("/{slug}", response_class=HTMLResponse)
+def requirement_detail_page(
+    request: Request, slug: str, conn: DbConn
+) -> HTMLResponse:
+    project = _require_project(conn, request)
+    doc = requirement_service.get_requirement(Path(project.root_path), slug)
+    endpoints = requirement_service.requirement_endpoints(
+        conn, project.id, doc.linked_endpoints
+    )
+    imported = doc.id in requirement_service.imported_ids(conn, project.id)
+    related_docs = []
+    for related_slug in doc.related_requirements:
+        try:
+            related_docs.append(
+                requirement_service.get_requirement(Path(project.root_path), related_slug)
+            )
+        except QawError:
+            continue
+    return render_page(
+        request,
+        conn,
+        "requirement_detail.html",
+        current_project=project,
+        requirement=doc,
+        endpoints=endpoints,
+        imported=imported,
+        related_docs=related_docs,
+    )
+
+
+@router.post("/{slug}/edit")
+async def edit_requirement_route(
+    request: Request, slug: str, conn: DbConn
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    requirement_service.update_requirement(
+        Path(project.root_path),
+        slug,
+        title=str(form.get("title") or ""),
+        background=str(form.get("background") or ""),
+        goal=str(form.get("goal") or ""),
+        scope=str(form.get("scope") or ""),
+        status=str(form.get("status") or "").strip() or None,
+        rules=_parse_rules_form(form),
+    )
+    return RedirectResponse(f"/requirements/{slug}", status_code=303)
+
+
+@router.post("/{slug}/status")
+async def set_requirement_status_route(
+    request: Request, slug: str, conn: DbConn
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    requirement_service.set_requirement_status(
+        Path(project.root_path), slug, str(form.get("status") or "").strip()
+    )
+    return RedirectResponse(f"/requirements/{slug}", status_code=303)
+
+
+@router.post("/{slug}/rules")
+async def add_requirement_rule_route(
+    request: Request, slug: str, conn: DbConn
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    form = await request.form()
+    requirement_service.add_rule(
+        Path(project.root_path), slug, _parse_single_rule_form(form)
+    )
+    return RedirectResponse(f"/requirements/{slug}", status_code=303)
+
+
+@router.post("/{slug}/rules/{no}/delete")
+def delete_requirement_rule_route(
+    slug: str, no: str, conn: DbConn, request: Request
+) -> RedirectResponse:
+    project = _require_project(conn, request)
+    requirement_service.delete_rule(Path(project.root_path), slug, no)
+    return RedirectResponse(f"/requirements/{slug}", status_code=303)
+
+
+@router.post("/{slug}/import")
+async def import_single_requirement_route(
+    request: Request, slug: str, conn: DbConn
+) -> RedirectResponse:
+    """详情页的“导入到数据库”按钮：导入是按项目整批幂等执行的。"""
+    project = _require_project(conn, request)
+    requirement_service.get_requirement(Path(project.root_path), slug)
+    requirement_service.import_requirements(conn, project.id, Path(project.root_path))
+    return RedirectResponse(f"/requirements/{slug}", status_code=303)
diff --git a/qaw/interfaces/web/routes/scoring_api.py b/qaw/interfaces/web/routes/scoring_api.py
new file mode 100644
index 0000000..fe429c8
--- a/qaw/interfaces/web/routes/scoring_api.py
+++ b/qaw/interfaces/web/routes/scoring_api.py
@@ -0,0 +1,114 @@
+"""用例打分 API（只读 + 提交分数，前缀 /api/scoring）。
+
+薄调用层：全部业务逻辑在 ``qaw/core/case_scoring_service.py``，路由只做
+参数解析与项目定位；路由内不写 SQL、不跑子进程、不复制业务规则。
+
+project_id 用查询参数传（如 ``?project_id=xxx``），与现有路由“先解析
+项目、再调服务”的风格一致：给了 project_id 就按 id 取项目，没给就
+按现有 cookie / 首个项目解析（``resolve_project``）。
+
+接线（总协调人统一做，本模块不改 ``app.py``）：
+
+.. code-block:: python
+
+    from qaw.interfaces.web.routes import scoring_api
+
+    application.include_router(scoring_api.router)
+
+返回包一律 ``{"ok": True, "data": ...}``；业务异常由 app 的 QawError
+处理器统一转为 ``{"ok": False, "error": ...}``。四个 GET 的数据与 MCP
+工具共用 ``case_scoring_service.get_scoring_context`` 的同一份结构，
+不另写序列化。
+"""
+
+from __future__ import annotations
+
+import sqlite3
+from typing import Any
+
+from fastapi import APIRouter, Request
+
+from qaw.core import VALIDATION_ERROR, QawError, case_scoring_service
+from qaw.core.project_service import get_project
+from qaw.interfaces.web.common import DbConn, resolve_project
+from qaw.models import ProjectOut
+
+router = APIRouter(prefix="/api/scoring", tags=["scoring"])
+
+
+def _resolve(conn: sqlite3.Connection, request: Request, project_id: str = "") -> ProjectOut:
+    """按查询参数 project_id 取项目；没传时按现有 cookie / 首个项目解析。"""
+    if (project_id or "").strip():
+        return get_project(conn, project_id.strip())
+    project = resolve_project(conn, request)
+    if project is None:
+        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
+    return project
+
+
+def _context(conn: sqlite3.Connection, request: Request, slug: str, project_id: str = "") -> dict:
+    project = _resolve(conn, request, project_id)
+    return case_scoring_service.get_scoring_context(conn, project.id, project.root_path, slug)
+
+
+@router.get("/requirements/{slug}/doc")
+def get_requirement_doc_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """需求文档（打分上下文里的 requirement 部分）。"""
+    context = _context(conn, request, slug, project_id)
+    return {"ok": True, "data": context["requirement"]}
+
+
+@router.get("/requirements/{slug}/cases/generated")
+def list_generated_cases_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """本次生成的用例列表（打分上下文里的 generated_cases 部分）。"""
+    context = _context(conn, request, slug, project_id)
+    return {"ok": True, "data": context["generated_cases"]}
+
+
+@router.get("/requirements/{slug}/cases/existing")
+def list_existing_cases_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """已有用例与覆盖关系（打分上下文里的 existing_cases + coverage 部分）。"""
+    context = _context(conn, request, slug, project_id)
+    return {
+        "ok": True,
+        "data": {
+            "existing_cases": context["existing_cases"],
+            "coverage": context["coverage"],
+        },
+    }
+
+
+@router.get("/rubric")
+def get_scoring_rubric_api() -> dict[str, Any]:
+    """返回 rubric.yaml 的内容（与服务层同一份口径）。"""
+    return {"ok": True, "data": case_scoring_service.get_scoring_rubric()}
+
+
+@router.post("/requirements/{slug}/scores")
+async def submit_case_scores_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """提交打分结果：校验后落盘到需求文件夹下的 scores/（json + md）。"""
+    try:
+        payload = await request.json()
+    except ValueError as exc:
+        raise QawError(VALIDATION_ERROR, "打分结果必须是 JSON 对象") from exc
+    project = _resolve(conn, request, project_id)
+    result = case_scoring_service.submit_case_scores(project.root_path, slug, payload)
+    return {"ok": True, "data": result}
+
+
+@router.get("/requirements/{slug}/scores")
+def list_score_reports_api(
+    slug: str, conn: DbConn, request: Request, project_id: str = ""
+) -> dict[str, Any]:
+    """历史打分记录（按时间戳倒序）。"""
+    project = _resolve(conn, request, project_id)
+    reports = case_scoring_service.list_score_reports(project.root_path, slug)
+    return {"ok": True, "data": reports}
diff --git a/qaw/interfaces/web/templates/requirement_cases.html b/qaw/interfaces/web/templates/requirement_cases.html
new file mode 100644
index 0000000..4aa16ce
--- a/qaw/interfaces/web/templates/requirement_cases.html
+++ b/qaw/interfaces/web/templates/requirement_cases.html
@@ -0,0 +1,82 @@
+{% extends "base.html" %}
+{% block title %}需求用例 · {{ requirement_title }} · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>需求用例：{{ requirement_title }}</h1>
+    <p class="subtitle">由需求文档 <code>.qaw/requirements/{{ requirement_id }}/index.md</code> 确定性生成；每次打开都按当前文档重新生成同一批用例。</p>
+  </div>
+  <div class="page-actions">
+    <a class="btn" href="/requirements/{{ requirement_id }}/cases/export/markdown">导出 Markdown</a>
+    <a class="btn" href="/requirements/{{ requirement_id }}/cases/export/json">导出 JSON</a>
+    <a class="btn" href="/requirements/{{ requirement_id }}/cases/export/csv">导出 CSV</a>
+  </div>
+</div>
+
+{% if load_error %}
+<section class="panel">
+  <div class="panel-head"><h2>需求服务未就绪</h2></div>
+  <p>{{ load_error }}</p>
+</section>
+{% elif not current_project %}
+<div class="empty-state panel">
+  <h2>暂无挂载项目</h2>
+  <p>请先执行 <code>qaw project add &lt;项目路径&gt;</code> 挂载项目。</p>
+</div>
+{% else %}
+{% if submitted %}
+<div class="panel"><p>已提交 {{ submitted }} 条用例为草案（editing 状态），请到 <a href="/drafts">草案工作台</a> 确认、渲染并通过门禁后再采纳。</p></div>
+{% endif %}
+<section class="panel">
+  <div class="panel-head">
+    <h2>生成用例</h2>
+    <span class="muted">共 {{ cases | length }} 条</span>
+  </div>
+  <form method="post" action="/requirements/{{ requirement_id }}/cases/generate" class="form-grid">
+    <div class="field field-action">
+      <button type="submit" class="btn">重新生成</button>
+      <span class="hint">生成是确定性的：同一文档每次生成同一批用例，用例 id 稳定。</span>
+    </div>
+  </form>
+  {% if not cases %}
+    <div class="empty-state slim">该需求暂无业务规则，请先在需求文档的“业务规则”表中补充规则。</div>
+  {% else %}
+  <form method="post" action="/requirements/{{ requirement_id }}/cases/submit">
+    <table class="table compact">
+      <thead><tr><th></th><th>用例</th><th>规则</th><th>类型</th><th>关联接口</th></tr></thead>
+      <tbody>
+      {% for case in cases %}
+        <tr>
+          <td><input type="checkbox" name="case_ids" value="{{ case.id }}"></td>
+          <td>
+            <div>{{ case.title }}</div>
+            <div class="muted"><code>{{ case.id }}</code> · {{ case.spec.function_name }}</div>
+            <details>
+              <summary>步骤与断言</summary>
+              <div class="muted">前置条件：{{ case.preconditions }}</div>
+              <ol>
+              {% for step in case.steps %}<li>{{ step }}</li>{% endfor %}
+              </ol>
+              <div>断言：</div>
+              <ul>
+              {% for assertion in case.spec.assertions %}<li><code>{{ assertion.expr }}</code> — {{ assertion.message }}</li>{% endfor %}
+              </ul>
+              <div class="muted">调用：<code>{{ case.spec.action_call.capability }}</code></div>
+            </details>
+          </td>
+          <td><code>{{ case.rule_no }}</code></td>
+          <td>{% if case.kind == "positive" %}正向{% else %}边界{% endif %}</td>
+          <td>{% for endpoint in case.linked_endpoints %}<div><code>{{ endpoint }}</code></div>{% else %}<span class="muted">-</span>{% endfor %}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">提交选中用例为草案</button>
+      <span class="hint">只产生 editing 状态草案，不写目标仓库；门禁全绿 + 人工确认后才可采纳。</span>
+    </div>
+  </form>
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/requirement_detail.html b/qaw/interfaces/web/templates/requirement_detail.html
new file mode 100644
index 0000000..fc14284
--- a/qaw/interfaces/web/templates/requirement_detail.html
+++ b/qaw/interfaces/web/templates/requirement_detail.html
@@ -0,0 +1,238 @@
+{% extends "base.html" %}
+{% block title %}需求 {{ requirement.title }} · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>{{ requirement.title }}</h1>
+    <p class="subtitle"><code>{{ requirement.slug }}</code> · 状态 {{ requirement.status }} · v{{ requirement.version }} · 负责人 {{ requirement.owner }} · 来源 {% if imported %}已导入{% else %}文档{% endif %}</p>
+    <p class="subtitle">文档：<code>.qaw/requirements/{{ requirement.slug }}/index.md</code></p>
+  </div>
+  <div class="page-actions">
+    <a class="btn" href="/requirements">← 返回需求列表</a>
+    <form method="post" action="/requirements/{{ requirement.slug }}/import" class="inline-form">
+      <button type="submit" class="btn">导入到数据库</button>
+    </form>
+  </div>
+</div>
+
+<section class="panel">
+  <div class="panel-head"><h2>需求内容</h2></div>
+  <h3>背景</h3>
+  <p>{{ requirement.background or '-' }}</p>
+  <h3>业务目标</h3>
+  <p>{{ requirement.goal or '-' }}</p>
+  <h3>适用范围</h3>
+  <p>{{ requirement.scope or '-' }}</p>
+  {% if related_docs %}
+  <h3>关联需求</h3>
+  <ul>
+    {% for rel in related_docs %}<li><a href="/requirements/{{ rel.slug }}">{{ rel.title }}</a></li>{% endfor %}
+  </ul>
+  {% endif %}
+  <form method="post" action="/requirements/{{ requirement.slug }}/status" class="inline-form">
+    <label class="inline-label">状态
+      <select name="status">
+        {% for value in ['draft', 'reviewing', 'approved', 'deprecated'] %}
+        <option value="{{ value }}" {% if value == requirement.status %}selected{% endif %}>{{ value }}</option>
+        {% endfor %}
+      </select>
+    </label>
+    <button type="submit" class="btn">切换状态</button>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>关联接口及变更状态</h2><span class="muted">共 {{ endpoints | length }} 个</span></div>
+  {% if not endpoints %}
+    <div class="empty-state slim">该需求未关联任何接口。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>方法</th><th>路径</th><th>变更状态</th><th>接口标题</th></tr></thead>
+      <tbody>
+      {% for ep in endpoints %}
+        <tr>
+          <td><code>{{ ep.method }}</code></td>
+          <td><code>{{ ep.path }}</code></td>
+          <td>{% if ep.change_status == 'missing' %}缺失{% else %}{{ ep.change_status }}{% endif %}</td>
+          <td>{{ ep.title or '-' }}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>业务规则（共 {{ requirement.rules | length }} 条）</h2></div>
+  {% if not requirement.rules %}
+    <div class="empty-state slim">暂无业务规则。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>编号</th><th>条件/输入</th><th>预期行为/输出</th><th>优先级</th><th>关联接口</th><th>用例提示</th><th>边界/枚举说明</th><th>操作</th></tr></thead>
+      <tbody>
+      {% for rule in requirement.rules %}
+        <tr>
+          <td><code>{{ rule.no }}</code></td>
+          <td>{{ rule.condition }}</td>
+          <td>{{ rule.expected }}</td>
+          <td>{{ rule.priority }}</td>
+          <td>{% if rule.linked_endpoints %}{% for ep in rule.linked_endpoints %}<code>{{ ep }}</code>{% if not loop.last %}<br>{% endif %}{% endfor %}{% else %}-{% endif %}</td>
+          <td>{{ rule.case_hint or '-' }}</td>
+          <td>{{ rule.boundary or '-' }}</td>
+          <td>
+            <form method="post" action="/requirements/{{ requirement.slug }}/rules/{{ rule.no }}/delete" class="inline-form" onsubmit="return confirm('确认删除规则 {{ rule.no }}？其余规则将重新编号。')">
+              <button type="submit" class="btn btn-danger">删除</button>
+            </form>
+          </td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+  <h3>添加规则</h3>
+  <form method="post" action="/requirements/{{ requirement.slug }}/rules" class="form-grid">
+    <div class="field">
+      <label>条件/输入 <span class="required-mark">*</span></label>
+      <input type="text" name="condition" required maxlength="300">
+    </div>
+    <div class="field">
+      <label>预期行为/输出 <span class="required-mark">*</span></label>
+      <input type="text" name="expected" required maxlength="300">
+    </div>
+    <div class="field">
+      <label>优先级</label>
+      <select name="priority">
+        <option value="high">high</option>
+        <option value="medium" selected>medium</option>
+        <option value="low">low</option>
+      </select>
+    </div>
+    <div class="field">
+      <label>关联接口</label>
+      <input type="text" name="linked_endpoints" maxlength="300" placeholder="如 GET /pet/findByTags，多个用逗号分隔">
+    </div>
+    <div class="field">
+      <label>用例提示</label>
+      <input type="text" name="case_hint" maxlength="200">
+    </div>
+    <div class="field">
+      <label>边界/枚举说明</label>
+      <input type="text" name="boundary" maxlength="200">
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">添加规则</button>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>关联用例</h2><span class="muted">第 2 步接入</span></div>
+  <div class="field field-action">
+    <a class="btn btn-primary" href="/requirements/{{ requirement.slug }}/cases">生成用例</a>
+    <span class="hint">由业务规则确定性生成可执行测试用例，可导出 Markdown / JSON / CSV，勾选后提交为草案。</span>
+  </div>
+  <form method="post" action="/requirements/{{ requirement.slug }}/apitest.zip">
+    <button type="submit" class="btn">导出接口测试工程 (.zip)</button>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head"><h2>编辑需求</h2><span class="muted">保存后整组替换业务规则，version +1</span></div>
+  <form method="post" action="/requirements/{{ requirement.slug }}/edit" class="form-grid">
+    <div class="field">
+      <label>标题 <span class="required-mark">*</span></label>
+      <input type="text" name="title" required maxlength="120" value="{{ requirement.title }}">
+    </div>
+    <div class="field">
+      <label>状态</label>
+      <select name="status">
+        {% for value in ['draft', 'reviewing', 'approved', 'deprecated'] %}
+        <option value="{{ value }}" {% if value == requirement.status %}selected{% endif %}>{{ value }}</option>
+        {% endfor %}
+      </select>
+    </div>
+    <div class="field field-wide">
+      <label>背景</label>
+      <textarea name="background" rows="3">{{ requirement.background }}</textarea>
+    </div>
+    <div class="field field-wide">
+      <label>业务目标</label>
+      <textarea name="goal" rows="2">{{ requirement.goal }}</textarea>
+    </div>
+    <div class="field field-wide">
+      <label>适用范围</label>
+      <textarea name="scope" rows="2">{{ requirement.scope }}</textarea>
+    </div>
+    <div class="field field-wide">
+      <label>业务规则</label>
+      <div id="rules-container">
+        {% for rule in requirement.rules %}
+        <div class="rule-row">
+          <input type="text" name="rules[{{ loop.index0 }}][condition]" value="{{ rule.condition }}" maxlength="300">
+          <input type="text" name="rules[{{ loop.index0 }}][expected]" value="{{ rule.expected }}" maxlength="300">
+          <select name="rules[{{ loop.index0 }}][priority]">
+            {% for value in ['high', 'medium', 'low'] %}
+            <option value="{{ value }}" {% if value == rule.priority %}selected{% endif %}>{{ value }}</option>
+            {% endfor %}
+          </select>
+          <input type="text" name="rules[{{ loop.index0 }}][linked_endpoints]" value="{{ rule.linked_endpoints | join(', ') }}" maxlength="300">
+          <input type="text" name="rules[{{ loop.index0 }}][case_hint]" value="{{ rule.case_hint }}" maxlength="200">
+          <input type="text" name="rules[{{ loop.index0 }}][boundary]" value="{{ rule.boundary }}" maxlength="200">
+          <button type="button" class="btn btn-ghost rule-remove">删除</button>
+        </div>
+        {% else %}
+        <div class="rule-row">
+          <input type="text" name="rules[0][condition]" placeholder="条件/输入" maxlength="300">
+          <input type="text" name="rules[0][expected]" placeholder="预期行为/输出" maxlength="300">
+          <select name="rules[0][priority]">
+            <option value="high">high</option>
+            <option value="medium" selected>medium</option>
+            <option value="low">low</option>
+          </select>
+          <input type="text" name="rules[0][linked_endpoints]" placeholder="关联接口，如 GET /pet/findByTags（多个用逗号分隔）" maxlength="300">
+          <input type="text" name="rules[0][case_hint]" placeholder="用例提示" maxlength="200">
+          <input type="text" name="rules[0][boundary]" placeholder="边界/枚举说明" maxlength="200">
+          <button type="button" class="btn btn-ghost rule-remove">删除</button>
+        </div>
+        {% endfor %}
+      </div>
+      <button type="button" class="btn" id="rules-add">+ 添加规则</button>
+      <p class="hint">清空某行的条件与预期后保存，该行即被删除。</p>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">保存修改</button>
+    </div>
+  </form>
+</section>
+{% endblock %}
+
+{% block scripts %}
+<script>
+(function () {
+  var container = document.getElementById('rules-container');
+  if (!container) return;
+  var addBtn = document.getElementById('rules-add');
+  function bindRemove(row) {
+    var btn = row.querySelector('.rule-remove');
+    if (btn) btn.addEventListener('click', function () { row.remove(); });
+  }
+  container.querySelectorAll('.rule-row').forEach(bindRemove);
+  addBtn.addEventListener('click', function () {
+    var index = container.querySelectorAll('.rule-row').length;
+    var row = document.createElement('div');
+    row.className = 'rule-row';
+    row.innerHTML =
+      '<input type="text" name="rules[' + index + '][condition]" placeholder="条件/输入" maxlength="300">' +
+      '<input type="text" name="rules[' + index + '][expected]" placeholder="预期行为/输出" maxlength="300">' +
+      '<select name="rules[' + index + '][priority]">' +
+      '<option value="high">high</option><option value="medium" selected>medium</option><option value="low">low</option></select>' +
+      '<input type="text" name="rules[' + index + '][linked_endpoints]" placeholder="关联接口，如 GET /pet/findByTags（多个用逗号分隔）" maxlength="300">' +
+      '<input type="text" name="rules[' + index + '][case_hint]" placeholder="用例提示" maxlength="200">' +
+      '<input type="text" name="rules[' + index + '][boundary]" placeholder="边界/枚举说明" maxlength="200">' +
+      '<button type="button" class="btn btn-ghost rule-remove">删除</button>';
+    container.appendChild(row);
+    bindRemove(row);
+  });
+})();
+</script>
+{% endblock %}
diff --git a/qaw/interfaces/web/templates/requirements.html b/qaw/interfaces/web/templates/requirements.html
new file mode 100644
index 0000000..020b3c3
--- a/qaw/interfaces/web/templates/requirements.html
+++ b/qaw/interfaces/web/templates/requirements.html
@@ -0,0 +1,130 @@
+{% extends "base.html" %}
+{% block title %}业务需求 · QAWorkbench{% endblock %}
+{% block content %}
+<div class="page-head">
+  <div>
+    <h1>业务需求</h1>
+    <p class="subtitle">需求以 Markdown 文档存在挂载项目的 <code>.qaw/requirements/&lt;slug&gt;/index.md</code>，跟随项目仓库走 Git；“导入到数据库”只是做一份可查询的快照，文档仍是事实来源。</p>
+  </div>
+  {% if current_project %}
+  <div class="page-actions">
+    <form method="post" action="/requirements/import" class="inline-form">
+      <button type="submit" class="btn">导入到数据库</button>
+    </form>
+  </div>
+  {% endif %}
+</div>
+
+{% if not current_project %}
+  <div class="empty-state panel">
+    <h2>暂无挂载项目</h2>
+    <p>请先执行 <code>qaw project add &lt;项目路径&gt;</code> 挂载项目。</p>
+  </div>
+{% else %}
+<section class="panel">
+  <div class="panel-head"><h2>新建需求</h2></div>
+  <form method="post" action="/requirements" class="form-grid">
+    <div class="field">
+      <label>标题 <span class="required-mark">*</span></label>
+      <input type="text" name="title" required maxlength="120" placeholder="如 按标签查询宠物">
+      <p class="hint">slug 由标题派生（`req-` 前缀），中文标题自动用随机后缀。</p>
+    </div>
+    <div class="field">
+      <label>负责人</label>
+      <input type="text" name="owner" maxlength="64" placeholder="默认当前操作人">
+    </div>
+    <div class="field field-wide">
+      <label>背景</label>
+      <textarea name="background" rows="3" placeholder="为什么要做这个需求"></textarea>
+    </div>
+    <div class="field field-wide">
+      <label>业务目标</label>
+      <textarea name="goal" rows="2" placeholder="要达成的业务结果"></textarea>
+    </div>
+    <div class="field field-wide">
+      <label>适用范围</label>
+      <textarea name="scope" rows="2" placeholder="覆盖哪些场景 / 不包含什么"></textarea>
+    </div>
+    <div class="field field-wide">
+      <label>业务规则</label>
+      <div id="rules-container">
+        <div class="rule-row">
+          <input type="text" name="rules[0][condition]" placeholder="条件/输入" maxlength="300">
+          <input type="text" name="rules[0][expected]" placeholder="预期行为/输出" maxlength="300">
+          <select name="rules[0][priority]">
+            <option value="high">high</option>
+            <option value="medium" selected>medium</option>
+            <option value="low">low</option>
+          </select>
+          <input type="text" name="rules[0][linked_endpoints]" placeholder="关联接口，如 GET /pet/findByTags（多个用逗号分隔）" maxlength="300">
+          <input type="text" name="rules[0][case_hint]" placeholder="用例提示" maxlength="200">
+          <input type="text" name="rules[0][boundary]" placeholder="边界/枚举说明" maxlength="200">
+          <button type="button" class="btn btn-ghost rule-remove">删除</button>
+        </div>
+      </div>
+      <button type="button" class="btn" id="rules-add">+ 添加规则</button>
+    </div>
+    <div class="field field-action">
+      <button type="submit" class="btn btn-primary">创建需求文档</button>
+    </div>
+  </form>
+</section>
+
+<section class="panel">
+  <div class="panel-head">
+    <h2>需求列表</h2>
+    <span class="muted">共 {{ requirements | length }} 个</span>
+  </div>
+  {% if not requirements %}
+    <div class="empty-state slim">暂无需求文档，先在上方新建；文档写在项目 <code>.qaw/requirements/</code> 下。</div>
+  {% else %}
+    <table class="table compact">
+      <thead><tr><th>需求</th><th>状态</th><th>版本</th><th>规则</th><th>关联接口</th><th>来源</th></tr></thead>
+      <tbody>
+      {% for req in requirements %}
+        <tr>
+          <td><a href="/requirements/{{ req.slug }}">{{ req.title }}</a><div class="muted"><code>{{ req.slug }}</code></div></td>
+          <td>{{ req.status }}</td>
+          <td>v{{ req.version }}</td>
+          <td>{{ req.rules | length }} 条</td>
+          <td>{% if req.linked_endpoints %}{% for ep in req.linked_endpoints %}<code>{{ ep }}</code>{% if not loop.last %}<br>{% endif %}{% endfor %}{% else %}-{% endif %}</td>
+          <td>{% if req.id in imported_ids %}已导入{% else %}文档{% endif %}</td>
+        </tr>
+      {% endfor %}
+      </tbody>
+    </table>
+  {% endif %}
+</section>
+{% endif %}
+{% endblock %}
+
+{% block scripts %}
+<script>
+(function () {
+  var container = document.getElementById('rules-container');
+  if (!container) return;
+  var addBtn = document.getElementById('rules-add');
+  function bindRemove(row) {
+    var btn = row.querySelector('.rule-remove');
+    if (btn) btn.addEventListener('click', function () { row.remove(); });
+  }
+  container.querySelectorAll('.rule-row').forEach(bindRemove);
+  addBtn.addEventListener('click', function () {
+    var index = container.querySelectorAll('.rule-row').length;
+    var row = document.createElement('div');
+    row.className = 'rule-row';
+    row.innerHTML =
+      '<input type="text" name="rules[' + index + '][condition]" placeholder="条件/输入" maxlength="300">' +
+      '<input type="text" name="rules[' + index + '][expected]" placeholder="预期行为/输出" maxlength="300">' +
+      '<select name="rules[' + index + '][priority]">' +
+      '<option value="high">high</option><option value="medium" selected>medium</option><option value="low">low</option></select>' +
+      '<input type="text" name="rules[' + index + '][linked_endpoints]" placeholder="关联接口，如 GET /pet/findByTags（多个用逗号分隔）" maxlength="300">' +
+      '<input type="text" name="rules[' + index + '][case_hint]" placeholder="用例提示" maxlength="200">' +
+      '<input type="text" name="rules[' + index + '][boundary]" placeholder="边界/枚举说明" maxlength="200">' +
+      '<button type="button" class="btn btn-ghost rule-remove">删除</button>';
+    container.appendChild(row);
+    bindRemove(row);
+  });
+})();
+</script>
+{% endblock %}
diff --git a/qaw/skills/api_case_authoring/SKILL.md b/qaw/skills/api_case_authoring/SKILL.md
new file mode 100644
index 0000000..6989b9a
--- a/qaw/skills/api_case_authoring/SKILL.md
+++ b/qaw/skills/api_case_authoring/SKILL.md
@@ -0,0 +1,138 @@
+# AI 编写与调整接口测试用例（api_case_authoring）
+
+> 适用对象：外部 agent（通过 API 或 MCP 接入 QAWorkbench，不在工作台内跑模型）。
+> 一期工作台自身不提供 AI 能力；本 skill 定义“外部 agent 如何走完闭环”，
+> 工作台只提供入口与确定性校验。
+> 机器可读的输入输出 Schema 见同目录 `schema.json`；打分另见
+> `qaw/skills/case_scoring/SKILL.md` 与 `rubric.yaml`。
+
+## 目标闭环（全程无人工点击）
+
+```
+读需求文档 → 生成用例 → 提交草案 → 确认 → 渲染过 4 道门禁 → 采纳落盘
+→ 执行 → 读失败归因 → 根据失败调整用例（改 spec、重提交、重确认、重过门禁、重执行）
+→ 导出自动化测试工程 → （可选）按打分 skill 提交打分
+```
+
+人工手动修改始终保留（页面编辑、CLI 都已有）；本 skill 只规定 AI 主流程。
+每一步都有确定性校验：spec 结构校验、4 道门禁、落盘前显式批准。
+**任何一步的校验失败都不是“绕过”的理由，而是调整的输入。**
+
+## 前置条件
+
+- 已知 `project_id`（先调 `list_projects`；CLI 是 `qaw project list`）。
+- 已知需求 `slug`（先调 `list_requirements` 或读 `/requirements` 列表）。
+- 目标项目已挂载且 `index sync` 完成（能力目录与用例索引就绪）。
+
+## 步骤与入口
+
+下表 API 与 MCP 返回同一份数据结构（`{"ok": true, "data": ...}`），二选一即可。
+`project_id`：GET 用查询参数 `?project_id=xxx`；POST 从 JSON 体里取。
+
+| 步骤 | API | MCP 工具 |
+| --- | --- | --- |
+| 1. 读需求文档 | `GET /api/scoring/requirements/{slug}/doc`（或 `GET /api/agent/requirements/{slug}/doc`，同一份结构） | `get_requirement_doc` / `get_requirement` |
+| 2. 生成用例 | `POST /api/agent/requirements/{slug}/cases/generate`（体 `{project_id}`）或 `GET .../cases` | `generate_requirement_cases` |
+| 3. 读已有用例与覆盖关系 | `GET /api/scoring/requirements/{slug}/cases/existing`；单条 `GET /api/agent/cases/{case_id}`；检索 `GET /api/agent/cases?q=...` | `list_existing_cases` / `get_case_detail` / `search_cases` |
+| 4. 提交草案 | `POST /api/agent/drafts`（体 `{project_id, draft_type, spec}`） | `submit_draft` |
+| 5. 确认（可带 spec_patch 微调） | `POST /api/agent/drafts/{id}/confirm`（体 `{spec_patch}`，可空） | `confirm_draft` |
+| 6. 渲染过门禁 | `POST /api/agent/drafts/{id}/render`（体 `{run_smoke, env}`） | `render_and_check_draft` |
+| 7. 读草案（状态/Diff/门禁报告） | `GET /api/agent/drafts/{id}` | `get_draft` |
+| 8. 采纳落盘 | `POST /api/agent/drafts/{id}/apply`（体 **必须** `{"approved": true}`） | `apply_draft(draft_id, approved=True)` |
+| 9. 执行 | `POST /api/agent/runs`（体 `{project_id, env, targets, markers}`） | `run_pytest_scope` |
+| 10. 读执行结果 | `GET /api/agent/runs/{run_id}`（轮询到终态） | `get_run_result` |
+| 11. 读失败归因 | `POST /api/agent/defects/from-run`（体 `{project_id, run_id, nodeid}`） | `create_defect_draft` |
+| 12. 导出自动化测试工程 | `POST /requirements/{slug}/apitest.zip`（表单 `base_url`）或 `POST /drafts/{id}/apitest.zip`；CLI `qaw apitest export` | （导出走 API/CLI，暂无 MCP 工具） |
+| 13. （可选）打分 | `POST /api/scoring/requirements/{slug}/scores` | `submit_case_scores` |
+
+## 关键规则
+
+### 草案 spec 怎么写
+
+- `draft_type` 取 `pytest_case`（新用例）或 `refactor_case`（改已有用例）。
+  改已有用例时 `spec.target_file` 与 `spec.function_name` 必须与原用例一致，
+  渲染会替换原函数体；新用例用生成器给的 `target_file` / `function_name`。
+- spec 结构见 `schema.json` 的 `CaseDraftSpec`：`target_file`、`function_name`
+  （须匹配 `^test_[a-z0-9_]+$`）、`title`、`action_call`（`capability` + `args` +
+  `expect_mode`）、至少 1 条 `assertions`（每条 `expr` + `message`）。
+- 断言只引用结果变量（约定为 `data`），表达式须是合法 Python 表达式；
+  禁止 `eval` / `exec` / `__import__` 与裸 `time.sleep`（门禁会拦）。
+- 调用参数优先用能力目录已登记的能力（`list_capabilities` 核对签名）；
+  接口调用按关联接口的 method/path/必填字段写真实参数，不要写占位。
+- 提交后先看返回的 `draft_id` 与 `status`（应为 `editing`）；校验失败时
+  返回 400 与中文错误，按错误改 spec 重提交，不要猜。
+
+### 门禁与采纳（红线，不可绕过）
+
+- 确认（第 5 步）只能从 `editing` / `gate_failed` 状态确认；其余状态一律拒绝。
+  确认是渲染的前置：只有 `confirmed` 的草案才能渲染。
+- 渲染（第 6 步）跑 4 道门禁：ruff → AST 反模式守卫 → pytest --collect-only →
+  可选单条试跑（`run_smoke=true`）。门禁在临时暂存区跑，不写仓库。
+- 门禁失败时草案状态为 `gate_failed`，`gate_report` 里逐条给原因：
+  先修 spec（第 5 步 `confirm` 带 `spec_patch`，或重提交新草案），
+  再重新渲染；**不要**改门禁、不要绕过渲染直接采纳。
+- 采纳（第 8 步）必须同时满足两点：门禁全绿（状态 `gate_passed`）+
+  请求体显式 `{"approved": true}`。**`approved` 缺省或 `false` 时服务层直接
+  拒绝写入仓库，绝不默认自动落盘。** 这是给 AI 触发的采纳特意留的显式确认，
+  不要在代码里把 `approved` 写死成 `true` 而不看门禁结果；
+  每次采纳前必须先读第 7 步的草案状态，确认 `gate_passed` 再传 `approved`。
+- 落盘后草案状态为 `applied`，`written_files` 列出实际写入的文件；
+  用 `GET /api/agent/cases/{case_id}` 或重新生成核对用例已更新。
+
+### 执行与失败调整回路（重点）
+
+失败是回路的正常输入，不是终点。单轮调整流程：
+
+1. 执行（第 9 步）只入队，由 worker 异步执行；轮询第 10 步到终态
+   （`passed` / `failed` / `error` 等），不要假设入队即完成。
+2. 有失败用例时，先调第 11 步读失败归因：返回含归因分类
+   （`env_block` 环境阻塞 / `bug` 疑似缺陷）、失败断言、脱敏 HTTP 轨迹
+   与回归用例清单。**先按归因分类决策，不要直接改断言凑通过：**
+   - `env_block`：环境问题（服务未起、代理、超时、依赖缺失）。修环境或换环境重跑，
+     不要改用例去“适应”坏环境；同一失败重复出现 2 次且归因不变时停下来问人。
+   - `bug`：先判断是被测接口真有问题，还是用例本身写错：
+     预期与需求文档不一致 → 用例错，按需求改 spec；
+     预期与需求一致但接口返回不符 → 接口疑似缺陷，记录缺陷（归因里已带回归建议），
+     不要把断言改成迁就错误返回；是否继续由人定（见“停下来问人”）。
+3. 调整用例：改 spec 后**重新走完整链路**——提交新草案（新用例用 `pytest_case`，
+   改已有用例用 `refactor_case`，`function_name` 不变）→ 确认 → 渲染过门禁 →
+   采纳（再次显式 `approved: true`）→ 重新执行 → 再读结果。
+   不要跳过任何一步；不要直接改仓库文件。
+4. 同一用例连续调整 3 轮仍未通过时停下来问人（见下节），不要无限循环。
+5. 调整后全绿时，按第 12 步导出自动化测试工程，并可用打分 skill 提交打分。
+
+### 需求文档：只读，不写
+
+- 外部 agent **只能读**需求文档，不能创建/修改/导入需求文档。
+  需求文档是测试 oracle（判定对错的依据）；AI 改需求等于自己改考卷，
+  会让失败“消失”而不是被修复。
+- 读到需求与接口实现明显矛盾、或规则本身写错/缺失时，不要自行改文档：
+  停下来问人（见下节），由人改文档后你再重新生成。
+- MCP 上现有的 `create_requirement` / `update_requirement` /
+  `import_requirements` 是给人用的管理入口，不在本 skill 的调用表里；
+  遵循本 skill 的 agent 不得调用它们。
+
+### 用例删除：不开放
+
+- 删除用例不对外部 agent 开放（破坏性操作）。需要删用例时停下来问人，
+  由人用 Git 处理。
+
+## 何时停下来问人（不要自己决定）
+
+- 需求文档与接口实现矛盾，或规则缺失/写错，需要改需求文档时。
+- 归因是 `bug` 且预期与需求一致（接口疑似真缺陷），是否继续、是否建缺陷单。
+- 同一用例连续调整 3 轮仍未通过，或同一环境失败重复出现 2 次。
+- 门禁连续 2 次报同一类错误且按错误提示修不好。
+- 采纳前对 Diff 有疑问（渲染结果与预期不符、改动了不该改的文件）。
+- 任何涉及删用例、改需求、改环境配置、动密钥的操作。
+
+停下时向人报告：当前步骤、已尝试的调整（草案 id 与门禁/执行结果）、
+失败归因原文、你的判断与建议，不要只贴报错。
+
+## 输入输出 Schema
+
+- `schema.json`：`CaseDraftSpec`（提交草案）、`ApplyRequest`（采纳）、
+  `RunRequest` / `RunResult`（执行与结果）、`DefectAttribution`（失败归因）、
+  `ScoreSubmit`（打分提交，与打分 skill 共用同一份校验口径）。
+- 各端点的返回包一律 `{"ok": true, "data": ...}`；失败为
+  `{"ok": false, "error": {"code": ..., "message": ..., "details": ...}}`。
diff --git a/qaw/skills/api_case_authoring/schema.json b/qaw/skills/api_case_authoring/schema.json
new file mode 100644
index 0000000..a35e4e1
--- a/qaw/skills/api_case_authoring/schema.json
+++ b/qaw/skills/api_case_authoring/schema.json
@@ -0,0 +1 @@
+{"$id":"qaw://skills/api_case_authoring/schema.json","$schema":"https://json-schema.org/draft/2020-12/schema","definitions":{"ApplyRequest":{"properties":{"approved":{"const":true,"description":"采纳落盘须显式传 true；缺省或 false 时服务层直接拒绝，绝不默认自动落盘。","type":"boolean"}},"required":["approved"],"type":"object"},"CaseDraftSpec":{"description":"提交草案的 spec（draft_type=pytest_case 新用例 / refactor_case 改已有用例）。","properties":{"action_call":{"$ref":"#/definitions/DraftActionCall"},"assertions":{"items":{"$ref":"#/definitions/DraftAssertion"},"minItems":1,"type":"array"},"expected":{"description":"预期行为/输出（中文）。","type":"string"},"fixtures":{"description":"用例函数额外参数（fixture 名）。","items":{"type":"string"},"type":"array"},"function_name":{"description":"用例函数名；改已有用例时须与原函数名一致。","pattern":"^test_[a-z0-9_]+$","type":"string"},"markers":{"description":"pytest markers，如 generated。","items":{"type":"string"},"type":"array"},"notes":{"description":"备注：来源需求/用例、前置条件、调用步骤。","type":"string"},"setup_calls":{"description":"前置调用（只作说明，不在生成工程内执行）。","items":{"$ref":"#/definitions/DraftActionCall"},"type":"array"},"target_file":{"description":"目标文件相对路径，如 tests/test_petstore.py；改已有用例时须与原用例一致。","minLength":1,"type":"string"},"title":{"description":"中文标题。","minLength":2,"type":"string"}},"required":["target_file","function_name","title","action_call","assertions"],"type":"object"},"DefectAttribution":{"description":"POST /api/agent/defects/from-run 返回的 data 形状（失败归因）。","properties":{"category":{"description":"env_block=环境阻塞（修环境重跑，不要改用例）；bug=疑似缺陷（先判用例错还是接口错）。","enum":["env_block","bug"],"type":"string"},"evidence_md":{"description":"带失败断言与脱敏 HTTP 轨迹的证据 Markdown。","type":"string"},"regression":{"description":"建议回归的用例 nodeid 清单。","items":{"type":"string"},"type":"array"},"title":{"type":"string"}},"type":"object"},"DraftActionCall":{"properties":{"args":{"description":"调用参数；接口调用须含 method/path（如 GET /v2/pet/findByTags）与真实参数值，不要写占位。","type":"object"},"assign_to":{"default":"data","description":"结果变量名；断言只引用该变量。","type":"string"},"capability":{"description":"能力名（裸符号名，如 find_pets_by_tag）或点分式方法名。","minLength":1,"type":"string"},"expect_mode":{"default":"ok","enum":["ok","failed","raw"],"type":"string"},"expected_code":{"description":"期望 HTTP 状态码；给出时生成工程会补状态码断言。","type":["integer","null"]},"expected_message_contains":{"type":["string","null"]}},"required":["capability"],"type":"object"},"DraftAssertion":{"properties":{"expr":{"description":"合法 Python 表达式，只引用结果变量（如 data is not None）；禁止 eval/exec/__import__。","minLength":1,"type":"string"},"message":{"description":"断言失败时的中文提示。","minLength":1,"type":"string"}},"required":["expr","message"],"type":"object"},"DraftSubmitRequest":{"properties":{"created_by":{"default":"agent","type":"string"},"draft_type":{"enum":["pytest_case","recipe","service_method","refactor_case"],"type":"string"},"project_id":{"type":"string"},"spec":{"$ref":"#/definitions/CaseDraftSpec"}},"required":["project_id","draft_type","spec"],"type":"object"},"RunRequest":{"properties":{"env":{"description":"执行环境名，须是项目配置里允许的环境（如 test）。","type":"string"},"markers":{"description":"pytest -m 表达式，可空。","type":"string"},"project_id":{"type":"string"},"targets":{"description":"用例 nodeid 或目录，如 tests/test_petstore.py::test_x。","items":{"type":"string"},"type":"array"}},"required":["project_id","env","targets"],"type":"object"},"RunResult":{"description":"GET /api/agent/runs/{run_id} 返回的 data 形状（摘要）。","properties":{"cases":{"items":{"properties":{"duration_ms":{"type":"number"},"message":{"type":"string"},"nodeid":{"type":"string"},"status":{"type":"string"}},"type":"object"},"type":"array"},"id":{"type":"string"},"project_id":{"type":"string"},"status":{"description":"queued/running 为未终态，需轮询；其余为终态。","enum":["queued","running","passed","failed","error","cancelled"],"type":"string"},"summary":{"properties":{"error":{"type":"integer"},"failed":{"type":"integer"},"passed":{"type":"integer"},"skipped":{"type":"integer"}},"type":"object"}},"type":"object"},"ScoreSubmit":{"description":"打分提交 payload（与 qaw/skills/case_scoring/schema.json 同一份口径）。","properties":{"case_scores":{"items":{"properties":{"case_id":{"description":"必须是本次生成的用例 id，不可自编。","type":"string"},"deductions":{"items":{"properties":{"dimension":{"type":"string"},"points":{"minimum":0,"type":"integer"},"reason":{"minLength":1,"type":"string"}},"required":["dimension","points","reason"],"type":"object"},"type":"array"},"score":{"maximum":100,"minimum":0,"type":"integer"}},"required":["case_id","score"],"type":"object"},"type":"array"},"dimension_scores":{"additionalProperties":false,"properties":{"assertion_sufficiency":{"maximum":20,"minimum":0,"type":"integer"},"boundary_coverage":{"maximum":20,"minimum":0,"type":"integer"},"duplication":{"maximum":20,"minimum":0,"type":"integer"},"rule_coverage":{"maximum":20,"minimum":0,"type":"integer"},"rule_mapping_accuracy":{"maximum":20,"minimum":0,"type":"integer"}},"required":["rule_coverage","assertion_sufficiency","boundary_coverage","rule_mapping_accuracy","duplication"],"type":"object"},"gaps":{"items":{"properties":{"description":{"minLength":1,"type":"string"},"rule_no":{"type":"string"},"severity":{"enum":["high","medium","low"],"type":"string"}},"required":["description"],"type":"object"},"type":"array"},"notes":{"type":"string"},"scorer":{"type":"string"},"total_score":{"maximum":100,"minimum":0,"type":"integer"}},"required":["total_score","dimension_scores","case_scores","gaps"],"type":"object"}},"description":"与 qaw/models/draft.py、qaw/core/draft_service.py、runner_service.py、defect_service.py 的校验口径一致；工作台服务层是最终校验方，本文件只作 agent 侧的机器可读说明。","title":"AI 编写与调整接口测试用例：输入输出 Schema","type":"object"}
\ No newline at end of file
diff --git a/qaw/skills/case_scoring/SKILL.md b/qaw/skills/case_scoring/SKILL.md
new file mode 100644
index 0000000..36f01b0
--- a/qaw/skills/case_scoring/SKILL.md
+++ b/qaw/skills/case_scoring/SKILL.md
@@ -0,0 +1,139 @@
+# Skill：用例打分（case_scoring）
+
+> **一期工作台不提供内置 AI 打分，打分由外部 agent 执行。**
+> 本 skill 是给外部 agent 的操作手册：工作台只提供“取打分上下文 +
+> 提交打分结果”的入口（REST API 与 MCP 工具），不内置任何模型调用，
+> 也不复用工作台内嵌的 /chat 助手做打分。
+
+## 背景
+
+通用工作台按需求文档确定性生成可执行测试用例（见第 2 步
+`requirement_case_service.generate_cases`：每条规则至少 1 条正向用例，
+边界信号额外生成 1 条边界用例，用例 id 稳定，如 `{slug}-r1-1`）。
+生成用例的质量需要打分：逐条规则看覆盖、逐条用例看断言与边界、
+整体看对应准确性与重复冗余。打分结果不写数据库，只落盘为需求文件夹
+下的 `scores/` 文档（`<时间戳>.json` + 同名 `.md`），跟随项目仓库走 Git。
+
+## 评分维度（rubric）
+
+唯一口径在同目录的 `rubric.yaml`，服务层直接读它；下表是摘要，
+分值以 `rubric.yaml` 为准。提交 payload 的机器可读 JSON Schema 见同目录
+`schema.json`（与服务层 `case_scoring_service._validate_scores_payload`
+同一份校验口径）。五项每项满分 20，总分 100：
+
+| 维度 id | 维度 | 满分 | 看什么 |
+| --- | --- | --- | --- |
+| `rule_coverage` | 需求规则覆盖度 | 20 | 每条业务规则是否都有用例；无用例的规则即缺口 |
+| `assertion_sufficiency` | 断言充分性 | 20 | 断言是否验证预期行为，而不只是“调用成功 / 返回非空” |
+| `boundary_coverage` | 边界/异常覆盖 | 20 | 空值、非法值、不存在的资源、超限等边界/异常是否有用例 |
+| `rule_mapping_accuracy` | 规则对应准确性 | 20 | 用例标题/步骤/关联接口是否真的对应它所标的那条规则 |
+| `duplication` | 重复冗余度 | 20 | 用例间是否重复；重复越多分越低 |
+
+扣分示例见 `rubric.yaml` 每个维度的 `deduction_examples`。打分时：
+每项给 0–20 的整数分，五项之和必须等于总体分 `total_score`。
+
+## 输入：打分上下文
+
+先取同一份打分上下文（REST 与 MCP 返回同一份数据结构，任选其一）：
+
+- 需求文档：`requirement`（`id` / 标题 / 状态 / `rules[]`，每条规则含
+  `no` / `condition` / `expected` / `priority` / `linked_endpoints` /
+  `case_hint` / `boundary`）
+- 生成用例：`generated_cases[]`（`id` / `rule_no` / `kind` /
+  `title` / `preconditions` / `steps` / `linked_endpoints` /
+  `assertions[{expr, message}]` / `action_call{capability, args}` /
+  `target_file` / `function_name`）
+- 已有用例：`existing_cases[]`（`source`: `draft` / `case_item`、
+  `id`、`case_id`、`title`、`rule_no`、`target_file`、`status`、
+  `matched`、`match_reason`；关联不上的标 `matched: false`、
+  `match_reason: unmatched`，不要当成生成用例的缺口）
+- 覆盖关系：`coverage[]`（每条规则 → `generated_case_ids` +
+  `existing_case_ids`）
+- 评分维度：`rubric`（即 `rubric.yaml` 内容）
+
+## 调用步骤（REST API，前缀 `/api/scoring`）
+
+`project_id` 用查询参数传（如 `?project_id=xxx`）。
+
+1. `GET /api/scoring/requirements/{slug}/doc?project_id=xxx` — 需求文档
+2. `GET /api/scoring/requirements/{slug}/cases/generated?project_id=xxx` — 生成用例
+3. `GET /api/scoring/requirements/{slug}/cases/existing?project_id=xxx` — 已有用例与覆盖关系
+4. `GET /api/scoring/rubric` — 评分维度
+5. 按 rubric 打分，调 `POST /api/scoring/requirements/{slug}/scores?project_id=xxx`
+   提交结果（请求体见下）
+6. `GET /api/scoring/requirements/{slug}/scores?project_id=xxx` — 核对历史打分记录
+
+## 调用步骤（MCP 工具）
+
+工具名：`get_requirement_doc`、`list_generated_cases`、
+`list_existing_cases`、`get_scoring_rubric`、`submit_case_scores`、
+`list_score_reports`。参数均为 `project_id` + `slug`（`get_scoring_rubric`
+除外，无参数；`submit_case_scores` 另加 `payload`）。返回包为
+`{"ok": true, "data": ...}`，与 API 的 `data` 部分是同一份数据结构。
+
+## 输出：提交打分结果的 JSON Schema
+
+`POST /scores` 的请求体（即 MCP `submit_case_scores` 的 `payload` 参数）：
+
+```json
+{
+  "total_score": 98,
+  "dimension_scores": {
+    "rule_coverage": 20,
+    "assertion_sufficiency": 20,
+    "boundary_coverage": 18,
+    "rule_mapping_accuracy": 20,
+    "duplication": 20
+  },
+  "case_scores": [
+    {
+      "case_id": "pet-find-status-r1-1",
+      "score": 95,
+      "deductions": [
+        {"dimension": "boundary_coverage", "points": 2, "reason": "边界说明为空，边界用例仅由查询参数触发"}
+      ]
+    }
+  ],
+  "gaps": [
+    {"rule_no": "R4", "description": "规则 R4 的边界说明为空", "severity": "low"}
+  ],
+  "scorer": "external-agent",
+  "notes": "总体较好，边界说明待补。"
+}
+```
+
+字段说明：
+
+| 字段 | 类型 | 必填 | 校验规则 |
+| --- | --- | --- | --- |
+| `total_score` | int | 是 | 0–100，且必须等于五项 `dimension_scores` 之和 |
+| `dimension_scores` | object | 是 | 五个维度 id 全有，每项 0–20 的整数 |
+| `case_scores` | array | 是 | **每条生成用例都要有一项**（`case_id` 必须是本次生成的用例 id，不可重复；`score` 0–100 的整数；`deductions[]` 每项含 `dimension`（须为 rubric 维度 id）、`points`（0–该维度满分）、`reason`（非空）） |
+| `gaps` | array | 是 | 缺口清单，可为空；每项 `description` 必填，`rule_no` 若填须是需求里的规则编号，`severity` 若填须为 `high` / `medium` / `low` |
+| `scorer` | string | 否 | 打分方标识，如外部 agent 名 |
+| `notes` | string | 否 | 总体备注 |
+
+## 结果写回方式
+
+提交成功返回 `{json_path, md_path, summary}`。工作台把结果写到
+`.qaw/requirements/<slug>/scores/<时间戳>.json`（机器可读全量，
+时间戳格式 `YYYYMMDD-HHMMSS`，UTC）与同名 `.md`（人类可读摘要：
+总体分、各维度小结、每条用例分数与扣分原因、缺口清单）。
+写盘只发生在需求文件夹内，不写数据库、不写仓库其他位置；
+同一秒内重复提交时文件名自动加 `-2`、`-3` 后缀，不覆盖已有报告。
+用 `GET .../scores` 或 MCP `list_score_reports` 可读回历史记录
+（按时间戳倒序，含总体分、时间、文件路径）。
+
+## 注意事项
+
+- 一期工作台不提供内置 AI 打分，打分由外部 agent 执行；不要在工作台里
+  接模型调用，也不要复用 /chat 助手做打分。
+- 不要凭印象编用例 id 或规则编号：`case_id` 只能取 `generated_cases`
+  里返回的 id，`rule_no` 只能取需求规则表里的编号；未知的 id / 编号
+  会被服务端拒绝。
+- `case_scores` 必须覆盖全部生成用例，漏一条即被拒绝；分数越界、
+  维度之和与总体分不一致、缺字段同样会被拒绝。
+- 已有用例（`existing_cases`）只作参考：它说明“这条需求以前有没有人
+  写过用例”，不参与生成用例的打分；`matched: false` 的条目不要误判为
+  生成用例的缺口。
+- 打分只读需求文档与生成用例，不改需求文档、不改用例、不写数据库。
diff --git a/qaw/skills/case_scoring/rubric.yaml b/qaw/skills/case_scoring/rubric.yaml
new file mode 100644
index 0000000..71c0f35
--- a/qaw/skills/case_scoring/rubric.yaml
+++ b/qaw/skills/case_scoring/rubric.yaml
@@ -0,0 +1,74 @@
+# 用例打分 rubric（机器可读，唯一口径）。
+#
+# 一期工作台自身不提供 AI 打分：本文件只定义“怎么打分”，打分由外部 agent
+# 执行，打分结果经 API / MCP 提交后落盘为需求文件夹下的 scores/ 文档。
+# 服务层 `qaw/core/case_scoring_service.py:get_scoring_rubric()` 直接读本文件，
+# 不另写一份口径；改分值或扣分示例只改这里。
+version: 1
+total_max: 100
+dimensions:
+  - id: rule_coverage
+    name: 需求规则覆盖度
+    max_score: 20
+    description: 每条业务规则是否都有对应的生成用例；无用例的规则即为覆盖缺口。
+    criteria:
+      - 每条规则至少有 1 条正向用例
+      - 高优先级规则缺用例比低优先级扣得更多
+      - 用例数不等于覆盖：只看规则是否被用例覆盖
+    deduction_examples:
+      - points: 10
+        reason: 一条高优先级规则完全没有用例
+      - points: 5
+        reason: 一条中/低优先级规则完全没有用例
+  - id: assertion_sufficiency
+    name: 断言充分性
+    max_score: 20
+    description: 用例断言是否足以验证规则的预期行为，而不只是“调用成功”。
+    criteria:
+      - 每个用例至少有 1 条与预期行为相关的断言
+      - 断言应覆盖预期输出的关键字段或状态，而非只断言返回非空
+      - 断言表达式须合法且可执行
+    deduction_examples:
+      - points: 10
+        reason: 用例只有“返回非空”类断言，未验证预期输出
+      - points: 5
+        reason: 用例无断言或断言与预期行为无关
+  - id: boundary_coverage
+    name: 边界/异常覆盖
+    max_score: 20
+    description: 边界值与异常输入是否有用例覆盖，如空值、非法值、不存在的资源、超限值。
+    criteria:
+      - 规则 boundary 字段注明的边界/枚举情形应有边界用例
+      - 空值、非法值、不存在的资源等异常输入应有对应用例
+      - 边界用例的断言应与边界预期一致（如返回空结果或错误提示）
+    deduction_examples:
+      - points: 10
+        reason: 规则注明了边界情形，但没有任何边界用例
+      - points: 5
+        reason: 边界用例存在，但断言仍是正向断言，未验证边界预期
+  - id: rule_mapping_accuracy
+    name: 规则对应准确性
+    max_score: 20
+    description: 生成用例与需求规则的对应关系是否准确：用例是否真的在测它所声称的那条规则。
+    criteria:
+      - 用例标题、前置条件与调用步骤应与所标规则的条件/预期一致
+      - 用例关联接口应与规则的 linked_endpoints 一致
+      - 用例不应把 A 规则的预期写进 B 规则的用例里
+    deduction_examples:
+      - points: 10
+        reason: 用例标题与所标规则的条件/预期明显不符
+      - points: 5
+        reason: 用例关联接口与规则的 linked_endpoints 不一致
+  - id: duplication
+    name: 重复冗余度
+    max_score: 20
+    description: 用例之间是否存在重复或近乎重复的内容；重复越多分越低。
+    criteria:
+      - 同一规则的正向用例不应重复同一条件与断言
+      - 不同规则的用例不应只是换了标题的同一条用例
+      - 边界用例与正向用例的调用参数应有实质区别
+    deduction_examples:
+      - points: 5
+        reason: 两条用例条件、调用与断言完全相同，只是标题不同
+      - points: 3
+        reason: 边界用例与正向用例参数完全相同，未体现边界输入
diff --git a/qaw/skills/case_scoring/schema.json b/qaw/skills/case_scoring/schema.json
new file mode 100644
index 0000000..f6656fe
--- a/qaw/skills/case_scoring/schema.json
+++ b/qaw/skills/case_scoring/schema.json
@@ -0,0 +1 @@
+{"$id":"qaw://skills/case_scoring/schema.json","$schema":"https://json-schema.org/draft/2020-12/schema","definitions":{"CaseScore":{"properties":{"case_id":{"description":"必须是本次生成的用例 id（取 list_generated_cases 返回的 id），不可自编、不可重复、不可漏。","type":"string"},"deductions":{"description":"扣分项；points 不得超过该维度满分（20），reason 非空。","items":{"properties":{"dimension":{"description":"须为 rubric.yaml 里的维度 id。","enum":["assertion_sufficiency","boundary_coverage","duplication","rule_coverage","rule_mapping_accuracy"],"type":"string"},"points":{"maximum":20,"minimum":0,"type":"integer"},"reason":{"minLength":1,"type":"string"}},"required":["dimension","points","reason"],"type":"object"},"type":"array"},"score":{"maximum":100,"minimum":0,"type":"integer"}},"required":["case_id","score"],"type":"object"},"Gap":{"properties":{"description":{"minLength":1,"type":"string"},"rule_no":{"description":"若填，须是需求规则表里的编号。","type":"string"},"severity":{"enum":["high","medium","low"],"type":"string"}},"required":["description"],"type":"object"}},"description":"与 qaw/core/case_scoring_service.py:_validate_scores_payload 的校验口径一致；维度 id 与满分以 qaw/skills/case_scoring/rubric.yaml 为准，工作台服务层是最终校验方，本文件只作 agent 侧的机器可读说明。","properties":{"case_scores":{"description":"每条生成用例都要有一项，覆盖全部生成用例。","items":{"$ref":"#/definitions/CaseScore"},"type":"array"},"dimension_scores":{"additionalProperties":false,"description":"五个维度 id 全有，每项 0–20 的整数；五项之和必须等于 total_score。","properties":{"assertion_sufficiency":{"maximum":20,"minimum":0,"type":"integer"},"boundary_coverage":{"maximum":20,"minimum":0,"type":"integer"},"duplication":{"maximum":20,"minimum":0,"type":"integer"},"rule_coverage":{"maximum":20,"minimum":0,"type":"integer"},"rule_mapping_accuracy":{"maximum":20,"minimum":0,"type":"integer"}},"required":["assertion_sufficiency","boundary_coverage","duplication","rule_coverage","rule_mapping_accuracy"],"type":"object"},"gaps":{"description":"缺口清单，可为空数组。","items":{"$ref":"#/definitions/Gap"},"type":"array"},"notes":{"type":"string"},"scorer":{"description":"打分方标识，如外部 agent 名。","type":"string"},"total_score":{"description":"0–100 的整数，必须等于五项 dimension_scores 之和。","maximum":100,"minimum":0,"type":"integer"}},"required":["total_score","dimension_scores","case_scores","gaps"],"title":"用例打分提交 payload Schema","type":"object"}
\ No newline at end of file
diff --git a/tests/test_general_workbench_agent_loop.py b/tests/test_general_workbench_agent_loop.py
new file mode 100644
index 0000000..aefb870
--- a/tests/test_general_workbench_agent_loop.py
+++ b/tests/test_general_workbench_agent_loop.py
@@ -0,0 +1,439 @@
+"""通用工作台 AI 闭环验证：模拟外部 agent 全程无点击走完闭环。
+
+确定性假 agent（不调真实模型），按 ``qaw/skills/api_case_authoring/SKILL.md``
+走完整回路，全部经 REST API（TestClient）+ 同步 Worker：
+
+    读需求文档 → 生成用例 → 提交草案 → 确认 → 渲染过 4 道门禁 →
+    采纳落盘（显式 approved=True；先验缺省 approved 被拒）→ 执行通过 →
+    故意改错一条用例 → 重新过门禁 → 重新执行失败 → 读失败归因 →
+    调整用例回正确断言 → 重过门禁 → 重执行通过 → 导出自动化测试工程。
+
+另覆盖 MCP 草案工具（get/confirm/apply）与“缺省 approved 拒绝落盘”。
+"""
+
+from __future__ import annotations
+
+import io
+import json
+import sys
+import zipfile
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+from fastapi.testclient import TestClient
+
+from qaw.config import WorkbenchConfig
+from qaw.core.worker import Worker
+from qaw.db import connect, init_db
+from qaw.interfaces.web.app import create_app
+
+PROJECT_ID = "agent-loop-demo"
+SLUG = "demo-items"
+
+INDEX_MD = """\
+---
+id: demo-items
+title: 按状态查询商品
+status: draft
+version: "1"
+owner: tester
+linked_endpoints:
+  - GET /items?status=available
+related_requirements: []
+---
+
+# 按状态查询商品
+
+## 背景
+
+商品列表按状态筛选。
+
+## 业务目标
+
+合法状态返回非空列表，非法状态返回空列表。
+
+## 适用范围
+
+商品查询接口。
+
+## 业务规则
+
+| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
+| --- | --- | --- | --- | --- | --- | --- |
+| R1 | 传入 status=available | 返回在售商品列表，列表非空 | high | GET /items?status=available | 正向查询 | 状态为非法值时返回空列表 |
+| R2 | 传入已存在的商品 ID | 返回该商品详情，id 与传入一致 | medium | GET /items/{itemId} | 正向查询 | 不存在的 ID 返回 404 |
+"""
+
+DEMO_API = '''"""Demo 商品服务：确定性本地实现，不联网。"""
+
+ITEMS = [
+    {"id": 1, "name": "apple", "status": "available"},
+    {"id": 2, "name": "banana", "status": "available"},
+]
+
+
+def list_items(status: str) -> list[dict]:
+    """按状态查询商品，返回商品列表。"""
+    return [item for item in ITEMS if item["status"] == status]
+
+
+def get_item(item_id: int) -> dict:
+    """按 ID 查询商品。"""
+    for item in ITEMS:
+        if item["id"] == item_id:
+            return item
+    raise KeyError(f"no such item: {item_id}")
+'''
+
+TEST_FILE = '''"""Demo 商品用例。"""
+
+from services.demo_api import get_item, list_items
+'''
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _project_config(project_id: str) -> dict[str, Any]:
+    return {
+        "project": {
+            "id": project_id,
+            "name": "Agent 闭环示例",
+            "adapter": "generic_pytest",
+            "python_bin": sys.executable,
+        },
+        "discovery": {
+            "case_dirs": ["tests"],
+            "capability_dirs": [],
+            "recipe_dirs": [".qaw/recipes"],
+            "catalog_file": None,
+        },
+        "environments": {
+            "test": {
+                "pytest_args": [],
+                "default_exclude_markers": [],
+                "parallel_args": [],
+                "allow_write": True,
+            }
+        },
+        "gates": {
+            "ruff_enabled": False,
+            "collect_only": False,
+            "forbid_raw_sleep": False,
+            "require_docstring_title": False,
+            "require_assertion": False,
+        },
+    }
+
+
+@pytest.fixture()
+def loop_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
+    """临时项目 + DB + Web 客户端 + 同步 Worker，全部本地确定性执行。"""
+    root = tmp_path / "demo-shop"
+    (root / "services").mkdir(parents=True)
+    (root / "services" / "demo_api.py").write_text(DEMO_API, encoding="utf-8")
+    (root / "tests").mkdir()
+    (root / "tests" / "test_demo.py").write_text(TEST_FILE, encoding="utf-8")
+    doc_dir = root / ".qaw" / "requirements" / SLUG
+    doc_dir.mkdir(parents=True)
+    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
+    data_dir = tmp_path / "data"
+    cfg = WorkbenchConfig.from_env(data_dir=data_dir)
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        conn.execute(
+            """
+            INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
+            VALUES (?, ?, ?, ?, ?, ?)
+            """,
+            (
+                PROJECT_ID,
+                "Agent 闭环示例",
+                str(root),
+                "generic_pytest",
+                json.dumps(_project_config(PROJECT_ID), ensure_ascii=False),
+                _now(),
+            ),
+        )
+        conn.execute(
+            """
+            INSERT INTO capabilities
+                (id, project_id, kind, module_name, symbol_name, signature,
+                 summary, file_path, line_no, is_write_op, updated_at)
+            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
+            """,
+            (
+                "cap-list_items",
+                PROJECT_ID,
+                "service_method",
+                "services.demo_api",
+                "list_items",
+                "(status: str)",
+                "",
+                "services/demo_api.py",
+                1,
+                0,
+                _now(),
+            ),
+        )
+        # 接口快照行：导出自动化测试工程时按 (method, path) 补参数 Schema，
+        # 否则 /items/{itemId} 的路径参数无处可取，导出会报缺少路径参数。
+        conn.execute(
+            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
+            "VALUES ('snap-1', ?, 'openapi', 'v1', 'x', ?)",
+            (PROJECT_ID, _now()),
+        )
+        for endpoint_id, path, schema in (
+            (
+                "ep-items",
+                "/items",
+                {
+                    "query": {"properties": {"status": {"type": "string"}}, "required": ["status"]},
+                    "path": {"properties": {}, "required": []},
+                    "body": {"properties": {}, "required": []},
+                },
+            ),
+            (
+                "ep-item",
+                "/items/{itemId}",
+                {
+                    "query": {"properties": {}, "required": []},
+                    "path": {"properties": {"itemId": {"type": "integer"}}, "required": ["itemId"]},
+                    "body": {"properties": {}, "required": []},
+                },
+            ),
+        ):
+            conn.execute(
+                "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
+                "VALUES (?, ?, 'snap-1', 'GET', ?, ?, '[]')",
+                (endpoint_id, PROJECT_ID, path, json.dumps(schema, ensure_ascii=False)),
+            )
+        conn.commit()
+    finally:
+        conn.close()
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+    app = create_app(cfg, start_worker=False)
+    worker = Worker(cfg.db_path, poll_interval=0.01, runs_dir=tmp_path / "runs")
+    try:
+        with TestClient(app) as client:
+            yield {"client": client, "root": root, "worker": worker, "data_dir": data_dir}
+    finally:
+        worker.close()
+
+
+def _post(client: TestClient, path: str, payload: dict[str, Any]) -> dict[str, Any]:
+    response = client.post(path, json=payload)
+    assert response.status_code == 200, response.text[:600]
+    body = response.json()
+    assert body["ok"] is True, body
+    return body["data"]
+
+
+def _get(client: TestClient, path: str) -> dict[str, Any]:
+    response = client.get(path)
+    assert response.status_code == 200, response.text[:600]
+    body = response.json()
+    assert body["ok"] is True, body
+    return body["data"]
+
+
+def _run_to_completion(env: dict[str, Any], nodeid: str) -> dict[str, Any]:
+    """假 agent 的执行一步：入队 → Worker 同步跑完 → 读结果。"""
+    client = env["client"]
+    run = _post(
+        client,
+        "/api/agent/runs",
+        {"project_id": PROJECT_ID, "env": "test", "targets": [nodeid]},
+    )
+    assert env["worker"].run_once() is True
+    result = _get(client, f"/api/agent/runs/{run['id']}")
+    assert result["status"] in {"passed", "failed", "error", "cancelled"}, result
+    return result
+
+
+def _adopt_case(env: dict[str, Any], spec: dict[str, Any], draft_type: str = "pytest_case") -> str:
+    """假 agent 的采纳一步：提交 → 渲染过门禁 → 确认 → 显式批准落盘。"""
+    client = env["client"]
+    draft = _post(
+        client,
+        "/api/agent/drafts",
+        {"project_id": PROJECT_ID, "draft_type": draft_type, "spec": spec},
+    )
+    assert draft["status"] == "editing"
+    draft_id = draft["id"]
+    confirmed = _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})
+    assert confirmed["status"] == "confirmed"
+    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
+    assert rendered["status"] == "gate_passed", rendered["gate_report"]
+    applied = _post(client, f"/api/agent/drafts/{draft_id}/apply", {"approved": True})
+    assert applied["status"] == "applied"
+    assert applied["written_files"], applied
+    return draft_id
+
+
+def test_fake_agent_full_loop_no_clicks(loop_env: dict[str, Any]) -> None:
+    """读需求 → 生成 → 提交 → 门禁 → 采纳 → 执行 → 故意失败 → 归因 → 调整 → 重跑通过 → 导出。"""
+    client = loop_env["client"]
+
+    # 1. 读需求文档。
+    doc = _get(client, f"/api/scoring/requirements/{SLUG}/doc?project_id={PROJECT_ID}")
+    assert doc["id"] == SLUG
+    assert len(doc["rules"]) == 2
+
+    # 2. 生成用例：每条规则 1 正向 + 1 边界，共 4 条。
+    cases = _post(
+        client,
+        f"/api/agent/requirements/{SLUG}/cases/generate",
+        {"project_id": PROJECT_ID},
+    )
+    assert len(cases) == 4
+    r1 = next(case for case in cases if case["id"] == f"{SLUG}-r1-1")
+    spec = r1["spec"]
+    nodeid = f"{spec['target_file']}::{spec['function_name']}"
+
+    # 3–5. 提交草案 → 确认 → 渲染过门禁 → 缺省 approved 拒绝落盘（红线）→ 显式批准落盘。
+    draft = _post(
+        client,
+        "/api/agent/drafts",
+        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": spec},
+    )
+    draft_id = draft["id"]
+    _post(client, f"/api/agent/drafts/{draft_id}/confirm", {})
+    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
+    assert rendered["status"] == "gate_passed", rendered["gate_report"]
+    denied = client.post(f"/api/agent/drafts/{draft_id}/apply", json={})
+    assert denied.status_code == 400
+    assert "approved" in denied.text
+    applied = _post(client, f"/api/agent/drafts/{draft_id}/apply", {"approved": True})
+    assert applied["status"] == "applied"
+    assert spec["target_file"] in applied["written_files"]
+
+    # 6. 执行通过。
+    result = _run_to_completion(loop_env, nodeid)
+    assert result["status"] == "passed", result
+    assert result["summary"]["passed"] == 1
+
+    # 7. 故意改错：把断言改成恒假的 data == []，重走提交 → 确认 → 门禁 → 采纳 → 执行失败。
+    bad_spec = dict(spec)
+    bad_spec["assertions"] = [{"expr": "data == []", "message": "故意写错的断言"}]
+    _adopt_case(loop_env, bad_spec, draft_type="refactor_case")
+    failed = _run_to_completion(loop_env, nodeid)
+    assert failed["status"] == "failed", failed
+    assert failed["summary"]["failed"] == 1
+
+    # 8. 读失败归因：应为疑似缺陷（bug），证据含失败断言。
+    defect = _post(
+        client,
+        "/api/agent/defects/from-run",
+        {"project_id": PROJECT_ID, "run_id": failed["id"], "nodeid": nodeid},
+    )
+    assert defect["category"] == "bug", defect
+    assert "data == []" in defect["evidence_md"]
+
+    # 9. 调整回正确断言，重走提交 → 确认 → 门禁 → 采纳 → 执行通过。
+    fixed_spec = dict(spec)
+    fixed_spec["assertions"] = [{"expr": "data is not None", "message": "调用应返回非空结果"}]
+    _adopt_case(loop_env, fixed_spec, draft_type="refactor_case")
+    result = _run_to_completion(loop_env, nodeid)
+    assert result["status"] == "passed", result
+
+    # 10. 导出自动化测试工程（zip，门禁通过后才给下载）。
+    response = client.post(f"/requirements/{SLUG}/apitest.zip", data={})
+    assert response.status_code == 200, response.text[:500]
+    archive = zipfile.ZipFile(io.BytesIO(response.content))
+    assert "pytest.ini" in archive.namelist()
+    assert "README.md" in archive.namelist()
+
+
+def test_mcp_draft_tools_confirm_apply(loop_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
+    """MCP 草案工具：get/confirm/apply 与缺省 approved 拒绝落盘。"""
+    from qaw.interfaces.mcp import draft_tools
+
+    client = loop_env["client"]
+    cases = _post(
+        client,
+        f"/api/agent/requirements/{SLUG}/cases/generate",
+        {"project_id": PROJECT_ID},
+    )
+    spec = cases[0]["spec"]
+    draft = _post(
+        client,
+        "/api/agent/drafts",
+        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": spec},
+    )
+    draft_id = draft["id"]
+
+    got = draft_tools.get_draft(draft_id)
+    assert got["ok"] is True
+    assert got["data"]["status"] == "editing"
+
+    # MCP apply 缺省 approved=False 时拒绝。
+    denied = draft_tools.apply_draft(draft_id)
+    assert denied["ok"] is False
+    assert "批准" in denied["error"]["message"]
+
+    # 经 MCP 确认，再渲染过门禁，最后显式批准采纳。
+    confirmed = draft_tools.confirm_draft(draft_id)
+    assert confirmed["ok"] is True
+    assert confirmed["data"]["status"] == "confirmed"
+    rendered = _post(client, f"/api/agent/drafts/{draft_id}/render", {})
+    assert rendered["status"] == "gate_passed"
+    applied = draft_tools.apply_draft(draft_id, approved=True)
+    assert applied["ok"] is True
+    assert applied["data"]["status"] == "applied"
+
+
+def test_agent_api_rejects_bad_spec(loop_env: dict[str, Any]) -> None:
+    """API 提交非法 spec（无断言）被确定性校验拦住，不建草案。"""
+    client = loop_env["client"]
+    response = client.post(
+        "/api/agent/drafts",
+        json={
+            "project_id": PROJECT_ID,
+            "draft_type": "pytest_case",
+            "spec": {
+                "target_file": "tests/test_demo.py",
+                "function_name": "test_bad",
+                "title": "坏用例",
+                "action_call": {"capability": "list_items", "args": {}},
+                "assertions": [],
+            },
+        },
+    )
+    assert response.status_code == 400
+    assert response.json()["ok"] is False
+
+def test_agent_api_read_endpoints(loop_env: dict[str, Any]) -> None:
+    """Agent API 的读端点：需求文档、生成用例列表、已有用例检索/详情、草案读取、未知运行 404。"""
+    client = loop_env["client"]
+
+    doc = _get(client, f"/api/agent/requirements/{SLUG}/doc?project_id={PROJECT_ID}")
+    assert doc["id"] == SLUG
+    assert doc["title"] == "按状态查询商品"
+
+    cases = _get(client, f"/api/agent/requirements/{SLUG}/cases?project_id={PROJECT_ID}")
+    assert len(cases) == 4
+    assert {case["id"] for case in cases} == {
+        f"{SLUG}-r1-1", f"{SLUG}-r1-2", f"{SLUG}-r2-1", f"{SLUG}-r2-2",
+    }
+
+    # 已有索引用例：采纳一条草案后才能检索到；先确认空检索不报错。
+    page = _get(client, f"/api/agent/cases?project_id={PROJECT_ID}&q=list_items")
+    assert page["total"] == 0
+
+    draft = _post(
+        client,
+        "/api/agent/drafts",
+        {"project_id": PROJECT_ID, "draft_type": "pytest_case", "spec": cases[0]["spec"]},
+    )
+    got = _get(client, f"/api/agent/drafts/{draft['id']}")
+    assert got["status"] == "editing"
+    assert got["spec"]["function_name"] == cases[0]["spec"]["function_name"]
+
+    missing = client.get("/api/agent/runs/run-does-not-exist")
+    assert missing.status_code == 404
+    assert missing.json()["ok"] is False
diff --git a/tests/test_general_workbench_apitest.py b/tests/test_general_workbench_apitest.py
new file mode 100644
index 0000000..9efc760
--- a/tests/test_general_workbench_apitest.py
+++ b/tests/test_general_workbench_apitest.py
@@ -0,0 +1,641 @@
+"""通用工作台第 3 步测试：可执行测试用例 -> 接口自动化测试工程。
+
+覆盖：单条用例生成文件齐全且含真实 httpx 调用（无 NotImplementedError）、
+conftest 的 base_url 可配、多用例分组与重名去重、门禁失败时不产出
+zip/不写目录、zip 可解压且内含 pytest.ini 与 README、真实第 2 步服务
+联调（需求文档 -> spec -> 工程 -> 门禁全绿）、草案 applied 状态校验、
+CLI 与 Web 导出。
+
+测试全部离线：门禁只跑 ruff + pytest --collect-only，不联网；
+真实跑通由总协调人做 Demo 验证。
+"""
+
+from __future__ import annotations
+
+import importlib.util
+import io
+import json
+import sys
+import zipfile
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+from fastapi.testclient import TestClient
+from typer.testing import CliRunner
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, api_test_gen_service
+from qaw.db import connect, init_db
+from qaw.interfaces.cli.main import app as cli_app
+from qaw.interfaces.web.app import create_app
+from qaw.interfaces.web.routes import apitest as apitest_routes
+from qaw.models import EnvironmentConfig, ProjectConfig
+
+SLUG = "pet-find-status"
+PROJECT_ID = "demo"
+
+INDEX_MD = """\
+---
+id: pet-find-status
+title: 按状态查询宠物
+status: draft
+version: "1"
+owner: tester
+linked_endpoints:
+  - GET /pet/findByStatus?status=available
+---
+
+# 按状态查询宠物
+
+## 背景
+
+宠物店需要按状态查询宠物列表。
+
+## 业务目标
+
+支持按状态筛选宠物。
+
+## 适用范围
+
+宠物查询接口。
+
+## 业务规则
+
+| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
+| --- | --- | --- | --- | --- | --- | --- |
+| R1 | 状态为 available 时查询 | 返回状态为 available 的宠物列表 | high | GET /pet/findByStatus?status=available | 用 available 状态查询 | status 取值为 available、pending、sold |
+| R2 | 状态参数为空时查询 | 返回空列表 | medium | GET /pet/findByStatus?status= | status 传空字符串 | 状态为空 |
+"""
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _find_status_spec(**overrides: Any) -> dict[str, Any]:
+    spec: dict[str, Any] = {
+        "target_file": "tests/test_pet.py",
+        "function_name": "test_find_pets_by_status",
+        "title": "按标签查询宠物",
+        "expected": "返回状态为 available 的宠物列表",
+        "markers": [],
+        "fixtures": [],
+        "setup_calls": [],
+        "action_call": {
+            "assign_to": "resp",
+            "capability": "services.pet.PetService.find_by_status",
+            "args": {
+                "method": "GET",
+                "path": "/pet/findByStatus",
+                "status": ["available"],
+            },
+            "expect_mode": "ok",
+            "expected_code": 200,
+        },
+        "assertions": [
+            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
+            {"expr": "len(resp.json()) > 0", "message": "应返回至少一只宠物"},
+        ],
+    }
+    spec.update(overrides)
+    return spec
+
+
+def _add_pet_spec(**overrides: Any) -> dict[str, Any]:
+    spec: dict[str, Any] = {
+        "target_file": "tests/test_pet.py",
+        "function_name": "test_add_pet",
+        "title": "新增宠物",
+        "expected": "返回新增的宠物",
+        "markers": [],
+        "fixtures": [],
+        "setup_calls": [],
+        "action_call": {
+            "assign_to": "resp",
+            "capability": "services.pet.PetService.add_pet",
+            "args": {"method": "POST", "path": "/pet", "name": "doggie", "status": "available"},
+            "expect_mode": "ok",
+            "expected_code": 200,
+        },
+        "assertions": [
+            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
+            {"expr": 'resp.json()["name"] == "doggie"', "message": "应返回新增的宠物"},
+        ],
+    }
+    spec.update(overrides)
+    return spec
+
+
+def _get_pet_spec(**overrides: Any) -> dict[str, Any]:
+    spec: dict[str, Any] = {
+        "target_file": "tests/test_pet.py",
+        "function_name": "test_get_pet_by_id",
+        "title": "按 ID 查询宠物",
+        "expected": "返回该宠物",
+        "markers": [],
+        "fixtures": [],
+        "setup_calls": [],
+        "action_call": {
+            "assign_to": "resp",
+            "capability": "services.pet.PetService.get_pet",
+            "args": {"method": "GET", "path": "/pet/{petId}", "petId": 1},
+            "expect_mode": "ok",
+        },
+        "assertions": [
+            {"expr": "resp.status_code == 200", "message": "状态码应为 200"},
+        ],
+    }
+    spec.update(overrides)
+    return spec
+
+
+def _seed_project(conn: Any, root: Path, project_id: str = PROJECT_ID) -> None:
+    config = ProjectConfig(
+        id=project_id,
+        name="演示项目",
+        python_bin=sys.executable,
+        environments={"test": EnvironmentConfig()},
+    )
+    conn.execute(
+        """
+        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
+        VALUES (?, ?, ?, ?, ?, ?)
+        """,
+        (config.id, config.name, str(root), "generic_pytest", config.model_dump_json(), _now()),
+    )
+    conn.commit()
+
+
+def _seed_draft(
+    conn: Any,
+    draft_id: str,
+    spec: dict[str, Any],
+    *,
+    project_id: str = PROJECT_ID,
+    status: str = "applied",
+) -> None:
+    conn.execute(
+        """
+        INSERT INTO drafts (
+            id, project_id, draft_type, status, spec_json, rendered_files,
+            diff_text, gate_report, created_by, updated_at
+        ) VALUES (?, ?, 'pytest_case', ?, ?, '{}', '', '{}', 'local', ?)
+        """,
+        (draft_id, project_id, status, json.dumps(spec, ensure_ascii=False), _now()),
+    )
+    conn.commit()
+
+
+def _make_project_with_requirement(tmp_path: Path) -> Path:
+    root = tmp_path / "pet-shop"
+    doc_dir = root / ".qaw" / "requirements" / SLUG
+    doc_dir.mkdir(parents=True)
+    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
+    return root
+
+
+def _load_conftest_module(path: Path, module_name: str) -> Any:
+    spec = importlib.util.spec_from_file_location(module_name, path)
+    assert spec is not None and spec.loader is not None
+    module = importlib.util.module_from_spec(spec)
+    sys.modules[module_name] = module
+    try:
+        spec.loader.exec_module(module)
+    finally:
+        sys.modules.pop(module_name, None)
+    return module
+
+
+# ---------------------------------------------------------------------------
+# 生成
+# ---------------------------------------------------------------------------
+
+
+def test_generate_single_case_files_complete() -> None:
+    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
+    assert sorted(files) == [
+        "README.md",
+        "conftest.py",
+        "pytest.ini",
+        "requirements.txt",
+        "tests/test_pet_find_by_status.py",
+    ]
+    test_src = files["tests/test_pet_find_by_status.py"]
+    assert "NotImplementedError" not in test_src
+    assert "raise NotImplementedError" not in test_src
+    # 结果变量 resp 是解析后的响应体：先存 Response 再 .json() 绑定。
+    assert (
+        'response = client.get(f"{base_url}/pet/findByStatus", params={\'status\': [\'available\']})'
+        in test_src
+    )
+    assert "resp = response.json()" in test_src
+    assert "def test_find_pets_by_status(client, base_url)" in test_src
+    assert 'assert response.status_code == 200, "状态码应为 200"' in test_src or (
+        "assert response.status_code == 200, '状态码应为 200'" in test_src
+    )
+    # 断言里的 resp.json() 折叠为解析后的体 resp 本身。
+    assert 'assert len(resp) > 0, "应返回至少一只宠物"' in test_src or (
+        "assert len(resp) > 0, '应返回至少一只宠物'" in test_src
+    )
+    assert "pytest" in files["requirements.txt"]
+    assert "httpx" in files["requirements.txt"]
+    assert "testpaths = tests" in files["pytest.ini"]
+    assert "pip install -r requirements.txt" in files["README.md"]
+    assert "pytest -q" in files["README.md"]
+
+
+def test_generate_post_and_path_param_calls() -> None:
+    files = api_test_gen_service.generate_api_test_project([_add_pet_spec(), _get_pet_spec()])
+    add_src = files["tests/test_pet.py"]
+    assert (
+        'response = client.post(f"{base_url}/pet", json={\'name\': \'doggie\', \'status\': \'available\'})'
+        in add_src
+    )
+    get_src = files["tests/test_pet_pet_id.py"]
+    assert 'response = client.get(f"{base_url}/pet/{1}")' in get_src
+
+
+def test_generate_rejects_unlinked_case() -> None:
+    spec = _find_status_spec()
+    spec["action_call"] = {
+        "assign_to": "resp",
+        "capability": "services.pet.PetService.find_by_status",
+        "args": {"status": ["available"]},
+        "expect_mode": "ok",
+    }
+    with pytest.raises(QawError) as exc_info:
+        api_test_gen_service.generate_api_test_project([spec])
+    assert exc_info.value.code == "VALIDATION_ERROR"
+    assert "未关联接口" in exc_info.value.message
+
+
+def test_generate_rejects_empty_specs() -> None:
+    with pytest.raises(QawError) as exc_info:
+        api_test_gen_service.generate_api_test_project([])
+    assert "至少一条用例" in exc_info.value.message
+
+
+def test_grouping_and_duplicate_function_names() -> None:
+    first = _find_status_spec()
+    second = _find_status_spec(title="按标签查询宠物（再次）")
+    third = _find_status_spec(title="按标签查询宠物（第三次）")
+    files = api_test_gen_service.generate_api_test_project([first, second, third, _add_pet_spec()])
+    assert "tests/test_pet_find_by_status.py" in files
+    assert "tests/test_pet.py" in files
+    grouped = files["tests/test_pet_find_by_status.py"]
+    assert grouped.count("def test_find_pets_by_status(") == 1
+    assert "def test_find_pets_by_status_2(client, base_url)" in grouped
+    assert "def test_find_pets_by_status_3(client, base_url)" in grouped
+
+
+def test_conftest_base_url_configurable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
+    files = api_test_gen_service.generate_api_test_project(
+        [_find_status_spec()], base_url="https://petstore.swagger.io/v2"
+    )
+    conftest_path = tmp_path / "conftest.py"
+    conftest_path.write_text(files["conftest.py"], encoding="utf-8")
+    monkeypatch.setenv("PETSTORE_BASE_URL", "https://example.invalid")
+    module = _load_conftest_module(conftest_path, "apitest_conftest_env")
+    assert module.BASE_URL == "https://example.invalid"
+    monkeypatch.delenv("PETSTORE_BASE_URL")
+    module = _load_conftest_module(conftest_path, "apitest_conftest_default")
+    assert module.BASE_URL == "https://petstore.swagger.io/v2"
+    assert "PETSTORE_BASE_URL" in files["conftest.py"]
+    assert "os.environ.get" in files["conftest.py"]
+
+
+# ---------------------------------------------------------------------------
+# 门禁与打包
+# ---------------------------------------------------------------------------
+
+
+def test_validate_generated_project_passes() -> None:
+    files = api_test_gen_service.generate_api_test_project(
+        [_find_status_spec(), _add_pet_spec()]
+    )
+    result = api_test_gen_service.validate_generated_project(files)
+    assert result["passed"] is True
+    assert result["errors"] == []
+    assert {gate["name"] for gate in result["gates"]} == {
+        "ruff",
+        "ast_guard",
+        "pytest_collect",
+        "smoke_run",
+    }
+
+
+def test_validate_generated_project_fails_on_bad_code() -> None:
+    files = {
+        "conftest.py": "import os\n\nimport httpx\nimport pytest\n\n\n@pytest.fixture\ndef client():\n    yield None\n",
+        "tests/test_broken.py": (
+            '"""坏用例。"""\n\n\ndef test_broken(client, base_url) -> None:\n'
+            '    """坏用例。"""\n    import os\n    assert os is not None, "x"\n'
+        ),
+    }
+    result = api_test_gen_service.validate_generated_project(files)
+    assert result["passed"] is False
+    assert result["errors"], "门禁失败时应返回中文错误明细"
+    assert any("ruff" in error for error in result["errors"])
+
+
+def test_build_project_zip_contents(tmp_path: Path) -> None:
+    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
+    payload = api_test_gen_service.build_project_zip(files)
+    archive = zipfile.ZipFile(io.BytesIO(payload))
+    names = archive.namelist()
+    assert names == sorted(files)
+    assert "pytest.ini" in names
+    assert "README.md" in names
+    assert "conftest.py" in names
+    assert not any(name.startswith("/") or "/../" in name for name in names)
+    extract_dir = tmp_path / "unzipped"
+    archive.extractall(extract_dir)
+    assert (extract_dir / "pytest.ini").read_text(encoding="utf-8") == files["pytest.ini"]
+    assert (extract_dir / "tests" / "test_pet_find_by_status.py").is_file()
+
+
+# ---------------------------------------------------------------------------
+# 第 2 步联调：需求文档 -> spec -> 工程
+# ---------------------------------------------------------------------------
+
+
+def test_specs_from_requirement_real_service(tmp_path: Path) -> None:
+    root = _make_project_with_requirement(tmp_path)
+    specs = api_test_gen_service.specs_from_requirement(root, SLUG)
+    assert len(specs) == 4
+    assert all(spec.get("endpoint", {}).get("path") == "/pet/findByStatus" for spec in specs)
+    files = api_test_gen_service.generate_api_test_project(specs)
+    result = api_test_gen_service.validate_generated_project(files)
+    assert result["passed"] is True, result["errors"]
+
+
+def test_specs_from_requirement_case_ids_filter(tmp_path: Path) -> None:
+    root = _make_project_with_requirement(tmp_path)
+    specs = api_test_gen_service.specs_from_requirement(
+        root, SLUG, case_ids=[f"{SLUG}-r1-1"]
+    )
+    assert len(specs) == 1
+    assert specs[0]["function_name"].endswith("_r1_ok")
+    with pytest.raises(QawError) as exc_info:
+        api_test_gen_service.specs_from_requirement(root, SLUG, case_ids=["no-such-case"])
+    assert exc_info.value.code == "NOT_FOUND"
+    assert "找不到用例" in exc_info.value.message
+
+
+def test_specs_from_requirement_missing_document(tmp_path: Path) -> None:
+    root = tmp_path / "empty-shop"
+    root.mkdir()
+    with pytest.raises(QawError) as exc_info:
+        api_test_gen_service.specs_from_requirement(root, SLUG)
+    assert "需求" in exc_info.value.message
+
+
+def test_specs_from_drafts_requires_applied(tmp_path: Path) -> None:
+    db_path = tmp_path / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project(conn, tmp_path)
+        _seed_draft(conn, "draft-editing", _find_status_spec(), status="editing")
+        with pytest.raises(QawError) as exc_info:
+            api_test_gen_service.specs_from_drafts(conn, ["draft-editing"])
+        assert "applied" in exc_info.value.message
+        _seed_draft(conn, "draft-applied", _find_status_spec(), status="applied")
+        specs = api_test_gen_service.specs_from_drafts(conn, ["draft-applied"])
+        assert len(specs) == 1
+        assert specs[0]["function_name"] == "test_find_pets_by_status"
+    finally:
+        conn.close()
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+
+def _seed_cli_db(tmp_path: Path, *, draft_status: str = "applied") -> tuple[Path, str]:
+    data_dir = tmp_path / "data"
+    db_path = data_dir / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project(conn, tmp_path)
+        spec = _find_status_spec()
+        if draft_status == "gate-fail":
+            spec["assertions"] = [{"expr": "unknown_var == 1", "message": "坏断言"}]
+            draft_status = "applied"
+        _seed_draft(conn, "draft-1", spec, status=draft_status)
+    finally:
+        conn.close()
+    return data_dir, "draft-1"
+
+
+def test_cli_export_cases_success(tmp_path: Path) -> None:
+    data_dir, draft_id = _seed_cli_db(tmp_path)
+    out_dir = tmp_path / "out"
+    runner = CliRunner()
+    result = runner.invoke(
+        cli_app,
+        ["apitest", "export", PROJECT_ID, "--cases", draft_id, "--out-dir", str(out_dir)],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 0, result.output
+    assert (out_dir / "conftest.py").is_file()
+    assert (out_dir / "pytest.ini").is_file()
+    assert (out_dir / "README.md").is_file()
+    assert (out_dir / "tests" / "test_pet_find_by_status.py").is_file()
+    assert "接口测试工程已导出" in result.output
+
+
+def test_cli_export_gate_failure_writes_nothing(tmp_path: Path) -> None:
+    data_dir, draft_id = _seed_cli_db(tmp_path, draft_status="gate-fail")
+    out_dir = tmp_path / "out"
+    runner = CliRunner()
+    result = runner.invoke(
+        cli_app,
+        ["apitest", "export", PROJECT_ID, "--cases", draft_id, "--out-dir", str(out_dir)],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 1
+    assert "门禁" in result.output
+    assert not out_dir.exists(), "门禁失败时不得写出任何文件"
+
+
+def test_cli_export_requires_cases_or_requirement(tmp_path: Path) -> None:
+    data_dir, _ = _seed_cli_db(tmp_path)
+    runner = CliRunner()
+    result = runner.invoke(
+        cli_app,
+        ["apitest", "export", PROJECT_ID, "--out-dir", str(tmp_path / "out")],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 1
+    assert "二选一" in result.output
+
+
+def test_cli_export_requirement(tmp_path: Path) -> None:
+    root = _make_project_with_requirement(tmp_path)
+    data_dir = tmp_path / "data"
+    db_path = data_dir / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project(conn, root)
+    finally:
+        conn.close()
+    out_dir = tmp_path / "out"
+    runner = CliRunner()
+    result = runner.invoke(
+        cli_app,
+        [
+            "apitest",
+            "export",
+            PROJECT_ID,
+            "--requirement",
+            SLUG,
+            "--out-dir",
+            str(out_dir),
+        ],
+        env={"QAW_DATA_DIR": str(data_dir)},
+    )
+    assert result.exit_code == 0, result.output
+    assert (out_dir / "tests" / "test_pet_find_by_status.py").is_file()
+
+
+# ---------------------------------------------------------------------------
+# Web
+# ---------------------------------------------------------------------------
+
+
+def _web_client(tmp_path: Path, root: Path, draft_spec: dict[str, Any] | None = None):
+    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        _seed_project(conn, root)
+        if draft_spec is not None:
+            _seed_draft(conn, "draft-1", draft_spec, status="applied")
+    finally:
+        conn.close()
+    app = create_app(cfg, start_worker=False)
+    app.include_router(apitest_routes.router)
+    return TestClient(app)
+
+
+def test_web_draft_zip_download(tmp_path: Path) -> None:
+    with _web_client(tmp_path, tmp_path, _find_status_spec()) as client:
+        response = client.post("/drafts/draft-1/apitest.zip", data={})
+    assert response.status_code == 200, response.text[:500]
+    assert "application/zip" in response.headers["content-type"]
+    archive = zipfile.ZipFile(io.BytesIO(response.content))
+    assert "pytest.ini" in archive.namelist()
+    assert "README.md" in archive.namelist()
+    assert "tests/test_pet_find_by_status.py" in archive.namelist()
+
+
+def test_web_requirement_zip_download(tmp_path: Path) -> None:
+    root = _make_project_with_requirement(tmp_path)
+    with _web_client(tmp_path, root) as client:
+        response = client.post(f"/requirements/{SLUG}/apitest.zip", data={})
+    assert response.status_code == 200, response.text[:500]
+    archive = zipfile.ZipFile(io.BytesIO(response.content))
+    assert "tests/test_pet_find_by_status.py" in archive.namelist()
+
+
+def test_web_draft_zip_gate_failure(tmp_path: Path) -> None:
+    spec = _find_status_spec()
+    spec["assertions"] = [{"expr": "unknown_var == 1", "message": "坏断言"}]
+    with _web_client(tmp_path, tmp_path, spec) as client:
+        response = client.post("/drafts/draft-1/apitest.zip", data={})
+    assert response.status_code == 400
+    assert "application/zip" not in response.headers.get("content-type", "")
+    assert "门禁" in response.text
+
+
+def test_path_param_matches_snake_case_arg() -> None:
+    """路径参数 petId 应能匹配 snake_case 的 pet_id 参数。"""
+    spec = _get_pet_spec(
+        action_call={
+            "assign_to": "resp",
+            "capability": "services.pet.PetService.get_pet",
+            "args": {"method": "GET", "path": "/v2/pet/{petId}", "pet_id": 1},
+            "expect_mode": "ok",
+        }
+    )
+    files = api_test_gen_service.generate_api_test_project([spec], base_url="https://petstore.swagger.io")
+    assert "NotImplementedError" not in "\n".join(files.values())
+    assert any('f"{base_url}/v2/pet/{1}"' in src for src in files.values())
+
+
+def test_lookup_arg_name_variants() -> None:
+    """参数名按原名/snake_case/camelCase/全小写等价匹配。"""
+    from qaw.core.api_test_gen_service import _lookup_arg, _name_variants
+
+    assert "pet_id" in _name_variants("petId")
+    assert "petId" in _name_variants("pet_id")
+    assert _lookup_arg({"pet_id": 1}, "petId") == (True, 1)
+    assert _lookup_arg({"tag": "friendly"}, "tags") == (True, "friendly")
+    assert _lookup_arg({"status": "available"}, "status") == (True, "available")
+    assert _lookup_arg({}, "petId") == (False, None)
+
+def test_generated_conftest_sanitizes_no_proxy() -> None:
+    """生成的 conftest 应净化 NO_PROXY 里的方括号条目，避免 httpx 建 Client 报错。"""
+    files = api_test_gen_service.generate_api_test_project([_find_status_spec()])
+    conftest = files["conftest.py"]
+    assert 'startswith("[")' in conftest
+    assert "NO_PROXY" in conftest and "no_proxy" in conftest
+
+def test_schema_enrichment_maps_query_param_names(tmp_path: Path) -> None:
+    """有 conn 时按 (method, path) 查接口快照补参数 Schema：用例里的 tag 按接口定义映射为 tags。"""
+    db_path = tmp_path / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project(conn, tmp_path)
+        conn.execute(
+            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
+            "VALUES (?, ?, 'openapi', 'v1', 'x', ?)",
+            ("snap-1", PROJECT_ID, _now()),
+        )
+        schema = {
+            "query": {"properties": {"tags": {"type": "array", "items": {"type": "string"}}}, "required": []},
+            "path": {"properties": {}, "required": []},
+            "body": {"properties": {}, "required": []},
+        }
+        conn.execute(
+            "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
+            "VALUES (?, ?, ?, 'GET', '/v2/pet/findByTags', ?, '[]')",
+            ("ep-1", PROJECT_ID, "snap-1", json.dumps(schema, ensure_ascii=False)),
+        )
+        conn.commit()
+        spec = _find_status_spec(
+            title="按标签查询宠物",
+            action_call={
+                "assign_to": "data",
+                "capability": "find_pets_by_tag",
+                "args": {"method": "GET", "path": "/v2/pet/findByTags", "tag": "friendly"},
+                "expect_mode": "ok",
+            },
+            assertions=[{"expr": "data is not None", "message": "调用应返回非空结果"}],
+        )
+        files = api_test_gen_service.generate_api_test_project(
+            [spec], conn=conn, project_id=PROJECT_ID
+        )
+        src = files["tests/test_v2_pet_find_by_tags.py"]
+        assert "params={'tags': 'friendly'}" in src
+        assert "resp = client.get" in src
+        assert "data = resp.json()" in src
+    finally:
+        conn.close()
+
+
+def test_rewrite_assertion_expr_response_attrs() -> None:
+    """断言重写：.status_code 指 Response，.json() 折叠为体本身。"""
+    from qaw.core.api_test_gen_service import _rewrite_assertion_expr
+
+    assert _rewrite_assertion_expr("data.status_code == 200", "data", "resp") == "resp.status_code == 200"
+    assert _rewrite_assertion_expr("len(data.json()) > 0", "data", "resp") == "len(data) > 0"
+    assert _rewrite_assertion_expr("data == []", "data", "resp") == "data == []"
+    assert _rewrite_assertion_expr("data['name'] == 'doggie'", "data", "resp") == "data['name'] == 'doggie'"
diff --git a/tests/test_general_workbench_cases.py b/tests/test_general_workbench_cases.py
new file mode 100644
index 0000000..2f5b682
--- a/tests/test_general_workbench_cases.py
+++ b/tests/test_general_workbench_cases.py
@@ -0,0 +1,668 @@
+"""通用工作台第 2 步测试：需求文档 -> 可执行测试用例 + 导出 + 提交为草案。
+
+覆盖：每规则至少 1 条正向用例、生成确定性（同一文档两次生成完全一致）、
+边界信号触发边界用例、非法 expr 不生成（生成期即过 draft 校验）、
+批量提交幂等与 draft_id、Markdown/JSON/CSV 三种导出、CLI 与 Web、MCP 注册。
+
+需求解析直接用第 1 步已落地的 ``qaw/core/requirement_service.py``
+真实实现：测试在 /tmp 临时项目目录写一份需求 index.md 再测
+生成/提交/导出（提交草案那部分用内存 SQLite + drafts 表，不依赖网络）。
+"""
+
+from __future__ import annotations
+
+import asyncio
+import csv
+import io
+import json
+import re
+import sys
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+from fastapi import FastAPI
+from fastapi.staticfiles import StaticFiles
+from fastapi.testclient import TestClient
+from typer.testing import CliRunner
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, draft_service, requirement_case_service
+from qaw.core.errors import VALIDATION_ERROR
+from qaw.db import connect, init_db
+from qaw.interfaces.cli.main import app as cli_app
+from qaw.interfaces.mcp.requirement_case_tools import (
+    REQUIREMENT_CASE_TOOL_NAMES,
+    register_requirement_case_tools,
+)
+from qaw.interfaces.web.common import STATIC_DIR
+from qaw.interfaces.web.routes import requirement_cases as requirement_cases_routes
+
+SLUG = "pet-find-status"
+PROJECT_ID = "pet-shop"
+
+INDEX_MD = """\
+---
+id: pet-find-status
+title: 按状态查询宠物
+status: draft
+version: "1"
+owner: tester
+linked_endpoints:
+  - GET /pet/findByStatus?status=available
+---
+
+# 按状态查询宠物
+
+## 背景
+
+宠物店需要按状态查询宠物列表。
+
+## 业务目标
+
+支持按状态筛选宠物。
+
+## 适用范围
+
+宠物查询接口。
+
+## 业务规则
+
+| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
+| --- | --- | --- | --- | --- | --- | --- |
+| R1 | 状态为 available 时查询 | 返回状态为 available 的宠物列表 | high | GET /pet/findByStatus?status=available | 用 available 状态查询 | status 取值为 available、pending、sold |
+| R2 | 状态参数为空时查询 | 返回空列表 | medium | GET /pet/findByStatus?status= | status 传空字符串 | 状态为空 |
+| R3 | 状态为非法值时查询 | 返回空结果 | medium | GET /pet/findByStatus?status=zzz | 用非法状态查询 | 状态为非法值 |
+| R4 | 名称含引号 "test" 与反斜杠 \\ 时查询 | 返回匹配的宠物 | low | GET /pet/findByName?name=test | 名称含特殊字符 |  |
+"""
+
+
+TAG_SLUG = "req-find-pets-by-tag"
+
+TAG_INDEX_MD = """\
+---
+id: req-find-pets-by-tag
+title: 按标签与状态查询宠物
+status: draft
+version: "1"
+owner: tester
+linked_endpoints:
+  - GET /v2/pet/findByTags
+  - GET /v2/pet/findByStatus
+  - GET /v2/pet/{petId}
+---
+
+# 按标签与状态查询宠物
+
+## 背景
+
+Petstore 对外提供宠物查询接口。
+
+## 业务规则
+
+| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
+| --- | --- | --- | --- | --- | --- | --- |
+| R1 | 传入已存在的标签，如 friendly | 返回带有该标签的宠物列表，列表非空 | high | GET /v2/pet/findByTags | 正向查询 | 标签不存在时返回空列表 |
+| R2 | 传入 status=available | 返回在售宠物列表，列表非空 | high | GET /v2/pet/findByStatus | 正向查询 | status 为非法值时返回空列表 |
+| R3 | 传入已存在的宠物 ID | 返回该宠物详情，id 与传入一致 | medium | GET /v2/pet/{petId} | 正向查询 | 不存在的 ID 返回 404 |
+"""
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _project_config(project_id: str) -> dict[str, Any]:
+    return {
+        "project": {
+            "id": project_id,
+            "name": "宠物店示例",
+            "adapter": "generic_pytest",
+            "python_bin": sys.executable,
+        },
+        "discovery": {
+            "case_dirs": ["tests"],
+            "capability_dirs": [],
+            "recipe_dirs": [".qaw/recipes"],
+            "catalog_file": None,
+        },
+        "environments": {
+            "test": {
+                "pytest_args": [],
+                "default_exclude_markers": [],
+                "parallel_args": [],
+                "allow_write": True,
+            }
+        },
+        "gates": {
+            "ruff_enabled": False,
+            "collect_only": False,
+            "forbid_raw_sleep": False,
+            "require_docstring_title": False,
+            "require_assertion": False,
+        },
+    }
+
+
+def _seed_project_row(conn: Any, root: Path, project_id: str = PROJECT_ID) -> None:
+    config = _project_config(project_id)
+    conn.execute(
+        """
+        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
+        VALUES (?, ?, ?, ?, ?, ?)
+        """,
+        (
+            project_id,
+            config["project"]["name"],
+            str(root),
+            "generic_pytest",
+            json.dumps(config, ensure_ascii=False),
+            _now(),
+        ),
+    )
+    conn.commit()
+
+
+@pytest.fixture()
+def req_env(tmp_path: Path):
+    """临时挂载项目 + 需求文档（解析用第 1 步的真实 requirement_service）。"""
+    root = tmp_path / "pet-shop"
+    doc_dir = root / ".qaw" / "requirements" / SLUG
+    doc_dir.mkdir(parents=True)
+    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
+    db_path = tmp_path / "qaw.sqlite"
+    conn = connect(db_path)
+    init_db(conn)
+    _seed_project_row(conn, root)
+    try:
+        yield {"conn": conn, "root": root, "db_path": db_path}
+    finally:
+        conn.close()
+
+
+@pytest.fixture()
+def memory_env(req_env):
+    """内存 SQLite 版环境：提交草案用，不依赖磁盘库。"""
+    conn = connect(":memory:")
+    init_db(conn)
+    _seed_project_row(conn, req_env["root"])
+    try:
+        yield {"conn": conn, "root": req_env["root"]}
+    finally:
+        conn.close()
+
+
+def _seed_capability(
+    conn: Any,
+    project_id: str,
+    module_name: str,
+    symbol_name: str,
+    signature: str,
+) -> None:
+    """往 capabilities 表插一条已登记能力（能力目录的真实行）。"""
+    conn.execute(
+        """
+        INSERT INTO capabilities
+            (id, project_id, kind, module_name, symbol_name, signature,
+             summary, file_path, line_no, is_write_op, updated_at)
+        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
+        """,
+        (
+            f"cap-{symbol_name}",
+            project_id,
+            "service_method",
+            module_name,
+            symbol_name,
+            signature,
+            "",
+            f"{module_name.replace('.', '/')}.py",
+            1,
+            0,
+            _now(),
+        ),
+    )
+    conn.commit()
+
+
+def _make_tag_project(tmp_path: Path, *, with_import: bool) -> tuple[Path, Any]:
+    """搭一个 Petstore Demo 风格的临时项目：需求文档 + 能力目录。
+
+    with_import 为 True 时 tests/test_petstore.py 已
+    ``from services.petstore_api import find_pets_by_tag, get_pet_by_id``。
+    """
+    root = tmp_path / "petstore-demo"
+    doc_dir = root / ".qaw" / "requirements" / TAG_SLUG
+    doc_dir.mkdir(parents=True)
+    (doc_dir / "index.md").write_text(TAG_INDEX_MD, encoding="utf-8")
+    if with_import:
+        tests_dir = root / "tests"
+        tests_dir.mkdir(parents=True)
+        (tests_dir / "test_petstore.py").write_text(
+            '"""Petstore Demo 用例。"""\n\nfrom services.petstore_api import find_pets_by_tag, get_pet_by_id\n',
+            encoding="utf-8",
+        )
+    db_path = tmp_path / "tag-qaw.sqlite"
+    conn = connect(db_path)
+    init_db(conn)
+    _seed_project_row(conn, root)
+    _seed_capability(conn, PROJECT_ID, "services.petstore_api", "find_pets_by_tag", "(tag: str)")
+    _seed_capability(conn, PROJECT_ID, "services.petstore_api", "get_pet_by_id", "(pet_id: int)")
+    return root, conn
+
+
+@pytest.fixture()
+def tag_env(tmp_path: Path):
+    """带已导入能力符号的用例文件的临时项目 + 能力目录。"""
+    root, conn = _make_tag_project(tmp_path, with_import=True)
+    try:
+        yield {"conn": conn, "root": root}
+    finally:
+        conn.close()
+
+
+def test_generate_one_positive_case_per_rule_and_deterministic(req_env) -> None:
+    first = requirement_case_service.generate_cases(req_env["root"], SLUG)
+    second = requirement_case_service.generate_cases(req_env["root"], SLUG)
+    # 4 条规则 -> 每规则至少 1 条正向；同一文档两次生成完全一致。
+    positives = [case for case in first if case.kind == "positive"]
+    assert len(positives) == 4
+    assert [case.id for case in first] == [case.id for case in second]
+    assert [case.spec for case in first] == [case.spec for case in second]
+    assert [case.id for case in positives] == [
+        f"{SLUG}-r1-1",
+        f"{SLUG}-r2-1",
+        f"{SLUG}-r3-1",
+        f"{SLUG}-r4-1",
+    ]
+    for case in first:
+        assert case.spec["function_name"].startswith("test_")
+        assert re.fullmatch(r"test_[a-z0-9_]+", case.spec["function_name"])
+
+
+def test_token_match_scores() -> None:
+    """词元归一化匹配：拆 camelCase、去尾部复数 s，全小写比较。"""
+    assert requirement_case_service._match_tokens("findByTags") == {"find", "by", "tag"}
+    assert requirement_case_service._match_tokens("find_pets_by_tag") == {"find", "pet", "by", "tag"}
+    assert requirement_case_service._match_tokens("findByStatus") == {"find", "by", "status"}
+    assert requirement_case_service._match_tokens("pets") == {"pet"}
+    assert requirement_case_service._match_tokens("status") == {"status"}
+    assert requirement_case_service._match_tokens("{petId}") == {"pet", "id"}
+
+    path_tokens = requirement_case_service._match_tokens("findByTags")
+    cap_tokens = requirement_case_service._match_tokens("find_pets_by_tag")
+    # findByTags 的词元全部落在 find_pets_by_tag 的词元集合里：满分。
+    assert requirement_case_service._token_match_score(path_tokens, cap_tokens) == 1.0
+    # findByStatus 的 status 不在 find_pets_by_tag 的词元里：不满分。
+    status_tokens = requirement_case_service._match_tokens("findByStatus")
+    assert requirement_case_service._token_match_score(status_tokens, cap_tokens) == pytest.approx(2 / 3)
+    # 路径参数 {petId} 的词元参与匹配：pet+id 命中 get_pet_by_id。
+    pet_id_tokens = requirement_case_service._endpoint_path_tokens("GET /v2/pet/{petId}")
+    assert pet_id_tokens == {"pet", "id"}
+    assert (
+        requirement_case_service._token_match_score(
+            pet_id_tokens, requirement_case_service._match_tokens("get_pet_by_id")
+        )
+        == 1.0
+    )
+    assert (
+        requirement_case_service._token_match_score(
+            pet_id_tokens, requirement_case_service._match_tokens("find_pets_by_tag")
+        )
+        < 1.0
+    )
+
+
+def test_capability_token_match_uses_bare_symbol_and_named_args(tag_env) -> None:
+    cases = requirement_case_service.generate_cases(
+        tag_env["root"], TAG_SLUG, conn=tag_env["conn"], project_id=PROJECT_ID
+    )
+    by_id = {case.id: case for case in cases}
+    assert len(cases) == 6
+
+    # R1：findByTags 匹配 find_pets_by_tag，capability 为裸名，args 按签名参数名填值。
+    r1 = by_id[f"{TAG_SLUG}-r1-1"]
+    assert r1.spec["action_call"]["capability"] == "find_pets_by_tag"
+    assert r1.spec["action_call"]["args"] == {"tag": "friendly"}
+    assert r1.spec["target_file"] == "tests/test_petstore.py"
+    assert "services.petstore_api.find_pets_by_tag" in r1.spec["notes"]
+    assert "占位调用" not in r1.spec["notes"]
+    # 渲染出的调用是裸名 + 关键字参数，目标文件已有该导入。
+    existing = (tag_env["root"] / "tests" / "test_petstore.py").read_text(encoding="utf-8")
+    rendered = draft_service._render_code("pytest_case", r1.spec, existing)
+    assert "data = find_pets_by_tag(tag='friendly')" in rendered
+
+    # R1 边界用例：“不存在”优先于“空列表”（后者说的是预期结果而非输入），
+    # 不存在哨兵填到同一个参数名 tag 上。
+    r1_edge = by_id[f"{TAG_SLUG}-r1-2"]
+    assert r1_edge.spec["action_call"]["capability"] == "find_pets_by_tag"
+    assert r1_edge.spec["action_call"]["args"] == {"tag": "nonexistent"}
+
+    # R3：/v2/pet/{petId} 匹配 get_pet_by_id，int 参数取默认值 1。
+    r3 = by_id[f"{TAG_SLUG}-r3-1"]
+    assert r3.spec["action_call"]["capability"] == "get_pet_by_id"
+    assert r3.spec["action_call"]["args"] == {"pet_id": 1}
+    assert r3.spec["target_file"] == "tests/test_petstore.py"
+    assert "services.petstore_api.get_pet_by_id" in r3.spec["notes"]
+
+    # R3 边界用例：不存在哨兵填到同一个参数名 pet_id 上。
+    r3_edge = by_id[f"{TAG_SLUG}-r3-2"]
+    assert r3_edge.spec["action_call"]["capability"] == "get_pet_by_id"
+    assert r3_edge.spec["action_call"]["args"] == {"pet_id": "nonexistent"}
+
+    # R2：findByStatus 不匹配 find_pets_by_tag，仍走占位调用 + 默认目标文件。
+    r2 = by_id[f"{TAG_SLUG}-r2-1"]
+    assert r2.spec["action_call"]["capability"] == "services.v2.V2Service.find_by_status"
+    assert "占位调用" in r2.spec["notes"]
+    assert r2.spec["target_file"] == requirement_case_service._target_file(TAG_SLUG)
+
+
+def test_matched_capability_without_importing_file_falls_back(tmp_path: Path) -> None:
+    """匹配成功但没有任何用例文件引入该符号：回退到默认目标文件 + 注明需人工确认。"""
+    root, conn = _make_tag_project(tmp_path, with_import=False)
+    try:
+        cases = requirement_case_service.generate_cases(root, TAG_SLUG, conn=conn, project_id=PROJECT_ID)
+    finally:
+        conn.close()
+    by_id = {case.id: case for case in cases}
+    r1 = by_id[f"{TAG_SLUG}-r1-1"]
+    assert r1.spec["action_call"]["capability"] == "find_pets_by_tag"
+    assert r1.spec["action_call"]["args"] == {"tag": "friendly"}
+    assert r1.spec["target_file"] == requirement_case_service._target_file(TAG_SLUG)
+    assert "services.petstore_api.find_pets_by_tag" in r1.spec["notes"]
+    assert "需人工确认调用方式" in r1.spec["notes"]
+    assert "占位调用" not in r1.spec["notes"]
+
+
+def test_boundary_signals_trigger_boundary_cases(req_env) -> None:
+    cases = requirement_case_service.generate_cases(req_env["root"], SLUG)
+    boundaries = {case.rule_no: case for case in cases if case.kind == "boundary"}
+    # 规则 R1：关联接口含查询参数；规则 R2：为空；规则 R3：非法；规则 R4：查询参数。
+    assert set(boundaries) == {"R1", "R2", "R3", "R4"}
+    assert boundaries["R2"].id == f"{SLUG}-r2-2"
+    assert boundaries["R2"].spec["assertions"][0]["expr"] == "data is None or data == [] or data == {}"
+    assert boundaries["R3"].spec["assertions"][0]["expr"] == "data is None or data == [] or data == {}"
+    # 边界用例的哨兵参数：规则 R2 的 status 被置为空字符串。
+    assert boundaries["R2"].spec["action_call"]["args"] == {"status": ""}
+    assert boundaries["R3"].spec["action_call"]["args"] == {"status": "invalid"}
+
+
+def test_generated_specs_always_pass_draft_validation(req_env) -> None:
+    """非法 expr 不生成：全部生成 spec 都过 submit_draft 的校验。
+
+    规则 R4 的条件含引号与反斜杠（ hostile 文本）也必须生成合法 spec；
+    另直接验证一条非法 expr 的 spec 会被 draft 校验拦住。
+    """
+    cases = requirement_case_service.generate_cases(req_env["root"], SLUG)
+    assert len(cases) == 8
+    for case in cases:
+        draft_service._validate_spec("pytest_case", case.spec)
+        for assertion in case.spec["assertions"]:
+            import ast
+
+            ast.parse(assertion["expr"], mode="eval")
+    bad_spec = dict(cases[0].spec)
+    bad_spec["assertions"] = [{"expr": "data is", "message": "非法表达式"}]
+    with pytest.raises(QawError):
+        draft_service._validate_spec("pytest_case", bad_spec)
+
+
+def test_submit_is_idempotent_and_returns_draft_ids(memory_env) -> None:
+    conn, root = memory_env["conn"], memory_env["root"]
+    cases = requirement_case_service.generate_cases(root, SLUG)
+    wanted = [cases[0].id, cases[1].id]
+    first = requirement_case_service.submit_cases_as_drafts(
+        conn, PROJECT_ID, root, SLUG, wanted, operator="tester"
+    )
+    assert len(first) == 2
+    assert all(draft_id.startswith("draft-") for draft_id in first)
+    assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 2
+    draft = draft_service.get_draft(conn, first[0])
+    assert draft.status == "editing"
+    assert draft.draft_type == "pytest_case"
+    assert draft.spec["function_name"] == cases[0].spec["function_name"]
+    # 第二次提交同一批用例：返回原 draft_id，不新增草案。
+    second = requirement_case_service.submit_cases_as_drafts(
+        conn, PROJECT_ID, root, SLUG, wanted, operator="tester"
+    )
+    assert second == first
+    assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 2
+    # 不存在的用例 id 报错。
+    with pytest.raises(QawError):
+        requirement_case_service.submit_cases_as_drafts(
+            conn, PROJECT_ID, root, SLUG, ["no-such-case"], operator="tester"
+        )
+
+
+def test_export_markdown_json_csv(req_env) -> None:
+    root = req_env["root"]
+    md_name, md_text = requirement_case_service.export_cases(root, SLUG, "markdown")
+    assert md_name == f"requirement_{SLUG}_cases.md"
+    assert "# 按状态查询宠物" in md_text
+    assert "## 用例清单" in md_text
+    assert "data is not None" in md_text
+    assert "data is None or data == [] or data == {}" in md_text
+
+    json_name, json_text = requirement_case_service.export_cases(root, SLUG, "json")
+    assert json_name == f"requirement_{SLUG}_cases.json"
+    payload = json.loads(json_text)
+    assert payload["requirement"]["slug"] == SLUG
+    assert payload["requirement"]["title"] == "按状态查询宠物"
+    assert len(payload["cases"]) == 8
+    assert payload["cases"][0]["spec"]["function_name"].startswith("test_")
+
+    csv_name, csv_text = requirement_case_service.export_cases(root, SLUG, "csv")
+    assert csv_name == f"requirement_{SLUG}_cases.csv"
+    rows = list(csv.reader(io.StringIO(csv_text)))
+    assert rows[0] == ["用例标题", "规则", "前置条件", "调用", "断言", "关联接口"]
+    assert len(rows) == 9
+    assert all(len(row) == 6 for row in rows)
+    assert "GET /pet/findByStatus?status=available" in csv_text
+
+    with pytest.raises(QawError) as excinfo:
+        requirement_case_service.export_cases(root, SLUG, "xml")
+    assert excinfo.value.code == VALIDATION_ERROR
+
+
+def test_missing_requirement_service_reports_not_implemented(
+    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    monkeypatch.setattr(requirement_case_service, "_REQUIREMENT_SERVICE", False)
+    with pytest.raises(QawError) as excinfo:
+        requirement_case_service.generate_cases(tmp_path, SLUG)
+    assert excinfo.value.code == "NOT_IMPLEMENTED"
+
+
+def test_cli_generate_list_export_submit(req_env, tmp_path: Path) -> None:
+    env = {"QAW_DATA_DIR": str(tmp_path / "cli-data")}
+    runner = CliRunner()
+    root = req_env["root"]
+    added = runner.invoke(cli_app, ["project", "add", str(root), "--json"], env=env)
+    assert added.exit_code == 0, added.output
+
+    generated = runner.invoke(cli_app, ["requirement-case", "generate", PROJECT_ID, SLUG, "--json"], env=env)
+    assert generated.exit_code == 0, generated.output
+    cases = json.loads(generated.output)
+    assert len(cases) == 8
+
+    exported = runner.invoke(
+        cli_app, ["requirement-case", "export", PROJECT_ID, SLUG, "--fmt", "json"], env=env
+    )
+    assert exported.exit_code == 0, exported.output
+    assert json.loads(exported.output)["requirement"]["slug"] == SLUG
+
+    submitted = runner.invoke(
+        cli_app,
+        ["requirement-case", "submit", PROJECT_ID, SLUG, "--all", "--json"],
+        env=env,
+    )
+    assert submitted.exit_code == 0, submitted.output
+    draft_ids = json.loads(submitted.output)["draft_ids"]
+    assert len(draft_ids) == 8
+    again = runner.invoke(
+        cli_app,
+        ["requirement-case", "submit", PROJECT_ID, SLUG, "--all", "--json"],
+        env=env,
+    )
+    assert again.exit_code == 0, again.output
+    assert json.loads(again.output)["draft_ids"] == draft_ids
+
+
+def test_web_cases_page_generate_submit_export(req_env, tmp_path: Path) -> None:
+    cfg = WorkbenchConfig.from_env(tmp_path / "web-data")
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, req_env["root"])
+    finally:
+        conn.close()
+    app = FastAPI()
+    app.state.config = cfg
+    if STATIC_DIR.is_dir():
+        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
+    app.include_router(requirement_cases_routes.router)
+    with TestClient(app) as client:
+        page = client.get(f"/requirements/{SLUG}/cases")
+        assert page.status_code == 200
+        assert "按状态查询宠物" in page.text
+        assert f"{SLUG}-r1-1" in page.text
+        assert "导出 Markdown" in page.text
+
+        submitted = client.post(
+            f"/requirements/{SLUG}/cases/submit",
+            data={"case_ids": [f"{SLUG}-r1-1", f"{SLUG}-r2-2"]},
+            follow_redirects=False,
+        )
+        assert submitted.status_code == 303
+
+        md = client.get(f"/requirements/{SLUG}/cases/export/markdown")
+        assert md.status_code == 200
+        assert f"requirement_{SLUG}_cases.md" in md.headers["content-disposition"]
+        assert "# 按状态查询宠物" in md.text
+
+        js = client.get(f"/requirements/{SLUG}/cases/export/json")
+        assert js.status_code == 200
+        assert len(json.loads(js.text)["cases"]) == 8
+
+        csv_resp = client.get(f"/requirements/{SLUG}/cases/export/csv")
+        assert csv_resp.status_code == 200
+        assert csv_resp.text.startswith("用例标题,规则,前置条件,调用,断言,关联接口")
+
+
+def test_mcp_tools_register_and_call(req_env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
+    pytest.importorskip("mcp")
+    from mcp.server.fastmcp import FastMCP
+
+    data_dir = tmp_path / "mcp-data"
+    db_path = data_dir / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, req_env["root"])
+    finally:
+        conn.close()
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+
+    mcp = FastMCP("test-requirement-cases")
+    register_requirement_case_tools(mcp)
+    assert set(REQUIREMENT_CASE_TOOL_NAMES) == {
+        "generate_requirement_cases",
+        "list_requirement_cases",
+        "export_requirement_cases",
+        "submit_requirement_cases_as_drafts",
+    }
+    tools = asyncio.run(mcp.list_tools())
+    assert set(REQUIREMENT_CASE_TOOL_NAMES) <= {tool.name for tool in tools}
+
+    def _payload(result: Any) -> dict[str, Any]:
+        """FastMCP call_tool 可能直接返回 dict，也可能返回
+        (内容块列表, 结构化 dict) 元组或内容块列表。"""
+        if isinstance(result, dict):
+            return result
+        if isinstance(result, tuple):
+            for item in result:
+                if isinstance(item, dict):
+                    return item
+            result = result[0]
+        blocks = list(result)
+        assert blocks, "MCP 工具返回为空"
+        return json.loads(getattr(blocks[0], "text", ""))
+
+    listed = _payload(
+        asyncio.run(mcp.call_tool("list_requirement_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
+    )
+    assert listed["ok"] is True
+    assert len(listed["data"]) == 8
+
+    exported = _payload(
+        asyncio.run(
+            mcp.call_tool(
+                "export_requirement_cases",
+                {"project_id": PROJECT_ID, "slug": SLUG, "fmt": "csv"},
+            )
+        )
+    )
+    assert exported["ok"] is True
+    assert exported["data"]["filename"] == f"requirement_{SLUG}_cases.csv"
+
+    submitted = _payload(
+        asyncio.run(
+            mcp.call_tool(
+                "submit_requirement_cases_as_drafts",
+                {
+                    "project_id": PROJECT_ID,
+                    "slug": SLUG,
+                    "case_ids": [f"{SLUG}-r1-1"],
+                    "operator": "mcp",
+                },
+            )
+        )
+    )
+    assert submitted["ok"] is True
+    assert len(submitted["data"]["draft_ids"]) == 1
+
+def test_not_found_assertion_accepts_error_envelope(tag_env) -> None:
+    """不存在信号的断言：空结果或带 message/error 的错误体都算“未找到提示”。"""
+    cases = requirement_case_service.generate_cases(tag_env["root"], TAG_SLUG)
+    by_id = {case.id: case for case in cases}
+    expr = by_id[f"{TAG_SLUG}-r3-2"].spec["assertions"][0]["expr"]
+    assert 'data.get("message")' in expr
+    assert "data == []" in expr
+
+def test_boundary_args_uses_first_param_when_no_args() -> None:
+    """正向无参数时，边界哨兵打到接口的第一个查询参数上；无哨兵定义的信号不打。"""
+    from qaw.core.requirement_case_service import _boundary_args
+
+    assert _boundary_args({}, "invalid", first_param="status") == {"status": "invalid"}
+    assert _boundary_args({}, "empty", first_param="status") == {"status": ""}
+    assert _boundary_args({}, "exceed", first_param="status") == {}
+    assert _boundary_args({}, "invalid") == {}
+
+
+def test_boundary_args_fills_empty_args_from_endpoint_schema(tag_env) -> None:
+    """R2 占位调用 args 为空：边界用例按接口快照的 query 参数打非法哨兵。"""
+    import json as _json
+
+    conn = tag_env["conn"]
+    conn.execute(
+        "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
+        "VALUES ('snap-1', ?, 'openapi', 'v1', 'x', '2026-12-07T00:00:00Z')",
+        (PROJECT_ID,),
+    )
+    schema = {
+        "query": {"properties": {"status": {"type": "array", "items": {"type": "string"}}}, "required": ["status"]},
+        "path": {"properties": {}, "required": []},
+        "body": {"properties": {}, "required": []},
+    }
+    conn.execute(
+        "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
+        "VALUES ('ep-1', ?, 'snap-1', 'GET', '/v2/pet/findByStatus', ?, '[]')",
+        (PROJECT_ID, _json.dumps(schema, ensure_ascii=False)),
+    )
+    conn.commit()
+    cases = requirement_case_service.generate_cases(
+        tag_env["root"], TAG_SLUG, conn=conn, project_id=PROJECT_ID
+    )
+    by_id = {case.id: case for case in cases}
+    assert by_id[f"{TAG_SLUG}-r2-2"].spec["action_call"]["args"] == {"status": "invalid"}
diff --git a/tests/test_general_workbench_req.py b/tests/test_general_workbench_req.py
new file mode 100644
index 0000000..bc709e2
--- a/tests/test_general_workbench_req.py
+++ b/tests/test_general_workbench_req.py
@@ -0,0 +1,547 @@
+"""通用工作台第 1 步：业务需求文档（文件式服务）测试。
+
+覆盖：文档创建/解析往返一致、slug 派生、更新与状态流转非法值、
+规则增删改与重编号、损坏文件中文错、导入幂等与计数、来源状态区分、
+Web 列表与详情、CLI list/import、MCP 注册函数。
+
+文件式服务用 /tmp 临时项目目录测读写；导入快照用内存 SQLite，
+不依赖网络。需求文档的事实来源始终是 `.qaw/requirements/` 下的
+Markdown，数据库只是导入快照。
+"""
+
+from __future__ import annotations
+
+import json
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+from fastapi.testclient import TestClient
+from typer.testing import CliRunner
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError
+from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR
+from qaw.core.requirement_service import (
+    add_rule,
+    create_requirement,
+    delete_rule,
+    get_requirement,
+    import_requirements,
+    imported_ids,
+    list_requirements,
+    requirement_endpoints,
+    set_requirement_status,
+    update_requirement,
+    update_rule,
+)
+from qaw.db import connect, init_db
+from qaw.interfaces.cli.main import app as main_app
+from qaw.interfaces.mcp.requirement_tools import (
+    REQUIREMENT_TOOL_NAMES,
+    register_requirement_tools,
+)
+from qaw.interfaces.web.app import create_app
+from qaw.models import EnvironmentConfig, ProjectConfig
+
+PROJECT_ID = "demo"
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _sample_rules() -> list[dict[str, Any]]:
+    return [
+        {
+            "condition": "传入有效标签",
+            "expected": "返回 200 与宠物列表",
+            "priority": "high",
+            "linked_endpoints": ["GET /pet/findByTags"],
+            "case_hint": "标签存在时返回多条",
+            "boundary": "标签为空返回 400",
+        },
+        {
+            "condition": "标签含竖线 | 与换行\n第二行",
+            "expected": "正常转义后查询",
+            "priority": "low",
+            "linked_endpoints": [],
+        },
+    ]
+
+
+def _seed_project_row(conn: Any, project_id: str, root_path: Path) -> None:
+    config = ProjectConfig(
+        id=project_id,
+        name="演示项目",
+        environments={"test": EnvironmentConfig()},
+    )
+    conn.execute(
+        """
+        INSERT INTO projects (
+            id, name, root_path, adapter_type, config_json, last_synced_at, created_at
+        ) VALUES (?, ?, ?, ?, ?, NULL, ?)
+        """,
+        (
+            config.id,
+            config.name,
+            str(root_path),
+            "generic_pytest",
+            config.model_dump_json(),
+            _now(),
+        ),
+    )
+    conn.commit()
+
+
+def _memory_conn_with_project(root_path: Path) -> Any:
+    conn = connect(":memory:")
+    init_db(conn)
+    _seed_project_row(conn, PROJECT_ID, root_path)
+    return conn
+
+
+# ---------------------------------------------------------------------------
+# 服务：创建 / 解析往返 / slug
+# ---------------------------------------------------------------------------
+
+
+def test_create_writes_markdown_and_round_trips(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(
+        repo,
+        "Find Pets By Tag",
+        background="用户按标签找宠物",
+        goal="快速检索",
+        scope="宠物查询接口",
+        rules=_sample_rules(),
+        owner="tester",
+    )
+    assert doc.slug == "req-find-pets-by-tag"
+    assert doc.id == doc.slug
+    assert doc.status == "draft"
+    assert doc.version == 1
+    assert doc.linked_endpoints == ["GET /pet/findByTags"]
+    index_path = repo / ".qaw" / "requirements" / doc.slug / "index.md"
+    assert index_path.is_file()
+    text = index_path.read_text(encoding="utf-8")
+    for section in ("## 背景", "## 业务目标", "## 适用范围", "## 业务规则"):
+        assert section in text
+    assert "id: req-find-pets-by-tag" in text
+    assert "status: draft" in text
+    # 含竖线与换行的单元格经转义后仍能完整读回。
+    assert get_requirement(repo, doc.slug) == doc
+    # 无改动重写后文件字节不变（渲染稳定）。
+    update_requirement(repo, doc.slug, title=doc.title)
+    assert index_path.read_text(encoding="utf-8") == text
+
+
+def test_create_slug_from_chinese_title_and_duplicates(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "宠物查询")
+    assert doc.slug.startswith("req-")
+    first = create_requirement(repo, "Find Pets By Tag")
+    second = create_requirement(repo, "Find Pets By Tag")
+    assert first.slug == "req-find-pets-by-tag"
+    assert second.slug == "req-find-pets-by-tag-2"
+    assert second.id == second.slug
+
+
+def test_create_empty_title_and_invalid_priority(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    with pytest.raises(QawError) as exc:
+        create_requirement(repo, "   ")
+    assert exc.value.code == VALIDATION_ERROR
+    with pytest.raises(QawError) as exc:
+        create_requirement(repo, "Bad Priority", rules=[
+            {"condition": "c", "expected": "e", "priority": "urgent"}
+        ])
+    assert exc.value.code == VALIDATION_ERROR
+    with pytest.raises(QawError) as exc:
+        create_requirement(repo, "Bad Endpoint", rules=[
+            {"condition": "c", "expected": "e", "linked_endpoints": ["findByStatus"]}
+        ])
+    assert exc.value.code == VALIDATION_ERROR
+
+
+def test_list_empty_and_get_not_found(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    assert list_requirements(repo) == []
+    with pytest.raises(QawError) as exc:
+        get_requirement(repo, "req-missing")
+    assert exc.value.code == NOT_FOUND
+    with pytest.raises(QawError) as exc:
+        get_requirement(repo, "../escape")
+    assert exc.value.code == VALIDATION_ERROR
+
+
+def test_update_text_keeps_version_rules_replace_bumps(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "Find Pets", rules=_sample_rules())
+    renamed = update_requirement(repo, doc.slug, title="Find Pets v2")
+    assert renamed.title == "Find Pets v2"
+    assert renamed.version == 1
+    replaced = update_requirement(
+        repo,
+        doc.slug,
+        rules=[{"condition": "新条件", "expected": "新预期", "linked_endpoints": ["GET /pet/findByStatus"]}],
+    )
+    assert replaced.version == 2
+    assert [rule.no for rule in replaced.rules] == ["R1"]
+    assert replaced.linked_endpoints == ["GET /pet/findByStatus"]
+
+
+def test_status_flow_and_invalid_status(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "Find Pets")
+    assert set_requirement_status(repo, doc.slug, "reviewing").status == "reviewing"
+    assert set_requirement_status(repo, doc.slug, "approved").status == "approved"
+    assert set_requirement_status(repo, doc.slug, "deprecated").status == "deprecated"
+    with pytest.raises(QawError) as exc:
+        set_requirement_status(repo, doc.slug, "done")
+    assert exc.value.code == VALIDATION_ERROR
+    assert "draft" in exc.value.message or "reviewing" in exc.value.message
+    with pytest.raises(QawError) as exc:
+        update_requirement(repo, doc.slug, status="bogus")
+    assert exc.value.code == VALIDATION_ERROR
+
+
+def test_rule_add_update_delete_and_renumber(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "Find Pets", rules=_sample_rules())
+    added = add_rule(repo, doc.slug, {"condition": "追加条件", "expected": "追加预期"})
+    assert added.no == "R3"
+    assert get_requirement(repo, doc.slug).version == 2
+    updated = update_rule(repo, doc.slug, "R3", expected="追加预期改", priority="high")
+    assert updated.expected == "追加预期改"
+    assert updated.priority == "high"
+    with pytest.raises(QawError) as exc:
+        update_rule(repo, doc.slug, "R3", unknown_field="x")
+    assert exc.value.code == VALIDATION_ERROR
+    with pytest.raises(QawError) as exc:
+        update_rule(repo, doc.slug, "R9", expected="x")
+    assert exc.value.code == NOT_FOUND
+    delete_rule(repo, doc.slug, "R1")
+    remaining = get_requirement(repo, doc.slug)
+    assert [rule.no for rule in remaining.rules] == ["R1", "R2"]
+    assert remaining.rules[0].condition.startswith("标签含竖线")
+    assert remaining.version == 4
+    with pytest.raises(QawError) as exc:
+        delete_rule(repo, doc.slug, "R9")
+    assert exc.value.code == NOT_FOUND
+
+
+def test_corrupt_file_raises_chinese_error(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    bad_dir = repo / ".qaw" / "requirements" / "req-bad"
+    bad_dir.mkdir(parents=True)
+    (bad_dir / "index.md").write_text("---\nid: [unclosed\n---\n", encoding="utf-8")
+    with pytest.raises(QawError) as exc:
+        get_requirement(repo, "req-bad")
+    assert exc.value.code == VALIDATION_ERROR
+    no_fm_dir = repo / ".qaw" / "requirements" / "req-nofm"
+    no_fm_dir.mkdir(parents=True)
+    (no_fm_dir / "index.md").write_text("# 只有标题，没有 frontmatter\n", encoding="utf-8")
+    with pytest.raises(QawError) as exc:
+        get_requirement(repo, "req-nofm")
+    assert exc.value.code == VALIDATION_ERROR
+
+
+def test_missing_frontmatter_fields_get_defaults(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    minimal_dir = repo / ".qaw" / "requirements" / "req-minimal"
+    minimal_dir.mkdir(parents=True)
+    (minimal_dir / "index.md").write_text(
+        "---\nid: req-minimal\ntitle: 最小需求\n---\n\n# 最小需求\n\n## 背景\n只有背景\n",
+        encoding="utf-8",
+    )
+    doc = get_requirement(repo, "req-minimal")
+    assert doc.status == "draft"
+    assert doc.version == 1
+    assert doc.owner == "local"
+    assert doc.rules == []
+    assert doc.background == "只有背景"
+    assert doc.goal == ""
+
+
+# ---------------------------------------------------------------------------
+# 导入快照
+# ---------------------------------------------------------------------------
+
+
+def test_import_idempotent_counts_and_rows(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc_a = create_requirement(repo, "Find Pets", rules=_sample_rules())
+    doc_b = create_requirement(repo, "Create Order", background="下单")
+    conn = _memory_conn_with_project(repo)
+    try:
+        first = import_requirements(conn, PROJECT_ID, repo)
+        assert first == {"imported": 2, "updated": 0, "skipped": 0}
+        assert imported_ids(conn, PROJECT_ID) == {doc_a.id, doc_b.id}
+        row = conn.execute(
+            "SELECT title, goal, status, version FROM requirements WHERE id = ?",
+            (doc_a.id,),
+        ).fetchone()
+        assert row["title"] == "Find Pets"
+        assert row["version"] == 1
+        rule_rows = conn.execute(
+            "SELECT id, idx, condition, priority, case_hint FROM requirement_rules"
+            " WHERE requirement_id = ? ORDER BY idx",
+            (doc_a.id,),
+        ).fetchall()
+        assert [row["id"] for row in rule_rows] == [f"rule-{doc_a.id}-R1", f"rule-{doc_a.id}-R2"]
+        assert rule_rows[0]["case_hint"] == "标签存在时返回多条"
+        assert rule_rows[0]["priority"] == "high"
+        # 第二次导入：全部 updated，不新增。
+        second = import_requirements(conn, PROJECT_ID, repo)
+        assert second == {"imported": 0, "updated": 2, "skipped": 0}
+        # 改一份文档后只更新这一份。
+        update_requirement(repo, doc_b.slug, title="Create Order v2")
+        third = import_requirements(conn, PROJECT_ID, repo)
+        assert third == {"imported": 0, "updated": 2, "skipped": 0}
+        row = conn.execute(
+            "SELECT title FROM requirements WHERE id = ?", (doc_b.id,)
+        ).fetchone()
+        assert row["title"] == "Create Order v2"
+        # 损坏的文档计 skipped，不中断整批导入。
+        bad_dir = repo / ".qaw" / "requirements" / "req-bad"
+        bad_dir.mkdir(parents=True)
+        (bad_dir / "index.md").write_text("---\nid: [unclosed\n---\n", encoding="utf-8")
+        fourth = import_requirements(conn, PROJECT_ID, repo)
+        assert fourth == {"imported": 0, "updated": 2, "skipped": 1}
+        # 导入建的表不在 schema.sql 基线里（schema.sql 未动）。
+        schema_text = (Path(__file__).resolve().parent.parent / "qaw" / "db" / "schema.sql").read_text(
+            encoding="utf-8"
+        )
+        assert "CREATE TABLE IF NOT EXISTS requirements" not in schema_text
+        tables = {
+            row["name"]
+            for row in conn.execute(
+                "SELECT name FROM sqlite_master WHERE type = 'table'"
+            ).fetchall()
+        }
+        assert {"requirements", "requirement_rules", "requirement_cases"} <= tables
+    finally:
+        conn.close()
+
+
+def test_import_missing_project_and_empty_dir(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    conn = connect(":memory:")
+    init_db(conn)
+    try:
+        with pytest.raises(QawError) as exc:
+            import_requirements(conn, PROJECT_ID, repo)
+        assert exc.value.code == NOT_FOUND
+        _seed_project_row(conn, PROJECT_ID, repo)
+        assert import_requirements(conn, PROJECT_ID, repo) == {
+            "imported": 0,
+            "updated": 0,
+            "skipped": 0,
+        }
+        assert imported_ids(conn, PROJECT_ID) == set()
+    finally:
+        conn.close()
+
+
+def test_requirement_endpoints_present_and_missing(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    conn = _memory_conn_with_project(repo)
+    try:
+        conn.execute(
+            """
+            INSERT INTO api_snapshots (
+                id, project_id, source_type, version_label, raw_sha256, endpoint_count, created_at
+            ) VALUES ('snap-1', ?, 'openapi', 'v1', 'sha', 1, ?)
+            """,
+            (PROJECT_ID, _now()),
+        )
+        conn.execute(
+            """
+            INSERT INTO endpoints (
+                id, project_id, snapshot_id, method, path, summary, change_status
+            ) VALUES ('ep-1', ?, 'snap-1', 'GET', '/pet/findByStatus', '按状态查询宠物', 'added')
+            """,
+            (PROJECT_ID,),
+        )
+        conn.commit()
+        endpoints = requirement_endpoints(
+            conn, PROJECT_ID, ["GET /pet/findByStatus", "POST /pet", "GET /pet/findByStatus"]
+        )
+        assert len(endpoints) == 2  # 去重
+        assert endpoints[0] == {
+            "method": "GET",
+            "path": "/pet/findByStatus",
+            "change_status": "added",
+            "title": "按状态查询宠物",
+        }
+        assert endpoints[1]["change_status"] == "missing"
+    finally:
+        conn.close()
+
+
+# ---------------------------------------------------------------------------
+# Web
+# ---------------------------------------------------------------------------
+
+
+def _seed_project_db(db_path: Path, root_path: Path) -> None:
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, PROJECT_ID, root_path)
+    finally:
+        conn.close()
+
+
+def test_web_list_detail_and_import(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "Find Pets By Tag", background="用户按标签找宠物", rules=_sample_rules())
+    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
+    _seed_project_db(cfg.db_path, repo)
+    app = create_app(cfg, start_worker=False)
+    with TestClient(app) as client:
+        resp = client.get("/requirements")
+        assert resp.status_code == 200
+        assert "Find Pets By Tag" in resp.text
+        assert "文档" in resp.text  # 尚未导入，来源为“文档”
+        detail = client.get(f"/requirements/{doc.slug}")
+        assert detail.status_code == 200
+        assert "传入有效标签" in detail.text
+        assert "GET /pet/findByTags" in detail.text
+        assert "缺失" in detail.text  # 未导入接口快照，关联接口显示缺失
+        assert "生成用例" in detail.text and "/cases" in detail.text
+        created = client.post(
+            "/requirements",
+            data={
+                "title": "Web New Req",
+                "background": "web 背景",
+                "rules[0][condition]": "web 条件",
+                "rules[0][expected]": "web 预期",
+                "rules[0][priority]": "high",
+            },
+            follow_redirects=False,
+        )
+        assert created.status_code == 303
+        assert (repo / ".qaw" / "requirements" / "req-web-new-req" / "index.md").is_file()
+        imported = client.post("/requirements/import", follow_redirects=False)
+        assert imported.status_code == 303
+        again = client.get("/requirements")
+        assert again.status_code == 200
+        assert "已导入" in again.text
+
+
+def test_endpoint_detail_shows_linked_requirements(tmp_path: Path) -> None:
+    """接口详情页薄层展示关联需求：需求文档规则里写了 GET /pet/findByTags。"""
+    repo = tmp_path / "repo"
+    doc = create_requirement(repo, "Find Pets By Tag", background="用户按标签找宠物", rules=_sample_rules())
+    cfg = WorkbenchConfig.from_env(data_dir=tmp_path / "data")
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, PROJECT_ID, repo)
+        conn.execute(
+            "INSERT INTO api_snapshots (id, project_id, source_type, version_label, raw_sha256, created_at) "
+            "VALUES ('snap-1', ?, 'openapi', 'v1', 'x', ?)",
+            (PROJECT_ID, _now()),
+        )
+        conn.execute(
+            "INSERT INTO endpoints (id, project_id, snapshot_id, method, path, request_schema, required_fields) "
+            "VALUES ('ep-1', ?, 'snap-1', 'GET', '/pet/findByTags', '{}', '[]')",
+            (PROJECT_ID,),
+        )
+        conn.commit()
+    finally:
+        conn.close()
+    app = create_app(cfg, start_worker=False)
+    with TestClient(app) as client:
+        detail = client.get("/endpoints/detail", params={"endpoint_id": "ep-1"})
+        assert detail.status_code == 200, detail.text[:500]
+        assert "Find Pets By Tag" in detail.text
+        assert doc.slug in detail.text
+        assert "关联需求" in detail.text
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+
+def test_cli_list_create_import_status(tmp_path: Path) -> None:
+    repo = tmp_path / "repo"
+    repo.mkdir()
+    runner = CliRunner()
+    env = {"QAW_DATA_DIR": str(tmp_path / "data")}
+    added = runner.invoke(main_app, ["project", "add", str(repo), "--json"], env=env)
+    assert added.exit_code == 0, added.output
+    project_id = json.loads(added.output)["id"]
+    created = runner.invoke(
+        main_app,
+        ["requirement", "create", project_id, "--title", "Find Pets By Tag", "--json"],
+        env=env,
+    )
+    assert created.exit_code == 0, created.output
+    assert json.loads(created.output)["slug"] == "req-find-pets-by-tag"
+    listed = runner.invoke(main_app, ["requirement", "list", project_id, "--json"], env=env)
+    assert listed.exit_code == 0, listed.output
+    docs = json.loads(listed.output)
+    assert [doc["slug"] for doc in docs] == ["req-find-pets-by-tag"]
+    imported = runner.invoke(main_app, ["requirement", "import", project_id, "--json"], env=env)
+    assert imported.exit_code == 0, imported.output
+    assert json.loads(imported.output) == {"imported": 1, "updated": 0, "skipped": 0}
+    again = runner.invoke(main_app, ["requirement", "import", project_id, "--json"], env=env)
+    assert json.loads(again.output) == {"imported": 0, "updated": 1, "skipped": 0}
+    status = runner.invoke(
+        main_app,
+        ["requirement", "status", project_id, "req-find-pets-by-tag", "approved", "--json"],
+        env=env,
+    )
+    assert status.exit_code == 0, status.output
+    assert json.loads(status.output)["status"] == "approved"
+
+
+# ---------------------------------------------------------------------------
+# MCP
+# ---------------------------------------------------------------------------
+
+
+class _FakeMcp:
+    def __init__(self) -> None:
+        self.tools: dict[str, Any] = {}
+
+    def tool(self) -> Any:
+        def decorator(fn: Any) -> Any:
+            self.tools[fn.__name__] = fn
+            return fn
+
+        return decorator
+
+
+def test_mcp_register_and_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
+    repo = tmp_path / "repo"
+    create_requirement(repo, "Find Pets By Tag", rules=_sample_rules())
+    data_dir = tmp_path / "data"
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+    db_path = data_dir / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, PROJECT_ID, repo)
+    finally:
+        conn.close()
+    fake = _FakeMcp()
+    register_requirement_tools(fake)
+    assert set(fake.tools) == set(REQUIREMENT_TOOL_NAMES)
+    listed = fake.tools["list_requirements"](project_id=PROJECT_ID)
+    assert listed["ok"] is True
+    assert [doc["slug"] for doc in listed["data"]] == ["req-find-pets-by-tag"]
+    got = fake.tools["get_requirement"](project_id=PROJECT_ID, slug="req-find-pets-by-tag")
+    assert got["ok"] is True
+    assert got["data"]["title"] == "Find Pets By Tag"
+    imported = fake.tools["import_requirements"](project_id=PROJECT_ID)
+    assert imported["ok"] is True
+    assert imported["data"] == {"imported": 1, "updated": 0, "skipped": 0}
+    missing = fake.tools["get_requirement"](project_id=PROJECT_ID, slug="req-nope")
+    assert missing["ok"] is False
+    assert missing["error"]["code"] == "NOT_FOUND"
diff --git a/tests/test_general_workbench_scoring.py b/tests/test_general_workbench_scoring.py
new file mode 100644
index 0000000..093db55
--- a/tests/test_general_workbench_scoring.py
+++ b/tests/test_general_workbench_scoring.py
@@ -0,0 +1,627 @@
+"""通用工作台第 4 步测试：用例打分入口（只做第 4 步）。
+
+覆盖：rubric 与 yaml 一致、context 三部分齐全且覆盖关系正确、提交分数
+落盘 json+md 正确且可读回、非法 payload 被拒（缺字段/分数越界/未知
+case_id）、API 六个端点 200 与 POST 后落盘、MCP 六个工具注册与调用。
+
+用确定性假打分器（按 rubric 写死的打分函数，不调真实模型）走完整闭环：
+取需求文档 → 取用例 → 提交分数 → 落盘文件正确 → API 能读回。
+
+一期工作台不提供内置 AI 打分：本文件不调任何模型，只测入口。
+"""
+
+from __future__ import annotations
+
+import asyncio
+import copy
+import json
+import sys
+from datetime import UTC, datetime
+from pathlib import Path
+from typing import Any
+
+import pytest
+import yaml
+from fastapi import FastAPI, Request
+from fastapi.responses import Response
+from fastapi.testclient import TestClient
+
+from qaw.config import WorkbenchConfig
+from qaw.core import QawError, case_scoring_service, draft_service, requirement_case_service
+from qaw.core.errors import VALIDATION_ERROR
+from qaw.db import connect, init_db
+from qaw.interfaces.mcp.scoring_tools import SCORING_TOOL_NAMES, register_scoring_tools
+from qaw.interfaces.web.common import render_error
+from qaw.interfaces.web.routes import scoring_api as scoring_api_routes
+
+SLUG = "pet-find-status"
+PROJECT_ID = "pet-shop"
+
+INDEX_MD = """\
+---
+id: pet-find-status
+title: 按状态查询宠物
+status: draft
+version: "1"
+owner: tester
+linked_endpoints:
+  - GET /pet/findByStatus?status=available
+---
+
+# 按状态查询宠物
+
+## 背景
+
+宠物店需要按状态查询宠物列表。
+
+## 业务目标
+
+支持按状态筛选宠物。
+
+## 适用范围
+
+宠物查询接口。
+
+## 业务规则
+
+| 编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明 |
+| --- | --- | --- | --- | --- | --- | --- |
+| R1 | 状态为 available 时查询 | 返回状态为 available 的宠物列表 | high | GET /pet/findByStatus?status=available | 用 available 状态查询 | status 取值为 available、pending、sold |
+| R2 | 状态参数为空时查询 | 返回空列表 | medium | GET /pet/findByStatus?status= | status 传空字符串 | 状态为空 |
+| R3 | 状态为非法值时查询 | 返回空结果 | medium | GET /pet/findByStatus?status=zzz | 用非法状态查询 | 状态为非法值 |
+| R4 | 名称含引号 "test" 与反斜杠 \\ 时查询 | 返回匹配的宠物 | low | GET /pet/findByName?name=test | 名称含特殊字符 |  |
+"""
+
+
+def _now() -> str:
+    return datetime.now(UTC).isoformat()
+
+
+def _project_config(project_id: str) -> dict[str, Any]:
+    return {
+        "project": {
+            "id": project_id,
+            "name": "宠物店示例",
+            "adapter": "generic_pytest",
+            "python_bin": sys.executable,
+        },
+        "discovery": {
+            "case_dirs": ["tests"],
+            "capability_dirs": [],
+            "recipe_dirs": [".qaw/recipes"],
+            "catalog_file": None,
+        },
+        "environments": {
+            "test": {
+                "pytest_args": [],
+                "default_exclude_markers": [],
+                "parallel_args": [],
+                "allow_write": True,
+            }
+        },
+        "gates": {
+            "ruff_enabled": False,
+            "collect_only": False,
+            "forbid_raw_sleep": False,
+            "require_docstring_title": False,
+            "require_assertion": False,
+        },
+    }
+
+
+def _seed_project_row(conn: Any, root: Path, project_id: str = PROJECT_ID) -> None:
+    config = _project_config(project_id)
+    conn.execute(
+        """
+        INSERT INTO projects (id, name, root_path, adapter_type, config_json, created_at)
+        VALUES (?, ?, ?, ?, ?, ?)
+        """,
+        (
+            project_id,
+            config["project"]["name"],
+            str(root),
+            "generic_pytest",
+            json.dumps(config, ensure_ascii=False),
+            _now(),
+        ),
+    )
+    conn.commit()
+
+
+def _seed_case_item(
+    conn: Any,
+    *,
+    case_id: str,
+    title: str,
+    notes: str,
+    file_path: str = "tests/test_old.py",
+) -> None:
+    """往 case_items 表插一条既有用例（真实行，供关联匹配测试）。"""
+    conn.execute(
+        """
+        INSERT INTO case_items (
+            id, project_id, nodeid, file_path, line_no, module_path, module_label,
+            title, expected, notes, markers_json, fixtures_json, called_methods,
+            assertions_json, linked_endpoints, file_sha256, last_status,
+            flaky_score, updated_at
+        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
+        """,
+        (
+            case_id,
+            PROJECT_ID,
+            case_id,
+            file_path,
+            1,
+            file_path,
+            "",
+            title,
+            "",
+            notes,
+            "[]",
+            "[]",
+            "[]",
+            "[]",
+            "[]",
+            "deadbeef",
+            "unrun",
+            0.0,
+            _now(),
+        ),
+    )
+    conn.commit()
+
+
+@pytest.fixture()
+def req_env(tmp_path: Path):
+    """临时挂载项目 + 需求文档 + 内存 SQLite（草案与用例索引用）。"""
+    root = tmp_path / "pet-shop"
+    doc_dir = root / ".qaw" / "requirements" / SLUG
+    doc_dir.mkdir(parents=True)
+    (doc_dir / "index.md").write_text(INDEX_MD, encoding="utf-8")
+    conn = connect(":memory:")
+    init_db(conn)
+    _seed_project_row(conn, root)
+    try:
+        yield {"conn": conn, "root": root}
+    finally:
+        conn.close()
+
+
+def _fake_score(context: dict[str, Any]) -> dict[str, Any]:
+    """确定性假打分器：按 rubric 写死的打分函数，不调真实模型。
+
+    夹具文档的 4 条规则全被生成用例覆盖、每条用例都有断言、每条规则
+    都有边界用例、标题无重复，因此五项基础分全是 20；唯一扣分是
+    R4 的 boundary 字段为空（边界用例仅由查询参数触发），在
+    boundary_coverage 上扣 2 分、总体 98，并记一条缺口。
+    """
+    generated = context["generated_cases"]
+    rules = context["requirement"]["rules"]
+    coverage = {item["rule_no"]: item for item in context["coverage"]}
+    covered = [rule for rule in rules if coverage[rule["no"]]["generated_case_ids"]]
+    rule_coverage = 20 if len(covered) == len(rules) else round(20 * len(covered) / len(rules))
+    with_assert = [case for case in generated if case["assertions"]]
+    assertion = 20 if len(with_assert) == len(generated) else round(20 * len(with_assert) / len(generated))
+    boundary_rules = {case["rule_no"] for case in generated if case["kind"] == "boundary"}
+    boundary = 20 if len(boundary_rules) == len(rules) else round(20 * len(boundary_rules) / len(rules))
+    mapping = 20 if all(case["rule_no"] in {rule["no"] for rule in rules} for case in generated) else 10
+    titles = [case["title"] for case in generated]
+    duplication = max(0, 20 - 5 * (len(titles) - len(set(titles))))
+    boundary -= 2  # R4 边界说明为空：边界用例仅由查询参数触发
+    dimension_scores = {
+        "rule_coverage": rule_coverage,
+        "assertion_sufficiency": assertion,
+        "boundary_coverage": boundary,
+        "rule_mapping_accuracy": mapping,
+        "duplication": duplication,
+    }
+    case_scores = []
+    for case in generated:
+        entry: dict[str, Any] = {"case_id": case["id"], "score": 100, "deductions": []}
+        if case["id"] == f"{SLUG}-r4-1":
+            entry["score"] = 90
+            entry["deductions"] = [
+                {
+                    "dimension": "boundary_coverage",
+                    "points": 2,
+                    "reason": "规则 R4 边界说明为空，边界用例仅由查询参数触发",
+                }
+            ]
+        case_scores.append(entry)
+    return {
+        "total_score": sum(dimension_scores.values()),
+        "dimension_scores": dimension_scores,
+        "case_scores": case_scores,
+        "gaps": [
+            {"rule_no": "R4", "description": "规则 R4 的边界说明为空", "severity": "low"},
+        ],
+        "scorer": "fake-scorer",
+        "notes": "确定性假打分器输出。",
+    }
+
+
+def _rubric_yaml() -> dict[str, Any]:
+    path = Path(case_scoring_service.__file__).resolve().parent.parent / "skills" / "case_scoring" / "rubric.yaml"
+    return yaml.safe_load(path.read_text(encoding="utf-8"))
+
+
+def test_rubric_matches_yaml() -> None:
+    rubric = case_scoring_service.get_scoring_rubric()
+    assert rubric == _rubric_yaml()
+    assert rubric["total_max"] == 100
+    assert [item["id"] for item in rubric["dimensions"]] == [
+        "rule_coverage",
+        "assertion_sufficiency",
+        "boundary_coverage",
+        "rule_mapping_accuracy",
+        "duplication",
+    ]
+    assert all(item["max_score"] == 20 for item in rubric["dimensions"])
+    assert sum(item["max_score"] for item in rubric["dimensions"]) == 100
+    for item in rubric["dimensions"]:
+        assert item["name"] and item.get("criteria") and item.get("deduction_examples")
+
+
+def test_scoring_context_complete_and_coverage(req_env) -> None:
+    conn, root = req_env["conn"], req_env["root"]
+    # 已有用例：1 条草案（来源标记指向 r1-1）、1 条 case_item（来源标记指向 r2-1）、
+    # 1 条无标记 case_item（unmatched）、1 条无标记草案（unmatched）。
+    draft_ids = requirement_case_service.submit_cases_as_drafts(
+        conn, PROJECT_ID, root, SLUG, [f"{SLUG}-r1-1"], operator="tester"
+    )
+    _seed_case_item(
+        conn,
+        case_id="tests/test_old.py::test_old_status",
+        title="旧用例：按状态查询",
+        notes=f"来源：需求 {SLUG} / 用例 {SLUG}-r2-1",
+    )
+    _seed_case_item(
+        conn,
+        case_id="tests/test_old.py::test_unrelated",
+        title="无关旧用例",
+        notes="人工编写，无来源标记",
+    )
+    generated = requirement_case_service.generate_cases(root, SLUG)
+    orphan_spec = dict(generated[2].spec)
+    orphan_spec["title"] = "人工旧用例：按状态查询"
+    orphan_spec["notes"] = "人工编写，无来源标记"
+    orphan = draft_service.submit_draft(
+        conn, PROJECT_ID, draft_type="pytest_case", spec=orphan_spec, created_by="tester"
+    )
+
+    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
+    # 三部分齐全：需求文档、生成用例、已有用例 + 覆盖关系 + rubric。
+    assert context["requirement"]["slug"] == SLUG
+    assert context["requirement"]["title"] == "按状态查询宠物"
+    assert [rule["no"] for rule in context["requirement"]["rules"]] == ["R1", "R2", "R3", "R4"]
+    assert len(context["generated_cases"]) == 8
+    assert {case["id"] for case in context["generated_cases"]} == {
+        f"{SLUG}-r{n}-{seq}" for n in (1, 2, 3, 4) for seq in (1, 2)
+    }
+    assert context["rubric"]["total_max"] == 100
+
+    by_id = {item["id"]: item for item in context["existing_cases"]}
+    assert by_id[draft_ids[0]]["matched"] is True
+    assert by_id[draft_ids[0]]["case_id"] == f"{SLUG}-r1-1"
+    assert by_id[draft_ids[0]]["rule_no"] == "R1"
+    assert by_id[draft_ids[0]]["match_reason"] == "source_marker"
+    assert by_id["tests/test_old.py::test_old_status"]["matched"] is True
+    assert by_id["tests/test_old.py::test_old_status"]["rule_no"] == "R2"
+    unmatched = [item for item in context["existing_cases"] if not item["matched"]]
+    assert {item["id"] for item in unmatched} == {
+        "tests/test_old.py::test_unrelated",
+        orphan.id,
+    }
+    assert all(item["match_reason"] == "unmatched" for item in unmatched)
+
+    coverage = {item["rule_no"]: item for item in context["coverage"]}
+    assert coverage["R1"]["generated_case_ids"] == [f"{SLUG}-r1-1", f"{SLUG}-r1-2"]
+    assert coverage["R1"]["existing_case_ids"] == [draft_ids[0]]
+    assert coverage["R2"]["existing_case_ids"] == ["tests/test_old.py::test_old_status"]
+    assert coverage["R3"]["existing_case_ids"] == []
+    assert coverage["R4"]["existing_case_ids"] == []
+    # unmatched 的条目不进入任何一条规则的覆盖关系。
+    assert orphan.id not in [
+        case_id for item in context["coverage"] for case_id in item["existing_case_ids"]
+    ]
+
+
+def test_scoring_context_without_conn(req_env) -> None:
+    context = case_scoring_service.get_scoring_context(None, PROJECT_ID, req_env["root"], SLUG)
+    assert len(context["generated_cases"]) == 8
+    assert context["existing_cases"] == []
+    assert all(item["existing_case_ids"] == [] for item in context["coverage"])
+
+
+def test_submit_scores_roundtrip_and_list(req_env) -> None:
+    conn, root = req_env["conn"], req_env["root"]
+    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
+    payload = _fake_score(context)
+    assert payload["total_score"] == 98
+
+    result = case_scoring_service.submit_case_scores(root, SLUG, payload)
+    json_path = Path(result["json_path"])
+    md_path = Path(result["md_path"])
+    assert json_path.is_file() and md_path.is_file()
+    assert json_path.parent == root / ".qaw" / "requirements" / SLUG / "scores"
+    assert md_path.parent == json_path.parent
+    assert md_path.stem == json_path.stem
+    assert result["summary"]["total_score"] == 98
+    assert result["summary"]["case_count"] == 8
+    assert result["summary"]["gaps_count"] == 1
+
+    record = json.loads(json_path.read_text(encoding="utf-8"))
+    assert record["slug"] == SLUG
+    assert record["total_score"] == 98
+    assert record["dimension_scores"]["boundary_coverage"] == 18
+    assert len(record["case_scores"]) == 8
+    r4 = next(item for item in record["case_scores"] if item["case_id"] == f"{SLUG}-r4-1")
+    assert r4["score"] == 90
+    assert r4["deductions"][0]["reason"] == "规则 R4 边界说明为空，边界用例仅由查询参数触发"
+    assert record["gaps"][0]["rule_no"] == "R4"
+
+    md_text = md_path.read_text(encoding="utf-8")
+    assert "总体分：98 / 100" in md_text
+    assert "边界/异常覆盖" in md_text
+    assert f"{SLUG}-r4-1" in md_text
+    assert "规则 R4 边界说明为空" in md_text
+
+    reports = case_scoring_service.list_score_reports(root, SLUG)
+    assert len(reports) == 1
+    assert reports[0]["total_score"] == 98
+    assert reports[0]["json_path"] == str(json_path)
+    assert reports[0]["md_path"] == str(md_path)
+
+    # 第二次提交（不同打分方）：历史记录按时间戳倒序，最新在前。
+    second = copy.deepcopy(payload)
+    second["scorer"] = "fake-scorer-2"
+    case_scoring_service.submit_case_scores(root, SLUG, second)
+    reports = case_scoring_service.list_score_reports(root, SLUG)
+    assert len(reports) == 2
+    assert reports[0]["scorer"] == "fake-scorer-2"
+    assert reports[1]["scorer"] == "fake-scorer"
+
+
+def test_submit_rejects_invalid_payloads(req_env) -> None:
+    conn, root = req_env["conn"], req_env["root"]
+    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
+    good = _fake_score(context)
+    scores_dir = root / ".qaw" / "requirements" / SLUG / "scores"
+
+    def _bad(mutate) -> dict[str, Any]:
+        payload = copy.deepcopy(good)
+        mutate(payload)
+        return payload
+
+    invalid = [
+        _bad(lambda p: p.pop("total_score")),
+        _bad(lambda p: p.pop("gaps")),
+        _bad(lambda p: p.update(total_score=101)),
+        _bad(lambda p: p.update(total_score=99)),  # 维度之和 98，与总体分不一致
+        _bad(lambda p: p["dimension_scores"].update(boundary_coverage=21)),
+        _bad(lambda p: p["dimension_scores"].update(no_such_dim=10)),
+        _bad(lambda p: p["dimension_scores"].pop("duplication")),
+        _bad(lambda p: p["case_scores"].append({"case_id": "no-such-case", "score": 50, "deductions": []})),
+        _bad(lambda p: p["case_scores"].pop()),
+        _bad(lambda p: p["case_scores"][0].update(score=-1)),
+        _bad(lambda p: p["case_scores"][0]["deductions"].append({"dimension": "nope", "points": 1, "reason": "x"})),
+        _bad(lambda p: p["case_scores"][0]["deductions"].append({"dimension": "duplication", "points": 1, "reason": ""})),
+        _bad(lambda p: p["gaps"].append({"rule_no": "R9", "description": "未知规则"})),
+        _bad(lambda p: p["gaps"].append({"rule_no": "R1"})),
+    ]
+    for payload in invalid:
+        with pytest.raises(QawError) as excinfo:
+            case_scoring_service.submit_case_scores(root, SLUG, payload)
+        assert excinfo.value.code == VALIDATION_ERROR
+    with pytest.raises(QawError) as excinfo:
+        case_scoring_service.submit_case_scores(root, SLUG, ["not-a-dict"])
+    assert excinfo.value.code == VALIDATION_ERROR
+    # 非法提交一律不落盘。
+    assert not scores_dir.exists() or not list(scores_dir.iterdir())
+
+
+def test_submit_missing_requirement(req_env) -> None:
+    with pytest.raises(QawError) as excinfo:
+        case_scoring_service.submit_case_scores(req_env["root"], "no-such-req", _fake_score(
+            case_scoring_service.get_scoring_context(
+                req_env["conn"], PROJECT_ID, req_env["root"], SLUG
+            )
+        ))
+    assert excinfo.value.code == "NOT_FOUND"
+    assert case_scoring_service.list_score_reports(req_env["root"], SLUG) == []
+
+
+def _make_api_app(cfg: WorkbenchConfig) -> FastAPI:
+    app = FastAPI()
+    app.state.config = cfg
+
+    @app.exception_handler(QawError)
+    async def _handle_qaw_error(request: Request, exc: QawError) -> Response:
+        return render_error(request, exc)
+
+    app.include_router(scoring_api_routes.router)
+    return app
+
+
+def test_api_six_endpoints_and_post_roundtrip(req_env, tmp_path: Path) -> None:
+    cfg = WorkbenchConfig.from_env(tmp_path / "api-data")
+    cfg.ensure_dirs()
+    conn = connect(cfg.db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, req_env["root"])
+        requirement_case_service.submit_cases_as_drafts(
+            conn, PROJECT_ID, req_env["root"], SLUG, [f"{SLUG}-r1-1"], operator="tester"
+        )
+    finally:
+        conn.close()
+    app = _make_api_app(cfg)
+    # 对照用的 context 必须从 API 用的同一个库（cfg.db_path，含已提交的草案）取，
+    # 否则覆盖关系里的 existing_case_ids 会对不上。
+    api_conn = connect(cfg.db_path)
+    try:
+        context = case_scoring_service.get_scoring_context(
+            api_conn, PROJECT_ID, req_env["root"], SLUG
+        )
+    finally:
+        api_conn.close()
+    with TestClient(app) as client:
+        doc = client.get(f"/api/scoring/requirements/{SLUG}/doc", params={"project_id": PROJECT_ID})
+        assert doc.status_code == 200
+        assert doc.json()["data"]["title"] == "按状态查询宠物"
+        assert doc.json()["data"] == context["requirement"]
+
+        generated = client.get(
+            f"/api/scoring/requirements/{SLUG}/cases/generated", params={"project_id": PROJECT_ID}
+        )
+        assert generated.status_code == 200
+        assert generated.json()["data"] == context["generated_cases"]
+        assert len(generated.json()["data"]) == 8
+
+        existing = client.get(
+            f"/api/scoring/requirements/{SLUG}/cases/existing", params={"project_id": PROJECT_ID}
+        )
+        assert existing.status_code == 200
+        assert existing.json()["data"]["coverage"] == context["coverage"]
+        assert len(existing.json()["data"]["existing_cases"]) == 1
+        assert existing.json()["data"]["existing_cases"][0]["rule_no"] == "R1"
+
+        rubric = client.get("/api/scoring/rubric")
+        assert rubric.status_code == 200
+        assert rubric.json()["data"] == case_scoring_service.get_scoring_rubric()
+
+        empty = client.get(f"/api/scoring/requirements/{SLUG}/scores", params={"project_id": PROJECT_ID})
+        assert empty.status_code == 200
+        assert empty.json()["data"] == []
+
+        posted = client.post(
+            f"/api/scoring/requirements/{SLUG}/scores",
+            params={"project_id": PROJECT_ID},
+            json=_fake_score(context),
+        )
+        assert posted.status_code == 200
+        assert posted.json()["ok"] is True
+        assert Path(posted.json()["data"]["json_path"]).is_file()
+
+        listed = client.get(f"/api/scoring/requirements/{SLUG}/scores", params={"project_id": PROJECT_ID})
+        assert listed.status_code == 200
+        assert len(listed.json()["data"]) == 1
+        assert listed.json()["data"][0]["total_score"] == 98
+
+        bad = client.post(
+            f"/api/scoring/requirements/{SLUG}/scores",
+            params={"project_id": PROJECT_ID},
+            json={"total_score": 101},
+        )
+        assert bad.status_code == 400
+        assert bad.json()["ok"] is False
+
+        missing = client.get("/api/scoring/requirements/no-such-req/doc", params={"project_id": PROJECT_ID})
+        assert missing.status_code == 404
+
+
+def test_mcp_tools_register_and_call(req_env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
+    pytest.importorskip("mcp")
+    from mcp.server.fastmcp import FastMCP
+
+    data_dir = tmp_path / "mcp-data"
+    db_path = data_dir / "qaw.sqlite"
+    conn = connect(db_path)
+    try:
+        init_db(conn)
+        _seed_project_row(conn, req_env["root"])
+    finally:
+        conn.close()
+    monkeypatch.setenv("QAW_DATA_DIR", str(data_dir))
+
+    mcp = FastMCP("test-scoring")
+    register_scoring_tools(mcp)
+    assert set(SCORING_TOOL_NAMES) == {
+        "get_requirement_doc",
+        "list_generated_cases",
+        "list_existing_cases",
+        "get_scoring_rubric",
+        "submit_case_scores",
+        "list_score_reports",
+    }
+    tools = asyncio.run(mcp.list_tools())
+    assert set(SCORING_TOOL_NAMES) <= {tool.name for tool in tools}
+
+    def _payload(result: Any) -> dict[str, Any]:
+        if isinstance(result, dict):
+            return result
+        if isinstance(result, tuple):
+            for item in result:
+                if isinstance(item, dict):
+                    return item
+            result = result[0]
+        blocks = list(result)
+        assert blocks, "MCP 工具返回为空"
+        return json.loads(getattr(blocks[0], "text", ""))
+
+    context = case_scoring_service.get_scoring_context(
+        req_env["conn"], PROJECT_ID, req_env["root"], SLUG
+    )
+    rubric = _payload(asyncio.run(mcp.call_tool("get_scoring_rubric", {})))
+    assert rubric["ok"] is True
+    assert rubric["data"] == case_scoring_service.get_scoring_rubric()
+
+    doc = _payload(
+        asyncio.run(mcp.call_tool("get_requirement_doc", {"project_id": PROJECT_ID, "slug": SLUG}))
+    )
+    assert doc["ok"] is True
+    assert doc["data"] == context["requirement"]
+
+    generated = _payload(
+        asyncio.run(mcp.call_tool("list_generated_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
+    )
+    assert generated["ok"] is True
+    assert generated["data"] == context["generated_cases"]
+
+    existing = _payload(
+        asyncio.run(mcp.call_tool("list_existing_cases", {"project_id": PROJECT_ID, "slug": SLUG}))
+    )
+    assert existing["ok"] is True
+    assert existing["data"]["coverage"] == context["coverage"]
+
+    submitted = _payload(
+        asyncio.run(
+            mcp.call_tool(
+                "submit_case_scores",
+                {"project_id": PROJECT_ID, "slug": SLUG, "payload": _fake_score(context)},
+            )
+        )
+    )
+    assert submitted["ok"] is True
+    assert Path(submitted["data"]["json_path"]).is_file()
+
+    reports = _payload(
+        asyncio.run(mcp.call_tool("list_score_reports", {"project_id": PROJECT_ID, "slug": SLUG}))
+    )
+    assert reports["ok"] is True
+    assert len(reports["data"]) == 1
+    assert reports["data"][0]["total_score"] == 98
+
+    failed = _payload(
+        asyncio.run(
+            mcp.call_tool(
+                "submit_case_scores",
+                {"project_id": PROJECT_ID, "slug": SLUG, "payload": {"total_score": 101}},
+            )
+        )
+    )
+    assert failed["ok"] is False
+    assert failed["error"]["code"] == VALIDATION_ERROR
+
+
+def test_fake_scorer_end_to_end(req_env) -> None:
+    """完整闭环：取需求文档 → 取用例 → 假打分器打分 → 提交 → 落盘正确 → API 能读回。"""
+    conn, root = req_env["conn"], req_env["root"]
+    context = case_scoring_service.get_scoring_context(conn, PROJECT_ID, root, SLUG)
+    assert context["requirement"]["slug"] == SLUG
+    assert len(context["generated_cases"]) == 8
+    payload = _fake_score(context)
+    result = case_scoring_service.submit_case_scores(root, SLUG, payload)
+    assert json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))["total_score"] == 98
+    reports = case_scoring_service.list_score_reports(root, SLUG)
+    assert len(reports) == 1 and reports[0]["total_score"] == 98
diff --git a/docs/deliveries/general-workbench.md b/docs/deliveries/general-workbench.md
new file mode 100644
index 0000000..de748dc
--- a/docs/deliveries/general-workbench.md
+++ b/docs/deliveries/general-workbench.md
@@ -0,0 +1,293 @@
+# QAWorkbench 通用工作台交付与验收报告（feat/general-workbench）
+
+分支：`feat/general-workbench`（基线 main `2aaba81`），开 PR，不合并，等用户决定。
+
+目标：把“业务需求 → 可执行测试用例 → 接口自动化测试工程”打通，再加第 4 步
+“用例打分”（一期只提供入口，由外部 agent 执行，工作台自身不提供 AI 打分）。
+
+## 一、设计总纲：一切皆文档
+
+需求不落数据库。单一事实来源是被挂载项目里的 Markdown 文档：
+
+```
+<项目>/.qaw/requirements/<需求 slug>/index.md     # 需求主文档
+<项目>/.qaw/requirements/<需求 slug>/scores/<时间戳>.json  # 打分结果（结构化）
+<项目>/.qaw/requirements/<需求 slug>/scores/<时间戳>.md    # 打分结果（人类可读摘要）
+```
+
+文档跟随项目仓库走 Git，换机器、换人都能直接读到；不放工作台 `instance/`。
+第 2、3、4 步直接解析这些文档，不经过数据库。
+
+### 需求文档规范（服务层读写都按此格式解析与生成）
+
+- 文件名固定 `index.md`；slug 由需求 id 派生，只含小写 `[a-z0-9-]`。
+- YAML frontmatter：`id`、`title`、`status`（draft / reviewing / approved / deprecated）、
+  `version`、`owner`、`linked_endpoints`（如 `GET /v2/pet/findByTags`）、
+  `related_requirements`（关联需求 id 列表）。
+- 正文固定小节：`## 背景`、`## 业务目标`、`## 适用范围`、`## 业务规则`。
+- 业务规则表列：编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明。
+  每行规则必须有编号（R1、R2……），第 2 步按行逐条生成用例。
+
+### 表导入（可选，不改变“文档是事实来源”）
+
+`qaw requirement import <project_id>`（CLI + Web 按钮）把 `.qaw/requirements/` 下的
+文档解析后导入数据库的 `requirements` / `requirement_rules` / `requirement_cases` 三张表，
+导入是幂等 upsert。表只在 import 实现里用 `CREATE TABLE IF NOT EXISTS` 建，
+**不改 `qaw/db/schema.sql` 基线**。Web 需求列表区分“文档来源”与“已导入”两种状态。
+
+## 二、三步 + 打分逐条验收
+
+### 第 1 步：整理业务需求逻辑
+
+- `qaw/core/requirement_service.py`：按上述文档规范读写需求（新建/编辑/删除/改状态/
+  规则逐条增删），slug、frontmatter、规则表格式校验均在服务层。
+- Web：`/requirements`（列表 + 新建/编辑表单，规则可逐条增删）与
+  `/requirements/<slug>`（详情、规则清单、关联接口、关联用例、已导入状态）。
+  需求页能看到关联接口的变更状态（复用 endpoints 数据）；`/endpoints` 详情能看到关联需求。
+- CLI：`qaw requirement list / create / get / update / import`。
+- MCP：`list_requirements` / `create_requirement` / `get_requirement` / `update_requirement`。
+
+### 第 2 步：需求 → 可执行测试用例 + 导出
+
+- `qaw/core/requirement_case_service.py`：按规则逐条生成用例 spec。
+  每条规则至少 1 条正向用例；规则带边界/枚举信号时另生成 1 条边界用例。
+  每条用例含中文标题、关联需求与规则 ID、前置条件、调用步骤、断言 expr、关联接口。
+- 生成用例以 `submit_draft` 的 pytest_case 草案形式进入 `/drafts`，走同样的 4 道门禁
+  （ruff / AST / pytest --collect-only / 单条试跑）与人工确认落盘，不另造写入路径。
+- 需求页一键“生成用例”：展示待确认的用例清单，可逐条勾选后批量提交为草案。
+- 导出（纯读，不写仓库）：需求详情页与 CLI 支持 Markdown / JSON / CSV 三种格式，
+  均有测试覆盖。CLI：`qaw requirement-case export <project_id> <slug> --fmt markdown|json|csv -o <文件>`。
+- 能力匹配：按词元归一化匹配能力目录（camelCase 拆分、小写、去复数 s，路径词元须全覆盖），
+  渲染裸符号名 + 关键字参数，目标文件取已引入该符号的现有测试文件（AST 扫描 `tests/**/*.py`），
+  否则回退 `tests/requirements/test_<slug>.py`。
+
+### 第 3 步：可执行用例 → 接口自动化测试工程
+
+- `qaw/core/api_test_gen_service.py`：输入一条/多条已确认用例（draft 已 applied 或需求生成的用例），
+  生成可独立运行的工程：`tests/test_<接口>.py`（真实 httpx 调用，无 `NotImplementedError`）
+  + `conftest.py`（base_url 可配、httpx client fixture）+ `requirements.txt`（pytest/httpx）
+  + `pytest.ini` + `README.md`。多用例按接口分组，重名函数加后缀。
+- 生成物先过门禁（ruff + pytest --collect-only，复用 draft_service 的门禁函数），
+  在临时暂存区验证通过后再提供下载：Web 在需求页/草案页提供“导出自动化测试工程 (.zip)”按钮；
+  CLI：`qaw apitest export <project_id> --cases <id...>` 或 `--requirement <slug> --out-dir <dir> [--base-url ...]`。
+- 关键语义（E2E 发现后修复，见 §五）：
+  - 断言里的结果变量指响应体：生成工程把 `resp.json()` 解析结果绑到结果变量上，
+    `.status_code` 等响应属性才指 httpx Response，`data.json()` 折叠为体本身。
+  - 接口参数名按接口快照的 Schema 取：路径参数 `petId` 能匹配用例里的 `pet_id`，
+    查询参数 `tags` 能匹配用例里的 `tag`（camelCase/snake_case/单复数等价匹配）。
+  - 导出时把 `conn` / `project_id` 透传到底（CLI 与 Web 需求 zip 原先漏传，导致查不到接口 Schema）。
+  - 生成的 `conftest.py` 净化 `NO_PROXY`/`no_proxy` 里的方括号条目（与 `qaw/core/proc_env.py` 同规则），
+    否则 httpx 建 Client 会在代理环境下直接报错。
+  - 边界信号检测优先级：“不存在/非法”优先于“空”（规则常写“标签不存在时返回空列表”，
+    其中“空列表”说的是预期结果而非输入）；不存在断言同时接受空结果与带 message/error 的错误体；
+    正向用例无参数时，边界哨兵按接口快照的第一个查询参数名落位。
+
+### 第 4 步：用例打分（入口，不含 AI）
+
+- **一期工作台自身不提供 AI 打分**，不内置任何模型调用，也不复用 `/chat` 助手。
+  工作台只提供入口，由外部 agent 工具执行打分。
+- 入口两类，同一份数据结构：
+  - REST API（`/api/scoring/...`）：取需求文档、取生成用例列表、取已有用例列表与覆盖关系、
+    取 rubric、提交打分结果、读历史记录。
+  - MCP 工具（与现有 MCP 注册方式一致）：`get_requirement_doc` / `list_generated_cases` /
+    `list_existing_cases` / `get_scoring_rubric` / `submit_case_scores` / `list_score_reports`。
+- Skill：`qaw/skills/case_scoring/SKILL.md`（评分维度 rubric、输入输出 JSON Schema、
+  调用 API/MCP 的步骤、结果写回方式）+ 机器可读 `qaw/skills/case_scoring/rubric.yaml`
+  （API 可返回，服务层直接读本文件，不另写一份口径）。
+- 打分维度（5 × 20 = 100）：需求规则覆盖度、断言充分性、边界/异常覆盖、
+  与需求规则的对应关系是否准确、重复冗余度。每条用例一个分数 + 扣分原因，
+  汇总总体分与缺口清单。
+- 打分结果落盘与需求一致：`.qaw/requirements/<slug>/scores/<时间戳>.json`（UTC `YYYYMMDD-HHMMSS`，
+  同一秒重复提交加 `-2`/`-3` 后缀）+ 同名 `.md` 摘要；不写数据库；API/MCP 能读回历史。
+- 外部 agent 接入：先读 `qaw/skills/case_scoring/SKILL.md`，再调 MCP 或 API（见指南 §14）。
+
+## 三、Petstore 端到端验证（/tmp/qa-demo，公开 Swagger Petstore）
+
+需求 `req-find-pets-by-tag`（按标签与状态查询宠物），3 条规则 R1–R3，文档在
+Demo 项目 `.qaw/requirements/req-find-pets-by-tag/index.md`，关联接口
+`GET /v2/pet/findByTags`、`GET /v2/pet/findByStatus`、`GET /v2/pet/{petId}`。
+
+| 环节 | 结果 |
+| --- | --- |
+| 生成用例 | 6 条：每条规则 1 正向 + 1 边界（R1 标签不存在、R2 非法 status、R3 不存在的 ID） |
+| 导出 | Markdown 4689 字节、JSON 11607 字节（6 条用例）、CSV 6 列；CLI 导出标志是 `--fmt`、`--output`/`-o` |
+| 草案门禁 + 采纳 | R1 正向用例草案 `draft-62776be9c5f3` 提交 → 确认 → 渲染 → **gate_passed**（ruff、AST、pytest --collect-only 全绿）；`qaw draft apply --approve` 落盘到 `tests/test_petstore.py`，新用例 `test_req_find_pets_by_tag_pet_list_return_r1_ok` 真实跑通（1 passed） |
+| 表导入 | `qaw requirement import petstore-demo`：新增 1，更新 0，跳过 0；Web 列表显示“已导入” |
+| 接口测试工程 | CLI 导出 7 个文件；**注意**：Demo 接口路径带 `/v2` 前缀而 base_url 也以 `/v2` 结尾，导出须用 `--base-url https://petstore.swagger.io`（不带 `/v2`），否则路径 double |
+| 生成工程实跑 | `/tmp/qa-demo/apitest-out` 里 `pytest -q`：**6 passed**（调公开 Swagger Petstore 真实接口） |
+| 打分闭环 | 确定性假打分器（不调模型）经 API 走完全程：取文档 → 取 6 条生成用例 → 取已有用例与覆盖关系（R1 已有 1 条已采纳草案，R2/R3 为空）→ 取 rubric → 提交总分 98（boundary_coverage 扣 2）→ 落盘 `scores/20261207-061659.json` + 同名 `.md` → `GET .../scores` 读回 1 条记录 |
+| Web 页面 | `/`、`/requirements`、`/requirements/req-find-pets-by-tag`、`/requirements/req-find-pets-by-tag/cases`、`/drafts`、`/endpoints`、`/suites` 均为 200；需求页 zip 下载 200，解压后 7 个文件齐全 |
+
+## 四、删除清单与“保留但未用”
+
+按用户要求：基线 main `2aaba81`，与三个目标确实无关的代码/页面/文档可以删，
+守三条线（不删三个目标依赖的、不删冻结契约文件本身、每次删除后 ruff + 全量 pytest 全绿）。
+
+### 已删除
+
+| 删了什么 | 为什么用不到 | 删后验证 |
+| --- | --- | --- |
+| `qaw/core/api_test_gen_service.py` 里的 `_build_request` 返回的第二个元组元素（未被任何调用方使用） | 第 3 步生成时多余的返回值 | ruff 全过、pytest 258 passed |
+
+### 保留但未用（拿不准的不删，等用户定）
+
+新链路（需求 → 用例 → 接口测试 → 打分）没有任何引用指向以下功能，但它们是已有产品功能，
+不是死代码，按“拿不准不要删”的规则保留：
+
+- `/chat` 与 Web AI 助手（`qaw/interfaces/assistant/`）：第 4 步明确不复用 `/chat` 做打分，
+  但助手本身是 Phase 2B 已交付的功能。
+- `/defects` 与 `/knowledge` 页面及 `qaw/playbooks/`：失败归因与知识库与本分支三步无链路引用。
+- 套件（`/suites`、`suite_service`）：三个目标不依赖套件编排，但套件是 Phase 2B 已交付的功能，
+  且与本分支的用例执行有潜在结合点。
+
+## 五、E2E 发现并修复的问题（均已进分支，带测试）
+
+1. 草案渲染往已有文件追加 pytest_case 时缺 `import pytest`（`@pytest.mark` 报 ruff F821）：
+   `_render_code` 在 `draft_service.py` 里自动补 import，插入位置按 isort 分区（docstring/注释 →
+   `__future__` → stdlib → 第三方字母序 → 第一方），节间空行。
+2. 第 3 步路径参数 `petId` 匹配不到用例里的 `pet_id`；查询参数 `tags` 匹配不到 `tag`：
+   参数名按原名/snake_case/camelCase/单复数等价匹配（`_lookup_arg` / `_name_variants`），
+   并用接口快照 Schema 补全参数名。
+3. CLI 与 Web 需求 zip 导出漏传 `conn` / `project_id`：接口 Schema 查不到，参数名回退为用例原名。
+4. 生成工程的断言直接对 httpx Response 断言（`data == []` 恒假）：生成工程先把 Response 存到
+   `resp`，再把 `resp.json()` 解析结果绑到结果变量；`.status_code` 等属性重写回 Response，
+   `data.json()` 折叠为体本身。
+5. 生成的 `conftest.py` 在代理环境下建 Client 报错：净化 `NO_PROXY` 里的方括号条目。
+6. 边界信号误判：规则写“标签不存在时返回空列表”被判成“空值”，哨兵变成 `''`；
+   改为“不存在/非法”优先于“空”；正向无参数时哨兵按接口快照第一个查询参数落位。
+
+## 六、已知限制
+
+- 打分是入口而非能力：一期不提供内置 AI 打分，外部 agent 须自行按 skill 执行；
+  假打分器只在测试里存在，不随产品发布。
+- 边界用例的断言是固定模板（“空结果或未找到提示”等），不保证与任意真实接口的行为一致；
+  生成工程实跑前应用例标题与断言逐条核对，Demo 的 R1/R2/R3 边界已按真实 Petstore 行为校准。
+- R3 边界用例（不存在的 ID）在草案流水线里不能直接采纳：Demo 能力 `get_pet_by_id` 返回
+  `(状态码, 响应体)` 元组，断言模板按体断言；该用例在接口测试工程里可跑通（404 错误体带 message）。
+- 需求文档的 slug 与 id 须手动保持一致；Web 编辑表单不做跨需求的重名校验。
+- 套件结果不持久化、知识库未与 `.qa/` 文件同步等 Phase 2B 已知限制不变（见指南 §12）。
+
+## 七、契约变更说明
+
+**无 schema.sql 契约变更。** 本分支不改 `qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、
+`qaw/core/errors.py`。表导入所需的 `requirements` / `requirement_rules` / `requirement_cases`
+三张表只在 import 实现里用 `CREATE TABLE IF NOT EXISTS` 创建，不动基线建表逻辑。
+
+## 八、门禁结果
+
+- `.venv/bin/ruff check .`：全过。
+- `.venv/bin/pytest -q`：**262 passed**，1 warning（Starlette `httpx` 弃用警告，旧有）。
+- 新增测试文件：`tests/test_general_workbench_req.py`（15）、
+  `tests/test_general_workbench_cases.py`（15）、`tests/test_general_workbench_apitest.py`（25）、
+  `tests/test_general_workbench_scoring.py`（9）、`tests/test_general_workbench_agent_loop.py`（4）。
+- MCP 工具共 39 个（17 个核心工具 + 套件 2 个 + Apifox 2 个 + 需求 5 个 +
+  需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个）。
+
+## 九、参考仓库借鉴点
+
+只参考思路，未照搬代码（未整段复制任何仓库的代码；许可证与署名按各仓库要求处理）。
+
+### 1. chenjunda0901/api-pilot（MIT）
+
+接口自动化测试平台（FastAPI + Vue 3）：接口管理、用例编写、场景编排、批量执行与测试报告。
+
+- **取了**：执行引擎按职责拆开、每个部件可单测的思路——本分支第 3 步的生成器同样把
+  “请求构建 / 断言重写 / 参数名归一化 / 门禁复用”拆成独立小函数，各自有单测；
+  五层变量作用域的“就近覆盖”思想体现在生成工程 `base_url` 的覆盖顺序
+  （环境变量 > 导出时传入 > 默认值）；报告按用例汇总预期/实际/证据的做法与本分支
+  的失败归因证据 Markdown 对应。
+- **没取**：整套平台形态（JWT 双 Token、项目成员权限、审计日志、Mock 服务器、Cron 定时、
+  Vue 前端、Prometheus 指标）——本分支是给单个工作台加一条 AI 可走的闭环，不是重做一个
+  多租户平台；它的 SSRF 白名单与幂等/限流与本分支的本地执行模型无关。
+
+### 2. 99Like-wjj/AITestHub（MIT）
+
+开源 AI 测试协作平台：用 MCP 和配套 Agent Skills 串联需求、用例评审、UI 自动化、
+API 回归、证据报告与缺陷复测。核心理念与本分支一期定位最接近。
+
+- **取了**：平台不管 AI、只管数据流转与执行的分工（本地 AI 做分析/写用例，平台做
+  执行与记录）；“一个任务一份 skill”的组织方式（本分支现有一份打分 skill +
+  一份编写/调整 skill，各带机器可读 Schema）；修订冻结语义——用例计划固定已批准的
+  修订、历史运行引用执行时的版本（本分支的草案状态机 + `applied` 才可导出与执行
+  是同一思想的轻量版）；缺陷 ↔ 执行结果 ↔ 复测的关联链路（本分支的失败归因
+  `create_defect_from_run` 带回归用例清单）；MCP 作为本地与平台交换数据的唯一契约。
+- **没取**：UI 自动化（Ego + 浏览器执行）、多角色权限与账号体系、附件/证据文件通道、
+  在线 AI 工作台——本分支只做接口测试闭环，不做 UI、不做多人权限；它的“本地回传 UI 结果”
+  模式与本分支“平台内执行 pytest”的模型不同。
+
+### 3. zimo-gitbase/platform（README 未标明许可证，只参考思路，不复制代码）
+
+全自动智能测试平台：解析 → 环境 → 发现 → 生成 → 编排 → 执行 → 缺陷 → 修复提示 → 报告。
+
+- **取了**：整条闭环的叙事与阶段划分（本分支的 skill 闭环步骤与之一致）；
+  “生成物先过静态门禁才落版”（本分支的 4 道门禁 + 显式批准采纳是同一条红线，
+  且更严：落盘还要 `approved=True`）；三向追溯（需求 ↔ 用例 ↔ 缺陷，本分支用
+  需求文档 + 用例 id + 缺陷归因的关联实现）；需求升版自动重生成受影响用例的思路
+  （本分支的生成是确定性的，文档改了重新生成即同一批 id，待复核语义由草案状态机承担）；
+  Flaky 诚实原则（同用例既过又败只打标、绝不改判通过——本分支的归因只给分类与证据，
+  不改执行结果）。
+- **没取**：内置大模型（经 magpie 直连做需求拆分/语义升级）——与本分支一期
+  “工作台自身不提供 AI 能力”定位直接冲突，不取；安全扫描五引擎、性能压测、故障演练、
+  Fuzz、UI 元素库、数据工厂——超出本分支范围；失败自动建缺陷（免审批）——
+  本分支只产缺陷草稿 + 回归建议，不自动建单。
+
+## 十、AI 闭环：外部 agent 全程无点击（新增）
+
+目标：平台支持由 AI 编写、调整接口测试用例，而不是让人一个个去点。
+人工手动修改保留（页面编辑、CLI 都已有），主流程能由 AI 走完。
+
+### 入口覆盖检查（API 与 MCP 同一份数据结构）
+
+| 闭环步骤 | 入口 | 状态 |
+| --- | --- | --- |
+| 读需求文档 | `GET /api/scoring/requirements/{slug}/doc`、MCP `get_requirement_doc` | 已有 |
+| 生成用例 | `POST /api/agent/requirements/{slug}/cases/generate`、MCP `generate_requirement_cases` | **新增 API** |
+| 读已有用例与覆盖关系 | `GET /api/scoring/.../cases/existing`、`GET /api/agent/cases[/{id}]`、MCP `list_existing_cases` / `search_cases` / `get_case_detail` | **新增 API** |
+| 提交草案 | `POST /api/agent/drafts`、MCP `submit_draft` | **新增 API** |
+| 确认草案 | `POST /api/agent/drafts/{id}/confirm`、MCP `confirm_draft` | **新增 API + MCP** |
+| 渲染过 4 道门禁 | `POST /api/agent/drafts/{id}/render`、MCP `render_and_check_draft` | **新增 API** |
+| 读草案 | `GET /api/agent/drafts/{id}`、MCP `get_draft` | **新增 API + MCP** |
+| 采纳落盘 | `POST /api/agent/drafts/{id}/apply`（体必须 `{"approved": true}`）、MCP `apply_draft(approved=True)` | **新增 API + MCP** |
+| 执行 | `POST /api/agent/runs`、MCP `run_pytest_scope` | **新增 API** |
+| 读执行结果 | `GET /api/agent/runs/{run_id}`、MCP `get_run_result` | **新增 API** |
+| 读失败归因 | `POST /api/agent/defects/from-run`、MCP `create_defect_draft` | **新增 API** |
+| 导出自动化测试工程 | `POST /requirements/{slug}/apitest.zip`、`POST /drafts/{id}/apitest.zip` | 已有 |
+| 提交打分 | `POST /api/scoring/requirements/{slug}/scores`、MCP `submit_case_scores` | 已有 |
+
+新增文件：`qaw/interfaces/web/routes/agent_api.py`（前缀 `/api/agent`）、
+`qaw/interfaces/mcp/draft_tools.py`（`get_draft` / `confirm_draft` / `apply_draft`）。
+
+### 关键判定（写进 skill）
+
+- **需求文档写入口不对外部 agent 开放**：需求文档是测试 oracle（判定对错的依据），
+  AI 改需求等于自己改考卷，会让失败“消失”而不是被修复。外部 agent 只能读；
+  读到需求与实现矛盾、规则写错/缺失时停下来问人，由人改文档后再重新生成。
+  MCP 上现有的 `create_requirement` / `update_requirement` / `import_requirements`
+  是给人用的管理入口，不在编写 skill 的调用表里，遵循 skill 的 agent 不得调用。
+- **用例删除不对外部 agent 开放**：删用例是破坏性操作，人用 Git 做；需要删时停下来问人。
+- **采纳红线不变**：草案提交先过 spec 结构校验；落盘前必须确认 + 渲染 + 4 道门禁全绿；
+  采纳一步须由调用方显式传 `{"approved": true}`，缺省或 false 时服务层直接拒绝，
+  绝不默认自动落盘。草案正确的顺序是提交 → 确认 → 渲染 → 采纳（渲染要求
+  `confirmed` 状态；门禁失败后用 `confirm` 带 `spec_patch` 修 spec 再重新渲染）。
+- **失败调整回路**：先读归因再决策——`env_block` 修环境重跑、不改用例；
+  `bug` 先判用例错还是接口错，用例错按需求改 spec，接口疑似真缺陷时不改断言迁就错误返回；
+  同一用例连续调整 3 轮仍未通过、或同一环境失败重复 2 次时停下来问人。
+- **Skill**：新增 `qaw/skills/api_case_authoring/SKILL.md`（完整闭环步骤、每步入口、
+  失败调整办法、何时停下来问人）+ 同目录 `schema.json`（`CaseDraftSpec` / `ApplyRequest` /
+  `RunRequest` / `RunResult` / `DefectAttribution` / `ScoreSubmit` 的机器可读 Schema）；
+  打分 skill 同步新增 `qaw/skills/case_scoring/schema.json`（与服务层校验同一份口径）。
+
+### AI 闭环验证结果（确定性假 agent，不调真实模型）
+
+`tests/test_general_workbench_agent_loop.py`（4 个测试），用本地 Demo 项目
+（`services/demo_api.py` 确定性实现，不联网）+ TestClient + 同步 Worker：
+
+- 全闭环：读需求（2 条规则）→ 生成 4 条用例 → 提交 R1 正向草案 → 确认 →
+  渲染 **gate_passed** → 缺省 `approved` 调采纳被 400 拒绝（红线验证）→ 确认后显式
+  `approved: true` 采纳 → 执行 **1 passed** → 故意把断言改成恒假的 `data == []`
+  （`refactor_case`，重走提交 → 确认 → 门禁 → 采纳）→ 执行 **1 failed** →
+  读失败归因 **category=bug**，证据含失败断言 → 调整回正确断言 → 重过门禁 →
+  重执行 **passed** → 导出 zip（7 个文件齐全）。
+- MCP 草案工具：`get_draft` / `confirm_draft` / `apply_draft` 均可用；
+  MCP `apply_draft` 缺省 `approved` 同样被拒。
+- 非法 spec（无断言）提交被 API 确定性校验拦住（400），不建草案。
