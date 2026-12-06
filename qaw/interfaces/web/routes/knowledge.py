"""知识库页面：.qa/ 知识条目列表、关键词搜索与新建/编辑。

薄调用层：检索与保存全部走 qaw/core/knowledge_service.py
（query_knowledge / save_knowledge，底层为 knowledge_entries 表），
路由只做表单解析与页面跳转，不直接读写 .qa/ 文件、不写 SQL。
同主题同标题再次保存会更新原条目（服务层 upsert 语义）。
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import NOT_FOUND, VALIDATION_ERROR, QawError, knowledge_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

_TOPIC_LABELS = {
    "env_quirk": "环境特性",
    "flaky_verdict": "不稳定判定",
    "defect_pattern": "缺陷模式",
    "contract_change": "契约变更",
    "business_rule": "业务规则",
}


def _split_tags(raw: str) -> list[str]:
    tags: list[str] = []
    for part in raw.replace("、", ",").replace("，", ",").split(","):
        value = part.strip()
        if value and value not in tags:
            tags.append(value)
    return tags


@router.get("", response_class=HTMLResponse)
def knowledge_page(
    request: Request,
    conn: DbConn,
    q: str = "",
    topic: str = "",
    edit_id: str = "",
) -> HTMLResponse:
    project = resolve_project(conn, request)
    entries = (
        knowledge_service.query_knowledge(conn, project.id, q=q.strip(), topic=topic.strip())
        if project
        else []
    )
    edit_entry = None
    if edit_id:
        for entry in entries:
            if entry.id == edit_id:
                edit_entry = entry
                break
        if edit_entry is None:
            # 编辑目标可能不在当前搜索结果里，再查全量确认是否真的不存在。
            all_entries = (
                knowledge_service.query_knowledge(conn, project.id)
                if project
                else []
            )
            for entry in all_entries:
                if entry.id == edit_id:
                    edit_entry = entry
                    break
        if edit_entry is None:
            raise QawError(NOT_FOUND, f"知识条目不存在: {edit_id}", {"entry_id": edit_id})
    return render_page(
        request,
        conn,
        "knowledge.html",
        current_project=project,
        entries=entries,
        q=q,
        topic=topic,
        edit_entry=edit_entry,
        topic_labels=_TOPIC_LABELS,
    )


@router.post("")
async def save_knowledge_route(
    request: Request,
    conn: DbConn,
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    form = await request.form()
    topic = str(form.get("topic") or "").strip()
    title = str(form.get("title") or "").strip()
    content_md = str(form.get("content_md") or "")
    tags = _split_tags(str(form.get("tags") or ""))
    verified_by = str(form.get("verified_by") or "").strip() or current_operator(request)
    knowledge_service.save_knowledge(
        conn,
        project.id,
        topic=topic,
        title=title,
        content_md=content_md,
        tags=tags,
        verified_by=verified_by,
    )
    return RedirectResponse("/knowledge", status_code=303)
