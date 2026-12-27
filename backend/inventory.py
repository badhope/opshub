"""读取 inventory.yml（ops 的单一事实源）。"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

import yaml

DATA_DIR = Path(os.environ.get("OPSHUB_DATA", "/opt/opshub"))
INVENTORY_PATH = Path(os.environ.get("OPSHUB_INVENTORY", str(DATA_DIR / "inventory.yml")))
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:\-]+$")


def _norm_units(raw_units, where: str) -> list[dict]:
    if not isinstance(raw_units, list):
        raise ValueError(f"{where}: units 必须是列表")
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for raw in raw_units:
        if isinstance(raw, str):
            name, scope, control, label = raw.strip(), "system", True, ""
        elif isinstance(raw, dict):
            name = str(raw.get("name") or "").strip()
            scope = str(raw.get("scope") or "system")
            control = bool(raw.get("control", True))
            label = str(raw.get("label") or "")
        else:
            raise ValueError(f"{where}: units 条目必须是字符串或映射")
        if not UNIT_RE.match(name):
            raise ValueError(f"{where}: 非法 systemd 单元名 {name!r}")
        if scope not in ("system", "user"):
            raise ValueError(f"{where}: 单元 {name} 的 scope 只能是 system/user")
        if (name, scope) in seen:
            continue
        seen.add((name, scope))
        out.append({"name": name, "scope": scope, "control": control, "label": label})
    return out


def _norm_notifications(raw) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("notifications 必须是列表")
    out: list[dict] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError("notifications 条目必须是映射")
        hid = str(item.get("id") or f"hook-{idx}").strip()
        if not ID_RE.match(hid):
            raise ValueError(f"notifications id 非法：{hid!r}")
        if hid in seen:
            raise ValueError(f"notifications id 重复：{hid}")
        seen.add(hid)
        url = str(item.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"notification {hid}: url 必须是 http(s) 地址")
        events = item.get("events") or []
        if not isinstance(events, list) or any(not isinstance(e, str) for e in events):
            raise ValueError(f"notification {hid}: events 必须是字符串列表")
        headers = item.get("headers") or {}
        if not isinstance(headers, dict):
            raise ValueError(f"notification {hid}: headers 必须是映射")
        out.append({
            "id": hid,
            "url": url,
            "events": [e.strip() for e in events if e.strip()],
            "headers": {str(k): str(v) for k, v in headers.items()},
            "enabled": bool(item.get("enabled", True)),
        })
    return out


def _norm_server(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("servers 条目必须是映射")
    s = dict(raw)
    sid = str(s.get("id") or "").strip()
    if not ID_RE.match(sid):
        raise ValueError(f"server id 非法：{raw.get('id')!r}（仅允许字母数字、_、-，1-64 位）")
    s["id"] = sid
    host = str(s.get("host") or "").strip()
    if not host:
        raise ValueError(f"server {sid}: 缺少 host")
    s["host"] = host
    s["name"] = str(s.get("name") or sid)
    s["user"] = str(s.get("user") or "root")
    s["transport"] = str(s.get("transport") or "ssh")
    if s["transport"] not in ("ssh", "local"):
        raise ValueError(f"server {sid}: transport 只能是 ssh 或 local")
    try:
        s["port"] = int(s.get("port", 22))
        if not 1 <= s["port"] <= 65535:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError(f"server {sid}: port 非法") from None
    if s.get("ssh_port") is not None:
        try:
            s["ssh_port"] = int(s["ssh_port"])
            if not 1 <= s["ssh_port"] <= 65535:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f"server {sid}: ssh_port 非法") from None
    s["sudo"] = bool(s.get("sudo", False))
    s["enabled"] = bool(s.get("enabled", True))
    for key in ("os_hint", "spec", "short", "provider", "desc"):
        s[key] = str(s.get(key) or "")
    if "tags" in s and not isinstance(s["tags"], list):
        raise ValueError(f"server {sid}: tags 必须是列表")
    s["tags"] = [str(t) for t in (s.get("tags") or [])]
    s["units"] = _norm_units(s.get("units") or [], f"server {sid}")

    raw_services = s.get("services") or []
    if not isinstance(raw_services, list):
        raise ValueError(f"server {sid}: services 必须是列表")
    services: list[dict] = []
    seen_svc: set[str] = set()
    for svc in raw_services:
        if not isinstance(svc, dict):
            raise ValueError(f"server {sid}: services 条目必须是映射")
        svc = dict(svc)
        svcid = str(svc.get("id") or svc.get("name") or "").strip()
        if not ID_RE.match(svcid):
            raise ValueError(f"server {sid}: service id 非法 {svcid!r}")
        if svcid in seen_svc:
            raise ValueError(f"server {sid}: service id 重复 {svcid}")
        seen_svc.add(svcid)
        svc["id"] = svcid
        svc["name"] = str(svc.get("name") or svcid)
        scope = str(svc.get("unit_scope") or "system")
        if scope not in ("system", "user"):
            raise ValueError(f"server {sid}/{svcid}: unit_scope 只能是 system/user")
        svc["unit_scope"] = scope
        if svc.get("unit") and not UNIT_RE.match(str(svc["unit"])):
            raise ValueError(f"server {sid}/{svcid}: 非法 systemd 单元名 {svc['unit']!r}")
        url = str(svc.get("health_url") or "").strip()
        if url and not url.startswith(("http://", "https://")):
            raise ValueError(f"server {sid}/{svcid}: health_url 必须是 http(s) 地址")
        svc["health_url"] = url
        svc["link"] = str(svc.get("link") or "")
        svc["desc"] = str(svc.get("desc") or "")
        es = svc.get("expect_status")
        if isinstance(es, int):
            svc["expect_status"] = [es]
        elif isinstance(es, str) and es.strip().isdigit():
            svc["expect_status"] = [int(es.strip())]
        elif isinstance(es, (list, tuple)):
            svc["expect_status"] = [int(x) if isinstance(x, str) and x.strip().isdigit() else x for x in es]
        services.append(svc)
    s["services"] = services

    raw_quick = s.get("quick_commands") or []
    if not isinstance(raw_quick, list):
        raise ValueError(f"server {sid}: quick_commands 必须是列表")
    quick: list[dict] = []
    for qc in raw_quick:
        if not isinstance(qc, dict) or not str(qc.get("cmd") or "").strip():
            raise ValueError(f"server {sid}: quick_commands 条目需要 cmd")
        quick.append({"label": str(qc.get("label") or "快捷命令"), "cmd": str(qc["cmd"])})
    s["quick_commands"] = quick
    return s

class Inventory:
    def __init__(self, path: Path | None = None):
        self.path = path or INVENTORY_PATH
        self._lock = threading.Lock()
        self._mtime = 0.0
        self._data: dict = {}
        self.reload()

    def reload(self) -> None:
        with open(self.path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            raise ValueError("inventory 顶层必须是 YAML 映射")
        raw_servers = data.get("servers") or []
        if not isinstance(raw_servers, list):
            raise ValueError("inventory.servers 必须是列表")
        servers = [_norm_server(s) for s in raw_servers]
        seen_ids: set[str] = set()
        for srv in servers:
            if srv["id"] in seen_ids:
                raise ValueError(f"server id 重复：{srv['id']}")
            seen_ids.add(srv["id"])
        data["servers"] = servers
        certs = data.get("certificates") or []
        if not isinstance(certs, list) or any(not isinstance(c, str) or not c.strip() for c in certs):
            raise ValueError("inventory.certificates 必须是域名（字符串）列表")
        data["certificates"] = [c.strip() for c in certs]
        data["notifications"] = _norm_notifications(data.get("notifications"))
        with self._lock:
            self._data = data
            self._mtime = os.path.getmtime(self.path)

    def maybe_reload(self) -> None:
        try:
            mtime = os.path.getmtime(self.path)
        except OSError:
            return
        if mtime == self._mtime:
            return
        try:
            self.reload()
        except Exception as e:  # 编辑错误时保留上一份有效清单，避免正在运行的控制台 500
            self._mtime = mtime
            print(f"[opshub] inventory 重载失败，继续使用上一份有效清单：{e}", flush=True)

    @property
    def data(self) -> dict:
        self.maybe_reload()
        return self._data

    def servers(self, include_disabled: bool = False) -> list[dict]:
        return [s for s in self.data["servers"] if include_disabled or s.get("enabled", True)]

    def server(self, sid: str) -> dict | None:
        for s in self.data["servers"]:
            if s["id"] == sid:
                return s
        return None

    def services(self) -> list[tuple[dict, dict]]:
        out = []
        for s in self.servers():
            for svc in s.get("services", []):
                out.append((s, svc))
        return out

    @staticmethod
    def service_key(server_id: str, svc_id: str) -> str:
        return f"{server_id}/{svc_id}"

    def all_units(self, server: dict) -> list[dict]:
        """合并 units 与 services 里声明的 unit，去重。"""
        seen = {}
        for u in server.get("units", []):
            if isinstance(u, str):
                item = {"name": u, "scope": "system", "control": True, "label": ""}
            else:
                item = {
                    "name": u["name"],
                    "scope": u.get("scope", "system"),
                    "control": u.get("control", True),
                    "label": u.get("label", ""),
                }
            seen[(item["name"], item["scope"])] = item
        for svc in server.get("services", []):
            unit = svc.get("unit")
            if unit:
                key = (unit, svc.get("unit_scope", "system"))
                if key not in seen:
                    seen[key] = {
                        "name": unit,
                        "scope": svc.get("unit_scope", "system"),
                        "control": svc.get("control", True),
                        "label": svc.get("name", ""),
                        "service_id": svc.get("id"),
                    }
                else:
                    seen[key].setdefault("service_id", svc.get("id"))
        return list(seen.values())

    def cert_hosts(self) -> list[str]:
        hosts: list[str] = []
        for h in self.data.get("certificates", []):
            if isinstance(h, str) and h and h not in hosts:
                hosts.append(h)
        return hosts