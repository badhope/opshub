"""读取 inventory.yml（ops 的单一事实源；Pydantic v2 模型校验并归一化）。"""
from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import yaml

import cronutil
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

DATA_DIR = Path(os.environ.get("OPSHUB_DATA", "/opt/opshub"))
INVENTORY_PATH = Path(os.environ.get("OPSHUB_INVENTORY", str(DATA_DIR / "inventory.yml")))
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:\-]+$")
ID_PAT = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"
UNIT_PAT = r"^[A-Za-z0-9@_.:\-]+$"


SERVICE_TYPES = ("http", "tcp", "ping", "dns", "push", "tls", "mysql", "postgresql", "redis",
                 "mqtt", "smtp", "ftp", "sftp", "websocket", "docker")
DNS_RECORDS = ("A", "AAAA", "CNAME", "MX", "TXT", "NS", "SRV", "CAA")


def is_monitored(svc: dict) -> bool:
    """服务是否配置了可执行的监控/探针（http/websocket 需要健康地址，其余类型配置即启用）。"""
    kind = svc.get("type") or "http"
    if kind == "http":
        return bool(svc.get("health_url"))
    if kind == "websocket":
        return bool(svc.get("health_url"))
    return kind in SERVICE_TYPES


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


NOTIFY_TYPES = ("webhook", "feishu", "wecom", "dingtalk", "email", "bark", "telegram", "serverchan", "pushplus", "ntfy",
                "slack", "discord", "teams", "googlechat", "gotify", "pushover", "pagerduty", "opsgenie", "matrix",
                "mattermost", "rocketchat", "nextcloud", "pushbullet", "pushdeer", "wxpusher", "resend", "line")


class NotificationModel(Loose):
    id: str = Field(pattern=ID_PAT)
    type: str = "webhook"
    url: str = ""
    events: list[str] = Field(default_factory=list)
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    # 邮件 SMTP
    smtp_host: str = ""
    smtp_port: int = Field(465, ge=1, le=65535)
    smtp_secure: Literal["ssl", "starttls", "none"] = "ssl"
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    smtp_to: list[str] = Field(default_factory=list)
    subject_prefix: str = "[OpsHub]"
    # 机器人 / 推送
    secret: str = ""          # 钉钉加签 / ntfy token 等
    token: str = ""           # Telegram / PushPlus / ServerChan
    chat_id: str = ""         # Telegram
    api_base: str = ""        # Telegram / Bark 可选自定义 API 根
    topic: str = ""           # ntfy topic（也可直接写在 url）
    group: str = ""           # Bark group
    title_template: str = ""  # 可选通知标题模板，支持 {{site}} {{level}} {{kind}} {{message}} {{time}}
    body_template: str = ""   # 可选通知正文模板

    @field_validator("id", "url", "smtp_host", "smtp_user", "smtp_pass", "smtp_from", "subject_prefix",
                     "secret", "token", "chat_id", "api_base", "topic", "group",
                     "title_template", "body_template", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> str:
        return str(v or "").strip()

    @field_validator("smtp_to", mode="before")
    @classmethod
    def _to(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            return [x.strip() for x in v.replace(";", ",").split(",") if x.strip()]
        if not isinstance(v, (list, tuple)):
            raise ValueError("smtp_to 必须是邮箱或邮箱列表")
        return [str(x).strip() for x in v if str(x).strip()]

    @model_validator(mode="after")
    def _check_target(self) -> "NotificationModel":
        t = self.type
        if t in ("webhook", "feishu", "wecom", "dingtalk"):
            if not self.url.startswith(("http://", "https://")):
                raise ValueError(f"type={t} 需要 http(s) url")
        elif t == "ntfy":
            if not (self.url.startswith(("http://", "https://")) or (self.api_base.startswith(("http://", "https://")) and self.topic)):
                raise ValueError("type=ntfy 需要 http(s) url 或 api_base + topic")
        elif t == "email":
            if not self.smtp_host:
                raise ValueError("type=email 需要 smtp_host")
            if not self.smtp_to:
                raise ValueError("type=email 需要 smtp_to 收件人")
        elif t == "bark":
            if not (self.token or self.url):
                raise ValueError("type=bark 需要 token（Bark key）或 url")
        elif t == "telegram":
            if not (self.token and self.chat_id):
                raise ValueError("type=telegram 需要 token 与 chat_id")
        elif t == "serverchan":
            if not (self.token or self.url):
                raise ValueError("type=serverchan 需要 token（SendKey）或 url")
        elif t == "pushplus":
            if not self.token:
                raise ValueError("type=pushplus 需要 token")
        elif t in ("slack", "discord", "teams", "googlechat", "mattermost", "rocketchat"):
            if not self.url.startswith(("http://", "https://")):
                raise ValueError(f"type={t} 需要 http(s) url")
        elif t == "gotify":
            if not (self.url or (self.api_base and self.token)):
                raise ValueError("type=gotify 需要 url 或 api_base + token")
        elif t in ("matrix", "nextcloud"):
            if not (self.url.startswith(("http://", "https://")) and self.token and self.chat_id):
                raise ValueError(f"type={t} 需要 url、token 与 chat_id（房间/会话 id）")
        elif t in ("pushover", "pagerduty", "opsgenie", "pushbullet", "pushdeer", "wxpusher", "resend", "line"):
            if not (self.token or self.url):
                raise ValueError(f"type={t} 需要 token（或 webhook url）")
            if t == "line" and not (self.token and self.chat_id):
                raise ValueError("type=line 需要 channel access token 与 chat_id（用户/群组 id）")
        else:
            # 长尾 provider：统一走通用 HTTP/JSON 适配器，必须配置 http(s) url
            if not self.url.startswith(("http://", "https://")):
                raise ValueError(f"type={t} 为长尾通用适配器，需要 http(s) url（可配 headers/title_template/body_template）")
        return self

    @field_validator("type", mode="before")
    @classmethod
    def _type(cls, v: Any) -> str:
        t = str(v or "webhook").strip().lower()
        return t or "webhook"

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


class NotifyGroupModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    name: str = ""
    enabled: bool = True
    hooks: list[str] = Field(default_factory=list)
    levels: list[str] = Field(default_factory=lambda: ["*"])
    servers: list[str] = Field(default_factory=lambda: ["*"])
    kinds: list[str] = Field(default_factory=lambda: ["*"])
    services: list[str] = Field(default_factory=lambda: ["*"])
    escalate_after_minutes: int = Field(0, ge=0, le=1440)
    escalate_hooks: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("notification_groups 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["name"] = str(d.get("name") or d["id"]).strip()
        for key in ("hooks", "levels", "servers", "kinds", "services", "escalate_hooks"):
            v = d.get(key)
            if isinstance(v, str):
                v = [x.strip() for x in v.split(",") if x.strip()]
            if key in ("hooks", "escalate_hooks"):
                v = v or []
            if v is None:
                v = ["*"] if key in ("levels", "servers", "kinds", "services") else []
            if not isinstance(v, (list, tuple)):
                raise ValueError(f"notification_groups.{key} 必须是列表")
            d[key] = [str(x).strip() for x in v if str(x).strip()]
        en = d.get("enabled", True)
        d["enabled"] = en if isinstance(en, bool) else str(en).strip().lower() in ("1", "true", "yes", "on")
        try:
            d["escalate_after_minutes"] = int(d.get("escalate_after_minutes", 0) or 0)
        except (TypeError, ValueError):
            raise ValueError("escalate_after_minutes 必须是整数")
        return d

    @model_validator(mode="after")
    def _check(self) -> "NotifyGroupModel":
        if not self.hooks:
            raise ValueError("notification_groups.hooks 不能为空")
        return self


class StatusPageModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    slug: str = ""
    title: str = ""
    description: str = ""
    logo: str = ""
    services: list[str] = Field(default_factory=lambda: ["*"])
    show_incidents: bool = False
    custom_css: str = ""
    theme: Literal["list", "regions"] = "list"
    regions: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("status_pages 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or d.get("slug") or "").strip()
        slug = str(d.get("slug") or d["id"]).strip().lower()
        d["slug"] = slug
        d["title"] = str(d.get("title") or d.get("name") or d["slug"]).strip()
        d["description"] = str(d.get("description") or "").strip()
        d["logo"] = str(d.get("logo") or "").strip()
        for key in ("services",):
            v = d.get(key)
            if isinstance(v, str):
                v = [x.strip() for x in v.split(",") if x.strip()]
            if v is None:
                v = ["*"]
            if not isinstance(v, (list, tuple)) or not v:
                raise ValueError("status_pages.services 必须是服务 id 列表或 ['*']")
            d[key] = [str(x).strip() for x in v if str(x).strip()]
        for key in ("show_incidents", "enabled"):
            v = d.get(key, key == "enabled")
            d[key] = v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "yes", "on")
        d["custom_css"] = str(d.get("custom_css") or "")[:4000]
        th = str(d.get("theme") or "list").strip().lower()
        d["theme"] = th if th in ("list", "regions") else "list"
        reg = d.get("regions") or {}
        if not isinstance(reg, dict):
            reg = {}
        d["regions"] = {str(k)[:60]: str(v)[:60] for k, v in list(reg.items())[:50]}
        return d

    @model_validator(mode="after")
    def _check(self) -> "StatusPageModel":
        if not re.match(r"^[a-z0-9][a-z0-9-]{1,31}$", self.slug or ""):
            raise ValueError("status_pages.slug 需为 2-32 位小写字母/数字/连字符")
        if self.logo and not self.logo.startswith(("http://", "https://", "/")):
            raise ValueError("status_pages.logo 必须是 http(s) 地址或站内路径")
        return self


class ServiceModel(Loose):
    id: str = Field(default="", pattern=ID_PAT)
    name: str = ""
    unit: str | None = Field(default=None, pattern=UNIT_PAT)
    unit_scope: Literal["system", "user"] = "system"
    health_url: str = ""
    link: str = ""
    desc: str = ""
    expect_status: list[int] | None = None
    public: bool = False
    retries: int = Field(1, ge=0, le=5)
    group: str = ""
    icon: str = ""
    order: int = 0
    tags: list[str] = Field(default_factory=list)
    # 监控类型与高级参数（http 兼容旧配置；其余为主动/被动探针）
    type: Literal["http", "tcp", "ping", "dns", "push", "tls", "mysql", "postgresql", "redis",
                  "mqtt", "smtp", "ftp", "sftp", "websocket", "docker", "udp", "memcached", "imap",
                  "pop3", "amqp", "mongodb", "grpc", "kafka", "rabbitmq", "steam"] = "http"
    method: Literal["GET", "HEAD", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    body: str = ""
    expect_json: dict[str, Any] = Field(default_factory=dict)
    target_host: str = ""
    port: int | None = None
    record: Literal["A", "AAAA", "CNAME", "MX", "TXT", "NS", "SRV", "CAA"] = "A"
    push_token: str = ""
    grace_minutes: int = Field(5, ge=1, le=1440)
    # 高级协议/条件/调度参数
    username: str = ""
    password: str = ""
    password_vault_id: int | None = None
    timeout_seconds: int = Field(8, ge=1, le=30)
    max_response_kb: int = Field(64, ge=1, le=1024)
    follow_redirects: bool = False
    ignore_tls: bool = False
    save_response_sample: bool = False
    interval_seconds: int = Field(40, ge=10, le=3600)
    probe_from: str = ""
    container: str = ""
    stack: str = ""
    conditions: dict[str, Any] = Field(default_factory=dict)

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
        d["group"] = str(d.get("group") or "").strip()
        d["icon"] = str(d.get("icon") or "").strip()
        tags = d.get("tags") or []
        if isinstance(tags, str):
            tags = [x.strip() for x in tags.split(",") if x.strip()]
        if not isinstance(tags, (list, tuple)):
            raise ValueError("tags 必须是字符串列表")
        d["tags"] = [str(x).strip() for x in tags if str(x).strip()]
        try:
            d["order"] = int(d.get("order", 0) or 0)
        except (TypeError, ValueError):
            raise ValueError("order 必须是整数")
        kind = str(d.get("type") or "http").strip().lower()
        if kind == "icmp":
            kind = "ping"
        d["type"] = kind
        d["method"] = str(d.get("method") or "GET").strip().upper()
        hdrs = d.get("headers") or {}
        if not isinstance(hdrs, dict):
            raise ValueError("headers 必须是映射")
        d["headers"] = {str(k): str(v) for k, v in hdrs.items()}
        d["body"] = str(d.get("body") or "")
        ej = d.get("expect_json") or {}
        if not isinstance(ej, dict):
            raise ValueError("expect_json 必须是 路径→期望值 映射")
        d["expect_json"] = ej
        d["target_host"] = str(d.get("target_host") or "").strip()
        pv = d.get("port")
        if pv in ("", None):
            d["port"] = None
        else:
            try:
                d["port"] = int(pv)
            except (TypeError, ValueError):
                raise ValueError("port 必须是 1-65535 的整数")
        d["record"] = str(d.get("record") or "A").strip().upper()
        d["push_token"] = str(d.get("push_token") or "").strip()
        try:
            d["grace_minutes"] = int(d.get("grace_minutes", 5) or 5)
        except (TypeError, ValueError):
            raise ValueError("grace_minutes 必须是 1-1440 的整数")
        d["username"] = str(d.get("username") or "")
        d["password"] = str(d.get("password") or "")
        pv_id = d.get("password_vault_id")
        if pv_id in ("", None):
            d["password_vault_id"] = None
        else:
            try:
                d["password_vault_id"] = int(pv_id)
            except (TypeError, ValueError):
                raise ValueError("password_vault_id 必须是整数")
        for key in ("timeout_seconds", "max_response_kb", "interval_seconds"):
            default = {"timeout_seconds": 8, "max_response_kb": 64, "interval_seconds": 40}[key]
            try:
                d[key] = int(d.get(key, default) if d.get(key) not in ("", None) else default)
            except (TypeError, ValueError):
                raise ValueError(f"{key} 必须是整数")
        for key in ("follow_redirects", "ignore_tls", "save_response_sample"):
            v = d.get(key, False)
            d[key] = v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "yes", "on")
        d["probe_from"] = str(d.get("probe_from") or "").strip()
        d["container"] = str(d.get("container") or "").strip()
        d["stack"] = str(d.get("stack") or "").strip()
        cond = d.get("conditions")
        if cond in (None, {}):
            d["conditions"] = {}
        elif isinstance(cond, list):
            d["conditions"] = {"mode": "all", "rules": cond}
        elif isinstance(cond, dict):
            rules = cond.get("rules") or []
            if not isinstance(rules, list) or any(not isinstance(r, dict) for r in rules):
                raise ValueError("conditions.rules 必须是条件对象列表")
            mode = str(cond.get("mode") or "all").lower()
            if mode not in ("all", "any"):
                raise ValueError("conditions.mode 只能是 all 或 any")
            d["conditions"] = {"mode": mode, "rules": rules}
        else:
            raise ValueError("conditions 必须是条件列表或 {mode, rules} 映射")
        pub = d.get("public", False)
        d["public"] = pub if isinstance(pub, bool) else str(pub).strip().lower() in ("1", "true", "yes", "on")
        try:
            d["retries"] = int(d.get("retries", 1))
        except (TypeError, ValueError):
            raise ValueError("retries 必须是 0-5 的整数")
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
        if v and not v.startswith(("http://", "https://", "ws://", "wss://")):
            raise ValueError("health_url 必须是 http(s) 或 ws(s) 地址")
        return v

    @model_validator(mode="after")
    def _check_type(self) -> "ServiceModel":
        host_ok = bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9.:_-]{0,252}$", self.target_host or ""))
        if self.type == "http":
            if self.health_url and not self.health_url.startswith(("http://", "https://")):
                raise ValueError("type=http 的 health_url 必须是 http(s) 地址")
        elif self.type in ("tcp", "ping", "dns", "tls", "mysql", "postgresql", "redis", "mqtt",
                           "smtp", "ftp", "sftp", "udp", "memcached", "imap", "pop3", "amqp",
                           "mongodb", "grpc", "kafka", "rabbitmq", "steam"):
            if not host_ok:
                raise ValueError(f"type={self.type} 需要合法的 target_host（域名或 IP）")
            if self.type in ("tcp", "udp", "memcached", "imap", "pop3", "amqp", "mongodb", "grpc", "kafka", "rabbitmq", "steam") and (self.port is None or not (1 <= self.port <= 65535)):
                raise ValueError(f"type={self.type} 需要 port（1-65535）")
            if self.port is not None and not (1 <= self.port <= 65535):
                raise ValueError("port 必须是 1-65535 的整数")
        elif self.type == "websocket":
            if not (self.health_url.startswith("ws://") or self.health_url.startswith("wss://")):
                raise ValueError("type=websocket 需要 ws:// 或 wss:// 的 health_url")
        elif self.type == "docker":
            ref = self.container or self.stack
            if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$", ref or ""):
                raise ValueError("type=docker 需要 container 或 stack（1-100 位字母数字_.-）")
        elif self.type == "push":
            if not re.match(r"^[A-Za-z0-9_-]{8,64}$", self.push_token or ""):
                raise ValueError("type=push 需要 8-64 位 push_token（字母/数字/下划线/连字符）")
        if self.probe_from and not ID_RE.match(self.probe_from):
            raise ValueError("probe_from 必须是服务器 id")
        if self.password_vault_id is not None and self.password_vault_id < 1:
            raise ValueError("password_vault_id 必须是正整数")
        return self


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


class AlertModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    metric: Literal["cpu", "mem_pct", "disk_pct", "swap_pct", "load1", "load5", "load15", "net_rx_bps", "net_tx_bps",
                    "temp_max", "disk_read_bps", "disk_write_bps", "battery_pct", "smart_ok", "zfs_ok"]
    op: Literal["ge", "gt", "le", "lt", "eq"] = "ge"
    threshold: float = Field(..., gt=0)
    sustain: int = Field(120, ge=0, le=86400)
    level: Literal["warning", "critical"] = "warning"
    label: str = ""
    servers: list[str] = Field(default_factory=lambda: ["*"])
    enabled: bool = True

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("alerts 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["metric"] = str(d.get("metric") or "cpu").strip()
        d["op"] = str(d.get("op") or "ge").strip().lower()
        d["label"] = str(d.get("label") or "").strip()
        try:
            d["threshold"] = float(d.get("threshold"))
        except (TypeError, ValueError):
            raise ValueError("threshold 必须是正数")
        try:
            d["sustain"] = int(d.get("sustain", 120))
        except (TypeError, ValueError):
            raise ValueError("sustain 必须是秒数")
        d["level"] = str(d.get("level") or "warning").strip().lower()
        srv = d.get("servers", ["*"])
        if isinstance(srv, str):
            srv = [x.strip() for x in srv.split(",") if x.strip()]
        if not isinstance(srv, (list, tuple)) or not srv:
            raise ValueError("servers 必须是 [\"*\"] 或服务器 id 列表")
        out_srv = []
        for item in srv:
            item = str(item).strip()
            if item != "*" and not ID_RE.match(item):
                raise ValueError(f"alerts.servers 中的服务器 id 非法：{item!r}")
            out_srv.append(item)
        d["servers"] = out_srv
        en = d.get("enabled", True)
        d["enabled"] = en if isinstance(en, bool) else str(en).strip().lower() in ("1", "true", "yes", "on")
        return d


DEFAULT_ALERTS: list[dict] = [
    {"id": "disk-critical", "metric": "disk_pct", "threshold": 95, "sustain": 60, "level": "critical", "label": "磁盘使用率严重过高", "servers": ["*"], "enabled": True},
    {"id": "cpu-high", "metric": "cpu", "threshold": 90, "sustain": 120, "level": "critical", "label": "CPU 使用率过高", "servers": ["*"], "enabled": True},
    {"id": "mem-high", "metric": "mem_pct", "threshold": 90, "sustain": 180, "level": "warning", "label": "内存使用率过高", "servers": ["*"], "enabled": True},
    {"id": "disk-high", "metric": "disk_pct", "threshold": 85, "sustain": 300, "level": "warning", "label": "磁盘使用率过高", "servers": ["*"], "enabled": True},
    {"id": "load1-high", "metric": "load1", "threshold": 8, "sustain": 300, "level": "warning", "label": "1 分钟平均负载过高", "servers": ["*"], "enabled": True},
    {"id": "swap-high", "metric": "swap_pct", "threshold": 85, "sustain": 300, "level": "warning", "label": "Swap 使用率过高", "servers": ["*"], "enabled": True, "op": "ge"},
    {"id": "temp-high", "metric": "temp_max", "threshold": 80, "sustain": 120, "level": "warning", "label": "系统温度过高", "servers": ["*"], "enabled": True, "op": "ge"},
    {"id": "smart-failed", "metric": "smart_ok", "threshold": 1, "sustain": 0, "level": "critical", "label": "磁盘 SMART 健康异常", "servers": ["*"], "enabled": True, "op": "lt"},
    {"id": "zfs-degraded", "metric": "zfs_ok", "threshold": 1, "sustain": 0, "level": "warning", "label": "ZFS 存储池异常", "servers": ["*"], "enabled": True, "op": "lt"},
]


def _valid_hhmm(v: str) -> bool:
    return bool(re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(v or "").strip()))


def parse_iso_ts(v: str) -> int:
    """解析 ISO8601 时间为 Unix 秒；无时区按本机时区。"""
    text = str(v or "").strip()
    if not text:
        raise ValueError("时间为空")
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return int(dt.timestamp())


def _minutes(hhmm: str) -> int:
    h, m = str(hhmm).split(":", 1)
    return int(h) * 60 + int(m)


def daily_window_hit(now: int, start: str, end: str, weekdays: list[int] | None = None,
                     days_of_month: list[int] | None = None) -> bool:
    """判断本地时间 now 是否处于每日重复窗口（支持跨午夜与按星期/日期过滤）。"""
    dt = datetime.fromtimestamp(now)
    sm, em, nm = _minutes(start), _minutes(end), dt.hour * 60 + dt.minute
    if sm == em:
        return False
    cross = em < sm
    if cross:
        time_hit = nm >= sm or nm < em
    else:
        time_hit = sm <= nm < em
    if not time_hit:
        return False
    weekdays = weekdays or []
    days_of_month = days_of_month or []
    if days_of_month and dt.day not in days_of_month:
        if not (cross and nm < em):
            return False
    if weekdays:
        today = dt.isoweekday()
        prev_day = 6 if today == 1 else today - 1
        if cross and nm < em:
            if prev_day not in weekdays:
                return False
        elif today not in weekdays:
            return False
    return True


class MaintenanceModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    name: str = ""
    description: str = ""
    enabled: bool = True
    public: bool = True
    start: str = ""
    end: str = ""
    daily_start: str = ""
    daily_end: str = ""
    weekdays: list[int] = Field(default_factory=list)
    days_of_month: list[int] = Field(default_factory=list)
    servers: list[str] = Field(default_factory=lambda: ["*"])
    services: list[str] = Field(default_factory=lambda: ["*"])
    kinds: list[str] = Field(default_factory=lambda: ["*"])

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("maintenance 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["name"] = str(d.get("name") or d["id"]).strip()
        d["description"] = str(d.get("description") or "")
        pub = d.get("public", True)
        d["public"] = pub if isinstance(pub, bool) else str(pub).strip().lower() in ("1", "true", "yes", "on")
        d["start"], d["end"] = str(d.get("start") or "").strip(), str(d.get("end") or "").strip()
        d["daily_start"], d["daily_end"] = str(d.get("daily_start") or "").strip(), str(d.get("daily_end") or "").strip()
        for k in ("servers", "services", "kinds"):
            val = d.get(k, ["*"])
            if isinstance(val, str):
                val = [x.strip() for x in val.split(",") if x.strip()]
            if val is None:
                val = ["*"]
            if not isinstance(val, (list, tuple)) or not val:
                raise ValueError(f"{k} 必须是列表")
            d[k] = [str(x).strip() for x in val if str(x).strip()]
        if not d["servers"]:
            d["servers"] = ["*"]
        if not d["services"]:
            d["services"] = ["*"]
        if not d["kinds"]:
            d["kinds"] = ["*"]
        return d

    @model_validator(mode="after")
    def _check_window(self) -> "MaintenanceModel":
        one_off = bool(self.start or self.end)
        daily = bool(self.daily_start or self.daily_end)
        if not one_off and not daily:
            raise ValueError("需要 start/end 或 daily_start/daily_end")
        if one_off:
            if not (self.start and self.end):
                raise ValueError("start 与 end 需同时提供")
            try:
                a, b = parse_iso_ts(self.start), parse_iso_ts(self.end)
            except ValueError as e:
                raise ValueError(f"时间格式应为 ISO8601：{e}") from None
            if b <= a:
                raise ValueError("end 必须晚于 start")
        if daily:
            if not (_valid_hhmm(self.daily_start) and _valid_hhmm(self.daily_end)):
                raise ValueError("daily_start/daily_end 格式应为 HH:MM")
        if any(w < 1 or w > 7 for w in self.weekdays):
            raise ValueError("weekdays 取值 1-7（周一=1）")
        if any(d < 1 or d > 31 for d in self.days_of_month):
            raise ValueError("days_of_month 取值 1-31")
        return self


class QuietHoursModel(BaseModel):
    enabled: bool = False
    start: str = "23:00"
    end: str = "07:00"
    weekdays: list[int] = Field(default_factory=list)
    levels: list[str] = Field(default_factory=lambda: ["*"])

    @model_validator(mode="after")
    def _check(self) -> "QuietHoursModel":
        if not (_valid_hhmm(self.start) and _valid_hhmm(self.end)):
            raise ValueError("quiet_hours.start/end 格式应为 HH:MM")
        if any(w < 1 or w > 7 for w in self.weekdays):
            raise ValueError("quiet_hours.weekdays 取值 1-7（周一=1）")
        bad = [x for x in self.levels if x not in ("*", "info", "warning", "critical")]
        if bad:
            raise ValueError(f"quiet_hours.levels 不支持：{bad}")
        return self


class TaskModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    name: str = ""
    type: Literal["backup", "refresh", "diagnose", "quick", "db_backup", "file_backup", "remote_sync",
                  "ssl_renew", "docker_prune", "website_check", "procedure", "ddns_update"] = "backup"
    enabled: bool = True
    interval_minutes: int = Field(1440, ge=1, le=43200)
    cron: str = ""
    # 新任务类型的可选参数
    kind: str = "mysql"
    database: str = ""
    container: str = ""
    backup_file: str = ""
    target_id: str = ""
    domain: str = ""
    webroot: str = "/var/www/certbot"
    procedure_id: int | None = None
    ddns_id: int | None = None
    server_id: str = "*"
    index: int | None = None

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("tasks 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["name"] = str(d.get("name") or d["id"]).strip()
        d["type"] = str(d.get("type") or "backup").strip().lower()
        d["server_id"] = str(d.get("server_id") or "*").strip()
        d["cron"] = str(d.get("cron") or "").strip()
        if d.get("index") in ("", None):
            d["index"] = None
        return d

    @model_validator(mode="after")
    def _check(self) -> "TaskModel":
        if self.server_id != "*" and not ID_RE.match(self.server_id):
            raise ValueError("server_id 必须是 * 或服务器 id")
        if self.type == "quick":
            if self.server_id == "*":
                raise ValueError("quick 任务必须指定 server_id")
            if self.index is None or self.index < 0:
                raise ValueError("quick 任务需要非负 index（服务器 quick_commands 下标）")
        if self.cron:
            try:
                cronutil.validate_cron(self.cron)
            except cronutil.CronError as e:
                raise ValueError(f"cron 表达式非法：{e}") from None
        if self.type in ("db_backup", "file_backup", "remote_sync", "ssl_renew", "website_check") and self.server_id == "*":
            raise ValueError(f"{self.type} 任务必须指定 server_id")
        if self.type == "procedure" and not self.procedure_id:
            raise ValueError("procedure 任务需要 procedure_id")
        if self.type == "ddns_update" and not self.ddns_id:
            raise ValueError("ddns_update 任务需要 ddns_id")
        return self


DEFAULT_TASKS: list[dict] = [
    {"id": "daily-backup", "name": "每日数据库备份", "type": "backup", "enabled": True,
     "interval_minutes": 1440, "server_id": "*", "index": None},
]


class ProbeTargetModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    name: str = ""
    type: Literal["tcp", "ping", "http"] = "tcp"
    host: str = ""
    port: int | None = None
    url: str = ""
    expect_status: list[int] | None = None
    timeout_seconds: int = Field(5, ge=1, le=20)

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("probes.targets 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["name"] = str(d.get("name") or d["id"]).strip()
        d["type"] = str(d.get("type") or "tcp").strip().lower()
        d["host"] = str(d.get("host") or "").strip()
        d["url"] = str(d.get("url") or "").strip()
        pv = d.get("port")
        if pv in ("", None):
            d["port"] = None
        else:
            try:
                d["port"] = int(pv)
            except (TypeError, ValueError):
                raise ValueError("port 必须是 1-65535 的整数")
        es = d.get("expect_status")
        if isinstance(es, int):
            d["expect_status"] = [es]
        elif isinstance(es, (list, tuple)):
            d["expect_status"] = [int(x) for x in es if str(x).strip().isdigit()]
        else:
            d["expect_status"] = None
        try:
            d["timeout_seconds"] = int(d.get("timeout_seconds", 5) or 5)
        except (TypeError, ValueError):
            raise ValueError("timeout_seconds 必须是整数")
        return d

    @model_validator(mode="after")
    def _check(self) -> "ProbeTargetModel":
        if self.type == "tcp":
            if not self.host or self.port is None or not (1 <= self.port <= 65535):
                raise ValueError("target type=tcp 需要 host 与 port（1-65535）")
        elif self.type == "ping":
            if not self.host:
                raise ValueError("target type=ping 需要 host")
        elif self.type == "http":
            if not self.url.startswith(("http://", "https://")):
                raise ValueError("target type=http 需要 http(s) url")
        return self


class NetworkProbeModel(BaseModel):
    id: str = Field(pattern=ID_PAT)
    name: str = ""
    enabled: bool = True
    sources: list[str] = Field(default_factory=list)
    targets: list[ProbeTargetModel] = Field(default_factory=list)
    interval_seconds: int = Field(60, ge=15, le=3600)

    @model_validator(mode="before")
    @classmethod
    def _pre(cls, data: Any) -> dict:
        if not isinstance(data, dict):
            raise ValueError("probes 条目必须是映射")
        d = dict(data)
        d["id"] = str(d.get("id") or "").strip()
        d["name"] = str(d.get("name") or d["id"]).strip()
        src = d.get("sources") or []
        if isinstance(src, str):
            src = [x.strip() for x in src.split(",") if x.strip()]
        if not isinstance(src, (list, tuple)) or not src:
            raise ValueError("probes.sources 必须是非空服务器 id 列表")
        for x in src:
            if not isinstance(x, str) or not ID_RE.match(x):
                raise ValueError(f"probes.sources 中的服务器 id 非法：{x!r}")
        d["sources"] = list(src)
        en = d.get("enabled", True)
        d["enabled"] = en if isinstance(en, bool) else str(en).strip().lower() in ("1", "true", "yes", "on")
        try:
            d["interval_seconds"] = int(d.get("interval_seconds", 60) or 60)
        except (TypeError, ValueError):
            raise ValueError("interval_seconds 必须是整数")
        return d

    @model_validator(mode="after")
    def _check(self) -> "NetworkProbeModel":
        if not self.targets:
            raise ValueError("probes.targets 不能为空")
        ids = [t.id for t in self.targets]
        if len(set(ids)) != len(ids):
            raise ValueError("probes.targets id 重复")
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
        raw_roots = data.get("compose_roots") or ["/opt/opshub/compose"]
        if not isinstance(raw_roots, list) or not raw_roots:
            raise ValueError("inventory.compose_roots 必须是非空路径列表")
        roots = []
        for rr in raw_roots:
            rp = str(rr or "").strip().rstrip("/")
            if not rp.startswith("/") or "/../" in (rp + "/") or len(rp) > 180:
                raise ValueError(f"compose_roots 路径非法：{rr}")
            if rp not in roots:
                roots.append(rp)
        data["compose_roots"] = roots
        for key, default in (("file_roots", "/opt/opshub/files"), ("site_roots", "/opt/opshub/sites"),
                             ("cert_roots", "/opt/opshub/certs")):
            raw_list = data.get(key) or [default]
            if not isinstance(raw_list, list) or not raw_list:
                raise ValueError(f"inventory.{key} 必须是非空路径列表")
            vals = []
            for rr in raw_list:
                rp = str(rr or "").strip().rstrip("/")
                if not rp.startswith("/") or "/../" in (rp + "/") or len(rp) > 180:
                    raise ValueError(f"{key} 路径非法：{rr}")
                if rp not in vals:
                    vals.append(rp)
            data[key] = vals
        br = str(data.get("backup_root") or "/opt/opshub/backups").strip().rstrip("/")
        if not br.startswith("/") or "/../" in (br + "/") or len(br) > 180:
            raise ValueError("inventory.backup_root 路径非法")
        data["backup_root"] = br
        tgs = data.get("backup_targets") or []
        if not isinstance(tgs, list):
            raise ValueError("inventory.backup_targets 必须是列表")
        clean_tgs, seen_tg = [], set()
        for tg in tgs:
            if not isinstance(tg, dict):
                raise ValueError("backup_targets 条目必须是映射")
            tid = str(tg.get("id") or "").strip()
            typ = str(tg.get("type") or "").strip().lower()
            if not ID_RE.match(tid) or tid in seen_tg:
                raise ValueError(f"backup_targets id 非法或重复：{tid}")
            if typ not in ("s3", "webdav", "sftp"):
                raise ValueError(f"backup_targets {tid}: type 仅支持 s3/webdav/sftp")
            seen_tg.add(tid)
            clean_tgs.append({"id": tid, "name": str(tg.get("name") or tid), "type": typ,
                              "remote": str(tg.get("remote") or "").strip(), "enabled": bool(tg.get("enabled", True))})
        data["backup_targets"] = clean_tgs
        ret_defaults = {"metrics": 7, "checks": 30, "events": 90, "audit": 90, "incidents": 180,
                        "task_runs": 180, "notifications": 30}
        raw_ret = data.get("retention") or {}
        if not isinstance(raw_ret, dict):
            raise ValueError("inventory.retention 必须是映射")
        ret = dict(ret_defaults)
        for k, v in raw_ret.items():
            if k not in ret_defaults:
                raise ValueError(f"retention.{k} 不支持（可选：{', '.join(ret_defaults)}）")
            if not isinstance(v, int) or isinstance(v, bool) or not (1 <= v <= 3650):
                raise ValueError(f"retention.{k} 必须是 1-3650 的整数天")
            ret[k] = v
        data["retention"] = ret
        data["notifications"] = self._notifications(data.get("notifications"))
        hook_ids = {h.get("id") for h in data["notifications"]}
        raw_groups = data.get("notification_groups") or []
        if not isinstance(raw_groups, list):
            raise ValueError("inventory.notification_groups 必须是列表")
        groups, seen_g = [], set()
        for raw_g in raw_groups:
            try:
                g = NotifyGroupModel.model_validate(raw_g).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "notification_groups") from None
            if g["id"] in seen_g:
                raise ValueError(f"notification_groups id 重复：{g['id']}")
            seen_g.add(g["id"])
            for hid in list(g["hooks"]) + list(g["escalate_hooks"]):
                if hid not in hook_ids:
                    raise ValueError(f"notification_groups {g['id']}: 引用了不存在的通知渠道 {hid}")
            groups.append(g)
        data["notification_groups"] = groups
        if "alerts" not in data or data.get("alerts") is None:
            raw_alerts: Any = DEFAULT_ALERTS
        else:
            raw_alerts = data.get("alerts")
        if not isinstance(raw_alerts, list):
            raise ValueError("inventory.alerts 必须是列表")
        alerts, seen_alerts = [], set()
        for raw_a in raw_alerts:
            try:
                a = AlertModel.model_validate(raw_a).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "alerts") from None
            if a["id"] in seen_alerts:
                raise ValueError(f"alerts id 重复：{a['id']}")
            seen_alerts.add(a["id"])
            alerts.append(a)
        data["alerts"] = alerts
        # 维护窗口
        raw_m = data.get("maintenance") or []
        if not isinstance(raw_m, list):
            raise ValueError("inventory.maintenance 必须是列表")
        maintenance, seen_m = [], set()
        for raw_w in raw_m:
            try:
                w = MaintenanceModel.model_validate(raw_w).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "maintenance") from None
            if w["id"] in seen_m:
                raise ValueError(f"maintenance id 重复：{w['id']}")
            seen_m.add(w["id"])
            maintenance.append(w)
        data["maintenance"] = maintenance
        # 静默时段
        qh = data.get("quiet_hours")
        if qh is None:
            qh = {"enabled": False, "start": "23:00", "end": "07:00", "weekdays": [], "levels": ["*"]}
        if not isinstance(qh, dict):
            raise ValueError("inventory.quiet_hours 必须是映射")
        try:
            data["quiet_hours"] = QuietHoursModel.model_validate(qh).model_dump()
        except ValidationError as e:
            raise _clean_error(e, "quiet_hours") from None
        # 定时任务
        if "tasks" not in data or data.get("tasks") is None:
            raw_tasks: Any = DEFAULT_TASKS
        else:
            raw_tasks = data.get("tasks")
        if not isinstance(raw_tasks, list):
            raise ValueError("inventory.tasks 必须是列表")
        tasks, seen_t = [], set()
        for raw_t in raw_tasks:
            try:
                t = TaskModel.model_validate(raw_t).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "tasks") from None
            if t["id"] in seen_t:
                raise ValueError(f"tasks id 重复：{t['id']}")
            seen_t.add(t["id"])
            tasks.append(t)
        data["tasks"] = tasks
        for t in tasks:
            if t["type"] == "quick" and t.get("server_id") and t["server_id"] != "*":
                srv = next((x for x in servers if x["id"] == t["server_id"]), None)
                if not srv:
                    raise ValueError(f"tasks {t['id']}: server_id {t['server_id']} 不存在")
                qlen = len(srv.get("quick_commands") or [])
                if t.get("index") is None or not (0 <= int(t["index"]) < qlen):
                    raise ValueError(f"tasks {t['id']}: quick index 超出 quick_commands 范围")
        # 服务 probe_from 校验
        for srv in servers:
            for svc in srv.get("services", []):
                pf = svc.get("probe_from")
                if pf and not any(x["id"] == pf for x in servers):
                    raise ValueError(f"server {srv['id']} service {svc.get('id')}: probe_from {pf} 不存在")
        # 多节点网络拨测
        raw_probes = data.get("probes") or []
        if not isinstance(raw_probes, list):
            raise ValueError("inventory.probes 必须是列表")
        probes, seen_p = [], set()
        for raw_p in raw_probes:
            try:
                pr = NetworkProbeModel.model_validate(raw_p).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "probes") from None
            if pr["id"] in seen_p:
                raise ValueError(f"probes id 重复：{pr['id']}")
            seen_p.add(pr["id"])
            for src in pr["sources"]:
                if not any(x["id"] == src for x in servers):
                    raise ValueError(f"probes {pr['id']}: source {src} 不存在")
            probes.append(pr)
        data["probes"] = probes
        # 公开状态页与标签样式
        raw_pages = data.get("status_pages") or []
        if not isinstance(raw_pages, list):
            raise ValueError("inventory.status_pages 必须是列表")
        pages, seen_pg = [], set()
        all_service_ids = {svc["id"] for s in servers for svc in s.get("services", [])}
        for raw_pg in raw_pages:
            try:
                pg = StatusPageModel.model_validate(raw_pg).model_dump()
            except ValidationError as e:
                raise _clean_error(e, "status_pages") from None
            if pg["id"] in seen_pg or any(x["slug"] == pg["slug"] for x in pages):
                raise ValueError(f"status_pages id/slug 重复：{pg['id']}")
            seen_pg.add(pg["id"])
            for sid in pg["services"]:
                if sid != "*" and sid not in all_service_ids:
                    raise ValueError(f"status_pages {pg['id']}: 服务 {sid} 不存在")
            pages.append(pg)
        data["status_pages"] = pages
        raw_ts = data.get("tag_styles") or {}
        if not isinstance(raw_ts, dict):
            raise ValueError("inventory.tag_styles 必须是 标签→颜色 映射")
        ts_out = {}
        for k, v in raw_ts.items():
            col = str(v or "").strip()
            if not re.match(r"^#[0-9a-fA-F]{6}$", col):
                raise ValueError(f"tag_styles {k}: 颜色必须是 #RRGGBB")
            ts_out[str(k).strip()] = col
        data["tag_styles"] = ts_out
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

    def alert_rules(self, include_disabled: bool = False) -> list[dict]:
        return [a for a in self.data.get("alerts", []) if include_disabled or a.get("enabled", True)]

    def notify_groups(self, include_disabled: bool = False) -> list[dict]:
        return [g for g in self.data.get("notification_groups", []) if include_disabled or g.get("enabled", True)]

    def status_pages(self, include_disabled: bool = True) -> list[dict]:
        return [pg for pg in self.data.get("status_pages", []) if include_disabled or pg.get("enabled", True)]

    def status_page(self, slug: str) -> dict | None:
        slug = str(slug or "").strip().lower()
        return next((pg for pg in self.data.get("status_pages", []) if pg.get("slug") == slug), None)

    def compose_roots(self) -> list[str]:
        return list(self.data.get("compose_roots") or ["/opt/opshub/compose"])

    def _roots(self, key: str, default: str) -> list[str]:
        return list(self.data.get(key) or [default])

    def file_roots(self) -> list[str]:
        return self._roots("file_roots", "/opt/opshub/files")

    def site_roots(self) -> list[str]:
        return self._roots("site_roots", "/opt/opshub/sites")

    def cert_roots(self) -> list[str]:
        return self._roots("cert_roots", "/opt/opshub/certs")

    def backup_root(self) -> str:
        return str(self.data.get("backup_root") or "/opt/opshub/backups").rstrip("/")

    def backup_targets(self) -> list[dict]:
        return list(self.data.get("backup_targets") or [])

    def retention(self) -> dict:
        return dict(self.data.get("retention") or {"metrics": 7, "checks": 30, "events": 90, "audit": 90,
                                                   "incidents": 180, "task_runs": 180, "notifications": 30})

    def widgets(self) -> list:
        return list(self.data.get("widgets") or [])

    def tag_styles(self) -> dict[str, str]:
        return dict(self.data.get("tag_styles") or {})

    def probe_rules(self, include_disabled: bool = False) -> list[dict]:
        return [p for p in self.data.get("probes", []) if include_disabled or p.get("enabled", True)]

    def probe(self, pid: str) -> dict | None:
        return next((p for p in self.data.get("probes", []) if p.get("id") == pid), None)

    def cert_hosts(self) -> list[str]:
        hosts: list[str] = []
        for h in self.data.get("certificates", []):
            if isinstance(h, str) and h and h not in hosts:
                hosts.append(h)
        return hosts

    def maintenance_windows(self, include_disabled: bool = False) -> list[dict]:
        return [w for w in self.data.get("maintenance", []) if include_disabled or w.get("enabled", True)]

    def maintenance_status(self, now: int | None = None) -> list[dict]:
        """返回全部维护窗口及当前是否生效（用于 API / 设置页）。"""
        now = int(time.time()) if now is None else now
        out = []
        for w in self.data.get("maintenance", []):
            item = dict(w)
            item["active"] = bool(w.get("enabled", True) and self.window_active(w, now))
            out.append(item)
        return out

    @staticmethod
    def window_active(w: dict, now: int) -> bool:
        if w.get("start") and w.get("end"):
            try:
                if parse_iso_ts(w["start"]) <= now < parse_iso_ts(w["end"]):
                    return True
            except ValueError:
                return False
        if w.get("daily_start") and w.get("daily_end"):
            return daily_window_hit(now, w["daily_start"], w["daily_end"], w.get("weekdays") or [], w.get("days_of_month") or [])
        return False

    def active_maintenance(self, now: int | None = None, server_id: str | None = None,
                           service_key: str | None = None, kind: str | None = None) -> list[dict]:
        now = int(time.time()) if now is None else now
        out = []
        svc_id = (service_key or "").split("/")[-1] if service_key else ""
        for w in self.maintenance_windows():
            if not self.window_active(w, now):
                continue
            servers = w.get("servers") or ["*"]
            if server_id and "*" not in servers and server_id not in servers:
                continue
            services = w.get("services") or ["*"]
            if "*" not in services:
                if not service_key:
                    continue
                if service_key not in services and svc_id not in services:
                    continue
            kinds = w.get("kinds") or ["*"]
            if kind and "*" not in kinds and kind not in kinds:
                continue
            out.append(w)
        return out

    def quiet_hours_active(self, now: int | None = None, level: str | None = None) -> bool:
        q = self.data.get("quiet_hours") or {}
        if not q.get("enabled"):
            return False
        levels = q.get("levels") or ["*"]
        if level and "*" not in levels and level not in levels:
            return False
        now = int(time.time()) if now is None else now
        return daily_window_hit(now, q.get("start", "23:00"), q.get("end", "07:00"), q.get("weekdays") or [], [])

    def task_rules(self, include_disabled: bool = False) -> list[dict]:
        return [t for t in self.data.get("tasks", []) if include_disabled or t.get("enabled", True)]

    def task(self, tid: str) -> dict | None:
        return next((t for t in self.data.get("tasks", []) if t.get("id") == tid), None)