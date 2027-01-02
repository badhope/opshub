"""后台采集器：服务器指标（SSH）、服务健康检查（HTTP）、证书到期检查。"""
from __future__ import annotations

import asyncio
import base64
import ftplib
import hashlib
import json
import logging
import os
import shlex
import smtplib
import socket
import ssl
import time
from pathlib import Path
from urllib.parse import urlparse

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
PROBE_INTERVAL = 15
SERVER_FAIL_THRESHOLD = 2   # 连续采集失败达到该次数才判定离线，过滤瞬时抖动
SERVER_OK_THRESHOLD = 2     # 离线后连续成功达到该次数才恢复在线
logger = logging.getLogger("opshub.collector")
METRIC_LABELS = {"cpu": "CPU 使用率", "mem_pct": "内存使用率", "disk_pct": "磁盘使用率",
                 "swap_pct": "Swap 使用率", "load1": "1 分钟平均负载", "load5": "5 分钟平均负载",
                 "load15": "15 分钟平均负载", "net_rx_bps": "网络下行速率", "net_tx_bps": "网络上行速率",
                 "temp_max": "系统最高温度", "disk_read_bps": "磁盘读取速率", "disk_write_bps": "磁盘写入速率",
                 "battery_pct": "电池电量", "smart_ok": "SMART 健康状态", "zfs_ok": "ZFS 存储池状态"}


def fmt_metric_value(metric: str, val: float, unit: str = "") -> str:
    if metric in ("net_rx_bps", "net_tx_bps", "disk_read_bps", "disk_write_bps"):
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
        self.probe_states: dict[tuple[str, str, str], dict] = {}
        self._last_probe_run: dict[str, int] = {}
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
                 "server_id": server_id, "service_key": service_key, "rule_id": rule_id or ""}
        db.add_event(level, kind, message, server_id=server_id, service_key=service_key, ts=ts)
        self._dispatch_notifications(event)

    @staticmethod
    def _group_matches(group: dict, event: dict) -> bool:
        def hit(vals: list, cur: str) -> bool:
            if not vals or "*" in vals:
                return True
            return cur in vals
        svc = str(event.get("service_key") or "")
        svc_ids = {svc, svc.split("/")[-1]} if svc else {""}
        if not hit(group.get("levels") or ["*"], str(event.get("level") or "")):
            return False
        if not hit(group.get("servers") or ["*"], str(event.get("server_id") or "")):
            return False
        if not hit(group.get("kinds") or ["*"], str(event.get("kind") or "")):
            return False
        services = group.get("services") or ["*"]
        if "*" not in services and not (svc_ids & set(services)):
            return False
        return True

    async def _send_hook_logged(self, hook: dict, payload: dict, event: dict) -> bool:
        """发送并记录 notification_logs；失败重试最多 3 次（短退避，避免阻塞事件循环）。"""
        ts0 = time.time()
        ok, detail, attempts = False, "", 0
        for attempt in range(3):
            attempts = attempt + 1
            try:
                assert self._client is not None
                ok, detail = await notify.send_hook(self._client, hook, payload)
            except Exception as e:
                ok, detail = False, str(getattr(e, "detail", e))[:120]
            if ok:
                break
            if attempt < 2:
                await asyncio.sleep(0.25 * (2 ** attempt))
        dur = int((time.time() - ts0) * 1000)
        ev = payload.get("event") or event or {}
        db.notification_log_add(str(hook.get("id") or ""), str(hook.get("type") or ""),
                                str(ev.get("kind") or ""), str(ev.get("level") or ""),
                                str(ev.get("message") or ""), int(ev.get("ts") or time.time()),
                                ok, attempts, detail, dur)
        if not ok:
            logger.warning("通知渠道 %s 发送失败（%s 次）：%s", hook.get("id"), attempts, detail)
        return ok

    async def _escalate_group(self, group: dict, payload: dict, event: dict) -> None:
        minutes = int(group.get("escalate_after_minutes") or 0)
        if minutes <= 0:
            return
        await asyncio.sleep(minutes * 60)
        if not db.incident_active_any(str(event.get("server_id") or ""), str(event.get("service_key") or ""),
                                      str(event.get("rule_id") or "")):
            return
        hooks = {h.get("id"): h for h in (self.inv.data.get("notifications") or [])}
        for hid in group.get("escalate_hooks") or []:
            hook = hooks.get(hid)
            if hook:
                await self._send_hook_logged(hook, payload, event)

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
        if db.silence_active(str(event.get("rule_id") or ""), str(event.get("server_id") or ""),
                             str(event.get("service_key") or ""), ts):
            logger.info("notification suppressed by silence: %s %s", event.get("kind"), event.get("message"))
            return
        groups = self.inv.notify_groups()
        if groups:
            matched = [g for g in groups if self._group_matches(g, event)]
            if not matched:
                return
            hook_map = {h.get("id"): h for h in (self.inv.data.get("notifications") or []) if h.get("enabled", True)}
            hooks, seen = [], set()
            for g in matched:
                for hid in g.get("hooks") or []:
                    if hid in hook_map and hid not in seen:
                        seen.add(hid)
                        hooks.append(hook_map[hid])
        else:
            matched = []
            hooks = notify.matching_hooks(self.inv.data, event["kind"])
        if not hooks and not matched:
            return
        site_name = (self.inv.data.get("site") or {}).get("name", "OpsHub")
        payload = notify.build_payload(site_name, event)
        for hook in hooks:
            task = asyncio.create_task(self._send_hook_logged(hook, payload, event))
            self._notify_tasks.add(task)
            task.add_done_callback(self._notify_tasks.discard)
        for g in matched:
            if g.get("escalate_after_minutes") and g.get("escalate_hooks"):
                task = asyncio.create_task(self._escalate_group(g, payload, event))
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
        prev = self.latest.get(sid)
        rx_bps, tx_bps = metrics.compute_rates(prev, data, now)
        data["net_rx_bps"] = rx_bps
        data["net_tx_bps"] = tx_bps
        dr_bps, dw_bps = metrics.compute_disk_rates(prev, data, now)
        data["disk_read_bps"] = dr_bps
        data["disk_write_bps"] = dw_bps
        data["net_ifaces"] = metrics.compute_iface_rates(prev, data, now)
        data["smart_detail"] = json.dumps(data.get("smart") or [], ensure_ascii=False)
        data["zfs_detail"] = json.dumps(data.get("zfs") or [], ensure_ascii=False)
        db.ex(
            "INSERT OR REPLACE INTO metrics(server_id, ts, cpu, mem_pct, mem_total_kb, mem_used_kb, disk_pct, "
            "disk_total_kb, disk_used_kb, load1, load5, load15, uptime_s, latency_ms, hostname, os, kernel, cores, "
            "swap_pct, net_rx_bytes, net_tx_bytes, net_rx_bps, net_tx_bps, cpu_per_core, disk_read_bytes, "
            "disk_write_bytes, disk_read_bps, disk_write_bps, net_ifaces, temp_max, smart_ok, smart_detail, "
            "zfs_ok, zfs_detail, battery_pct) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, now, data["cpu"], data["mem_pct"], data["mem_total_kb"], data["mem_used_kb"], data["disk_pct"],
             data["disk_total_kb"], data["disk_used_kb"], data["load1"], data["load5"], data["load15"],
             data["uptime_s"], data["latency_ms"], data["hostname"], data["os"], data["kernel"], data["cores"],
             data.get("swap_pct"), data.get("net_rx_bytes"), data.get("net_tx_bytes"), rx_bps, tx_bps,
             json.dumps(data.get("cpu_per_core") or []), data.get("disk_read_bytes"), data.get("disk_write_bytes"),
             dr_bps, dw_bps, json.dumps(data.get("net_ifaces") or [], ensure_ascii=False), data.get("temp_max"),
             data.get("smart_ok"), data.get("smart_detail"), data.get("zfs_ok"), data.get("zfs_detail"),
             data.get("battery_pct")),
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
            unit = "%" if metric in ("cpu", "mem_pct", "disk_pct", "swap_pct", "battery_pct") else ("°C" if metric == "temp_max" else "")
            val_txt = fmt_metric_value(metric, float(val), unit)
            thr_txt = fmt_metric_value(metric, threshold, unit)
            op = rule.get("op") or "ge"
            hit = {"ge": float(val) >= threshold, "gt": float(val) > threshold, "le": float(val) <= threshold,
                   "lt": float(val) < threshold, "eq": abs(float(val) - threshold) < 1e-9}.get(op, False)
            key = (rule["id"], sid)
            st = dict(self.alert_states.get(key) or {"rule_id": rule["id"], "server_id": sid, "active": 0,
                                                     "above_since": None, "active_since": None, "last_value": None, "last_ts": None})
            if hit:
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

    # ---------- 服务健康检查（HTTP 高级 / TCP / Ping / DNS / TLS / 数据库协议 / Docker / Push） ----------
    def _server_by_id(self, sid: str) -> dict | None:
        return self.inv.server(sid) if sid else None

    def _resolve_password(self, svc: dict) -> str:
        if svc.get("password"):
            return str(svc.get("password") or "")
        vid = svc.get("password_vault_id")
        if vid:
            try:
                import vault as vault_mod
                it = vault_mod.reveal(int(vid))
                if it:
                    return str(it.get("password") or "")
            except Exception:
                return ""
        return ""

    @staticmethod
    def _condition_rules(svc: dict) -> tuple[str, list[dict]]:
        cond = svc.get("conditions") or {}
        if isinstance(cond, list):
            return "all", [x for x in cond if isinstance(x, dict)]
        if isinstance(cond, dict):
            rules = cond.get("rules") or []
            mode = str(cond.get("mode") or "all").lower()
            return (mode if mode in ("all", "any") else "all"), [x for x in rules if isinstance(x, dict)]
        return "all", []

    @staticmethod
    def _cmp(value: float, op: str, target: float) -> bool:
        op = {"lte": "le", "gte": "ge", "lt": "lt", "gt": "gt", "le": "le", "ge": "ge", "eq": "eq"}.get(str(op).lower(), str(op).lower())
        return {"ge": value >= target, "gt": value > target, "le": value <= target,
                "lt": value < target, "eq": abs(value - target) < 1e-9}.get(op, False)

    def _apply_direct_conditions(self, ok: bool, code: int | None, ms: int | float | None, svc: dict,
                                 text: str | None = None, json_obj: object = None) -> tuple[bool, str]:
        """评估 status/latency/body_contains/json 条件；text/json 不可用（如远程 HTTP）时跳过文本条件。"""
        mode, rules = self._condition_rules(svc)
        direct = [r for r in rules if str(r.get("type") or "") in ("status", "latency", "body_contains", "json")]
        if not direct:
            return ok, ""
        results, fails = [], []
        for r in direct:
            typ = str(r.get("type") or "")
            passed = True
            label = typ
            if typ == "status":
                vals = r.get("values")
                if vals is None and r.get("value") is not None:
                    vals = [r.get("value")]
                try:
                    vals = [int(x) for x in (vals or [])]
                except (TypeError, ValueError):
                    vals = []
                op = str(r.get("op") or "in").lower()
                if code is None:
                    passed = False
                elif op == "in":
                    passed = code in vals
                elif op == "eq":
                    passed = bool(vals) and code == vals[0]
                elif op == "ne":
                    passed = bool(vals) and code != vals[0]
                label = f"status {op} {vals}"
            elif typ == "latency":
                try:
                    target = float(r.get("value"))
                except (TypeError, ValueError):
                    target = 0.0
                op = str(r.get("op") or "lte").lower()
                passed = ms is not None and self._cmp(float(ms), op, target)
                label = f"latency {op} {target:g}ms"
            elif typ == "body_contains":
                if text is None:
                    continue  # 无响应体时跳过
                needle = str(r.get("value") or "")
                passed = (needle in text) if needle else True
                label = "body_contains"
            elif typ == "json":
                if text is None and json_obj is None:
                    continue
                val: object = json_obj if json_obj is not None else text
                if json_obj is not None:
                    for part in str(r.get("path") or "").split("."):
                        if isinstance(val, dict):
                            val = val.get(part)
                        elif isinstance(val, list) and part.isdigit() and int(part) < len(val):
                            val = val[int(part)]
                        else:
                            val = None
                            break
                expected = r.get("value", r.get("eq"))
                passed = str(val) == str(expected)
                label = f"json {r.get('path')}"
            results.append(passed)
            if not passed:
                fails.append(label)
        if not results:
            return ok, ""
        passed_all = all(results) if mode == "all" else any(results)
        if not passed_all:
            return False, "条件不满足：" + "；".join(fails[:3])
        return ok, ""

    def _apply_history_conditions(self, key: str, svc: dict, ok: bool, detail: str) -> tuple[bool, str]:
        """连续失败阈值 / 连续成功恢复 / 最近 N 次窗口失败阈值。"""
        mode, rules = self._condition_rules(svc)
        if not rules:
            return ok, detail
        hist = [bool(r["ok"]) for r in db.q(
            "SELECT ok FROM service_checks WHERE service_key=? ORDER BY ts DESC LIMIT 30", (key,))]
        extra = []
        for r in rules:
            typ = str(r.get("type") or "")
            if typ not in ("consecutive_failures", "consecutive_successes", "window_failures"):
                continue
            try:
                need = max(1, int(r.get("value", r.get("count", 2))))
            except (TypeError, ValueError):
                need = 1
            if typ == "consecutive_failures":
                trailing_fail = 0 if ok else 1
                for h in hist:
                    if not h:
                        trailing_fail += 1
                    else:
                        break
                if not ok and trailing_fail < need:
                    ok = True
                    extra.append(f"连续失败 {trailing_fail}/{need}，暂缓告警")
            elif typ == "consecutive_successes":
                trailing_ok = 1 if ok else 0
                for h in hist:
                    if h:
                        trailing_ok += 1
                    else:
                        break
                prev = self.health.get(key)
                if ok and prev is not None and not prev.get("ok") and trailing_ok < need:
                    ok = False
                    extra.append(f"连续成功 {trailing_ok}/{need}，等待恢复")
            elif typ == "window_failures":
                try:
                    window = max(1, min(30, int(r.get("window", 5))))
                except (TypeError, ValueError):
                    window = 5
                recent = ([ok] + hist)[:window]
                fails = sum(1 for x in recent if not x)
                if not ok and fails < need:
                    ok = True
                    extra.append(f"最近 {window} 次失败 {fails}/{need}，暂缓告警")
        if extra:
            detail = (detail + "；" if detail else "") + "；".join(extra)
        return ok, detail

    def _apply_condition_wrap(self, ok: bool, code: int | None, ms: int | float | None, svc: dict,
                              detail: str, text: str | None = None, json_obj: object = None) -> tuple[bool, str]:
        ok2, extra = self._apply_direct_conditions(ok, code, ms, svc, text=text, json_obj=json_obj)
        if extra:
            detail = (detail + "；" if detail else "") + extra
        return ok2, detail

    async def _probe_http(self, svc: dict, server: dict | None = None) -> tuple[bool, int | None, int, str]:
        assert self._client is not None
        if svc.get("probe_from"):
            return await self._probe_remote_http(svc)
        t0 = time.monotonic()
        code = None
        detail = ""
        ok = False
        text = None
        json_obj = None
        url = svc.get("health_url") or ""
        method = str(svc.get("method") or "GET").upper()
        headers = dict(svc.get("headers") or {})
        body = svc.get("body") or ""
        timeout = float(svc.get("timeout_seconds") or 8)
        follow = bool(svc.get("follow_redirects"))
        user = str(svc.get("username") or "")
        pwd = self._resolve_password(svc)
        auth = httpx.BasicAuth(user, pwd) if user else None
        max_bytes = max(1, min(1024, int(svc.get("max_response_kb") or 64))) * 1024
        try:
            kwargs = dict(headers=headers or None, content=body.encode("utf-8") if body else None, timeout=timeout)
            if follow:
                kwargs["follow_redirects"] = True
            if auth is not None:
                kwargs["auth"] = auth
            if svc.get("ignore_tls"):
                async with httpx.AsyncClient(verify=False, timeout=timeout, follow_redirects=follow) as cl:
                    r = await cl.request(method, url, headers=headers or None,
                                         content=body.encode("utf-8") if body else None,
                                         timeout=timeout, auth=auth)
            else:
                r = await self._client.request(method, url, **kwargs)
            ms = int((time.monotonic() - t0) * 1000)
            code = r.status_code
            codes = svc.get("expect_status") or list(range(200, 400))
            ok = code in codes
            detail = f"HTTP {code}"
            text = r.text[:max_bytes]
            needle = svc.get("expect_contains")
            if ok and needle and needle not in text:
                ok = False
                detail = f"HTTP {code}，返回内容不匹配"
            ej = svc.get("expect_json") or {}
            cond_rules = self._condition_rules(svc)[1]
            need_json = bool(ej) or any(str(x.get("type") or "") == "json" for x in cond_rules)
            if ok and need_json:
                try:
                    json_obj = r.json()
                except Exception:
                    json_obj = None
                    if ej:
                        ok = False
                        detail = f"HTTP {code}，响应不是 JSON"
                if json_obj is not None and ej:
                    for path, expected in ej.items():
                        val: object = json_obj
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
            ok, detail = self._apply_condition_wrap(ok, code, ms, svc, detail, text=text, json_obj=json_obj)
        except httpx.TimeoutException:
            ms = int((time.monotonic() - t0) * 1000)
            detail = "请求超时"
        except Exception as e:
            ms = int((time.monotonic() - t0) * 1000)
            detail = f"{type(e).__name__}: {str(e)[:100]}"
        return ok, code, ms, detail

    async def _probe_remote_http(self, svc: dict) -> tuple[bool, int | None, int, str]:
        """probe_from 指定源服务器，用 curl 远程探测 HTTP（状态码/耗时；文本/JSON 条件不在此模式校验）。"""
        src = self._server_by_id(str(svc.get("probe_from") or ""))
        if not src:
            return False, None, 0, f"探测源服务器不存在：{svc.get('probe_from')}"
        timeout = int(max(1, min(20, int(svc.get("timeout_seconds") or 8))))
        flags = ["-sS", "-o", "/dev/null", "-w", "%{http_code} %{time_total}", "-m", str(timeout)]
        if svc.get("follow_redirects"):
            flags.append("-L")
        if svc.get("ignore_tls"):
            flags.append("-k")
        if svc.get("username"):
            flags += ["-u", f"{svc.get('username')}:{self._resolve_password(svc)}"]
        for k, v in (svc.get("headers") or {}).items():
            flags += ["-H", f"{k}: {v}"]
        if svc.get("body"):
            flags += ["--data-binary", str(svc.get("body"))]
        if str(svc.get("method") or "GET").upper() != "GET":
            flags += ["-X", str(svc.get("method") or "GET").upper()]
        flags.append(str(svc.get("health_url") or ""))
        cmd = "curl " + " ".join(shlex.quote(x) for x in flags) + "; rc=$?; echo; echo \"__RC__:$rc\""
        res = await sshutil.run_script(src, cmd, timeout=timeout + 4)
        out = (res.out or "").strip().splitlines()
        rc = None
        for line in out:
            if line.startswith("__RC__:"):
                try:
                    rc = int(line.split(":", 1)[1])
                except ValueError:
                    rc = None
        meta = out[-2].split() if len(out) >= 2 else []
        if rc != 0 or len(meta) < 2:
            err = (res.err or "").strip().splitlines()
            detail = "curl 探测失败" + (f"：{err[-1][:80]}" if err else "")
            return False, None, int(res.ms or 0), detail
        try:
            code = int(meta[0])
            ms = int(float(meta[1]) * 1000)
        except ValueError:
            return False, None, int(res.ms or 0), "curl 输出无法解析"
        codes = svc.get("expect_status") or list(range(200, 400))
        ok = code in codes
        detail = f"HTTP {code}（来自 {src['name']}）"
        ok, detail = self._apply_condition_wrap(ok, code, ms, svc, detail, text=None, json_obj=None)
        return ok, code, ms, detail

    @staticmethod
    async def _read_some(reader: asyncio.StreamReader, n: int, timeout: float) -> bytes:
        return await asyncio.wait_for(reader.readexactly(n), timeout=timeout)

    async def _probe_tcp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 0)
        timeout = float(svc.get("timeout_seconds") or 5)
        if svc.get("probe_from"):
            src = self._server_by_id(str(svc.get("probe_from") or ""))
            if not src:
                return False, None, 0, f"探测源服务器不存在：{svc.get('probe_from')}"
            t = int(max(1, min(20, timeout)))
            script = (f"s=$(date +%s%3N); timeout {t} bash -c 'cat < /dev/null > /dev/tcp/{host}/{port}' 2>/dev/null; rc=$?; "
                      f"e=$(date +%s%3N); echo \"rc=$rc\"; echo \"ms=$((e-s))\"")
            res = await sshutil.run_script(src, script, timeout=timeout + 4)
            rc, ms = 1, int(res.ms or 0)
            for line in (res.out or "").splitlines():
                if line.startswith("rc="):
                    try:
                        rc = int(line[3:])
                    except ValueError:
                        pass
                elif line.startswith("ms="):
                    try:
                        ms = int(line[3:])
                    except ValueError:
                        pass
            ok = rc == 0
            return ok, None, ms, (f"TCP {host}:{port} 连接成功（来自 {src['name']}）" if ok else f"TCP 连接失败（来自 {src['name']}）")
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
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

    @staticmethod
    def _parse_ping_output(out: str) -> tuple[bool, float | None, float | None, str]:
        import re as _re
        rc = None
        for line in out.splitlines():
            if line.startswith("__RC__:"):
                try:
                    rc = int(line.split(":", 1)[1])
                except ValueError:
                    pass
        m_loss = _re.search(r"(\d+(?:\.\d+)?)%\s*(?:packet )?loss", out)
        m_rtt = _re.search(r"(?:rtt|round-trip)[^=]*=\s*[\d.]+/([\d.]+)/[\d.]+(?:/[\d.]+)?\s*ms", out)
        loss = float(m_loss.group(1)) if m_loss else None
        avg = float(m_rtt.group(1)) if m_rtt else None
        ok = rc == 0 and (loss is None or loss < 100)
        detail = f"丢包 {loss:g}%" if loss is not None else "ICMP 响应"
        if avg is not None:
            detail += f" · 平均 {avg:.1f} ms"
        return ok, avg, loss, detail

    async def _probe_ping(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host = str(svc.get("target_host") or "")
        timeout = float(svc.get("timeout_seconds") or 5)
        if svc.get("probe_from"):
            src = self._server_by_id(str(svc.get("probe_from") or ""))
            if not src:
                return False, None, 0, f"探测源服务器不存在：{svc.get('probe_from')}"
            script = f"ping -c 3 -W 2 -q {shlex.quote(host)} 2>&1; echo \"__RC__:$?\""
            res = await sshutil.run_script(src, script, timeout=max(6, int(timeout) + 4))
            ok, avg, _loss, detail = self._parse_ping_output(res.out or "")
            ms = int(avg) if avg is not None else int(res.ms or 0)
            ok, detail = self._apply_condition_wrap(ok, None, ms, svc, f"{detail}（来自 {src['name']}）")
            return ok, None, ms, detail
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

    @staticmethod
    def _dns_encode_name(name: str) -> bytes:
        out = b""
        for label in str(name).strip(".").split("."):
            if not label:
                continue
            b = label.encode("idna")
            out += bytes([len(b)]) + b
        return out + b"\x00"

    @staticmethod
    def _dns_decode_name(data: bytes, offset: int) -> tuple[str, int]:
        labels, jumped, end_off, guard = [], False, offset, 0
        while offset < len(data) and guard < 64:
            guard += 1
            ln = data[offset]
            if ln == 0:
                if not jumped:
                    end_off = offset + 1
                break
            if ln & 0xC0 == 0xC0:
                ptr = ((ln & 0x3F) << 8) | data[offset + 1]
                if not jumped:
                    end_off = offset + 2
                    jumped = True
                offset = ptr
                continue
            offset += 1
            labels.append(data[offset:offset + ln].decode("utf-8", "replace"))
            offset += ln
        if not jumped:
            end_off = offset
        return ".".join(labels), end_off

    @classmethod
    def _dns_query_sync(cls, host: str, rtype: str, timeout: float) -> list[str]:
        import random
        import struct
        types = {"A": 1, "NS": 2, "CNAME": 5, "MX": 15, "TXT": 16, "AAAA": 28, "SRV": 33, "CAA": 257}
        qtype = types.get(rtype.upper(), 1)
        qid = random.randint(1, 65535)
        packet = struct.pack("!HHHHHH", qid, 0x0100, 1, 0, 0, 0) + cls._dns_encode_name(host) + struct.pack("!HH", qtype, 1)
        nameservers = []
        try:
            for line in Path("/etc/resolv.conf").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.strip().startswith("nameserver"):
                    parts = line.split()
                    if len(parts) >= 2:
                        nameservers.append(parts[1])
        except Exception:
            pass
        if not nameservers:
            nameservers = ["127.0.0.53"]
        last_err: Exception | None = None
        data = None
        for ns in nameservers[:2]:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                    sock.settimeout(timeout)
                    sock.sendto(packet, (ns, 53))
                    data, _ = sock.recvfrom(4096)
                break
            except Exception as e:
                last_err = e
        if data is None:
            raise last_err or OSError("DNS 无响应")
        if len(data) < 12:
            raise ValueError("DNS 响应过短")
        rid, flags, qd, an, _, _ = struct.unpack("!HHHHHH", data[:12])
        if rid != qid:
            raise ValueError("DNS 事务 ID 不匹配")
        if flags & 0x000F:
            raise ValueError(f"DNS RCODE={flags & 0x000F}")
        off = 12
        for _ in range(qd):
            _, off = cls._dns_decode_name(data, off)
            off += 4
        answers = []
        for _ in range(an):
            _, off = cls._dns_decode_name(data, off)
            if off + 10 > len(data):
                break
            atype, _aclass, _ttl, rdlen = struct.unpack("!HHIH", data[off:off + 10])
            off += 10
            rdata = data[off:off + rdlen]
            start = off
            off += rdlen
            try:
                if atype == 1 and rdlen == 4:
                    answers.append(socket.inet_ntop(socket.AF_INET, rdata))
                elif atype == 28 and rdlen == 16:
                    answers.append(socket.inet_ntop(socket.AF_INET6, rdata))
                elif atype in (2, 5):
                    answers.append(cls._dns_decode_name(data, start)[0])
                elif atype == 15 and rdlen >= 3:
                    exch = cls._dns_decode_name(data, start + 2)[0]
                    answers.append(f"{struct.unpack('!H', rdata[:2])[0]} {exch}")
                elif atype == 16:
                    pos, parts = 0, []
                    while pos < len(rdata):
                        ln = rdata[pos]
                        parts.append(rdata[pos + 1:pos + 1 + ln].decode("utf-8", "replace"))
                        pos += 1 + ln
                    answers.append("".join(parts))
                elif atype == 33 and rdlen >= 7:
                    prio, weight, port = struct.unpack("!HHH", rdata[:6])
                    target = cls._dns_decode_name(data, start + 6)[0]
                    answers.append(f"{prio} {weight} {port} {target}")
                elif atype == 257 and rdlen >= 2:
                    flags_b = rdata[0]
                    tag_len = rdata[1]
                    tag = rdata[2:2 + tag_len].decode("utf-8", "replace")
                    val = rdata[2 + tag_len:].decode("utf-8", "replace")
                    answers.append(f"{flags_b} {tag} {val}")
                else:
                    answers.append(rdata.hex())
            except Exception:
                continue
        return answers

    async def _probe_dns(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host = str(svc.get("target_host") or "")
        record = str(svc.get("record") or "A").upper()
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            if record in ("A", "AAAA"):
                family = socket.AF_INET6 if record == "AAAA" else socket.AF_INET
                loop = asyncio.get_running_loop()
                infos = await asyncio.wait_for(loop.getaddrinfo(host, None, family=family, type=socket.SOCK_STREAM), timeout=timeout)
                addrs = sorted({str(info[4][0]) for info in infos})
            else:
                addrs = await asyncio.to_thread(self._dns_query_sync, host, record, timeout)
            ms = int((time.monotonic() - t0) * 1000)
            needle = str(svc.get("expect_contains") or "").strip()
            ok = bool(addrs) and (not needle or any(needle in a for a in addrs))
            detail = f"{record} 解析：" + ", ".join(addrs[:3]) if addrs else "DNS 无记录"
            if addrs and needle and not ok:
                detail += f"（未包含 {needle}）"
            return ok, None, ms, detail
        except asyncio.TimeoutError:
            return False, None, int((time.monotonic() - t0) * 1000), "DNS 解析超时"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"DNS 解析失败：{type(e).__name__}: {str(e)[:80]}"

    async def _probe_tls(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host = str(svc.get("target_host") or "")
        port = int(svc.get("port") or 443)
        t0 = time.monotonic()
        info = await self._fetch_cert_info(host, port)
        ms = int((time.monotonic() - t0) * 1000)
        if not info.get("ok") or info.get("days_left") is None:
            return False, None, ms, f"TLS 握手失败：{info.get('error') or '未知错误'}"
        days = int(info["days_left"])
        ok = days > 0
        detail = f"证书剩余 {days} 天（到期 {info.get('not_after') or '—'}）"
        if info.get("issuer"):
            detail += f" · {info['issuer'][:40]}"
        return ok, None, ms, detail

    async def _probe_mysql(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 3306)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                hdr = await self._read_some(reader, 4, timeout)
                ln = int.from_bytes(hdr[:3], "little")
                payload = await self._read_some(reader, max(1, min(ln, 256)), timeout)
            finally:
                writer.close()
            ver = payload.split(b"\x00", 1)[1].split(b"\x00", 1)[0].decode("ascii", "replace") if b"\x00" in payload[1:] else "?"
            return True, None, int((time.monotonic() - t0) * 1000), f"MySQL 握手 v{ver}"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"MySQL 探测失败：{type(e).__name__}"

    async def _probe_postgresql(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 5432)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                user = str(svc.get("username") or "opshub_probe").encode() + b"\x00"
                db = b"postgres\x00"
                body = b"\x00\x03\x00\x00user\x00" + user + b"database\x00" + db + b"\x00"
                writer.write(len(body).to_bytes(4, "big") + body)
                await writer.drain()
                hdr = await self._read_some(reader, 5, timeout)
                mtype = chr(hdr[0])
                mlen = int.from_bytes(hdr[1:5], "big")
                payload = await self._read_some(reader, max(0, min(mlen - 4, 512)), timeout) if mlen > 4 else b""
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            if mtype == "E":
                msg = payload.replace(b"\x00", b" ").decode("utf-8", "replace").strip()
                return False, None, ms, f"PostgreSQL 错误：{msg[:100]}"
            if mtype in ("R", "Z", "K", "S"):
                return True, None, ms, "PostgreSQL 服务可达" + ("（需要认证）" if mtype == "R" else "")
            return False, None, ms, f"PostgreSQL 响应异常：{mtype}"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"PostgreSQL 探测失败：{type(e).__name__}"

    async def _probe_redis(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 6379)
        timeout = float(svc.get("timeout_seconds") or 5)
        pwd = self._resolve_password(svc)
        user = str(svc.get("username") or "")
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                if pwd:
                    args = ["AUTH", user, pwd] if user else ["AUTH", pwd]
                    req = f"*{len(args)}\r\n" + "".join(f"${len(str(a))}\r\n{a}\r\n" for a in args)
                    writer.write(req.encode())
                    await writer.drain()
                    line = await asyncio.wait_for(reader.readline(), timeout=timeout)
                    if not line.startswith(b"+OK"):
                        return False, None, int((time.monotonic() - t0) * 1000), "Redis 认证失败"
                writer.write(b"*1\r\n$4\r\nPING\r\n")
                await writer.drain()
                line = await asyncio.wait_for(reader.readline(), timeout=timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            ok = line.startswith(b"+PONG")
            return ok, None, ms, "Redis PING 成功" if ok else "Redis 响应异常"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"Redis 探测失败：{type(e).__name__}"

    @staticmethod
    def _mqtt_packet(host: str, svc: dict) -> bytes:
        import struct
        client_id = f"opshub-{host[:12]}-{int(time.time()) % 100000}".encode()
        user = str(svc.get("username") or "").encode()
        pwd = str(svc.get("password") or "").encode()
        flags = 0x02
        payload = struct.pack("!H", len(client_id)) + client_id
        if user:
            flags |= 0x80
            payload += struct.pack("!H", len(user)) + user
        if pwd:
            flags |= 0x40
            payload += struct.pack("!H", len(pwd)) + pwd
        var = b"MQTT\x04" + bytes([flags]) + struct.pack("!H", 10)
        body = var + payload
        rem = len(body)
        enc = bytes([rem]) if rem < 128 else bytes([(rem // 128) | 0x80, rem % 128])
        return b"\x10" + enc + body

    async def _probe_mqtt(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 1883)
        timeout = float(svc.get("timeout_seconds") or 5)
        s = dict(svc, password=self._resolve_password(svc))
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                writer.write(self._mqtt_packet(host, s))
                await writer.drain()
                hdr = await self._read_some(reader, 4, timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            if hdr[0] != 0x20 or hdr[1] != 2:
                return False, None, ms, "MQTT CONNACK 格式异常"
            rc = hdr[3]
            return rc == 0, None, ms, "MQTT 连接成功" if rc == 0 else f"MQTT 拒绝连接（code {rc}）"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"MQTT 探测失败：{type(e).__name__}"

    async def _probe_smtp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 25)
        timeout = float(svc.get("timeout_seconds") or 5)
        user, pwd = str(svc.get("username") or ""), self._resolve_password(svc)
        def run() -> str:
            cls = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
            with cls(host, port, timeout=timeout) as sm:
                sm.ehlo_or_helo_if_needed()
                if user:
                    sm.login(user, pwd)
                else:
                    sm.noop()
            return "SMTP 登录成功" if user else "SMTP 握手成功"
        t0 = time.monotonic()
        try:
            detail = await asyncio.to_thread(run)
            return True, None, int((time.monotonic() - t0) * 1000), detail
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"SMTP 探测失败：{type(e).__name__}: {str(e)[:60]}"

    async def _probe_ftp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 21)
        timeout = float(svc.get("timeout_seconds") or 5)
        user = str(svc.get("username") or "anonymous")
        pwd = self._resolve_password(svc) or ("anonymous@" if user == "anonymous" else "")
        def run() -> str:
            ftp = ftplib.FTP()
            ftp.connect(host, port, timeout=timeout)
            try:
                ftp.login(user, pwd)
                ftp.pwd()
            finally:
                try:
                    ftp.quit()
                except Exception:
                    ftp.close()
            return "FTP 登录成功"
        t0 = time.monotonic()
        try:
            detail = await asyncio.to_thread(run)
            return True, None, int((time.monotonic() - t0) * 1000), detail
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"FTP 探测失败：{type(e).__name__}: {str(e)[:60]}"

    async def _probe_sftp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        import asyncssh
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 22)
        timeout = float(svc.get("timeout_seconds") or 6)
        user, pwd = str(svc.get("username") or ""), self._resolve_password(svc)
        t0 = time.monotonic()
        if not user:
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
                banner = await asyncio.wait_for(reader.read(128), timeout=timeout)
                writer.close()
                ok = banner.startswith(b"SSH-")
                return ok, None, int((time.monotonic() - t0) * 1000), "SSH/SFTP 服务可达（未配置账号，仅检查 SSH 横幅）" if ok else "非 SSH 响应"
            except Exception as e:
                return False, None, int((time.monotonic() - t0) * 1000), f"SSH/SFTP 探测失败：{type(e).__name__}"
        try:
            async with asyncssh.connect(host, port=port, username=user, password=pwd or None,
                                        known_hosts=None, connect_timeout=timeout) as conn:
                async with conn.start_sftp_client() as sftp:
                    await sftp.realpath(".")
            return True, None, int((time.monotonic() - t0) * 1000), "SFTP 登录成功"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"SFTP 探测失败：{type(e).__name__}: {str(e)[:60]}"

    async def _probe_websocket(self, svc: dict) -> tuple[bool, int | None, int, str]:
        url = urlparse(str(svc.get("health_url") or ""))
        host = url.hostname or ""
        port = url.port or (443 if url.scheme == "wss" else 80)
        path = (url.path or "/") + (("?" + url.query) if url.query else "")
        timeout = float(svc.get("timeout_seconds") or 6)
        t0 = time.monotonic()
        try:
            ssl_ctx = None
            if url.scheme == "wss":
                ssl_ctx = ssl.create_default_context()
                if svc.get("ignore_tls"):
                    ssl_ctx.check_hostname = False
                    ssl_ctx.verify_mode = ssl.CERT_NONE
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, ssl=ssl_ctx, server_hostname=host if ssl_ctx else None), timeout=timeout)
            try:
                key = base64.b64encode(os.urandom(16)).decode()
                req = (f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
                writer.write(req.encode())
                await writer.drain()
                data = await asyncio.wait_for(reader.read(4096), timeout=timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            head = data.split(b"\r\n\r\n", 1)[0].decode("latin-1", "replace")
            status_ok = " 101 " in head.splitlines()[0] if head else False
            expect = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            accept_ok = f"sec-websocket-accept: {expect}" in head.lower()
            ok = status_ok and (accept_ok if "sec-websocket-accept" in head.lower() else True)
            return ok, None, ms, "WebSocket 握手成功" if ok else "WebSocket 握手失败"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"WebSocket 探测失败：{type(e).__name__}"

    async def _probe_docker(self, svc: dict) -> tuple[bool, int | None, int, str]:
        import containers as containers_mod
        server = self._server_by_id(str(svc.get("probe_from") or "")) if svc.get("probe_from") else None
        # docker 类型默认检查所属服务器；由 _probe_service 注入当前 server，这里兜底第一个服务器
        server = server or (self.inv.servers()[0] if self.inv.servers() else None)
        if not server:
            return False, None, 0, "没有可用服务器"
        t0 = time.monotonic()
        data = await containers_mod.list_containers(server)
        ms = int((time.monotonic() - t0) * 1000)
        if not data.get("available"):
            return False, None, ms, data.get("reason") or "Docker 不可用"
        items = data.get("containers") or []
        if svc.get("stack"):
            name = str(svc.get("stack"))
            picked = [c for c in items if c.get("compose_project") == name]
            label = f"栈 {name}"
        else:
            name = str(svc.get("container") or "")
            picked = [c for c in items if c.get("name") == name or str(c.get("id") or "").startswith(name) or c.get("short_id") == name]
            label = f"容器 {name}"
        if not picked:
            return False, None, ms, f"{label} 不存在"
        bad = [c for c in picked if c.get("state") != "running" or "unhealthy" in str(c.get("status") or "").lower()]
        if bad:
            return False, None, ms, f"{label} 异常：{bad[0].get('name')} {bad[0].get('state')}"
        return True, None, ms, f"{label} 运行正常（{len(picked)} 个）"

    async def _probe_banner(self, svc: dict, payload: bytes, expect: tuple[bytes, ...], label: str) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 0)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                if payload:
                    writer.write(payload)
                    await writer.drain()
                data = await asyncio.wait_for(reader.read(512), timeout=timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            ok = any(data.startswith(p) or p in data for p in expect)
            return ok, None, ms, f"{label} 响应正常" if ok else f"{label} 响应异常（{data[:40]!r}）"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"{label} 探测失败：{type(e).__name__}"

    async def _probe_udp(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 0)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            loop = asyncio.get_running_loop()
            class _P(asyncio.DatagramProtocol):
                def __init__(self): self.data = b""
                def datagram_received(self, data, addr): self.data += data
            tr, pr = await asyncio.wait_for(loop.create_datagram_endpoint(_P, remote_addr=(host, port)), timeout=timeout)
            try:
                tr.sendto(b"\n")
                await asyncio.sleep(0.15)
                data = pr.data
            finally:
                tr.close()
            ms = int((time.monotonic() - t0) * 1000)
            return True, None, ms, f"UDP 端口可达（收到 {len(data)} 字节）" if data else "UDP 已发送探测（无响应也视为端口可达）"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"UDP 探测失败：{type(e).__name__}"

    async def _probe_mongodb(self, svc: dict) -> tuple[bool, int | None, int, str]:
        import struct
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 27017)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        def bson_hello():
            def cstr(x): return x.encode() + b"\x00"
            def elem_i32(k, v): return b"\x10" + cstr(k) + struct.pack("<i", v)
            def elem_str(k, v):
                b = v.encode() + b"\x00"
                return b"\x02" + cstr(k) + struct.pack("<i", len(b)) + b
            body = elem_i32("hello", 1) + elem_str("$db", "admin") + b"\x00"
            return struct.pack("<i", len(body) + 4) + body
        doc = bson_hello()
        body = struct.pack("<i", 0) + b"\x00" + doc
        msg = struct.pack("<iiii", 16 + len(body), 1, 0, 2013) + body
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                writer.write(msg)
                await writer.drain()
                head = await asyncio.wait_for(reader.readexactly(16), timeout=timeout)
                length = struct.unpack("<i", head[:4])[0]
                rest = await asyncio.wait_for(reader.readexactly(max(0, min(length - 16, 4096))), timeout=timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            return bool(rest), None, ms, "MongoDB hello 响应正常" if rest else "MongoDB 响应为空"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"MongoDB 探测失败：{type(e).__name__}"

    async def _probe_grpc(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 50051)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            if svc.get("use_tls"):
                import ssl
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, ssl=ctx), timeout=timeout)
            else:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                writer.write(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n" + b"\x00\x00\x00\x04\x00\x00\x00\x00\x00")
                await writer.drain()
                data = await asyncio.wait_for(reader.read(64), timeout=timeout)
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            ok = len(data) >= 9 and data[3] == 0x04
            return ok, None, ms, "gRPC HTTP/2 SETTINGS 正常" if ok else "gRPC/HTTP2 响应异常"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"gRPC 探测失败：{type(e).__name__}"

    async def _probe_kafka(self, svc: dict) -> tuple[bool, int | None, int, str]:
        import struct
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 9092)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
            try:
                cid = b"opshub"
                req = struct.pack(">hhih", 3, 0, 1, len(cid)) + cid + struct.pack(">i", 0)
                writer.write(struct.pack(">i", len(req)) + req)
                await writer.drain()
                head = await asyncio.wait_for(reader.readexactly(4), timeout=timeout)
                size = struct.unpack(">i", head)[0]
            finally:
                writer.close()
            ms = int((time.monotonic() - t0) * 1000)
            ok = 0 < size < 100 * 1024 * 1024
            return ok, None, ms, "Kafka Metadata 响应正常" if ok else "Kafka 响应长度异常"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"Kafka 探测失败：{type(e).__name__}"

    async def _probe_steam(self, svc: dict) -> tuple[bool, int | None, int, str]:
        host, port = str(svc.get("target_host") or ""), int(svc.get("port") or 27015)
        timeout = float(svc.get("timeout_seconds") or 5)
        t0 = time.monotonic()
        try:
            loop = asyncio.get_running_loop()
            class _P(asyncio.DatagramProtocol):
                def __init__(self): self.data = b""
                def datagram_received(self, data, addr): self.data += data
            tr, pr = await asyncio.wait_for(loop.create_datagram_endpoint(_P, remote_addr=(host, port)), timeout=timeout)
            try:
                tr.sendto(b"\xFF\xFF\xFF\xFFTSource Engine Query\x00")
                try:
                    await asyncio.wait_for(asyncio.sleep(0.6), timeout=timeout)
                except asyncio.TimeoutError:
                    pass
                data = pr.data
            finally:
                tr.close()
            ms = int((time.monotonic() - t0) * 1000)
            ok = data.startswith(b"\xFF\xFF\xFF\xFF")
            return ok, None, ms, "Steam A2S 响应正常" if ok else "Steam 服务器无响应"
        except Exception as e:
            return False, None, int((time.monotonic() - t0) * 1000), f"Steam 探测失败：{type(e).__name__}"

    async def _probe_service(self, server: dict, svc: dict) -> tuple[bool, int | None, int, str]:
        kind = str(svc.get("type") or "http")
        if kind == "http":
            return await self._probe_http(svc, server)
        if kind == "tcp":
            return await self._probe_tcp(svc)
        if kind == "ping":
            return await self._probe_ping(svc)
        if kind == "dns":
            return await self._probe_dns(svc)
        if kind == "tls":
            return await self._probe_tls(svc)
        if kind == "mysql":
            return await self._probe_mysql(svc)
        if kind == "postgresql":
            return await self._probe_postgresql(svc)
        if kind == "redis":
            return await self._probe_redis(svc)
        if kind == "mqtt":
            return await self._probe_mqtt(svc)
        if kind == "smtp":
            return await self._probe_smtp(svc)
        if kind == "ftp":
            return await self._probe_ftp(svc)
        if kind == "sftp":
            return await self._probe_sftp(svc)
        if kind == "memcached":
            return await self._probe_banner(svc, b"version\r\n", (b"VERSION",), "Memcached")
        if kind == "imap":
            return await self._probe_banner(svc, b"", (b"* OK", b"* PREAUTH"), "IMAP")
        if kind == "pop3":
            return await self._probe_banner(svc, b"", (b"+OK",), "POP3")
        if kind == "amqp":
            return await self._probe_banner(svc, b"AMQP\x00\x00\x09\x01", (b"AMQP",), "AMQP")
        if kind == "udp":
            return await self._probe_udp(svc)
        if kind == "mongodb":
            return await self._probe_mongodb(svc)
        if kind == "grpc":
            return await self._probe_grpc(svc)
        if kind == "kafka":
            return await self._probe_kafka(svc)
        if kind == "rabbitmq":
            return await self._probe_banner(svc, b"AMQP\x00\x00\x09\x01", (b"AMQP",), "RabbitMQ")
        if kind == "steam":
            return await self._probe_steam(svc)
        if kind == "websocket":
            return await self._probe_websocket(svc)
        if kind == "docker":
            if svc.get("probe_from"):
                return await self._probe_docker(svc)
            # 使用当前服务所属 server 进行同机 Docker 检查
            import containers as containers_mod
            t0 = time.monotonic()
            data = await containers_mod.list_containers(server)
            ms = int((time.monotonic() - t0) * 1000)
            if not data.get("available"):
                return False, None, ms, data.get("reason") or "Docker 不可用"
            items = data.get("containers") or []
            if svc.get("stack"):
                name, label = str(svc.get("stack")), f"栈 {svc.get('stack')}"
                picked = [c for c in items if c.get("compose_project") == name]
            else:
                name, label = str(svc.get("container") or ""), f"容器 {svc.get('container')}"
                picked = [c for c in items if c.get("name") == name or str(c.get("id") or "").startswith(name) or c.get("short_id") == name]
            if not picked:
                return False, None, ms, f"{label} 不存在"
            bad = [c for c in picked if c.get("state") != "running" or "unhealthy" in str(c.get("status") or "").lower()]
            if bad:
                return False, None, ms, f"{label} 异常：{bad[0].get('name')} {bad[0].get('state')}"
            return True, None, ms, f"{label} 运行正常（{len(picked)} 个）"
        ok, code, ms, detail = False, None, 0, f"不支持的监控类型：{kind}"
        return ok, code, ms, detail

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
        ok, detail = self._apply_history_conditions(key, svc, ok, detail)
        self._record_service_result(server, svc, key, ok, code, ms, detail)

    async def check_health(self) -> None:
        if self._client is None:
            return
        now = int(time.time())
        pairs = []
        for s, svc in self.inv.services():
            if not inventory.is_monitored(svc):
                continue
            key = self.inv.service_key(s["id"], svc["id"])
            last = int((self.health.get(key) or {}).get("ts") or 0)
            interval = max(10, min(3600, int(svc.get("interval_seconds") or 40)))
            if last and now - last < interval:
                continue
            pairs.append((s, svc))
        await asyncio.gather(*(self.check_service(s, svc) for s, svc in pairs), return_exceptions=True)

    # ---------- 多节点网络质量拨测 ----------
    async def _run_probe_target(self, server: dict, target: dict) -> tuple[bool, float | None, str]:
        kind = str(target.get("type") or "tcp")
        timeout = int(max(1, min(20, int(target.get("timeout_seconds") or 5))))
        if kind == "tcp":
            host, port = str(target.get("host") or ""), int(target.get("port") or 0)
            script = (f"s=$(date +%s%3N); timeout {timeout} bash -c 'cat < /dev/null > /dev/tcp/{host}/{port}' 2>/dev/null; "
                      f"rc=$?; e=$(date +%s%3N); echo \"rc=$rc\"; echo \"ms=$((e-s))\"")
            res = await sshutil.run_script(server, script, timeout=timeout + 4)
            rc, ms = 1, int(res.ms or 0)
            for line in (res.out or "").splitlines():
                if line.startswith("rc="):
                    try:
                        rc = int(line[3:])
                    except ValueError:
                        pass
                elif line.startswith("ms="):
                    try:
                        ms = int(line[3:])
                    except ValueError:
                        pass
            return rc == 0, float(ms), f"TCP {host}:{port} " + ("可达" if rc == 0 else "不可达")
        if kind == "ping":
            host = str(target.get("host") or "")
            script = f"ping -c 3 -W 2 -q {shlex.quote(host)} 2>&1; echo \"__RC__:$?\""
            res = await sshutil.run_script(server, script, timeout=max(6, timeout + 4))
            ok, avg, _loss, detail = self._parse_ping_output(res.out or "")
            return ok, avg, detail
        if kind == "http":
            url = str(target.get("url") or "")
            flags = ["-sS", "-o", "/dev/null", "-w", "%{http_code} %{time_total}", "-m", str(timeout)]
            flags.append(url)
            script = "curl " + " ".join(shlex.quote(x) for x in flags) + "; rc=$?; echo; echo \"__RC__:$rc\""
            res = await sshutil.run_script(server, script, timeout=timeout + 4)
            out = (res.out or "").strip().splitlines()
            rc, meta = None, []
            for line in out:
                if line.startswith("__RC__:"):
                    try:
                        rc = int(line.split(":", 1)[1])
                    except ValueError:
                        pass
            meta = out[-2].split() if len(out) >= 2 else []
            if rc != 0 or len(meta) < 2:
                return False, None, "HTTP 探测失败"
            try:
                code, secs = int(meta[0]), float(meta[1]) * 1000
            except ValueError:
                return False, None, "HTTP 输出无法解析"
            expected = target.get("expect_status") or list(range(200, 400))
            ok = code in expected
            return ok, round(secs, 1), f"HTTP {code} · {secs:.0f} ms"
        return False, None, f"不支持的拨测类型：{kind}"

    async def check_probes(self, force: bool = False, rule_id: str | None = None) -> list[dict]:
        now = int(time.time())
        rules = [r for r in self.inv.probe_rules() if (not rule_id or r["id"] == rule_id)]
        sem = asyncio.Semaphore(6)
        out: list[dict] = []

        async def one(rule: dict, src_id: str, target: dict) -> None:
            src = self._server_by_id(src_id)
            if not src:
                ok, lat, detail = False, None, f"探测源服务器不存在：{src_id}"
            else:
                async with sem:
                    try:
                        ok, lat, detail = await self._run_probe_target(src, target)
                    except Exception as e:
                        ok, lat, detail = False, None, f"拨测异常：{type(e).__name__}"
            db.probe_result_add(rule["id"], src_id, target["id"], now, ok, lat, detail)
            key = (rule["id"], src_id, target["id"])
            st = dict(self.probe_states.get(key) or {"active": 0, "fails": 0})
            label = f"{rule.get('name') or rule['id']} · {src.get('name', src_id) if src else src_id} → {target.get('name') or target['id']}"
            if ok:
                if st.get("active"):
                    self.emit("info", "resource_recovered", f"网络拨测恢复：{label}（{lat if lat is not None else '—'} ms）",
                              server_id=src_id, dedupe=300, rule_id=f"netprobe:{rule['id']}:{target['id']}",
                              dedupe_key=f"netprobe:{rule['id']}:{src_id}:{target['id']}", value=lat or 0)
                st = {"active": 0, "fails": 0}
            else:
                st["fails"] = int(st.get("fails") or 0) + 1
                if st["fails"] >= 2 and not st.get("active"):
                    st["active"] = 1
                    self.emit("warning", "resource_alert", f"网络拨测异常：{label}（{detail}）",
                              server_id=src_id, dedupe=300, rule_id=f"netprobe:{rule['id']}:{target['id']}",
                              dedupe_key=f"netprobe:{rule['id']}:{src_id}:{target['id']}", value=float(st["fails"]),
                              incident_title=f"网络拨测异常：{label}")
            self.probe_states[key] = st
            out.append({"probe_id": rule["id"], "source_id": src_id, "target_id": target["id"],
                        "target_name": target.get("name") or target["id"], "source_name": src.get("name") if src else src_id,
                        "ok": ok, "latency_ms": lat, "detail": detail, "ts": now})

        tasks = []
        for rule in rules:
            if not force and now - self._last_probe_run.get(rule["id"], 0) < int(rule.get("interval_seconds") or 60):
                continue
            self._last_probe_run[rule["id"]] = now
            for src_id in rule["sources"]:
                for target in rule["targets"]:
                    tasks.append(one(rule, src_id, target))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        out.sort(key=lambda x: (x["probe_id"], x["target_id"], x["source_id"]))
        return out

    async def _probe_loop(self) -> None:
        while True:
            try:
                await self.check_probes()
            except Exception as e:
                logger.warning("probe loop: %s", e)
            await asyncio.sleep(PROBE_INTERVAL)

    # ---------- 证书 ----------
    @staticmethod
    def _fetch_cert(host: str, port: int = 443) -> dict:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=8) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
        if not cert:
            raise ValueError("empty peer certificate")
        not_after_raw = str(cert["notAfter"])
        not_after = ssl.cert_time_to_seconds(not_after_raw)
        issuer = ""
        try:
            issuer = ", ".join("=".join(x) for rdn in (cert.get("issuer") or ()) for x in rdn)
        except Exception:
            issuer = ""
        return {"host": host, "port": port, "not_after_ts": int(not_after), "not_after": not_after_raw,
                "days_left": int((not_after - time.time()) // 86400), "issuer": issuer, "ok": True, "error": ""}

    async def _fetch_cert_info(self, host: str, port: int = 443) -> dict:
        try:
            return await asyncio.to_thread(self._fetch_cert, host, port)
        except Exception as e:
            return {"host": host, "port": port, "not_after_ts": None, "not_after": "", "days_left": None,
                    "issuer": "", "ok": False, "error": f"{type(e).__name__}: {str(e)[:80]}"}

    async def check_certs(self) -> None:
        specs: list[tuple[str, int]] = [(h, 443) for h in self.inv.cert_hosts()]
        for _s, svc in self.inv.services():
            if svc.get("type") == "tls" and svc.get("target_host"):
                specs.append((str(svc["target_host"]), int(svc.get("port") or 443)))
        if not specs:
            return
        seen, uniq = set(), []
        for h, p in specs:
            key = h if p == 443 else f"{h}:{p}"
            if key not in seen:
                seen.add(key)
                uniq.append((key, h, p))
        infos = await asyncio.gather(*(self._fetch_cert_info(h, p) for _k, h, p in uniq))
        for (key, _h, _p), info in zip(uniq, infos):
            info["host"] = key
            self.certs[key] = info
            if info["ok"] and info["days_left"] is not None and info["days_left"] < 14:
                self.emit("warning", "cert_expiring",
                          f"证书即将到期：{key}（剩余 {info['days_left']} 天）", dedupe=12 * 3600,
                          dedupe_key=f"cert:{key}", threshold=14, unit="天", value=info["days_left"],
                          incident_title=f"证书即将到期：{key}")
            elif info["ok"] and info["days_left"] is not None and info["days_left"] >= 14:
                db.incident_resolve(f"cert:{key}", detail=f"证书已续期/有效期恢复：{key}（剩余 {info['days_left']} 天）")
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
                ret = self.inv.retention()
                db.cleanup_old(days_metrics=int(ret.get("metrics", 7)), days_checks=int(ret.get("checks", 30)),
                               days_events=int(ret.get("events", 90)), days_audit=int(ret.get("audit", 90)),
                               days_incidents=int(ret.get("incidents", 180)), days_task_runs=int(ret.get("task_runs", 180)),
                               days_notifications=int(ret.get("notifications", 30)))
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
            cron_expr = str(task.get("cron") or "").strip()
            if cron_expr:
                import cronutil
                due = cronutil.is_due(cron_expr, last, now)
            else:
                due = now - last >= int(task.get("interval_minutes") or 1440) * 60
            if due:
                self._task_running.add(tid)
                asyncio.create_task(self._run_due_task(task))

    async def _run_due_task(self, task: dict) -> None:
        # 调度器已占用 _task_running 锁；直接执行，避免再次经过 run_task 的重复执行检查。
        try:
            import tasks as tasks_mod
            await tasks_mod.execute_task(self, task, manual=False)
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
            asyncio.create_task(self._probe_loop()),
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