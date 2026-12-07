"""FastAPI Web 控制台应用工厂。"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from qaw.config import WorkbenchConfig
from qaw.core import QawError
from qaw.db import connect, init_db
from qaw.interfaces.web.common import (
    STATIC_DIR,
    render_error,
    wants_json,
)
from qaw.interfaces.web.routes import (
    agent_api,
    apitest,
    cases,
    chat,
    dashboard,
    defects,
    drafts,
    endpoints,
    knowledge,
    recipes,
    requirement_cases,
    requirements,
    runs,
    scoring_api,
    suites,
)

logger = logging.getLogger(__name__)


def create_app(config: WorkbenchConfig | None = None, start_worker: bool = True) -> FastAPI:
    """创建 Web 应用；测试与本地调试可通过 start_worker=False 关闭后台 Worker。"""
    cfg = config or WorkbenchConfig.from_env()
    cfg.ensure_dirs()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cfg.ensure_dirs()
        conn = connect(cfg.db_path)
        try:
            init_db(conn)
        finally:
            conn.close()
        worker = None
        if start_worker:
            try:
                from qaw.core.worker import Worker
            except ImportError:
                logger.warning("qaw.core.worker 尚未就绪，Web 应用将以无 Worker 模式启动")
            else:
                worker = Worker(cfg.db_path, runs_dir=cfg.runs_dir)
                worker.start_background()
                app.state.worker = worker
        try:
            yield
        finally:
            if worker is not None:
                worker.stop()
                worker.close()
                app.state.worker = None

    application = FastAPI(
        title="QAWorkbench",
        description="独立、单栈轻量的软件测试工程师工作台",
        lifespan=lifespan,
    )
    application.state.config = cfg
    application.state.worker = None

    if STATIC_DIR.is_dir():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(dashboard.router)
    application.include_router(endpoints.router)
    application.include_router(cases.router)
    application.include_router(recipes.router)
    application.include_router(runs.router)
    application.include_router(drafts.router)
    application.include_router(suites.router)
    application.include_router(requirements.router)
    application.include_router(requirement_cases.router)
    application.include_router(apitest.router)
    application.include_router(scoring_api.router)
    application.include_router(agent_api.router)
    application.include_router(agent_api.knowledge_alias_router)
    application.include_router(defects.router)
    application.include_router(knowledge.router)
    application.include_router(chat.router)

    @application.exception_handler(QawError)
    async def handle_qaw_error(request: Request, exc: QawError) -> Response:
        return render_error(request, exc)

    @application.exception_handler(NotImplementedError)
    async def handle_not_implemented(request: Request, exc: NotImplementedError) -> Response:
        error = QawError(
            "NOT_IMPLEMENTED",
            f"该功能所属服务尚未实现：{exc}",
            {"path": request.url.path},
        )
        if wants_json(request):
            return JSONResponse(
                status_code=501,
                content={"ok": False, "error": error.to_dict()},
            )
        return render_error(request, error)

    return application


app = create_app()
