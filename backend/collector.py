"""后台采集器：服务器指标（SSH）、服务健康检查（HTTP）、证书到期检查。"""
from __future__ import annotations

import asyncio
import json
import logging
import socket
import ssl
import time

import httpx

import db
import facts
import inventory
import metrics
import notify
import sshutil

METRICS_INTERVAL = 20
HEALTH_INTERVAL = 40
CERT_INTERVAL = 6 * 3600
CLEANUP_INTERVAL = 6 * 3600
FACTS_INTERVAL = 6 * 3600
TASK_INTERVAL = 30
SERVER_FAIL_THRESHOLD = 2   # 连续采集失败达到该次数才判定离线，过滤瞬时抖动
SERVER_OK_THRESHOLD = 2     # 离线后连续成功达到该次数才恢复在线
logger = logging.getLogger("opshub.collector")
METRIC_LABELS = {"cpu": "CPU 使用率", "mem_pct": "内存使用率", "disk_pct": "磁盘使用率",
                 "swap_pct": "Swap 使用率", "load1": "1 分钟平均负载", "load5": "5 分钟平均负载",
                 "load15": "15 分钟平均负载", "net_rx_bps": "网络下行速率", "net_tx_bps": "网络上行速率"}


def fmt_metric_value(metric: str, val: float, unit: str = "") -> str:
    if metric in ("net_rx_bps", "net_tx_bps"):
        if val >= 1024 * 1024:
            return f"{val / 1024 / 1024:.1f} MB/s"
        if val >= 1024:
            return f"{val / 1024:.1f} KB/s"
        return f"{val:.0f} B/s"
    return f"{val:.1f}{unit}"


class Collector:
    def __init__(self, inv: inventory.Inventory):
        self.inv = inv
        self.online: dict[str, bool] = {}
        self.last_error: dict[str, str] = {}
        self.latest: dict[str, dict] = {}
        self.health: dict[str, dict] = {}
        self.certs: dict[str, dict] = {}
        self.facts: dict[str, dict] = {}
        self.alert_states: dict[tuple[str, str], dict] = {}
        self._fail_streak: dict[str, int] = {}
        self._ok_streak: dict[str, int] = {}
        self._client: httpx.AsyncClient | None = None
        self._tasks: list[asyncio.Task] = []
        self._notify_tasks: set[asyncio.Task] = set()
        self._task_running: set[str] = set()
        self._load_persisted()

    # ---------- 启动时恢复上一轮状态 ----------
    def _load_persisted(self) -> None:
        for kv_row in db.q("SELECT key, value FROM kv WHERE key LIKE 'online:%'"):
            self.online[kv_row["key"].split(":", 1)[1]] = kv_row["value"] == "1"
        for s in self.inv.servers():
            latest_row = db.q1("SELECT * FROM metrics WHERE server_id=? ORDER BY ts DESC LIMIT 1", (s["id"],))
            if latest_row is not None:
                self.latest[s["id"]] = latest_row
        for srv, svc in self.inv.services():
            key = self.inv.service_key(srv["id"], svc["id"])
            check_row = db.q1("SELECT * FROM service_checks WHERE service_key=? ORDER BY ts DESC LIMIT 1", (key,))
            if check_row is not None:
                self.health[key] = {
                    "ok": bool(check_row["ok"]), "status_code": check_row["status_code"],
                    "latency_ms": check_row["latency_ms"], "detail": check_row["detail"], "ts": check_row["ts"],
                }
        raw = db.kv_get("certs")
        if raw:
            try:
                certs = json.loads(raw)
                if isinstance(certs, dict):
                    self.certs = certs
            except Exception:
                pass
        for row in db.q("SELECT * FROM alert_state"):
            self.alert_states[(row["rule_id"], row["server_id"])] = dict(row)
        self.facts = db.facts_all()

    # ---------- 事件（带短窗口去重，避免重启/抖动刷屏） ----------
    def _record_incident(self, level: str, kind: str, message: str, ts: int,
                         server_id: str | None, service_key: str | None, dedupe_key: str | None,
                         rule_id: str | None = None, threshold: float | None = None,
                         unit: str = "", value: float | None = None, title: str | None = None) -> None:
        if kind == "server_down":
            db.incident_open("server", f"server:{server_id}", title or message, level, server_id=server_id,
                             detail=message, ts=ts)
        elif kind == "server_up":
            db.incident_resolve(f"server:{server_id}", ts, detail=message)
        elif kind == "service_down":
            db.incident_open("service", f"service:{service_key}", title or message, level, server_id=server_id,
                             service_key=service_key, detail=message, ts=ts)
        elif kind == "service_up":
            db.incident_resolve(f"service:{service_key}", ts, detail=message)
        elif kind == "resource_alert":
            key = dedupe_key or f"resource:{rule_id}:{server_id}"
            db.incident_open("resource", key, title or message, level, server_id=server_id, rule_id=rule_id,
                             detail=message, threshold=threshold, unit=unit, value=value, ts=ts)
        elif kind == "resource_recovered":
            key = dedupe_key or f"resource:{rule_id}:{server_id}"
            db.incident_resolve(key, ts, detail=message)
        elif kind == "cert_expiring":
            key = dedupe_key or f"cert:{server_id or 'unknown'}"
            db.incident_open("cert", key, title or message, level, server_id=server_id, detail=message,
                             threshold=threshold, unit=unit, value=value, ts=ts)

    def emit(self, level: str, kind: str, message: str, server_id: str | None = None,
             service_key: str | None = None, dedupe: int = 600, rule_id: str | None = None,
             threshold: float | None = None, unit: str = "", value: float | None = None,
             dedupe_key: str | None = None, incident_title: str | None = None) -> None:
        ts = int(time.time())
        self._record_incident(level, kind, message, ts, server_id, service_key, dedupe_key,
                              rule_id=rule_id, threshold=threshold, unit=unit, value=value, title=incident_title)
        row = db.q1(
            "SELECT id FROM events WHERE kind=? AND COALESCE(server_id,'')=? AND COALESCE(service_key,'')=? "
            "AND message=? AND ts > ?",
            (kind, server_id or "", service_key or "", message, ts - dedupe),
        )
        if row:
            return
        event = {"ts": ts, "level": level, "kind": kind, "message": message,
                 "server_id": server_id, "service_key": service_key}
        db.add_event(level, kind, message, server_id=server_id, service_key=service_key, ts=ts)
        self._dispatch_notifications(event)

    def _dispatch_notifications(self, event: dict) -> None:
        if self._client is None:
            return
        ts = int(event.get("ts") or time.time())
        if self.inv.active_maintenance(ts, event.get("server_id"), event.get("service_key"), event.get("kind")):
            logger.info("notification suppressed by maintenance: %s %s", event.get("kind"), event.get("message"))
            return
        if self.inv.quiet_hours_active(ts, event.get("level")):
            logger.info("notification suppressed by quiet_hours: %s %s", event.get("kind"), event.get("message"))
            return
        hooks = notify.matching_hooks(self.inv.data, event["kind"])
        if not hooks:
            return
        site_name = (self.inv.data.get("site") or {}).get("name", "OpsHub")
        payload = notify.build_payload(site_name, event)
        for hook in hooks:
            task = asyncio.create_task(notify.send_webhook(self._client, hook, payload))
            self._notify_tasks.add(task)
            task.add_done_callback(self._notify_tasks.discard)

    # ---------- 服务器指标 ----------
    async def collect_server(self, server: dict) -> None:
        sid = server["id"]
        script = metrics.build_metrics_script(self.inv, server)
        res = await sshutil.run_script(server, script, timeout=18)
        now = int(time.time())
        if res.rc != 0 or res.timed_out:
            if res.timed_out:
                err = "采集超时"
            else:
                lines = [x.strip() for x in (res.err or res.out or "").splitlines() if x.strip()]
                err = (lines[-1] if lines else f"ssh 退出码 {res.rc}")[:180]
            self._record_failure(server, err)
            return
        data = metrics.parse_metrics(res.out)
        if data["cpu"] is None or data["mem_pct"] is None or data["disk_pct"] is None:
            self._record_failure(server, "指标解析失败")
            return
        data["ts"] = now
        data["latency_ms"] = res.ms
        data["server_id"] = sid
        rx_bps, tx_bps = metrics.compute_rates(self.latest.get(sid), data, now)
        data["net_rx_bps"] = rx_bps
        data["net_tx_bps"] = tx_bps
        db.ex(
            "INSERT OR REPLACE INTO metrics(server_id, ts, cpu, mem_pct, mem_total_kb, mem_used_kb, disk_pct, "
            "disk_total_kb, disk_used_kb, load1, load5, load15, uptime_s, latency_ms, hostname, os, kernel, cores, "
            "swap_pct, net_rx_bytes, net_tx_bytes, net_rx_bps, net_tx_bps) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, now, data["cpu"], data["mem_pct"], data["mem_total_kb"], data["mem_used_kb"], data["disk_pct"],
             data["disk_total_kb"], data["disk_used_kb"], data["load1"], data["load5"], data["load15"],
             data["uptime_s"], data["latency_ms"], data["hostname"], data["os"], data["kernel"], data["cores"],
             data.get("swap_pct"), data.get("net_rx_bytes"), data.get("net_tx_bytes"), rx_bps, tx_bps),
        )
        for u in data["units"]:
            db.ex(
                "INSERT INTO unit_states(server_id, unit, scope, state, ts) VALUES(?,?,?,?,?) "
                "ON CONFLICT(server_id, unit, scope) DO UPDATE SET state=excluded.state, ts=excluded.ts",
                (sid, u["name"], u["scope"], u["state"], now),
            )
        self.latest[sid] = data
        self._record_success(server)
        self.evaluate_alerts(server, data)

    def _record_failure(self, server: dict, err: str) -> None:
        """失败防抖：连续失败达到阈值才置为离线，避免临时超时造成上下线刷屏。"""
        sid = server["id"]
        self.last_error[sid] = err
        self._ok_streak[sid] = 0
        streak = self._fail_streak.get(sid, 0) + 1
        self._fail_streak[sid] = streak
        prev = self.online.get(sid)
        if prev is False:
            return
        if streak >= SERVER_FAIL_THRESHOLD:
            self._set_online(server, False, err)

    def _record_success(self, server: dict) -> None:
        sid = server["id"]
        self._fail_streak[sid] = 0
        prev = self.online.get(sid)
        if prev is False:
            streak = self._ok_streak.get(sid, 0) + 1
            self._ok_streak[sid] = streak
            if streak >= SERVER_OK_THRESHOLD:
                self._set_online(server, True, "")
        else:
            self._ok_streak[sid] = 1
            self._set_online(server, True, "")

    def _save_alert_state(self, st: dict) -> None:
        db.ex(
            "INSERT INTO alert_state(rule_id, server_id, active, above_since, active_since, last_value, last_ts) "
            "VALUES(?,?,?,?,?,?,?) ON CONFLICT(rule_id, server_id) DO UPDATE SET active=excluded.active, "
            "above_since=excluded.above_since, active_since=excluded.active_since, last_value=excluded.last_value, last_ts=excluded.last_ts",
            (st["rule_id"], st["server_id"], int(st["active"] or 0), st["above_since"], st["active_since"], st["last_value"], st["last_ts"]),
        )

    def evaluate_alerts(self, server: dict, data: dict) -> None:
        """按 inventory.alert 规则评估资源阈值，持续超阈值才告警，回落才恢复。"""
        sid = server["id"]
        now = int(time.time())
        for rule in self.inv.alert_rules():
            servers = rule.get("servers") or ["*"]
            if "*" not in servers and sid not in servers:
                continue
            metric = rule["metric"]
            val = data.get(metric)
            if val is None:
                continue
            threshold = float(rule["threshold"])
            sustain = int(rule.get("sustain", 120))
            label = rule.get("label") or METRIC_LABELS.get(metric, metric)
            unit = "%" if metric in ("cpu", "mem_pct", "disk_pct", "swap_pct") else ""
            val_txt = fmt_metric_value(metric, float(val), unit)
            thr_txt = fmt_metric_value(metric, threshold, unit)
            key = (rule["id"], sid)
            st = dict(self.alert_states.get(key) or {"rule_id": rule["id"], "server_id": sid, "active": 0,
                                                     "above_since": None, "active_since": None, "last_value": None, "last_ts": None})
            if val >= threshold:
                if not st["active"]:
                    if st["above_since"] is None:
                        st["above_since"] = now
                    held = now - int(st["above_since"])
                    if sustain <= 0 or held >= sustain:
                        st["active"] = 1
                        st["active_since"] = now
                        self.emit(str(rule.get("level") or "warning"), "resource_alert",
                                  f"资源告警：{server['name']} {label} {val_txt}（阈值 {thr_txt}，持续 {max(0, held)} 秒）",
                                  server_id=sid, dedupe=300, rule_id=rule["id"], threshold=threshold, unit=unit,
                                  value=round(float(val), 2), incident_title=f"{server['name']} · {label}")
            else:
                if st["active"]:
                    st["active"] = 0
                    st["above_since"] = None
                    st["active_since"] = None
                    self.emit("info", "resource_recovered",
                              f"资源恢复：{server['name']} {label} 回落至 {val_txt}（阈值 {thr_txt}）",
                              server_id=sid, dedupe=300, rule_id=rule["id"], threshold=threshold, unit=unit,
                              value=round(float(val), 2))
                else:
                    st["above_since"] = None
            st["last_value"] = round(float(val), 2)
            st["last_ts"] = now
            self.alert_states[key] = st
            self._save_alert_state(st)

    def _set_online(self, server: dict, ok: bool, err: str) -> None:
        sid = server["id"]
        prev = self.online.get(sid)
        self.online[sid] = ok
        self.last_error[sid] = err
        if prev != ok:
            db.kv_set(f"online:{sid}", "1" if ok else "0")
        if prev is True and not ok:
            self.emit("critical", "server_down", f"服务器失联：{server['name']}（{err}）", server_id=sid)
        elif prev is False and ok:
            self.emit("info", "server_up", f"服务器恢复在线：{server['name']}", server_id=sid)
        elif prev is None and not ok:
            self.emit("critical", "server_down", f"服务器失联：{server['name']}（{err}）", server_id=sid)

    async def collect_servers(self) -> None:
        servers = self.inv.servers()
        results = await asyncio.gather(*(self.collect_server(s) for s in servers), return_exceptions=True)
        for s, r in zip(servers, results):
            if isinstance(r, Exception):
                self._record_failure(s, f"采集异常：{type(r).__name__}")

    async def refresh_server(self, sid: str) -> None:
        server = self.inv.server(sid)
        if server:
            await self.collect_server(server)
            for srv, svc in self.inv.services():
                if srv["id"] == sid and inventory.is_monitored(svc):
                    await self.check_service(server, svc)

    # ---------- 服务健康检查（HTTP 高级 / TCP / Ping / DNS / Push 心跳） ----------
    async def _probe_http(self, svc: dict) -> tuple[bool, int | None, int, str]:
        assert self._client is not None
        t0 = time.monotonic()
        code = None
        detail = ""
        ok = False
        url = svc.get("health_url") or ""
        method = str(svc.get("method") or "GET").upper()
        headers = svc.get("headers") or {}
        body = svc.get("body") or ""
        try:
            r = await self._client.request(method, url, headers=headers or None,
                                           content=body.encode("utf-8") if body else None, timeout=8.0)
            ms = int((time.monotonic() - t0) * 1000)
            code = r.status_code
            codes = svc.get("expect_status") or list(range(200, 400))
            ok = code in codes
            detail = f"HTTP {code}"
            needle = svc.get("expect_contains")
            if ok and needle and needle not in r.text[:65536]:
                ok = False
                detail = f"HTTP {code}，返回内容不匹配"
            ej = svc.get("expect_json") or {}
            if ok and ej:
                try:
                    obj = r.json()
                except Exception:
                    ok = False
                    detail = f"HTTP {code}，响应不是 JSON"
                else:
                    for path, expected in ej.items():
                        val: object = obj
                        for part in str(path).split("."):
                            if isinstance(val, dict):
                                val = val.get(part)
                            elif isinstance(val, list) and part.isdigit() and int(part) < len(val):
                                val = val[int(part)]
                            else:
                                val = None
                                break
                        if str(val) != str(expected):
                            ok = False
                            detail = f"HTTP {code}，JSON {path} 不匹配（{val!r}）"
                            break
        except httpx.TimeoutException:
            ms = int((time.monotonic() - t0) * 1000)
            detail = "请求超时"
        except Exception as e:
            ms = int((time.monotonic() - t0) * 1000)
            detail = f"{type(e).__name__}: {str(e)[:100]}"
        return ok, code, ms, detail

    async def _probe_tcp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 0)
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=5.0)
            ms = int((time.monotonic() - t0) * 1000)
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            return True, None, ms, f"TCP {host}:{port} 连接成功"
        except asyncio.TimeoutError:
            return False, None, int((time.monotonic() - t0) * 1000), "TCP 连接超时"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"TCP 连接失败：{type(e).__name__}"

    async def _probe_ping(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host = str(svc.get("target_host") or "")
        t0 = time.monotonic()
        try:
            proc = await asyncio.create_subprocess_exec(
                "ping", "-c", "1", "-W", "2", host,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                await asyncio.wait_for(proc.communicate(), timeout=4.0)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except Exception:
                    pass
                return False, None, int((time.monotonic() - t0) * 1000), "ICMP 超时"
            ms = int((time.monotonic() - t0) * 1000)
            ok = proc.returncode == 0
            return ok, None, ms, "ICMP 可达" if ok else "ICMP 不可达"
        except FileNotFoundError:
            return False, None, int((time.monotonic() - t0) * 1000), "系统未安装 ping 命令"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"ICMP 失败：{type(e).__name__}"

    async def _probe_dns(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host = str(svc.get("target_host") or "")
        record = str(svc.get("record") or "A").upper()
        family = socket.AF_INET6 if record == "AAAA" else socket.AF_INET
        t0 = time.monotonic()
        try:
            loop = asyncio.get_running_loop()
            infos = await asyncio.wait_for(loop.getaddrinfo(host, None, family=family, type=socket.SOCK_STREAM), timeout=5.0)
            ms = int((time.monotonic() - t0) * 1000)
            addrs = sorted({str(info[4][0]) for info in infos})
            needle = str(svc.get("expect_contains") or "").strip()
            ok = bool(addrs) and (not needle or any(needle in a for a in addrs))
            detail = f"{record} 解析：" + ", ".join(addrs[:3]) if addrs else "DNS 无记录"
            if addrs and needle and not ok:
                detail += f"（未包含 {needle}）"
            return ok, None, ms, detail
        except asyncio.TimeoutError:
            return False, None, int((time.monotonic() - t0) * 1000), "DNS 解析超时"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"DNS 解析失败：{type(e).__name__}"

    async def _probe_service(self, server: dict, svc: dict) -> tuple[bool, int | None, int, str]:
        kind = str(svc.get("type") or "http")
        if kind == "http":
            return await self._probe_http(svc)
        if kind == "tcp":
            return await self._probe_tcp(svc)
        if kind == "ping":
            return await self._probe_ping(svc)
        if kind == "dns":
            return await self._probe_dns(svc)
        return False, None, 0, f"不支持的监控类型：{kind}"

    def record_push(self, server: dict, svc: dict) -> dict:
        """接收外部 Push 心跳：立即记录成功并恢复事件，后续超过 grace_minutes 无心跳由检查器判离线。"""
        key = self.inv.service_key(server["id"], svc["id"])
        now = int(time.time())
        prev = self.health.get(key)
        db.kv_set(f"push_ts:{key}", str(now))
        h = {"ok": True, "status_code": None, "latency_ms": 0, "detail": "收到心跳推送", "ts": now}
        self.health[key] = h
        db.ex(
            "INSERT OR REPLACE INTO service_checks(service_key, ts, ok, status_code, latency_ms, detail) VALUES(?,?,?,?,?,?)",
            (key, now, 1, None, 0, "收到心跳推送"),
        )
        if prev is not None and not prev.get("ok"):
            self.emit("info", "service_up", f"服务恢复：{svc['name']}", server_id=server["id"], service_key=key)
        return h

    def _record_service_result(self, server: dict, svc: dict, key: str, ok: bool, code: int | None,
                               ms: int, detail: str) -> None:
        now = int(time.time())
        prev = self.health.get(key)
        self.health[key] = {"ok": ok, "status_code": code, "latency_ms": ms, "detail": detail, "ts": now}
        db.ex(
            "INSERT OR REPLACE INTO service_checks(service_key, ts, ok, status_code, latency_ms, detail) VALUES(?,?,?,?,?,?)",
            (key, now, 1 if ok else 0, code, ms, detail),
        )
        if prev is not None and prev["ok"] and not ok:
            self.emit("critical", "service_down", f"服务异常：{svc['name']}（{detail}）", server_id=server["id"],
                      service_key=key)
        elif prev is not None and not prev["ok"] and ok:
            self.emit("info", "service_up", f"服务恢复：{svc['name']}", server_id=server["id"], service_key=key)
        elif prev is None and not ok:
            self.emit("critical", "service_down", f"服务异常：{svc['name']}（{detail}）", server_id=server["id"],
                      service_key=key)

    async def check_service(self, server: dict, svc: dict) -> None:
        key = self.inv.service_key(server["id"], svc["id"])
        if str(svc.get("type") or "http") == "push":
            now = int(time.time())
            last = int(db.kv_get(f"push_ts:{key}", "0") or 0)
            grace_min = max(1, min(1440, int(svc.get("grace_minutes") or 5)))
            if not last:
                ok, detail = False, "尚未收到心跳推送"
            elif now - last > grace_min * 60:
                ok, detail = False, f"超过 {grace_min} 分钟未收到心跳"
            else:
                ok, detail = True, "收到心跳"
            self._record_service_result(server, svc, key, ok, None, 0, detail)
            return
        retries = max(0, min(5, int(svc.get("retries", 1))))
        ok, code, ms, detail = False, None, 0, ""
        for attempt in range(retries + 1):
            ok, code, ms, detail = await self._probe_service(server, svc)
            if ok or attempt >= retries:
                break
            await asyncio.sleep(0.6)
        self._record_service_result(server, svc, key, ok, code, ms, detail)

    async def check_health(self) -> None:
        if self._client is None:
            return
        pairs = [(s, svc) for s, svc in self.inv.services() if inventory.is_monitored(svc)]
        await asyncio.gather(*(self.check_service(s, svc) for s, svc in pairs), return_exceptions=True)

    # ---------- 证书 ----------
    @staticmethod
    def _fetch_cert(host: str) -> dict:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
        if not cert:
            raise ValueError("empty peer certificate")
        not_after_raw = str(cert["notAfter"])
        not_after = ssl.cert_time_to_seconds(not_after_raw)
        return {"host": host, "not_after_ts": int(not_after), "not_after": not_after_raw,
                "days_left": int((not_after - time.time()) // 86400), "ok": True, "error": ""}

    async def _fetch_cert_info(self, host: str) -> dict:
        try:
            return await asyncio.to_thread(self._fetch_cert, host)
        except Exception as e:
            return {"host": host, "not_after_ts": None, "not_after": "", "days_left": None, "ok": False,
                    "error": f"{type(e).__name__}: {str(e)[:80]}"}

    async def check_certs(self) -> None:
        hosts = self.inv.cert_hosts()
        if not hosts:
            return
        infos = await asyncio.gather(*(self._fetch_cert_info(h) for h in hosts))
        for host, info in zip(hosts, infos):
            self.certs[host] = info
            if info["ok"] and info["days_left"] is not None and info["days_left"] < 14:
                self.emit("warning", "cert_expiring",
                          f"证书即将到期：{host}（剩余 {info['days_left']} 天）", dedupe=12 * 3600,
                          dedupe_key=f"cert:{host}", threshold=14, unit="天", value=info["days_left"],
                          incident_title=f"证书即将到期：{host}")
            elif info["ok"] and info["days_left"] is not None and info["days_left"] >= 14:
                db.incident_resolve(f"cert:{host}", detail=f"证书已续期/有效期恢复：{host}（剩余 {info['days_left']} 天）")
        db.kv_set("certs", json.dumps(self.certs, ensure_ascii=False))

    # ---------- 后台循环 ----------
    async def _metrics_loop(self) -> None:
        while True:
            try:
                await self.collect_servers()
            except Exception as e:
                logger.warning("metrics loop: %s", e)
            await asyncio.sleep(METRICS_INTERVAL)

    async def _health_loop(self) -> None:
        while True:
            try:
                await self.check_health()
            except Exception as e:
                logger.warning("health loop: %s", e)
            await asyncio.sleep(HEALTH_INTERVAL)

    async def _cert_loop(self) -> None:
        while True:
            try:
                await self.check_certs()
            except Exception as e:
                logger.warning("cert loop: %s", e)
            await asyncio.sleep(CERT_INTERVAL)

    async def _cleanup_loop(self) -> None:
        while True:
            try:
                db.cleanup_old()
                db.backup_db()
            except Exception as e:
                logger.warning("cleanup loop: %s", e)
            await asyncio.sleep(CLEANUP_INTERVAL)

    # ---------- 服务器事实（待更新软件包 / 重启提醒） ----------
    def _emit_fact_alerts(self, server: dict, old: dict, new: dict) -> None:
        """软件包更新与重启提醒：进入状态时发一次事件，解除后自动闭环。"""
        sid, name = server["id"], server["name"]
        was_reboot = bool(old.get("reboot_required")) if old else False
        now_reboot = bool(new.get("reboot_required"))
        if now_reboot and not was_reboot:
            self.emit("warning", "resource_alert", f"服务器提醒：{name} 需要重启以完成系统更新",
                      server_id=sid, dedupe=43200, rule_id="fact-reboot", dedupe_key=f"fact:reboot:{sid}",
                      value=1, incident_title=f"{name} · 需要重启")
        elif was_reboot and not now_reboot:
            self.emit("info", "resource_recovered", f"重启提醒解除：{name} 已不再需要重启",
                      server_id=sid, dedupe=300, rule_id="fact-reboot", dedupe_key=f"fact:reboot:{sid}", value=0)
        old_n = old.get("pending_updates") if old else None
        new_n = new.get("pending_updates")
        if new_n is None:
            return
        if old_n == 0 and new_n > 0:
            self.emit("warning", "resource_alert", f"更新提醒：{name} 有 {new_n} 个可更新软件包（{new.get('pkg_manager') or '未知包管理器'}）",
                      server_id=sid, dedupe=43200, rule_id="fact-updates", dedupe_key=f"fact:updates:{sid}",
                      value=float(new_n), unit="个", incident_title=f"{name} · 可更新软件包")
        elif old_n is not None and old_n > 0 and new_n == 0:
            self.emit("info", "resource_recovered", f"更新提醒解除：{name} 的待更新软件包已清零",
                      server_id=sid, dedupe=300, rule_id="fact-updates", dedupe_key=f"fact:updates:{sid}", value=0)
        elif old_n is not None and old_n > 0 and new_n > old_n:
            # 待更新数量增加时刷新当前告警的数值，不重复发通知
            self._record_incident("warning", "resource_alert", f"更新提醒：{name} 有 {new_n} 个可更新软件包（{new.get('pkg_manager') or '未知包管理器'}）",
                                  int(time.time()), sid, None, f"fact:updates:{sid}", rule_id="fact-updates",
                                  unit="个", value=float(new_n), title=f"{name} · 可更新软件包")

    async def check_facts(self) -> None:
        servers = self.inv.servers()
        async def one(s: dict) -> None:
            old = dict(self.facts.get(s["id"]) or {})
            try:
                data = await facts.inspect(s)
                db.facts_set(s["id"], data["ts"], data.get("pending_updates"), bool(data.get("reboot_required")),
                             data.get("pkg_manager", ""), data.get("error", ""))
                self.facts[s["id"]] = dict(data, server_id=s["id"])
                self._emit_fact_alerts(s, old, data)
            except Exception as e:
                now = int(time.time())
                old = self.facts.get(s["id"]) or {}
                db.facts_set(s["id"], now, old.get("pending_updates"), bool(old.get("reboot_required")),
                             old.get("pkg_manager", ""), str(getattr(e, "detail", e))[:200])
                self.facts[s["id"]] = dict(old, ts=now, error=str(getattr(e, "detail", e))[:200])
        await asyncio.gather(*(one(s) for s in servers), return_exceptions=True)

    async def _facts_loop(self) -> None:
        while True:
            try:
                await self.check_facts()
            except Exception as e:
                logger.warning("facts loop: %s", e)
            await asyncio.sleep(FACTS_INTERVAL)

    # ---------- 定时巡检 / 备份任务中心 ----------
    async def _task_loop(self) -> None:
        while True:
            try:
                await self.run_due_tasks()
            except Exception as e:
                logger.warning("task loop: %s", e)
            await asyncio.sleep(TASK_INTERVAL)

    async def run_due_tasks(self, now: int | None = None) -> None:
        now = int(time.time()) if now is None else int(now)
        states = db.task_state_all()
        for task in self.inv.task_rules():
            tid = task["id"]
            st = states.get(tid)
            if not st:
                # 首次登记只写基线，不立即执行；等一个周期或在任务中心手动执行
                db.task_state_set(tid, now, None, "等待首个周期", 0)
                continue
            last = int(st.get("last_run_ts") or 0)
            if tid in self._task_running:
                continue
            if now - last >= int(task.get("interval_minutes") or 1440) * 60:
                self._task_running.add(tid)
                asyncio.create_task(self._run_due_task(task))

    async def _run_due_task(self, task: dict) -> None:
        try:
            await self.run_task(task["id"], manual=False)
        except Exception as e:
            logger.warning("task %s failed: %s", task.get("id"), e)
        finally:
            self._task_running.discard(task.get("id", ""))

    async def run_task(self, task_id: str, manual: bool = False, username: str = "", ip: str = "") -> dict:
        task = self.inv.task(task_id)
        if not task:
            raise ValueError("任务不存在")
        if not task.get("enabled", True):
            raise ValueError("任务已停用")
        if task_id in self._task_running:
            raise ValueError("任务正在执行中，请稍后再试")
        self._task_running.add(task_id)
        try:
            import tasks as tasks_mod
            return await tasks_mod.execute_task(self, task, manual=manual, username=username, ip=ip)
        finally:
            self._task_running.discard(task_id)

    def task_running(self, task_id: str) -> bool:
        return task_id in self._task_running

    async def start(self) -> None:
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=5.0), follow_redirects=False,
                                         headers={"User-Agent": "OpsHub-Health"})
        # 后台循环进入后立即跑第一轮，不在 lifespan 中阻塞启动（避免慢证书检查拖慢服务就绪）
        self._tasks = [
            asyncio.create_task(self._metrics_loop()),
            asyncio.create_task(self._health_loop()),
            asyncio.create_task(self._cert_loop()),
            asyncio.create_task(self._cleanup_loop()),
            asyncio.create_task(self._facts_loop()),
            asyncio.create_task(self._task_loop()),
        ]

    async def stop(self) -> None:
        tasks = self._tasks
        self._tasks = []
        for t in tasks:
            t.cancel()
        notify_tasks = list(self._notify_tasks)
        for t in notify_tasks:
            t.cancel()
        if tasks or notify_tasks:
            await asyncio.gather(*tasks, *notify_tasks, return_exceptions=True)
        self._notify_tasks.clear()
        if self._client:
            try:
                await asyncio.wait_for(self._client.aclose(), timeout=3)
            except Exception:
                pass