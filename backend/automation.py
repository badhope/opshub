"""v1.29.0：资源 ACL、部署变量、Procedure 多步骤、跨服务器批量、DDNS 实际更新。"""
from __future__ import annotations

import asyncio
import json
import re
import time

import httpx

import containers
import db
import diag
import sshutil
import vault

STEP_TYPES = ("refresh", "diagnose", "backup", "unit", "stack", "quick", "wait", "condition")
VAR_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:-]{1,80}$")


def allowed_server_ids(ses: dict, inv) -> set[str] | None:
    """返回 None 表示不限制（管理员或 ACL 关闭）；否则返回该用户可见 server_id 集合。"""
    if not ses or (ses.get("role") or "admin") == "admin" or not db.acl_enabled():
        return None
    username = str(ses.get("username") or "")
    rules = db.acl_for_user(username)
    allowed: set[str] = set()
    for s in inv.servers():
        for r in rules:
            if r.get("server_id") and r["server_id"] == s["id"]:
                allowed.add(s["id"])
            if r.get("tag") and r["tag"] in (s.get("tags") or []):
                allowed.add(s["id"])
    return allowed


def render_vars(scope: str) -> list[str]:
    lines = []
    scopes = ["global"] if scope in ("", "global") else ["global", scope]
    for sc in scopes:
        for v in db.var_list(sc):
            val = v.get("value") or ""
            if v.get("is_secret") and v.get("vault_id"):
                item = vault.reveal(int(v["vault_id"])) or {}
                val = str(item.get("password") or "")
            lines.append(f"{v['key']}={val}")
    return lines


def vars_public() -> list[dict]:
    out = []
    for v in db.var_list():
        out.append({"id": v["id"], "scope": v["scope"], "key": v["key"], "is_secret": bool(v["is_secret"]),
                    "vault_id": v.get("vault_id"), "value": "" if v["is_secret"] else v.get("value", ""),
                    "updated_at": v.get("updated_at")})
    return out


def var_set(scope: str, key: str, value: str, is_secret: bool, username: str) -> dict:
    k = str(key or "").strip()
    if not VAR_KEY_RE.match(k):
        raise ValueError("变量名非法（需字母/下划线开头，字母数字下划线，≤64）")
    sc = str(scope or "global").strip()[:64] or "global"
    if not re.match(r"^[A-Za-z0-9_.-]{1,64}$", sc):
        raise ValueError("scope 非法")
    if is_secret:
        vid = vault.create_item({"category": "部署变量", "title": f"{sc}:{k}", "password": str(value or ""), "note": f"created by {username}"})
        db.var_upsert(sc, k, "", True, vid)
    else:
        db.var_upsert(sc, k, str(value or ""), False, None)
    row = db.var_get(sc, k)
    return {"id": row["id"], "scope": sc, "key": k, "is_secret": bool(is_secret), "vault_id": row.get("vault_id")}


async def run_procedure(coll, proc: dict, username: str = "") -> dict:
    t0 = time.monotonic()
    try:
        steps = json.loads(proc.get("steps_json") or "[]")
    except json.JSONDecodeError:
        steps = []
    lines, ok_all = [], True
    for idx, st in enumerate(steps, 1):
        if not isinstance(st, dict):
            lines.append(f"[{idx}] 非法步骤")
            ok_all = False
            break
        typ = str(st.get("type") or "").lower()
        label = f"[{idx}] {typ}"
        try:
            if typ == "refresh":
                sid = str(st.get("server_id") or "")
                targets = [coll.inv.server(sid)] if sid and coll.inv.server(sid) else list(coll.inv.servers())
                for s in targets:
                    if s:
                        await coll.refresh_server(s["id"])
                lines.append(f"{label}：刷新 {len([s for s in targets if s])} 台")
            elif typ == "diagnose":
                sid = str(st.get("server_id") or "")
                s = coll.inv.server(sid) if sid else (coll.inv.servers()[0] if coll.inv.servers() else None)
                if not s:
                    raise ValueError("服务器不存在")
                r = await diag.inspect(s)
                lines.append(f"{label}：{s['name']} 端口 {len(r.get('ports') or [])} 进程 {len(r.get('processes') or [])}")
            elif typ == "backup":
                p = db.backup_db(force=True)
                lines.append(f"{label}：{p or '备份失败'}")
                if not p:
                    raise ValueError("备份失败")
            elif typ == "unit":
                sid = str(st.get("server_id") or "")
                unit = str(st.get("unit") or "")
                action = str(st.get("action") or "restart")
                if not UNIT_RE.match(unit) or action not in ("start", "stop", "restart"):
                    raise ValueError("unit 步骤参数非法")
                s = coll.inv.server(sid)
                if not s:
                    raise ValueError("服务器不存在")
                res = await sshutil.run_script(s, f"systemctl {action} {unit} 2>&1", timeout=30)
                out = ((res.out or "") + (res.err or "")).strip()[:300]
                lines.append(f"{label}：{unit} {action} rc={res.rc} {out}")
                if res.rc != 0:
                    raise ValueError(f"unit 操作失败 rc={res.rc}")
            elif typ == "stack":
                sid = str(st.get("server_id") or "")
                stack = str(st.get("stack") or "")
                action = str(st.get("action") or "restart")
                s = coll.inv.server(sid)
                if not s:
                    raise ValueError("服务器不存在")
                r = await containers.stack_action(s, stack, action)
                lines.append(f"{label}：{stack} {action} {r.get('ok_count')}/{r.get('total')}")
                if r.get("ok_count") != r.get("total"):
                    raise ValueError("栈操作存在失败项")
            elif typ == "quick":
                sid = str(st.get("server_id") or "")
                cmd = str(st.get("cmd") or "").strip()
                if not cmd or len(cmd) > 500:
                    raise ValueError("quick 命令非法")
                s = coll.inv.server(sid)
                if not s:
                    raise ValueError("服务器不存在")
                res = await sshutil.run_script(s, cmd, timeout=30)
                out = ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()[:600]
                lines.append(f"{label}：rc={res.rc} {out}")
                if res.rc != 0:
                    raise ValueError(f"快捷命令失败 rc={res.rc}")
            elif typ == "wait":
                sec = max(0, min(int(st.get("seconds") or 1), 30))
                await asyncio.sleep(sec)
                lines.append(f"{label}：等待 {sec}s")
            elif typ == "condition":
                if not ok_all or st.get("expect") == "fail":
                    if st.get("expect") == "fail" and ok_all:
                        raise ValueError("条件不满足")
                lines.append(f"{label}：条件通过")
            else:
                raise ValueError(f"不支持的步骤类型：{typ}")
        except Exception as e:
            ok_all = False
            lines.append(f"{label} 失败：{str(e)[:200]}")
            break  # 失败中止后续步骤
    dur = int((time.monotonic() - t0) * 1000)
    ts = int(time.time())
    db.procedure_run_add(int(proc["id"]), ts, ok_all, "\n".join(lines), username, dur)
    db.add_audit(username or "system", "运行 Procedure", proc.get("name") or str(proc["id"]), f"ok={ok_all} 步骤 {len(steps)}", "")
    return {"ok": ok_all, "procedure_id": proc["id"], "name": proc.get("name", ""), "detail": "\n".join(lines), "duration_ms": dur, "ts": ts}


async def batch_resources(coll, body: dict, username: str) -> dict:
    action = str(body.get("action") or "").lower()
    if action not in ("start", "stop", "restart"):
        raise ValueError("action 仅支持 start/stop/restart")
    confirm = str(body.get("confirm") or "").strip().upper()
    if confirm != action.upper():
        raise ValueError(f"需要输入确认词 {action.upper()}")
    inv = coll.inv
    selected = []
    ids = body.get("server_ids") or []
    tags = body.get("tags") or []
    for s in inv.servers():
        if (not ids and not tags) or s["id"] in ids or (set(tags) & set(s.get("tags") or [])):
            selected.append(s)
    stacks = [str(x) for x in (body.get("stacks") or []) if str(x).strip()]
    units = [str(x) for x in (body.get("units") or []) if str(x).strip()]
    if not stacks and not units:
        raise ValueError("需要指定 stacks 或 units")
    for u in units:
        if not UNIT_RE.match(u):
            raise ValueError(f"单元名非法：{u[:40]}")
    items = []
    for s in selected:
        for stack in stacks:
            try:
                r = await containers.stack_action(s, stack, action)
                items.append({"server_id": s["id"], "server_name": s["name"], "kind": "stack", "name": stack,
                              "ok": r.get("ok_count") == r.get("total"), "detail": f"{r.get('ok_count')}/{r.get('total')}"})
            except Exception as e:
                items.append({"server_id": s["id"], "server_name": s["name"], "kind": "stack", "name": stack, "ok": False, "detail": str(e)[:200]})
        if units:
            script = "; ".join(f"systemctl {action} {u}" for u in units)
            try:
                res = await sshutil.run_script(s, script + " 2>&1", timeout=60)
                out = ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()[:500]
                for u in units:
                    items.append({"server_id": s["id"], "server_name": s["name"], "kind": "unit", "name": u,
                                  "ok": res.rc == 0, "detail": out})
            except Exception as e:
                for u in units:
                    items.append({"server_id": s["id"], "server_name": s["name"], "kind": "unit", "name": u, "ok": False, "detail": str(e)[:200]})
        for it in [x for x in items if x["server_id"] == s["id"]]:
            db.add_audit(username, f"批量资源{action}", f"{s['name']} / {it['kind']} {it['name']}", it["detail"][:200], "", s["id"])
    ok_n = sum(1 for x in items if x["ok"])
    return {"ok": ok_n == len(items), "action": action, "total": len(items), "ok_count": ok_n, "items": items, "ts": int(time.time())}


async def ddns_apply(record: dict, item: dict | None, ip_override: str = "") -> dict:
    """实际调用 Cloudflare/DNSPod API 更新 A/AAAA 记录；Aliyun 仅返回预览命令。凭据只从 vault 读取。"""
    provider = str(record.get("provider") or "").lower()
    zone = str(record.get("zone") or "").strip()
    rec = str(record.get("record") or "").strip()
    rtype = str(record.get("record_type") or "A")
    sub = str(record.get("sub_domain") or "").strip()
    ip = str(ip_override or "").strip()
    if not ip:
        try:
            async with httpx.AsyncClient(timeout=6.0) as cl:
                ip = (await cl.get("https://api.ipify.org")).text.strip()
        except Exception:
            ip = ""
    if not re.match(r"^[0-9a-fA-F:.]{2,45}$", ip):
        return {"ok": False, "ip": ip, "error": "无法获取合法公网 IP"}
    if not item:
        return {"ok": False, "ip": ip, "error": "凭据不存在"}
    secret = str(item.get("password") or "")
    if provider == "cloudflare":
        if not secret:
            return {"ok": False, "ip": ip, "error": "Cloudflare API Token 为空"}
        url = f"https://api.cloudflare.com/client/v4/zones/{zone}/dns_records/{rec}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as cl:
                r = await cl.put(url, headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
                                 json={"type": rtype, "name": sub or rec, "content": ip, "ttl": 120})
            ok = r.status_code < 400 and bool((r.json() if r.content else {}).get("success", True))
            detail = "updated" if ok else f"HTTP {r.status_code}: {r.text[:200]}"
            return {"ok": ok, "ip": ip, "detail": detail, "error": "" if ok else detail}
        except Exception as e:
            return {"ok": False, "ip": ip, "error": f"{type(e).__name__}: {str(e)[:160]}"}
    if provider == "dnspod":
        if not item.get("username") and not secret:
            return {"ok": False, "ip": ip, "error": "DNSPod 凭据为空（password 填 ID,Token）"}
        token = str(item.get("username") or "") + "," + secret if item.get("username") and "," not in secret else secret
        data = {"login_token": token, "format": "json", "domain": zone, "record_id": rec, "sub_domain": sub,
                "record_type": rtype, "value": ip, "record_line": "默认"}
        try:
            async with httpx.AsyncClient(timeout=15.0) as cl:
                r = await cl.post("https://dnsapi.cn/Record.Modify", data=data)
            body = r.json() if r.content else {}
            ok = r.status_code < 400 and str((body.get("status") or {}).get("code")) == "1"
            detail = "updated" if ok else f"HTTP {r.status_code}: {(body.get('status') or {}).get('message') or r.text[:160]}"
            return {"ok": ok, "ip": ip, "detail": detail, "error": "" if ok else detail}
        except Exception as e:
            return {"ok": False, "ip": ip, "error": f"{type(e).__name__}: {str(e)[:160]}"}
    if provider == "aliyun":
        return {"ok": False, "ip": ip, "error": "Aliyun 实际写入需签名，当前仅支持 DDNS 预览命令"}
    return {"ok": False, "ip": ip, "error": "不支持的 DDNS provider"}
