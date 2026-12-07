# QAWorkbench 通用工作台交付与验收报告（feat/general-workbench）

分支：`feat/general-workbench`（基线 main `2aaba81`），开 PR，不合并，等用户决定。

目标：把“业务需求 → 可执行测试用例 → 接口自动化测试工程”打通，再加第 4 步
“用例打分”（一期只提供入口，由外部 agent 执行，工作台自身不提供 AI 打分）。

## 一、设计总纲：一切皆文档

需求不落数据库。单一事实来源是被挂载项目里的 Markdown 文档：

```
<项目>/.qaw/requirements/<需求 slug>/index.md     # 需求主文档
<项目>/.qaw/requirements/<需求 slug>/scores/<时间戳>.json  # 打分结果（结构化）
<项目>/.qaw/requirements/<需求 slug>/scores/<时间戳>.md    # 打分结果（人类可读摘要）
```

文档跟随项目仓库走 Git，换机器、换人都能直接读到；不放工作台 `instance/`。
第 2、3、4 步直接解析这些文档，不经过数据库。

### 需求文档规范（服务层读写都按此格式解析与生成）

- 文件名固定 `index.md`；slug 由需求 id 派生，只含小写 `[a-z0-9-]`。
- YAML frontmatter：`id`、`title`、`status`（draft / reviewing / approved / deprecated）、
  `version`、`owner`、`linked_endpoints`（如 `GET /v2/pet/findByTags`）、
  `related_requirements`（关联需求 id 列表）。
- 正文固定小节：`## 背景`、`## 业务目标`、`## 适用范围`、`## 业务规则`。
- 业务规则表列：编号 | 条件/输入 | 预期行为/输出 | 优先级 | 关联接口 | 用例提示 | 边界/枚举说明。
  每行规则必须有编号（R1、R2……），第 2 步按行逐条生成用例。

### 表导入（可选，不改变“文档是事实来源”）

`qaw requirement import <project_id>`（CLI + Web 按钮）把 `.qaw/requirements/` 下的
文档解析后导入数据库的 `requirements` / `requirement_rules` / `requirement_cases` 三张表，
导入是幂等 upsert。表只在 import 实现里用 `CREATE TABLE IF NOT EXISTS` 建，
**不改 `qaw/db/schema.sql` 基线**。Web 需求列表区分“文档来源”与“已导入”两种状态。

## 二、三步 + 打分逐条验收

### 第 1 步：整理业务需求逻辑

- `qaw/core/requirement_service.py`：按上述文档规范读写需求（新建/编辑/删除/改状态/
  规则逐条增删），slug、frontmatter、规则表格式校验均在服务层。
- Web：`/requirements`（列表 + 新建/编辑表单，规则可逐条增删）与
  `/requirements/<slug>`（详情、规则清单、关联接口、关联用例、已导入状态）。
  需求页能看到关联接口的变更状态（复用 endpoints 数据）；`/endpoints` 详情能看到关联需求。
- CLI：`qaw requirement list / create / get / update / import`。
- MCP：`list_requirements` / `create_requirement` / `get_requirement` / `update_requirement`。

### 第 2 步：需求 → 可执行测试用例 + 导出

- `qaw/core/requirement_case_service.py`：按规则逐条生成用例 spec。
  每条规则至少 1 条正向用例；规则带边界/枚举信号时另生成 1 条边界用例。
  每条用例含中文标题、关联需求与规则 ID、前置条件、调用步骤、断言 expr、关联接口。
- 生成用例以 `submit_draft` 的 pytest_case 草案形式进入 `/drafts`，走同样的 4 道门禁
  （ruff / AST / pytest --collect-only / 单条试跑）与人工确认落盘，不另造写入路径。
- 需求页一键“生成用例”：展示待确认的用例清单，可逐条勾选后批量提交为草案。
- 导出（纯读，不写仓库）：需求详情页与 CLI 支持 Markdown / JSON / CSV 三种格式，
  均有测试覆盖。CLI：`qaw requirement-case export <project_id> <slug> --fmt markdown|json|csv -o <文件>`。
- 能力匹配：按词元归一化匹配能力目录（camelCase 拆分、小写、去复数 s，路径词元须全覆盖），
  渲染裸符号名 + 关键字参数，目标文件取已引入该符号的现有测试文件（AST 扫描 `tests/**/*.py`），
  否则回退 `tests/requirements/test_<slug>.py`。

### 第 3 步：可执行用例 → 接口自动化测试工程

- `qaw/core/api_test_gen_service.py`：输入一条/多条已确认用例（draft 已 applied 或需求生成的用例），
  生成可独立运行的工程：`tests/test_<接口>.py`（真实 httpx 调用，无 `NotImplementedError`）
  + `conftest.py`（base_url 可配、httpx client fixture）+ `requirements.txt`（pytest/httpx）
  + `pytest.ini` + `README.md`。多用例按接口分组，重名函数加后缀。
- 生成物先过门禁（ruff + pytest --collect-only，复用 draft_service 的门禁函数），
  在临时暂存区验证通过后再提供下载：Web 在需求页/草案页提供“导出自动化测试工程 (.zip)”按钮；
  CLI：`qaw apitest export <project_id> --cases <id...>` 或 `--requirement <slug> --out-dir <dir> [--base-url ...]`。
- 关键语义（E2E 发现后修复，见 §五）：
  - 断言里的结果变量指响应体：生成工程把 `resp.json()` 解析结果绑到结果变量上，
    `.status_code` 等响应属性才指 httpx Response，`data.json()` 折叠为体本身。
  - 接口参数名按接口快照的 Schema 取：路径参数 `petId` 能匹配用例里的 `pet_id`，
    查询参数 `tags` 能匹配用例里的 `tag`（camelCase/snake_case/单复数等价匹配）。
  - 导出时把 `conn` / `project_id` 透传到底（CLI 与 Web 需求 zip 原先漏传，导致查不到接口 Schema）。
  - 生成的 `conftest.py` 净化 `NO_PROXY`/`no_proxy` 里的方括号条目（与 `qaw/core/proc_env.py` 同规则），
    否则 httpx 建 Client 会在代理环境下直接报错。
  - 边界信号检测优先级：“不存在/非法”优先于“空”（规则常写“标签不存在时返回空列表”，
    其中“空列表”说的是预期结果而非输入）；不存在断言同时接受空结果与带 message/error 的错误体；
    正向用例无参数时，边界哨兵按接口快照的第一个查询参数名落位。

### 第 4 步：用例打分（入口，不含 AI）

- **一期工作台自身不提供 AI 打分**，不内置任何模型调用，也不复用 `/chat` 助手。
  工作台只提供入口，由外部 agent 工具执行打分。
- 入口两类，同一份数据结构：
  - REST API（`/api/scoring/...`）：取需求文档、取生成用例列表、取已有用例列表与覆盖关系、
    取 rubric、提交打分结果、读历史记录。
  - MCP 工具（与现有 MCP 注册方式一致）：`get_requirement_doc` / `list_generated_cases` /
    `list_existing_cases` / `get_scoring_rubric` / `submit_case_scores` / `list_score_reports`。
- Skill：`qaw/skills/case_scoring/SKILL.md`（评分维度 rubric、输入输出 JSON Schema、
  调用 API/MCP 的步骤、结果写回方式）+ 机器可读 `qaw/skills/case_scoring/rubric.yaml`
  （API 可返回，服务层直接读本文件，不另写一份口径）。
- 打分维度（5 × 20 = 100）：需求规则覆盖度、断言充分性、边界/异常覆盖、
  与需求规则的对应关系是否准确、重复冗余度。每条用例一个分数 + 扣分原因，
  汇总总体分与缺口清单。
- 打分结果落盘与需求一致：`.qaw/requirements/<slug>/scores/<时间戳>.json`（UTC `YYYYMMDD-HHMMSS`，
  同一秒重复提交加 `-2`/`-3` 后缀）+ 同名 `.md` 摘要；不写数据库；API/MCP 能读回历史。
- 外部 agent 接入：先读 `qaw/skills/case_scoring/SKILL.md`，再调 MCP 或 API（见指南 §14）。

## 三、Petstore 端到端验证（/tmp/qa-demo，公开 Swagger Petstore）

需求 `req-find-pets-by-tag`（按标签与状态查询宠物），3 条规则 R1–R3，文档在
Demo 项目 `.qaw/requirements/req-find-pets-by-tag/index.md`，关联接口
`GET /v2/pet/findByTags`、`GET /v2/pet/findByStatus`、`GET /v2/pet/{petId}`。

| 环节 | 结果 |
| --- | --- |
| 生成用例 | 6 条：每条规则 1 正向 + 1 边界（R1 标签不存在、R2 非法 status、R3 不存在的 ID） |
| 导出 | Markdown 4689 字节、JSON 11607 字节（6 条用例）、CSV 6 列；CLI 导出标志是 `--fmt`、`--output`/`-o` |
| 草案门禁 + 采纳 | R1 正向用例草案 `draft-62776be9c5f3` 提交 → 确认 → 渲染 → **gate_passed**（ruff、AST、pytest --collect-only 全绿）；`qaw draft apply --approve` 落盘到 `tests/test_petstore.py`，新用例 `test_req_find_pets_by_tag_pet_list_return_r1_ok` 真实跑通（1 passed） |
| 表导入 | `qaw requirement import petstore-demo`：新增 1，更新 0，跳过 0；Web 列表显示“已导入” |
| 接口测试工程 | CLI 导出 7 个文件；**注意**：Demo 接口路径带 `/v2` 前缀而 base_url 也以 `/v2` 结尾，导出须用 `--base-url https://petstore.swagger.io`（不带 `/v2`），否则路径 double |
| 生成工程实跑 | `/tmp/qa-demo/apitest-out` 里 `pytest -q`：**6 passed**（调公开 Swagger Petstore 真实接口） |
| 打分闭环 | 确定性假打分器（不调模型）经 API 走完全程：取文档 → 取 6 条生成用例 → 取已有用例与覆盖关系（R1 已有 1 条已采纳草案，R2/R3 为空）→ 取 rubric → 提交总分 98（boundary_coverage 扣 2）→ 落盘 `scores/20261207-061659.json` + 同名 `.md` → `GET .../scores` 读回 1 条记录 |
| Web 页面 | `/`、`/requirements`、`/requirements/req-find-pets-by-tag`、`/requirements/req-find-pets-by-tag/cases`、`/drafts`、`/endpoints`、`/suites` 均为 200；需求页 zip 下载 200，解压后 7 个文件齐全 |

## 四、删除清单与“保留但未用”

按用户要求：基线 main `2aaba81`，与三个目标确实无关的代码/页面/文档可以删，
守三条线（不删三个目标依赖的、不删冻结契约文件本身、每次删除后 ruff + 全量 pytest 全绿）。

### 已删除

| 删了什么 | 为什么用不到 | 删后验证 |
| --- | --- | --- |
| `qaw/core/api_test_gen_service.py` 里的 `_build_request` 返回的第二个元组元素（未被任何调用方使用） | 第 3 步生成时多余的返回值 | ruff 全过、pytest 258 passed |

### 保留但未用（拿不准的不删，等用户定）

新链路（需求 → 用例 → 接口测试 → 打分）没有任何引用指向以下功能，但它们是已有产品功能，
不是死代码，按“拿不准不要删”的规则保留：

- `/chat` 与 Web AI 助手（`qaw/interfaces/assistant/`）：第 4 步明确不复用 `/chat` 做打分，
  但助手本身是 Phase 2B 已交付的功能。
- `/defects` 与 `/knowledge` 页面及 `qaw/playbooks/`：失败归因与知识库与本分支三步无链路引用。
- 套件（`/suites`、`suite_service`）：三个目标不依赖套件编排，但套件是 Phase 2B 已交付的功能，
  且与本分支的用例执行有潜在结合点。

## 五、E2E 发现并修复的问题（均已进分支，带测试）

1. 草案渲染往已有文件追加 pytest_case 时缺 `import pytest`（`@pytest.mark` 报 ruff F821）：
   `_render_code` 在 `draft_service.py` 里自动补 import，插入位置按 isort 分区（docstring/注释 →
   `__future__` → stdlib → 第三方字母序 → 第一方），节间空行。
2. 第 3 步路径参数 `petId` 匹配不到用例里的 `pet_id`；查询参数 `tags` 匹配不到 `tag`：
   参数名按原名/snake_case/camelCase/单复数等价匹配（`_lookup_arg` / `_name_variants`），
   并用接口快照 Schema 补全参数名。
3. CLI 与 Web 需求 zip 导出漏传 `conn` / `project_id`：接口 Schema 查不到，参数名回退为用例原名。
4. 生成工程的断言直接对 httpx Response 断言（`data == []` 恒假）：生成工程先把 Response 存到
   `resp`，再把 `resp.json()` 解析结果绑到结果变量；`.status_code` 等属性重写回 Response，
   `data.json()` 折叠为体本身。
5. 生成的 `conftest.py` 在代理环境下建 Client 报错：净化 `NO_PROXY` 里的方括号条目。
6. 边界信号误判：规则写“标签不存在时返回空列表”被判成“空值”，哨兵变成 `''`；
   改为“不存在/非法”优先于“空”；正向无参数时哨兵按接口快照第一个查询参数落位。

## 六、已知限制

- 打分是入口而非能力：一期不提供内置 AI 打分，外部 agent 须自行按 skill 执行；
  假打分器只在测试里存在，不随产品发布。
- 边界用例的断言是固定模板（“空结果或未找到提示”等），不保证与任意真实接口的行为一致；
  生成工程实跑前应用例标题与断言逐条核对，Demo 的 R1/R2/R3 边界已按真实 Petstore 行为校准。
- R3 边界用例（不存在的 ID）在草案流水线里不能直接采纳：Demo 能力 `get_pet_by_id` 返回
  `(状态码, 响应体)` 元组，断言模板按体断言；该用例在接口测试工程里可跑通（404 错误体带 message）。
- 需求文档的 slug 与 id 须手动保持一致；Web 编辑表单不做跨需求的重名校验。
- 套件结果不持久化、知识库未与 `.qa/` 文件同步等 Phase 2B 已知限制不变（见指南 §12）。

## 七、契约变更说明

**无 schema.sql 契约变更。** 本分支不改 `qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、
`qaw/core/errors.py`。表导入所需的 `requirements` / `requirement_rules` / `requirement_cases`
三张表只在 import 实现里用 `CREATE TABLE IF NOT EXISTS` 创建，不动基线建表逻辑。

## 八、门禁结果

- `.venv/bin/ruff check .`：全过。
- `.venv/bin/pytest -q`：**263 passed**，1 warning（Starlette `httpx` 弃用警告，旧有）。
- 新增测试文件：`tests/test_general_workbench_req.py`（16，含接口详情页关联需求展示）、
  `tests/test_general_workbench_cases.py`（15）、`tests/test_general_workbench_apitest.py`（25）、
  `tests/test_general_workbench_scoring.py`（9）、`tests/test_general_workbench_agent_loop.py`（4）。
- MCP 工具共 39 个（17 个核心工具 + 套件 2 个 + Apifox 2 个 + 需求 5 个 +
  需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个）。

## 九、参考仓库借鉴点

只参考思路，未照搬代码（未整段复制任何仓库的代码；许可证与署名按各仓库要求处理）。

### 1. chenjunda0901/api-pilot（MIT）

接口自动化测试平台（FastAPI + Vue 3）：接口管理、用例编写、场景编排、批量执行与测试报告。

- **取了**：执行引擎按职责拆开、每个部件可单测的思路——本分支第 3 步的生成器同样把
  “请求构建 / 断言重写 / 参数名归一化 / 门禁复用”拆成独立小函数，各自有单测；
  五层变量作用域的“就近覆盖”思想体现在生成工程 `base_url` 的覆盖顺序
  （环境变量 > 导出时传入 > 默认值）；报告按用例汇总预期/实际/证据的做法与本分支
  的失败归因证据 Markdown 对应。
- **没取**：整套平台形态（JWT 双 Token、项目成员权限、审计日志、Mock 服务器、Cron 定时、
  Vue 前端、Prometheus 指标）——本分支是给单个工作台加一条 AI 可走的闭环，不是重做一个
  多租户平台；它的 SSRF 白名单与幂等/限流与本分支的本地执行模型无关。

### 2. 99Like-wjj/AITestHub（MIT）

开源 AI 测试协作平台：用 MCP 和配套 Agent Skills 串联需求、用例评审、UI 自动化、
API 回归、证据报告与缺陷复测。核心理念与本分支一期定位最接近。

- **取了**：平台不管 AI、只管数据流转与执行的分工（本地 AI 做分析/写用例，平台做
  执行与记录）；“一个任务一份 skill”的组织方式（本分支现有一份打分 skill +
  一份编写/调整 skill，各带机器可读 Schema）；修订冻结语义——用例计划固定已批准的
  修订、历史运行引用执行时的版本（本分支的草案状态机 + `applied` 才可导出与执行
  是同一思想的轻量版）；缺陷 ↔ 执行结果 ↔ 复测的关联链路（本分支的失败归因
  `create_defect_from_run` 带回归用例清单）；MCP 作为本地与平台交换数据的唯一契约。
- **没取**：UI 自动化（Ego + 浏览器执行）、多角色权限与账号体系、附件/证据文件通道、
  在线 AI 工作台——本分支只做接口测试闭环，不做 UI、不做多人权限；它的“本地回传 UI 结果”
  模式与本分支“平台内执行 pytest”的模型不同。

### 3. zimo-gitbase/platform（README 未标明许可证，只参考思路，不复制代码）

全自动智能测试平台：解析 → 环境 → 发现 → 生成 → 编排 → 执行 → 缺陷 → 修复提示 → 报告。

- **取了**：整条闭环的叙事与阶段划分（本分支的 skill 闭环步骤与之一致）；
  “生成物先过静态门禁才落版”（本分支的 4 道门禁 + 显式批准采纳是同一条红线，
  且更严：落盘还要 `approved=True`）；三向追溯（需求 ↔ 用例 ↔ 缺陷，本分支用
  需求文档 + 用例 id + 缺陷归因的关联实现）；需求升版自动重生成受影响用例的思路
  （本分支的生成是确定性的，文档改了重新生成即同一批 id，待复核语义由草案状态机承担）；
  Flaky 诚实原则（同用例既过又败只打标、绝不改判通过——本分支的归因只给分类与证据，
  不改执行结果）。
- **没取**：内置大模型（经 magpie 直连做需求拆分/语义升级）——与本分支一期
  “工作台自身不提供 AI 能力”定位直接冲突，不取；安全扫描五引擎、性能压测、故障演练、
  Fuzz、UI 元素库、数据工厂——超出本分支范围；失败自动建缺陷（免审批）——
  本分支只产缺陷草稿 + 回归建议，不自动建单。

## 十、AI 闭环：外部 agent 全程无点击（新增）

目标：平台支持由 AI 编写、调整接口测试用例，而不是让人一个个去点。
人工手动修改保留（页面编辑、CLI 都已有），主流程能由 AI 走完。

### 入口覆盖检查（API 与 MCP 同一份数据结构）

| 闭环步骤 | 入口 | 状态 |
| --- | --- | --- |
| 读需求文档 | `GET /api/scoring/requirements/{slug}/doc`、MCP `get_requirement_doc` | 已有 |
| 生成用例 | `POST /api/agent/requirements/{slug}/cases/generate`、MCP `generate_requirement_cases` | **新增 API** |
| 读已有用例与覆盖关系 | `GET /api/scoring/.../cases/existing`、`GET /api/agent/cases[/{id}]`、MCP `list_existing_cases` / `search_cases` / `get_case_detail` | **新增 API** |
| 提交草案 | `POST /api/agent/drafts`、MCP `submit_draft` | **新增 API** |
| 确认草案 | `POST /api/agent/drafts/{id}/confirm`、MCP `confirm_draft` | **新增 API + MCP** |
| 渲染过 4 道门禁 | `POST /api/agent/drafts/{id}/render`、MCP `render_and_check_draft` | **新增 API** |
| 读草案 | `GET /api/agent/drafts/{id}`、MCP `get_draft` | **新增 API + MCP** |
| 采纳落盘 | `POST /api/agent/drafts/{id}/apply`（体必须 `{"approved": true}`）、MCP `apply_draft(approved=True)` | **新增 API + MCP** |
| 执行 | `POST /api/agent/runs`、MCP `run_pytest_scope` | **新增 API** |
| 读执行结果 | `GET /api/agent/runs/{run_id}`、MCP `get_run_result` | **新增 API** |
| 读失败归因 | `POST /api/agent/defects/from-run`、MCP `create_defect_draft` | **新增 API** |
| 导出自动化测试工程 | `POST /requirements/{slug}/apitest.zip`、`POST /drafts/{id}/apitest.zip` | 已有 |
| 提交打分 | `POST /api/scoring/requirements/{slug}/scores`、MCP `submit_case_scores` | 已有 |

新增文件：`qaw/interfaces/web/routes/agent_api.py`（前缀 `/api/agent`）、
`qaw/interfaces/mcp/draft_tools.py`（`get_draft` / `confirm_draft` / `apply_draft`）。

### 关键判定（写进 skill）

- **需求文档写入口不对外部 agent 开放**：需求文档是测试 oracle（判定对错的依据），
  AI 改需求等于自己改考卷，会让失败“消失”而不是被修复。外部 agent 只能读；
  读到需求与实现矛盾、规则写错/缺失时停下来问人，由人改文档后再重新生成。
  MCP 上现有的 `create_requirement` / `update_requirement` / `import_requirements`
  是给人用的管理入口，不在编写 skill 的调用表里，遵循 skill 的 agent 不得调用。
- **用例删除不对外部 agent 开放**：删用例是破坏性操作，人用 Git 做；需要删时停下来问人。
- **采纳红线不变**：草案提交先过 spec 结构校验；落盘前必须确认 + 渲染 + 4 道门禁全绿；
  采纳一步须由调用方显式传 `{"approved": true}`，缺省或 false 时服务层直接拒绝，
  绝不默认自动落盘。草案正确的顺序是提交 → 确认 → 渲染 → 采纳（渲染要求
  `confirmed` 状态；门禁失败后用 `confirm` 带 `spec_patch` 修 spec 再重新渲染）。
- **失败调整回路**：先读归因再决策——`env_block` 修环境重跑、不改用例；
  `bug` 先判用例错还是接口错，用例错按需求改 spec，接口疑似真缺陷时不改断言迁就错误返回；
  同一用例连续调整 3 轮仍未通过、或同一环境失败重复 2 次时停下来问人。
- **Skill**：新增 `qaw/skills/api_case_authoring/SKILL.md`（完整闭环步骤、每步入口、
  失败调整办法、何时停下来问人）+ 同目录 `schema.json`（`CaseDraftSpec` / `ApplyRequest` /
  `RunRequest` / `RunResult` / `DefectAttribution` / `ScoreSubmit` 的机器可读 Schema）；
  打分 skill 同步新增 `qaw/skills/case_scoring/schema.json`（与服务层校验同一份口径）。

### AI 闭环验证结果（确定性假 agent，不调真实模型）

`tests/test_general_workbench_agent_loop.py`（4 个测试），用本地 Demo 项目
（`services/demo_api.py` 确定性实现，不联网）+ TestClient + 同步 Worker：

- 全闭环：读需求（2 条规则）→ 生成 4 条用例 → 提交 R1 正向草案 → 确认 →
  渲染 **gate_passed** → 缺省 `approved` 调采纳被 400 拒绝（红线验证）→ 确认后显式
  `approved: true` 采纳 → 执行 **1 passed** → 故意把断言改成恒假的 `data == []`
  （`refactor_case`，重走提交 → 确认 → 门禁 → 采纳）→ 执行 **1 failed** →
  读失败归因 **category=bug**，证据含失败断言 → 调整回正确断言 → 重过门禁 →
  重执行 **passed** → 导出 zip（7 个文件齐全）。
- MCP 草案工具：`get_draft` / `confirm_draft` / `apply_draft` 均可用；
  MCP `apply_draft` 缺省 `approved` 同样被拒。
- 非法 spec（无断言）提交被 API 确定性校验拦住（400），不建草案。
