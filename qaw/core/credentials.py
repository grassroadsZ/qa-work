"""实例凭证加密与受限权限写入。"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from qaw.core.errors import VALIDATION_ERROR, QawError

_PREFIX = "fernet:"


def write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _cipher(keys_dir: Path, *, create: bool) -> Fernet:
    keys_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(keys_dir, 0o700)
    master = keys_dir / "master.key"
    if create and not master.exists():
        descriptor, temporary = tempfile.mkstemp(dir=keys_dir)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(Fernet.generate_key())
            try:
                os.link(temporary, master)
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary)
    try:
        key = master.read_bytes()
        os.chmod(master, 0o600)
        return Fernet(key)
    except (OSError, ValueError) as exc:
        raise QawError(VALIDATION_ERROR, "实例凭证主密钥缺失或损坏，请恢复 keys/master.key") from exc


def encrypt_secret(keys_dir: Path, value: str) -> str:
    return _PREFIX + _cipher(keys_dir, create=True).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(keys_dir: Path, value: str) -> str:
    if not value.startswith(_PREFIX):
        return value
    cipher = _cipher(keys_dir, create=False)
    try:
        return cipher.decrypt(value[len(_PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError) as exc:
        raise QawError(VALIDATION_ERROR, "凭证解密失败，请恢复匹配的主密钥或重新保存配置") from exc


def is_encrypted(value: str) -> bool:
    return value.startswith(_PREFIX)
