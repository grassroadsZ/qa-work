# qa-work 平台

对话驱动的测试用例平台。方案见 [docs/设计方案.md](docs/设计方案.md)，M1-M6 已完成（资产/对话生成/执行报告/变更同步/include+账号池+自定义函数+批量并发/知识库+存量导入+CI通知+MCP）。

## 环境要求

| 依赖 | 版本 | 说明 |
|---|---|---|
| Python | >= 3.9（已验证 3.9.25 / 3.12） | macOS 自带 3.9 可直接用；3.9 会自动多装 eval_type_backport |
| Node.js | >= 20（已验证 24） | 仅构建前端时需要；构建产物由后端托管，运行期不需要 Node |
| npm | >= 10 | 随 Node 自带 |
| Git | 任意较新版本 | 平台用 git 管理资产仓库 |

后端主要依赖（requirements.txt）：FastAPI、uvicorn、SQLAlchemy 2、pydantic 2、
openai-agents、httpx、PyYAML、python-docx、openpyxl、cryptography。
依赖均带版本上限防上游破坏性变更；其中 openai-agents==0.8.4（支持 Python 3.9 的
最后一版）+ openai>=2.19,<2.45 + pydantic<2.14 为已验证组合（openai 2.46 起与
agents 0.8.4 不兼容，真实模型路径会 500），不要单独升级其中任一包。
前端主要依赖（frontend/package.json）：Vue 3.5、Nuxt UI 4.13、Tailwind CSS 4.3、Vite 6。

## 启动
```bash
# 1. 后端依赖（Python 3.9+）
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# 2. 前端构建（Node 20+，只需构建一次，改前端后重跑）
cd ../frontend && npm install && npm run build
# 3. 启动后端（托管前端页面 + API）
cd ../backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
打开 http://127.0.0.1:8000

日常用脚本（macOS/Linux）：
```bash
bash scripts/start.sh    # 启动（首次自动装依赖+构建前端）
bash scripts/stop.sh     # 停止
bash scripts/update.sh   # 一键更新：git pull + 后端依赖 + 前端 build + 重启
backend/.venv/bin/python scripts/ui-check.py  # UI 交互验收：逐个弹窗点击断言可见、toast 可见、Apifox 两服务保存、默认路径与同步自动提交回归（需先装 playwright + chromium）
```

## 前端
Vue 3 + Nuxt UI v4（@nuxt/ui，Reka UI + Tailwind CSS v4，纯 Vue+Vite 集成：vite 插件 + vue-plugin + UApp），左侧菜单栏上下结构：左侧 240px 白色固定侧边栏（标识/项目选择与新建编辑删除/垂直菜单/底部模型状态，组件 frontend/src/components/AppSidebar.vue），右侧大标题页名条 + 内容区。界面按 90/8/2 配色（白/#F5F5F7 底板、深墨排版、深青 #0e6b5c 单一强调）、8px 间距网格、同心圆角（卡片 16/按钮输入 10/标签胶囊）、240ms 阻尼动效，移动端侧边栏收进汉堡抽屉。主题在 `frontend/src/style.css`（@theme brand 深青色板 + --ui-* 变量 + 动效）与 `frontend/vite.config.js` 的 ui 选项；图标 Lucide 本地打包（clientBundle scan，不依赖 Iconify CDN）；消息走 useToast、确认框走 `frontend/src/ui.js` 全局状态 + App 内 UModal。改完前端需 `cd frontend && npm run build`，后端托管 dist。
侧边栏项目卡片显示当前项目资产仓库完整路径。新建项目时资产仓库路径可留空（自动建到
用户主目录 `~/qa-work-assets/<项目名slug>/`（目录撞车自动加后缀 -2/-3，不覆盖已有目录），创建成功提示完整路径）；填相对路径按用户主目录解析
（不按后端启动目录），`~/` 自动展开。侧边栏「编辑项目」可改项目名与资产仓库路径
（改路径在新目录初始化资产结构，旧目录保留不动、资产不自动迁移）。
侧边栏「删除项目」只删平台运行时数据（对话/草案/执行/审计等），资产 Git 仓库保留在磁盘上；要彻底清除再手动删资产目录。

## 需求评审（生成功能用例前）
需求不是直接拆用例：计划段先做结构化需求评审再出生成计划。评审四维——
完整性（缺失的规则/边界/异常流）、一致性（与历史需求/知识库冲突，呈现双方口径与出处）、
可测性（及时/正常等不可验证表述）、风险（资金冻结/状态流转/并发重复提交/交易时段），
每项标严重程度。需要拍板的形成疑问清单（问题 + 为什么重要/影响哪些用例 + 建议默认口径），
计划卡里逐条填写回答、一键采纳建议默认、或标记暂不处理（留痕），回答可先保存不生成。
高严重程度疑问未回答时确认生成被阻断（接口返回 409、对话文本确认同样阻断、
计划自动确认也不绕过）；可显式「带疑问继续」强制跳过，对话与需求文档均留痕。
确认生成时回答追加写回需求文档「澄清记录」小节并 git commit，同时生成知识草案
（采纳后落知识库），澄清结论带入功能用例生成上下文。mock 模式走规则评审替身
（缺失关键词/模糊表述/金融风险点），计划卡明示「mock 规则评审」；
配置 Magpie 后由需求评审 Agent 输出同样的结构化评审。接口用例生成/修订/知识问答不受影响。

## 需求点（需求 → 需求点 → 功能用例 → 接口用例）
评审同时把需求拆成需求点：每点一条可独立验证的业务规则（标题/规则/边界异常/来源段落），
计划卡里可增删改（途中补充），确认生成时落盘 `requirement-points/RP-0001.md`
（frontmatter：编号/标题/来源需求/状态/关联知识；正文：业务规则/边界异常/澄清结论）并 commit，
功能用例按需求点分组生成、frontmatter 带 `requirement_points: [RP-xxxx]`、验证点标注所属需求点。
左侧栏「需求点」页是追溯视图：每点覆盖状态（已覆盖/未覆盖/需复查/已废弃）、
关联功能用例与接口用例链；可手动新增需求点、AI 补点（补充文字拆候选点逐条确认）、
编辑需求点。改规则/边界后关联功能用例经 impacts 标记需复查，一键生成/修订对应草案
（多条关联逐条出草案，全部采纳后需复查关闭）。存量功能用例无需求点关联不报错、不计入覆盖；
声明了不存在的 RP 编号会被门禁拦截。mock 按金融关键词/规则句拆点，真实模式 Agent 输出同一结构。

## dev-mock（模拟券商服务，M1-M5 自测）
```bash
cd dev-mock && ../backend/.venv/bin/python -m uvicorn app:app --port 9001
```

## AI 模型（M2）
推荐在平台「设置」页配置 Magpie 网关：全局默认（网关地址/API Key/默认模型/审稿模型）
+ 每个 Agent 可单独覆盖模型（也可覆盖网关地址/Key），保存热生效不重启，
可先「测试连接」拉模型列表再下拉选。界面配置存平台数据库（Key 用
`QA_WORK_SECRET_KEY` 加密，无密钥明文兼容并在界面提示），不进 Git、只回脱敏掩码；
删除界面配置即恢复下层。优先级：界面配置 > 环境变量
`MAGPIE_BASE_URL/MAGPIE_API_KEY/MAGPIE_MODEL`（reviewer 另配 `MAGPIE_REVIEWER_MODEL`）
> `config.yaml` 的 `ai.base_url/api_key/model`（参考 config.example.yaml）。
未配置时自动走 mock 本地规则生成器替身，同一状态机/草案/门禁链路，
界面与 `/api/health` 会标注 `ai_mode: mock`。
接口用例 writer 不自己探索接口库：生成/修订/自愈前平台预取注入关联功能用例全文、
计划（或当前草案）选中接口的字段表全文与可用函数清单，writer 只保留
`get_contract`（补查计划外接口，最多 2 次）+ `create_draft` 两个工具；
小模型多轮不提交时平台自动兜底重试一次（只给 `create_draft`、3 轮、必须立即提交），
仍失败报人话错误，不靠加大轮次掩盖。

## 执行与报告（M3）
环境页新建环境是结构化表单（不用手写 JSON）：服务地址行编辑（服务名下拉来自
已配置 Apifox 服务）、公共请求头键值行、
数据库连接（MySQL 填主机/端口/库名/只读账号/密码，SQLite 填文件路径，PostgreSQL 暂未支持；
「测试连接」保存前验证，失败报人话原因；DB 断言与 SQL 参数来源只读查询，
驱动 PyMySQL 随 requirements 安装）、账号池、失败通知 Webhook
（企微/飞书自动识别）。示例有「填 MySQL 示例」与「dev-mock 示例（仅本地演示）」。
数据库密码用 `QA_WORK_SECRET_KEY` 加密存储（无密钥明文兼容），回显一律掩码，
编辑保留 `***` 不改原值；旧环境 JSON 数据（`{type: sqlite, path}` / `{url}` 连接串）
兼容读入表单。
登录不配在环境里：需要登录的接口用例把登录接口写成 setup 第一步并标
`login: true`，extract 提取 token，后续步骤 headers 用 ref/bearer 函数引用；
cookie 登录响应 cookie 自动携带。不同系统（用户端/管理后台）各写各的登录前置，
可 include 登录子用例复用，模板见 docs/examples/login-用户端.yaml 与
docs/examples/login-管理后台.yaml。同一批次同环境+同登录请求只真正登录一次，
提取变量与 cookie 缓存复用（报告标注复用），401 自动重登刷新；巡检传
login_case_id 指定登录前置用例，整批只登一次。
接口用例页选环境点「执行」，报告在 `data/reports/<project_id>/<时间>-<AC>-exec<id>/`
（report.json/report.html，不进 Git，密码/token/身份证/银行卡脱敏），报告页可展开步骤明细、
失败标红、点「AI 分析失败」分流缺陷/用例问题/环境问题（mock 规则替身，配置网关走失败分析 Agent）。

## 接口库同步与变更传导（M4）
接口库页「Apifox 服务配置」填每服务的分享链接+分享密码（密码用环境变量
`QA_WORK_SECRET_KEY` 加密存平台数据库、无密钥明文兼容并提示，返回一律脱敏）。
「同步 Apifox」走分享页认证（shared-doc-auth）→提取 api-* 链接→并发下载 .md→
提取内嵌 OpenAPI YAML，全量替换 `contracts/<服务>/markdown|openapi|api-index.json`
（manifest/接口索引含时间戳，.gitignore 忽略），工作区不干净中止；
同步后做结构化 diff（接口新增/删除、字段新增/删除/改名/类型/必填变化，
删除接口标破坏性），`contract_syncs` 落库并自动 git commit。
引用了变更接口的接口用例、验证点变更（point_hash/fc_version）波及的接口用例、
references 引用文件变更波及的功能用例进 impacts 影响清单（只存事件，
覆盖状态实时计算）。影响面板可「AI 同步」生成修订草案（变更同步 Agent，
mock 规则做改名映射/必填补参/预期同步）过门禁采纳后关闭、
「确认无需修改」刷齐 covers 并 commit 关闭、「忽略」；
删除接口只提示不生成草案。直接改了资产仓库接口库/需求/功能用例文件时用
「本地变更检测」走同一套 diff+impacts。接口用例页带已过期/待同步徽标。
接口按 Apifox 模块组织：同步时从 llms.txt 目录层级提取模块路径
（如 交易/委托下单，退回文档面包屑/OpenAPI tags/路径分段），记入
api-index.json（落盘目录与 api_key 不变，存量资产自动分组）。
接口库页左侧模块树（服务→模块→子模块带计数）筛选，右侧服务端分页
（每页 20/50/100）+搜索+方法筛选；变更清单按模块分组分页，
影响清单服务端分页，首次导入几百条不再全量渲染。
不在 Apifox 里的自定义接口点「手动添加接口」：表单填服务/模块/方法/路径/
参数/响应字段，或粘贴单个接口的 OpenAPI YAML/JSON 片段，落
`contracts/<服务>/manual/` 并 commit，列表带「手动」徽标，可编辑/删除；
Apifox 同步保留 manual/ 不覆盖，同 api_key 撞车时默认保留手动版并弹窗
提示，可逐条改用 Apifox 版（删手动文件并传导变更）。AI 选接口、门禁、
覆盖率、模块树与分页搜索都包含手动接口。

## 复用 / 账号池 / 自定义函数 / 批量并发（M5）
接口用例 setup 可 `include: AC-0000` 引用子流程（不复制）：`params` 覆盖子用例
constant（可 ref 父步骤/pick_account）、`extract` 把子变量映射回父用例、
`teardown_policy: defer`（默认，子 teardown 延迟到父用例末尾逆序执行）/`skip`；
报告展开子步骤明细（sub_steps），子用例失败定位到具体子步骤。门禁 G9 查循环引用、
深度 ≤3、子用例存在且 active、params/extract 变量存在；子用例变更/deprecated
自动传导 impacts 到所有引用它的父用例（依赖图 `GET /projects/{id}/dependencies`）。
`pick_account` 走 `account_leases` 正式租约（环境+池+账号唯一约束、TTL 600 秒过期
释放、执行结束释放、池空等待 30 秒报环境资源不足），并发不串号。
项目自定义函数放资产仓库 `functions/*.py`（importlib 动态加载、重名项目优先并标注，
`GET /projects/{id}/functions` 与 AI `list_functions` 同源），AST 白名单门禁 G10
禁文件/网络/OS/动态执行，子进程执行 5 秒超时强杀死循环；AI 新增函数走
`custom_function` 草案（`{filename, code}`）采纳落盘。
批量执行 `POST /projects/{id}/execution-batches`（202 后台并发，`ac_ids`/`fc_ids`/
`tags` 筛选、并发数可配），`GET` 批次查进度与按功能用例汇总；接口用例页可勾选
批量执行。功能用例可导出 Markdown/CSV（功能用例页按钮），各操作记 `audit_logs`
（`GET /projects/{id}/audit-logs`），平台数据库每日自动备份到 `data/backups/`
（`GET /api/backups`）。dev-mock 含开户/入金接口供开户入金子流程验收。

## 知识库 / 存量导入 / CI 通知 / MCP（M6）
知识条目存资产仓库 `knowledge/KB-0001.md`（frontmatter：id/title/source_type/
source_ref/effective_date/status/supersedes），六种来源全部走草案→人工采纳→落 Git：
`requirement_distill`（功能用例采纳时自动蒸馏，也可知识库页手动）、
`conflict_ruling`（新需求与知识/历史口径冲突列待确认，双方口径+出处，用户裁决生成
草案，采纳后旧条目 deprecated、supersedes 记录）、`chat_note`（对话消息「存入知识库」）、
`contract_extract`（接口库同步/本地检测后自动提取码值字典，去重）、
`failure_lesson`（报告页确认 AI 分流后沉淀）、`manual`（知识库页人工编写/编辑）。
`search_knowledge` 只返回 active 条目带出处，`search_requirements` 返回历史需求命中
段落+出处日期；正文 `CONFLICT:` 标注在知识库页聚合展示；对话里问「查知识库：…」
走知识问答 Agent 带出处回答（mock 为检索组装）。
对话输入 `@` 联想引用 requirements/functional-cases/knowledge 文件（referenced_files
落库），上下文按 本轮需求>@引用>知识检索>历史需求 优先级组装，超
`context.budget_chars`（默认 12000）从低优先级截断并在计划里提示；生成的功能用例
`references` 记录引用出处。
Excel 存量导入：功能用例页「Excel 存量导入」上传 .xlsx（标题/前置/步骤/预期列映射
容错、表头在前 5 行内找、无表头按顺序兜底），批量生成草案逐条采纳。
CI 触发：`POST /api/projects/{id}/execution-batches` 带 `trigger_type:"ci"` 与
`callback_url`，批次完成后回调结果摘要 JSON（counts/失败用例/报告链接），
`callback_status` 与通知记录可查。回调只有 generic JSON 一种格式
（`type: qa-work-batch-callback`），GitLab/Jenkins 等 CI 用其 generic webhook
接收端解析即可，平台不按 CI 类型区分格式；回调失败（非 2xx/不可达）记
`callback_status=failed` + 原因，不影响批次结论。定时回归：环境页配置（cron 5 段或间隔秒，
项目+环境级、标签/用例筛选、并发），后台调度线程到点触发批次。
失败通知：环境 `webhook_url` 按域名区分企业微信（qyapi.weixin.qq.com，markdown）/
飞书（open.feishu.cn，interactive 卡片）格式，批次/单条失败发摘要（不含敏感数据），
发送失败记 `GET /projects/{id}/notifications` 不阻塞执行。

### MCP Server（外部 Agent 接入）
只读工具 list_projects/list_contracts/get_contract/list_functional_cases/
get_functional_case/list_api_cases/get_api_case/list_functions/search_knowledge/
search_requirements + create_draft（强制门禁：Error 拦截不产草案；通过也只是草案，
人工在平台采纳才写 Git，外部 Agent 不能直接写资产仓库）。stdio JSON-RPC 最小实现，
无额外依赖。启动：
```bash
cd backend && .venv/bin/python -m app.mcp_server
# 可选环境变量 QA_WORK_DATA_DIR（平台数据目录，默认 ./data）、QA_WORK_PROJECT_ID（默认项目）
```
客户端配置示例（Claude Code `.mcp.json` / 通用 mcpServers）：
```json
{
  "mcpServers": {
    "qa-work": {
      "command": "/path/to/qa-work/platform/backend/.venv/bin/python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/path/to/qa-work/platform/backend",
      "env": { "QA_WORK_PROJECT_ID": "1" }
    }
  }
}
```

## 通用任务 Agent（对话一句话任务）
对话里直接说任意任务，如「对所有 GET 接口做巡检」「把交易模块没覆盖的接口补上用例」
「昨天失败的用例重跑一遍」：通用任务 Agent 先只读摸清范围、出任务计划卡（理解说明、
步骤/工具/范围计数/预估、风险红字、待确认问题），确认后平台逐步执行（确定性步骤平台跑、
汇总才调模型），运行中任务卡 2 秒轮询显示步骤状态与 x/total 进度，可取消；步骤失败可
重试本步或跳过继续。执行类步骤须在计划卡选定环境（多环境下拉选择、不猜），巡检含写接口
须单独勾选，生产环境须二次勾选，门禁不满足确认被拒并报人话。完成汇总卡给出结果与草案
入口（生成类产出仍是草案，采纳才落盘）；巡检失败清单可展开（分页、按模块分组、只看
失败/跳过/全部），失败行「生成用例」发对话消息触发新任务。接口库页「巡检当前筛选」
按当前服务/模块/方法/关键词拼一句话任务跳对话，不走专用流程。mock 模式任务 Agent
不可用并提示配置模型（deepseek 起步），设置页可给「通用任务」单独配模型。
混合任务「先巡检 GET 接口，失败的生成用例草案」走动态链式范围：生成步骤
`generate_case_for_api{failed_from_step:"s1"}` 执行时取巡检步骤失败清单逐个产草案
（模型给空 api_keys 时平台自动链到前置巡检，无失败不生成不报错）。接口用例草案
落库前有确定性形态纠偏（VPn 占位、params/request 包裹、裸值参数、断言形态、
顶层/步骤字段白名单），自愈剔除「covers 验证点不存在」（功能草案采纳后自愈），
补用例的 covers 由平台按配对功能用例兜底补齐——真实模型形态偏差不靠模型自觉。
