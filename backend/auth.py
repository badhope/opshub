"""认证：Argon2id 密码哈希（argon2-cffi）、TOTP（pyotp）、会话与 CSRF。"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import time

import argon2
import pyotp

import db

SESSION_COOKIE = "opshub_sid"
SESSION_TTL = 12 * 3600
SESSION_TTL_REMEMBER = 7 * 86400
ROLES = ("admin", "operator", "viewer")
ROLE_LABELS = {"admin": "管理员", "operator": "运维员", "viewer": "只读访客"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,31}$")
API_TOKEN_PREFIX = "opshub_"

_login_failures: dict[str, list[float]] = {}
_hasher = argon2.PasswordHasher()


def hash_password(password: str) -> str:
    """Argon2id 哈希（argon2-cffi 默认参数：64 MiB / 3 轮 / 4 并行）。"""
    return _hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    if not isinstance(encoded, str) or not password or not encoded.startswith("$argon2"):
        return False
    try:
        return _hasher.verify(encoded, password)
    except Exception:
        return False


def needs_rehash(encoded: str) -> bool:
    """Argon2 参数过时则在新登录成功后重新哈希（非 Argon2 哈希一律不认）。"""
    if not isinstance(encoded, str) or not encoded.startswith("$argon2"):
        return False
    try:
        return _hasher.check_needs_rehash(encoded)
    except Exception:
        return False


def _prune_login_failures(now: float) -> None:
    stale = [ip for ip, ts in _login_failures.items() if not ts or now - ts[-1] >= 600]
    for ip in stale:
        _login_failures.pop(ip, None)


def login_rate_limited(ip: str) -> int:
    """连续失败 5 次锁定 10 分钟，返回剩余秒数（0 表示未锁定）。"""
    now = time.time()
    fails = [t for t in _login_failures.get(ip, []) if now - t < 600]
    if fails:
        _login_failures[ip] = fails
    else:
        _login_failures.pop(ip, None)
    if len(fails) >= 5:
        return int(600 - (now - fails[0])) + 1
    return 0


def record_login_failure(ip: str) -> None:
    now = time.time()
    if len(_login_failures) >= 512:
        _prune_login_failures(now)
        if len(_login_failures) >= 2048:  # 大量伪造来源 IP 时仍限制内存上限
            _login_failures.pop(next(iter(_login_failures)))
    _login_failures.setdefault(ip, []).append(now)


def clear_login_failures(ip: str) -> None:
    _login_failures.pop(ip, None)


# ---------- TOTP（pyotp，RFC 6238） ----------

def new_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp(secret: str, code: str) -> bool:
    code = (code or "").strip().replace(" ", "")
    if len(code) != 6 or not code.isdigit():
        return False
    try:
        return bool(pyotp.TOTP(secret).verify(code, valid_window=1))
    except Exception:
        return False


def totp_uri(username: str, secret: str, issuer: str = "OpsHub") -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=issuer)


# ---------- 会话 ----------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(user_id: int, ip: str, remember: bool = False) -> tuple[str, str, int]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    now = int(time.time())
    ttl = SESSION_TTL_REMEMBER if remember else SESSION_TTL
    db.ex(
        "INSERT INTO sessions(token_hash, user_id, csrf_token, created_at, expires_at, ip) VALUES(?,?,?,?,?,?)",
        (_hash_token(token), user_id, csrf, now, now + ttl, ip),
    )
    return token, csrf, ttl


def get_session(token: str | None) -> dict | None:
    if not token:
        return None
    row = db.q1(
        "SELECT s.token_hash, s.csrf_token, s.expires_at, u.id AS user_id, u.username, u.totp_enabled, "
        "u.role, u.active FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash=?",
        (_hash_token(token),),
    )
    if not row or row["expires_at"] < time.time() or not row.get("active"):
        return None
    row["role"] = row.get("role") or "admin"
    row["via_token"] = False
    return row


def destroy_session(token: str | None) -> None:
    if token:
        db.ex("DELETE FROM sessions WHERE token_hash=?", (_hash_token(token),))


def change_password(username: str, old: str, new: str) -> tuple[bool, str]:
    row = db.q1("SELECT id, password_hash FROM users WHERE username=?", (username,))
    if not row:
        return False, "用户不存在"
    if not verify_password(old, row["password_hash"]):
        return False, "当前密码不正确"
    if len(new) < 8:
        return False, "新密码至少 8 位"
    db.ex("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), row["id"]))
    db.ex("DELETE FROM sessions WHERE user_id=?", (row["id"],))  # 改密后全部会话失效
    return True, "密码已更新"

# ---------- 多用户与角色 ----------

def normalize_role(role: str) -> str:
    r = str(role or "viewer").strip().lower()
    if r not in ROLES:
        raise ValueError("角色只能是 admin / operator / viewer")
    return r


def public_user(row: dict) -> dict:
    return {
        "id": row["id"], "username": row["username"], "role": row.get("role") or "admin",
        "role_label": ROLE_LABELS.get(row.get("role") or "admin", row.get("role") or "admin"),
        "active": bool(row.get("active", 1)), "totp_enabled": bool(row.get("totp_enabled")),
        "created_at": row.get("created_at"),
    }


def _active_admin_count(exclude_id: int | None = None) -> int:
    if exclude_id is None:
        row = db.q1("SELECT COUNT(*) AS c FROM users WHERE role='admin' AND active=1")
    else:
        row = db.q1("SELECT COUNT(*) AS c FROM users WHERE role='admin' AND active=1 AND id<>?", (exclude_id,))
    return int(row["c"]) if row else 0


def list_users() -> list[dict]:
    rows = db.q("SELECT id, username, role, active, totp_enabled, created_at FROM users ORDER BY id ASC")
    return [public_user(dict(r)) for r in rows]


def create_user(username: str, password: str, role: str = "viewer") -> dict:
    name = str(username or "").strip()
    if not USERNAME_RE.match(name):
        raise ValueError("用户名需为 2-32 位字母 / 数字 / 下划线 / 点 / 连字符")
    if len(str(password or "")) < 8:
        raise ValueError("密码至少 8 位")
    r = normalize_role(role)
    if db.q1("SELECT id FROM users WHERE username=?", (name,)):
        raise ValueError("用户名已存在")
    uid = db.ex(
        "INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,1,?)",
        (name, hash_password(password), r, int(time.time())),
    )
    return public_user(db.q1("SELECT id, username, role, active, totp_enabled, created_at FROM users WHERE id=?", (uid,)))


def update_user(user_id: int, *, role: str | None = None, active: bool | None = None,
                password: str | None = None) -> dict:
    row = db.q1("SELECT * FROM users WHERE id=?", (user_id,))
    if not row:
        raise ValueError("用户不存在")
    cur_role = row.get("role") or "admin"
    cur_active = bool(row.get("active", 1))
    new_role = normalize_role(role) if role is not None else cur_role
    new_active = cur_active if active is None else bool(active)
    if cur_role == "admin" and cur_active and (new_role != "admin" or not new_active):
        if _active_admin_count(exclude_id=user_id) < 1:
            raise ValueError("至少保留一个启用的管理员")
    if password is not None and str(password) != "":
        if len(str(password)) < 8:
            raise ValueError("密码至少 8 位")
        db.ex("UPDATE users SET password_hash=?, role=?, active=? WHERE id=?",
              (hash_password(password), new_role, 1 if new_active else 0, user_id))
        db.ex("DELETE FROM sessions WHERE user_id=?", (user_id,))
    else:
        db.ex("UPDATE users SET role=?, active=? WHERE id=?", (new_role, 1 if new_active else 0, user_id))
    if not new_active:
        db.ex("DELETE FROM sessions WHERE user_id=?", (user_id,))
    out = db.q1("SELECT id, username, role, active, totp_enabled, created_at FROM users WHERE id=?", (user_id,))
    return public_user(dict(out))


def delete_user(user_id: int, actor_id: int | None = None) -> None:
    row = db.q1("SELECT * FROM users WHERE id=?", (user_id,))
    if not row:
        raise ValueError("用户不存在")
    if actor_id is not None and int(actor_id) == int(user_id):
        raise ValueError("不能删除当前登录账号")
    if (row.get("role") or "admin") == "admin" and bool(row.get("active", 1)) and _active_admin_count(exclude_id=user_id) < 1:
        raise ValueError("至少保留一个启用的管理员")
    db.ex("DELETE FROM sessions WHERE user_id=?", (user_id,))
    db.ex("DELETE FROM api_tokens WHERE user_id=?", (user_id,))
    db.ex("DELETE FROM users WHERE id=?", (user_id,))


# ---------- API Token ----------

TOKEN_SCOPES = ("read", "operate", "admin")


def default_scopes(role: str) -> list[str]:
    if role == "admin":
        return ["read", "operate", "admin"]
    if role == "operator":
        return ["read", "operate"]
    return ["read"]


def parse_scopes(raw, role: str = "viewer") -> list[str]:
    try:
        vals = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except Exception:
        vals = []
    if not isinstance(vals, list):
        vals = []
    allowed = default_scopes(role)
    out = [x for x in TOKEN_SCOPES if x in vals and x in allowed]
    return out or ["read"]


def create_api_token(user_id: int, name: str, expires_days: int | None = None, scopes: list[str] | None = None) -> tuple[str, dict]:
    title = str(name or "").strip()
    if not title or len(title) > 64:
        raise ValueError("令牌名称需为 1-64 个字符")
    user = db.q1("SELECT id, username, role, active FROM users WHERE id=?", (user_id,))
    if not user or not user.get("active"):
        raise ValueError("用户不存在或已停用")
    role = user.get("role") or "viewer"
    allowed = default_scopes(role)
    if scopes is None:
        granted = list(allowed)
    else:
        if not isinstance(scopes, list):
            raise ValueError("scopes 必须是列表")
        bad = [x for x in scopes if x not in TOKEN_SCOPES]
        if bad:
            raise ValueError(f"非法 scope：{bad[0]}（可选 read/operate/admin）")
        granted = [x for x in TOKEN_SCOPES if x in scopes and x in allowed]
        if not granted:
            raise ValueError("至少保留一个 scope；不能授予超出当前账号角色的权限")
    raw = API_TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + int(expires_days) * 86400 if expires_days else None
    prefix = raw[:14] + "…" + raw[-4:]
    tid = db.ex(
        "INSERT INTO api_tokens(user_id, name, token_hash, prefix, created_at, expires_at, scopes) VALUES(?,?,?,?,?,?,?)",
        (user_id, title, _hash_token(raw), prefix, now, expires_at, json.dumps(granted)),
    )
    meta = db.q1(
        "SELECT t.id, t.user_id, u.username, u.role, t.name, t.prefix, t.created_at, t.expires_at, t.last_used_at, t.last_ip, t.scopes "
        "FROM api_tokens t JOIN users u ON u.id=t.user_id WHERE t.id=?", (tid,)
    )
    meta["expired"] = False
    meta["scopes"] = granted
    return raw, dict(meta)


def list_api_tokens(user_id: int | None = None) -> list[dict]:
    now = int(time.time())
    if user_id is None:
        rows = db.q(
            "SELECT t.id, t.user_id, u.username, u.role, t.name, t.prefix, t.created_at, t.expires_at, t.last_used_at, t.last_ip, t.scopes "
            "FROM api_tokens t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC"
        )
    else:
        rows = db.q(
            "SELECT t.id, t.user_id, u.username, u.role, t.name, t.prefix, t.created_at, t.expires_at, t.last_used_at, t.last_ip, t.scopes "
            "FROM api_tokens t JOIN users u ON u.id=t.user_id WHERE t.user_id=? ORDER BY t.id DESC", (user_id,)
        )
    out = []
    for r in rows:
        d = dict(r)
        d["expired"] = bool(d.get("expires_at") and int(d["expires_at"]) < now)
        d["scopes"] = parse_scopes(d.get("scopes"), d.get("role") or "viewer")
        out.append(d)
    return out


def get_token_session(raw_token: str | None, ip: str = "") -> dict | None:
    raw = str(raw_token or "").strip()
    if not raw or not raw.startswith(API_TOKEN_PREFIX):
        return None
    row = db.q1(
        "SELECT t.id AS token_id, t.name AS token_name, t.expires_at, t.last_used_at, t.scopes, "
        "u.id AS user_id, u.username, u.role, u.totp_enabled, u.active "
        "FROM api_tokens t JOIN users u ON u.id = t.user_id WHERE t.token_hash=?",
        (_hash_token(raw),),
    )
    if not row or not row.get("active"):
        return None
    now = int(time.time())
    if row.get("expires_at") and int(row["expires_at"]) < now:
        return None
    if not row.get("last_used_at") or now - int(row["last_used_at"]) > 60:
        db.ex("UPDATE api_tokens SET last_used_at=?, last_ip=? WHERE id=?", (now, ip[:80], row["token_id"]))
    scopes = parse_scopes(row.get("scopes"), row.get("role") or "viewer")
    return {
        "token_hash": "", "csrf_token": "", "expires_at": row.get("expires_at") or now + 3600,
        "user_id": row["user_id"], "username": row["username"], "totp_enabled": row["totp_enabled"],
        "role": row.get("role") or "viewer", "via_token": True, "token_id": row["token_id"],
        "scopes": scopes, "scope": scopes,
    }


def revoke_api_token(token_id: int, user_id: int | None = None) -> bool:
    conn = db.connect()
    try:
        if user_id is None:
            cur = conn.execute("DELETE FROM api_tokens WHERE id=?", (token_id,))
        else:
            cur = conn.execute("DELETE FROM api_tokens WHERE id=? AND user_id=?", (token_id, user_id))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


# ---------- 恢复码（一次性） ----------

def _recovery_hash(code: str) -> str:
    norm = str(code or "").upper().replace("-", "").replace(" ", "")
    return hashlib.sha256(("opshub-recovery:" + norm).encode("utf-8")).hexdigest()


def generate_recovery_codes(user_id: int, count: int = 10) -> list[str]:
    codes = []
    for _ in range(max(1, min(int(count), 20))):
        raw = secrets.token_hex(5).upper()
        codes.append(f"{raw[:5]}-{raw[5:]}")
    db.recovery_codes_replace(user_id, [_recovery_hash(c) for c in codes])
    return codes


def recovery_code_status(user_id: int) -> dict:
    rows = db.recovery_codes_list(user_id)
    return {"total": len(rows), "unused": sum(1 for r in rows if not r.get("used_at"))}


def verify_recovery_code(user_id: int, code: str) -> bool:
    if not code:
        return False
    return db.recovery_code_consume(user_id, _recovery_hash(code))
