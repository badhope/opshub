"""v1.30.0 通知 provider 统一注册表：覆盖 Uptime Kuma 全量 provider；长尾走通用 HTTP/JSON 模板适配。"""
from __future__ import annotations

PROVIDER_NAMES = ['360messenger', '46elks', 'HaloPSA', 'Webpush', 'alerta', 'alertnow', 'aliyun-sms', 'amootsms', 'apprise', 'bale', 'bark', 'bearsms', 'bitrix24', 'brevo', 'call-me-bot', 'cellsynt', 'clicksendsms', 'clickup', 'dingding', 'discord', 'egosms', 'evolution', 'feishu', 'flashduty', 'flowtriq', 'fluxer', 'freemobile', 'goalert', 'google-chat', 'google-sheets', 'gorush', 'gotify', 'grafana-oncall', 'gtx-messaging', 'heii-oncall', 'home-assistant', 'indigo', 'jira-service-management', 'keep', 'kook', 'kudosity', 'kwtsms', 'line', 'lunasea', 'matrix', 'mattermost', 'max', 'meowpush', 'microsoft-graph', 'milky', 'nextcloudtalk', 'nostr', 'notifery', 'notifyapp', 'ntfy', 'octopush', 'onebot', 'onechat', 'onesender', 'ooredoo', 'openwa', 'opsgenie', 'opsimate', 'opush', 'pagerduty', 'pagertree', 'pinglet', 'plivo', 'promosms', 'pumble', 'pushbullet', 'pushdeer', 'pushmark', 'pushover', 'pushplus', 'pushy', 'resend', 'rocket-chat', 'selfping', 'send-grid', 'serverchan', 'serwersms', 'sevenio', 'signal', 'signalgrid', 'signl4', 'slack', 'sms-gateway', 'sms-planet', 'smsc', 'smseagle', 'smsir', 'smsmanager', 'smspartner', 'smtp', 'splunk', 'spugpush', 'squadcast', 'stackfield', 'teampager', 'teams', 'techulus-push', 'telegram', 'telnyx', 'teltonika', 'threema', 'trigv', 'turbosmtp', 'twilio', 'vk', 'vkteams', 'waha', 'webhook', 'wecom', 'whapi', 'wpush', 'wxpusher', 'yzj', 'zoho-cliq']

# 已有专属适配器的 provider（其余走通用 webhook/JSON 模板兜底）
NATIVE_PROVIDERS = {
    "webhook", "feishu", "wecom", "dingtalk", "email", "smtp", "bark", "telegram", "serverchan", "pushplus",
    "ntfy", "slack", "discord", "teams", "googlechat", "gotify", "pushover", "pagerduty", "opsgenie", "matrix",
    "mattermost", "rocketchat", "nextcloud", "nextcloudtalk", "pushbullet", "pushdeer", "wxpusher", "resend", "line",
    "google-chat", "dingding",
}

# provider 名称别名（Uptime Kuma 名称 -> OpsHub type）
PROVIDER_ALIASES = {
    "dingding": "dingtalk", "smtp": "email", "google-chat": "googlechat", "nextcloudtalk": "nextcloud",
    "gotify": "gotify", "opsgenie": "opsgenie", "pagerduty": "pagerduty", "line": "line", "discord": "discord",
    "matrix": "matrix", "mattermost": "mattermost", "alertnow": "alertnow",
}


def normalize_provider(name: str) -> str:
    n = str(name or "").strip().lower()
    return PROVIDER_ALIASES.get(n, n)


def registry_entry(name: str) -> dict:
    n = str(name or "").strip().lower()
    native = n in NATIVE_PROVIDERS or n in PROVIDER_ALIASES
    return {"name": n, "native": native, "mode": "native" if native else "generic-http",
            "fields": ["url", "headers", "token", "secret", "title_template", "body_template"],
            "description": "专属适配器" if native else "通用 HTTP/JSON 适配器：配置 url 与 headers/token，使用 JSON 模板或默认 payload"}


def list_providers() -> list[dict]:
    seen = []
    for n in list(PROVIDER_NAMES) + sorted(NATIVE_PROVIDERS):
        if n not in seen:
            seen.append(n)
    return [registry_entry(n) for n in seen]


def build_generic_payload(hook: dict, payload: dict) -> dict:
    """长尾 provider 通用 JSON payload；与 notify.format_payload 的默认安全字段一致。"""
    ev = payload.get("event") or {}
    site = payload.get("site") or "OpsHub"
    title = str(hook.get("title_template") or "").strip() or f"[{str(ev.get('level') or 'info').upper()}] {ev.get('message') or ''}"
    body = str(hook.get("body_template") or "").strip() or (
        f"站点：{site} · 类型：{ev.get('kind') or ''} · 时间：{ev.get('ts') or ''} · {ev.get('message') or ''}")
    return {"provider": str(hook.get("type") or "generic"), "site": site, "level": ev.get("level") or "info",
            "kind": ev.get("kind") or "", "message": ev.get("message") or "", "title": title, "body": body,
            "event": ev}
