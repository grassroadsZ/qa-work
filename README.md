# qa-work 平台

对话驱动的测试用例平台。方案见 ../platform-plan-2026-12-14.md，当前进度 M2（对话状态机+双 Agent 审稿+门禁落盘）。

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
