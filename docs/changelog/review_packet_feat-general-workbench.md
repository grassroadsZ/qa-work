# Review Packet: feat/general-workbench

- 对比范围: `main..HEAD`
- 分支: `feat/general-workbench`
- 基线: main `2aaba81cd3addeac94949ce2883e03c1099b2f26`（feat(项目): project add 无配置文件时自动生成默认配置）
- HEAD: 推送后以 PR 核对
- 生成时间: 2026-12-07T07:30:42Z
- 说明: 本文件按 `scripts/review_packet.sh` 的同格式逻辑生成；本地工作副本无 .git，
  脚本的 git 命令无法直接跑，Diff 取 main（经 GitHub 连接器读取）与本地工作副本逐文件
  `git diff --no-index` 生成，门禁结果为本地实跑输出。交付说明见
  `docs/deliveries/general-workbench.md`。
- 本轮更新（第二轮，2026-12-07）：在 PR #4 原提交 `a11333a`（44 文件）之上补齐最终方案
  附录全部“待补”项（追溯矩阵与升版影响分析、skill 版本化、修订冻结与执行快照、
  `requirement validate` 与 SSRF 白名单、知识库/套件最终定位、`/chat` 与 `/defects` 搁置、
  BUG-1/BUG-2 与 F3/F4/F5/F7 修复）。第 1 节的 Git Log 与第 3/4 节的完整 Diff Stat /
  Core Diff 因本地无 .git 无法生成，推送后请用 `bash scripts/review_packet.sh` 重新生成
  并核对 HEAD；下面第 3 节给出本轮改动文件清单（经代码核对），第 4 节给出按文件分的
  改动摘要（非逐行 diff）。

## 1. Git Log

```
（本地工作副本无 .git，git log 无法直接跑；推送后以 PR 核对）
第一轮（已在 PR #4）：feat(通用工作台): 需求文档驱动的用例生成、接口测试工程、打分与 AI 闭环
第二轮（本轮）：补齐最终方案附录全部“待补”项（追溯矩阵、skill 版本化、修订冻结与执行快照、
  requirement validate 与 SSRF 白名单、知识库/套件最终定位、/chat 与 /defects 搁置、BUG-1/BUG-2
  与 F3/F4/F5/F7 修复）+ 文档同步（交付文档 §十一、评审包、README、USER_GUIDE）
```

## 2. Ruff & Pytest

```
$ .venv/bin/ruff check .
All checks passed!
ruff exit: 0
$ .venv/bin/pytest -q
........................................................................ [ 20%]
........................................................................ [ 41%]
........................................................................ [ 62%]
........................................................................ [ 83%]
........................................................                 [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/hatch/workspace/qa-work/repo/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
344 passed, 1 warning in 47.70s
pytest exit: 0
```

门禁对照：第一轮 263 passed → 第二轮 **344 passed**（+81），1 个旧有 Starlette 警告不变；
MCP 工具实测 40 个（`create_suite` 新增后，39 → 40）。

## 3. Diff Stat

本地无 .git，`git diff main...HEAD --stat` 无法直接跑；推送后用脚本重新生成。
下面是本轮（相对 PR #4 原提交 `a11333a`）的改动文件清单，经代码核对：

```
本轮新增文件（行数以本地工作副本 wc -l 为准）：
 qaw/core/traceability_service.py                 | 799 行（新）
 qaw/core/skill_versions.py                       | 108 行（新）
 qaw/core/ssrf.py                                 | 205 行（新）
 qaw/interfaces/web/templates/traceability.html   | 94 行（新）
 tests/test_traceability.py                       | 829 行，15 个测试（新）
 tests/test_skill_versioning.py                   | 799 行，11 个测试（新）
 tests/test_requirement_validate_ssrf.py          | 681 行，39 个测试（新）
 tests/test_revision_freeze.py                    | 421 行，5 个测试（新）

本轮主要改动文件（产品代码，未动 /chat 与 /defects 相关产品文件，未动 schema.sql）：
 qaw/core/draft_service.py                        # 修订冻结三处拦截；refactor_case 改为 AST 替换同名旧函数
 qaw/core/requirement_service.py                  # requirement validate 严格格式校验
 qaw/core/requirement_case_service.py             # 无能力登记时生成 pytest.skip 占位；CSV 改为 6 列；--rules 未知键报错
 qaw/core/api_test_gen_service.py                 # 生成前 SSRF 校验 base_url；pytest.ini 注册 generated mark；conftest 变量作用域
 qaw/core/suite_service.py                        # suites.requirement_slug 列（运行期 ALTER TABLE 补列）
 qaw/core/runner_service.py                       # build_execution_snapshot（执行快照写 params_json["snapshot"]）
 qaw/core/worker.py                               # 执行前 SSRF 校验运行目标 base_url
 qaw/core/case_scoring_service.py                 # 打分落盘记录带 skill_version
 qaw/interfaces/cli/requirement_cli.py            # 新增 validate / impact / impact-resolve / traceability 子命令
 qaw/interfaces/cli/suite_cli.py                  # 套件按 requirement_slug 过滤
 qaw/interfaces/mcp/suite_tools.py                # 新增 create_suite（MCP 工具 39 → 40）
 qaw/interfaces/mcp/requirement_case_tools.py     # 生成入口校验 skill_version 并回显
 qaw/interfaces/mcp/scoring_tools.py              # 打分入口接受 skill_version
 qaw/interfaces/web/routes/requirements.py        # 追溯矩阵页、影响分析、validate 按钮
 qaw/interfaces/web/routes/agent_api.py           # 知识库读入口 GET /api/agent/knowledge 与别名 GET /api/knowledge；skill_version 校验；POST /api/agent/suites
 qaw/interfaces/web/routes/suites.py              # 套件归属需求展示与过滤
 qaw/interfaces/web/routes/scoring_api.py         # 新增 GET /api/scoring/schema（带版本）；rubric 返回版本
 qaw/interfaces/web/app.py                        # 接入知识库别名路由 knowledge_alias_router
 qaw/interfaces/web/templates/base.html           # 导航栏新增“追溯矩阵”入口
 qaw/interfaces/web/templates/requirements.html   # 追溯矩阵入口链接
 qaw/interfaces/web/templates/requirement_detail.html  # 追溯矩阵与 validate 入口
 qaw/interfaces/web/templates/suites.html         # 套件归属需求列与过滤
 qaw/interfaces/web/templates/suite_detail.html   # 套件归属需求展示与编辑
 qaw/skills/case_scoring/SKILL.md                 # 版本 1.0.0；强制先查知识库
 qaw/skills/case_scoring/rubric.yaml              # 带 version: "1.0.0"
 qaw/skills/case_scoring/schema.json              # 带 version: "1.0.0"
 qaw/skills/api_case_authoring/SKILL.md           # 版本 1.0.0；强制先查知识库；套件场景化步骤
 qaw/skills/api_case_authoring/schema.json        # 带 version: "1.0.0"
 tests/test_general_workbench_agent_loop.py       # 闭环测试 ruff_enabled 改为 True（BUG-1 回归可测）
 tests/test_general_workbench_cases.py            # 生成漂移拒绝测试；占位 skip 断言
 tests/test_general_workbench_apitest.py          # F7：pytest.ini 注册 generated mark 断言
 tests/test_general_workbench_req.py              # F5：未知规则键报错回归测试
 tests/test_phase2a_draft_pipeline.py            # refactor_case AST 替换回归测试（2 个）
 tests/test_phase2b_suites.py                    # 断言随 create_suite 工具集更新

本轮文档改动：
 docs/deliveries/general-workbench.md             # 追加 §十一“第二轮：方案待补项补齐”；修正 §四/§六/§七/§八过时表述
 docs/changelog/review_packet_feat-general-workbench.md  # 本文件，重新生成
 README.md                                        # MCP 工具数 39 → 40；通用工作台小节补追溯矩阵与升版影响
 docs/USER_GUIDE.md                               # 新增 §14 追溯矩阵与需求升版影响分析、§15 skill 版本化；§16 已知限制与 §17 排障顺延；MCP 工具数 39 → 40；§12 补 validate/SSRF/conftest 作用域
```

第一轮 Diff Stat（PR #4 原提交，保留备查）：43 files changed, 9814 insertions(+), 129 deletions(-)；
详见本文件上一版（推送前）或 PR #4。

## 4. Core Diff (排除测试夹具与锁文件)

本地无 .git，完整逐行 diff 无法生成；推送后用 `bash scripts/review_packet.sh` 重新生成
并核对。下面按文件给出本轮改动摘要（与第 3 节清单一致，细节见交付文档 §十一）：

- **追溯矩阵与升版影响**：新增 `qaw/core/traceability_service.py`（矩阵行=需求，
  列=用例/代码/缺陷/最近结果/覆盖状态/套件；无用例标“未覆盖”，孤儿缺陷提示补链；
  最近结果直接读运行记录；归属按来源标记）+ `GET /requirements/traceability`；
  `analyze_impact`（关联用例标 `needs_review`、已生成代码标 `stale`，
  清单落 `impact/v<版本>.md` + `.json`）与 `resolve_impact`（复核清除）；
  CLI `requirement impact / impact-resolve / traceability`。
- **Skill 版本化**：新增 `qaw/core/skill_versions.py`（`case_scoring@1.0.0`、
  `api_case_authoring@1.0.0`，REST 与 MCP 共用；不支持的版本返回中文 VALIDATION_ERROR，
  缺省按当前版本并记录）；两份 skill 的 `SKILL.md` / `rubric.yaml` / `schema.json`
  带版本；打分落盘记录带 `skill_version`。
- **修订冻结与执行快照**：`draft_service.py` 在提交/确认/采纳三处拦截已采纳用例的
  原地 spec 修改（中文 VALIDATION_ERROR，提示走 `refactor_case`）；
  `runner_service.build_execution_snapshot` 把需求版本 + 用例文件 sha256 写进
  `params_json["snapshot"]`，不动 `schema.sql`。
- **校验与 SSRF**：新增 `qaw/core/ssrf.py`（显式拒绝列表，不用 `is_private`，
  以免本沙箱解析到 `198.18.191.74` 的 Petstore 被误判；localhost 须显式放行）；
  `requirement validate`（CLI + 页面按钮，生成入口先校验）；生成与执行前各校验一次。
- **知识库与套件定位**：skill 强制生成/打分/调整前先调 `query_knowledge`（MCP）或
  `GET /api/agent/knowledge`（别名 `GET /api/knowledge`）；`save_knowledge` 写回带来源
  （`verified_by` 与正文，无独立 source 字段，见已知限制 F8）；套件加 `requirement_slug`
  归属列（运行期补列）；MCP 新增 `create_suite`，`POST /api/agent/suites` 同步支持。
- **修复**：BUG-1 `refactor_case` 改为 AST 替换同名旧函数（不再追加致 ruff F811）；
  BUG-2 无能力登记时生成 `pytest.skip` 占位；F3 矩阵归属按来源标记、最近结果不再依赖
  手动索引同步；F4 CSV 改为 6 列；F5 `requirement create --rules` 未知键报错；
  F7 生成工程 `pytest.ini` 注册 `generated` mark。
- **搁置**：`/chat` 与 `/defects` 不删、不改、不接新链路（用户 2026-12-07 14:54 明确），
  本轮未动这两个页面的产品文件。
- **已知限制（第二轮新增）**：F8 知识库无独立 source 字段；F6 MCP 的 `create_requirement` /
  `update_requirement` 仍注册存在，红线目前靠 skill 约定与 REST 侧无写端点；影响清单是
  当前版本全量关联、不是新旧规则逐条 diff；执行快照的需求关联查不到时记 null。
  详见交付文档 §十一.9。

验证结果（第二轮）：ruff 全过；pytest **344 passed**，1 个旧有 Starlette 警告；
Petstore Demo 端到端 V1–V14：V1–V6、V8–V14 全部通过；V7 在修 BUG-1 后真实工作台复现打通
（refactor_case 改坏断言 → 渲染全绿 → 采纳 → 执行失败 → 再 refactor 修好 → 渲染全绿 →
采纳 → 执行 passed）。V13：知识库 1 条 Petstore 条目，假 agent 先检索再生成；V14：
`宠物医院-全部读接口`（4 步）与 `宠物医院-就诊业务流程`（recipe + 2 步）两套件执行通过，
失败定位到 `failed_step_index: 1`。
