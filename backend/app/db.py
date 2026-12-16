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
    _migrate_asset_paths()


def _migrate_asset_paths():
    """旧默认资产目录 ~/qa-work-assets/<slug> 的存量项目，启动时整体迁入
    平台 data/projects/（带 .git 历史），DB 路径同步。只动旧默认目录的直属
    子目录，用户自选的其他路径不碰；目标撞车加后缀，迁移失败原地保留。"""
    import shutil
    from pathlib import Path

    from . import models

    old_base = (Path.home() / "qa-work-assets").resolve()
    new_base = (settings.data_dir / "projects").resolve()
    if old_base == new_base or old_base in new_base.parents:
        return
    db = SessionLocal()
    try:
        for p in db.query(models.Project).all():
            src = Path(p.asset_repo_path)
            if src.resolve().parent != old_base or not src.is_dir():
                continue
            target, n = new_base / src.name, 1
            while target.exists() or db.query(models.Project).filter_by(
                    asset_repo_path=str(target)).first():
                n += 1
                target = new_base / f"{src.name}-{n}"
            try:
                new_base.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(target))
            except OSError as e:
                print(f"[qa-work] 项目「{p.name}」资产迁移失败，保留原路径 {src}: {e}")
                continue
            p.asset_repo_path = str(target)
            db.commit()
            print(f"[qa-work] 项目「{p.name}」资产已迁入 {target}")
    finally:
        db.close()


def _migrate():
    """轻量迁移：create_all 不给已有表加列，M6 新增列在这里补（SQLite ALTER）。"""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    additions = {
        "execution_batches": [("callback_status", "VARCHAR(50)"),
                              ("callback_error", "TEXT"),
                              ("schedule_id", "INTEGER")],
        "messages": [("task_id", "INTEGER")],
        "environments": [("version", "INTEGER DEFAULT 1")],
        "drafts": [("base_asset_hash", "VARCHAR(64)")],
    }
    with engine.begin() as conn:
        for table, cols in additions.items():
            if not insp.has_table(table):
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
