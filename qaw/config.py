"""工作台全局配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkbenchConfig:
    data_dir: Path
    db_path: Path
    runs_dir: Path
    keys_dir: Path
    host: str = "127.0.0.1"
    port: int = 8800

    @classmethod
    def from_env(cls, data_dir: Path | None = None) -> WorkbenchConfig:
        base = data_dir or Path(os.environ.get("QAW_DATA_DIR", "instance"))
        base = base.resolve()
        return cls(
            data_dir=base,
            db_path=base / "qaw.sqlite",
            runs_dir=base / "runs",
            keys_dir=base / "keys",
            host=os.environ.get("QAW_HOST", "127.0.0.1"),
            port=int(os.environ.get("QAW_PORT", "8800")),
        )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.keys_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.keys_dir, 0o700)
        except OSError:
            pass
