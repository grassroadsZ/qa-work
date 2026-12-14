# qa-work 平台

对话驱动的测试用例平台。方案见 ../platform-plan-2026-12-14.md，当前进度 M3（执行引擎+脱敏报告+AI 失败分流）。

## 启动
```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd ../frontend && npm install && npm run build
cd ../backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
打开 http://127.0.0.1:8000

## dev-mock（模拟券商服务，M1-M4 自测）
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
