# qa-work 平台

对话驱动的测试用例平台。方案见 ../platform-plan-2026-12-14.md，当前进度 M1。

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
