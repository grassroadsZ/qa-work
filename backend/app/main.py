from __future__ import annotations
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .routers import contracts, conversations, environments, executions, knowledge, projects, requirement_points, settings as settings_router, tasks
from .services import ai, backup, scheduler, tasks as task_svc

app = FastAPI(title="qa-work")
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
