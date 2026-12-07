"""接口契约页面：导入 OpenAPI、检索、变更过滤与详情、Apifox 在线同步。"""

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


def _apifox_context(request: Request, conn: DbConn, project_id: str | None):
    """Apifox 配置（掩码视图）与最新快照的覆盖率缺口；损坏的配置文件降级为未配置。"""
    if project_id is None:
        return None, []
    try:
        config = apifox_service.get_apifox_config(request.app.state.config.keys_dir, project_id)
    except QawError:
        config = None
    try:
        gaps = apifox_service.get_coverage_gaps(conn, project_id)
    except QawError:
        gaps = []
    return config, gaps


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
    synced: str = "",
    sync_version: str = "",
    sync_added: str = "",
    sync_modified: str = "",
    sync_removed: str = "",
    sync_gaps: str = "",
    sync_count: str = "",
    config_saved: str = "",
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
    apifox_config, coverage_gaps = _apifox_context(
        request, conn, project.id if project else None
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
        synced=synced,
        sync_version=sync_version,
        sync_added=sync_added,
        sync_modified=sync_modified,
        sync_removed=sync_removed,
        sync_gaps=sync_gaps,
        sync_count=sync_count,
        config_saved=config_saved,
        apifox_config=apifox_config,
        coverage_gaps=coverage_gaps,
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


@router.post("/apifox-config")
def save_apifox_config_route(
    request: Request,
    conn: DbConn,
    apifox_project_id: Annotated[str, Form()] = "",
    access_token: Annotated[str, Form()] = "",
    base_url: Annotated[str, Form()] = "",
) -> RedirectResponse:
    """保存 Apifox 配置（Token 明文只进 instance/keys/ 文件，页面只回显掩码）。"""
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    existing = apifox_service.get_apifox_config(request.app.state.config.keys_dir, project.id)
    resolved_project_id = apifox_project_id.strip() or (
        existing.apifox_project_id if existing else ""
    )
    resolved_base_url = base_url.strip() or (
        existing.base_url if existing else apifox_service.APIFOX_DEFAULT_BASE_URL
    )
    # access_token 留空时复用已保存的 Token（服务层处理）；从未保存过则报中文错。
    apifox_service.save_apifox_config(
        request.app.state.config.keys_dir,
        project.id,
        project_id_apifox=resolved_project_id,
        token=access_token.strip() or None,
        base_url=resolved_base_url,
    )
    return RedirectResponse("/endpoints?config_saved=1", status_code=303)


@router.post("/apifox-sync")
def sync_from_apifox_route(
    request: Request,
    conn: DbConn,
    version_label: Annotated[str, Form()] = "",
) -> RedirectResponse:
    """从 Apifox 在线同步：用已保存配置只读拉取，增量 Diff 后展示摘要与覆盖缺口。"""
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    result = apifox_service.sync_from_apifox(
        conn,
        project.id,
        keys_dir=request.app.state.config.keys_dir,
        version_label=version_label.strip() or None,
    )
    query = urlencode(
        {
            "synced": result.snapshot_id,
            "sync_version": result.version_label,
            "sync_added": len(result.added),
            "sync_modified": len(result.modified),
            "sync_removed": len(result.removed),
            "sync_gaps": len(result.coverage_gaps),
            "sync_count": result.endpoint_count,
        }
    )
    return RedirectResponse(f"/endpoints?{query}", status_code=303)


def _linked_requirements(project_root: str, method: str, path: str) -> list[dict[str, str]]:
    """薄层展示：找出 linked_endpoints 含本接口（方法 + 去查询串后的路径）的需求文档。"""
    from qaw.core import requirement_service

    target = f"{(method or '').strip().upper()} {(path or '').strip()}"
    linked: list[dict[str, str]] = []
    for doc in requirement_service.list_requirements(project_root):
        refs = list(doc.linked_endpoints)
        for rule in doc.rules:
            refs.extend(rule.linked_endpoints)
        matched = False
        for ref in refs:
            text = (ref or "").strip()
            parts = text.split(None, 1)
            ref_method = parts[0].upper() if len(parts) == 2 and parts[0].isalpha() else "GET"
            ref_path = (parts[1] if len(parts) == 2 else parts[0]).partition("?")[0].strip()
            if f"{ref_method} {ref_path}" == target:
                matched = True
                break
        if matched:
            linked.append({"slug": doc.slug, "title": doc.title, "status": doc.status})
    return linked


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
        linked_requirements=_linked_requirements(
            project.root_path, endpoint.method, endpoint.path
        ),
    )
