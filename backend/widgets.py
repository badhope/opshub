"""v1.26.0 Homepage Widget SDK：声明式 HTTP Widget + 字段映射 + TTL 缓存 + SSRF 防护。"""
from __future__ import annotations

import ipaddress
import re
import socket
import time
from urllib.parse import urlparse

import httpx

WIDGET_TEMPLATES = {
    "docker": {"name": "Docker / Portainer", "url": "http://127.0.0.1:9000/api/endpoints/1/docker/containers/json?all=1", "fields": [{"key": "count", "label": "容器数", "jsonpath": "length"}]},
    "proxmox": {"name": "Proxmox VE", "url": "https://pve.example.com:8006/api2/json/nodes", "fields": [{"key": "nodes", "label": "节点数", "jsonpath": "data.length"}]},
    "cloudflare": {"name": "Cloudflare", "url": "https://api.cloudflare.com/client/v4/zones", "fields": [{"key": "zones", "label": "域数量", "jsonpath": "result.length"}]},
    "github": {"name": "GitHub", "url": "https://api.github.com/repos/owner/repo", "fields": [{"key": "stars", "label": "Stars", "jsonpath": "stargazers_count"}, {"key": "issues", "label": "Open Issues", "jsonpath": "open_issues_count"}]},
    "nginx-proxy-manager": {"name": "Nginx Proxy Manager", "url": "http://127.0.0.1:81/api/nginx/proxy-hosts", "fields": [{"key": "hosts", "label": "代理主机", "jsonpath": "length"}]},
    "uptime-kuma": {"name": "Uptime Kuma", "url": "http://127.0.0.1:3001/api/status-page/heartbeat", "fields": [{"key": "up", "label": "心跳键", "jsonpath": "heartbeatList"}]},
    "beszel": {"name": "Beszel", "url": "http://127.0.0.1:8090/api/systems", "fields": [{"key": "systems", "label": "系统数", "jsonpath": "items.length"}]},
    "prometheus": {"name": "Prometheus", "url": "http://127.0.0.1:9090/api/v1/query?query=up", "fields": [{"key": "up", "label": "在线目标", "jsonpath": "data.result.length"}]},
    "grafana": {"name": "Grafana", "url": "http://127.0.0.1:3000/api/health", "fields": [{"key": "db", "label": "数据库", "jsonpath": "database"}]},
    "pihole": {"name": "Pi-hole", "url": "http://127.0.0.1/admin/api.php", "fields": [{"key": "queries", "label": "今日查询", "jsonpath": "dns_queries_today"}, {"key": "blocked", "label": "已拦截", "jsonpath": "ads_blocked_today"}]},
    "adguard": {"name": "AdGuard Home", "url": "http://127.0.0.1:3000/control/stats", "fields": [{"key": "queries", "label": "查询", "jsonpath": "num_dns_queries"}]},
    "synology": {"name": "Synology DSM", "url": "http://nas.example.com:5000/webapi/query.cgi?api=SYNO.API.Info", "fields": [{"key": "ok", "label": "状态", "jsonpath": "success"}]},
    "truenas": {"name": "TrueNAS", "url": "http://nas.example.com/api/v2.0/system/info", "fields": [{"key": "version", "label": "版本", "jsonpath": "version"}]},
    "unraid": {"name": "Unraid", "url": "http://nas.example.com/graphql", "fields": [{"key": "state", "label": "状态", "jsonpath": "data.array.state"}]},
    "qbittorrent": {"name": "qBittorrent", "url": "http://127.0.0.1:8080/api/v2/transfer/info", "fields": [{"key": "dl", "label": "下载 B/s", "jsonpath": "dl_info_speed", "unit": "B/s"}, {"key": "up", "label": "上传 B/s", "jsonpath": "up_info_speed", "unit": "B/s"}]},
    "transmission": {"name": "Transmission", "url": "http://127.0.0.1:9091/transmission/rpc", "fields": [{"key": "count", "label": "种子数", "jsonpath": "arguments.torrents.length"}]},
    "jellyfin": {"name": "Jellyfin", "url": "http://127.0.0.1:8096/health", "fields": [{"key": "status", "label": "状态", "jsonpath": "status"}]},
    "plex": {"name": "Plex", "url": "http://127.0.0.1:32400/identity", "fields": [{"key": "version", "label": "版本", "jsonpath": "MediaContainer.version"}]},
    "glances": {"name": "Glances", "url": "http://127.0.0.1:61208/api/4/cpu", "fields": [{"key": "total", "label": "CPU", "jsonpath": "total", "unit": "%"}]},
    "tailscale": {"name": "Tailscale", "url": "http://127.0.0.1:41112/localapi/v0/status", "fields": [{"key": "devices", "label": "设备", "jsonpath": "Self.HostName"}]},
}


# v1.30.0：Homepage 全量 widget 名单 -> SDK 声明式模板兜底
ALL_WIDGET_NAMES = ['adguard', 'apcups', 'arcane', 'argocd', 'atsumeru', 'audiobookshelf', 'authentik', 'autobrr', 'azuredevops', 'backrest', 'bazarr', 'beszel', 'booklore', 'bookorbit', 'caddy', 'calendar', 'calibreweb', 'changedetectionio', 'channelsdvrserver', 'checkmk', 'cloudflared', 'coinmarketcap', 'crowdsec', 'customapi', 'deluge', 'develancacheui', 'diskstation', 'dispatcharr', 'docker', 'dockhand', 'downloadstation', 'duplicati', 'emby', 'esphome', 'evcc', 'feed', 'filebrowser', 'fileflows', 'firefly', 'flood', 'freshrss', 'frigate', 'fritzbox', 'gamedig', 'gatus', 'ghostfolio', 'gitea', 'gitlab', 'glances', 'gluetun', 'gotify', 'grafana', 'hdhomerun', 'headscale', 'healthchecks', 'homeassistant', 'homebox', 'homebridge', 'iframe', 'immich', 'jackett', 'jdownloader', 'jellyfin', 'jellystat', 'karakeep', 'kavita', 'komga', 'komodo', 'kopia', 'kubernetes', 'lidarr', 'linkwarden', 'lubelogger', 'mailcow', 'maintainerr', 'mastodon', 'mealie', 'medusa', 'mikrotik', 'minecraft', 'miniflux', 'mjpeg', 'moonraker', 'mylar', 'myspeed', 'navidrome', 'netalertx', 'netbird', 'netdata', 'nextcloud', 'nextdns', 'npm', 'ntfy', 'nzbget', 'octoprint', 'omada', 'ombi', 'opendtu', 'openmediavault', 'openwrt', 'opnsense', 'overseerr', 'pangolin', 'paperlessngx', 'peanut', 'pfsense', 'photoprism', 'pihole', 'plantit', 'plex', 'portainer', 'prometheus', 'prometheusmetric', 'prowlarr', 'proxmox', 'proxmoxbackupserver', 'proxmoxvm', 'pterodactyl', 'pulse', 'pyload', 'qbittorrent', 'qnap', 'qui', 'radarr', 'readarr', 'romm', 'rutorrent', 'sabnzbd', 'scrutiny', 'seerr', 'slskd', 'sonarr', 'sparkyfitness', 'speedtest', 'spoolman', 'sportarr', 'stash', 'stocks', 'strelaysrv', 'suwayomi', 'swagdashboard', 'syncthing', 'tailscale', 'tandoor', 'tautulli', 'tdarr', 'technitium', 'tracearr', 'traefik', 'transmission', 'trilium', 'truenas', 'tubearchivist', 'unifi', 'unifi_drive', 'unmanic', 'unraid', 'uptimekuma', 'uptimerobot', 'urbackup', 'vikunja', 'wallos', 'watchtower', 'wgeasy', 'whatsupdocker', 'xteve', 'yourspotify', 'zabbix']
for _wname in ALL_WIDGET_NAMES:
    if _wname not in WIDGET_TEMPLATES:
        WIDGET_TEMPLATES[_wname] = {
            "name": _wname, "url": "", "generic": True,
            "fields": [{"key": "value", "label": _wname, "jsonpath": "value"}],
            "note": "通用 Widget SDK 模板：按实际产品 API 填写 url/headers/fields（jsonpath 映射）",
        }

_CACHE: dict[str, tuple[float, dict]] = {}
_JSONPATH_STEP = re.compile(r"^([A-Za-z0-9_-]+|\*)(?:\[(\d+)\])?$")


def validate_widget_url(url: str, allow_private: bool = False) -> str:
    raw = str(url or "").strip()
    if len(raw) > 500:
        raise ValueError("Widget URL 过长")
    u = urlparse(raw)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("Widget URL 仅支持 http/https")
    host = u.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        if not allow_private:
            raise ValueError("默认禁止访问本机/内网地址，请在 widget 配置 allow_private: true")
        return raw
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
            ip = ipaddress.ip_address(infos[0][4][0]) if infos else None
        except Exception:
            ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast):
        if not allow_private:
            raise ValueError("默认禁止访问内网地址，请在 widget 配置 allow_private: true")
    return raw


def extract_json(data, path: str):
    """支持点路径、数组下标和 length，如 data.result.length / items[0].name。"""
    if not path or path in (".", "$"):
        return data
    cur = data
    p = str(path).replace("$.", "").strip()
    if p == "length":
        return len(cur) if isinstance(cur, (list, dict, str)) else None
    for raw_part in p.split("."):
        part = raw_part.strip()
        if not part:
            continue
        if part == "length":
            if isinstance(cur, (list, dict, str)):
                cur = len(cur)
            else:
                return None
            continue
        m = _JSONPATH_STEP.match(part)
        if not m:
            return None
        key, idx = m.group(1), m.group(2)
        if key == "*":
            cur = cur[0] if isinstance(cur, list) and cur else None
        elif isinstance(cur, dict):
            cur = cur.get(key)
        else:
            return None
        if idx is not None:
            if not isinstance(cur, list) or int(idx) >= len(cur):
                return None
            cur = cur[int(idx)]
        if cur is None:
            return None
    return cur


def normalize_widgets(raw_list) -> list[dict]:
    out, seen = [], set()
    if not isinstance(raw_list, list):
        return out
    for i, w in enumerate(raw_list):
        if not isinstance(w, dict):
            continue
        wid = str(w.get("id") or f"widget{i}").strip()
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", wid) or wid in seen:
            continue
        seen.add(wid)
        fields = []
        for f in w.get("fields") or []:
            if isinstance(f, dict) and str(f.get("key") or "").strip():
                fields.append({"key": str(f["key"])[:40], "label": str(f.get("label") or f["key"])[:60],
                               "jsonpath": str(f.get("jsonpath") or "")[:120], "unit": str(f.get("unit") or "")[:12]})
        out.append({"id": wid, "name": str(w.get("name") or wid)[:80], "url": str(w.get("url") or "").strip()[:500],
                    "method": str(w.get("method") or "GET").upper()[:8], "headers": {str(k)[:60]: str(v)[:400] for k, v in (w.get("headers") or {}).items()} if isinstance(w.get("headers"), dict) else {},
                    "fields": fields[:12], "cache_ttl": max(0, min(int(w.get("cache_ttl") or 60), 3600)),
                    "timeout": max(1, min(int(w.get("timeout") or 8), 30)), "allow_private": bool(w.get("allow_private", False))})
    return out


async def fetch_widget(w: dict, client: httpx.AsyncClient | None = None, now: int | None = None) -> dict:
    now = int(time.time() if now is None else now)
    ttl = int(w.get("cache_ttl") or 0)
    cached = _CACHE.get(w["id"])
    if cached and ttl > 0 and now - cached[0] < ttl:
        return {**cached[1], "cached": True}
    base = {"id": w["id"], "name": w["name"], "fields": {}, "error": "", "ts": now, "cached": False}
    try:
        url = validate_widget_url(w.get("url", ""), bool(w.get("allow_private")))
        if w.get("method", "GET") not in ("GET", "POST"):
            raise ValueError("仅支持 GET/POST")
        own = client is None
        cl = client or httpx.AsyncClient(timeout=float(w.get("timeout") or 8), follow_redirects=False)
        try:
            resp = await cl.request(w.get("method", "GET"), url, headers=w.get("headers") or {})
        finally:
            if own:
                await cl.aclose()
        if resp.status_code >= 400:
            raise ValueError(f"HTTP {resp.status_code}")
        try:
            data = resp.json()
        except Exception:
            data = resp.text
        for f in w.get("fields") or []:
            val = extract_json(data, f.get("jsonpath") or "")
            if isinstance(val, (dict, list)):
                val = len(val)
            if isinstance(val, float):
                val = round(val, 2)
            base["fields"][f["key"]] = {"label": f.get("label") or f["key"], "value": val, "unit": f.get("unit") or ""}
        _CACHE[w["id"]] = (now, base)
        return base
    except Exception as e:
        base["error"] = str(e)[:200] or type(e).__name__
        return base


async def fetch_all(widgets: list[dict], client: httpx.AsyncClient | None = None) -> list[dict]:
    import asyncio
    sem = asyncio.Semaphore(6)

    async def one(w):
        async with sem:
            return await fetch_widget(w, client)
    return await asyncio.gather(*(one(w) for w in widgets)) if widgets else []
