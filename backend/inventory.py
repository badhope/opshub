"""读取 inventory.yml（ops 的单一事实源）。"""
from __future__ import annotations

import os
import threading
from pathlib import Path

import yaml

DATA_DIR = Path(os.environ.get("OPSHUB_DATA", "/opt/opshub"))
INVENTORY_PATH = Path(os.environ.get("OPSHUB_INVENTORY", str(DATA_DIR / "inventory.yml")))


def _norm_server(raw: dict) -> dict:
    s = dict(raw)
    try:
        s["port"] = int(s.get("port", 22))
    except (TypeError, ValueError):
        s["port"] = 22
    if s.get("ssh_port") is not None:
        try:
            s["ssh_port"] = int(s["ssh_port"])
        except (TypeError, ValueError):
            s.pop("ssh_port", None)
    s["user"] = str(s.get("user") or "root")
    s["transport"] = str(s.get("transport") or "ssh")
    if s["transport"] not in ("ssh", "local"):
        raise ValueError(f"server {s.get('id', '?')}: transport 只能是 ssh 或 local")
    s["sudo"] = bool(s.get("sudo", False))
    s["enabled"] = bool(s.get("enabled", True))
    for key in ("tags", "units", "services", "quick_commands"):
        if not isinstance(s.get(key), list):
            s[key] = []
    for key in ("os_hint", "spec", "short", "provider", "desc"):
        s[key] = str(s.get(key) or "")
    for svc in s["services"]:
        es = svc.get("expect_status")
        if isinstance(es, int):
            svc["expect_status"] = [es]
        elif isinstance(es, str) and es.strip().isdigit():
            svc["expect_status"] = [int(es.strip())]
        elif isinstance(es, (list, tuple)):
            svc["expect_status"] = [int(x) if isinstance(x, str) and x.strip().isdigit() else x for x in es]
        svc.setdefault("id", svc.get("name", "svc"))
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
        servers = [_norm_server(s) for s in raw_servers if isinstance(s, dict)]
        data["servers"] = servers
        if not isinstance(data.get("certificates"), list):
            data["certificates"] = []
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