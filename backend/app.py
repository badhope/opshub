"""OpsHub —— 统一服务器管理中心（FastAPI 后端）。"""
from __future__ import annotations

import asyncio
import contextvars
import codecs
import csv
import hmac
import io
import json
import os
import re
import secrets
import time
import yaml
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import segno

import auth
import automation
import collector as collector_mod
import containers
import db
import diag
import edge
import files
import hostmgr
import inventory
import journal
import notify
import panel
import schemas
import sshutil
import status as status_mod
import vault
import widgets

_CUR_SES: contextvars.ContextVar = contextvars.ContextVar("cur_ses", default=None)
_TOKEN_HITS: dict[int, list[float]] = {}

VERSION = "1.31.0"
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
SECURE_COOKIES = os.environ.get("OPSHUB_INSECURE_COOKIE", "0") != "1"

inv: inventory.Inventory | None = None
coll: collector_mod.Collector | None = None


def get_inv() -> inventory.Inventory:
    assert inv is not None
    return inv


def get_coll() -> collector_mod.Collector:
    assert coll is not None
    return coll


def client_ip(request: Request | WebSocket) -> str:
    xr = request.headers.get("x-real-ip")
    if xr:
        return xr.strip()
    xf = request.headers.get("x-forwarded-for")
    if xf:
        return xf.split(",")[0].strip()
    return request.client.host if request.client else "-"


def _json_val(v, default):
    if v is None:
        return default
    if isinstance(v, (list, dict)):
        return v
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return default
    return default


def seed_admin() -> None:
    if db.q1("SELECT id FROM users LIMIT 1"):
        return
    username = os.environ.get("OPSHUB_ADMIN_USER", "admin")
    pw = os.environ.get("OPSHUB_ADMIN_PASSWORD")
    generated = False
    if not pw:
        pw = secrets.token_urlsafe(12)
        generated = True
        p = db.DATA_DIR / "initial-password.txt"
        p.write_text(f"username={username}\npassword={pw}\n", encoding="utf-8")
        os.chmod(p, 0o600)
    db.ex(
        "INSERT INTO users(username, password_hash, created_at) VALUES(?,?,?)",
        (username, auth.hash_password(pw), int(time.time())),
    )
    if generated:
        print(f"[opshub] 已创建管理员 {username}，初始密码写入 {db.DATA_DIR / 'initial-password.txt'}", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    seed_admin()
    global inv, coll
    inv = inventory.Inventory()
    coll = collector_mod.Collector(inv)
    await coll.start()
    try:
        yield
    finally:
        await coll.stop()


app = FastAPI(title="OpsHub", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def _error_response(status: int, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errs = exc.errors()
    if errs:
        first = errs[0]
        loc = ".".join(str(x) for x in first.get("loc", ()) if x != "body")
        msg = str(first.get("msg") or "请求参数不合法").removeprefix("Value error, ")
        detail = f"{loc}: {msg}" if loc else msg
    else:
        detail = "请求参数不合法"
    return _error_response(400, detail)


@app.exception_handler(files.FileError)
async def file_error_handler(request: Request, exc: files.FileError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.exception_handler(containers.ContainerError)
async def container_error_handler(request: Request, exc: containers.ContainerError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.exception_handler(hostmgr.HostError)
async def host_error_handler(request: Request, exc: hostmgr.HostError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.exception_handler(panel.PanelError)
async def panel_error_handler(request: Request, exc: panel.PanelError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.exception_handler(diag.DiagError)
async def diag_error_handler(request: Request, exc: diag.DiagError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.exception_handler(journal.JournalError)
async def journal_error_handler(request: Request, exc: journal.JournalError) -> JSONResponse:
    return _error_response(exc.status, exc.detail)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; worker-src 'self'; connect-src 'self' ws: wss:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/") or request.url.path == "/":
        response.headers["Cache-Control"] = "no-store"
    return response


# ---------------- 鉴权辅助 ----------------

async def require_session(request: Request) -> dict:
    token = request.cookies.get(auth.SESSION_COOKIE)
    ses = auth.get_session(token)
    if ses:
        _CUR_SES.set(ses)
        return ses
    raw = ""
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw = auth_header[7:].strip()
    ses = auth.get_token_session(raw, client_ip(request))
    if not ses:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    # API Token 速率限制：每令牌 120 次/分钟（滑动窗口）
    now_s = time.time()
    hits = _TOKEN_HITS.get(ses["token_id"])
    if hits is None:
        hits = _TOKEN_HITS[ses["token_id"]] = []
    while hits and now_s - hits[0] > 60:
        hits.pop(0)
    if len(hits) >= 120:
        raise HTTPException(status_code=429, detail="API Token 请求过于频繁（120 次/分钟）")
    hits.append(now_s)
    _CUR_SES.set(ses)
    return ses


def require_csrf(request: Request, ses: dict = Depends(require_session)) -> dict:
    if ses.get("via_token"):
        return ses
    tok = request.headers.get("x-csrf-token", "")
    if not tok or not hmac.compare_digest(tok, ses["csrf_token"]):
        raise HTTPException(status_code=403, detail="请求校验失败，请刷新页面后重试")
    return ses


def _need_role(ses: dict, roles: tuple[str, ...], action: str = "执行此操作") -> dict:
    role = ses.get("role") or "admin"
    if role not in roles:
        raise HTTPException(status_code=403, detail=f"当前账号（{auth.ROLE_LABELS.get(role, role)}）无权{action}")
    if ses.get("via_token"):
        scopes = ses.get("scopes") or ["read"]
        need = "admin" if roles == ("admin",) else ("operate" if "operator" in roles else "read")
        if need not in scopes:
            raise HTTPException(status_code=403, detail=f"API Token 缺少 scope：{need}")
    return ses


def require_operator(ses: dict = Depends(require_session)) -> dict:
    return _need_role(ses, ("admin", "operator"), "执行运维操作")


def require_csrf_operator(request: Request, ses: dict = Depends(require_csrf)) -> dict:
    return _need_role(ses, ("admin", "operator"), "执行运维操作")


def require_admin(ses: dict = Depends(require_session)) -> dict:
    return _need_role(ses, ("admin",), "访问管理员功能")


def require_csrf_admin(request: Request, ses: dict = Depends(require_csrf)) -> dict:
    return _need_role(ses, ("admin",), "访问管理员功能")


def require_server(sid: str) -> dict:
    s = get_inv().server(sid)
    if not s:
        raise HTTPException(status_code=404, detail="服务器不存在")
    allowed = automation.allowed_server_ids(_CUR_SES.get(), get_inv())
    if allowed is not None and sid not in allowed:
        raise HTTPException(status_code=403, detail="当前账号无权访问该服务器（资源 ACL）")
    return s


# ---------------- 数据组装 ----------------

def server_summary(s: dict) -> dict:
    c = get_coll()
    sid = s["id"]
    m = c.latest.get(sid) or {}
    svcs = [svc for svc in s.get("services", []) if inventory.is_monitored(svc)]
    ok_count = sum(1 for svc in svcs if (c.health.get(f"{sid}/{svc['id']}") or {}).get("ok"))
    online = c.online.get(sid)
    fact = c.facts.get(sid) or {}
    return {
        "id": sid,
        "name": s["name"],
        "host": s["host"],
        "port": s.get("port", 22),
        "user": s.get("user", "root"),
        "provider": s.get("provider", ""),
        "region": s.get("region", ""),
        "spec": s.get("spec", ""),
        "short": s.get("short", ""),
        "os_hint": s.get("os_hint", ""),
        "tags": s.get("tags", []),
        "desc": s.get("desc", ""),
        "online": bool(online) if online is not None else False,
        "error": c.last_error.get(sid, "") if online is False else "",
        "cpu": m.get("cpu"),
        "mem_pct": m.get("mem_pct"),
        "disk_pct": m.get("disk_pct"),
        "load1": m.get("load1"),
        "load5": m.get("load5"),
        "load15": m.get("load15"),
        "uptime_s": m.get("uptime_s"),
        "latency_ms": m.get("latency_ms"),
        "mem_total_kb": m.get("mem_total_kb"),
        "mem_used_kb": m.get("mem_used_kb"),
        "disk_total_kb": m.get("disk_total_kb"),
        "disk_used_kb": m.get("disk_used_kb"),
        "hostname": m.get("hostname") or s.get("hostname", ""),
        "os": m.get("os") or s.get("os_hint", ""),
        "kernel": m.get("kernel", ""),
        "cores": m.get("cores"),
        "ts": m.get("ts"),
        "services_total": len(svcs),
        "services_ok": ok_count,
        "quick_commands": s.get("quick_commands", []),
        "swap_pct": m.get("swap_pct"),
        "net_rx_bps": m.get("net_rx_bps"),
        "net_tx_bps": m.get("net_tx_bps"),
        "pending_updates": fact.get("pending_updates") if fact else None,
        "reboot_required": bool(fact.get("reboot_required")) if fact else False,
        "pkg_manager": fact.get("pkg_manager", "") if fact else "",
        "facts_ts": fact.get("ts") if fact else None,
        "cpu_per_core": _json_val(m.get("cpu_per_core"), []),
        "disk_read_bps": m.get("disk_read_bps"), "disk_write_bps": m.get("disk_write_bps"),
        "net_ifaces": _json_val(m.get("net_ifaces"), []),
        "temp_max": m.get("temp_max"), "battery_pct": m.get("battery_pct"),
        "smart_ok": m.get("smart_ok"), "smart_detail": _json_val(m.get("smart_detail"), []),
        "zfs_ok": m.get("zfs_ok"), "zfs_detail": _json_val(m.get("zfs_detail"), []),
    }


def service_item(s: dict, svc: dict) -> dict:
    c = get_coll()
    key = f"{s['id']}/{svc['id']}"
    h = c.health.get(key) or {}
    return {
        "key": key,
        "id": svc["id"],
        "server_id": s["id"],
        "server_name": s["name"],
        "name": svc.get("name", svc["id"]),
        "desc": svc.get("desc", ""),
        "group": svc.get("group", ""),
        "icon": svc.get("icon", ""),
        "order": svc.get("order", 0),
        "tags": svc.get("tags", []),
        "public": bool(svc.get("public")),
        "unit": svc.get("unit"),
        "unit_scope": svc.get("unit_scope", "system"),
        "type": svc.get("type") or "http",
        "target": (f"{svc.get('target_host')}:{svc.get('port') or 443}" if svc.get("type") == "tls"
                   else f"{svc.get('target_host')}:{svc.get('port')}" if svc.get("type") == "tcp"
                   else f"{svc.get('target_host')} ({svc.get('record') or 'A'})" if svc.get("type") == "dns"
                   else (f"{svc.get('target_host')}:{svc.get('port') or 3306}" if svc.get("type") == "mysql"
                         else f"{svc.get('target_host')}:{svc.get('port') or 5432}" if svc.get("type") == "postgresql"
                         else f"{svc.get('target_host')}:{svc.get('port') or 6379}" if svc.get("type") == "redis"
                         else f"{svc.get('target_host')}:{svc.get('port') or 1883}" if svc.get("type") == "mqtt"
                         else f"{svc.get('target_host')}:{svc.get('port') or 25}" if svc.get("type") == "smtp"
                         else f"{svc.get('target_host')}:{svc.get('port') or 21}" if svc.get("type") == "ftp"
                         else f"{svc.get('target_host')}:{svc.get('port') or 22}" if svc.get("type") == "sftp"
                         else f"{svc.get('container') or '栈 ' + svc.get('stack', '')}" if svc.get("type") == "docker"
                         else str(svc.get("target_host") or "") if svc.get("type") == "ping"
                         else "Push 心跳" if svc.get("type") == "push" else (svc.get("health_url") or ""))),
        "interval_seconds": svc.get("interval_seconds", 40),
        "timeout_seconds": svc.get("timeout_seconds", 8),
        "probe_from": svc.get("probe_from") or "",
        "has_credentials": bool(svc.get("username") or svc.get("password") or svc.get("password_vault_id")),
        "conditions": {"count": len((svc.get("conditions") or {}).get("rules") or []),
                       "mode": (svc.get("conditions") or {}).get("mode") or "all"},
        "health_url": svc.get("health_url"),
        "push_path": (f"/api/push/{svc.get('push_token')}" if (svc.get("type") == "push" and svc.get("push_token")) else None),
        "link": svc.get("link") or svc.get("health_url"),
        "ok": h.get("ok"),
        "status_code": h.get("status_code"),
        "latency_ms": h.get("latency_ms"),
        "detail": h.get("detail"),
        "ts": h.get("ts"),
    }


def server_detail(s: dict) -> dict:
    sid = s["id"]
    base = server_summary(s)
    spark = db.q(
        "SELECT ts, cpu, mem_pct, disk_pct FROM metrics WHERE server_id=? ORDER BY ts DESC LIMIT 20",
        (sid,),
    )
    states = {
        (r["unit"], r["scope"]): r for r in db.q("SELECT unit, scope, state, ts FROM unit_states WHERE server_id=?", (sid,))
    }
    units = []
    for u in get_inv().all_units(s):
        st = states.get((u["name"], u["scope"]), {})
        units.append({
            "name": u["name"], "scope": u["scope"], "control": u.get("control", True),
            "label": u.get("label", ""), "service_id": u.get("service_id"),
            "state": st.get("state") or "unknown", "ts": st.get("ts"),
        })
    services = [service_item(s, svc) for svc in s.get("services", [])]
    events = db.q(
        "SELECT id, ts, level, kind, message FROM events WHERE server_id=? ORDER BY id DESC LIMIT 10", (sid,)
    )
    base["units"] = units
    base["services"] = services
    base["events"] = events
    base["spark"] = list(reversed(spark))
    base["ssh"] = {"host": s["host"], "port": s.get("port", 22), "user": s.get("user", "root")}
    return base


# ---------------- 基础路由 ----------------

@app.get("/api/health")
async def api_health():
    return {"ok": True, "name": "opshub", "version": VERSION, "ts": int(time.time())}


@app.head("/api/health")
async def api_health_head():
    return Response(status_code=200, media_type="application/json", headers={"Cache-Control": "no-store"})


@app.post("/api/login")
async def api_login(body: schemas.LoginIn, request: Request):
    ip = client_ip(request)
    wait = auth.login_rate_limited(ip)
    if wait > 0:
        raise HTTPException(status_code=429, detail=f"尝试次数过多，请 {wait} 秒后再试")
    username = body.username.strip()
    password = body.password
    code = body.code.strip()
    remember = body.remember is True
    user = db.q1("SELECT * FROM users WHERE username=?", (username,))
    if not user or not auth.verify_password(password, user["password_hash"]):
        auth.record_login_failure(ip)
        raise HTTPException(status_code=401, detail="账号或密码不正确")
    if not user.get("active", 1):
        auth.record_login_failure(ip)
        raise HTTPException(status_code=403, detail="账号已停用，请联系管理员")
    if user["totp_enabled"]:
        if not code:
            raise HTTPException(status_code=401, detail="请输入二次验证码", headers={"X-Require-Totp": "1"})
        if not auth.verify_totp(user["totp_secret"] or "", code):
            if not auth.verify_recovery_code(user["id"], code):
                auth.record_login_failure(ip)
                raise HTTPException(status_code=401, detail="二次验证码不正确")
    auth.clear_login_failures(ip)
    if auth.needs_rehash(user["password_hash"]):
        db.ex("UPDATE users SET password_hash=? WHERE id=?", (auth.hash_password(password), user["id"]))
    token, csrf, ttl = auth.create_session(user["id"], ip, remember=remember)
    db.add_audit(user["username"], "登录控制台", "控制台", f"IP {ip}", ip)
    role = user.get("role") or "admin"
    resp = JSONResponse({
        "ok": True, "username": user["username"], "role": role, "role_label": auth.ROLE_LABELS.get(role, role),
        "csrf_token": csrf, "totp_enabled": bool(user["totp_enabled"]), "version": VERSION, "site": site_info(),
    })
    resp.set_cookie(auth.SESSION_COOKIE, token, max_age=ttl, httponly=True, secure=SECURE_COOKIES,
                    samesite="lax", path="/")
    return resp


@app.post("/api/logout")
async def api_logout(request: Request, ses: dict = Depends(require_csrf)):
    auth.destroy_session(request.cookies.get(auth.SESSION_COOKIE))
    db.add_audit(ses["username"], "退出登录", "控制台", "", client_ip(request))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(auth.SESSION_COOKIE, path="/")
    return resp


def site_info() -> dict:
    site = get_inv().data.get("site") or {}
    return {
        "name": site.get("name", "OpsHub"),
        "public_url": site.get("public_url", ""),
        "repo_url": site.get("repo_url", ""),
    }


@app.get("/api/site")
async def api_site():
    return {"name": site_info()["name"], "version": VERSION}


@app.get("/api/public/status")
async def api_public_status(page: str = ""):
    data = status_mod.build_public_status(get_inv(), get_coll(), page_slug=page)
    if data is None:
        raise HTTPException(status_code=404, detail="状态页不存在")
    return data


@app.api_route("/api/push/{token}", methods=["GET", "POST"])
async def api_push_heartbeat(token: str):
    """被动心跳监控（Uptime Kuma Push 风格）：外部定时任务请求此地址即视为服务存活。"""
    if not re.match(r"^[A-Za-z0-9_-]{8,64}$", token or ""):
        raise HTTPException(status_code=404, detail="未知的推送令牌")
    for s, svc in get_inv().services():
        expected = str(svc.get("push_token") or "")
        if svc.get("type") == "push" and expected and hmac.compare_digest(expected, token):
            get_coll().record_push(s, svc)
            return Response("OK", media_type="text/plain", headers={"Cache-Control": "no-store"})
    raise HTTPException(status_code=404, detail="未知的推送令牌")


def _probe_payload(inv_obj: inventory.Inventory, now: int) -> dict:
    rules_out = []
    for rule in inv_obj.probe_rules(include_disabled=True):
        rows = db.probe_results(rule["id"], since_ts=now - 86400, limit=5000) if rule.get("id") else []
        groups: dict[tuple[str, str], list[dict]] = {}
        for r in rows:
            groups.setdefault((r["source_id"], r["target_id"]), []).append(r)
        cells = []
        for src_id in rule.get("sources") or []:
            for target in rule.get("targets") or []:
                seq = groups.get((src_id, target["id"]), [])  # newest first
                last = seq[0] if seq else None
                recent = seq[:50]
                ok_n = sum(1 for x in recent if x.get("ok"))
                total = len(recent)
                lats = [float(x["latency_ms"]) for x in recent if x.get("ok") and x.get("latency_ms") is not None]
                avg_ms = round(sum(lats) / len(lats), 1) if lats else None
                jitter = None
                if len(lats) >= 2:
                    diffs = [abs(lats[i] - lats[i - 1]) for i in range(1, len(lats))]
                    jitter = round(sum(diffs) / len(diffs), 1)
                history = [{"ts": x["ts"], "latency_ms": x["latency_ms"], "ok": bool(x["ok"])} for x in reversed(recent)][-60:]
                cells.append({
                    "source_id": src_id, "target_id": target["id"],
                    "ok": bool(last["ok"]) if last else None,
                    "latency_ms": last["latency_ms"] if last else None,
                    "loss_pct": round((1 - ok_n / total) * 100, 1) if total else None,
                    "avg_ms": avg_ms, "jitter_ms": jitter,
                    "uptime_24h": round(ok_n / total * 100, 2) if total else None,
                    "last_ts": last["ts"] if last else None, "detail": last["detail"] if last else "尚未拨测",
                    "samples": total, "history": history,
                })
        sources = []
        for sid in rule.get("sources") or []:
            srv = inv_obj.server(sid)
            sources.append({"id": sid, "name": srv["name"] if srv else sid})
        rules_out.append({"id": rule["id"], "name": rule.get("name") or rule["id"], "enabled": rule.get("enabled", True),
                          "interval_seconds": rule.get("interval_seconds", 60), "sources": sources,
                          "targets": rule.get("targets") or [], "cells": cells})
    return {"now": now, "rules": rules_out}


@app.get("/api/probes")
async def api_probes(ses: dict = Depends(require_session)):
    return _probe_payload(get_inv(), int(time.time()))


@app.post("/api/probes/{pid}/run")
async def api_probe_run(pid: str, request: Request, ses: dict = Depends(require_csrf_operator)):
    rule = get_inv().probe(pid)
    if not rule:
        raise HTTPException(status_code=404, detail="拨测规则不存在")
    results = await get_coll().check_probes(force=True, rule_id=pid)
    db.add_audit(ses["username"], "立即执行网络拨测", rule.get("name") or pid,
                 f"{len(results)} 项结果", client_ip(request))
    return {"ok": True, "probe_id": pid, "results": results, "payload": _probe_payload(get_inv(), int(time.time()))}


@app.get("/api/me")
async def api_me(ses: dict = Depends(require_session)):
    role = ses.get("role") or "admin"
    return {
        "username": ses["username"], "user_id": ses.get("user_id"), "role": role,
        "role_label": auth.ROLE_LABELS.get(role, role), "csrf_token": ses["csrf_token"],
        "via_token": bool(ses.get("via_token")), "totp_enabled": bool(ses["totp_enabled"]),
        "permissions": {"admin": role == "admin", "operate": role in ("admin", "operator")},
        "scopes": ses.get("scopes") or ["read", "operate"] if role == "operator" else (ses.get("scopes") or ["read", "operate", "admin"] if role == "admin" else ["read"]),
        "version": VERSION, "site": site_info(),
    }


@app.get("/api/me/recovery-codes")
async def api_recovery_status(ses: dict = Depends(require_session)):
    return auth.recovery_code_status(ses["user_id"])


@app.post("/api/me/recovery-codes")
async def api_recovery_generate(request: Request, ses: dict = Depends(require_csrf)):
    codes = auth.generate_recovery_codes(ses["user_id"], 10)
    db.add_audit(ses["username"], "生成恢复码", "10 个一次性恢复码", "", client_ip(request))
    return {"ok": True, "codes": codes}


@app.get("/api/users")
async def api_users(ses: dict = Depends(require_admin)):
    return {"users": auth.list_users(), "roles": [{"id": r, "label": auth.ROLE_LABELS[r]} for r in auth.ROLES]}


@app.post("/api/users")
async def api_user_create(body: schemas.UserCreateIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    try:
        user = auth.create_user(body.username, body.password, body.role)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], "新增账号", f"{user['username']} / {user['role_label']}", "", client_ip(request))
    return {"ok": True, "user": user}


@app.put("/api/users/{uid}")
async def api_user_update(uid: int, body: schemas.UserUpdateIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    try:
        user = auth.update_user(uid, role=body.role, active=body.active, password=body.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    parts = []
    if body.role is not None:
        parts.append(f"角色={user['role_label']}")
    if body.active is not None:
        parts.append("启用" if user["active"] else "停用")
    if body.password:
        parts.append("重置密码")
    db.add_audit(ses["username"], "修改账号", f"{user['username']} / {' '.join(parts) or '无变化'}", "", client_ip(request))
    return {"ok": True, "user": user}


@app.delete("/api/users/{uid}")
async def api_user_delete(uid: int, request: Request, ses: dict = Depends(require_csrf_admin)):
    target = db.q1("SELECT username FROM users WHERE id=?", (uid,))
    try:
        auth.delete_user(uid, actor_id=ses.get("user_id"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], "删除账号", (target or {}).get("username", str(uid)), "", client_ip(request))
    return {"ok": True}


@app.get("/api/tokens")
async def api_tokens(ses: dict = Depends(require_session)):
    role = ses.get("role") or "viewer"
    if role == "admin":
        tokens = auth.list_api_tokens(None)
        scope = "all"
    else:
        tokens = auth.list_api_tokens(ses.get("user_id"))
        scope = "own"
    return {"tokens": tokens, "scope": scope, "can_create": not ses.get("via_token")}


@app.post("/api/tokens")
async def api_token_create(body: schemas.TokenCreateIn, request: Request, ses: dict = Depends(require_csrf)):
    if ses.get("via_token"):
        raise HTTPException(status_code=403, detail="API Token 不能用于创建新令牌，请使用登录会话")
    try:
        raw, meta = auth.create_api_token(ses["user_id"], body.name, body.expires_days, body.scopes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], "创建 API Token", f"{meta['name']} / {meta['prefix']}", "", client_ip(request))
    return {"ok": True, "token": raw, "token_info": meta}


@app.delete("/api/tokens/{tid}")
async def api_token_revoke(tid: int, request: Request, ses: dict = Depends(require_csrf)):
    role = ses.get("role") or "viewer"
    if role == "admin":
        ok = auth.revoke_api_token(tid, None)
    else:
        ok = auth.revoke_api_token(tid, ses.get("user_id"))
    if not ok:
        raise HTTPException(status_code=404, detail="令牌不存在或无权吊销")
    db.add_audit(ses["username"], "吊销 API Token", f"#{tid}", "", client_ip(request))
    return {"ok": True}


def _json_loads_list(raw) -> list:
    try:
        v = json.loads(raw or "[]")
        return v if isinstance(v, list) else []
    except Exception:
        return []


@app.get("/api/overview")
async def api_overview(ses: dict = Depends(require_session)):
    c = get_coll()
    allowed = automation.allowed_server_ids(ses, get_inv())
    srv_objs = [s for s in get_inv().servers() if allowed is None or s["id"] in allowed]
    servers = [server_summary(s) for s in srv_objs]
    services = [service_item(s, svc) for s, svc in get_inv().services() if inventory.is_monitored(svc) and (allowed is None or s["id"] in allowed)]
    now = int(time.time())
    ev_row = db.q1("SELECT COUNT(*) AS c FROM events WHERE ts>=?", (now - 86400,))
    events_24h = int(ev_row["c"]) if ev_row else 0
    alerts_active = sum(1 for st in c.alert_states.values() if st.get("active"))
    inc = db.incident_summary()
    maint_active = len(get_inv().active_maintenance(now))
    certs = sorted([v for v in c.certs.values()], key=lambda x: (x.get("days_left") is None, x.get("days_left") or 9999))
    recent_events = db.q("SELECT id, ts, level, kind, server_id, service_key, message FROM events ORDER BY id DESC LIMIT 8")
    return {
        "ts": now,
        "summary": {
            "servers_total": len(servers),
            "servers_online": sum(1 for s in servers if s["online"]),
            "services_total": len(services),
            "services_ok": sum(1 for x in services if x["ok"]),
            "events_24h": events_24h,
            "alerts_active": alerts_active,
            "incidents_active": inc["active"],
            "incidents_24h": inc["last_24h"],
            "maintenance_active": maint_active,
            "cert_min_days": min([x["days_left"] for x in certs if x.get("days_left") is not None], default=None),
        },
        "servers": servers,
        "services": services,
        "certs": certs,
        "events": recent_events,
        "maintenance": get_inv().active_maintenance(now),
        "groups": [dict(g, server_ids=_json_loads_list(g.get("server_ids"))) for g in db.group_list()],
    }


@app.get("/api/servers")
async def api_servers(ses: dict = Depends(require_session)):
    allowed = automation.allowed_server_ids(ses, get_inv())
    return {"servers": [server_summary(s) for s in get_inv().servers() if allowed is None or s["id"] in allowed]}


@app.get("/api/servers/{sid}")
async def api_server_detail(sid: str, ses: dict = Depends(require_session)):
    return server_detail(require_server(sid))


@app.get("/api/servers/{sid}/metrics")
async def api_server_metrics(sid: str, hours: float = 1, ses: dict = Depends(require_session)):
    require_server(sid)
    hours = max(0.25, min(float(hours), 8760.0))
    c = get_coll()
    res = db.metrics_points(sid, hours)
    return {"hours": hours, "bucket": res["bucket"], "source": res["source"], "points": res["points"],
            "latest": c.latest.get(sid)}


@app.post("/api/servers/{sid}/refresh")
async def api_server_refresh(sid: str, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    await get_coll().refresh_server(sid)
    db.add_audit(ses["username"], "刷新数据", s["name"], "", client_ip(request), sid)
    return server_detail(s)


# ---------------- 只读文件浏览 / 预览 / 下载 ----------------

@app.get("/api/servers/{sid}/files")
async def api_files_list(sid: str, path: str = "/", ses: dict = Depends(require_session)):
    return await files.list_dir(require_server(sid), path)


@app.get("/api/servers/{sid}/files/preview")
async def api_file_preview(sid: str, path: str = "", ses: dict = Depends(require_session)):
    s = require_server(sid)
    if not path:
        raise HTTPException(status_code=400, detail="缺少 path 参数")
    return await files.preview_file(s, path)


@app.get("/api/servers/{sid}/files/download")
async def api_file_download(sid: str, request: Request, path: str = "", ses: dict = Depends(require_operator)):
    s = require_server(sid)
    if not path:
        raise HTTPException(status_code=400, detail="缺少 path 参数")
    name, data = await files.download_file(s, path)
    db.add_audit(ses["username"], "下载文件", f"{s['name']} / {name}", path[:300], client_ip(request), sid)
    return Response(content=data, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store",
    })


# ---------------- Docker 容器 ----------------

@app.get("/api/servers/{sid}/containers")
async def api_containers(sid: str, ses: dict = Depends(require_session)):
    return await containers.list_containers(require_server(sid))


@app.post("/api/servers/{sid}/containers/{cid}/action")
async def api_container_action(sid: str, cid: str, body: schemas.ContainerActionIn, request: Request,
                               ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    action = body.action
    res = await containers.container_action(s, cid, action)
    label = {"start": "启动容器", "stop": "停止容器", "restart": "重启容器"}[action]
    db.add_audit(ses["username"], label, f"{s['name']} / {cid}", (res.get("output") or action)[:400],
                 client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/containers/{cid}/logs")
async def api_container_logs(sid: str, cid: str, request: Request, tail: int = 200,
                             ses: dict = Depends(require_session)):
    s = require_server(sid)
    res = await containers.container_logs(s, cid, tail=tail)
    db.add_audit(ses["username"], "查看容器日志", f"{s['name']} / {cid}", f"tail={res['tail']}",
                 client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/containers/{cid}/inspect")
async def api_container_inspect(sid: str, cid: str, request: Request, ses: dict = Depends(require_session)):
    s = require_server(sid)
    res = await containers.container_inspect(s, cid)
    db.add_audit(ses["username"], "查看容器详情", f"{s['name']} / {cid}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/containers/{cid}/exec")
async def api_container_exec(sid: str, cid: str, body: schemas.ContainerExecIn, request: Request,
                             ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.container_exec(s, cid, body.cmd)
    db.add_audit(ses["username"], "容器执行命令", f"{s['name']} / {cid}", body.cmd[:300],
                 client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/stacks")
async def api_stacks(sid: str, ses: dict = Depends(require_session)):
    s = require_server(sid)
    data = await containers.list_containers(s)
    return {"available": data.get("available", False), "reason": data.get("reason", ""),
            "stacks": data.get("stacks", [])}


# ---------------- v1.29.0 容器编排：镜像 / 卷 / 网络 / 生命周期 / Compose ----------------

def _compose_root(requested: str = "") -> str:
    roots = get_inv().compose_roots()
    if requested:
        if requested.rstrip("/") not in roots:
            raise HTTPException(status_code=403, detail="目录不在 compose_roots 受管范围内")
        return requested.rstrip("/")
    return roots[0]


def _resolve_vault_secret(vid: int) -> str:
    item = vault.reveal(int(vid))
    if not item:
        raise HTTPException(status_code=404, detail="凭据不存在")
    return str(item.get("password") or item.get("username") or item.get("note") or "")


@app.get("/api/servers/{sid}/images")
async def api_images(sid: str, ses: dict = Depends(require_session)):
    return await containers.list_images(require_server(sid))


@app.get("/api/servers/{sid}/images/inspect")
async def api_image_inspect(sid: str, ref: str, ses: dict = Depends(require_session)):
    return await containers.image_inspect(require_server(sid), ref)


@app.post("/api/servers/{sid}/images/pull")
async def api_image_pull(sid: str, body: schemas.ImagePullIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.image_pull(s, body.ref)
    db.add_audit(ses["username"], "拉取镜像", f"{s['name']} / {body.ref}", (res.get("output") or "")[-300:], client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/images/tag")
async def api_image_tag(sid: str, body: schemas.ImageTagIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.image_tag(s, body.ref, body.target)
    db.add_audit(ses["username"], "镜像标记", f"{s['name']} / {body.ref}", f"→ {body.target}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/images/remove")
async def api_image_remove(sid: str, body: schemas.ImageRemoveIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.image_remove(s, body.ref, body.force)
    db.add_audit(ses["username"], "删除镜像", f"{s['name']} / {body.ref}", "force" if body.force else "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/images/prune")
async def api_image_prune(sid: str, body: schemas.ImagePruneIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.image_prune(s, body.all, body.confirm)
    db.add_audit(ses["username"], "清理镜像", f"{s['name']} / {'all' if body.all else 'dangling'}", (res.get("output") or "")[:300], client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/images/updates")
async def api_image_updates(sid: str, ses: dict = Depends(require_session)):
    return await containers.image_updates(require_server(sid))


@app.get("/api/servers/{sid}/volumes")
async def api_volumes(sid: str, ses: dict = Depends(require_session)):
    return await containers.list_volumes(require_server(sid))


@app.get("/api/servers/{sid}/volumes/inspect")
async def api_volume_inspect(sid: str, name: str, ses: dict = Depends(require_session)):
    return await containers.volume_inspect(require_server(sid), name)


@app.post("/api/servers/{sid}/volumes/create")
async def api_volume_create(sid: str, body: schemas.VolumeCreateIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.volume_create(s, body.name, body.driver)
    db.add_audit(ses["username"], "创建数据卷", f"{s['name']} / {body.name}", body.driver, client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/volumes/remove")
async def api_volume_remove(sid: str, body: schemas.VolumeRemoveIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.volume_remove(s, body.name, body.confirm)
    db.add_audit(ses["username"], "删除数据卷", f"{s['name']} / {body.name}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/volumes/prune")
async def api_volume_prune(sid: str, body: schemas.ConfirmIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.volume_prune(s, body.confirm)
    db.add_audit(ses["username"], "清理数据卷", s["name"], (res.get("output") or "")[:300], client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/networks")
async def api_networks(sid: str, ses: dict = Depends(require_session)):
    return await containers.list_networks(require_server(sid))


@app.get("/api/servers/{sid}/networks/inspect")
async def api_network_inspect(sid: str, name: str, ses: dict = Depends(require_session)):
    return await containers.network_inspect(require_server(sid), name)


@app.post("/api/servers/{sid}/networks/create")
async def api_network_create(sid: str, body: schemas.NetworkCreateIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.network_create(s, body.name, body.driver)
    db.add_audit(ses["username"], "创建 Docker 网络", f"{s['name']} / {body.name}", body.driver, client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/networks/remove")
async def api_network_remove(sid: str, body: schemas.NetworkRemoveIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.network_remove(s, body.name, body.confirm)
    db.add_audit(ses["username"], "删除 Docker 网络", f"{s['name']} / {body.name}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/containers/create")
async def api_container_create(sid: str, body: schemas.ContainerCreateIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    env_map = dict(body.env)
    for k, vid in body.vault_env.items():
        env_map[k] = _resolve_vault_secret(vid)
    spec = {"image": body.image, "name": body.name, "ports": body.ports, "env": env_map,
            "volumes": body.volumes, "network": body.network, "restart": body.restart,
            "cpus": body.cpus, "memory_mb": body.memory_mb, "labels": body.labels, "health_cmd": body.health_cmd}
    res = await containers.container_create(s, spec)
    db.add_audit(ses["username"], "创建容器", f"{s['name']} / {body.name}", f"image={body.image} env_keys={','.join(sorted(env_map.keys()))[:200]}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/containers/{cid}/lifecycle")
async def api_container_lifecycle(sid: str, cid: str, body: schemas.ContainerLifecycleIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.container_lifecycle(s, cid, body.action, body.confirm, body.force)
    label = {"pause": "暂停容器", "unpause": "恢复容器", "kill": "终止容器进程", "remove": "删除容器"}[body.action]
    db.add_audit(ses["username"], label, f"{s['name']} / {cid}", (res.get("output") or body.action)[:300], client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/containers/{cid}/rename")
async def api_container_rename(sid: str, cid: str, body: schemas.ContainerRenameIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.container_rename(s, cid, body.name)
    db.add_audit(ses["username"], "重命名容器", f"{s['name']} / {cid}", f"→ {body.name}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/containers/{cid}/update")
async def api_container_update(sid: str, cid: str, body: schemas.ContainerUpdateIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.container_update(s, cid, body.cpus, body.memory_mb, body.restart_policy, body.pids_limit)
    db.add_audit(ses["username"], "更新容器资源", f"{s['name']} / {cid}", ", ".join(res.get("changed") or []), client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/events")
async def api_docker_events(sid: str, since_minutes: int = 60, limit: int = 200, ses: dict = Depends(require_session)):
    return await containers.list_events(require_server(sid), since_minutes=since_minutes, limit=limit)


@app.get("/api/servers/{sid}/compose")
async def api_compose_list(sid: str, ses: dict = Depends(require_session)):
    s = require_server(sid)
    inv = get_inv()
    return {"roots": inv.compose_roots(), "managed": await containers.compose_list_managed(s, inv.compose_roots()),
            "history": db.compose_deployments(server_id=sid, limit=50)}


@app.post("/api/servers/{sid}/compose/deploy")
async def api_compose_deploy(sid: str, body: schemas.ComposeDeployIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = _compose_root(body.root)
    data_source = "yaml" if body.action == "up" else "compose"
    ref = f"{root}/{body.stack}"
    var_scope = str(getattr(body, "var_scope", "") or "").strip()
    env_content = body.env
    if var_scope:
        injected = automation.render_vars(var_scope)
        if injected:
            env_content = (env_content.rstrip("\n") + "\n" if env_content else "") + "\n".join(injected) + "\n"
    try:
        res = await containers.compose_deploy(s, root, body.stack, body.yaml, env_content, body.action, ses["username"], allowed_roots=get_inv().compose_roots())
    except containers.ContainerError as e:
        db.compose_deployment_add(sid, body.stack, body.action, data_source, ref, False, e.detail, ses["username"])
        db.add_audit(ses["username"], "Compose 部署失败", f"{s['name']} / {body.stack}", f"{body.action}: {e.detail[:300]}", client_ip(request), sid)
        raise
    db.compose_deployment_add(sid, body.stack, body.action, data_source, ref, True, (res.get("output") or "")[:300], ses["username"])
    db.add_audit(ses["username"], {"up": "Compose 部署", "down": "Compose 停止并移除", "pull": "Compose 拉取镜像",
                                   "restart": "Compose 重启栈", "rollback": "Compose 回滚"}[body.action],
                 f"{s['name']} / {body.stack}", (res.get("output") or "")[:300], client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/compose/action")
async def api_compose_action(sid: str, body: schemas.ComposeActionIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = _compose_root(body.root)
    try:
        res = await containers.compose_deploy(s, root, body.stack, "", "", body.action, ses["username"], allowed_roots=get_inv().compose_roots())
    except containers.ContainerError as e:
        db.compose_deployment_add(sid, body.stack, body.action, "compose", f"{root}/{body.stack}", False, e.detail, ses["username"])
        raise
    db.compose_deployment_add(sid, body.stack, body.action, "compose", f"{root}/{body.stack}", True, (res.get("output") or "")[:300], ses["username"])
    db.add_audit(ses["username"], "Compose 栈操作", f"{s['name']} / {body.stack}", body.action, client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/compose/git")
async def api_compose_git(sid: str, body: schemas.ComposeGitIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = _compose_root(body.root)
    username, password = "", ""
    if body.vault_id is not None:
        item = vault.reveal(int(body.vault_id)) or {}
        username = str(item.get("username") or "")
        password = str(item.get("password") or "")
    try:
        res = await containers.compose_git_deploy(s, root, body.stack, body.repo_url, body.branch, body.subdir, username, password, allowed_roots=get_inv().compose_roots())
    except containers.ContainerError as e:
        db.compose_deployment_add(sid, body.stack, "git", "git", body.repo_url, False, e.detail, ses["username"])
        raise
    db.compose_deployment_add(sid, body.stack, "git", "git", f"{body.repo_url}@{body.branch} {res.get('commit', '')}", True,
                              (res.get("output") or "")[:300], ses["username"])
    db.add_audit(ses["username"], "Git 源 Compose 部署", f"{s['name']} / {body.stack}", f"{body.repo_url} @ {body.branch} ({res.get('commit', '')})", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/registry/login")
async def api_registry_login(sid: str, body: schemas.RegistryLoginIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    pw = body.password or (_resolve_vault_secret(body.vault_id) if body.vault_id is not None else "")
    res = await containers.registry_login(s, body.registry, body.username, pw)
    db.add_audit(ses["username"], "Registry 登录", f"{s['name']} / {body.registry}", f"username={body.username[:80]}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/registry/logout")
async def api_registry_logout(sid: str, body: schemas.RegistryLogoutIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.registry_logout(s, body.registry)
    db.add_audit(ses["username"], "Registry 登出", f"{s['name']} / {body.registry}", "", client_ip(request), sid)
    return res


# ---------------- v1.29.0 Cockpit 主机管理 ----------------

@app.get("/api/servers/{sid}/host/firewall")
async def api_host_firewall(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.firewall_status(require_server(sid))


@app.post("/api/servers/{sid}/host/firewall/preview")
async def api_host_firewall_preview(sid: str, body: schemas.FirewallApplyIn, ses: dict = Depends(require_csrf_operator)):
    return await hostmgr.firewall_preview(require_server(sid), body.action, body.port, body.proto, body.source)


@app.post("/api/servers/{sid}/host/firewall/apply")
async def api_host_firewall_apply(sid: str, body: schemas.FirewallApplyIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await hostmgr.firewall_apply(s, body.action, body.port, body.proto, body.source, body.confirm, ses["username"])
    db.add_audit(ses["username"], "变更防火墙白名单", f"{s['name']} / {body.action} {body.port}/{body.proto}",
                 f"from={body.source or '*'} result={'ok' if res.get('ok') else 'fail'} cmd={res.get('command', '')[:120]}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/host/firewall/rollback")
async def api_host_firewall_rollback(sid: str, body: schemas.ConfirmWordIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await hostmgr.firewall_rollback(s, body.confirm)
    db.add_audit(ses["username"], "回滚防火墙变更", s["name"], str(res.get("reverted", {}).get("inverse", ""))[:200], client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/host/storage")
async def api_host_storage(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.storage_overview(require_server(sid))


@app.get("/api/servers/{sid}/host/smart")
async def api_host_smart(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.smart_devices(require_server(sid))


@app.post("/api/servers/{sid}/host/smart/test")
async def api_host_smart_test(sid: str, body: schemas.SmartTestIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    s = require_server(sid)
    res = await hostmgr.smart_short_test(s, body.device, body.confirm)
    db.add_audit(ses["username"], "SMART 短自检", f"{s['name']} / {body.device}", "short test", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/host/users")
async def api_host_users(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.users_overview(require_server(sid))


@app.post("/api/servers/{sid}/host/keys/add")
async def api_host_key_add(sid: str, body: schemas.SshKeyAddIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    s = require_server(sid)
    res = await hostmgr.ssh_key_add(s, body.username, body.public_key, confirm=body.confirm)
    db.add_audit(ses["username"], "添加 SSH 公钥", f"{s['name']} / {body.username}", body.public_key.split()[0] + " 公钥", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/host/keys/remove")
async def api_host_key_remove(sid: str, body: schemas.SshKeyRemoveIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    s = require_server(sid)
    res = await hostmgr.ssh_key_remove(s, body.username, body.index, body.confirm)
    db.add_audit(ses["username"], "删除 SSH 公钥", f"{s['name']} / {body.username}", f"第 {body.index} 行", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/host/network")
async def api_host_network(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.network_overview(require_server(sid))


@app.get("/api/servers/{sid}/host/packages")
async def api_host_packages(sid: str, q: str = "", ses: dict = Depends(require_session)):
    return await hostmgr.packages_overview(require_server(sid), q)


@app.post("/api/servers/{sid}/host/packages/upgrade")
async def api_host_package_upgrade(sid: str, body: schemas.PackageUpgradeIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    if body.all and (ses.get("role") or "admin") != "admin":
        raise HTTPException(status_code=403, detail="全量升级仅管理员可执行")
    res = await hostmgr.package_upgrade(s, body.name, body.security_only, body.confirm, body.all)
    db.add_audit(ses["username"], "升级软件包", f"{s['name']} / {'ALL' if body.all else body.name}",
                 f"security_only={body.security_only} result={'ok' if res.get('ok') else 'fail'}", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/host/timers")
async def api_host_timers(sid: str, ses: dict = Depends(require_session)):
    return await hostmgr.timers_overview(require_server(sid))


# ---------------- v1.29.0 1Panel 工具箱：文件/站点/SSL/数据库备份/模板 ----------------

def _vault_password(vid: int | None) -> tuple[str, str]:
    if vid is None:
        return "", ""
    item = vault.reveal(int(vid)) or {}
    return str(item.get("username") or ""), str(item.get("password") or "")


@app.get("/api/servers/{sid}/panel/roots")
async def api_panel_roots(sid: str, ses: dict = Depends(require_session)):
    inv = get_inv()
    return {"file_roots": inv.file_roots(), "site_roots": inv.site_roots(), "cert_roots": inv.cert_roots(),
            "backup_root": inv.backup_root(), "backup_targets": inv.backup_targets()}


@app.get("/api/templates/compose")
async def api_compose_templates(ses: dict = Depends(require_session)):
    return {"templates": [{"id": k, "name": v["name"], "yaml": v["yaml"]} for k, v in panel.COMPOSE_TEMPLATES.items()]}


@app.post("/api/servers/{sid}/panel/fs/mkdir")
async def api_panel_fs_mkdir(sid: str, body: schemas.PanelFsPathIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_mkdir(s, root, body.path, get_inv().file_roots())
    db.add_audit(ses["username"], "新建受管目录", f"{s['name']} / {res['path']}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/fs/write")
async def api_panel_fs_write(sid: str, body: schemas.PanelFsWriteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_write(s, root, body.path, body.content, get_inv().file_roots())
    db.add_audit(ses["username"], "写入受管文件", f"{s['name']} / {res['path']}", f"{res['bytes']} bytes", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/fs/rename")
async def api_panel_fs_rename(sid: str, body: schemas.PanelFsRenameIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_rename(s, root, body.path, body.new_name, get_inv().file_roots())
    db.add_audit(ses["username"], "重命名受管文件", f"{s['name']} / {res['path']}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/fs/delete")
async def api_panel_fs_delete(sid: str, body: schemas.PanelFsDeleteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_delete(s, root, body.path, body.confirm, get_inv().file_roots())
    db.add_audit(ses["username"], "删除受管文件", f"{s['name']} / {res['path']}", "", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/fs/chmod")
async def api_panel_fs_chmod(sid: str, body: schemas.PanelFsChmodIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_chmod(s, root, body.path, body.mode, get_inv().file_roots())
    db.add_audit(ses["username"], "修改受管文件权限", f"{s['name']} / {res['path']}", body.mode, client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/fs/archive")
async def api_panel_fs_archive(sid: str, body: schemas.PanelFsArchiveIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().file_roots()[0]
    res = await panel.fs_archive(s, root, body.path, body.action, get_inv().file_roots())
    db.add_audit(ses["username"], "压缩/解压受管文件", f"{s['name']} / {body.path}", body.action, client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/panel/fs/search")
async def api_panel_fs_search(sid: str, root: str = "", path: str = "", q: str = "", ses: dict = Depends(require_session)):
    s = require_server(sid)
    root = root or get_inv().file_roots()[0]
    return await panel.fs_search(s, root, path or ".", q, get_inv().file_roots())


@app.get("/api/servers/{sid}/panel/sites")
async def api_panel_sites(sid: str, ses: dict = Depends(require_session)):
    return await panel.site_list(require_server(sid), get_inv().site_roots())


@app.post("/api/servers/{sid}/panel/sites/save")
async def api_panel_site_save(sid: str, body: schemas.PanelSiteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().site_roots()[0]
    res = await panel.site_save(s, root, body.name, body.content, get_inv().site_roots(), body.reload)
    db.add_audit(ses["username"], "保存 Nginx 站点配置", f"{s['name']} / {body.name}", f"reload={body.reload}", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/sites/delete")
async def api_panel_site_delete(sid: str, body: schemas.PanelSiteDeleteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().site_roots()[0]
    res = await panel.site_delete(s, root, body.name, body.confirm, get_inv().site_roots())
    db.add_audit(ses["username"], "删除 Nginx 站点配置", f"{s['name']} / {body.name}", "", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/panel/ssl")
async def api_panel_ssl(sid: str, ses: dict = Depends(require_session)):
    return await panel.ssl_list(require_server(sid), get_inv().cert_roots())


@app.post("/api/servers/{sid}/panel/ssl/upload")
async def api_panel_ssl_upload(sid: str, body: schemas.SslUploadIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    root = body.root or get_inv().cert_roots()[0]
    res = await panel.ssl_upload(s, root, body.name, body.cert, body.key, get_inv().cert_roots())
    db.add_audit(ses["username"], "上传 SSL 证书", f"{s['name']} / {body.name}", res.get("cert_path", ""), client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/ssl/issue")
async def api_panel_ssl_issue(sid: str, body: schemas.SslIssueIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await panel.ssl_issue(s, body.domain, body.email, body.webroot, body.dry_run)
    if not body.dry_run:
        db.add_audit(ses["username"], "申请 ACME 证书", f"{s['name']} / {body.domain}", body.webroot, client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/panel/db/backups")
async def api_panel_db_list(sid: str, ses: dict = Depends(require_session)):
    return await panel.db_list(require_server(sid), get_inv().backup_root())


@app.post("/api/servers/{sid}/panel/db/backup")
async def api_panel_db_backup(sid: str, body: schemas.DbBackupIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    user, pw = _vault_password(body.vault_id)
    res = await panel.db_backup(s, body.kind, body.database, body.container, body.username or user,
                                body.password or pw, get_inv().backup_root())
    db.add_audit(ses["username"], "数据库备份", f"{s['name']} / {body.kind} {body.database or 'all'}", res.get("name", ""), client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/db/restore")
async def api_panel_db_restore(sid: str, body: schemas.DbRestoreIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    user, pw = _vault_password(body.vault_id)
    res = await panel.db_restore(s, body.kind, body.database, body.filename, body.container, body.username or user,
                                 body.password or pw, body.confirm, get_inv().backup_root())
    db.add_audit(ses["username"], "数据库恢复", f"{s['name']} / {body.kind} {body.database}", f"{body.filename}（恢复前已自动备份）", client_ip(request), sid)
    return res


@app.post("/api/servers/{sid}/panel/db/prune")
async def api_panel_db_prune(sid: str, body: schemas.DbPruneIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await panel.db_prune(s, body.days, get_inv().backup_root())
    db.add_audit(ses["username"], "清理过期备份", f"{s['name']} / {body.days} 天", f"删除 {res['count']} 个", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/panel/remote/check")
async def api_panel_remote_check(sid: str, ses: dict = Depends(require_session)):
    return await panel.remote_check(require_server(sid))


@app.post("/api/servers/{sid}/panel/remote/upload")
async def api_panel_remote_upload(sid: str, body: schemas.RemoteUploadIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    target = next((x for x in get_inv().backup_targets() if x.get("id") == body.target_id and x.get("enabled", True)), None)
    if not target:
        raise HTTPException(status_code=404, detail="远程备份目标不存在或已停用")
    res = await panel.remote_backup(s, target, body.filename, root=get_inv().backup_root())
    db.add_audit(ses["username"], "上传远程备份", f"{s['name']} / {target['id']}", f"{body.filename} → {res.get('dest', '')}", client_ip(request), sid)
    return res


@app.get("/api/servers/{sid}/panel/download")
async def api_panel_download(sid: str, request: Request, path: str = "", ses: dict = Depends(require_operator)):
    s = require_server(sid)
    root = get_inv().backup_root()
    if not path or not path.startswith(root + "/") or ".." in path:
        raise HTTPException(status_code=400, detail="只允许下载受管备份目录内的文件")
    name, data = await files.download_file(s, path)
    db.add_audit(ses["username"], "下载备份文件", f"{s['name']} / {name}", path[:300], client_ip(request), sid)
    return Response(content=data, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}", "Cache-Control": "no-store"})


# ---------------- v1.30.0：布局定制 / OpenAPI / Token scopes / 分页 ----------------

@app.get("/api/layout")
async def api_layout_get(ses: dict = Depends(require_session)):
    raw = db.kv_get("ui_layout") or ""
    try:
        data = json.loads(raw) if raw else {}
    except Exception:
        data = {}
    layout = {"density": "card", "hidden_groups": [], "group_order": [], **(data if isinstance(data, dict) else {})}
    return {"layout": layout}


@app.post("/api/layout")
async def api_layout_set(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    density = "compact" if str(body.get("density") or "card") == "compact" else "card"
    hidden = [str(x)[:60] for x in (body.get("hidden_groups") or []) if isinstance(x, str)][:100]
    order = [str(x)[:60] for x in (body.get("group_order") or []) if isinstance(x, str)][:100]
    layout = {"density": density, "hidden_groups": hidden, "group_order": order}
    db.kv_set("ui_layout", json.dumps(layout, ensure_ascii=False))
    db.add_audit(ses["username"], "保存首页布局", density, f"hidden={len(hidden)} order={len(order)}", client_ip(request))
    return {"ok": True, "layout": layout}


@app.get("/api/openapi.json")
async def api_openapi_json():
    if os.environ.get("OPSHUB_ENABLE_DOCS", "0") != "1":
        raise HTTPException(status_code=404, detail="OpenAPI 文档未启用（设置 OPSHUB_ENABLE_DOCS=1 开启）")
    return JSONResponse(app.openapi())


# ---------------- v1.29.0 ACL / 变量 / Procedure / 批量资源 / DDNS / 分组 / 书签 ----------------

@app.get("/api/acl")
async def api_acl_list(ses: dict = Depends(require_admin)):
    return {"enabled": db.acl_enabled(), "rules": db.acl_list()}


@app.post("/api/acl/toggle")
async def api_acl_toggle(body: dict, request: Request, ses: dict = Depends(require_csrf_admin)):
    enabled = bool(body.get("enabled"))
    db.acl_set_enabled(enabled)
    db.add_audit(ses["username"], "资源 ACL 总开关", "开启" if enabled else "关闭", "", client_ip(request))
    return {"ok": True, "enabled": enabled}


@app.post("/api/acl/rules")
async def api_acl_add(body: dict, request: Request, ses: dict = Depends(require_csrf_admin)):
    username = str(body.get("username") or "").strip()
    server_id = str(body.get("server_id") or "").strip()
    tag = str(body.get("tag") or "").strip()
    user_row = db.q1("SELECT username, role FROM users WHERE username=? AND active=1", (username,))
    if not user_row:
        raise HTTPException(status_code=404, detail="用户不存在或未启用")
    if not server_id and not tag:
        raise HTTPException(status_code=400, detail="server_id 与 tag 至少填写一个")
    if server_id and not get_inv().server(server_id):
        raise HTTPException(status_code=404, detail="服务器不存在")
    rid = db.acl_add(username, server_id, tag)
    db.add_audit(ses["username"], "新增资源 ACL", f"{username} → {server_id or '#' + tag}", f"rule={rid}", client_ip(request))
    return {"ok": True, "id": rid, "rules": db.acl_list()}


@app.delete("/api/acl/rules/{rid}")
async def api_acl_delete(rid: int, request: Request, ses: dict = Depends(require_csrf_admin)):
    if not db.acl_delete(rid):
        raise HTTPException(status_code=404, detail="ACL 规则不存在")
    db.add_audit(ses["username"], "删除资源 ACL", f"#{rid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/vars")
async def api_vars(ses: dict = Depends(require_session)):
    return {"variables": automation.vars_public()}


@app.post("/api/vars")
async def api_var_set(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    try:
        res = automation.var_set(str(body.get("scope") or "global"), str(body.get("key") or ""),
                                 str(body.get("value") or ""), bool(body.get("is_secret")), ses["username"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], "保存部署变量", f"{res['scope']}:{res['key']}", "secret" if res["is_secret"] else "plain", client_ip(request))
    return {"ok": True, "variable": res}


@app.delete("/api/vars/{vid}")
async def api_var_delete(vid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    if not db.var_delete(vid):
        raise HTTPException(status_code=404, detail="变量不存在")
    db.add_audit(ses["username"], "删除部署变量", f"#{vid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/procedures")
async def api_procedures(ses: dict = Depends(require_session)):
    items = []
    for p in db.procedures_list():
        try:
            steps = json.loads(p.get("steps_json") or "[]")
        except Exception:
            steps = []
        items.append({**{k: v for k, v in p.items() if k != "steps_json"}, "steps": steps,
                      "last_run": (db.procedure_runs(int(p["id"]), 1) or [None])[0]})
    return {"procedures": items, "runs": db.procedure_runs(0, 30)}


@app.post("/api/procedures")
async def api_procedure_save(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    name = str(body.get("name") or "").strip()
    steps = body.get("steps")
    if not name or len(name) > 100:
        raise HTTPException(status_code=400, detail="Procedure 名称必填且不超过 100")
    if not isinstance(steps, list) or not steps or len(steps) > 50:
        raise HTTPException(status_code=400, detail="steps 必须为 1-50 步列表")
    for i, st in enumerate(steps):
        if not isinstance(st, dict) or str(st.get("type") or "").lower() not in automation.STEP_TYPES:
            raise HTTPException(status_code=400, detail=f"第 {i + 1} 步类型非法（可选：{', '.join(automation.STEP_TYPES)}）")
    steps_json = json.dumps(steps, ensure_ascii=False)[:20000]
    pid = db.procedure_add(name, str(body.get("description") or "")[:300], steps_json)
    db.add_audit(ses["username"], "新建 Procedure", name, f"{len(steps)} 步", client_ip(request))
    return {"ok": True, "id": pid}


@app.delete("/api/procedures/{pid}")
async def api_procedure_delete(pid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    if not db.procedure_delete(pid):
        raise HTTPException(status_code=404, detail="Procedure 不存在")
    db.add_audit(ses["username"], "删除 Procedure", f"#{pid}", "", client_ip(request))
    return {"ok": True}


@app.post("/api/procedures/{pid}/run")
async def api_procedure_run(pid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    proc = db.procedure_get(pid)
    if not proc:
        raise HTTPException(status_code=404, detail="Procedure 不存在")
    if not proc.get("enabled", 1):
        raise HTTPException(status_code=400, detail="Procedure 已停用")
    res = await automation.run_procedure(get_coll(), proc, ses["username"])
    db.add_audit(ses["username"], "运行 Procedure", proc["name"], f"ok={res['ok']} {res['duration_ms']}ms", client_ip(request))
    return res


@app.get("/api/procedures/{pid}/runs")
async def api_procedure_runs(pid: int, ses: dict = Depends(require_session)):
    return {"runs": db.procedure_runs(pid, 50)}


@app.post("/api/batch/resources")
async def api_batch_resources(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    try:
        res = await automation.batch_resources(get_coll(), body, ses["username"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], f"跨服务器批量 {res['action']}", f"{res['ok_count']}/{res['total']} 项",
                 json.dumps([x["name"] for x in res["items"]], ensure_ascii=False)[:200], client_ip(request))
    return res


@app.get("/api/ddns")
async def api_ddns_list(ses: dict = Depends(require_session)):
    return {"records": db.ddns_list(), "history": db.ddns_history(0, 30)}


@app.post("/api/ddns")
async def api_ddns_add(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    provider = str(body.get("provider") or "").lower()
    if provider not in ("cloudflare", "dnspod", "aliyun"):
        raise HTTPException(status_code=400, detail="provider 仅支持 cloudflare/dnspod/aliyun")
    zone = str(body.get("zone") or "").strip()
    rec = str(body.get("record") or "").strip()
    rtype = str(body.get("record_type") or "A")
    sub = str(body.get("sub_domain") or "").strip()
    if not zone or not rec or rtype not in ("A", "AAAA"):
        raise HTTPException(status_code=400, detail="zone、record、record_type(A/AAAA) 必填")
    if not all(re.match(r"^[A-Za-z0-9_.:-]{1,200}$", x) for x in (zone, rec, sub) if x):
        raise HTTPException(status_code=400, detail="字段格式非法")
    vid = body.get("vault_id")
    if vid is not None:
        vid = int(vid)
        if not vault.reveal(vid):
            raise HTTPException(status_code=404, detail="凭据不存在")
    rid = db.ddns_add(provider, zone, rec, rtype, sub, vid)
    db.add_audit(ses["username"], "新增 DDNS 记录", f"{provider} / {rec}", f"{rtype} zone={zone}", client_ip(request))
    return {"ok": True, "id": rid}


@app.delete("/api/ddns/{rid}")
async def api_ddns_delete(rid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    if not db.ddns_delete(rid):
        raise HTTPException(status_code=404, detail="DDNS 记录不存在")
    db.add_audit(ses["username"], "删除 DDNS 记录", f"#{rid}", "", client_ip(request))
    return {"ok": True}


@app.post("/api/ddns/{rid}/run")
async def api_ddns_run(rid: int, body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    rec = db.ddns_get(rid)
    if not rec:
        raise HTTPException(status_code=404, detail="DDNS 记录不存在")
    item = vault.reveal(int(rec["vault_id"])) if rec.get("vault_id") else None
    res = await automation.ddns_apply(rec, item, str(body.get("ip") or ""))
    db.ddns_result(rid, res.get("ip", ""), bool(res.get("ok")), res.get("error") or res.get("detail") or "")
    db.add_audit(ses["username"], "执行 DDNS 更新", f"{rec['provider']} / {rec['record']}",
                 f"{res.get('ip', '')} ok={res.get('ok')}", client_ip(request))
    return res


@app.get("/api/groups")
async def api_groups(ses: dict = Depends(require_session)):
    return {"groups": db.group_list()}


@app.post("/api/groups")
async def api_group_upsert(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    name = str(body.get("name") or "").strip()
    sids = body.get("server_ids") or []
    if not name or len(name) > 80 or not isinstance(sids, list):
        raise HTTPException(status_code=400, detail="分组名与 server_ids 非法")
    for sid in sids:
        if not get_inv().server(str(sid)):
            raise HTTPException(status_code=404, detail=f"服务器不存在：{sid}")
    gid = db.group_upsert(name, [str(x) for x in sids])
    db.add_audit(ses["username"], "保存服务器分组", name, ",".join(map(str, sids))[:200], client_ip(request))
    return {"ok": True, "id": gid}


@app.delete("/api/groups/{gid}")
async def api_group_delete(gid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    if not db.group_delete(gid):
        raise HTTPException(status_code=404, detail="分组不存在")
    db.add_audit(ses["username"], "删除服务器分组", f"#{gid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/bookmarks")
async def api_bookmarks(ses: dict = Depends(require_session)):
    return {"bookmarks": db.bookmark_list()}


@app.post("/api/bookmarks")
async def api_bookmark_add(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    title = str(body.get("title") or "").strip()
    url = str(body.get("url") or "").strip()
    if not title or not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="标题必填，链接仅支持 http/https")
    bid = db.bookmark_add(title, url, str(body.get("group") or ""), str(body.get("icon") or ""),
                          int(body.get("sort") or 100), bool(body.get("open_new", True)))
    db.add_audit(ses["username"], "新增书签", title, url[:200], client_ip(request))
    return {"ok": True, "id": bid}


@app.delete("/api/bookmarks/{bid}")
async def api_bookmark_delete(bid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    if not db.bookmark_delete(bid):
        raise HTTPException(status_code=404, detail="书签不存在")
    db.add_audit(ses["username"], "删除书签", f"#{bid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/search")
async def api_global_search(q: str = "", ses: dict = Depends(require_session)):
    term = str(q or "").strip().lower()[:80]
    if not term:
        return {"results": []}
    inv_obj = get_inv()
    allowed = automation.allowed_server_ids(ses, inv_obj)
    out = []
    for s in inv_obj.servers():
        if allowed is not None and s["id"] not in allowed:
            continue
        if term in (s["id"] + " " + s["name"] + " " + s["host"] + " " + " ".join(s.get("tags") or [])).lower():
            out.append({"type": "server", "title": s["name"], "sub": s["host"], "href": f"#/server/{s['id']}"})
    for s, svc in inv_obj.services():
        if allowed is not None and s["id"] not in allowed:
            continue
        if term in (svc["id"] + " " + svc.get("name", "") + " " + " ".join(svc.get("tags") or [])).lower():
            out.append({"type": "service", "title": svc.get("name") or svc["id"], "sub": s["name"], "href": f"#/server/{s['id']}?tab=services"})
    for b in db.bookmark_list():
        if term in (b["title"] + " " + b["url"] + " " + b.get("group_name", "")).lower():
            out.append({"type": "bookmark", "title": b["title"], "sub": "书签", "href": b["url"]})
    for inc in db.incident_list(limit=100):
        if term in (inc.get("title") or "").lower():
            out.append({"type": "incident", "title": inc["title"], "sub": "告警历史", "href": "#/incidents"})
    for t in inv_obj.task_rules():
        if term in (t.get("name", "") + " " + t["id"]).lower():
            out.append({"type": "task", "title": t.get("name") or t["id"], "sub": "任务中心", "href": "#/tasks"})
    return {"results": out[:50]}


# ---------------- v1.25–v1.28 Agent / Widget / SLA / 平台工程化 ----------------

@app.post("/api/agent/report")
async def api_agent_report(request: Request):
    raw = request.headers.get("x-agent-token", "")
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="上报 JSON 非法") from None
    res = edge.report(raw, client_ip(request), body if isinstance(body, dict) else {})
    if not res.get("ok"):
        raise HTTPException(status_code=401, detail=res.get("error") or "Agent 鉴权失败")
    sid = res["server_id"]
    col = get_coll()
    base = dict(col.latest.get(sid) or {})
    base.update(res.get("data") or {})
    base["ts"] = res.get("ts")
    col.latest[sid] = base
    col.online[sid] = True
    return {"ok": True, "ts": res.get("ts")}


@app.get("/api/agents")
async def api_agents(ses: dict = Depends(require_session)):
    return edge.list_agents()


@app.post("/api/agents/{sid}/script")
async def api_agent_script(sid: str, request: Request, ses: dict = Depends(require_csrf_admin)):
    s = require_server(sid)
    raw = edge.TOKEN_PREFIX + __import__("secrets").token_urlsafe(32)
    db.agent_token_add(edge.token_hash(raw), raw[:22], sid, s["name"], int(time.time()))
    site = get_inv().data.get("site") or {}
    url = str(site.get("public_url") or "").strip() or str(request.base_url).rstrip("/")
    script = edge.agent_script(url, sid, raw, 30)
    db.add_audit(ses["username"], "生成 Agent 注册令牌", f"{s['name']} / {sid}", raw[:22], client_ip(request), sid)
    return {"ok": True, "server_id": sid, "token": raw, "script": script}


@app.delete("/api/agents/tokens/{tid}")
async def api_agent_token_revoke(tid: int, request: Request, ses: dict = Depends(require_csrf_admin)):
    if not db.agent_token_revoke(tid):
        raise HTTPException(status_code=404, detail="Agent 令牌不存在")
    db.add_audit(ses["username"], "吊销 Agent 令牌", f"#{tid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/sla")
async def api_sla(days: int = 30, ses: dict = Depends(require_session)):
    days = max(1, min(int(days), 365))
    out = edge.sla_summary(days)
    names = {}
    inv_obj = get_inv()
    for srv, svc in inv_obj.services():
        names[inv_obj.service_key(srv["id"], svc["id"])] = f"{srv['name']} / {svc['name']}"
    for x in out.get("services", []):
        x["name"] = names.get(x["service_key"], x["service_key"])
    return out


@app.post("/api/ddns/preview")
async def api_ddns_preview(body: dict, request: Request, ses: dict = Depends(require_csrf_operator)):
    try:
        res = edge.ddns_update(body.get("provider", ""), body.get("zone", ""), body.get("record", ""),
                               body.get("record_type", "A"), "", body.get("ip", ""), dry_run=True)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    db.add_audit(ses["username"], "DDNS 变更预览", f"{res['provider']} / {res['record']}", f"{res['type']}={res['ip']}", client_ip(request))
    return res


@app.get("/api/widgets/templates")
async def api_widget_templates(ses: dict = Depends(require_session)):
    return {"templates": [{"id": k, **v} for k, v in widgets.WIDGET_TEMPLATES.items()]}


@app.get("/api/widgets")
async def api_widgets(ses: dict = Depends(require_session)):
    ws = widgets.normalize_widgets(get_inv().widgets())
    data = await widgets.fetch_all(ws)
    return {"widgets": data, "count": len(data), "templates": [{"id": k, "name": v["name"]} for k, v in widgets.WIDGET_TEMPLATES.items()]}


@app.post("/api/widgets/test")
async def api_widget_test(body: dict, ses: dict = Depends(require_csrf_operator)):
    ws = widgets.normalize_widgets([{**body, "id": "test"}])
    if not ws:
        raise HTTPException(status_code=400, detail="Widget 配置非法")
    ws[0]["cache_ttl"] = 0
    return await widgets.fetch_widget(ws[0])


@app.get("/api/sessions")
async def api_sessions(ses: dict = Depends(require_admin)):
    import hashlib as _hl
    rows = []
    for r in db.session_list():
        rows.append({"id": _hl.sha256(str(r["token_hash"]).encode()).hexdigest()[:16], "username": r.get("username"),
                     "role": r.get("role"), "created_at": r.get("created_at"), "expires_at": r.get("expires_at"), "ip": r.get("ip")})
    return {"sessions": rows}


@app.delete("/api/sessions/{sid}")
async def api_session_revoke(sid: str, request: Request, ses: dict = Depends(require_csrf_admin)):
    if not db.session_revoke_by_id(sid):
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    db.add_audit(ses["username"], "踢出登录会话", f"session:{sid}", "", client_ip(request))
    return {"ok": True}


@app.get("/api/settings/retention")
async def api_retention(ses: dict = Depends(require_session)):
    return {"retention": get_inv().retention()}


@app.get("/api/export/inventory")
async def api_export_inventory(request: Request, ses: dict = Depends(require_admin)):
    inv_obj = get_inv()
    raw = yaml.safe_load(inv_obj.path.read_text(encoding="utf-8")) or {}
    SECRET_KEYS = {"password", "pass", "token", "secret", "headers", "smtp_pass", "push_token", "password_vault_id", "vault_id"}

    def redact(obj):
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                if str(k).lower() in SECRET_KEYS or "secret" in str(k).lower() or "password" in str(k).lower() or str(k).lower().endswith("token"):
                    out[k] = "***REDACTED***"
                else:
                    out[k] = redact(v)
            return out
        if isinstance(obj, list):
            return [redact(x) for x in obj]
        return obj
    safe = redact(raw)
    text = yaml.safe_dump(safe, allow_unicode=True, sort_keys=False)
    db.add_audit(ses["username"], "导出脱敏清单", "inventory.yml", f"{len(text)} bytes", client_ip(request))
    return Response(text, media_type="application/yaml; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="inventory.redacted.yml"', "Cache-Control": "no-store"})


@app.get("/metrics")
async def prometheus_metrics(request: Request):
    tok = os.environ.get("OPSHUB_METRICS_TOKEN", "")
    if tok and request.headers.get("authorization", "") != f"Bearer {tok}":
        raise HTTPException(status_code=401, detail="指标鉴权失败")
    col = get_coll()
    inv_obj = get_inv()
    lines = ["# HELP opshub_server_online 服务器在线状态", "# TYPE opshub_server_online gauge"]
    for s in inv_obj.servers():
        sid = s["id"]
        m = col.latest.get(sid) or {}
        on = 1 if col.online.get(sid) else 0
        lines.append(f'opshub_server_online{{server="{sid}"}} {on}')
        for key, metric in (("cpu", "cpu_percent"), ("mem_pct", "memory_percent"), ("disk_pct", "disk_percent")):
            if m.get(key) is not None:
                lines.append(f'opshub_server_{metric}{{server="{sid}"}} {float(m[key])}')
    lines += ["# HELP opshub_service_up 服务健康状态", "# TYPE opshub_service_up gauge"]
    for srv, svc in inv_obj.services():
        if not inventory.is_monitored(svc):
            continue
        key = inv_obj.service_key(srv["id"], svc["id"])
        h = col.health.get(key) or {}
        val = 1 if h.get("ok") is True else (0 if h.get("ok") is False else -1)
        lines.append(f'opshub_service_up{{server="{srv["id"]}",service="{svc["id"]}"}} {val}')
        if h.get("latency_ms") is not None:
            lines.append(f'opshub_service_latency_ms{{server="{srv["id"]}",service="{svc["id"]}"}} {float(h["latency_ms"])}')
    inc = db.incident_summary()
    lines += [f"opshub_incidents_active {inc.get('active', 0)}", f"opshub_incidents_last_24h {inc.get('last_24h', 0)}"]
    for tid, st in db.task_state_all().items():
        ok = st.get("last_ok")
        lines.append(f'opshub_task_last_success{{task="{tid}"}} {1 if ok == 1 else 0}')
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4; charset=utf-8")


# ---------------- 事件 Webhook / 多渠道通知 ----------------

@app.get("/api/notifications")
async def api_notifications(ses: dict = Depends(require_session)):
    return {"notifications": notify.describe_hooks(get_inv().data), "site": site_info()["name"],
            "groups": get_inv().notify_groups(include_disabled=True), "logs": db.notification_logs(60),
            "silences": db.silence_list(active_only=False)}


@app.post("/api/notifications/template-preview")
async def api_notification_template_preview(body: schemas.TemplatePreviewIn, ses: dict = Depends(require_csrf_operator)):
    payload = notify.build_payload(site_info()["name"], {
        "ts": int(time.time()), "level": "warning", "kind": "service_down",
        "message": "服务异常：示例服务（HTTP 503）", "server_id": "edge", "service_key": "edge/web", "rule_id": "",
    })
    hook = {"title_template": body.title_template, "body_template": body.body_template}
    title, text = notify._text_body(payload, hook)
    return {"title": title, "body": text}


@app.post("/api/notifications/logs/{log_id}/retry")
async def api_notification_log_retry(log_id: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    log = db.notification_log_get(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="通知记录不存在")
    hook = next((h for h in (get_inv().data.get("notifications") or []) if h.get("id") == log["hook_id"]), None)
    if not hook:
        raise HTTPException(status_code=404, detail="通知渠道已不存在")
    payload = notify.build_payload(site_info()["name"], {
        "ts": int(time.time()), "level": log.get("level") or "info", "kind": log.get("event_kind") or "retry",
        "message": log.get("message") or "通知重试", "server_id": None, "service_key": None,
    })
    ts0 = time.time()
    ok, detail = await get_coll()._send_hook_logged(hook, payload, payload["event"])
    db.add_audit(ses["username"], "重试通知", f"{log['hook_id']} / #{log_id}", detail[:300], client_ip(request))
    return {"ok": ok, "detail": detail, "duration_ms": int((time.time() - ts0) * 1000)}


@app.post("/api/notifications/{hid}/test")
async def api_notification_test(hid: str, request: Request, ses: dict = Depends(require_csrf_operator)):
    hooks = get_inv().data.get("notifications") or []
    hook = next((h for h in hooks if h.get("id") == hid), None)
    if not hook:
        raise HTTPException(status_code=404, detail="通知通道不存在")
    ok, detail = await notify.test_webhook(hook, site_info()["name"])
    db.add_audit(ses["username"], "测试通知", f"Webhook / {hid}", detail[:300], client_ip(request))
    if not ok:
        raise HTTPException(status_code=502, detail=f"测试通知发送失败：{detail}")
    return {"ok": True, "detail": detail}


# ---------------- 只读巡检（端口 / 进程 / 磁盘） ----------------

@app.get("/api/servers/{sid}/diagnostics")
async def api_diagnostics(sid: str, ses: dict = Depends(require_session)):
    return await diag.inspect(require_server(sid))


@app.get("/api/servers/{sid}/journal")
async def api_journal(sid: str, request: Request, unit: str = "", lines: int = 150, since: str = "1h",
                      grep: str = "", ses: dict = Depends(require_session)):
    s = require_server(sid)
    res = await journal.read_journal(s, unit=unit, lines=lines, since=since, grep=grep)
    db.add_audit(ses["username"], "查看系统日志", s["name"], f"unit={unit or 'all'} since={res['since']} lines={res['lines']}",
                 client_ip(request), sid)
    return res


@app.get("/api/services")
async def api_services(ses: dict = Depends(require_session)):
    now = int(time.time())
    out = []
    allowed = automation.allowed_server_ids(ses, get_inv())
    for s, svc in get_inv().services():
        if not inventory.is_monitored(svc) or (allowed is not None and s["id"] not in allowed):
            continue
        item = service_item(s, svc)
        row = db.q1(
            "SELECT COUNT(*) AS total, COALESCE(SUM(ok),0) AS ok FROM service_checks WHERE service_key=? AND ts>=?",
            (item["key"], now - 86400),
        )
        total = int(row["total"]) if row else 0
        ok_count = int(row["ok"]) if row else 0
        item["uptime_24h"] = round(ok_count * 100.0 / total, 1) if total else None
        item["checks_24h"] = total
        st = status_mod.service_stats(item["key"], now)
        item["uptime_7d"] = st["uptime_7d"]
        item["checks_7d"] = st["checks_7d"]
        item["heartbeats"] = st["heartbeats"]
        item["public"] = bool(svc.get("public"))
        out.append(item)
    return {"services": out, "ts": now, "tag_styles": get_inv().tag_styles()}


@app.get("/api/alerts")
async def api_alerts(ses: dict = Depends(require_session)):
    c = get_coll()
    rules = get_inv().alert_rules(include_disabled=True)
    states = [dict(st) for st in c.alert_states.values()]
    return {"rules": rules, "states": states, "ts": int(time.time())}


@app.get("/api/maintenance")
async def api_maintenance(ses: dict = Depends(require_session)):
    now = int(time.time())
    inv_obj = get_inv()
    return {"maintenance": inv_obj.maintenance_status(now), "quiet_hours": inv_obj.data.get("quiet_hours") or {},
            "quiet_active": inv_obj.quiet_hours_active(now), "active": inv_obj.active_maintenance(now), "ts": now}


@app.get("/api/incidents")
async def api_incidents(limit: int = 100, active_only: bool = False, kind: str = "", server_id: str = "",
                        before_id: int = 0, ses: dict = Depends(require_session)):
    limit = max(1, min(limit, 500))
    rows = db.incident_list(limit=limit + 1, active_only=active_only, kind=kind, server_id=server_id, before_id=before_id)
    more = len(rows) > limit
    rows = rows[:limit]
    return {"incidents": rows, "next_before_id": rows[-1]["id"] if more and rows else None,
            "has_more": more, "summary": db.incident_summary(), "ts": int(time.time())}


@app.post("/api/incidents/{iid}/ack")
async def api_incident_ack(iid: int, body: schemas.NoteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inc = db.incident_get(iid)
    if not inc:
        raise HTTPException(status_code=404, detail="告警不存在")
    db.incident_ack(iid, ses["username"], body.note)
    db.add_audit(ses["username"], "确认告警", inc.get("title") or f"#{iid}", body.note[:200], client_ip(request), inc.get("server_id"))
    return {"ok": True, "incident": db.incident_get(iid)}


@app.post("/api/incidents/{iid}/resolve")
async def api_incident_resolve(iid: int, body: schemas.NoteIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inc = db.incident_get(iid)
    if not inc:
        raise HTTPException(status_code=404, detail="告警不存在")
    if inc.get("resolved_ts") is not None:
        raise HTTPException(status_code=400, detail="告警已恢复")
    ok = db.incident_manual_resolve(iid, ses["username"], body.note)
    if not ok:
        raise HTTPException(status_code=400, detail="告警已恢复")
    db.add_audit(ses["username"], "手动恢复告警", inc.get("title") or f"#{iid}", body.note[:200], client_ip(request), inc.get("server_id"))
    return {"ok": True, "incident": db.incident_get(iid)}


@app.post("/api/incidents/{iid}/silence")
async def api_incident_silence(iid: int, body: schemas.SilenceIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inc = db.incident_get(iid)
    if not inc:
        raise HTTPException(status_code=404, detail="告警不存在")
    minutes = max(1, min(1440, int(body.minutes)))
    until = int(time.time()) + minutes * 60
    rule_key = inc.get("rule_id") or inc.get("dedupe_key") or f"incident:{iid}"
    sid = db.silence_add(rule_key, inc.get("server_id") or "", inc.get("service_key") or "", until,
                         ses["username"], body.note or inc.get("title") or "")
    db.add_audit(ses["username"], "临时静默告警", inc.get("title") or f"#{iid}", f"{minutes} 分钟",
                 client_ip(request), inc.get("server_id"))
    return {"ok": True, "silence_id": sid, "until_ts": until}


@app.get("/api/silences")
async def api_silences(ses: dict = Depends(require_session)):
    return {"silences": db.silence_list(active_only=False), "ts": int(time.time())}


@app.delete("/api/silences/{sid}")
async def api_silence_delete(sid: int, request: Request, ses: dict = Depends(require_csrf_operator)):
    row = db.q1("SELECT * FROM silences WHERE id=?", (sid,))
    if not row:
        raise HTTPException(status_code=404, detail="静默规则不存在")
    db.ex("DELETE FROM silences WHERE id=?", (sid,))
    db.add_audit(ses["username"], "解除静默", f"#{sid}", row.get("rule_id") or "", client_ip(request), row.get("server_id"))
    return {"ok": True}


def _csv_export(rows: list[dict], columns: list[str], filename: str) -> Response:
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k) for k in columns})
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


@app.get("/api/export/{kind}")
async def api_export(kind: str, request: Request, limit: int = 1000, fmt: str = "csv", since: int = 0,
                     level: str = "", server_id: str = "", ses: dict = Depends(require_operator)):
    """审计 / 事件 / 告警历史导出：支持时间、级别、服务器筛选与 CSV/JSON。"""
    limit = max(1, min(int(limit), 5000))
    ts = time.strftime("%Y%m%d-%H%M%S")
    where, args = [], []
    if since > 0:
        where.append("ts>=?")
        args.append(int(since))
    if server_id and kind in ("events", "audit", "incidents"):
        where.append("server_id=?")
        args.append(server_id)
    if level and kind in ("events", "incidents"):
        where.append("level=?")
        args.append(level)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    if kind == "audit":
        cols = ["ts", "username", "action", "target", "detail", "ip", "server_id"]
        rows = db.q(f"SELECT {', '.join(cols)} FROM audit{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit,))
    elif kind == "events":
        cols = ["ts", "level", "kind", "message", "server_id", "service_key"]
        rows = db.q(f"SELECT {', '.join(cols)} FROM events{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit,))
        if level:
            pass
    elif kind == "incidents":
        cols = ["id", "kind", "level", "title", "server_id", "rule_id", "started_ts", "resolved_ts",
                "peak_value", "last_value", "threshold", "unit", "acked", "ack_by", "ack_ts", "note"]
        w = list(where)
        a = list(args)
        if since > 0:
            # incidents 用 started_ts 做时间筛选：把 ts>=? 换算为 started_ts>=?
            w[0] = "started_ts>=?"
        rows = db.q(f"SELECT {', '.join(cols)} FROM incidents{(' WHERE ' + ' AND '.join(w)) if w else ''} "
                    f"ORDER BY started_ts DESC LIMIT ?", tuple(a) + (min(limit, 500),))
    else:
        raise HTTPException(status_code=404, detail="不支持的导出类型")
    label = {"audit": "导出审计日志", "events": "导出事件", "incidents": "导出告警历史"}[kind]
    db.add_audit(ses["username"], label, f"{len(rows)} 条 · {fmt}", "", client_ip(request), server_id or None)
    if fmt == "json":
        return JSONResponse(rows, headers={"Content-Disposition": f'attachment; filename="opshub-{kind}-{ts}.json"',
                                           "Cache-Control": "no-store"})
    return _csv_export(rows, cols, f"opshub-{kind}-{ts}.csv")


@app.get("/api/catalog")
async def api_catalog(ses: dict = Depends(require_session)):
    now = int(time.time())
    inv_obj = get_inv()
    coll_obj = get_coll()
    items = []
    allowed = automation.allowed_server_ids(ses, inv_obj)
    for s, svc in inv_obj.services():
        if allowed is not None and s["id"] not in allowed:
            continue
        key = inv_obj.service_key(s["id"], svc["id"])
        h = (coll_obj.health or {}).get(key) or {}
        row = db.q1("SELECT COUNT(*) AS total, COALESCE(SUM(ok),0) AS ok FROM service_checks WHERE service_key=? AND ts>=?",
                    (key, now - 86400))
        total, ok_n = (int(row["total"]) if row else 0), (int(row["ok"]) if row else 0)
        link = svc.get("link") or svc.get("health_url") or ""
        if not link:
            continue
        items.append({
            "key": key, "id": svc["id"], "server_id": s["id"], "server_name": s["name"],
            "name": svc.get("name") or svc["id"], "desc": svc.get("desc") or "",
            "link": link, "group": svc.get("group") or "未分组", "icon": svc.get("icon") or "",
            "order": int(svc.get("order") or 0), "tags": svc.get("tags") or [],
            "ok": h.get("ok"), "latency_ms": h.get("latency_ms"), "detail": h.get("detail"),
            "uptime_24h": round(ok_n * 100.0 / total, 1) if total else None,
            "public": bool(svc.get("public")), "under_maintenance": bool(inv_obj.active_maintenance(now, s["id"], key)),
        })
    items.sort(key=lambda x: (x["group"] == "未分组", x["group"], x["order"], x["name"]))
    groups: dict[str, dict] = {}
    for it in items:
        g = groups.setdefault(it["group"], {"name": it["group"], "items": [], "ok": 0, "bad": 0, "total": 0})
        g["items"].append(it)
        g["total"] += 1
        if it["ok"] is True:
            g["ok"] += 1
        elif it["ok"] is False:
            g["bad"] += 1
    return {"items": items, "groups": list(groups.values()), "total": len(items),
            "maintenance": [w for w in inv_obj.active_maintenance(now)], "ts": now}


@app.get("/api/tasks")
async def api_tasks(ses: dict = Depends(require_session)):
    inv_obj = get_inv()
    coll_obj = get_coll()
    states = db.task_state_all()
    runs = db.task_runs_list(limit=80)
    latest_by_task: dict[str, dict] = {}
    for r in runs:
        latest_by_task.setdefault(r["task_id"], r)
    now = int(time.time())
    tasks = []
    for t in inv_obj.data.get("tasks", []):
        st = states.get(t["id"]) or {}
        last = st.get("last_run_ts")
        tasks.append(dict(t, last_run_ts=last, last_ok=st.get("last_ok"), last_summary=st.get("last_summary") or "",
                          last_duration_ms=st.get("last_duration_ms"), running=coll_obj.task_running(t["id"]),
                          next_run_ts=(int(last) + int(t.get("interval_minutes") or 1440) * 60) if last and t.get("enabled", True) else None,
                          latest_run=latest_by_task.get(t["id"])))
    return {"tasks": tasks, "runs": runs, "ts": now}


@app.post("/api/tasks/{tid}/run")
async def api_task_run(tid: str, request: Request, ses: dict = Depends(require_csrf_operator)):
    inv_obj = get_inv()
    task = inv_obj.task(tid)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not task.get("enabled", True):
        raise HTTPException(status_code=400, detail="任务已停用")
    try:
        res = await get_coll().run_task(tid, manual=True, username=ses["username"], ip=client_ip(request))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    return res


@app.get("/api/tasks/runs")
async def api_task_runs(task_id: str = "", limit: int = 80, before_id: int = 0, ses: dict = Depends(require_session)):
    limit = max(1, min(limit, 300))
    where, args = [], []
    if task_id:
        where.append("task_id=?")
        args.append(task_id)
    if before_id and before_id > 0:
        where.append("id<?")
        args.append(int(before_id))
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    rows = db.q(f"SELECT * FROM task_runs{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit + 1,))
    more = len(rows) > limit
    rows = rows[:limit]
    return {"runs": rows, "next_before_id": rows[-1]["id"] if more and rows else None, "has_more": more, "ts": int(time.time())}


@app.get("/api/events")
async def api_events(level: str = "", limit: int = 100, before_id: int = 0, ses: dict = Depends(require_session)):
    limit = max(1, min(limit, 300))
    where, args = [], []
    if level in ("critical", "warning", "info"):
        where.append("level=?")
        args.append(level)
    if before_id and before_id > 0:
        where.append("id<?")
        args.append(int(before_id))
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    rows = db.q(f"SELECT * FROM events{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit + 1,))
    more = len(rows) > limit
    rows = rows[:limit]
    return {"events": rows, "next_before_id": rows[-1]["id"] if more and rows else None, "has_more": more}


@app.get("/api/audit")
async def api_audit(server_id: str = "", limit: int = 100, before_id: int = 0, ses: dict = Depends(require_session)):
    limit = max(1, min(limit, 300))
    where, args = [], []
    if server_id:
        where.append("server_id=?")
        args.append(server_id)
    if before_id and before_id > 0:
        where.append("id<?")
        args.append(int(before_id))
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    rows = db.q(f"SELECT * FROM audit{clause} ORDER BY id DESC LIMIT ?", tuple(args) + (limit + 1,))
    more = len(rows) > limit
    rows = rows[:limit]
    return {"items": rows, "next_before_id": rows[-1]["id"] if more and rows else None, "has_more": more}


# ---------------- 单元控制 ----------------

ACTION_LABEL = {"restart": "重启服务", "start": "启动服务", "stop": "停止服务"}


def _unit_action_script(server: dict, unit: str, scope: str, action: str) -> str:
    if scope == "user":
        pre = "XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user"
    else:
        pre = ("sudo -n " if server.get("sudo") else "") + "systemctl"
    state_cmd = (("XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user" if scope == "user" else "systemctl")
                 + f" is-active {unit}")
    return (
        f"out=$({pre} {action} {unit} 2>&1); rc=$?\n"
        "printf '%s\\n' \"$out\"\n"
        f"st=$({state_cmd} 2>/dev/null)\n"
        "printf '__STATE__=%s\\n' \"$st\"\n"
        "exit $rc\n"
    )


async def _execute_unit_action(server: dict, unit: str, scope: str, action: str) -> dict:
    script = _unit_action_script(server, unit, scope, action)
    res = await sshutil.run_script(server, script, timeout=35)
    state = ""
    lines = []
    for line in res.out.splitlines():
        if line.startswith("__STATE__="):
            state = line.split("=", 1)[1].strip()
        else:
            lines.append(line)
    output = "\n".join(lines).strip()
    if res.err.strip():
        output = (output + "\n" + res.err.strip()).strip()
    return {"ok": res.rc == 0, "state": state, "output": output[:4000], "rc": res.rc, "timed_out": res.timed_out}


@app.post("/api/servers/{sid}/units/action")
async def api_unit_action(sid: str, body: schemas.UnitActionIn, request: Request,
                          ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    unit, scope, action = body.unit, body.scope, body.action
    if not sshutil.valid_unit(unit):
        raise HTTPException(status_code=400, detail="单元名不合法")
    allowed = {(u["name"], u["scope"]): u for u in get_inv().all_units(s)}
    meta = allowed.get((unit, scope))
    if not meta:
        raise HTTPException(status_code=404, detail="该单元不在管理清单内")
    if not meta.get("control", True):
        raise HTTPException(status_code=403, detail="该单元未开放控制（只读监控）")
    res = await _execute_unit_action(s, unit, scope, action)
    db.add_audit(
        ses["username"], ACTION_LABEL[action], f"{s['name']} / {unit}",
        (res["output"] or f"退出码 {res['rc']}")[:400], client_ip(request), sid,
    )
    return res


# ---------------- 批量操作（只读刷新 / 巡检；白名单批量重启需输入确认词） ----------------

@app.post("/api/batch/refresh")
async def api_batch_refresh(body: schemas.ServerIdsIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inv_obj = get_inv()
    servers = []
    for sid in body.server_ids:
        s = inv_obj.server(sid)
        if not s:
            raise HTTPException(status_code=404, detail=f"服务器不存在：{sid}")
        servers.append(s)
    await asyncio.gather(*(get_coll().refresh_server(s["id"]) for s in servers), return_exceptions=True)
    coll_obj = get_coll()
    items = [{"server_id": s["id"], "name": s["name"], "ok": True, "online": bool(coll_obj.online.get(s["id"])),
              "error": coll_obj.last_error.get(s["id"], "") if coll_obj.online.get(s["id"]) is False else ""} for s in servers]
    ok_n = sum(1 for x in items if x["online"])
    db.add_audit(ses["username"], "批量刷新数据", f"{len(servers)} 台服务器", f"在线 {ok_n}/{len(servers)}",
                 client_ip(request))
    return {"items": items, "total": len(items), "ok_count": ok_n, "ts": int(time.time())}


@app.post("/api/batch/diagnose")
async def api_batch_diagnose(body: schemas.ServerIdsIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inv_obj = get_inv()
    servers = []
    for sid in body.server_ids:
        s = inv_obj.server(sid)
        if not s:
            raise HTTPException(status_code=404, detail=f"服务器不存在：{sid}")
        servers.append(s)

    async def one(s: dict) -> dict:
        try:
            r = await diag.inspect(s)
            disks = r.get("disks") or []
            root = next((d.get("use_pct") for d in disks if d.get("mount") == "/"), None)
            return {"server_id": s["id"], "name": s["name"], "ok": True, "ports": len(r.get("ports") or []),
                    "processes": len(r.get("processes") or []), "disks": len(disks), "root_disk_pct": root,
                    "top_proc": (r.get("processes") or [{}])[0].get("comm", "") if r.get("processes") else "",
                    "error": ""}
        except Exception as e:
            return {"server_id": s["id"], "name": s["name"], "ok": False, "ports": 0, "processes": 0, "disks": 0,
                    "root_disk_pct": None, "top_proc": "", "error": str(getattr(e, "detail", e))[:180]}

    items = await asyncio.gather(*(one(s) for s in servers))
    ok_n = sum(1 for x in items if x["ok"])
    db.add_audit(ses["username"], "批量只读巡检", f"{len(servers)} 台服务器", f"成功 {ok_n}/{len(servers)}",
                 client_ip(request))
    return {"items": list(items), "total": len(items), "ok_count": ok_n, "ts": int(time.time())}


@app.post("/api/batch/units/action")
async def api_batch_units_action(body: schemas.BatchUnitsIn, request: Request, ses: dict = Depends(require_csrf_operator)):
    inv_obj = get_inv()
    actions = {it.action for it in body.items}
    if len(actions) != 1:
        raise HTTPException(status_code=400, detail="一次批量操作只能使用同一种动作")
    action = next(iter(actions))
    expected = {"restart": "RESTART", "start": "START", "stop": "STOP"}[action]
    if body.confirm.strip().upper() != expected:
        raise HTTPException(status_code=400, detail=f"需要输入确认词 {expected} 才能执行批量操作")
    prepared = []
    for it in body.items:
        s = inv_obj.server(it.server_id)
        if not s:
            raise HTTPException(status_code=404, detail=f"服务器不存在：{it.server_id}")
        if not sshutil.valid_unit(it.unit):
            raise HTTPException(status_code=400, detail=f"单元名不合法：{it.unit}")
        allowed = {(u["name"], u["scope"]): u for u in inv_obj.all_units(s)}
        meta = allowed.get((it.unit, it.scope))
        if not meta:
            raise HTTPException(status_code=404, detail=f"单元不在管理清单内：{s['name']} / {it.unit}")
        if not meta.get("control", True):
            raise HTTPException(status_code=403, detail=f"单元未开放控制：{s['name']} / {it.unit}")
        prepared.append((s, it))
    sem = asyncio.Semaphore(3)

    async def one(s: dict, it) -> dict:
        async with sem:
            res = await _execute_unit_action(s, it.unit, it.scope, it.action)
        db.add_audit(ses["username"], ACTION_LABEL[it.action], f"{s['name']} / {it.unit}",
                     (f"批量操作：{res['output']}" or f"退出码 {res['rc']}")[:400], client_ip(request), s["id"])
        return {"server_id": s["id"], "server_name": s["name"], "unit": it.unit, "scope": it.scope,
                "action": it.action, **res}

    items = await asyncio.gather(*(one(s, it) for s, it in prepared))
    ok_n = sum(1 for x in items if x["ok"])
    db.add_audit(ses["username"], f"批量{ACTION_LABEL[action]}", f"{len(prepared)} 项白名单操作",
                 f"成功 {ok_n}/{len(prepared)}", client_ip(request))
    return {"items": list(items), "total": len(items), "ok_count": ok_n, "action": action, "ts": int(time.time())}


@app.post("/api/servers/{sid}/stacks/{stack}/action")
async def api_stack_action(sid: str, stack: str, body: schemas.StackActionIn, request: Request,
                           ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    res = await containers.stack_action(s, stack, body.action)
    label = {"start": "启动 Compose 栈", "stop": "停止 Compose 栈", "restart": "重启 Compose 栈"}[body.action]
    db.add_audit(ses["username"], label, f"{s['name']} / {stack}",
                 f"成功 {res['ok_count']}/{res['total']}", client_ip(request), sid)
    return res


@app.post("/api/batch/containers/action")
async def api_batch_containers_action(body: schemas.BatchContainersIn, request: Request,
                                      ses: dict = Depends(require_csrf_operator)):
    actions = {it.action for it in body.items}
    if len(actions) != 1:
        raise HTTPException(status_code=400, detail="一次批量操作只能使用同一种动作")
    action = next(iter(actions))
    expected = {"restart": "RESTART", "start": "START", "stop": "STOP"}[action]
    if body.confirm.strip().upper() != expected:
        raise HTTPException(status_code=400, detail=f"需要输入确认词 {expected} 才能执行批量操作")
    inv_obj = get_inv()
    prepared = []
    for it in body.items:
        s = inv_obj.server(it.server_id)
        if not s:
            raise HTTPException(status_code=404, detail=f"服务器不存在：{it.server_id}")
        if not containers.valid_ref(it.cid):
            raise HTTPException(status_code=400, detail=f"容器标识非法：{it.cid}")
        prepared.append((s, it))
    sem = asyncio.Semaphore(3)

    async def one(s: dict, it) -> dict:
        async with sem:
            try:
                res = await containers.container_action(s, it.cid, it.action)
                item = {"server_id": s["id"], "server_name": s["name"], "cid": it.cid,
                        "name": it.name or it.cid, "action": it.action, "ok": True, "output": res.get("output", "")[:400]}
            except containers.ContainerError as e:
                item = {"server_id": s["id"], "server_name": s["name"], "cid": it.cid,
                        "name": it.name or it.cid, "action": it.action, "ok": False, "error": e.detail}
        db.add_audit(ses["username"], ACTION_LABEL[it.action].replace("服务", "容器"),
                     f"{s['name']} / {item['name']}", ("批量：" + (item.get("output") or item.get("error") or ""))[:400],
                     client_ip(request), s["id"])
        return item

    items = await asyncio.gather(*(one(s, it) for s, it in prepared))
    ok_n = sum(1 for x in items if x["ok"])
    db.add_audit(ses["username"], f"批量{ACTION_LABEL[action].replace('服务', '容器')}",
                 f"{len(prepared)} 个容器", f"成功 {ok_n}/{len(prepared)}", client_ip(request))
    return {"items": list(items), "total": len(items), "ok_count": ok_n, "action": action, "ts": int(time.time())}


@app.post("/api/servers/{sid}/run")
async def api_quick_run(sid: str, body: schemas.QuickRunIn, request: Request,
                        ses: dict = Depends(require_csrf_operator)):
    s = require_server(sid)
    idx = body.index
    quick = s.get("quick_commands") or []
    if not (0 <= idx < len(quick)):
        raise HTTPException(status_code=400, detail="快捷命令不存在")
    qc = quick[idx]
    res = await sshutil.run_script(s, qc["cmd"], timeout=30)
    output = (res.out + ("\n" + res.err if res.err.strip() else "")).strip()
    db.add_audit(ses["username"], "执行快捷命令", f"{s['name']} / {qc.get('label', '快捷命令')}",
                 output[:400], client_ip(request), sid)
    return {"ok": res.rc == 0, "output": output[:8000], "rc": res.rc, "ms": res.ms, "timed_out": res.timed_out}


# ---------------- 凭据库 ----------------

@app.get("/api/vault")
async def api_vault_list(ses: dict = Depends(require_admin)):
    items = vault.list_items()
    cats: list[str] = []
    for it in items:
        if it["category"] not in cats:
            cats.append(it["category"])
    return {"items": items, "categories": cats}


@app.post("/api/vault")
async def api_vault_create(body: schemas.VaultIn, request: Request, ses: dict = Depends(require_csrf_admin)):
    try:
        item_id = vault.create_item(body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    meta = vault.get_meta(item_id) or {}
    db.add_audit(ses["username"], "新增凭据", f"{meta.get('category', '其他')} / {meta.get('title', '')}",
                 "", client_ip(request))
    return {"ok": True, "id": item_id}


@app.put("/api/vault/{item_id}")
async def api_vault_update(item_id: int, body: schemas.VaultIn, request: Request,
                           ses: dict = Depends(require_csrf_admin)):
    try:
        ok = vault.update_item(item_id, body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not ok:
        raise HTTPException(status_code=404, detail="凭据不存在")
    meta = vault.get_meta(item_id) or {}
    db.add_audit(ses["username"], "编辑凭据", f"{meta.get('category', '其他')} / {meta.get('title', '')}",
                 "", client_ip(request))
    return {"ok": True}


@app.delete("/api/vault/{item_id}")
async def api_vault_delete(item_id: int, request: Request, ses: dict = Depends(require_csrf_admin)):
    meta = vault.get_meta(item_id)
    if not meta:
        raise HTTPException(status_code=404, detail="凭据不存在")
    vault.delete_item(item_id)
    db.add_audit(ses["username"], "删除凭据", f"{meta['category']} / {meta['title']}", "", client_ip(request))
    return {"ok": True}


@app.post("/api/vault/{item_id}/reveal")
async def api_vault_reveal(item_id: int, request: Request, ses: dict = Depends(require_csrf_admin)):
    it = vault.reveal(item_id)
    if not it:
        raise HTTPException(status_code=404, detail="凭据不存在")
    db.add_audit(ses["username"], "查看凭据", f"{it['category']} / {it['title']}", "", client_ip(request))
    return it


# ---------------- 设置 ----------------

@app.post("/api/settings/password")
async def api_change_password(body: schemas.PasswordChangeIn, request: Request,
                              ses: dict = Depends(require_csrf)):
    ok, msg = auth.change_password(ses["username"], body.old, body.new)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    db.add_audit(ses["username"], "修改密码", "账号安全", "改密后全部会话失效", client_ip(request))
    resp = JSONResponse({"ok": True, "message": msg, "relogin": True})
    resp.delete_cookie(auth.SESSION_COOKIE, path="/")
    return resp


@app.post("/api/settings/2fa/init")
async def api_2fa_init(request: Request, ses: dict = Depends(require_csrf)):
    if ses["totp_enabled"]:
        raise HTTPException(status_code=400, detail="二次验证已开启")
    secret = auth.new_totp_secret()
    db.kv_set(f"totp_pending:{ses['user_id']}", secret)
    uri = auth.totp_uri(ses["username"], secret, issuer=site_info()["name"])
    qr = segno.make(uri, error="m")
    qr_svg = qr.svg_inline(scale=4, border=2, dark="#0c1a29", light="#fffdf8")
    return {"secret": secret, "uri": uri, "qr_svg": qr_svg}


@app.post("/api/settings/2fa/enable")
async def api_2fa_enable(body: schemas.CodeIn, request: Request, ses: dict = Depends(require_csrf)):
    secret = db.kv_get(f"totp_pending:{ses['user_id']}")
    if not secret:
        raise HTTPException(status_code=400, detail="请先发起绑定")
    if not auth.verify_totp(secret, body.code):
        raise HTTPException(status_code=400, detail="验证码不正确")
    db.ex("UPDATE users SET totp_secret=?, totp_enabled=1 WHERE id=?", (secret, ses["user_id"]))
    db.ex("DELETE FROM kv WHERE key=?", (f"totp_pending:{ses['user_id']}",))
    db.add_audit(ses["username"], "开启二次验证", "账号安全", "", client_ip(request))
    return {"ok": True}


@app.post("/api/settings/2fa/disable")
async def api_2fa_disable(body: schemas.PasswordIn, request: Request, ses: dict = Depends(require_csrf)):
    user = db.q1("SELECT * FROM users WHERE id=?", (ses["user_id"],))
    if not user or not auth.verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="密码不正确")
    db.ex("UPDATE users SET totp_enabled=0, totp_secret=NULL WHERE id=?", (ses["user_id"],))
    db.ex("DELETE FROM kv WHERE key=?", (f"totp_pending:{ses['user_id']}",))
    db.add_audit(ses["username"], "关闭二次验证", "账号安全", "", client_ip(request))
    return {"ok": True}


# ---------------- Web 终端 ----------------

@app.websocket("/api/servers/{sid}/terminal")
async def ws_terminal(websocket: WebSocket, sid: str):
    token = websocket.cookies.get(auth.SESSION_COOKIE)
    ses = auth.get_session(token)
    if not ses:
        await websocket.close(code=4401)
        return
    if (ses.get("role") or "admin") not in ("admin", "operator"):
        await websocket.close(code=4403)
        return
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host", "")
    if origin and urlparse(origin).netloc != host:
        await websocket.close(code=4403)
        return
    server = get_inv().server(sid)
    if not server or not server.get("enabled", True):
        await websocket.close(code=4404)
        return
    await websocket.accept()
    ip = client_ip(websocket)
    db.add_audit(ses["username"], "打开终端", server["name"], "", ip, sid)

    try:
        sess = await sshutil.open_terminal(server, cols=80, rows=24)
    except Exception as e:
        try:
            await websocket.send_text(json.dumps({"type": "data", "data": f"\r\n[无法连接终端] {e}\r\n"}))
            await websocket.close()
        except Exception:
            pass
        return

    decoder = codecs.getincrementaldecoder("utf-8")("replace")

    async def pump_out() -> None:
        while True:
            chunk = await sess.read(65536)
            if not chunk:
                break
            await websocket.send_text(json.dumps({"type": "data", "data": decoder.decode(chunk)}))
        rc = await sess.wait()
        try:
            await websocket.send_text(json.dumps({"type": "exit", "code": rc}))
        except Exception:
            pass

    async def pump_in() -> None:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                continue
            if ses["expires_at"] < time.time():
                try:
                    await websocket.close(code=4401)
                except Exception:
                    pass
                return
            t = msg.get("type")
            if t == "input":
                await sess.write(str(msg.get("data", "")))
            elif t == "resize":
                try:
                    cols = max(10, min(int(msg.get("cols", 80)), 500))
                    rows = max(2, min(int(msg.get("rows", 24)), 200))
                    sess.resize(cols, rows)
                except (TypeError, ValueError):
                    continue

    tasks = [asyncio.create_task(pump_out()), asyncio.create_task(pump_in())]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        for t in done:
            try:
                t.result()
            except (WebSocketDisconnect, asyncio.CancelledError):
                pass
            except Exception:
                pass
        # 先关闭 PTY / SSH 会话，解除读阻塞，再等待被取消的 pump 任务退出
        await sess.close()
        if pending:
            await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True), timeout=3)
    except (WebSocketDisconnect, asyncio.CancelledError, asyncio.TimeoutError):
        pass
    finally:
        await sess.close()
        try:
            await websocket.close()
        except Exception:
            pass

# ---------------- 静态页面 ----------------

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index_page():
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.head("/")
async def index_head():
    return Response(status_code=200, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/status")
@app.get("/status/")
@app.get("/status/{slug}")
async def public_status_page(slug: str = ""):
    return FileResponse(STATIC_DIR / "status.html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.svg")
async def favicon():
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.get("/manifest.webmanifest")
async def manifest_file():
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json",
                        headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
async def service_worker():
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})