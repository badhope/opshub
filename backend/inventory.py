"""读取 inventory.yml（ops 的单一事实源；Pydantic v2 模型校验并归一化）。"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

DATA_DIR = Path(os.environ.get("OPSHUB_DATA", "/opt/opshub"))
INVENTORY_PATH = Path(os.environ.get("OPSHUB_INVENTORY", str(DATA_DIR / "inventory.yml")))
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:\-]+$")
ID_PAT = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"
UNIT_PAT = r"^[A-Za-z0-9@_.:\-]+$"


def _clean_error(e: ValidationError, prefix: str = "") -> ValueError:
    parts = []
    for err in e.errors():
        msg = str(err.get("msg") or "校验失败").removeprefix("Value error, ")
        loc = ".".join(str(x) for x in err.get("loc", ()) if x != "__root__")
        msg = f"{loc}: {msg}" if loc else msg
        if msg not in parts:
            parts.append(msg)
    text = f"{prefix}: {'；'.join(parts)}" if prefix else ("；".join(parts) or "校验失败")
    return ValueError(text)


class Loose(BaseModel):
    model_config = ConfigDict(extra="allow")


class UnitModel(Loose):
    name: str = Field(pattern=UNIT_PAT)
    scope: Literal["system", "user"] = "system"
    control: bool = True
    label: str = ""

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: Any) -> str:
        name = str(v or "").strip()
        if not UNIT_RE.match(name):
            raise ValueError(f"非法 systemd 单元名 {name!r}")
        return name


class NotificationModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    url: str = Field(pattern=r"^https?://")
    events: list[str] = Field(default_factory=list)
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True

    @field_validator("id", "url", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> str:
        return str(v or "").strip()

    @field_validator("events", mode="before")
    @classmethod
    def _events(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if not isinstance(v, list) or any(not isinstance(e, str) for e in v):
            raise ValueError("events 必须是字符串列表")
        return [e.strip() for e in v if e.strip()]

    @field_validator("headers", mode="before")
    @classmethod
    def _headers(cls, v: Any) -> dict[str, str]:
        if v is None:
            return {}
        if not isinstance(v, dict):
            raise ValueError("headers 必须是映射")
        return {str(k): str(x) for k, x in v.items()}


class ServiceModel(Loose):
    id: str = Field(default="", pattern=ID_PAT)
    name: str = ""
    unit: str | None = Field(default=None, pattern=UNIT_PAT)
    unit_scope: Literal["system", "user"] = "system"
    health_url: str = ""
    link: str = ""
    desc: str = ""
    expect_status: list[int] | None = None

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("services 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or d.get("name") or "").strip()
        d["name"] = str(d.get("name") or d["id"])
        d["unit_scope"] = str(d.get("unit_scope") or "system")
        d["health_url"] = str(d.get("health_url") or "").strip()
        d["link"], d["desc"] = str(d.get("link") or ""), str(d.get("desc") or "")
        d["unit"] = str(d.get("unit") or "").strip() or None
        es = d.get("expect_status")
        if isinstance(es, int):
            d["expect_status"] = [es]
        elif isinstance(es, str) and es.strip().isdigit():
            d["expect_status"] = [int(es.strip())]
        elif isinstance(es, (list, tuple)):
            d["expect_status"] = [int(x) if str(x).strip().isdigit() else x for x in es]
        else:
            d["expect_status"] = None
        return d

    @field_validator("health_url")
    @classmethod
    def _http(cls, v: str) -> str:
        if v and not v.startswith(("http://", "https://")):
            raise ValueError("health_url 必须是 http(s) 地址")
        return v


class QuickCommandModel(BaseModel):
    label: str = "快捷命令"
    cmd: str


class ServerModel(Loose):
    id: str = Field(pattern=ID_PAT)
    host: str = ""
    name: str = ""
    user: str = "root"
    transport: Literal["ssh", "local"] = "ssh"
    port: int = Field(22, ge=1, le=65535)
    ssh_port: int | None = Field(None, ge=1, le=65535)
    sudo: bool = False
    enabled: bool = True
    os_hint: str = ""
    spec: str = ""
    short: str = ""
    provider: str = ""
    desc: str = ""
    tags: list[str] = Field(default_factory=list)
    units: list[UnitModel] = Field(default_factory=list)
    services: list[ServiceModel] = Field(default_factory=list)
    quick_commands: list[QuickCommandModel] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("servers 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["host"] = str(d.get("host") or "").strip()
        d["name"] = str(d.get("name") or d["id"])
        d["user"], d["transport"] = str(d.get("user") or "root"), str(d.get("transport") or "ssh")
        return d

    @field_validator("os_hint", "spec", "short", "provider", "desc", mode="before")
    @classmethod
    def _text(cls, v: Any) -> str:
        return str(v or "")

    @field_validator("tags", mode="before")
    @classmethod
    def _tags(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("tags 必须是列表")
        return [str(t) for t in v]

    @field_validator("units", mode="before")
    @classmethod
    def _units(cls, v: Any) -> list[dict]:
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("units 必须是列表")
        out, seen = [], set()
        for raw in v:
            if isinstance(raw, str):
                item = {"name": raw.strip(), "scope": "system", "control": True, "label": ""}
            elif isinstance(raw, dict):
                item = {"name": str(raw.get("name") or "").strip(), "scope": str(raw.get("scope") or "system"),
                        "control": bool(raw.get("control", True)), "label": str(raw.get("label") or "")}
            else:
                raise ValueError("units 条目必须是字符串或映射")
            key = (item["name"], item["scope"])
            if key not in seen:
                seen.add(key)
                out.append(item)
        return out

    @field_validator("quick_commands", mode="before")
    @classmethod
    def _quick(cls, v: Any) -> list[dict]:
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("quick_commands 必须是列表")
        out = []
        for qc in v:
            if not isinstance(qc, dict) or not str(qc.get("cmd") or "").strip():
                raise ValueError("quick_commands 条目需要 cmd")
            out.append({"label": str(qc.get("label") or "快捷命令"), "cmd": str(qc["cmd"])})
        return out

    @model_validator(mode="after")
    def _check(self) -> "ServerModel":
        if not self.host:
            raise ValueError(f"server {self.id}: 缺少 host")
        seen: set[str] = set()
        for svc in self.services:
            if svc.id in seen:
                raise ValueError(f"server {self.id}: service id 重复 {svc.id}")
            seen.add(svc.id)
        return self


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
        servers, seen_ids = [], set()
        for idx, raw in enumerate(raw_servers, 1):
            try:
                srv = ServerModel.model_validate(raw).model_dump(exclude_none=True)
            except ValidationError as e:
                prefix = f"server {raw.get('id')}" if isinstance(raw, dict) and raw.get("id") else f"servers[{idx}]"
                raise _clean_error(e, prefix) from None
            if srv["id"] in seen_ids:
                raise ValueError(f"server id 重复：{srv['id']}")
            seen_ids.add(srv["id"])
            servers.append(srv)
        data["servers"] = servers
        certs = data.get("certificates") or []
        if not isinstance(certs, list) or any(not isinstance(c, str) or not c.strip() for c in certs):
            raise ValueError("inventory.certificates 必须是域名（字符串）列表")
        data["certificates"] = [c.strip() for c in certs]
        data["notifications"] = self._notifications(data.get("notifications"))
        with self._lock:
            self._data = data
            self._mtime = os.path.getmtime(self.path)

    @staticmethod
    def _notifications(raw: Any) -> list[dict]:
        if raw is None:
            return []
        if not isinstance(raw, list):
            raise ValueError("notifications 必须是列表")
        out, seen = [], set()
        for idx, item in enumerate(raw, 1):
            if not isinstance(item, dict):
                raise ValueError("notifications 条目必须是映射")
            d = dict(item)
            if not str(d.get("id") or "").strip():
                d["id"] = f"hook-{idx}"
            try:
                model = NotificationModel.model_validate(d)
            except ValidationError as e:
                raise _clean_error(e, "notifications") from None
            if model.id in seen:
                raise ValueError(f"notifications id 重复：{model.id}")
            seen.add(model.id)
            out.append(model.model_dump())
        return out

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
        return next((s for s in self.data["servers"] if s["id"] == sid), None)

    def services(self) -> list[tuple[dict, dict]]:
        return [(s, svc) for s in self.servers() for svc in s.get("services", [])]

    @staticmethod
    def service_key(server_id: str, svc_id: str) -> str:
        return f"{server_id}/{svc_id}"

    def all_units(self, server: dict) -> list[dict]:
        """合并 units 与 services 里声明的 unit，去重。"""
        seen = {}
        for u in server.get("units", []):
            item = {"name": u, "scope": "system", "control": True, "label": ""} if isinstance(u, str) else {
                "name": u["name"], "scope": u.get("scope", "system"), "control": u.get("control", True),
                "label": u.get("label", "")}
            seen[(item["name"], item["scope"])] = item
        for svc in server.get("services", []):
            unit = svc.get("unit")
            if not unit:
                continue
            key = (unit, svc.get("unit_scope", "system"))
            if key not in seen:
                seen[key] = {"name": unit, "scope": svc.get("unit_scope", "system"),
                             "control": svc.get("control", True), "label": svc.get("name", ""),
                             "service_id": svc.get("id")}
            else:
                seen[key].setdefault("service_id", svc.get("id"))
        return list(seen.values())

    def cert_hosts(self) -> list[str]:
        hosts: list[str] = []
        for h in self.data.get("certificates", []):
            if isinstance(h, str) and h and h not in hosts:
                hosts.append(h)
        return hosts