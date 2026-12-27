"""事件 Webhook 通知：按 inventory.notifications 过滤并异步 POST JSON。"""
from __future__ import annotations

import logging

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
