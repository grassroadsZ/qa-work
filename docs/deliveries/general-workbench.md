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
- 外部 agent 接入：先读 `qaw/skills/case_scoring/SKILL.md`，再调 MCP 或 API（见指南 §13）。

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

### 保留但未用（拿不准的不删，等用户定）→ 第二轮已定（2026-12-07）

新链路（需求 → 用例 → 接口测试 → 打分）没有任何引用指向以下功能，但它们是已有产品功能，
不是死代码。第一轮按“拿不准不要删”的规则保留；第二轮用户已逐项定性（见 §十一）：

- `/chat` 与 Web AI 助手（`qaw/interfaces/assistant/`）：**搁置**——用户 2026-12-07 14:54 明确
  不删、不改、不接新链路。第 4 步明确不复用 `/chat` 做打分，AI 闭环走 `/api/agent` + MCP。
- `/defects`：**搁置**——同上，不删、不改、不接新链路；失败归因数据仍供调整回路读取
  （`POST /api/agent/defects/from-run`），只删页面不删数据也不做。
- `/knowledge` 知识库：**必须保留**（最终方案 §2.3，已定）——外部 agent 获取业务细节与
  业务知识的入口；生成/打分/调整前 skill 强制先检索知识库，见 §十一.5。
- 套件（`/suites`、`suite_service`）：**必须保留**（最终方案 §2.4，已定）——场景分类与
  编排的载体，一个套件 = 一个业务场景；第二轮新增 `requirement_slug` 归属与 MCP `create_suite`，
  见 §十一.6。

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
- 套件结果不持久化等 Phase 2B 已知限制不变（见指南 §16）；知识库仍以后台表存储，
  未与 `.qa/` 文件同步，且无独立 source 字段（见 §十一.8 已知限制 F8）。
- MCP 的 `create_requirement` / `update_requirement` 仍注册存在（见 §十一.8 已知限制 F6）：
  需求文档写入口不对外部 agent 开放目前靠 skill 约定与 REST 侧无写端点，服务端不拦截直接调用。
- 需求升版影响清单是当前版本的全量关联，不是新旧规则逐条 diff（旧版文档不保留），见 §十一.8。
- 执行快照的需求关联优先用已采纳草案 spec.notes 的来源标记，查不到时记 null，见 §十一.8。

## 七、契约变更说明

**无 schema.sql 契约变更。** 本分支不改 `qaw/db/schema.sql`、`qaw/models/`、`qaw/adapters/base.py`、
`qaw/core/errors.py`。表导入所需的 `requirements` / `requirement_rules` / `requirement_cases`
三张表只在 import 实现里用 `CREATE TABLE IF NOT EXISTS` 创建，不动基线建表逻辑。
第二轮同样不改 `schema.sql`：套件归属需求的 `requirement_slug` 列由 `suite_service` 在运行期
用 `ALTER TABLE ... ADD COLUMN` 补列（老库首次访问时补齐）；执行快照只写 `runs.params_json`
的 `snapshot` 键，不新增列、不改表结构。

## 八、门禁结果

- `.venv/bin/ruff check .`：全过。
- `.venv/bin/pytest -q`：第一轮 **263 passed**，1 warning（Starlette `httpx` 弃用警告，旧有）；
  第二轮补齐待补项后 **344 passed**（同 1 个旧有警告），见 §十一.9。
- 新增测试文件（第一轮）：`tests/test_general_workbench_req.py`（16，含接口详情页关联需求展示）、
  `tests/test_general_workbench_cases.py`（15）、`tests/test_general_workbench_apitest.py`（25）、
  `tests/test_general_workbench_scoring.py`（9）、`tests/test_general_workbench_agent_loop.py`（4）。
  第二轮新增：`tests/test_traceability.py`（15）、`tests/test_skill_versioning.py`（11）、
  `tests/test_requirement_validate_ssrf.py`（39）、`tests/test_revision_freeze.py`（5）；
  另有 11 个新增测试落在既有测试文件里（草案门禁修复与闭环回归），合计 344 passed。
- MCP 工具共 40 个（17 个核心工具 + 套件 3 个 + Apifox 2 个 + 需求 5 个 +
  需求用例 4 个 + 打分 6 个 + 草案确认/采纳 3 个；第二轮套件新增 `create_suite`，39 → 40）。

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

---

## 十一、第二轮：方案待补项补齐（2026-12-07）

本轮把最终方案（`~/workspace/qa-work/general-workbench-final-plan.md`，不在仓库里）
附录里的全部“待补”项补齐，仍在 `feat/general-workbench` 分支上，不合并 PR #4。
产品代码只动本轮清单内的文件；`/chat` 与 `/defects` 相关产品文件未动；`schema.sql` 未动。

### 11.1 追溯矩阵与需求升版影响分析

- 新增 `qaw/core/traceability_service.py`（799 行）+ 页面 `GET /requirements/traceability`
  （模板 `qaw/interfaces/web/templates/traceability.html`，导航栏新增“追溯矩阵”入口）。
  矩阵行 = 需求，列 = 用例 / 代码 / 缺陷 / 最近结果 / 覆盖状态 / 套件：
  无用例的需求标“未覆盖”；已采纳用例按来源标记归属（不再按目标文件推断）；
  最近结果直接读运行记录，不再依赖手动索引同步；无关联需求的缺陷单独列为“孤儿缺陷”，
  提示补链；套件作为一列展示覆盖状态，未归属需求的套件同样可见。
- 需求升版影响分析：需求 `version` 升版后，关联用例标 `needs_review`、已生成代码标 `stale`、
  受影响套件列出；影响清单落到需求文件夹下 `impact/v<版本>.md` + 同名 `.json`（可进 Git），
  复核后可清除。入口：CLI `qaw requirement impact` / `qaw requirement impact-resolve` /
  `qaw requirement traceability`；Web 在需求详情页与追溯矩阵页有“分析影响 / 复核清除”按钮。
- 覆盖：`tests/test_traceability.py`（15 个测试，含 Web 页、CLI、MCP 套件过滤与运行结果回显）。

### 11.2 Skill 版本化

- 两份 skill 均为 `1.0.0`：`case_scoring@1.0.0`、`api_case_authoring@1.0.0`；
  `qaw/skills/case_scoring/rubric.yaml` 与两份 `schema.json` 带 `version` 字段，
  与 skill 版本同步冻结。
- 新增 `qaw/core/skill_versions.py` 注册表：唯一事实来源，REST（`/api/agent`、`/api/scoring`）
  与 MCP 共用同一份当前版本与支持版本列表，不各自写一份。服务端校验 agent 声明的
  `skill_version`：接受 `1.0.0` 与 `case_scoring@1.0.0` 两种写法；不支持的版本返回中文
  `VALIDATION_ERROR`，不静默按新版执行；缺省（未传/空串）按当前版本处理并记录下来。
- 打分落盘记录带 `skill_version`（JSON 与 Markdown 摘要均写明）；生成入口
  （`POST /api/agent/requirements/{slug}/cases/generate`、MCP `generate_requirement_cases`）
  同样校验 `skill_version` 并在响应里回显解析后的版本。
- MCP 工具数 39 → **40**：新增 `create_suite`（见 11.6）；套件工具现为
  `list_suites` / `run_suite` / `create_suite` 共 3 个。
- 覆盖：`tests/test_skill_versioning.py`（11 个测试，含注册表、rubric/schema 版本字段、
  打分提交缺省/拒绝/接受三路、生成入口校验、知识库读入口可达、MCP 版本校验与 `create_suite`）。

### 11.3 已批准修订冻结 + 执行快照

- 已采纳用例的修订冻结：`draft_service.py` 在提交、确认、采纳三处拦截——已采纳
  （`applied`）用例原地改 spec 时返回中文 `VALIDATION_ERROR`，提示走 `refactor_case`
  新草案生成新版本；`refactor_case` 采纳后该用例同样进入冻结态。人工在 `/drafts`
  详情页编辑已采纳用例的 spec 同样被拦截，不留旁路。
- 执行快照：`runner_service.build_execution_snapshot` 在执行时刻采集一次，
  写进运行记录 `params_json["snapshot"]`：需求版本（关联需求 slug + 执行时读到的 version）
  + 各用例文件的 sha256（执行开始时的文件字节）+ 采集时间。历史记录的快照永不回溯修改；
  读回走现有 `get_run` / `GET /api/agent/runs/{run_id}` 的 `params.snapshot`。
  不动 `schema.sql`、不改 `qaw/models/` 契约。
- 覆盖：`tests/test_revision_freeze.py`（5 个测试）。

### 11.4 需求格式校验与 SSRF 白名单

- `qaw requirement validate`（CLI + 需求详情页按钮）：严格校验需求 Markdown 文档格式
  （slug、frontmatter 缺字段、规则表列不对、规则编号不连续、关联接口格式、优先级非法等），
  报错指明行与字段；不带 slug 时校验项目下全部需求，任一未通过退出码为 1。
  生成入口先校验，格式漂移的文档直接拒绝生成，不再错生成。
- SSRF 白名单 `qaw/core/ssrf.py`：生成（`api_test_gen_service` 校验 `base_url`）与执行前
  （`worker` 校验运行目标 base_url）各校验一次。拒绝私网 / 回环 / 云元数据地址
  （`169.254.169.254` 等）与非 HTTP(S) 协议、带凭证的 URL；`localhost` 须显式放行
  （调用传 `allow_localhost=True` 或环境变量 `QAW_ALLOW_LOCALHOST=1`），默认拒绝。
  注意：显式拒绝列表不用 `ipaddress.is_private` 判断——本沙箱里公开 Swagger Petstore
  解析到 `198.18.191.74`（基准测试段 `198.18.0.0/15`），`is_private` 会误判为私网而拦掉真接口。
- 生成工程 `conftest.py` 变量作用域规范：`base_url` 覆盖顺序为
  环境变量 `PETSTORE_BASE_URL` > 导出时传入的 base_url（固化为 `BASE_URL` 默认值）>
  生成器默认值；该顺序同时写进生成工程的 `conftest.py` 注释、生成工程 `README.md` 与指南。
- 覆盖：`tests/test_requirement_validate_ssrf.py`（39 个测试，含格式校验 17 项、SSRF
  拒绝/放行各路、变量作用域顺序与文档一致性）。

### 11.5 知识库最终定位（方案 §2.3，已定，必须保留）

- `/knowledge` 知识库必须保留：最终形态是“工作台内操作 + 外部 agent 操作工作台内容”并存，
  知识库是外部 agent 获取业务细节与业务知识的入口；需求文档是“要测什么”，知识库是
  “测的时候要知道什么”，生成时两者都要读。
- 两份 skill 强制要求：生成用例、打分、调整用例前，先调 `query_knowledge`（MCP）或
  `GET /api/agent/knowledge`（REST；另有别名 `GET /api/knowledge`，同一只读 handler）
  按需求 topic / 关键词检索；检索结果作为上下文进入生成与打分，无相关条目时要在打分缺口里注明。
- `save_knowledge` 写回对外部 agent 开放，新结论可写回，但须带来源——来源靠 `verified_by`
  与正文里的来源说明记录；独立 `source` 字段因需改表未做，见 11.8 已知限制 F8。
- 验收 V13：知识库有 1 条 Petstore 条目，假 agent 先检索再生成（见 11.9）。

### 11.6 套件最终定位（方案 §2.4，已定，必须保留）

- 套件必须保留：场景分类与编排的载体，一个套件 = 一个业务场景（如宠物医院全部读接口、
  宠物医院就诊业务流程）。套件加 `requirement_slug` 归属字段：一个需求可有多个场景套件，
  需求升版时沿追溯链标记受影响的套件，追溯矩阵里套件列展示覆盖状态。
- `requirement_slug` 存在 `suites` 表运行期补列（`suite_service` 首次访问时
  `ALTER TABLE ... ADD COLUMN`），不动 `schema.sql`；创建/编辑/按需求过滤/展示均走该列。
- 外部 agent 可经 `POST /api/agent/suites` 与 MCP `create_suite` 按场景编套件，
  归属需求记在 `requirement_slug` 列；套件执行结果按套件汇总，失败定位到套件内具体步骤。
- 验收 V14：`宠物医院-全部读接口`（4 步）与 `宠物医院-就诊业务流程`（recipe + 2 步）
  两套件执行通过，失败定位到 `failed_step_index: 1`（见 11.9）。

### 11.7 `/chat` 与 `/defects`：搁置（2026-12-07 14:54 用户明确）

- `/chat` 与 `/defects` 不删、不改、不接新链路。本轮未动这两个页面的任何产品文件，
  不再列为待决策项；失败归因数据仍供调整回路读取（`POST /api/agent/defects/from-run`），
  只读数据、不接页面链路。
- 本节写明后，§四“保留但未用”的“等用户定”表述已过时，见 §四更新。

### 11.8 Petstore 验证中发现并修复的问题（第二轮）

| 编号 | 问题 | 修复 |
| --- | --- | --- |
| BUG-1 | `refactor_case` 渲染往已有文件追加同名函数，ruff 报 F811，调整回路永远过不了门禁 | 渲染改为 AST 替换同名旧函数（定位旧函数起止行含装饰器，整段替换，其余内容原样保留）；V7 在真实工作台复现打通 |
| BUG-2 | 能力目录无登记时生成注定 `gate_failed` 的草案（调用不存在的能力） | 无能力登记时生成 `pytest.skip` 占位用例：门禁可过、缺口以跳过形式可见，不再产出注定失败的草案 |
| F3 | 追溯矩阵按目标文件推断用例归属、最近结果依赖手动索引同步，归属与结果都可能错 | 按来源标记（已采纳草案 spec.notes 的来源标记）归属；最近结果直接读运行记录 |
| F4 | CSV 导出列数与方案 §6.3 不一致 | 按方案改为 6 列：用例 id、标题、规则、关联接口、断言、状态 |
| F5 | `requirement create --rules` 传入未知键时静默接受 | 未知键直接报错，拒绝建需求 |
| F7 | 生成工程缺 `generated` mark 注册，跑用例时 pytest 报未知 mark 警告 | 生成工程 `pytest.ini` 注册 `generated` mark |

### 11.9 第二轮已知限制（全部保留，不在本轮解决）

- **F8**：知识库无独立 `source` 字段——写回来源目前靠 `verified_by` 与正文记录；
  独立字段需改表（`schema.sql`），本轮未做。
- **F6**：MCP 的 `create_requirement` / `update_requirement` 仍注册存在。需求文档写入口
  不对外部 agent 开放目前靠 skill 约定（调用表里无此工具）与 REST 侧无写端点；
  不遵守 skill 的 agent 可直接调用 MCP 工具改需求，服务端不拦截。
- 边界断言仍是固定模板（见 §六）；R3 边界用例在草案流水线不能直接采纳（见 §六）。
- 影响清单是当前版本的全量关联，不是新旧规则逐条 diff——旧版需求文档不保留，无法逐条比对。
- 执行快照的需求关联优先用已采纳草案 spec.notes 的来源标记，查不到时记 null。

### 11.10 Petstore Demo 端到端验证 V1–V14（第二轮复核）

Demo 项目 `/tmp/qa-demo`，公开 Swagger Petstore，需求 `req-find-pets-by-tag`（3 条规则 R1–R3）。

| 验收项 | 结果 |
| --- | --- |
| V1 需求文档 + 格式校验 | 通过：文档落 `.qaw/requirements/req-find-pets-by-tag/index.md`，`qaw requirement validate` 返回通过 |
| V2 需求 → 用例 | 通过：按规则生成 6 条（每条规则 1 正向 + 1 边界），见 §三，数字不变 |
| V3 门禁与采纳 | 通过：至少 1 条草案 4 道门禁全绿，显式 `approved: true` 落盘；缺省 `approved` 被 400 拒绝，见 §三 |
| V4 三种格式导出 | 通过：Markdown / JSON / CSV 内容一致（6 条；CSV 现为方案规定的 6 列），见 §三 |
| V5 接口测试工程实跑 | 通过：导出 zip 解压后 `pytest -q` 6 passed（调真实 Swagger Petstore），见 §三 |
| V6 打分闭环 | 通过：确定性假打分器经 API 走完全程，读回 1 条记录（总分 98），见 §三 |
| V7 AI 闭环（修 BUG-1 后） | 通过：真实工作台复现打通——`refactor_case` 改坏断言 → 渲染全绿 → 采纳 → 执行失败 → 再 `refactor_case` 修好 → 渲染全绿 → 采纳 → 执行 passed |
| V8 追溯矩阵 | 通过：矩阵页展示需求 × 用例/代码/缺陷/最近结果/覆盖状态，无用例需求标“未覆盖”，孤儿缺陷提示补链 |
| V9 需求升版影响分析 | 通过：升版后关联用例标 `needs_review`、已生成代码标 `stale`，影响清单可查看、可复核清除 |
| V10 红线 | 通过：出示 skill 调用表——需求文档写入口与用例删除均不在表内；但 MCP 服务端仍注册 `create_requirement` / `update_requirement`，残余风险见 11.9 的 F6 |
| V11 门禁 | 通过：`ruff check .` 全过；`pytest -q` **344 passed**，1 个旧有 Starlette 警告 |
| V12 文档 | 通过：交付文档（本文件）、README、USER_GUIDE、评审包齐全；两份 skill 带版本号 `1.0.0` |
| V13 知识库 | 通过：知识库 1 条 Petstore 条目，假 agent 先检索（`query_knowledge`）再生成 |
| V14 套件即场景 | 通过：`宠物医院-全部读接口`（4 步）与 `宠物医院-就诊业务流程`（recipe + 2 步）两套件执行通过，失败定位到 `failed_step_index: 1` |

### 11.11 本轮改动文件（相对 PR #4 原提交 `a11333a`）

新增文件：

- `qaw/core/traceability_service.py`（799 行）：追溯矩阵与升版影响分析。
- `qaw/core/skill_versions.py`（108 行）：skill 版本注册表（REST 与 MCP 共用）。
- `qaw/core/ssrf.py`（205 行）：SSRF 白名单校验（生成与执行前各一次）。
- `qaw/interfaces/web/templates/traceability.html`：追溯矩阵页。
- `tests/test_traceability.py`（15）、`tests/test_skill_versioning.py`（11）、
  `tests/test_requirement_validate_ssrf.py`（39）、`tests/test_revision_freeze.py`（5）。

主要改动文件：`qaw/core/draft_service.py`（修订冻结三处拦截、`refactor_case` AST 替换）、
`qaw/core/requirement_service.py`（`validate`）、`qaw/core/requirement_case_service.py`
（`pytest.skip` 占位、CSV 6 列、`--rules` 未知键报错）、`qaw/core/api_test_gen_service.py`
（SSRF 校验、`pytest.ini` 注册 `generated` mark、conftest 变量作用域）、
`qaw/core/suite_service.py`（`requirement_slug` 运行期补列）、
`qaw/core/runner_service.py` + `qaw/core/worker.py`（执行快照、执行前 SSRF 校验）、
`qaw/core/case_scoring_service.py`（打分落盘带 `skill_version`）、
`qaw/interfaces/cli/requirement_cli.py`（`validate` / `impact` / `impact-resolve` / `traceability`）、
`qaw/interfaces/cli/suite_cli.py`（套件归属需求过滤）、
`qaw/interfaces/mcp/suite_tools.py`（新增 `create_suite`）、
`qaw/interfaces/mcp/requirement_case_tools.py` 与 `qaw/interfaces/mcp/scoring_tools.py`
（skill_version 校验与回显）、`qaw/interfaces/web/routes/requirements.py`
（追溯矩阵页、影响分析、validate 按钮）、`qaw/interfaces/web/routes/agent_api.py`
（知识库读入口与别名、skill_version 校验、套件创建）、
`qaw/interfaces/web/routes/suites.py`（套件归属需求展示与过滤）、
`qaw/skills/case_scoring/`（`SKILL.md`、`rubric.yaml`、`schema.json` 带版本）、
`qaw/skills/api_case_authoring/`（`SKILL.md`、`schema.json` 带版本）、
`qaw/interfaces/web/templates/base.html`（导航栏追溯矩阵入口）、
`qaw/interfaces/web/templates/requirement_detail.html`（追溯矩阵与 validate 入口）、
`qaw/interfaces/web/templates/suites.html` 与 `suite_detail.html`（归属需求展示）。
文档：本文件、`docs/changelog/review_packet_feat-general-workbench.md`（重新生成）、
`README.md`（MCP 工具数 39 → 40）、`docs/USER_GUIDE.md`（新增 §14 追溯矩阵与 §15 skill 版本化）。

门禁：`.venv/bin/ruff check .` 全过；`.venv/bin/pytest -q` **344 passed**，1 个旧有
Starlette 警告。评审包见 `docs/changelog/review_packet_feat-general-workbench.md`。
