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
import inventory
import metrics
import notify
import sshutil

METRICS_INTERVAL = 20
HEALTH_INTERVAL = 40
CERT_INTERVAL = 6 * 3600
CLEANUP_INTERVAL = 6 * 3600
TASK_INTERVAL = 30
SERVER_FAIL_THRESHOLD = 2   # 连续采集失败达到该次数才判定离线，过滤瞬时抖动
SERVER_OK_THRESHOLD = 2     # 离线后连续成功达到该次数才恢复在线
logger = logging.getLogger("opshub.collector")
METRIC_LABELS = {"cpu": "CPU 使用率", "mem_pct": "内存使用率", "disk_pct": "磁盘使用率",
                 "load1": "1 分钟平均负载", "load5": "5 分钟平均负载", "load15": "15 分钟平均负载"}


class Collector:
    def __init__(self, inv: inventory.Inventory):
        self.inv = inv
        self.online: dict[str, bool] = {}
        self.last_error: dict[str, str] = {}
        self.latest: dict[str, dict] = {}
        self.health: dict[str, dict] = {}
        self.certs: dict[str, dict] = {}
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
        db.ex(
            "INSERT OR REPLACE INTO metrics(server_id, ts, cpu, mem_pct, mem_total_kb, mem_used_kb, disk_pct, "
            "disk_total_kb, disk_used_kb, load1, load5, load15, uptime_s, latency_ms, hostname, os, kernel, cores) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, now, data["cpu"], data["mem_pct"], data["mem_total_kb"], data["mem_used_kb"], data["disk_pct"],
             data["disk_total_kb"], data["disk_used_kb"], data["load1"], data["load5"], data["load15"],
             data["uptime_s"], data["latency_ms"], data["hostname"], data["os"], data["kernel"], data["cores"]),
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
            unit = "%" if metric in ("cpu", "mem_pct", "disk_pct") else ""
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
                                  f"资源告警：{server['name']} {label} {val:.1f}{unit}（阈值 {threshold:g}{unit}，持续 {max(0, held)} 秒）",
                                  server_id=sid, dedupe=300, rule_id=rule["id"], threshold=threshold, unit=unit,
                                  value=round(float(val), 2), incident_title=f"{server['name']} · {label}")
            else:
                if st["active"]:
                    st["active"] = 0
                    st["above_since"] = None
                    st["active_since"] = None
                    self.emit("info", "resource_recovered",
                              f"资源恢复：{server['name']} {label} 回落至 {val:.1f}{unit}（阈值 {threshold:g}{unit}）",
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
                if srv["id"] == sid and svc.get("health_url"):
                    await self.check_service(server, svc)

    # ---------- 服务健康检查 ----------
    async def _probe_service(self, svc: dict, url: str) -> tuple[bool, int | None, int, str]:
        assert self._client is not None
        t0 = time.monotonic()
        code = None
        detail = ""
        ok = False
        try:
            r = await self._client.get(url)
            ms = int((time.monotonic() - t0) * 1000)
            code = r.status_code
            codes = svc.get("expect_status") or list(range(200, 400))
            ok = code in codes
            detail = f"HTTP {code}"
            needle = svc.get("expect_contains")
            if ok and needle and needle not in r.text[:65536]:
                ok = False
                detail = f"HTTP {code}，返回内容不匹配"
        except httpx.TimeoutException:
            ms = int((time.monotonic() - t0) * 1000)
            detail = "请求超时"
        except Exception as e:
            ms = int((time.monotonic() - t0) * 1000)
            detail = f"{type(e).__name__}: {str(e)[:100]}"
        return ok, code, ms, detail

    async def check_service(self, server: dict, svc: dict) -> None:
        key = self.inv.service_key(server["id"], svc["id"])
        url = svc.get("health_url")
        if not url:
            return
        retries = max(0, min(5, int(svc.get("retries", 1))))
        ok, code, ms, detail = False, None, 0, ""
        for attempt in range(retries + 1):
            ok, code, ms, detail = await self._probe_service(svc, url)
            if ok or attempt >= retries:
                break
            await asyncio.sleep(0.6)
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

    async def check_health(self) -> None:
        if self._client is None:
            return
        pairs = [(s, svc) for s, svc in self.inv.services() if svc.get("health_url")]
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