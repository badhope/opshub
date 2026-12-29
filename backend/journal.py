"""只读系统日志（journald）读取：参数白名单 + Python 侧关键词过滤，不把用户输入拼进 shell。"""
from __future__ import annotations

import shlex
import time

import sshutil

MAX_BYTES = 96 * 1024
SINCE_MAP = {"15m": "15 min ago", "1h": "1 hour ago", "6h": "6 hours ago", "24h": "24 hours ago", "7d": "7 days ago"}
MAX_FETCH_LINES = 800


class JournalError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def normalize_params(unit: str = "", lines: int = 150, since: str = "1h", grep: str = "") -> tuple[str, int, str, str]:
    unit = str(unit or "").strip()
    if unit and not sshutil.valid_unit(unit):
        raise JournalError(400, "systemd 单元名非法")
    try:
        lines_i = int(lines)
    except (TypeError, ValueError):
        raise JournalError(400, "lines 必须是整数")
    lines_i = max(20, min(500, lines_i))
    since_s = str(since or "1h").strip()
    if since_s not in SINCE_MAP:
        raise JournalError(400, "支持的时间范围：15m / 1h / 6h / 24h / 7d")
    grep_s = str(grep or "").strip()[:80]
    return unit, lines_i, since_s, grep_s


def build_journal_script(server: dict, unit: str, lines: int, since: str) -> str:
    fetch = min(MAX_FETCH_LINES, max(200, lines * 4))
    sudo_part = 'if sudo -n true 2>/dev/null; then SUDO="sudo -n"; else SUDO=""; fi\n' if server.get("sudo") else 'SUDO=""\n'
    parts = [f"{sudo_part}if ! command -v journalctl >/dev/null 2>&1; then echo OPSHUB_NO_JOURNALCTL >&2; exit 127; fi",
             f"$SUDO journalctl -q --no-pager -o short-iso -n {fetch} --since {shlex.quote(SINCE_MAP[since])}"]
    if unit:
        parts[-1] += f" --unit {shlex.quote(unit)}"
    return "\n".join(parts) + "\n"


def filter_lines(text: str, grep: str, lines: int) -> list[str]:
    rows = (text or "").splitlines()
    needle = (grep or "").strip().lower()
    if needle:
        rows = [r for r in rows if needle in r.lower()]
    return rows[-lines:]


def clip_bytes(text: str, limit: int = MAX_BYTES) -> tuple[str, bool]:
    raw = text.encode("utf-8", "ignore")
    if len(raw) <= limit:
        return text, False
    return raw[-limit:].decode("utf-8", "ignore"), True


async def read_journal(server: dict, unit: str = "", lines: int = 150, since: str = "1h", grep: str = "") -> dict:
    unit, lines_i, since_s, grep_s = normalize_params(unit, lines, since, grep)
    script = build_journal_script(server, unit, lines_i, since_s)
    res = await sshutil.run_script(server, script, timeout=15)
    if res.timed_out:
        raise JournalError(504, "读取系统日志超时")
    if res.rc == 127 or "OPSHUB_NO_JOURNALCTL" in (res.err or ""):
        raise JournalError(400, "目标机未找到 journalctl（或系统未使用 systemd-journald）")
    if res.rc != 0:
        err_lines = [x.strip() for x in (res.err or res.out or "").splitlines() if x.strip()]
        detail = (err_lines[-1] if err_lines else f"journalctl 退出码 {res.rc}")[:160]
        hint = "；可能需要读取系统日志的权限（sudo 或加入 systemd-journal 组）" if "permission" in detail.lower() else ""
        raise JournalError(502, f"读取系统日志失败：{detail}{hint}")
    selected = filter_lines(res.out or "", grep_s, lines_i)
    text, truncated = clip_bytes("\n".join(selected))
    return {"unit": unit, "since": since_s, "lines": lines_i, "grep": grep_s,
            "count": len(selected), "truncated": truncated, "text": text, "ts": int(time.time())}