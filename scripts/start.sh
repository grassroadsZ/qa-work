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
# 本机地址不走代理；清理 httpx 解析不了的 no_proxy 条目（如 [::1] 带括号 IPv6 会让后端启动即崩）
_sanitize_no_proxy() {
  echo "$1" | tr ',' '\n' | grep -v '\[' | awk -F: 'NF<=2' | paste -sd, -
}
export no_proxy="$(_sanitize_no_proxy "${no_proxy:-}"),127.0.0.1,localhost"
export NO_PROXY="$(_sanitize_no_proxy "${NO_PROXY:-}"),127.0.0.1,localhost"
PORT="${PORT:-8000}"
nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" > ../data/backend.log 2>&1 &
echo $! > ../data/backend.pid
for i in $(seq 1 15); do curl -s -o /dev/null --max-time 2 http://127.0.0.1:$PORT/api/health && break; sleep 1; done
echo "已启动 http://127.0.0.1:$PORT (PID $(cat ../data/backend.pid)，日志 data/backend.log)"
