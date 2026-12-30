"""事件通知渠道：Webhook / 飞书 / 企微 / 钉钉 / 邮件 SMTP / Bark / Telegram / Server酱 / PushPlus / ntfy。"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import logging
import smtplib
import time
from email.message import EmailMessage
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

import httpx

TYPE_LABELS = {
    "webhook": "通用 Webhook",
    "feishu": "飞书机器人",
    "wecom": "企业微信机器人",
    "dingtalk": "钉钉机器人",
    "email": "邮件 SMTP",
    "bark": "Bark",
    "telegram": "Telegram",
    "serverchan": "Server酱",
    "pushplus": "PushPlus",
    "ntfy": "ntfy",
    "slack": "Slack",
    "discord": "Discord",
    "teams": "Microsoft Teams",
    "googlechat": "Google Chat",
    "gotify": "Gotify",
    "pushover": "Pushover",
    "pagerduty": "PagerDuty",
    "opsgenie": "Opsgenie",
    "matrix": "Matrix",
    "mattermost": "Mattermost",
    "rocketchat": "Rocket.Chat",
    "nextcloud": "Nextcloud Talk",
    "pushbullet": "Pushbullet",
    "pushdeer": "Pushdeer",
    "wxpusher": "WxPusher",
    "resend": "Resend Email",
    "line": "LINE",
}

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


def render_template(tpl: str, payload: dict) -> str:
    """安全占位符替换：仅支持 {{site}} {{level}} {{kind}} {{message}} {{time}} {{server_id}} {{service_key}}。"""
    site = str(payload.get("site") or "OpsHub")
    ev = payload.get("event") or {}
    ts = int(ev.get("ts") or time.time())
    when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
    mapping = {
        "site": site, "level": str(ev.get("level") or "info"), "kind": str(ev.get("kind") or ""),
        "message": str(ev.get("message") or ""), "time": when,
        "server_id": str(ev.get("server_id") or ""), "service_key": str(ev.get("service_key") or ""),
    }
    out = str(tpl or "")
    for k, v in mapping.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def _text_body(payload: dict, hook: dict | None = None) -> tuple[str, str]:
    site = str(payload.get("site") or "OpsHub")
    ev = payload.get("event") or {}
    level = str(ev.get("level") or "info")
    kind = str(ev.get("kind") or "")
    message = str(ev.get("message") or "")
    ts = int(ev.get("ts") or time.time())
    when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
    title = f"[{level.upper()}] {message}"
    body = f"{title}\n站点：{site} · 类型：{kind} · 时间：{when}"
    if hook:
        if str(hook.get("title_template") or "").strip():
            title = render_template(str(hook.get("title_template")), payload)[:200]
        if str(hook.get("body_template") or "").strip():
            body = render_template(str(hook.get("body_template")), payload)[:4000]
    return title, body


def format_payload(hook: dict, payload: dict) -> dict:
    """按通知渠道类型生成 Webhook / 机器人可识别的 JSON 请求体。"""
    kind = str(hook.get("type") or "webhook")
    title, body = _text_body(payload, hook)
    site = payload.get("site") or "OpsHub"
    ev = payload.get("event") or {}
    if kind == "feishu":
        return {"msg_type": "text", "content": {"text": f"{title}\n{body.splitlines()[-1]}"}}
    if kind == "wecom":
        return {"msgtype": "text", "text": {"content": f"{title}\n{body.splitlines()[-1]}"}}
    if kind == "dingtalk":
        when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ev.get("ts") or time.time())))
        return {"msgtype": "markdown", "markdown": {
            "title": title[:48],
            "text": f"### {title}\n\n- 站点：{site}\n- 类型：{ev.get('kind', '')}\n- 时间：{when}\n\n{str(ev.get('message') or '')}",
        }}
    if kind == "telegram":
        return {"chat_id": hook.get("chat_id", ""), "text": body, "disable_web_page_preview": True}
    if kind == "bark":
        return {"title": title[:80], "body": body, "group": hook.get("group") or "OpsHub"}
    if kind == "pushplus":
        return {"token": hook.get("token", ""), "title": title[:100], "content": body, "template": "txt"}
    if kind == "serverchan":
        return {"title": title[:100], "desp": body}
    if kind == "slack":
        return {"text": f"*{title}*\n{body}"}
    if kind == "discord":
        return {"content": f"**{title}**\n{body}"[:1900]}
    if kind in ("teams", "googlechat", "mattermost", "rocketchat"):
        return {"text": f"{title}\n{body}"}
    if kind == "gotify":
        return {"title": title[:100], "message": body, "priority": 5}
    return payload


def _dingtalk_url(hook: dict) -> str:
    url = str(hook.get("url") or "")
    secret = str(hook.get("secret") or "").strip()
    if not secret:
        return url
    ts = str(int(time.time() * 1000))
    sign = base64.b64encode(hmac.new(secret.encode(), f"{ts}\n{secret}".encode(), hashlib.sha256).digest()).decode()
    parts = parse_qsl(urlparse(url).query, keep_blank_values=True)
    parts += [("timestamp", ts), ("sign", sign)]
    return urlunparse(urlparse(url)._replace(query=urlencode(parts)))


def _safe_err(e: Exception) -> str:
    text = str(e)
    low = text.lower()
    if "timeout" in low or "timed out" in low:
        return "请求超时"
    if "name or service not known" in low or "getaddrinfo" in low or "nodename" in low:
        return "域名解析失败"
    if "certificate" in low or "ssl" in low:
        return "TLS 证书校验失败"
    return f"{type(e).__name__}：网络请求失败"


def send_email(hook: dict, payload: dict) -> tuple[bool, str]:
    """同步发送邮件（由 asyncio.to_thread 包裹，避免阻塞事件循环）。"""
    title, body = _text_body(payload, hook)
    prefix = str(hook.get("subject_prefix") or "[OpsHub]").strip()
    subject = f"{prefix} {title}".strip()[:180]
    host = str(hook.get("smtp_host") or "").strip()
    port = int(hook.get("smtp_port") or 465)
    sec = str(hook.get("smtp_secure") or "ssl")
    user = str(hook.get("smtp_user") or "")
    password = str(hook.get("smtp_pass") or "")
    sender = str(hook.get("smtp_from") or user or "opshub@localhost")
    to = [str(x) for x in (hook.get("smtp_to") or []) if str(x).strip()]
    if not host or not to:
        return False, "SMTP 配置不完整"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to)
    msg.set_content(body)
    try:
        if sec == "ssl":
            with smtplib.SMTP_SSL(host, port, timeout=10) as smtp:
                if user:
                    smtp.login(user, password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as smtp:
                if sec == "starttls":
                    smtp.starttls()
                if user:
                    smtp.login(user, password)
                smtp.send_message(msg)
        return True, f"SMTP {host}:{port} 已投递"
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP 认证失败"
    except smtplib.SMTPException as e:
        return False, f"SMTP 发送失败：{type(e).__name__}"
    except Exception as e:
        return False, _safe_err(e)


async def _send_http(client: httpx.AsyncClient, hook: dict, payload: dict) -> tuple[bool, str]:
    kind = str(hook.get("type") or "webhook")
    base_headers = {"User-Agent": "OpsHub-Notify"}
    base_headers.update(hook.get("headers") or {})
    try:
        if kind == "ntfy":
            title, body = _text_body(payload)
            url = str(hook.get("url") or "").strip()
            if not url:
                url = f"{str(hook.get('api_base') or 'https://ntfy.sh').rstrip('/')}/{hook.get('topic', '')}"
            headers = dict(base_headers)
            headers.update({"Title": title[:120].encode("utf-8").decode("latin-1", "ignore"), "Content-Type": "text/plain; charset=utf-8"})
            token = str(hook.get("token") or hook.get("secret") or "")
            if token:
                headers["Authorization"] = f"Bearer {token}"
            resp = await client.post(url, content=body.encode("utf-8"), headers=headers, timeout=8.0)
        elif kind == "telegram":
            api = str(hook.get("api_base") or "https://api.telegram.org").rstrip("/")
            url = f"{api}/bot{hook.get('token', '')}/sendMessage"
            resp = await client.post(url, json=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        elif kind == "bark":
            token = str(hook.get("token") or "")
            if token:
                api = str(hook.get("api_base") or "https://api.day.app").rstrip("/")
                url = f"{api}/push"
                body = format_payload(hook, payload)
                body["device_key"] = token
            else:
                url = str(hook.get("url") or "")
                body = format_payload(hook, payload)
            resp = await client.post(url, json=body, headers=base_headers, timeout=8.0)
        elif kind == "serverchan":
            token = str(hook.get("token") or "")
            url = str(hook.get("url") or "").strip() or f"https://sctapi.ftqq.com/{token}.send"
            resp = await client.post(url, data=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        elif kind == "pushplus":
            url = str(hook.get("url") or "").strip() or "https://www.pushplus.plus/send"
            resp = await client.post(url, json=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        elif kind == "dingtalk":
            resp = await client.post(_dingtalk_url(hook), json=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        elif kind in ("slack", "discord", "teams", "googlechat", "mattermost", "rocketchat"):
            resp = await client.post(str(hook.get("url") or ""), json=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        elif kind == "gotify":
            title, body = _text_body(payload, hook)
            url = str(hook.get("url") or "").strip() or (str(hook.get("api_base") or "").rstrip("/") + "/message")
            headers = dict(base_headers)
            if hook.get("token"):
                headers["X-Gotify-Key"] = str(hook.get("token"))
            resp = await client.post(url, json={"title": title[:100], "message": body, "priority": 5}, headers=headers, timeout=8.0)
        elif kind == "pushover":
            title, body = _text_body(payload, hook)
            url = str(hook.get("url") or "").strip() or "https://api.pushover.net/1/messages.json"
            data = {"token": str(hook.get("token") or ""), "user": str(hook.get("chat_id") or hook.get("token") or ""),
                    "title": title[:100], "message": body[:1000]}
            resp = await client.post(url, data=data, headers=base_headers, timeout=8.0)
        elif kind == "pagerduty":
            title, body = _text_body(payload, hook)
            url = str(hook.get("url") or "").strip() or "https://events.pagerduty.com/v2/enqueue"
            sev = "error" if str((payload.get("event") or {}).get("level")) == "critical" else "warning"
            body_json = {"routing_key": str(hook.get("token") or ""), "event_action": "trigger",
                         "payload": {"summary": title[:200], "source": str(payload.get("site") or "OpsHub"),
                                     "severity": sev, "custom_details": {"message": body[:1000]}}}
            resp = await client.post(url, json=body_json, headers=base_headers, timeout=8.0)
        elif kind == "opsgenie":
            title, body = _text_body(payload, hook)
            url = str(hook.get("url") or "").strip() or "https://api.opsgenie.com/v2/alerts"
            headers = dict(base_headers)
            headers["Authorization"] = f"GenieKey {hook.get('token', '')}"
            resp = await client.post(url, json={"message": title[:130], "description": body[:1000]}, headers=headers, timeout=8.0)
        elif kind == "matrix":
            title, body = _text_body(payload, hook)
            base = str(hook.get("url") or "").rstrip("/")
            room = quote(str(hook.get("chat_id") or ""), safe="")
            txn = f"opshub{int(time.time() * 1000)}"
            headers = dict(base_headers)
            headers["Authorization"] = f"Bearer {hook.get('token', '')}"
            resp = await client.put(f"{base}/_matrix/client/v3/rooms/{room}/send/m.room.message/{txn}",
                                    json={"msgtype": "m.text", "body": f"{title}\n{body}"}, headers=headers, timeout=8.0)
        elif kind == "nextcloud":
            title, body = _text_body(payload, hook)
            base = str(hook.get("url") or "").rstrip("/")
            room = quote(str(hook.get("chat_id") or ""), safe="")
            headers = dict(base_headers)
            headers["Authorization"] = f"Bearer {hook.get('token', '')}"
            headers["OCS-APIRequest"] = "true"
            resp = await client.post(f"{base}/ocs/v2.php/apps/spreed/api/v1/chat/{room}?format=json",
                                     json={"message": f"{title}\n{body}"}, headers=headers, timeout=8.0)
        elif kind == "pushbullet":
            title, body = _text_body(payload, hook)
            headers = dict(base_headers)
            headers["Access-Token"] = str(hook.get("token") or "")
            resp = await client.post(str(hook.get("url") or "https://api.pushbullet.com/v2/pushes"),
                                     json={"type": "note", "title": title[:120], "body": body[:2000]}, headers=headers, timeout=8.0)
        elif kind == "pushdeer":
            title, body = _text_body(payload, hook)
            resp = await client.post(str(hook.get("url") or "https://api2.pushdeer.com/message/push"),
                                     json={"pushkey": str(hook.get("token") or ""), "text": title[:100], "desp": body[:2000]},
                                     headers=base_headers, timeout=8.0)
        elif kind == "wxpusher":
            title, body = _text_body(payload, hook)
            data = {"appToken": str(hook.get("token") or ""), "content": f"{title}\n{body}", "summary": title[:100], "contentType": 1}
            cid = str(hook.get("chat_id") or "").strip()
            if cid.isdigit():
                data["uids"] = [cid]
            elif cid:
                data["topicIds"] = [int(x) for x in cid.split(",") if x.strip().isdigit()]
            resp = await client.post(str(hook.get("url") or "https://wxpusher.zjiecode.com/api/send/message"),
                                     json=data, headers=base_headers, timeout=8.0)
        elif kind == "resend":
            title, body = _text_body(payload, hook)
            to = hook.get("smtp_to") or ([hook.get("chat_id")] if hook.get("chat_id") else [])
            headers = dict(base_headers)
            headers["Authorization"] = f"Bearer {hook.get('token', '')}"
            resp = await client.post(str(hook.get("url") or "https://api.resend.com/emails"),
                                     json={"from": str(hook.get("smtp_from") or "OpsHub <onboarding@resend.dev>"), "to": to,
                                           "subject": title[:180], "text": body}, headers=headers, timeout=8.0)
        elif kind == "line":
            title, body = _text_body(payload, hook)
            headers = dict(base_headers)
            headers["Authorization"] = f"Bearer {hook.get('token', '')}"
            resp = await client.post(str(hook.get("url") or "https://api.line.me/v2/bot/message/push"),
                                     json={"to": str(hook.get("chat_id") or ""), "messages": [{"type": "text", "text": f"{title}\n{body}"[:4900]}]},
                                     headers=headers, timeout=8.0)
        else:
            resp = await client.post(str(hook.get("url") or ""), json=format_payload(hook, payload), headers=base_headers, timeout=8.0)
        if resp.status_code >= 400:
            return False, f"目标返回 HTTP {resp.status_code}"
        return True, f"HTTP {resp.status_code}"
    except Exception as e:
        return False, _safe_err(e)


async def send_hook(client: httpx.AsyncClient, hook: dict, payload: dict) -> tuple[bool, str]:
    kind = str(hook.get("type") or "webhook")
    if kind == "email":
        return await asyncio.to_thread(send_email, hook, payload)
    return await _send_http(client, hook, payload)


async def send_webhook(client: httpx.AsyncClient, hook: dict, payload: dict) -> bool:
    ok, detail = await send_hook(client, hook, payload)
    if not ok:
        logger.warning("通知渠道 %s 发送失败：%s", hook.get("id"), detail)
    return ok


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
        t = str(h.get("type") or "webhook")
        if t == "email":
            target = f"smtp://{h.get('smtp_host', '')}:{h.get('smtp_port', 465)} · {len(h.get('smtp_to') or [])} 位收件人"
        elif t == "bark":
            target = f"bark://{mask_target(str(h.get('api_base') or 'https://api.day.app')).split('://')[-1]} · key {('•' * 6) if (h.get('token') or h.get('url')) else '（未设置）'}"
        elif t == "telegram":
            target = f"telegram://bot… · chat {('•' * 4 + str(h.get('chat_id') or '')[-4:]) if h.get('chat_id') else '（未设置）'}"
        elif t == "serverchan":
            target = "serverchan://••••••（SendKey 已隐藏）" if (h.get("token") or h.get("url")) else "serverchan://（未设置）"
        elif t == "pushplus":
            target = "pushplus://••••••（Token 已隐藏）" if h.get("token") else "pushplus://（未设置）"
        elif t == "ntfy":
            base = str(h.get("url") or (str(h.get("api_base") or "https://ntfy.sh").rstrip("/") + "/" + str(h.get("topic") or "")))
            target = mask_target(base) if base.startswith(("http://", "https://")) else "ntfy://（未设置）"
        elif h.get("url"):
            target = mask_target(str(h.get("url", "")))
        else:
            target = f"{t}://••••••（Token 已隐藏）" if h.get("token") else f"{t}://（未设置）"
        out.append({
            "id": str(h.get("id", "")),
            "type": t,
            "type_label": TYPE_LABELS.get(t, "通用 Webhook"),
            "target": target,
            "events": [str(e) for e in (h.get("events") or [])],
            "enabled": bool(h.get("enabled", True)),
            "has_headers": bool(h.get("headers")),
            "has_secret": bool(h.get("smtp_pass") or h.get("secret") or h.get("token")),
            "title_template": str(h.get("title_template") or ""),
            "body_template": str(h.get("body_template") or ""),
        })
    return out


async def test_webhook(hook: dict, site_name: str) -> tuple[bool, str]:
    """向指定渠道发送一条 kind=test 的测试通知；返回 (是否成功, 说明)。"""
    payload = build_payload(site_name, {
        "ts": int(time.time()), "level": "info", "kind": "test",
        "message": "OpsHub 通知测试：配置正常，可以收到事件推送。",
        "server_id": None, "service_key": None,
    })
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            return await send_hook(client, hook, payload)
    except Exception as e:
        return False, _safe_err(e)
