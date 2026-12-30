"""轻量 5/6 段 cron 表达式解析与下次运行时间计算（纯 Python，不依赖第三方库）。"""
from __future__ import annotations

import time

FIELDS = [("minute", 0, 59), ("hour", 0, 23), ("day", 1, 31), ("month", 1, 12), ("weekday", 0, 7)]


class CronError(ValueError):
    pass


def _parse_field(expr: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in str(expr or "").split(","):
        part = part.strip()
        if not part:
            raise CronError("cron 字段为空")
        step = 1
        if "/" in part:
            base, st = part.split("/", 1)
            if not st.isdigit() or int(st) <= 0:
                raise CronError("cron 步长非法")
            step = int(st)
            part = base
        if part in ("*", "?"):
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            if not (a.isdigit() and b.isdigit()):
                raise CronError("cron 范围非法")
            start, end = int(a), int(b)
        else:
            if not part.isdigit():
                raise CronError("cron 数值非法")
            start = end = int(part)
        if start < lo or end > hi or start > end:
            raise CronError(f"cron 取值超出范围 {lo}-{hi}")
        out.update(range(start, end + 1, step))
    return out


def parse_cron(expr: str) -> dict:
    parts = str(expr or "").split()
    if len(parts) == 6:
        # 兼容含秒的 6 段：秒字段必须为固定数字或 *，调度按分钟粒度
        sec = parts[0]
        if sec not in ("0", "*"):
            raise CronError("仅支持秒为 0 或 * 的 6 段 cron（分钟级调度）")
        parts = parts[1:]
    if len(parts) != 5:
        raise CronError("cron 需要 5 段或 6 段（分 时 日 月 周）")
    sets = {}
    for (name, lo, hi), part in zip(FIELDS, parts):
        vals = _parse_field(part, lo, hi)
        if name == "weekday":
            vals = {0 if v == 7 else v for v in vals}
        sets[name] = vals
    return sets


def validate_cron(expr: str) -> str:
    parse_cron(expr)
    return " ".join(str(expr).split())


def _day_matches(tm: time.struct_time, days: set[int], weekdays: set[int], dom_star: bool, dow_star: bool) -> bool:
    # Python: Monday=0..Sunday=6；cron: Sunday=0..Saturday=6
    cron_dow = (tm.tm_wday + 1) % 7
    dom_ok = tm.tm_mday in days
    dow_ok = cron_dow in weekdays
    if dom_star and dow_star:
        return True
    if dom_star:
        return dow_ok
    if dow_star:
        return dom_ok
    # 经典 cron 语义：日/周同时指定时满足任一即可
    return dom_ok or dow_ok


def next_run(expr: str, after_ts: int | None = None) -> int:
    """返回严格大于 after_ts 的下一次运行时间戳（本地时区分钟粒度）。"""
    sets = parse_cron(expr)
    after = int(time.time() if after_ts is None else after_ts)
    parts = str(expr or "").split()
    if len(parts) == 6:
        parts = parts[1:]
    dom_star = parts[2].strip() in ("*", "?")
    dow_star = parts[4].strip() in ("*", "?")
    cur = (after // 60 + 1) * 60
    limit = after + 366 * 86400 + 3600
    while cur <= limit:
        tm = time.localtime(cur)
        if tm.tm_mon not in sets["month"]:
            # 跳到下个月 1 日 00:00
            y, m = tm.tm_year + (1 if tm.tm_mon == 12 else 0), (1 if tm.tm_mon == 12 else tm.tm_mon + 1)
            cur = int(time.mktime((y, m, 1, 0, 0, 0, 0, 0, -1)))
            continue
        if not _day_matches(tm, sets["day"], sets["weekday"], dom_star, dow_star):
            cur = int(time.mktime((tm.tm_year, tm.tm_mon, tm.tm_mday + 1, 0, 0, 0, 0, 0, -1)))
            continue
        if tm.tm_hour not in sets["hour"]:
            cur += 3600 - tm.tm_min * 60 - tm.tm_sec
            continue
        if tm.tm_min not in sets["minute"]:
            cur += 60 - tm.tm_sec
            continue
        return cur
    raise CronError("cron 在未来一年内没有匹配时间")


def is_due(expr: str, last_run_ts: int, now: int | None = None) -> bool:
    now = int(time.time() if now is None else now)
    try:
        return next_run(expr, last_run_ts) <= now
    except CronError:
        return False
