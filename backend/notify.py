"""事件 Webhook 通知：按 inventory.notifications 过滤并异步 POST JSON。"""
from __future__ import annotations

import logging
import time
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("opshub.notify")


def matching_hooks(inv_data: dict, kind: str) -> list[dict]:
    out = []
    for hook in inv_data.get("notifications") or []:
        if not hook.get("enabled", True):
            continue
        events = hook.get("events") or []
        if events and kind not in events:
            continue
        out.append(hook)
    return out


def build_payload(site_name: str, event: dict) -> dict:
    return {
        "source": "opshub",
        "site": site_name,
        "event": {
            "ts": event.get("ts"),
            "level": event.get("level"),
            "kind": event.get("kind"),
            "message": event.get("message"),
            "server_id": event.get("server_id"),
            "service_key": event.get("service_key"),
        },
    }


async def send_webhook(client: httpx.AsyncClient, hook: dict, payload: dict) -> bool:
    headers = {"User-Agent": "OpsHub-Notify"}
    headers.update(hook.get("headers") or {})
    try:
        resp = await client.post(hook["url"], json=payload, headers=headers, timeout=6.0)
        if resp.status_code >= 400:
            logger.warning("webhook %s 返回 HTTP %s", hook.get("id"), resp.status_code)
            return False
        return True
    except Exception as e:
        logger.warning("webhook %s 发送失败：%s", hook.get("id"), e)
        return False


def mask_target(url: str) -> str:
    """脱敏展示 Webhook 地址：保留 scheme/host/path，隐藏 userinfo 与 query 内容。"""
    try:
        u = urlparse(str(url or ""))
        host = u.hostname or ""
        if u.port:
            host += f":{u.port}"
        if not u.scheme or not host:
            return "（无效地址）"
        path = (u.path or "/")[:60]
        return f"{u.scheme}://{host}{path}" + ("?…" if u.query else "")
    except Exception:
        return "（无效地址）"


def describe_hooks(inv_data: dict) -> list[dict]:
    out: list[dict] = []
    for h in inv_data.get("notifications") or []:
        out.append({
            "id": str(h.get("id", "")),
            "target": mask_target(str(h.get("url", ""))),
            "events": [str(e) for e in (h.get("events") or [])],
            "enabled": bool(h.get("enabled", True)),
            "has_headers": bool(h.get("headers")),
        })
    return out


async def test_webhook(hook: dict, site_name: str) -> tuple[bool, str]:
    """向指定 hook 发送一条 kind=test 的测试通知；返回 (是否成功, 说明)。"""
    payload = build_payload(site_name, {
        "ts": int(time.time()), "level": "info", "kind": "test",
        "message": "OpsHub Webhook 测试通知：配置正常，可以收到事件推送。",
        "server_id": None, "service_key": None,
    })
    headers = {"User-Agent": "OpsHub-Notify"}
    headers.update(hook.get("headers") or {})
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(hook["url"], json=payload, headers=headers)
        if resp.status_code >= 400:
            return False, f"目标返回 HTTP {resp.status_code}"
        return True, f"HTTP {resp.status_code}"
    except httpx.TimeoutException:
        return False, "请求超时（8s）"
    except Exception as e:
        return False, f"发送失败：{type(e).__name__}: {str(e)[:120]}"
