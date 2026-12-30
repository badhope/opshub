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
    role TEXT NOT NULL DEFAULT 'admin',
    active INTEGER NOT NULL DEFAULT 1,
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
    swap_pct REAL,
    net_rx_bytes INTEGER,
    net_tx_bytes INTEGER,
    net_rx_bps REAL,
    net_tx_bps REAL,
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

CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    dedupe_key TEXT NOT NULL,
    server_id TEXT,
    service_key TEXT,
    rule_id TEXT,
    level TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT,
    started_ts INTEGER NOT NULL,
    last_ts INTEGER NOT NULL,
    resolved_ts INTEGER,
    peak_value REAL,
    last_value REAL,
    threshold REAL,
    unit TEXT,
    acked INTEGER NOT NULL DEFAULT 0,
    note TEXT
);
CREATE INDEX IF NOT EXISTS idx_incidents_key ON incidents(dedupe_key, resolved_ts);
CREATE INDEX IF NOT EXISTS idx_incidents_started ON incidents(started_ts);

CREATE TABLE IF NOT EXISTS metrics_rollup (
    server_id TEXT NOT NULL,
    bucket TEXT NOT NULL,
    ts INTEGER NOT NULL,
    samples INTEGER NOT NULL DEFAULT 0,
    cpu REAL,
    mem_pct REAL,
    disk_pct REAL,
    load1 REAL,
    load5 REAL,
    load15 REAL,
    uptime_s REAL,
    latency_ms REAL,
    swap_pct REAL,
    net_rx_bps REAL,
    net_tx_bps REAL,
    PRIMARY KEY (server_id, bucket, ts)
);
CREATE INDEX IF NOT EXISTS idx_rollup_ts ON metrics_rollup(server_id, bucket, ts);

CREATE TABLE IF NOT EXISTS task_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    name TEXT,
    type TEXT,
    ts INTEGER NOT NULL,
    duration_ms INTEGER,
    ok INTEGER NOT NULL DEFAULT 0,
    summary TEXT,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_task_runs_task ON task_runs(task_id, id);
CREATE INDEX IF NOT EXISTS idx_task_runs_ts ON task_runs(ts);

CREATE TABLE IF NOT EXISTS task_state (
    task_id TEXT PRIMARY KEY,
    last_run_ts INTEGER,
    last_ok INTEGER,
    last_summary TEXT,
    last_duration_ms INTEGER
);

CREATE TABLE IF NOT EXISTS api_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    prefix TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER,
    last_used_at INTEGER,
    last_ip TEXT
);
CREATE INDEX IF NOT EXISTS idx_api_tokens_user ON api_tokens(user_id);

CREATE TABLE IF NOT EXISTS server_facts (
    server_id TEXT PRIMARY KEY,
    ts INTEGER NOT NULL,
    pending_updates INTEGER,
    reboot_required INTEGER NOT NULL DEFAULT 0,
    pkg_manager TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS probe_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    probe_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    ts INTEGER NOT NULL,
    ok INTEGER NOT NULL DEFAULT 0,
    latency_ms REAL,
    detail TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_probe_results_key_ts ON probe_results(probe_id, source_id, target_id, ts);
CREATE INDEX IF NOT EXISTS idx_probe_results_ts ON probe_results(ts);

CREATE TABLE IF NOT EXISTS notification_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    hook_id TEXT NOT NULL,
    hook_type TEXT NOT NULL DEFAULT '',
    event_kind TEXT NOT NULL DEFAULT '',
    level TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    ok INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 1,
    detail TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_notify_logs_ts ON notification_logs(ts);

CREATE TABLE IF NOT EXISTS agent_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT NOT NULL UNIQUE,
    prefix TEXT NOT NULL,
    server_id TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS agent_reports (
    server_id TEXT PRIMARY KEY,
    ts INTEGER NOT NULL,
    version TEXT NOT NULL DEFAULT '',
    ip TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS recovery_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    code_hash TEXT NOT NULL,
    used_at INTEGER,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS server_acl (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    server_id TEXT NOT NULL DEFAULT '',
    tag TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    UNIQUE(username, server_id, tag)
);
CREATE TABLE IF NOT EXISTS deploy_vars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope TEXT NOT NULL DEFAULT 'global',
    key TEXT NOT NULL,
    value TEXT NOT NULL DEFAULT '',
    is_secret INTEGER NOT NULL DEFAULT 0,
    vault_id INTEGER,
    updated_at INTEGER NOT NULL,
    UNIQUE(scope, key)
);
CREATE TABLE IF NOT EXISTS procedures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    steps_json TEXT NOT NULL DEFAULT '[]',
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS procedure_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    procedure_id INTEGER NOT NULL,
    ts INTEGER NOT NULL,
    ok INTEGER NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT '',
    username TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ddns_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    zone TEXT NOT NULL,
    record TEXT NOT NULL,
    record_type TEXT NOT NULL DEFAULT 'A',
    sub_domain TEXT NOT NULL DEFAULT '',
    vault_id INTEGER,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_ip TEXT NOT NULL DEFAULT '',
    last_ok INTEGER,
    last_ts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ddns_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL,
    ts INTEGER NOT NULL,
    ip TEXT NOT NULL DEFAULT '',
    ok INTEGER NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS server_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    server_ids TEXT NOT NULL DEFAULT '[]',
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    group_name TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL DEFAULT 100,
    open_new INTEGER NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS compose_deployments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    server_id TEXT NOT NULL,
    stack TEXT NOT NULL,
    action TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'yaml',
    ref TEXT NOT NULL DEFAULT '',
    ok INTEGER NOT NULL DEFAULT 1,
    detail TEXT NOT NULL DEFAULT '',
    username TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_compose_dep_stack ON compose_deployments(server_id, stack, ts);

CREATE TABLE IF NOT EXISTS silences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL DEFAULT '',
    server_id TEXT NOT NULL DEFAULT '',
    service_key TEXT NOT NULL DEFAULT '',
    until_ts INTEGER NOT NULL,
    created_by TEXT NOT NULL DEFAULT '',
    created_ts INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_silences_until ON silences(until_ts);
"""


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db() -> None:
    conn = connect()
    try:
        # WAL 是数据库级持久设置，只在初始化时切换一次，避免每个请求连接都抢写锁
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        # 兼容旧库：增量列迁移（幂等）
        _ensure_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'admin'")
        _ensure_column(conn, "users", "active", "INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "metrics", "swap_pct", "REAL")
        _ensure_column(conn, "metrics", "net_rx_bytes", "INTEGER")
        _ensure_column(conn, "metrics", "net_tx_bytes", "INTEGER")
        _ensure_column(conn, "metrics", "net_rx_bps", "REAL")
        _ensure_column(conn, "metrics", "net_tx_bps", "REAL")
        _ensure_column(conn, "metrics_rollup", "swap_pct", "REAL")
        _ensure_column(conn, "metrics_rollup", "net_rx_bps", "REAL")
        _ensure_column(conn, "metrics_rollup", "net_tx_bps", "REAL")
        for col, typ in (("cpu_per_core", "TEXT"), ("disk_read_bytes", "INTEGER"), ("disk_write_bytes", "INTEGER"),
                         ("disk_read_bps", "REAL"), ("disk_write_bps", "REAL"), ("net_ifaces", "TEXT"),
                         ("temp_max", "REAL"), ("smart_ok", "INTEGER"), ("smart_detail", "TEXT"),
                         ("zfs_ok", "INTEGER"), ("zfs_detail", "TEXT"), ("battery_pct", "REAL")):
            _ensure_column(conn, "metrics", col, typ)
        for col, typ in (("disk_read_bps", "REAL"), ("disk_write_bps", "REAL"), ("temp_max", "REAL")):
            _ensure_column(conn, "metrics_rollup", col, typ)
        for col, typ in (("ack_ts", "INTEGER"), ("ack_by", "TEXT"), ("public", "INTEGER NOT NULL DEFAULT 1")):
            _ensure_column(conn, "incidents", col, typ)
        _ensure_column(conn, "api_tokens", "scopes", "TEXT NOT NULL DEFAULT '[]'")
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


def cleanup_old(days_metrics: int = 7, days_checks: int = 30, days_events: int = 90, days_audit: int = 90,
                days_hourly: int = 180, days_daily: int = 730, days_incidents: int = 365, days_tasks: int = 90,
                days_task_runs: int | None = None, days_notifications: int = 30) -> None:
    now = int(time.time())
    if days_task_runs is not None:
        days_tasks = days_task_runs
    rollup_metrics(now)
    ex("DELETE FROM metrics WHERE ts < ?", (now - days_metrics * 86400,))
    ex("DELETE FROM metrics_rollup WHERE bucket='hour' AND ts < ?", (now - days_hourly * 86400,))
    ex("DELETE FROM metrics_rollup WHERE bucket='day' AND ts < ?", (now - days_daily * 86400,))
    ex("DELETE FROM service_checks WHERE ts < ?", (now - days_checks * 86400,))
    ex("DELETE FROM events WHERE ts < ?", (now - days_events * 86400,))
    ex("DELETE FROM audit WHERE ts < ?", (now - days_audit * 86400,))
    ex("DELETE FROM incidents WHERE resolved_ts IS NOT NULL AND resolved_ts < ?", (now - days_incidents * 86400,))
    ex("DELETE FROM task_runs WHERE ts < ?", (now - days_tasks * 86400,))
    ex("DELETE FROM probe_results WHERE ts < ?", (now - days_checks * 86400,))
    ex("DELETE FROM notification_logs WHERE ts < ?", (now - days_notifications * 86400,))
    ex("DELETE FROM silences WHERE until_ts < ?", (now - 86400,))
    ex("DELETE FROM sessions WHERE expires_at < ?", (now,))


def rollup_metrics(now: int | None = None) -> dict:
    """将原始 20 秒指标聚合为小时 / 天降采样：原始保留 7 天，小时保留 180 天，天保留 730 天。"""
    now = int(time.time()) if now is None else int(now)
    raw_rows = q(
        "SELECT server_id, (ts/3600)*3600 AS bts, COUNT(*) AS n, AVG(cpu) AS cpu, AVG(mem_pct) AS mem_pct, "
        "AVG(disk_pct) AS disk_pct, AVG(load1) AS load1, AVG(load5) AS load5, AVG(load15) AS load15, "
        "AVG(uptime_s) AS uptime_s, AVG(latency_ms) AS latency_ms, AVG(swap_pct) AS swap_pct, "
        "AVG(net_rx_bps) AS net_rx_bps, AVG(net_tx_bps) AS net_tx_bps, AVG(disk_read_bps) AS disk_read_bps, "
        "AVG(disk_write_bps) AS disk_write_bps, AVG(temp_max) AS temp_max FROM metrics GROUP BY server_id, (ts/3600)*3600"
    )
    for r in raw_rows:
        ex(
            "INSERT INTO metrics_rollup(server_id, bucket, ts, samples, cpu, mem_pct, disk_pct, load1, load5, load15, uptime_s, latency_ms, swap_pct, net_rx_bps, net_tx_bps, disk_read_bps, disk_write_bps, temp_max) "
            "VALUES(?, 'hour', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(server_id, bucket, ts) DO UPDATE SET samples=excluded.samples, "
            "cpu=excluded.cpu, mem_pct=excluded.mem_pct, disk_pct=excluded.disk_pct, load1=excluded.load1, load5=excluded.load5, "
            "load15=excluded.load15, uptime_s=excluded.uptime_s, latency_ms=excluded.latency_ms, swap_pct=excluded.swap_pct, "
            "net_rx_bps=excluded.net_rx_bps, net_tx_bps=excluded.net_tx_bps, disk_read_bps=excluded.disk_read_bps, "
            "disk_write_bps=excluded.disk_write_bps, temp_max=excluded.temp_max",
            (r["server_id"], r["bts"], r["n"], r["cpu"], r["mem_pct"], r["disk_pct"], r["load1"], r["load5"], r["load15"], r["uptime_s"], r["latency_ms"], r["swap_pct"], r["net_rx_bps"], r["net_tx_bps"], r["disk_read_bps"], r["disk_write_bps"], r["temp_max"]),
        )
    day_rows = q(
        "SELECT server_id, (ts/86400)*86400 AS dts, SUM(samples) AS n, "
        "SUM(cpu*samples)/NULLIF(SUM(CASE WHEN cpu IS NOT NULL THEN samples ELSE 0 END),0) AS cpu, "
        "SUM(mem_pct*samples)/NULLIF(SUM(CASE WHEN mem_pct IS NOT NULL THEN samples ELSE 0 END),0) AS mem_pct, "
        "SUM(disk_pct*samples)/NULLIF(SUM(CASE WHEN disk_pct IS NOT NULL THEN samples ELSE 0 END),0) AS disk_pct, "
        "SUM(load1*samples)/NULLIF(SUM(CASE WHEN load1 IS NOT NULL THEN samples ELSE 0 END),0) AS load1, "
        "SUM(load5*samples)/NULLIF(SUM(CASE WHEN load5 IS NOT NULL THEN samples ELSE 0 END),0) AS load5, "
        "SUM(load15*samples)/NULLIF(SUM(CASE WHEN load15 IS NOT NULL THEN samples ELSE 0 END),0) AS load15, "
        "SUM(uptime_s*samples)/NULLIF(SUM(CASE WHEN uptime_s IS NOT NULL THEN samples ELSE 0 END),0) AS uptime_s, "
        "SUM(latency_ms*samples)/NULLIF(SUM(CASE WHEN latency_ms IS NOT NULL THEN samples ELSE 0 END),0) AS latency_ms, "
        "SUM(swap_pct*samples)/NULLIF(SUM(CASE WHEN swap_pct IS NOT NULL THEN samples ELSE 0 END),0) AS swap_pct, "
        "SUM(net_rx_bps*samples)/NULLIF(SUM(CASE WHEN net_rx_bps IS NOT NULL THEN samples ELSE 0 END),0) AS net_rx_bps, "
        "SUM(net_tx_bps*samples)/NULLIF(SUM(CASE WHEN net_tx_bps IS NOT NULL THEN samples ELSE 0 END),0) AS net_tx_bps, "
        "SUM(disk_read_bps*samples)/NULLIF(SUM(CASE WHEN disk_read_bps IS NOT NULL THEN samples ELSE 0 END),0) AS disk_read_bps, "
        "SUM(disk_write_bps*samples)/NULLIF(SUM(CASE WHEN disk_write_bps IS NOT NULL THEN samples ELSE 0 END),0) AS disk_write_bps, "
        "MAX(temp_max) AS temp_max "
        "FROM metrics_rollup WHERE bucket='hour' GROUP BY server_id, (ts/86400)*86400"
    )
    for r in day_rows:
        ex(
            "INSERT INTO metrics_rollup(server_id, bucket, ts, samples, cpu, mem_pct, disk_pct, load1, load5, load15, uptime_s, latency_ms, swap_pct, net_rx_bps, net_tx_bps, disk_read_bps, disk_write_bps, temp_max) "
            "VALUES(?, 'day', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(server_id, bucket, ts) DO UPDATE SET samples=excluded.samples, "
            "cpu=excluded.cpu, mem_pct=excluded.mem_pct, disk_pct=excluded.disk_pct, load1=excluded.load1, load5=excluded.load5, "
            "load15=excluded.load15, uptime_s=excluded.uptime_s, latency_ms=excluded.latency_ms, swap_pct=excluded.swap_pct, "
            "net_rx_bps=excluded.net_rx_bps, net_tx_bps=excluded.net_tx_bps, disk_read_bps=excluded.disk_read_bps, "
            "disk_write_bps=excluded.disk_write_bps, temp_max=excluded.temp_max",
            (r["server_id"], r["dts"], r["n"], r["cpu"], r["mem_pct"], r["disk_pct"], r["load1"], r["load5"], r["load15"], r["uptime_s"], r["latency_ms"], r["swap_pct"], r["net_rx_bps"], r["net_tx_bps"], r["disk_read_bps"], r["disk_write_bps"], r["temp_max"]),
        )
    return {"hourly": len(raw_rows), "daily": len(day_rows), "ts": now}


def metrics_points(server_id: str, hours: float, now: int | None = None) -> dict:
    """查询监控曲线：≤72h 用原始数据，≤90d 用小时降采样，更久用天降采样。"""
    now = int(time.time()) if now is None else int(now)
    since = int(now - hours * 3600)
    if hours <= 72:
        if hours <= 1:
            bucket = 20
        elif hours <= 6:
            bucket = 60
        elif hours <= 24:
            bucket = 180
        else:
            bucket = 600
        rows = q(
            "SELECT (ts/?)*? AS ts, AVG(cpu) AS cpu, AVG(mem_pct) AS mem_pct, AVG(disk_pct) AS disk_pct, "
            "AVG(load1) AS load1, AVG(swap_pct) AS swap_pct, AVG(net_rx_bps) AS net_rx_bps, AVG(net_tx_bps) AS net_tx_bps, "
            "AVG(disk_read_bps) AS disk_read_bps, AVG(disk_write_bps) AS disk_write_bps, AVG(temp_max) AS temp_max "
            "FROM metrics WHERE server_id=? AND ts>=? GROUP BY (ts/?)*? ORDER BY ts ASC",
            (bucket, bucket, server_id, since, bucket, bucket),
        )
        return {"points": rows, "bucket": bucket, "source": "raw"}
    source = "hour" if hours <= 2160 else "day"
    bucket = 3600 if source == "hour" else 86400
    rows = q(
        "SELECT ts, cpu, mem_pct, disk_pct, load1, samples, swap_pct, net_rx_bps, net_tx_bps, disk_read_bps, disk_write_bps, temp_max FROM metrics_rollup "
        "WHERE server_id=? AND bucket=? AND ts>=? ORDER BY ts ASC",
        (server_id, source, since),
    )
    return {"points": rows, "bucket": bucket, "source": source}


# ---------------- 多节点网络拨测结果 ----------------

def probe_result_add(probe_id: str, source_id: str, target_id: str, ts: int, ok: bool,
                     latency_ms: float | None, detail: str = "") -> int:
    return ex(
        "INSERT INTO probe_results(probe_id, source_id, target_id, ts, ok, latency_ms, detail) VALUES(?,?,?,?,?,?,?)",
        (probe_id, source_id, target_id, int(ts), 1 if ok else 0, latency_ms, (detail or "")[:300]),
    )


def probe_results(probe_id: str | None = None, since_ts: int | None = None, limit: int = 500) -> list[dict]:
    where, args = [], []
    if probe_id:
        where.append("probe_id=?")
        args.append(probe_id)
    if since_ts is not None:
        where.append("ts>=?")
        args.append(int(since_ts))
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    return q(f"SELECT id, probe_id, source_id, target_id, ts, ok, latency_ms, detail FROM probe_results{clause} ORDER BY ts DESC LIMIT ?",
             tuple(args) + (int(limit),))


# ---------------- 告警确认 / 静默 / 通知日志 ----------------

def notification_log_add(hook_id: str, hook_type: str, event_kind: str, level: str, message: str,
                         ts: int, ok: bool, attempts: int, detail: str = "", duration_ms: int = 0) -> int:
    return ex(
        "INSERT INTO notification_logs(hook_id, hook_type, event_kind, level, message, ts, ok, attempts, detail, duration_ms) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (hook_id, hook_type, event_kind, level, (message or "")[:240], int(ts), 1 if ok else 0,
         int(attempts), (detail or "")[:240], int(duration_ms)),
    )


def notification_logs(limit: int = 100, hook_id: str = "") -> list[dict]:
    limit = max(1, min(int(limit), 500))
    if hook_id:
        return q("SELECT * FROM notification_logs WHERE hook_id=? ORDER BY id DESC LIMIT ?", (hook_id, limit))
    return q("SELECT * FROM notification_logs ORDER BY id DESC LIMIT ?", (limit,))


def notification_log_get(log_id: int) -> dict | None:
    return q1("SELECT * FROM notification_logs WHERE id=?", (log_id,))


def incident_get(incident_id: int) -> dict | None:
    return q1("SELECT * FROM incidents WHERE id=?", (incident_id,))


def incident_ack(incident_id: int, username: str, note: str = "", ts: int | None = None) -> bool:
    ts = int(time.time()) if ts is None else int(ts)
    conn = connect()
    try:
        cur = conn.execute(
            "UPDATE incidents SET acked=1, ack_ts=?, ack_by=?, note=COALESCE(NULLIF(?, ''), note) WHERE id=?",
            (ts, username[:64], (note or "")[:300], incident_id),
        )
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def incident_manual_resolve(incident_id: int, username: str, note: str = "", ts: int | None = None) -> bool:
    ts = int(time.time()) if ts is None else int(ts)
    row = q1("SELECT * FROM incidents WHERE id=?", (incident_id,))
    if not row or row.get("resolved_ts") is not None:
        return False
    conn = connect()
    try:
        cur = conn.execute(
            "UPDATE incidents SET resolved_ts=?, last_ts=?, note=COALESCE(NULLIF(?, ''), note) WHERE id=? AND resolved_ts IS NULL",
            (ts, ts, (note or f"由 {username} 手动恢复")[:300], incident_id),
        )
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def incident_active_any(server_id: str = "", service_key: str = "", rule_id: str = "") -> bool:
    where, args = ["resolved_ts IS NULL"], []
    if server_id:
        where.append("server_id=?")
        args.append(server_id)
    if service_key:
        where.append("service_key=?")
        args.append(service_key)
    if rule_id:
        where.append("rule_id=?")
        args.append(rule_id)
    return bool(q1(f"SELECT id FROM incidents WHERE {' AND '.join(where)} LIMIT 1", tuple(args)))


def incident_public_recent(limit: int = 20, days: int = 90) -> list[dict]:
    limit = max(1, min(int(limit), 50))
    since = int(time.time()) - max(1, int(days)) * 86400
    return q("SELECT id, kind, level, title, started_ts, resolved_ts FROM incidents "
             "WHERE COALESCE(public, 1)=1 AND started_ts>=? ORDER BY started_ts DESC LIMIT ?", (since, limit))


def silence_add(rule_id: str, server_id: str, service_key: str, until_ts: int, created_by: str, note: str = "") -> int:
    return ex(
        "INSERT INTO silences(rule_id, server_id, service_key, until_ts, created_by, created_ts, note) VALUES(?,?,?,?,?,?,?)",
        ((rule_id or "")[:80], (server_id or "")[:80], (service_key or "")[:120], int(until_ts), (created_by or "")[:64],
         int(time.time()), (note or "")[:200]),
    )


def silence_active(rule_id: str, server_id: str, service_key: str, ts: int | None = None) -> bool:
    ts = int(time.time()) if ts is None else int(ts)
    rows = q("SELECT * FROM silences WHERE until_ts>=?", (ts,))
    for r in rows:
        if r.get("rule_id") and rule_id and r["rule_id"] != rule_id:
            continue
        if r.get("server_id") and server_id and r["server_id"] != server_id:
            continue
        if r.get("service_key") and service_key and r["service_key"] != service_key:
            continue
        return True
    return False


def silence_list(active_only: bool = True) -> list[dict]:
    if active_only:
        return q("SELECT * FROM silences WHERE until_ts>=? ORDER BY until_ts ASC", (int(time.time()),))
    return q("SELECT * FROM silences ORDER BY id DESC LIMIT 100")


# ---------------- 告警历史 / 事件闭环 ----------------

def incident_open(kind: str, dedupe_key: str, title: str, level: str = "warning", server_id: str | None = None,
                  service_key: str | None = None, rule_id: str | None = None, detail: str = "",
                  threshold: float | None = None, unit: str = "", value: float | None = None, ts: int | None = None,
                  note: str | None = None) -> int:
    ts = int(time.time()) if ts is None else int(ts)
    row = q1("SELECT id, peak_value FROM incidents WHERE dedupe_key=? AND resolved_ts IS NULL ORDER BY id DESC LIMIT 1", (dedupe_key,))
    if row:
        peak = value
        if row.get("peak_value") is not None:
            peak = max(float(row["peak_value"]), float(value)) if value is not None else row["peak_value"]
        ex(
            "UPDATE incidents SET last_ts=?, level=?, title=?, detail=?, last_value=COALESCE(?, last_value), "
            "peak_value=COALESCE(?, peak_value), threshold=COALESCE(?, threshold), unit=?, note=COALESCE(?, note) WHERE id=?",
            (ts, level, title, detail, value, peak, threshold, unit, note, row["id"]),
        )
        return int(row["id"])
    return ex(
        "INSERT INTO incidents(kind, dedupe_key, server_id, service_key, rule_id, level, title, detail, started_ts, last_ts, "
        "peak_value, last_value, threshold, unit, note, public) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (kind, dedupe_key, server_id, service_key, rule_id, level, title, detail, ts, ts, value, value, threshold, unit, note, 1),
    )


def incident_resolve(dedupe_key: str, ts: int | None = None, detail: str | None = None, note: str | None = None) -> int:
    ts = int(time.time()) if ts is None else int(ts)
    conn = connect()
    try:
        cur = conn.execute(
            "UPDATE incidents SET resolved_ts=?, last_ts=?, detail=COALESCE(?, detail), note=COALESCE(?, note) "
            "WHERE dedupe_key=? AND resolved_ts IS NULL",
            (ts, ts, detail, note, dedupe_key),
        )
        conn.commit()
        return cur.rowcount or 0
    finally:
        conn.close()


def incident_list(limit: int = 100, active_only: bool = False, kind: str = "", server_id: str = "",
                  before_id: int = 0) -> list[dict]:
    limit = max(1, min(int(limit), 500))
    where, args = [], []
    if active_only:
        where.append("resolved_ts IS NULL")
    if kind:
        where.append("kind=?")
        args.append(kind)
    if server_id:
        where.append("server_id=?")
        args.append(server_id)
    if before_id and before_id > 0:
        where.append("id<?")
        args.append(int(before_id))
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    args.append(limit)
    return q(f"SELECT * FROM incidents {clause} ORDER BY (resolved_ts IS NULL) DESC, started_ts DESC, id DESC LIMIT ?", tuple(args))


def incident_summary() -> dict:
    now = int(time.time())
    active = q1("SELECT COUNT(*) AS c FROM incidents WHERE resolved_ts IS NULL")
    today = q1("SELECT COUNT(*) AS c FROM incidents WHERE started_ts>=?", (now - 86400,))
    mttr = q1("SELECT AVG(resolved_ts - started_ts) AS a FROM incidents WHERE resolved_ts IS NOT NULL AND resolved_ts>=?", (now - 30 * 86400,))
    return {"active": int(active["c"]) if active else 0, "last_24h": int(today["c"]) if today else 0,
            "mttr_30d": round(float(mttr["a"]), 1) if mttr and mttr.get("a") is not None else None}


# ---------------- 定时任务运行记录 ----------------

def task_state_all() -> dict[str, dict]:
    return {r["task_id"]: r for r in q("SELECT * FROM task_state")}


def task_state_set(task_id: str, last_run_ts: int, ok: bool | None, summary: str = "", duration_ms: int = 0) -> None:
    ex(
        "INSERT INTO task_state(task_id, last_run_ts, last_ok, last_summary, last_duration_ms) VALUES(?,?,?,?,?) "
        "ON CONFLICT(task_id) DO UPDATE SET last_run_ts=excluded.last_run_ts, last_ok=excluded.last_ok, "
        "last_summary=excluded.last_summary, last_duration_ms=excluded.last_duration_ms",
        (task_id, int(last_run_ts), None if ok is None else (1 if ok else 0), summary[:400], int(duration_ms)),
    )


def task_run_add(task_id: str, name: str, type_: str, ts: int, duration_ms: int, ok: bool, summary: str, detail: str = "") -> int:
    return ex(
        "INSERT INTO task_runs(task_id, name, type, ts, duration_ms, ok, summary, detail) VALUES(?,?,?,?,?,?,?,?)",
        (task_id, name, type_, int(ts), int(duration_ms), 1 if ok else 0, summary[:400], detail[:8000]),
    )


def task_runs_list(task_id: str = "", limit: int = 50) -> list[dict]:
    limit = max(1, min(int(limit), 300))
    if task_id:
        return q("SELECT * FROM task_runs WHERE task_id=? ORDER BY id DESC LIMIT ?", (task_id, limit))
    return q("SELECT * FROM task_runs ORDER BY id DESC LIMIT ?", (limit,))


def backup_db(keep: int = 7, force: bool = False) -> str | None:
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
    if dst_path.exists() and not force:
        return None
    if dst_path.exists():
        try:
            dst_path.unlink()
        except OSError:
            pass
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


# ---------------- 服务器事实（系统更新 / 重启提醒） ----------------

def facts_set(server_id: str, ts: int, pending_updates: int | None, reboot_required: bool, pkg_manager: str = "", error: str = "") -> None:
    ex(
        "INSERT INTO server_facts(server_id, ts, pending_updates, reboot_required, pkg_manager, error) VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(server_id) DO UPDATE SET ts=excluded.ts, pending_updates=excluded.pending_updates, "
        "reboot_required=excluded.reboot_required, pkg_manager=excluded.pkg_manager, error=excluded.error",
        (server_id, int(ts), pending_updates, 1 if reboot_required else 0, pkg_manager[:40], error[:300]),
    )


def facts_get(server_id: str) -> dict | None:
    return q1("SELECT * FROM server_facts WHERE server_id=?", (server_id,))


def facts_all() -> dict[str, dict]:
    return {r["server_id"]: r for r in q("SELECT * FROM server_facts")}


# ---------------- Compose 部署历史（v1.22.0） ----------------

def compose_deployment_add(server_id: str, stack: str, action: str, source: str, ref: str,
                           ok: bool, detail: str, username: str, ts: int | None = None) -> int:
    return ex(
        "INSERT INTO compose_deployments(ts, server_id, stack, action, source, ref, ok, detail, username) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (int(ts if ts is not None else time.time()), server_id[:80], stack[:80], action[:20], source[:20],
         (ref or "")[:300], 1 if ok else 0, (detail or "")[:400], (username or "")[:64]),
    )


def compose_deployments(server_id: str = "", stack: str = "", limit: int = 50) -> list[dict]:
    limit = max(1, min(int(limit), 200))
    where, args = [], []
    if server_id:
        where.append("server_id=?")
        args.append(server_id)
    if stack:
        where.append("stack=?")
        args.append(stack)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    return q(f"SELECT * FROM compose_deployments{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit,))


# ---------------- Agent（v1.25.0） ----------------

def agent_token_add(token_hash: str, prefix: str, server_id: str, name: str, created_at: int) -> int:
    return ex("INSERT INTO agent_tokens(token_hash, prefix, server_id, name, created_at) VALUES(?,?,?,?,?)",
              (token_hash, prefix, server_id, name, int(created_at)))


def agent_tokens() -> list[dict]:
    return q("SELECT * FROM agent_tokens ORDER BY id DESC")


def agent_token_by_hash(token_hash: str) -> dict | None:
    return q1("SELECT * FROM agent_tokens WHERE token_hash=?", (token_hash,))


def agent_token_revoke(tid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("UPDATE agent_tokens SET revoked=1 WHERE id=?", (int(tid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def agent_report_upsert(server_id: str, ts: int, version: str, ip: str, data_json: str) -> None:
    ex("INSERT INTO agent_reports(server_id, ts, version, ip, data_json) VALUES(?,?,?,?,?) "
       "ON CONFLICT(server_id) DO UPDATE SET ts=excluded.ts, version=excluded.version, ip=excluded.ip, data_json=excluded.data_json",
       (server_id, int(ts), version, ip, data_json))


def agent_reports() -> list[dict]:
    return q("SELECT * FROM agent_reports")


# ---------------- 会话管理（v1.28.0） ----------------

def session_list() -> list[dict]:
    return q("SELECT s.token_hash, s.user_id, s.created_at, s.expires_at, s.ip, u.username, u.role "
             "FROM sessions s LEFT JOIN users u ON u.id=s.user_id WHERE s.expires_at>? ORDER BY s.created_at DESC",
             (int(time.time()),))


def session_revoke_by_id(sid: str) -> bool:
    # sid 为 token_hash 的 SHA-256 前 16 位，避免在 UI/日志暴露真实会话令牌
    import hashlib
    for r in q("SELECT token_hash FROM sessions"):
        if hashlib.sha256(str(r["token_hash"]).encode()).hexdigest()[:16] == sid:
            conn = connect()
            try:
                cur = conn.execute("DELETE FROM sessions WHERE token_hash=?", (r["token_hash"],))
                conn.commit()
                return (cur.rowcount or 0) > 0
            finally:
                conn.close()
    return False


def session_revoke_others(keep_hash: str) -> int:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM sessions WHERE token_hash<>?", (keep_hash or "",))
        conn.commit()
        return cur.rowcount or 0
    finally:
        conn.close()


# ---------------- v1.29.0：ACL / 部署变量 / Procedure / DDNS / 分组 / 书签 ----------------

def acl_enabled() -> bool:
    return (kv_get("acl_enabled") or "0") == "1"


def acl_set_enabled(enabled: bool) -> None:
    kv_set("acl_enabled", "1" if enabled else "0")


def acl_list() -> list[dict]:
    return q("SELECT * FROM server_acl ORDER BY username, id")


def acl_add(username: str, server_id: str = "", tag: str = "") -> int:
    return ex("INSERT OR IGNORE INTO server_acl(username, server_id, tag, created_at) VALUES(?,?,?,?)",
              (username[:64], server_id[:80], tag[:80], int(time.time())))


def acl_delete(rid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM server_acl WHERE id=?", (int(rid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def acl_for_user(username: str) -> list[dict]:
    return q("SELECT * FROM server_acl WHERE username=?", (username,))


def var_list(scope: str = "") -> list[dict]:
    if scope:
        return q("SELECT * FROM deploy_vars WHERE scope=? ORDER BY key", (scope,))
    return q("SELECT * FROM deploy_vars ORDER BY scope, key")


def var_get(scope: str, key: str) -> dict | None:
    return q1("SELECT * FROM deploy_vars WHERE scope=? AND key=?", (scope, key))


def var_upsert(scope: str, key: str, value: str, is_secret: bool, vault_id: int | None = None) -> int:
    ex("INSERT INTO deploy_vars(scope, key, value, is_secret, vault_id, updated_at) VALUES(?,?,?,?,?,?) "
       "ON CONFLICT(scope, key) DO UPDATE SET value=excluded.value, is_secret=excluded.is_secret, vault_id=excluded.vault_id, updated_at=excluded.updated_at",
       (scope[:64], key[:80], (value or "")[:4000], 1 if is_secret else 0, vault_id, int(time.time())))
    row = var_get(scope, key)
    return int(row["id"]) if row else 0


def var_delete(vid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM deploy_vars WHERE id=?", (int(vid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def procedures_list() -> list[dict]:
    return q("SELECT * FROM procedures ORDER BY id DESC")


def procedure_get(pid: int) -> dict | None:
    return q1("SELECT * FROM procedures WHERE id=?", (int(pid),))


def procedure_add(name: str, description: str, steps_json: str) -> int:
    now = int(time.time())
    return ex("INSERT INTO procedures(name, description, steps_json, created_at, updated_at) VALUES(?,?,?,?,?)",
              (name[:100], description[:300], steps_json, now, now))


def procedure_update(pid: int, name: str, description: str, steps_json: str, enabled: bool) -> bool:
    conn = connect()
    try:
        cur = conn.execute("UPDATE procedures SET name=?, description=?, steps_json=?, enabled=?, updated_at=? WHERE id=?",
                           (name[:100], description[:300], steps_json, 1 if enabled else 0, int(time.time()), int(pid)))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def procedure_delete(pid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM procedures WHERE id=?", (int(pid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def procedure_run_add(pid: int, ts: int, ok: bool, detail: str, username: str, duration_ms: int) -> int:
    return ex("INSERT INTO procedure_runs(procedure_id, ts, ok, detail, username, duration_ms) VALUES(?,?,?,?,?,?)",
              (int(pid), int(ts), 1 if ok else 0, (detail or "")[:8000], (username or "")[:64], int(duration_ms)))


def procedure_runs(pid: int = 0, limit: int = 50) -> list[dict]:
    if pid:
        return q("SELECT * FROM procedure_runs WHERE procedure_id=? ORDER BY id DESC LIMIT ?", (int(pid), int(limit)))
    return q("SELECT * FROM procedure_runs ORDER BY id DESC LIMIT ?", (int(limit),))


def ddns_list() -> list[dict]:
    return q("SELECT * FROM ddns_records ORDER BY id DESC")


def ddns_get(rid: int) -> dict | None:
    return q1("SELECT * FROM ddns_records WHERE id=?", (int(rid),))


def ddns_add(provider: str, zone: str, record: str, record_type: str, sub_domain: str, vault_id: int | None) -> int:
    now = int(time.time())
    return ex("INSERT INTO ddns_records(provider, zone, record, record_type, sub_domain, vault_id, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?)",
              (provider, zone, record, record_type, sub_domain, vault_id, now, now))


def ddns_delete(rid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM ddns_records WHERE id=?", (int(rid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def ddns_result(rid: int, ip: str, ok: bool, error: str = "") -> None:
    now = int(time.time())
    ex("UPDATE ddns_records SET last_ip=?, last_ok=?, last_ts=?, last_error=?, updated_at=? WHERE id=?",
       (ip[:64], 1 if ok else 0, now, (error or "")[:200], now, int(rid)))
    ex("INSERT INTO ddns_history(record_id, ts, ip, ok, detail) VALUES(?,?,?,?,?)",
       (int(rid), now, ip[:64], 1 if ok else 0, (error or "ok")[:300]))


def ddns_history(rid: int = 0, limit: int = 50) -> list[dict]:
    if rid:
        return q("SELECT * FROM ddns_history WHERE record_id=? ORDER BY id DESC LIMIT ?", (int(rid), int(limit)))
    return q("SELECT * FROM ddns_history ORDER BY id DESC LIMIT ?", (int(limit),))


def group_list() -> list[dict]:
    return q("SELECT * FROM server_groups ORDER BY name")


def group_upsert(name: str, server_ids: list[str]) -> int:
    import json as _j
    row = q1("SELECT id FROM server_groups WHERE name=?", (name,))
    if row:
        ex("UPDATE server_groups SET server_ids=? WHERE id=?", (_j.dumps(server_ids), row["id"]))
        return int(row["id"])
    return ex("INSERT INTO server_groups(name, server_ids, created_at) VALUES(?,?,?)", (name, _j.dumps(server_ids), int(time.time())))


def group_delete(gid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM server_groups WHERE id=?", (int(gid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def bookmark_list() -> list[dict]:
    return q("SELECT * FROM bookmarks ORDER BY sort, id")


def bookmark_add(title: str, url: str, group_name: str = "", icon: str = "", sort: int = 100, open_new: bool = True) -> int:
    return ex("INSERT INTO bookmarks(title, url, group_name, icon, sort, open_new, created_at) VALUES(?,?,?,?,?,?,?)",
              (title[:100], url[:400], group_name[:60], icon[:20], int(sort), 1 if open_new else 0, int(time.time())))


def bookmark_delete(bid: int) -> bool:
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM bookmarks WHERE id=?", (int(bid),))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()


def secret_acl_check(username: str, server_id: str) -> bool:
    return True


# ---------------- 恢复码（v1.30.0） ----------------

def recovery_codes_replace(user_id: int, hashes: list[str]) -> None:
    conn = connect()
    try:
        conn.execute("DELETE FROM recovery_codes WHERE user_id=?", (int(user_id),))
        now = int(time.time())
        conn.executemany("INSERT INTO recovery_codes(user_id, code_hash, created_at) VALUES(?,?,?)",
                         [(int(user_id), h, now) for h in hashes])
        conn.commit()
    finally:
        conn.close()


def recovery_codes_list(user_id: int) -> list[dict]:
    return q("SELECT id, user_id, code_hash, used_at, created_at FROM recovery_codes WHERE user_id=? ORDER BY id", (int(user_id),))


def recovery_code_consume(user_id: int, code_hash: str, ts: int | None = None) -> bool:
    conn = connect()
    try:
        cur = conn.execute("UPDATE recovery_codes SET used_at=? WHERE user_id=? AND code_hash=? AND used_at IS NULL",
                           (int(ts if ts is not None else time.time()), int(user_id), code_hash))
        conn.commit()
        return (cur.rowcount or 0) > 0
    finally:
        conn.close()
