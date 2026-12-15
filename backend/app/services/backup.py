from __future__ import annotations
"""平台数据库每日自动备份（§15/§16，M5）：SQLite backup API 热备到 data/backups/。

启动时检查当天备份，缺失立即补一份；后台线程每小时检查一次，跨天自动生成新备份。
保留最近 30 份。资产靠 Git 备份，这里只保运行时数据库（草案/对话/执行/审计）。
"""
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

from ..config import settings

KEEP = 30
_started = False


def backup_dir() -> Path:
    d = settings.data_dir / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backup_path(day: date | None = None) -> Path:
    return backup_dir() / f"qa_work-{(day or date.today()):%Y%m%d}.db"


def run_backup(force: bool = False) -> dict:
    """生成备份：每日自动备份用日期文件名（已存在跳过）；手动 force 用
    带时间戳的文件名，不覆盖当日自动备份。返回 {path, created, size}。"""
    if force:
        target = backup_dir() / f"qa_work-{datetime.now():%Y%m%d-%H%M%S}.db"
        n = 2
        while target.exists():
            target = backup_dir() / f"qa_work-{datetime.now():%Y%m%d-%H%M%S}-{n}.db"
            n += 1
    else:
        target = backup_path()
        if target.exists():
            return {"path": str(target), "created": False, "size": target.stat().st_size}
    src = settings.data_dir / "qa_work.db"
    tmp = target.with_suffix(".db.tmp")
    conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=10)
    try:
        dest = sqlite3.connect(tmp)
        try:
            conn.backup(dest)
        finally:
            dest.close()
    finally:
        conn.close()
    tmp.replace(target)
    for old in sorted(backup_dir().glob("qa_work-*.db"),
                      key=lambda f: f.stat().st_mtime)[:-KEEP]:
        old.unlink(missing_ok=True)
    return {"path": str(target), "created": True, "size": target.stat().st_size}


def list_backups() -> list[dict]:
    return [{"file": f.name, "path": str(f), "size": f.stat().st_size,
             "date": f.stem.replace("qa_work-", "")}
            for f in sorted(backup_dir().glob("qa_work-*.db"),
                            key=lambda f: f.stat().st_mtime, reverse=True)]


def start_daily_backup():
    """启动每日备份线程（幂等）：立即补当天备份，之后每小时检查。"""
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            try:
                run_backup()
            except Exception:
                pass  # 备份失败不拖垮平台，下个小时重试
            time.sleep(3600)

    threading.Thread(target=loop, daemon=True, name="qa-work-daily-backup").start()
