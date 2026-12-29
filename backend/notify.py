"""事件 Webhook 通知：按 inventory.notifications 过滤并异步 POST JSON。"""
from __future__ import annotations

import logging
import time
from urllib.parse import urlparse

import httpx

TYPE_LABELS = {"webhook": "通用 Webhook", "feishu": "飞书机器人", "wecom": "企业微信机器人", "dingtalk": "钉钉机器人"}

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


def _text_body(payload: dict) -> tuple[str, str]:
    site = str(payload.get("site") or "OpsHub")
    ev = payload.get("event") or {}
    level = str(ev.get("level") or "info")
    kind = str(ev.get("kind") or "")
    message = str(ev.get("message") or "")
    ts = int(ev.get("ts") or time.time())
    when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
    title = f"[{level.upper()}] {message}"
    body = f"{title}\n站点：{site} · 类型：{kind} · 时间：{when}"
    return title, body


def format_payload(hook: dict, payload: dict) -> dict:
    """按通知渠道类型生成目标机器人可识别的请求体（不改变内部统一事件结构）。"""
    kind = str(hook.get("type") or "webhook")
    title, body = _text_body(payload)
    if kind == "feishu":
        return {"msg_type": "text", "content": {"text": f"{title}\n{body.splitlines()[-1]}"}}
    if kind == "wecom":
        return {"msgtype": "text", "text": {"content": f"{title}\n{body.splitlines()[-1]}"}}
    if kind == "dingtalk":
        return {"msgtype": "markdown", "markdown": {"title": title[:48], "text": f"### {title}\n\n- 站点：{(payload.get('site') or 'OpsHub')}\n- 类型：{(payload.get('event') or {}).get('kind', '')}\n- 时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int((payload.get('event') or {}).get('ts') or time.time())))}\n\n{str((payload.get('event') or {}).get('message') or '')}"}}
    return payload


async def send_webhook(client: httpx.AsyncClient, hook: dict, payload: dict) -> bool:
    headers = {"User-Agent": "OpsHub-Notify"}
    headers.update(hook.get("headers") or {})
    try:
        body = format_payload(hook, payload)
        resp = await client.post(hook["url"], json=body, headers=headers, timeout=6.0)
        if resp.status_code >= 400:
            logger.warning("webhook %s 返回 HTTP %s", hook.get("id"), resp.status_code)
            return False
        return True
    except Exception as e:
        logger.warning("webhook %s 发送失败：%s", hook.get("id"), e)
        return False


def mask_target(url: str) -> str:
    """脱敏展示 Webhook 地址：隐藏 userinfo、query 以及可能承载密钥的后续路径段。"""
    try:
        u = urlparse(str(url or ""))
        host = u.hostname or ""
        if u.port:
            host += f":{u.port}"
        if not u.scheme or not host:
            return "（无效地址）"
        parts = [seg for seg in (u.path or "").split("/") if seg]
        if len(parts) <= 2:
            path = "/" + "/".join(parts) if parts else "/"
        else:
            path = "/" + "/".join(parts[:2]) + "/…"
        return f"{u.scheme}://{host}{path}" + ("?…" if u.query else "")
    except Exception:
        return "（无效地址）"


def describe_hooks(inv_data: dict) -> list[dict]:
    out: list[dict] = []
    for h in inv_data.get("notifications") or []:
        out.append({
            "id": str(h.get("id", "")),
            "type": str(h.get("type") or "webhook"),
            "type_label": TYPE_LABELS.get(str(h.get("type") or "webhook"), "通用 Webhook"),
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
            resp = await client.post(hook["url"], json=format_payload(hook, payload), headers=headers)
        if resp.status_code >= 400:
            return False, f"目标返回 HTTP {resp.status_code}"
        return True, f"HTTP {resp.status_code}"
    except httpx.TimeoutException:
        return False, "请求超时（8s）"
    except Exception as e:
        return False, f"发送失败：{type(e).__name__}: {str(e)[:120]}"
