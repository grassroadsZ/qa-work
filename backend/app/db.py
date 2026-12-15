from __future__ import annotations
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

engine = create_engine(f"sqlite:///{settings.data_dir / 'qa_work.db'}",
                       connect_args={"check_same_thread": False, "timeout": 30})


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_conn, _record):
    # M5 批量并发：WAL + busy_timeout，避免并发写 executions/租约时 database is locked
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA busy_timeout=30000")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from . import models  # noqa: F401
    Base.metadata.create_all(engine)
    _migrate()


def _migrate():
    """轻量迁移：create_all 不给已有表加列，M6 新增列在这里补（SQLite ALTER）。"""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    additions = {
        "execution_batches": [("callback_status", "VARCHAR(50)"),
                              ("callback_error", "TEXT"),
                              ("schedule_id", "INTEGER")],
        "messages": [("task_id", "INTEGER")],
    }
    with engine.begin() as conn:
        for table, cols in additions.items():
            if not insp.has_table(table):
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
