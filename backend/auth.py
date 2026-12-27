"""认证：Argon2id 密码哈希（argon2-cffi）、TOTP（pyotp）、会话与 CSRF。"""
from __future__ import annotations

import hashlib
import secrets
import time

import argon2
import pyotp

import db

SESSION_COOKIE = "opshub_sid"
SESSION_TTL = 12 * 3600
SESSION_TTL_REMEMBER = 7 * 86400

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
        "SELECT s.token_hash, s.csrf_token, s.expires_at, u.id AS user_id, u.username, u.totp_enabled "
        "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash=?",
        (_hash_token(token),),
    )
    if not row or row["expires_at"] < time.time():
        return None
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