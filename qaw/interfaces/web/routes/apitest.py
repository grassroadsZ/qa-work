"""接口自动化测试工程导出：整需求 / 单条已确认草案导出 zip 下载。

薄调用层：生成与门禁都在 ``qaw/core/api_test_gen_service.py``，路由只做
参数解析与 zip 流式下载；下载前先过门禁，门禁失败时抛中文错、不给下载。
路由内不写 SQL、不跑子进程、不复制业务规则。

接线（总协调人统一做，本模块不改 ``app.py``）：

.. code-block:: python

    from qaw.interfaces.web.routes import apitest

    application.include_router(apitest.router)
"""

from __future__ import annotations

import io

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from qaw.core import VALIDATION_ERROR, QawError, api_test_gen_service
from qaw.core.project_service import get_project
from qaw.interfaces.web.common import DbConn, resolve_project

router = APIRouter(tags=["apitest"])


def _zip_response(zip_bytes: bytes, filename: str) -> StreamingResponse:
    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def _base_url_from_form(request: Request) -> str:
    form = await request.form()
    raw = str(form.get("base_url") or "").strip()
    return raw or api_test_gen_service.DEFAULT_BASE_URL


@router.post("/requirements/{slug}/apitest.zip")
async def export_requirement_apitest_zip(
    request: Request, slug: str, conn: DbConn
) -> StreamingResponse:
    """整需求导出接口测试工程 zip：需求文档 -> 用例 spec -> 工程 -> 门禁 -> 下载。"""
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    specs = api_test_gen_service.specs_from_requirement(
        project.root_path, slug, conn=conn, project_id=project.id
    )
    zip_bytes, _ = api_test_gen_service.export_project_zip(
        specs,
        await _base_url_from_form(request),
        conn=conn,
        project_id=project.id,
    )
    return _zip_response(zip_bytes, f"apitest-{slug}.zip")


@router.post("/drafts/{draft_id}/apitest.zip")
async def export_draft_apitest_zip(
    request: Request, draft_id: str, conn: DbConn
) -> StreamingResponse:
    """单条已确认草案导出接口测试工程 zip（仅 status='applied' 的草案）。"""
    from qaw.core.draft_service import get_draft

    draft = get_draft(conn, draft_id)
    get_project(conn, draft.project_id)
    specs = api_test_gen_service.specs_from_drafts(conn, [draft_id])
    zip_bytes, _ = api_test_gen_service.export_project_zip(
        specs,
        await _base_url_from_form(request),
        conn=conn,
        project_id=draft.project_id,
    )
    return _zip_response(zip_bytes, f"apitest-{draft_id}.zip")
