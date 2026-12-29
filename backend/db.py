"""SQLite 存储层：所有持久化数据都在一个 SQLite 文件里，方便备份与迁移。"""
from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

DATA_DIR = Path(os.environ.get("OPSHUB_DATA", "/opt/opshub"))
DB_PATH = DATA_DIR / "opshub.db"


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=20000")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    totp_secret TEXT,
    totp_enabled INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    csrf_token TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    ip TEXT
);

CREATE TABLE IF NOT EXISTS metrics (
    server_id TEXT NOT NULL,
    ts INTEGER NOT NULL,
    cpu REAL,
    mem_pct REAL,
    mem_total_kb INTEGER,
    mem_used_kb INTEGER,
    disk_pct REAL,
    disk_total_kb INTEGER,
    disk_used_kb INTEGER,
    load1 REAL,
    load5 REAL,
    load15 REAL,
    uptime_s INTEGER,
    latency_ms INTEGER,
    hostname TEXT,
    os TEXT,
    kernel TEXT,
    cores INTEGER,
    PRIMARY KEY (server_id, ts)
);
CREATE INDEX IF NOT EXISTS idx_metrics_ts ON metrics(server_id, ts);

CREATE TABLE IF NOT EXISTS unit_states (
    server_id TEXT NOT NULL,
    unit TEXT NOT NULL,
    scope TEXT NOT NULL DEFAULT 'system',
    state TEXT,
    ts INTEGER NOT NULL,
    PRIMARY KEY (server_id, unit, scope)
);

CREATE TABLE IF NOT EXISTS service_checks (
    service_key TEXT NOT NULL,
    ts INTEGER NOT NULL,
    ok INTEGER NOT NULL,
    status_code INTEGER,
    latency_ms INTEGER,
    detail TEXT,
    PRIMARY KEY (service_key, ts)
);
CREATE INDEX IF NOT EXISTS idx_checks_ts ON service_checks(service_key, ts);

CREATE TABLE IF NOT EXISTS alert_state (
    rule_id TEXT NOT NULL,
    server_id TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 0,
    above_since INTEGER,
    active_since INTEGER,
    last_value REAL,
    last_ts INTEGER,
    PRIMARY KEY (rule_id, server_id)
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    level TEXT NOT NULL,
    kind TEXT NOT NULL,
    server_id TEXT,
    service_key TEXT,
    message TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);

CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    username TEXT,
    action TEXT NOT NULL,
    target TEXT,
    detail TEXT,
    ip TEXT,
    server_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit(ts);

CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS vault_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    username_enc TEXT,
    password_enc TEXT,
    url TEXT,
    note TEXT,
    sort INTEGER NOT NULL DEFAULT 100,
    updated_at INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_vault_uniq ON vault_items(category, title);
CREATE INDEX IF NOT EXISTS idx_events_server ON events(server_id, id);
CREATE INDEX IF NOT EXISTS idx_audit_server ON audit(server_id, id);
CREATE INDEX IF NOT EXISTS idx_sessions_exp ON sessions(expires_at);
"""


def init_db() -> None:
    conn = connect()
    try:
        # WAL 是数据库级持久设置，只在初始化时切换一次，避免每个请求连接都抢写锁
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def q(sql: str, args: tuple | list = ()) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(sql, args).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def q1(sql: str, args: tuple | list = ()) -> dict | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def ex(sql: str, args: tuple | list = ()) -> int:
    conn = connect()
    try:
        cur = conn.execute(sql, args)
        conn.commit()
        return cur.lastrowid or 0
    finally:
        conn.close()


def kv_get(key: str, default: str | None = None) -> str | None:
    row = q1("SELECT value FROM kv WHERE key=?", (key,))
    return row["value"] if row else default


def kv_set(key: str, value: str) -> None:
    ex(
        "INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def add_event(level: str, kind: str, message: str, server_id: str | None = None,
              service_key: str | None = None, ts: int | None = None) -> None:
    ex(
        "INSERT INTO events(ts, level, kind, server_id, service_key, message) VALUES(?,?,?,?,?,?)",
        (int(time.time()) if ts is None else ts, level, kind, server_id, service_key, message),
    )


def add_audit(username: str | None, action: str, target: str = "", detail: str = "", ip: str = "",
              server_id: str | None = None) -> None:
    ex(
        "INSERT INTO audit(ts, username, action, target, detail, ip, server_id) VALUES(?,?,?,?,?,?,?)",
        (int(time.time()), username, action, target, detail[:500], ip, server_id),
    )


def cleanup_old(days_metrics: int = 7, days_checks: int = 30, days_events: int = 60, days_audit: int = 90) -> None:
    now = int(time.time())
    ex("DELETE FROM metrics WHERE ts < ?", (now - days_metrics * 86400,))
    ex("DELETE FROM service_checks WHERE ts < ?", (now - days_checks * 86400,))
    ex("DELETE FROM events WHERE ts < ?", (now - days_events * 86400,))
    ex("DELETE FROM audit WHERE ts < ?", (now - days_audit * 86400,))
    ex("DELETE FROM sessions WHERE expires_at < ?", (now,))


def backup_db(keep: int = 7) -> str | None:
    """用 SQLite 在线备份 API 生成每日快照（DATA_DIR/backups/opshub-YYYYMMDD.db，0600），保留最近 keep 份。"""
    if not DB_PATH.exists():
        return None
    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(backup_dir, 0o700)
    except OSError:
        pass
    dst_path = backup_dir / f"opshub-{time.strftime('%Y%m%d')}.db"
    if dst_path.exists():
        return None
    src = connect()
    dst = sqlite3.connect(str(dst_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    try:
        os.chmod(dst_path, 0o600)
    except OSError:
        pass
    backups = sorted(backup_dir.glob("opshub-*.db"))
    for old in backups[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return str(dst_path)
