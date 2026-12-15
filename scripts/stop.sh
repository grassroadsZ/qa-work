#!/usr/bin/env bash
# 停止 qa-work 后端（PID 文件优先，兜底按 8000 端口找进程）
cd "$(dirname "$0")/.."
stopped=0
if [ -f data/backend.pid ] && kill -0 "$(cat data/backend.pid)" 2>/dev/null; then
  kill "$(cat data/backend.pid)"; stopped=1
fi
rm -f data/backend.pid
# 兜底：不是脚本启动的旧进程（macOS/Linux 通用）
pids=$(lsof -ti tcp:8000 2>/dev/null || true)
if [ -n "$pids" ]; then
  kill $pids 2>/dev/null && stopped=1
fi
sleep 1
[ "$stopped" = 1 ] && echo "已停止" || echo "后端未运行"
