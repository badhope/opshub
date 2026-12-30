"""v1.25.0 轻量 Agent、DDNS 与 SLA 统计。"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import time
import db
import inventory as inv_mod

TOKEN_PREFIX = "opshub_agent_"


def token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def create_agent_token(server_id: str, name: str = "") -> tuple[int, str]:
    inv_obj = inv_mod.Inventory()
    if not inv_obj.server(server_id):
        raise ValueError("服务器不存在")
    raw = TOKEN_PREFIX + secrets.token_urlsafe(32)
    tid = db.agent_token_add(token_hash(raw), raw[:22], server_id, (name or server_id)[:80], int(time.time()))
    return tid, raw


def agent_script(site_url: str, server_id: str, token: str, interval: int = 30) -> str:
    return f'''#!/usr/bin/env python3
"""OpsHub 轻量 Agent（单文件标准库，无第三方依赖）。用法：python3 opshub_agent.py"""
import json, os, platform, socket, time, urllib.request
SITE = {site_url!r}
SERVER_ID = {server_id!r}
TOKEN = {token!r}
INTERVAL = {interval}


def read_mem():
    try:
        info = {{}}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0])
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        swap_t = info.get("SwapTotal", 0)
        swap_f = info.get("SwapFree", 0)
        return round((total - avail) * 100.0 / total, 2) if total else None, round((swap_t - swap_f) * 100.0 / swap_t, 2) if swap_t else 0.0
    except Exception:
        return None, None


def read_disk():
    try:
        st = os.statvfs("/")
        used = (st.f_blocks - st.f_bfree) * st.f_frsize
        total = st.f_blocks * st.f_frsize
        return round(used * 100.0 / total, 2) if total else None
    except Exception:
        return None


def collect():
    mem, swap = read_mem()
    load = os.getloadavg()
    data = {{"hostname": socket.gethostname(), "os": platform.platform(), "uptime_s": None, "mem_pct": mem, "swap_pct": swap,
             "disk_pct": read_disk(), "load1": load[0], "load5": load[1], "load15": load[2], "cpu": None,
             "agent_version": "1.0.0"}}
    try:
        data["uptime_s"] = float(open("/proc/uptime").read().split()[0])
    except Exception:
        pass
    try:
        s1 = open("/proc/stat").readline().split()[1:]
        idle1, total1 = int(s1[3]) + int(s1[4]), sum(map(int, s1))
        time.sleep(0.2)
        s2 = open("/proc/stat").readline().split()[1:]
        idle2, total2 = int(s2[3]) + int(s2[4]), sum(map(int, s2))
        if total2 > total1:
            data["cpu"] = round((1 - (idle2 - idle1) / (total2 - total1)) * 100, 2)
    except Exception:
        pass
    return data


def main():
    cache = "/tmp/opshub-agent-queue.jsonl"
    while True:
        payload = json.dumps({{"server_id": SERVER_ID, "ts": int(time.time()), "data": collect()}}).encode()
        req = urllib.request.Request(SITE.rstrip("/") + "/api/agent/report", data=payload,
            headers={{"Content-Type": "application/json", "X-Agent-Token": TOKEN}})
        try:
            urllib.request.urlopen(req, timeout=10).read()
        except Exception:
            with open(cache, "a") as f:
                f.write(payload.decode() + "\\n")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
'''


def list_agents() -> dict:
    tokens = db.agent_tokens()
    reports = {r["server_id"]: r for r in db.agent_reports()}
    out = []
    for t in tokens:
        rep = reports.get(t["server_id"])
        last = int(rep["ts"]) if rep else 0
        out.append({"id": t["id"], "server_id": t["server_id"], "name": t["name"], "prefix": t["prefix"],
                    "revoked": bool(t["revoked"]), "last_report_ts": last,
                    "online": bool(last and time.time() - last < 120),
                    "version": rep.get("version", "") if rep else "", "ip": rep.get("ip", "") if rep else "",
                    "data": rep.get("data") if rep else None})
    return {"agents": out, "ts": int(time.time())}


def report(raw_token: str, remote_ip: str, body: dict) -> dict:
    if not raw_token or not raw_token.startswith(TOKEN_PREFIX):
        return {"ok": False, "error": "令牌缺失或格式错误"}
    row = db.agent_token_by_hash(token_hash(raw_token))
    if not row or row.get("revoked"):
        return {"ok": False, "error": "令牌无效或已吊销"}
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        return {"ok": False, "error": "上报数据格式非法"}
    sid = row["server_id"]
    ts = int(time.time())
    clean = {}
    for k in ("cpu", "mem_pct", "disk_pct", "swap_pct", "load1", "load5", "load15", "uptime_s"):
        v = data.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and -1e12 < float(v) < 1e12:
            clean[k] = float(v)
    db.ex(
        "INSERT OR REPLACE INTO metrics(server_id, ts, cpu, mem_pct, disk_pct, swap_pct, load1, load5, load15, uptime_s, hostname, os) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (sid, ts, clean.get("cpu"), clean.get("mem_pct"), clean.get("disk_pct"), clean.get("swap_pct"),
         clean.get("load1"), clean.get("load5"), clean.get("load15"), clean.get("uptime_s"),
         str(data.get("hostname") or "")[:100], str(data.get("os") or "")[:160]),
    )
    db.agent_report_upsert(sid, ts, str(data.get("agent_version") or "1.0.0")[:20], remote_ip[:80],
                           json_dumps_safe({"hostname": str(data.get("hostname") or "")[:100],
                                            "os": str(data.get("os") or "")[:160],
                                            "load1": data.get("load1"), "cpu": data.get("cpu")}))
    return {"ok": True, "server_id": sid, "ts": ts, "data": clean}


def json_dumps_safe(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False)[:2000]


def sla_summary(days: int = 30) -> dict:
    """基于 service_checks 统计 SLA（24h/7d/30d 与失败次数）。"""
    now = int(time.time())
    out = {"services": [], "generated_ts": now}
    rows = db.q("SELECT service_key, COUNT(*) AS total, COALESCE(SUM(ok),0) AS ok, "
                "MIN(ts) AS first_ts, MAX(ts) AS last_ts FROM service_checks WHERE ts>=? GROUP BY service_key ORDER BY service_key",
                (now - max(1, int(days)) * 86400,))
    for r in rows:
        total, ok = int(r["total"]), int(r["ok"])
        out["services"].append({"service_key": r["service_key"], "checks": total, "ok": ok, "fail": total - ok,
                                "uptime_pct": round(ok * 100.0 / total, 2) if total else None})
    return out


def ddns_update(provider: str, zone: str, record: str, record_type: str, token: str, ip: str = "", dry_run: bool = True) -> dict:
    """生成 DDNS API 更新命令；Cloudflare/DNSPod/Aliyun 统一由调用方提供 secret（来自 vault）。"""
    provider = str(provider or "").lower()
    rec = str(record or "").strip()
    zone = str(zone or "").strip()
    if provider not in ("cloudflare", "dnspod", "aliyun"):
        raise ValueError("DDNS provider 仅支持 cloudflare/dnspod/aliyun")
    if not re.match(r"^[A-Za-z0-9_.-]{1,200}$", rec) or not re.match(r"^[A-Za-z0-9_.-]{1,200}$", zone):
        raise ValueError("记录或域名非法")
    if record_type not in ("A", "AAAA"):
        raise ValueError("record_type 仅支持 A/AAAA")
    ip = str(ip or "").strip()
    if not ip:
        try:
            import urllib.request
            ip = urllib.request.urlopen("https://api.ipify.org", timeout=5).read().decode().strip()
        except Exception:
            ip = ""
    if not re.match(r"^[0-9a-fA-F:.]{2,45}$", ip):
        raise ValueError("无法获取合法公网 IP")
    # 生成可审计的 curl 命令（仅预览；真实执行需要 provider API token 与 zone/record id 配置）
    if provider == "cloudflare":
        cmd = f"curl -fsS -X PUT https://api.cloudflare.com/client/v4/zones/{zone}/dns_records/{rec} -H 'Authorization: Bearer ***' -H 'Content-Type: application/json' --data '{{\"type\":\"{record_type}\",\"name\":\"{rec}\",\"content\":\"{ip}\",\"ttl\":120}}'"
    elif provider == "dnspod":
        cmd = f"curl -fsS -X POST https://dnsapi.cn/Record.Modify -d 'login_token=***&format=json&domain={zone}&record_id={rec}&sub_domain=&record_type={record_type}&value={ip}&record_line=默认'"
    else:
        cmd = f"curl -fsS -X POST https://alidns.aliyuncs.com/ -d 'Action=UpdateDomainRecord&RecordId={rec}&RR=&Type={record_type}&Value={ip}'"
    return {"ok": True, "provider": provider, "record": rec, "type": record_type, "ip": ip, "dry_run": dry_run, "command": cmd}
