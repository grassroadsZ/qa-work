"""基于工作台 SQLite 的跨会话知识库服务。"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any, get_args

from pydantic import TypeAdapter, ValidationError

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.models import KnowledgeOut
from qaw.models.defect import KnowledgeTopic

_TOPIC_ADAPTER = TypeAdapter(KnowledgeTopic)
_TOPICS = tuple(get_args(KnowledgeTopic))


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _load_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in data] if isinstance(data, list) else []


def _validate_topic(topic: str) -> str:
    try:
        _TOPIC_ADAPTER.validate_python(topic)
    except ValidationError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"topic 必须是以下值之一: {', '.join(_TOPICS)}",
            {"topic": topic},
        ) from exc
    return topic


def _knowledge_out_from_row(row: Any) -> KnowledgeOut:
    return KnowledgeOut(
        id=row["id"],
        project_id=row["project_id"],
        topic=row["topic"],
        title=row["title"],
        content_md=row["content_md"],
        tags=_load_tags(row["tags_json"]),
        verified_by=row["verified_by"],
        updated_at=row["updated_at"],
    )


def query_knowledge(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    q: str = "",
    topic: str = "",
) -> list[KnowledgeOut]:
    """按关键词和主题检索项目知识库条目。"""
    if topic:
        _validate_topic(topic)
    sql = "SELECT * FROM knowledge_entries WHERE project_id = ?"
    params: list[str] = [project_id]
    if q:
        sql += " AND (title LIKE ? OR content_md LIKE ?)"
        pattern = f"%{q}%"
        params.extend([pattern, pattern])
    if topic:
        sql += " AND topic = ?"
        params.append(topic)
    sql += " ORDER BY updated_at DESC, rowid DESC"
    rows = conn.execute(sql, params).fetchall()
    return [_knowledge_out_from_row(row) for row in rows]


def save_knowledge(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    topic: str,
    title: str,
    content_md: str,
    tags: list[str],
    verified_by: str,
) -> KnowledgeOut:
    """新增或更新一条经复核的知识库条目。"""
    _validate_topic(topic)
    clean_title = title.strip()
    if not clean_title:
        raise QawError(VALIDATION_ERROR, "知识条目标题不能为空", {"field": "title"})
    if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise QawError(VALIDATION_ERROR, "tags 必须是字符串列表", {"field": "tags"})
    project_row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
    if project_row is None:
        raise QawError(NOT_FOUND, f"项目不存在: {project_id}", {"project_id": project_id})

    now = _now()
    existing = conn.execute(
        """
        SELECT id FROM knowledge_entries
        WHERE project_id = ? AND topic = ? AND title = ?
        ORDER BY rowid ASC LIMIT 1
        """,
        (project_id, topic, clean_title),
    ).fetchone()
    if existing is not None:
        entry_id = existing["id"]
        with conn:
            conn.execute(
                """
                UPDATE knowledge_entries
                SET content_md = ?, tags_json = ?, verified_by = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    content_md,
                    json.dumps(tags, ensure_ascii=False),
                    verified_by,
                    now,
                    entry_id,
                ),
            )
    else:
        entry_id = uuid.uuid4().hex
        with conn:
            conn.execute(
                """
                INSERT INTO knowledge_entries (
                    id, project_id, topic, title, content_md, tags_json, verified_by, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    project_id,
                    topic,
                    clean_title,
                    content_md,
                    json.dumps(tags, ensure_ascii=False),
                    verified_by,
                    now,
                ),
            )
    row = conn.execute("SELECT * FROM knowledge_entries WHERE id = ?", (entry_id,)).fetchone()
    return _knowledge_out_from_row(row)
