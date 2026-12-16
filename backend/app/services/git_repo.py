from __future__ import annotations
import asyncio
import subprocess
from pathlib import Path

_locks: dict[str, asyncio.Lock] = {}

ASSET_DIRS = ["requirements", "requirement-points", "contracts", "functional-cases", "api-cases",
              "functions", "files", "knowledge/raw"]
GITIGNORE = "contracts/*/manifest.json\ncontracts/*/接口索引.md\ncontracts/.*.tmp/\n__pycache__/\n*.pyc\n"


def repo_lock(path: str) -> asyncio.Lock:
    return _locks.setdefault(str(Path(path).resolve()), asyncio.Lock())


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败: {r.stderr.strip()}")
    return r.stdout.strip()


def is_clean(repo: Path) -> bool:
    return _git(repo, "status", "--porcelain") == ""


def dirty_files(repo: Path) -> list[str]:
    """工作区脏文件相对路径。用 porcelain -z 解析：路径不加引号不转义，
    且不能走 _git 的 strip（首行 " M path" 的前导空格被吃掉会让路径少首字母）。"""
    r = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false",
                        "status", "--porcelain", "-z"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git status 失败: {r.stderr.strip()}")
    entries = [e for e in r.stdout.split("\0") if e]
    files, i = [], 0
    while i < len(entries):
        entry = entries[i]
        files.append(entry[3:])  # "XY path"；-z 下 rename 的新路径在此条
        if entry[0] in "RC" or entry[1] in "RC":
            i += 1  # rename/copy 的源路径是下一条裸条目，跳过
        i += 1
    return files


def init_asset_repo(path: str) -> Path:
    repo = Path(path).expanduser().resolve()
    repo.mkdir(parents=True, exist_ok=True)
    for d in ASSET_DIRS:
        (repo / d).mkdir(parents=True, exist_ok=True)
        (repo / d / ".gitkeep").touch(exist_ok=True)
    gi = repo / ".gitignore"
    if not gi.exists():
        gi.write_text(GITIGNORE, encoding="utf-8")
    if not (repo / ".git").exists():
        _git(repo, "init", "-q")
        _git(repo, "config", "user.email", "qa-work@local")
        _git(repo, "config", "user.name", "qa-work")
    if not is_clean(repo):
        commit_all(repo, "chore: init asset repo")
    return repo


def commit_all(repo: Path, message: str) -> str:
    _git(repo, "add", "-A")
    if is_clean(repo):
        return _git(repo, "rev-parse", "HEAD") if (repo / ".git/HEAD").exists() else ""
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")

def commit_paths(repo: Path, message: str, paths: list[str]) -> str:
    """只提交指定路径，避免把工作区无关脏文件一起提交。"""
    _git(repo, "add", "--", *paths)
    staged = _git(repo, "diff", "--cached", "--name-only")
    if not staged:
        return _git(repo, "rev-parse", "HEAD")
    _git(repo, "commit", "-q", "-m", message, "--", *paths)
    return _git(repo, "rev-parse", "HEAD")
