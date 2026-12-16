from __future__ import annotations
import os
from pathlib import Path

# 本机地址不走代理；且清理 httpx 解析不了的 no_proxy 条目（如 [::1] 带括号 IPv6，
# agents SDK import 时建 httpx.Client 会直接 InvalidURL 崩，start.sh 同样处理）
for _k in ("no_proxy", "NO_PROXY"):
    _parts = [x.strip() for x in os.environ.get(_k, "").split(",")
              if x.strip() and "[" not in x and x.count(":") <= 1]
    for _must in ("127.0.0.1", "localhost"):
        if _must not in _parts:
            _parts.append(_must)
    os.environ[_k] = ",".join(_parts)

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .routers import contracts, conversations, environments, executions, knowledge, projects, requirement_points, settings as settings_router, tasks
from .services import ai, apifox, backup, scheduler, tasks as task_svc

app = FastAPI(title="qa-work")


@app.exception_handler(ValueError)
async def _value_error(_request: Request, exc: ValueError):
    # 服务层校验错误统一 422 带原因，不裸 500
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(ai.ModelGatewayError)
async def _gateway_error(_request: Request, exc: ai.ModelGatewayError):
    # 模型网关 429/5xx 退避重试后仍失败、或单次调用超时（504）：人话 detail
    # 透传前端（errText 直接展示），429/504 原样回，网关 5xx 回 502
    code = exc.status_code if exc.status_code in (429, 504) else 502
    return JSONResponse(status_code=code, content={"detail": str(exc)})
app.include_router(projects.router)
app.include_router(contracts.router)
app.include_router(conversations.router)
app.include_router(environments.router)
app.include_router(executions.router)
app.include_router(knowledge.router)
app.include_router(settings_router.router)
app.include_router(requirement_points.router)
app.include_router(tasks.router)


@app.on_event("startup")
def _startup():
    init_db()
    apifox.ensure_secret_key()  # 未设 QA_WORK_SECRET_KEY 时自动生成 data/.secret_key（600）
    apifox.migrate_plaintext_secrets()  # 存量明文 API Key/密码自动加密入库
    conversations.recover_jobs()  # 重启后 running 对话 job 标 failed 可重试
    backup.start_daily_backup()  # M5：SQLite 每日自动备份到 data/backups
    scheduler.start_scheduler()  # M6：定时回归调度线程
    task_svc.recover_running()  # 重启后 running 任务标 failed 提示重跑
    ai.init_sdk()  # set_tracing_disabled + chat_completions + Magpie client（§6）


@app.get("/api/health")
def health():
    backups = backup.list_backups()
    return {"status": "ok", "ai_mode": ai.ai_mode(),
            "model": ai.current_config()["model"] if ai.ai_mode() == "real" else "mock",
            "latest_backup": backups[0] if backups else None}


_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        f = _dist / full_path
        if full_path and f.is_file() and _dist in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(_dist / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
