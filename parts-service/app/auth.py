# auth.py — workspaces and their keys.
import base64
import hashlib
import secrets

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select

from app import config
from app.db import Workspace

_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(config.SECRET.encode()).digest()))


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_workspace(db, name: str, key: str = None) -> tuple[Workspace, str]:
    """The key is returned once and only its hash is stored."""
    key = key or "fmp_" + secrets.token_urlsafe(32)
    ws = Workspace(name=name, key_hash=hash_key(key))
    db.add(ws)
    db.commit()
    return ws, key


def workspace_for_key(db, key: str):
    if not key:
        return None
    return db.scalar(select(Workspace).where(Workspace.key_hash == hash_key(key.strip())))


def encrypt(value: str) -> str:
    return _fernet.encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet.decrypt(value.encode()).decode() if value else ""
    except InvalidToken:
        return ""
