#!/usr/bin/env bash
# 启动 qa-work 后端（托管前端页面 + API），PID 写 data/backend.pid，日志 data/backend.log
set -e
cd "$(dirname "$0")/.."
mkdir -p data
if [ -f data/backend.pid ] && kill -0 "$(cat data/backend.pid)" 2>/dev/null; then
  echo "后端已在运行 (PID $(cat data/backend.pid))，先跑 scripts/stop.sh 或 scripts/update.sh"
  exit 0
fi
cd backend
if [ ! -d .venv ]; then
  echo "首次运行：创建虚拟环境并安装后端依赖（Python 3.9+）..."
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
cd ..
if [ ! -d frontend/dist ]; then
  echo "前端未构建：npm install + build（Node 20+）..."
  (cd frontend && npm install && npm run build)
fi
cd backend
nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > ../data/backend.log 2>&1 &
echo $! > ../data/backend.pid
for i in $(seq 1 15); do curl -s -o /dev/null --max-time 2 http://127.0.0.1:8000/api/health && break; sleep 1; done
echo "已启动 http://127.0.0.1:8000 (PID $(cat ../data/backend.pid)，日志 data/backend.log)"
