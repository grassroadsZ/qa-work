#!/usr/bin/env bash
# 一键更新：git pull -> 后端依赖 -> 前端 build -> 重启后端
set -e
cd "$(dirname "$0")/.."
echo "== git pull =="
git pull --ff-only 2>/dev/null || git pull origin main
echo "== 后端依赖 =="
cd backend
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
cd ..
echo "== 前端 build =="
(cd frontend && npm install && npm run build)
echo "== 重启后端 =="
bash scripts/stop.sh
bash scripts/start.sh
echo "更新完成，刷新 http://127.0.0.1:8000"
