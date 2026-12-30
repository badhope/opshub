"""服务可用率、心跳桶与公开状态页数据（只暴露公开必要字段）。"""
from __future__ import annotations

import re
import time
from urllib.parse import urlparse

import inventory

BUCKET_SEC = 1800      # 30 分钟一个心跳桶
HEARTBEAT_COUNT = 48   # 24 小时 = 48 桶


def _range_uptime(key: str, since: int) -> tuple[float | None, int]:
    import db
    row = db.q1(
        "SELECT COUNT(*) AS total, COALESCE(SUM(ok), 0) AS ok FROM service_checks WHERE service_key=? AND ts>=?",
        (key, since),
    )
    total = int(row["total"]) if row else 0
    ok = int(row["ok"]) if row else 0
    return (round(ok * 100.0 / total, 1) if total else None), total


def heartbeats(key: str, now: int | None = None) -> list[dict]:
    import db
    now = now or int(time.time())
    start_bucket = (now // BUCKET_SEC) * BUCKET_SEC - (HEARTBEAT_COUNT - 1) * BUCKET_SEC
    since = now - BUCKET_SEC * HEARTBEAT_COUNT
    rows = db.q(
        "SELECT (ts / ?) * ? AS b, COUNT(*) AS total, COALESCE(SUM(ok), 0) AS ok "
        "FROM service_checks WHERE service_key=? AND ts>=? GROUP BY b",
        (BUCKET_SEC, BUCKET_SEC, key, since),
    )
    found = {int(r["b"]): (int(r["total"]), int(r["ok"])) for r in rows}
    out: list[dict] = []
    for i in range(HEARTBEAT_COUNT):
        ts = start_bucket + i * BUCKET_SEC
        total, ok = found.get(ts, (0, 0))
        out.append({"ts": ts, "total": total, "ok": ok, "ok_rate": round(ok * 100.0 / total, 1) if total else None})
    return out


def service_stats(key: str, now: int | None = None) -> dict:
    now = now or int(time.time())
    up24, total24 = _range_uptime(key, now - 86400)
    up7d, total7d = _range_uptime(key, now - 7 * 86400)
    up90d, total90d = _range_uptime(key, now - 90 * 86400)
    return {"uptime_24h": up24, "checks_24h": total24, "uptime_7d": up7d, "checks_7d": total7d,
            "uptime_90d": up90d, "checks_90d": total90d, "heartbeats": heartbeats(key, now)}


def _safe_public_link(value: str | None) -> str:
    raw = str(value or "").strip()
    try:
        u = urlparse(raw)
        if u.scheme in ("http", "https") and u.netloc:
            return raw[:300]
    except Exception:
        pass
    return ""


def _safe_css(css: str) -> str:
    raw = str(css or "")
    raw = re.sub(r"</\s*style", "", raw, flags=re.I)
    raw = raw.replace("<", "")
    return raw[:4000]


def build_public_status(inv, coll, page_slug: str = "") -> dict | None:
    """构造公开状态页数据：默认只含 public:true 的服务；指定 page_slug 时按 status_pages 配置筛选。"""
    now = int(time.time())
    page = None
    if page_slug:
        fn = getattr(inv, "status_page", None)
        page = fn(page_slug) if callable(fn) else None
        if not page or not page.get("enabled", True):
            return None
    allowed_services = set(page.get("services") or ["*"]) if page else set()
    services: list[dict] = []
    public_pairs = []
    for srv, svc in inv.services():
        if not inventory.is_monitored(svc):
            continue
        key = inv.service_key(srv["id"], svc["id"])
        if page:
            if "*" not in allowed_services and svc["id"] not in allowed_services and key not in allowed_services:
                continue
        elif not svc.get("public"):
            continue
        public_pairs.append((srv, svc, key))
    public_pairs.sort(key=lambda x: (int(x[1].get("order") or 0), str(x[1].get("group") or ""), str(x[1].get("name") or x[1].get("id"))))
    for srv, svc, key in public_pairs:
        h = (coll.health or {}).get(key) or {}
        stats = service_stats(key, now)
        active_fn = getattr(inv, "active_maintenance", None)
        under = bool(active_fn(now, srv["id"], key, "service_down")) if callable(active_fn) else False
        services.append({
            "key": key,
            "name": svc.get("name") or svc["id"],
            "desc": svc.get("desc") or "",
            "group": svc.get("group") or "",
            "link": _safe_public_link(svc.get("link")),
            "under_maintenance": under,
            "ok": h.get("ok"),
            "status_code": h.get("status_code"),
            "latency_ms": h.get("latency_ms"),
            "ts": h.get("ts"),
            "uptime_24h": stats["uptime_24h"],
            "checks_24h": stats["checks_24h"],
            "uptime_7d": stats["uptime_7d"],
            "checks_7d": stats["checks_7d"],
            "uptime_90d": stats["uptime_90d"],
            "checks_90d": stats["checks_90d"],
            "heartbeats": stats["heartbeats"],
        })
    total = len(services)
    ok_count = sum(1 for x in services if x["ok"] is True)
    bad_count = sum(1 for x in services if x["ok"] is False)
    if total == 0:
        status = "empty"
    elif bad_count == 0 and ok_count == total:
        status = "ok"
    elif ok_count == 0 and bad_count == total:
        status = "down"
    else:
        status = "degraded"
    site = inv.data.get("site") or {}
    mts = []
    mfn = getattr(inv, "maintenance_status", None)
    for w in (mfn(now) if callable(mfn) else []):
        if w.get("active") and w.get("public", True):
            mts.append({"id": w["id"], "name": w.get("name") or w["id"], "description": w.get("description") or "",
                        "end": w.get("end") or w.get("daily_end") or ""})
    out = {
        "site": {"name": site.get("name") or "OpsHub"},
        "ts": now,
        "summary": {"total": total, "ok": ok_count, "bad": bad_count, "status": status,
                    "maintenance": sum(1 for x in services if x["under_maintenance"])},
        "maintenance": mts,
        "services": services,
    }
    if page:
        out["page"] = {"slug": page.get("slug"), "title": page.get("title") or page.get("slug"),
                       "description": page.get("description") or "", "logo": _safe_public_link(page.get("logo") or "") or (page.get("logo") if str(page.get("logo") or "").startswith("/") else ""),
                       "custom_css": _safe_css(page.get("custom_css") or ""),
                       "show_incidents": bool(page.get("show_incidents")),
                       "theme": page.get("theme") or "list", "regions": page.get("regions") or {}}
        if page.get("show_incidents"):
            import db
            out["incidents"] = db.incident_public_recent(15)
    return out