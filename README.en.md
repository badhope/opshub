<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · Unified Server Observatory" width="100%">
</p>

# OpsHub · Unified Server Observatory

**Bring servers scattered across data centers into one page.** One entry host manages all your other servers over SSH: live metrics with 30/90/180-day rollups, service health, journald logs, a browser terminal, systemd and Docker controls (Compose stacks, inspect, exec), noise-reduced multi-channel alerts, and an encrypted credential vault — plus a read-only public status page for whitelisted services. Data-driven 3D observatory core with Bloom post-processing.

English · [简体中文](README.md)

[![Version](https://img.shields.io/badge/version-v1.21.0-142a36?style=flat-square)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-MIT-d99a24?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square)](https://fastapi.tiangolo.com/)
[![three.js](https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square)](https://threejs.org/)

> **About the screenshots**: they show the UI with sanitized demo data (`演示云`, `203.0.113.x`, `*.example.com`) and do not represent any real server. No real inventory, IPs, domains or secrets are included in this repository.

## Screenshots

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="Overview: 3D observatory, service health and certificates" width="100%">
</p>
<p align="center"><sub><b>Overview</b> · A 3D array of server blades reflects real status; drag to rotate, wheel to zoom, double-click to reset. Service health and certificate expiry sit on the right.</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/overview-hover.png" alt="Hover a 3D node to inspect real metrics" width="100%">
  <p align="center"><sub><b>Hover</b> · CPU / memory / disk and address on a 3D node</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="Server detail with 3D node core" width="100%">
  <p align="center"><sub><b>Server detail</b> · Three live rings map CPU / memory / disk, alongside metrics and quick commands</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/login.png" alt="Login page with 3D beacon and Bloom" width="100%">
  <p align="center"><sub><b>Login</b> · 3D observatory beacon with Bloom post-processing and OrbitControls</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="Responsive mobile overview" width="100%">
  <p align="center"><sub><b>Mobile</b> · 390px responsive layout; 3D gracefully degrades to a lightweight SVG ring</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="Public status page with maintenance banner, 48-slot heartbeats, 24h / 7d / 90d uptime and public incident history" width="100%">
  <p align="center"><sub><b>Public status page</b> · <span class="mono">/status</span> shows whitelisted services, maintenance windows, 48-slot heartbeats and 24h / 7d uptime, never exposing server addresses or internal errors</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="Services page with heartbeats and 7-day uptime" width="100%">
  <p align="center"><sub><b>Services</b> · 48-slot heartbeats and 7-day uptime per service; failed probes retry to filter transient blips</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/catalog.png" alt="Service catalog grouped by business with icons, tags and health" width="100%">
  <p align="center"><sub><b>Service catalog</b> · grouped service entry points with icons, tags, search and quick access</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/incidents.png" alt="Alert history from trigger to recovery with acknowledge, silence and manual resolve" width="100%">
  <p align="center"><sub><b>Alert history</b> · full incident lifecycle for servers, services, resource thresholds and certificates with 30-day MTTR</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/tasks.png" alt="Task center with scheduled backups, diagnostics, refresh and quick commands" width="100%">
  <p align="center"><sub><b>Task center</b> · scheduled backup / diagnostics / refresh / whitelisted quick commands with run history</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Docker Compose stacks, inspect and exec" width="100%">
  <p align="center"><sub><b>Containers</b> · Compose stack grouping, redacted inspect, one-off exec and filtered/downloadable logs</sub></p>
</td>
</tr>
</table>

## What it does

- **Live observability**: per-core/total CPU, memory, disk, load, swap, total and per-interface network throughput, disk I/O, temperature, battery, SMART health, ZFS pool state, latency and uptime sampled every 20s; 1h–180-day charts, separate network and disk throughput charts, a storage/hardware card, 20-point real sparklines, plus every-6-hour package update counts, reboot-required status and package manager facts.
- **3D observatory**: fleet, server node core and login beacon built with locally bundled three.js r160 + OrbitControls + Bloom, textured and driven by real status.
- **Services & alerts**: HTTP advanced checks (method / headers / body / status codes / contains text / JSON path assertions / redirects / ignore TLS / Basic Auth / condition rules), active TCP, Ping, multi-record DNS, TLS certificate expiry, MySQL / PostgreSQL / Redis / MQTT / SMTP / FTP / SFTP / WebSocket protocol probes, Docker container/stack checks and passive Push heartbeats, 48-slot heartbeats, 24h / 7d availability and configurable retries; server failure debouncing; CPU / memory / disk / swap / load / network throughput threshold alerts with sustain windows and auto-recovery, plus pending package updates and reboot-required reminders; incident history with 30-day MTTR; maintenance windows and level-aware quiet hours; notifications via Webhook, Feishu, WeCom, DingTalk (signed), Email SMTP, Bark, Telegram, ServerChan, PushPlus and ntfy; whitelisted services can be published on a read-only public `/status` page.
- **Catalog & task center**: grouped service directory with icons and tags; scheduled SQLite backups, metric/service refresh, read-only diagnostics and whitelisted quick commands with run history.
- **Multi-node network quality**: source-server × target (TCP / Ping / HTTP) probes with latency, packet loss, jitter, 24h uptime, mini trends and an on-demand run button; two consecutive failures trigger an incident and auto-recover.
- **Server & container controls**: whitelisted systemd units, batch refresh / diagnostics / confirmation-gated batch restarts, Docker containers with batch actions and one-click Compose stack start/stop/restart (confirmation word, audited per item), Compose stack grouping, redacted inspect, one-off exec, ANSI logs with filtering and download, read-only journald logs, file browser with syntax highlighting, diagnostics and a browser terminal.
- **Security & access**: multi-user RBAC (admin / operator / viewer, last-admin protection, immediate session revocation on deactivation), API tokens (`opshub_` prefix, optional expiry, revocable, inherit creator role), admin-only Fernet-encrypted credential vault with audit log, TOTP 2FA, rate-limited login, CSRF protection and strict security headers.
- **Everywhere**: `Ctrl / Cmd + K` command palette, PWA install, responsive mobile UI and a zero-dependency Android WebView shell.

## Quick start (local)

Requires Python 3.11+ (3.12 recommended).

```bash
git clone https://github.com/badhope/opshub.git && cd opshub
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config/inventory.example.yml config/inventory.yml     # edit for your servers; git-ignored
cd backend
OPSHUB_DATA=/tmp/opshub-dev \
OPSHUB_INVENTORY=../config/inventory.yml \
OPSHUB_ADMIN_PASSWORD='replace-with-a-strong-password' \
OPSHUB_INSECURE_COOKIE=1 \
../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 17800
```

Open <http://127.0.0.1:17800> and sign in as `admin`. `OPSHUB_INSECURE_COOKIE=1` is for local HTTP debugging only — use HTTPS in production. If `OPSHUB_ADMIN_PASSWORD` is omitted, a random password is written to `$OPSHUB_DATA/initial-password.txt` (0600) on first start.

## Deploy on one Linux host

One entry host manages all other servers over SSH — no agent needed on managed machines. Full steps, Nginx config, environment variables and the complete inventory reference live in **[Deployment Guide (Chinese)](docs/DEPLOY.md)**.

```bash
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
# Edit /opt/opshub/config/inventory.yml, set /etc/opshub.env (0600), configure Nginx + HTTPS
# and install deploy/opshub.service, then:
sudo systemctl enable --now opshub && curl -fsS http://127.0.0.1:17800/api/health
```

## Configuration at a glance

Only one git-ignored `config/inventory.yml` is needed; the collector reloads it automatically when saved:

```yaml
site:
  name: OpsHub
  public_url: https://ops.example.com
  repo_url: https://github.com/your-org/opshub   # optional

servers:
  - id: app-1
    name: App Server 01
    provider: Cloud
    region: East China
    spec: 2C 4G / 60 GB
    host: 203.0.113.20
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519
    transport: ssh            # use local for the entry host itself
    short: A1
    desc: Main app and background jobs
    units: [app.service, nginx.service]
    services:
      - id: app
        name: App
        desc: Main application
        unit: app.service
        health_url: https://app.example.com/api/health
      - id: ssh
        name: SSH
        type: tcp                  # active TCP probe
        target_host: app-1.example.com
        port: 22
      - id: cron
        name: Backup heartbeat
        type: push                 # passive heartbeat: external cron calls /api/push/<push_token>
        push_token: change_me_to_a_long_random_token
        grace_minutes: 5
      # Also supports type: ping and type: dns (record: A / AAAA),
      # and HTTP options method / headers / body / expect_status / expect_contains / expect_json
```

## Tech stack

| Area | Choice |
|---|---|
| Web / validation | FastAPI + uvicorn + httpx; Pydantic v2 inventory and request models |
| SSH / terminal / highlighting | asyncssh + ptyprocess + xterm.js 5.3; Pygments read-only highlighting |
| Charts / fuzzy search | ECharts 5.5.1; Fuse.js 7.1.0 |
| 3D observatory | three.js r160 + OrbitControls + Bloom post-processing (locally bundled PBR textures and a transparency-preserving composite pass) |
| Security / storage | Argon2id, cryptography.Fernet, pyotp + segno; single-file SQLite (WAL) |
| Mobile / Android | Responsive PWA; zero-dependency Android WebView shell (`android/`) |

The frontend is a zero-build vanilla JS SPA with every vendor asset bundled locally (no external CDN). Collection runs a read-only POSIX script over SSH — no agent installed on managed hosts.

## Documentation & license

- [Deployment & reuse guide](docs/DEPLOY.md) (Chinese)
- [API overview](docs/API.md) (Chinese)
- [Changelog](CHANGELOG.md)
- [Master plan & full backlog (Chinese)](docs/REFERENCE-PLAN.md)
- [Security](SECURITY.md)

[MIT](LICENSE)