<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · Unified Server Observatory" width="100%">
</p>

<h1 align="center">OpsHub · Unified Server Observatory</h1>

<p align="center"><b>Bring servers scattered across data centers into a single web page.</b><br>
One gateway host manages every node over SSH: live metrics, alerting, web terminal, containers, scheduled tasks and public status pages — all in one panel.</p>

<p align="center">
  <b>English</b> · <a href="README.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.es.md">Español</a>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-v1.31.1-142a36?style=flat-square" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d99a24?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square" alt="FastAPI"></a>
  <a href="https://threejs.org/"><img src="https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square" alt="three.js"></a>
  <a href="android/"><img src="https://img.shields.io/badge/Android-WebView%20shell-142a36?style=flat-square" alt="Android"></a>
</p>

<p align="center"><b>Up in three minutes</b>: <code>git clone</code> → install dependencies → edit one YAML file → open the browser. No agent to install on managed hosts.</p>

> **About the demo data**: the animated preview and screenshots are product demos built with sanitized synthetic data (`Demo Cloud`, `203.0.113.x`, `*.example.com`). They do not represent any real server, and this repository contains no real inventory, IPs, domains or keys.

## See it in 30 seconds

<p align="center">
  <img src="docs/assets/brand/demo.gif" alt="OpsHub demo: overview → services → catalog → node detail → containers → network probes" width="94%">
</p>
<p align="center"><sub><b>Quick tour</b> · Overview 3D observatory → Service health → Service catalog → Node detail → Docker containers → Network quality probes</sub></p>

## Why OpsHub

- **One pane of glass**: CPU / memory / disk / load / swap / network throughput / disk I/O / temperature / SMART / ZFS / TLS certificates / package updates and reboot hints. 20-second sampling, 1h–180d charts, plus a data-driven 3D observatory on the dashboard and node pages.
- **Not just watching — acting**: browser web terminal, whitelisted systemd start/stop/restart, Docker containers and Compose stacks (start/stop/restart, batch actions, inspect, exec, logs), read-only file browser, host diagnostics and journald logs. Every write action is audited.
- **Alerting, on-call and public status pages**: advanced HTTP checks, TCP / Ping / DNS / TLS / database protocols / push heartbeats, multi-source network probes, 48-slot heartbeat bars with 24h / 7d / 90d uptime; incident lifecycle with MTTR, maintenance windows, quiet hours, 20+ notification providers, multiple public status pages and public incident history.
- **Security that ships**: multi-user RBAC (admin / operator / viewer), API tokens, TOTP 2FA, Fernet-encrypted credential vault, CSRF & CSP, login rate limiting; passwords stored as Argon2id hashes only, SSH keys only on managed hosts.
- **Lightweight, zero-build**: single-process FastAPI + single-file SQLite; native JS SPA with locally bundled three.js / ECharts / xterm.js, no external CDN and no Node build chain; ships with a PWA and a zero-dependency Android WebView shell.

## Screenshots

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="Overview: 3D observatory, service health and certificate expiry" width="100%">
</p>
<p align="center"><sub><b>Overview</b> · 3D blade array maps live server state (drag to rotate, scroll to zoom, double-click to reset); sidebar summarizes service health and certificates</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="Server detail: 3D node core and live metrics" width="100%">
  <p align="center"><sub><b>Server detail</b> · 3D node core with live metrics, charts, hardware card and quick commands</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Docker containers: Compose stack grouping, inspect and exec" width="100%">
  <p align="center"><sub><b>Docker containers</b> · Compose stack grouping, batch actions, redacted inspect, exec and log download</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="Service health: heartbeat bars and 7-day uptime per service" width="100%">
  <p align="center"><sub><b>Service health</b> · HTTP / TCP / Ping / DNS / TLS / protocol / push probes with 48-slot heartbeats and 7-day uptime</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/probes.png" alt="Network quality: multi-source probe matrix" width="100%">
  <p align="center"><sub><b>Network quality</b> · Multi-source × multi-target TCP / Ping / HTTP probes with latency, loss, jitter and sparklines</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="Public status page: maintenance banner, heartbeats and uptime" width="100%">
  <p align="center"><sub><b>Public status page</b> · <span class="mono">/status</span> needs no login; whitelisted services, maintenance windows, heartbeats and 24h / 7d / 90d uptime</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/catalog.png" alt="Service catalog: grouped links with health" width="100%">
  <p align="center"><sub><b>Service catalog</b> · Grouped service links with icons, tags, search and one-click access</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/incidents.png" alt="Incident history: full record from trigger to recovery" width="100%">
  <p align="center"><sub><b>Incident history</b> · Server / service / resource / certificate lifecycle with duration, peak and 30-day MTTR</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/tasks.png" alt="Task center: scheduled backups, diagnostics, refresh and quick commands" width="100%">
  <p align="center"><sub><b>Task center</b> · Scheduled backups / diagnostics / refresh / whitelisted quick commands with per-run summary and output</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/login.png" alt="Login page: 3D observatory beacon with Bloom" width="100%">
  <p align="center"><sub><b>Login</b> · 3D beacon scene with Bloom post-processing and OrbitControls</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="Responsive mobile overview" width="100%">
  <p align="center"><sub><b>Mobile</b> · 390px responsive layout; 3D gracefully falls back to a lightweight SVG resource ring</sub></p>
</td>
</tr>
<tr>
<td colspan="2">
  <img src="docs/assets/screenshots/team.png" alt="Team and tokens: user roles and API token management" width="100%">
  <p align="center"><sub><b>Team &amp; tokens</b> · Admin / operator / viewer roles, member enable/disable, password reset and expiring API tokens</sub></p>
</td>
</tr>
</table>

## Feature overview

| Module | What it does |
|---|---|
| Overview | Online / health / certificate summary, 3D fleet, resource tiles, service health and recent events |
| Servers | Search and group/status filters, live metrics, sparklines and 1h–180d charts |
| Server detail | Overview (swap / network / disk I/O / temp & battery / updates / reboot), per-core CPU & SMART / ZFS, systemd units, Docker containers & Compose stacks, file manager, diagnostics, journald logs, web terminal, audit trail |
| Services & network | Advanced HTTP checks, TCP / Ping / DNS / TLS / MySQL / PostgreSQL / Redis / MQTT / SMTP / FTP / SFTP / WebSocket / Docker / push probes, multi-source network probes |
| Catalog & status pages | Grouped / tagged service links; read-only public `/status` pages with maintenance windows and public incident history |
| Alerts & tasks | Resource thresholds with duration, incident lifecycle & MTTR, quiet hours, Webhook / Feishu / WeCom / DingTalk / email / Bark / Telegram and more; scheduled backups / refresh / diagnostics / quick commands |
| Team & security | RBAC roles, API tokens, TOTP, encrypted vault, audit trail, active session management |
| Extras | Resource ACLs, deploy variables, multi-step procedures, cross-host batch actions, DDNS, lightweight agent, Widget SDK, Prometheus `/metrics`, bookmarks / groups / global search, toolbox |
| Clients | Responsive PWA; Android WebView shell (`android/`, no Gradle, only Android SDK + JDK required) |

## Quick start (local)

Requirements: Python 3.11+ (3.12 recommended).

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

Open <http://127.0.0.1:17800> and sign in as `admin` with the password above. Optional preflight check: `.venv/bin/python scripts/doctor.py --inventory config/inventory.yml`.
`OPSHUB_INSECURE_COOKIE=1` is only for local HTTP debugging; use HTTPS in production and drop that variable. If `OPSHUB_ADMIN_PASSWORD` is unset, a random initial password is written to `$OPSHUB_DATA/initial-password.txt` (0600) on first start.

## Deploy on one Linux host

A single gateway host can manage all other servers; managed hosts need no agent. Full steps, Nginx config, environment variables and inventory fields live in the **[Deployment & reuse guide](docs/DEPLOY.md)**.

```bash
# 1. Code and dependencies
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt

# 2. Inventory (never commit)
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
sudo vim /opt/opshub/config/inventory.yml   # edit for your servers

# 3. Write /etc/opshub.env (0600; at least OPSHUB_DATA / OPSHUB_INVENTORY / a strong password)
# 4. Nginx reverse proxy + HTTPS (template: deploy/nginx-opshub.conf.example)
# 5. systemd (template: deploy/opshub.service)
sudo systemctl enable --now opshub && curl -fsS http://127.0.0.1:17800/api/health
```

## Configure your servers

All you need is one `config/inventory.yml` (git-ignored; the collector hot-reloads it after saving, no restart required):

```yaml
site:
  name: OpsHub
  public_url: https://ops.example.com
  repo_url: https://github.com/your-org/opshub   # optional

servers:
  - id: app-1
    name: App server 01
    provider: Cloud Provider
    region: East
    spec: 2C 4G / 60 GB
    host: 203.0.113.20
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519
    transport: ssh            # use local for the gateway host itself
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
        name: SSH port
        type: tcp                 # active TCP probe
        target_host: app-1.example.com
        port: 22
      - id: cron
        name: Backup heartbeat
        type: push                # passive heartbeat: cron calls /api/push/<push_token>
        push_token: change_me_to_a_long_random_token
        grace_minutes: 5
      # also supports type: ping (target_host) and type: dns (target_host + record: A/AAAA)
      # advanced HTTP checks: method / headers / body / expect_status / expect_contains / expect_json
```

For every field (`certificates`, `notifications`, `quick_commands`, tunnels / jump hosts, read-only units, maintenance windows, scheduled tasks, probe rules, status pages, ...), see the [Deployment & reuse guide](docs/DEPLOY.md#清单字段说明).

## Security & boundaries

- Multi-user RBAC: admin (everything, including vault and account management), operator (view all, refresh / start-stop / containers / tasks / notification tests), viewer (read-only data, logs and details). Enable TOTP 2FA and keep at least one active admin.
- API tokens start with `opshub_`; only a SHA-256 digest is stored, the plaintext is shown once at creation. Permissions follow the creator's role, with optional expiry and individual revocation.
- Only servers, services and whitelisted systemd units declared in the inventory are exposed; quick commands are explicit read-only command strings, never arbitrary front-end commands.
- Console passwords are stored as Argon2id hashes only; managed hosts are accessed via SSH keys only; the credential vault is Fernet-encrypted in SQLite, and list APIs never return usernames or passwords.
- Session cookies are `HttpOnly; Secure; SameSite=Lax`; write APIs require `X-CSRF-Token`; login attempts are rate-limited; WebSocket checks Origin; CSP and other security headers are enabled.
- The public repository only contains code, templates and sanitized demo screenshots; real `inventory.yml`, `.env`, SSH keys, `vault.key`, `data/`, signing keystore and APK are never committed; CI runs a privacy scan.

See [`SECURITY.md`](SECURITY.md) for vulnerability reporting and deployment baselines.

## Tech stack

| Area | Choice |
|---|---|
| Web framework / validation | FastAPI + uvicorn + httpx; Pydantic v2 inventory and request models |
| SSH / terminal / highlighting | asyncssh + ptyprocess + xterm.js 5.3; Pygments read-only highlighting |
| Charts / fuzzy search | ECharts 5.5.1; Fuse.js 7.1.0 |
| 3D observatory | three.js r160 + OrbitControls + Bloom post-processing (local vendor assets, PBR textures, alpha-preserving composite pass) |
| Security / storage | Argon2id, cryptography.Fernet, pyotp + segno; single-file SQLite WAL |
| Mobile / Android | Responsive PWA; zero-dependency Android WebView shell source (`android/`) |

The front end is a zero-build native JS SPA with every third-party asset bundled locally — no external CDN. Metrics collection runs read-only POSIX scripts over SSH; nothing is installed on managed hosts.

## Documentation

- [Deployment & reuse guide](docs/DEPLOY.md): server setup, Nginx + HTTPS, inventory fields, Android / PWA builds, troubleshooting and self-checks
- [API overview](docs/API.md): authentication and all endpoints
- [Changelog](CHANGELOG.md)
- [Security](SECURITY.md)

## License

[MIT](LICENSE)
