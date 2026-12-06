"""接口契约页面：导入 OpenAPI、检索、变更过滤与详情。"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import VALIDATION_ERROR, QawError, apifox_service
from qaw.interfaces.web.common import (
    DbConn,
    is_htmx,
    render_page,
    render_partial,
    resolve_project,
)

router = APIRouter(prefix="/endpoints", tags=["endpoints"])


@router.get("", response_class=HTMLResponse)
def endpoints_page(
    request: Request,
    conn: DbConn,
    q: str = "",
    folder: str = "",
    change_status: str = "",
    imported: str = "",
    version: str = "",
    count: str = "",
) -> HTMLResponse:
    project = resolve_project(conn, request)
    endpoints = apifox_service.search_endpoints(
        conn,
        project.id,
        q=q,
        folder=folder,
        change_status=change_status,
    ) if project is not None else []
    filters = {"q": q, "folder": folder, "change_status": change_status}
    if is_htmx(request):
        return render_partial(
            request,
            "partials/_endpoint_list.html",
            endpoints=endpoints,
            filters=filters,
        )
    return render_page(
        request,
        conn,
        "endpoints.html",
        current_project=project,
        endpoints=endpoints,
        filters=filters,
        imported=imported,
        imported_version=version,
        imported_count=count,
    )


@router.post("/import")
async def import_endpoint_file(
    request: Request,
    conn: DbConn,
    version_label: Annotated[str, Form()],
    file_path: Annotated[str, Form()] = "",
    file: Annotated[UploadFile | None, File()] = None,
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")

    source_path = Path(file_path).expanduser() if file_path.strip() else None
    if file is not None and file.filename:
        upload_dir = request.app.state.config.data_dir / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        target = upload_dir / Path(file.filename).name
        target.write_bytes(await file.read())
        source_path = target
    if source_path is None:
        raise QawError(VALIDATION_ERROR, "请填写本地 OpenAPI 文件路径，或上传一个文件")

    result = apifox_service.import_openapi_file(conn, project.id, str(source_path), version_label)
    query = urlencode(
        {
            "imported": result.snapshot_id,
            "version": result.version_label,
            "count": result.endpoint_count,
        }
    )
    return RedirectResponse(f"{request.url_for('endpoints_page')}?{query}", status_code=303)


@router.get("/detail", response_class=HTMLResponse)
def endpoint_detail(
    request: Request,
    endpoint_id: str,
    conn: DbConn,
) -> HTMLResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    endpoint = apifox_service.get_endpoint_schema(conn, project.id, endpoint_id)
    return render_page(
        request,
        conn,
        "endpoint_detail.html",
        current_project=project,
        endpoint=endpoint,
    )
