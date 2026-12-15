from __future__ import annotations
"""审计日志（§15/§16，M5 补齐各操作）：谁/何时/改了什么/commit 号，存 audit_logs 可查。"""
import json

from .. import models


def add(db, project_id, action, target_type, target_id, file_path=None,
        commit_hash=None, detail=None):
    db.add(models.AuditLog(
        project_id=project_id, action=action, target_type=target_type,
        target_id=str(target_id), file_path=file_path, commit_hash=commit_hash,
        detail_json=json.dumps(detail or {}, ensure_ascii=False)))


def out(row: models.AuditLog) -> dict:
    return {"id": row.id, "project_id": row.project_id, "action": row.action,
            "target_type": row.target_type, "target_id": row.target_id,
            "file_path": row.file_path, "commit_hash": row.commit_hash,
            "detail": json.loads(row.detail_json or "{}"),
            "created_at": row.created_at.isoformat() if row.created_at else None}
