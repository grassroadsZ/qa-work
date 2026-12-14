# qa-work 平台

对话驱动的测试用例平台。方案见 ../platform-plan-2026-12-14.md，当前进度 M5（include 复用+账号池租约+自定义函数+批量并发）。

## 启动
```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd ../frontend && npm install && npm run build
cd ../backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
打开 http://127.0.0.1:8000

## dev-mock（模拟券商服务，M1-M5 自测）
```bash
cd dev-mock && ../backend/.venv/bin/python -m uvicorn app:app --port 9001
```

## AI 模型（M2）
配置 Magpie 网关后走真实模型（OpenAI Agents SDK）：`config.yaml` 写 `ai.base_url/api_key/model`
（参考 config.example.yaml），或环境变量 `MAGPIE_BASE_URL/MAGPIE_API_KEY/MAGPIE_MODEL`
（reviewer 可另配 `MAGPIE_REVIEWER_MODEL`）。未配置时自动走 mock 本地规则生成器替身，
同一状态机/草案/门禁链路，界面与 `/api/health` 会标注 `ai_mode: mock`。

## 执行与报告（M3）
环境页新建环境：`base_urls` 服务映射、公共 headers、`login_config`
（`{api, params, token_path, header_name, header_prefix}`，密码用 `${ENV_XXX}` 引用，
执行前自动登录注入 token、401 自动重登一次，token 只存内存）、`db_config` 只读连接
（`{"type":"sqlite","path":"/abs/mock.db"}` 或 `{"url":"sqlite:////abs/mock.db"}`）、
`account_pool` 账号池、`webhook_url` 结果摘要回调。密钥返回一律脱敏，编辑时保留 `***` 不改原值。
接口用例页选环境点「执行」，报告在 `data/reports/<project_id>/<时间>-<AC>-exec<id>/`
（report.json/report.html，不进 Git，密码/token/身份证/银行卡脱敏），报告页可展开步骤明细、
失败标红、点「AI 分析失败」分流缺陷/用例问题/环境问题（mock 规则替身，配置网关走失败分析 Agent）。

## 契约同步与变更传导（M4）
契约页「Apifox 服务配置」填每服务的分享链接+分享密码（密码用环境变量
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
删除接口只提示不生成草案。直接改了资产仓库契约/需求/功能用例文件时用
「本地变更检测」走同一套 diff+impacts。接口用例页带已过期/待同步徽标。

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
