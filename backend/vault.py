"""加密凭据库：账号/密码用 Fernet 加密后存 SQLite，明文只在「查看」接口按需返回。

- 密钥：优先环境变量 OPSHUB_VAULT_KEY；否则自动生成到 OPSHUB_DATA/vault.key（0600）。
- 列表接口只返回元信息（不返回账号/密码）；reveal 接口会记审计日志。
"""
from __future__ import annotations

import os
import time

from cryptography.fernet import Fernet

import db


def _fernet() -> Fernet:
    raw = os.environ.get("OPSHUB_VAULT_KEY", "").strip()
    if raw:
        return Fernet(raw.encode())
    path = db.DATA_DIR / "vault.key"
    if path.exists():
        key = path.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        db.DATA_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(key)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return Fernet(key)


def enc(text: str) -> str:
    text = text or ""
    if not text:
        return ""
    return _fernet().encrypt(text.encode("utf-8")).decode("ascii")


def dec(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def list_items() -> list[dict]:
    rows = db.q(
        "SELECT id, category, title, url, note, sort, updated_at, username_enc, password_enc "
        "FROM vault_items ORDER BY sort, id"
    )
    out = []
    for r in rows:
        out.append({
            "id": r["id"],
            "category": r["category"],
            "title": r["title"],
            "url": r["url"] or "",
            "note": r["note"] or "",
            "has_username": bool(r["username_enc"]),
            "has_password": bool(r["password_enc"]),
            "updated_at": r["updated_at"],
        })
    return out


def reveal(item_id: int) -> dict | None:
    row = db.q1("SELECT * FROM vault_items WHERE id=?", (item_id,))
    if not row:
        return None
    return {
        "id": row["id"],
        "category": row["category"],
        "title": row["title"],
        "url": row["url"] or "",
        "note": row["note"] or "",
        "username": dec(row["username_enc"]),
        "password": dec(row["password_enc"]),
    }


def upsert(item: dict) -> int:
    """按 (category, title) 幂等写入一条凭据。"""
    category = str(item.get("category", "")).strip() or "其他"
    title = str(item.get("title", "")).strip()
    if not title:
        raise ValueError("vault item title is empty")
    username_enc = enc(str(item.get("username", "") or ""))
    password_enc = enc(str(item.get("password", "") or ""))
    url = str(item.get("url", "") or "")
    note = str(item.get("note", "") or "")
    sort = int(item.get("sort", 100))
    now = int(time.time())
    row = db.q1("SELECT id FROM vault_items WHERE category=? AND title=?", (category, title))
    if row:
        db.ex(
            "UPDATE vault_items SET username_enc=?, password_enc=?, url=?, note=?, sort=?, updated_at=? WHERE id=?",
            (username_enc, password_enc, url, note, sort, now, row["id"]),
        )
        return row["id"]
    return db.ex(
        "INSERT INTO vault_items(category, title, username_enc, password_enc, url, note, sort, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (category, title, username_enc, password_enc, url, note, sort, now),
    )


def delete_by_key(category: str, title: str) -> int:
    return db.ex("DELETE FROM vault_items WHERE category=? AND title=?", (category, title))