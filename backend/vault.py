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


def get_meta(item_id: int) -> dict | None:
    return db.q1("SELECT id, category, title FROM vault_items WHERE id=?", (item_id,))


def _clean_fields(item: dict) -> tuple[str, str, str]:
    category = str(item.get("category", "")).strip() or "其他"
    title = str(item.get("title", "")).strip()
    if not title:
        raise ValueError("凭据名称不能为空")
    if len(title) > 120 or len(category) > 60:
        raise ValueError("名称或分类过长")
    return category, title, str(item.get("note", "") or "").strip()


def create_item(item: dict) -> int:
    """新增一条凭据；同一分类下名称不可重复。"""
    category, title, note = _clean_fields(item)
    if db.q1("SELECT id FROM vault_items WHERE category=? AND title=?", (category, title)):
        raise ValueError("同一分类下已存在同名凭据")
    url = str(item.get("url", "") or "").strip()
    try:
        sort = int(item.get("sort", 100))
    except (TypeError, ValueError):
        sort = 100
    return db.ex(
        "INSERT INTO vault_items(category, title, username_enc, password_enc, url, note, sort, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (category, title, enc(str(item.get("username", "") or "")), enc(str(item.get("password", "") or "")),
         url, note, sort, int(time.time())),
    )


def update_item(item_id: int, item: dict) -> bool:
    """更新凭据元信息；username/password 留空表示保持原有密文不变。"""
    row = db.q1("SELECT * FROM vault_items WHERE id=?", (item_id,))
    if not row:
        return False
    category = str(item.get("category", row["category"])).strip() or "其他"
    title = str(item.get("title", row["title"])).strip()
    if not title:
        raise ValueError("凭据名称不能为空")
    if len(title) > 120 or len(category) > 60:
        raise ValueError("名称或分类过长")
    dup = db.q1("SELECT id FROM vault_items WHERE category=? AND title=? AND id<>?", (category, title, item_id))
    if dup:
        raise ValueError("同一分类下已存在同名凭据")
    username = str(item.get("username") or "")
    password = str(item.get("password") or "")
    username_enc = enc(username) if username else row["username_enc"]
    password_enc = enc(password) if password else row["password_enc"]
    url = str(item.get("url", row["url"] or "")).strip()
    note = str(item.get("note", row["note"] or "")).strip()
    db.ex(
        "UPDATE vault_items SET category=?, title=?, username_enc=?, password_enc=?, url=?, note=?, updated_at=? WHERE id=?",
        (category, title, username_enc, password_enc, url, note, int(time.time()), item_id),
    )
    return True


def delete_item(item_id: int) -> bool:
    if not db.q1("SELECT id FROM vault_items WHERE id=?", (item_id,)):
        return False
    db.ex("DELETE FROM vault_items WHERE id=?", (item_id,))
    return True
