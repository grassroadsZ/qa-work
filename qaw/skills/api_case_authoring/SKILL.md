# AI 编写与调整接口测试用例（api_case_authoring）

> **版本：`api_case_authoring@1.0.0`（适用平台版本 0.1.0）**
>
> 修订记录：
>
> - `1.0.0`（2026-12-07）：首个版本化版本；`schema.json` 带版本；
>   服务端校验 skill 版本；新增“知识库优先”强制步骤与套件场景化步骤。
>
> 任务开始时声明所用版本（生成入口的 `skill_version` 字段，如
> `api_case_authoring@1.0.0` 或 `1.0.0`）：缺省按当前版本处理，
> 响应里返回本次任务绑定的版本；明确传入不支持的版本时服务端返回
> 中文错误，不静默按新版执行。历史任务沿用开始时绑定的版本，
> skill 升级不改已采纳的用例。

> 适用对象：外部 agent（通过 API 或 MCP 接入 QAWorkbench，不在工作台内跑模型）。
> 一期工作台自身不提供 AI 能力；本 skill 定义“外部 agent 如何走完闭环”，
> 工作台只提供入口与确定性校验。
> 机器可读的输入输出 Schema 见同目录 `schema.json`；打分另见
> `qaw/skills/case_scoring/SKILL.md` 与 `rubric.yaml`。

## 目标闭环（全程无人工点击）

```
读需求文档 → 生成用例 → 提交草案 → 确认 → 渲染过 4 道门禁 → 采纳落盘
→ 执行 → 读失败归因 → 根据失败调整用例（改 spec、重提交、重确认、重过门禁、重执行）
→ 导出自动化测试工程 → （可选）按打分 skill 提交打分
```

人工手动修改始终保留（页面编辑、CLI 都已有）；本 skill 只规定 AI 主流程。
每一步都有确定性校验：spec 结构校验、4 道门禁、落盘前显式批准。
**任何一步的校验失败都不是“绕过”的理由，而是调整的输入。**

## 前置条件

- 已知 `project_id`（先调 `list_projects`；CLI 是 `qaw project list`）。
- 已知需求 `slug`（先调 `list_requirements` 或读 `/requirements` 列表）。
- 目标项目已挂载且 `index sync` 完成（能力目录与用例索引就绪）。
- 任务开始时声明 skill 版本：生成入口（第 2 步）请求体带 `skill_version`
  （如 `api_case_authoring@1.0.0`）；缺省按当前版本处理，响应返回绑定版本。

## 第 0 步：先查知识库（强制，生成/打分/调整之前都做）

生成用例、打分、调整用例之前，先按需求 topic/关键词检索知识库：

- REST：`GET /api/agent/knowledge?project_id=xxx&q=<topic 或关键词>&topic=<主题，可空>`
- MCP：`query_knowledge(project_id, q=<关键词>, topic=<主题，可空>)`

把检索到的业务规则、环境怪癖、Flaky 结论、接口约定、术语条目作为上下文
的一部分进入生成与打分；无相关知识条目时，在打分缺口里注明。
**知识库读入口与写入口都对外部 agent 开放**：执行中发现的新结论可经
MCP `save_knowledge` 写回，但须带来源（`verified_by` / 来源说明）。
**需求文档写入口永久不对外部 agent 开放**，与知识库写入口不要混淆：
需求文档是测试 oracle（判定对错的依据），AI 改需求等于自己改考卷。

## 步骤与入口

下表 API 与 MCP 返回同一份数据结构（`{"ok": true, "data": ...}`），二选一即可。
`project_id`：GET 用查询参数 `?project_id=xxx`；POST 从 JSON 体里取。

| 步骤 | API | MCP 工具 |
| --- | --- | --- |
| 0. 查知识库（强制） | `GET /api/agent/knowledge?project_id=xxx&q=...` | `query_knowledge` |
| 1. 读需求文档 | `GET /api/scoring/requirements/{slug}/doc`（或 `GET /api/agent/requirements/{slug}/doc`，同一份结构） | `get_requirement_doc` / `get_requirement` |
| 2. 生成用例 | `POST /api/agent/requirements/{slug}/cases/generate`（体 `{project_id, skill_version?}`）或 `GET .../cases` | `generate_requirement_cases`（可带 `skill_version`） |
| 3. 读已有用例与覆盖关系 | `GET /api/scoring/requirements/{slug}/cases/existing`；单条 `GET /api/agent/cases/{case_id}`；检索 `GET /api/agent/cases?q=...` | `list_existing_cases` / `get_case_detail` / `search_cases` |
| 4. 提交草案 | `POST /api/agent/drafts`（体 `{project_id, draft_type, spec}`） | `submit_draft` |
| 5. 确认（可带 spec_patch 微调） | `POST /api/agent/drafts/{id}/confirm`（体 `{spec_patch}`，可空） | `confirm_draft` |
| 6. 渲染过门禁 | `POST /api/agent/drafts/{id}/render`（体 `{run_smoke, env}`） | `render_and_check_draft` |
| 7. 读草案（状态/Diff/门禁报告） | `GET /api/agent/drafts/{id}` | `get_draft` |
| 8. 采纳落盘 | `POST /api/agent/drafts/{id}/apply`（体 **必须** `{"approved": true}`） | `apply_draft(draft_id, approved=True)` |
| 9. 执行 | `POST /api/agent/runs`（体 `{project_id, env, targets, markers}`） | `run_pytest_scope` |
| 10. 读执行结果 | `GET /api/agent/runs/{run_id}`（轮询到终态） | `get_run_result` |
| 11. 读失败归因 | `POST /api/agent/defects/from-run`（体 `{project_id, run_id, nodeid}`） | `create_defect_draft` |
| 12. 导出自动化测试工程 | `POST /requirements/{slug}/apitest.zip`（表单 `base_url`）或 `POST /drafts/{id}/apitest.zip`；CLI `qaw apitest export` | （导出走 API/CLI，暂无 MCP 工具） |
| 13. （可选）打分 | `POST /api/scoring/requirements/{slug}/scores` | `submit_case_scores` |
| 14. （可选）按场景编套件并执行 | `POST /api/agent/suites`（见“套件即场景”一节） | `create_suite` + `run_suite` |

## 关键规则

### 草案 spec 怎么写

- `draft_type` 取 `pytest_case`（新用例）或 `refactor_case`（改已有用例）。
  改已有用例时 `spec.target_file` 与 `spec.function_name` 必须与原用例一致，
  渲染会替换原函数体；新用例用生成器给的 `target_file` / `function_name`。
- spec 结构见 `schema.json` 的 `CaseDraftSpec`：`target_file`、`function_name`
  （须匹配 `^test_[a-z0-9_]+$`）、`title`、`action_call`（`capability` + `args` +
  `expect_mode`）、至少 1 条 `assertions`（每条 `expr` + `message`）。
- 断言只引用结果变量（约定为 `data`），表达式须是合法 Python 表达式；
  禁止 `eval` / `exec` / `__import__` 与裸 `time.sleep`（门禁会拦）。
- 调用参数优先用能力目录已登记的能力（`list_capabilities` 核对签名）；
  接口调用按关联接口的 method/path/必填字段写真实参数，不要写占位。
- 提交后先看返回的 `draft_id` 与 `status`（应为 `editing`）；校验失败时
  返回 400 与中文错误，按错误改 spec 重提交，不要猜。

### 门禁与采纳（红线，不可绕过）

- 确认（第 5 步）只能从 `editing` / `gate_failed` 状态确认；其余状态一律拒绝。
  确认是渲染的前置：只有 `confirmed` 的草案才能渲染。
- 渲染（第 6 步）跑 4 道门禁：ruff → AST 反模式守卫 → pytest --collect-only →
  可选单条试跑（`run_smoke=true`）。门禁在临时暂存区跑，不写仓库。
- 门禁失败时草案状态为 `gate_failed`，`gate_report` 里逐条给原因：
  先修 spec（第 5 步 `confirm` 带 `spec_patch`，或重提交新草案），
  再重新渲染；**不要**改门禁、不要绕过渲染直接采纳。
- 采纳（第 8 步）必须同时满足两点：门禁全绿（状态 `gate_passed`）+
  请求体显式 `{"approved": true}`。**`approved` 缺省或 `false` 时服务层直接
  拒绝写入仓库，绝不默认自动落盘。** 这是给 AI 触发的采纳特意留的显式确认，
  不要在代码里把 `approved` 写死成 `true` 而不看门禁结果；
  每次采纳前必须先读第 7 步的草案状态，确认 `gate_passed` 再传 `approved`。
- 落盘后草案状态为 `applied`，`written_files` 列出实际写入的文件；
  用 `GET /api/agent/cases/{case_id}` 或重新生成核对用例已更新。

### 执行与失败调整回路（重点）

失败是回路的正常输入，不是终点。单轮调整流程：

1. 执行（第 9 步）只入队，由 worker 异步执行；轮询第 10 步到终态
   （`passed` / `failed` / `error` 等），不要假设入队即完成。
2. 有失败用例时，先调第 11 步读失败归因：返回含归因分类
   （`env_block` 环境阻塞 / `bug` 疑似缺陷）、失败断言、脱敏 HTTP 轨迹
   与回归用例清单。**先按归因分类决策，不要直接改断言凑通过：**
   - `env_block`：环境问题（服务未起、代理、超时、依赖缺失）。修环境或换环境重跑，
     不要改用例去“适应”坏环境；同一失败重复出现 2 次且归因不变时停下来问人。
   - `bug`：先判断是被测接口真有问题，还是用例本身写错：
     预期与需求文档不一致 → 用例错，按需求改 spec；
     预期与需求一致但接口返回不符 → 接口疑似缺陷，记录缺陷（归因里已带回归建议），
     不要把断言改成迁就错误返回；是否继续由人定（见“停下来问人”）。
3. 调整用例：改 spec 后**重新走完整链路**——提交新草案（新用例用 `pytest_case`，
   改已有用例用 `refactor_case`，`function_name` 不变）→ 确认 → 渲染过门禁 →
   采纳（再次显式 `approved: true`）→ 重新执行 → 再读结果。
   不要跳过任何一步；不要直接改仓库文件。
4. 同一用例连续调整 3 轮仍未通过时停下来问人（见下节），不要无限循环。
5. 调整后全绿时，按第 12 步导出自动化测试工程，并可用打分 skill 提交打分。

### 需求文档：只读，不写

- 外部 agent **只能读**需求文档，不能创建/修改/导入需求文档。
  需求文档是测试 oracle（判定对错的依据）；AI 改需求等于自己改考卷，
  会让失败“消失”而不是被修复。
- 读到需求与接口实现明显矛盾、或规则本身写错/缺失时，不要自行改文档：
  停下来问人（见下节），由人改文档后你再重新生成。
- MCP 上现有的 `create_requirement` / `update_requirement` /
  `import_requirements` 是给人用的管理入口，不在本 skill 的调用表里；
  遵循本 skill 的 agent 不得调用它们。

### 套件即场景（第 14 步，可选）

套件不是“凑一堆用例跑一遍”的杂物筐，它的定位是**场景**：一个套件 =
一个业务场景下要验证的一组步骤（Recipe 造数 + 若干 pytest 用例，
按序执行，默认某步失败即停）。用例生成并采纳后，可按场景把用例编进套件：

- **场景分类示例**（以宠物医院为例）：`宠物医院-全部读接口`（该业务下
  所有 GET 接口的用例编成一个套件，一键验证读侧全量）；
  `宠物医院-就诊业务流程`（挂号 → 就诊 → 开药 → 结算，Recipe 造数 +
  各环节用例按序执行）。
- **创建**：`POST /api/agent/suites`（体 `{project_id, name, environment,
  steps, description?, requirement_slug?, skill_version?}`）或 MCP
  `create_suite`。`steps` 每步为 `{"kind": "pytest", "target": "<nodeid
  或目录>", "name": "..."}` 或 `{"kind": "recipe", "recipe_id": "...",
  "params": {...}}`；`requirement_slug` 给出时套件归属该需求（关联关系
  记在套件的 `requirement_slug` 字段，追溯矩阵按此列展示），需求不存在时直接拒绝。
- **执行**：MCP `run_suite(suite_id)` 或 Web `POST /suites/{id}/run`
  （需 Worker 在运行）；执行结果按套件汇总（`total_steps` /
  `passed_steps` / `failed_step_index`），失败定位到套件内具体步骤
  （`steps[i].name` / `ref` / `run_id`），再按“失败调整回路”处理该步。
- **与需求的关系**：一个需求可有多个场景套件；需求升版时沿追溯链标记
  受影响的套件（见追溯矩阵）。

### 用例删除：不开放

- 删除用例不对外部 agent 开放（破坏性操作）。需要删用例时停下来问人，
  由人用 Git 处理。

## 何时停下来问人（不要自己决定）

- 需求文档与接口实现矛盾，或规则缺失/写错，需要改需求文档时。
- 归因是 `bug` 且预期与需求一致（接口疑似真缺陷），是否继续、是否建缺陷单。
- 同一用例连续调整 3 轮仍未通过，或同一环境失败重复出现 2 次。
- 门禁连续 2 次报同一类错误且按错误提示修不好。
- 采纳前对 Diff 有疑问（渲染结果与预期不符、改动了不该改的文件）。
- 任何涉及删用例、改需求、改环境配置、动密钥的操作。

停下时向人报告：当前步骤、已尝试的调整（草案 id 与门禁/执行结果）、
失败归因原文、你的判断与建议，不要只贴报错。

## 输入输出 Schema

- `schema.json`：`CaseDraftSpec`（提交草案）、`ApplyRequest`（采纳）、
  `RunRequest` / `RunResult`（执行与结果）、`DefectAttribution`（失败归因）、
  `ScoreSubmit`（打分提交，与打分 skill 共用同一份校验口径）。
- 各端点的返回包一律 `{"ok": true, "data": ...}`；失败为
  `{"ok": false, "error": {"code": ..., "message": ..., "details": ...}}`。
