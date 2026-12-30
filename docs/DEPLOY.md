# 部署与复用指南

OpsHub 是一套可复用的服务器统一管理框架：代码不需要改后端，只需要提供你自己的配置（服务器清单、SSH 密钥、环境变量与域名）。本文覆盖从本地运行到生产部署、Android 构建与排查的完整步骤。

## 给别人复用：需要改什么

1. **服务器清单**：复制 `config/inventory.example.yml` → `config/inventory.yml`，按自己的机器修改 `site`（`name` 显示在登录页 / 侧栏 / 浏览器标题，`repo_url` 可选）、`certificates`、`servers`。采集器检测文件 mtime，保存后下一轮自动重载，无需重启。
2. **SSH 密钥**：在部署机上生成一把专用 `ed25519` 密钥（建议 `/opt/opshub/.ssh/id_ed25519`，`0600`），把公钥追加到各被管机对应用户的 `~/.ssh/authorized_keys`；`inventory` 里 `key` 指向它，`known_hosts` 可省略（默认 `~/.ssh/known_hosts`，也可在服务器条目里用 `known_hosts` 指定）。
3. **环境变量**：按 `deploy/opshub.env.example` 生成 `/etc/opshub.env`（`0600`），至少设置 `OPSHUB_DATA`、`OPSHUB_INVENTORY`、强随机 `OPSHUB_ADMIN_PASSWORD`；凭据库密钥可放 `OPSHUB_VAULT_KEY` 或让程序生成 `$OPSHUB_DATA/vault.key`（**务必备份**）。
4. **反向代理与 HTTPS**：把 `deploy/nginx-opshub.conf.example` 里的 `ops.example.com` 换成自己的域名，复制到 `/etc/nginx/sites-available/ops`；用 certbot 签发证书；uvicorn 只监听 `127.0.0.1:17800`。模板使用 `http2 on`，需要 **Nginx 1.25.1+**（Debian 13 / Ubuntu 25.04+ 自带版本满足；更早系统请自行升级 Nginx）。
5. **可选项**：在仓库 `Settings → Secrets and variables → Actions → Variables` 设置 `OPSHUB_URL`，启用 `.github/workflows/uptime.yml` 的外部拨测；设置 `inventory.yml` 里的 `site.repo_url` 让「设置 → 关于」显示你的仓库链接。
6. **公开状态页与告警（v1.17.0+）**：想公开某个服务，在该服务条目加 `public: true`（对已配置监控的服务生效：带 `health_url` 的 HTTP 服务或 tcp / ping / dns / push 探针），访问 `https://你的域名/status` 即可匿名查看只读状态页；不需要公开任何服务时保持默认即可。`alerts` 不写时使用 5 条内置资源阈值规则，写 `alerts: []` 关闭；通知渠道 `notifications[].type` 支持 `webhook` / `feishu` / `wecom` / `dingtalk` / `email` / `bark` / `telegram` / `serverchan` / `pushplus` / `ntfy`。完整字段见 `config/inventory.example.yml`。
7. **维护、静默、任务与降采样（v1.18.0+）**：
   - `maintenance` 配置维护窗口（单次 `start/end` 或每日 `daily_start/daily_end`，可按 `servers` / `services` / `kinds` 限定范围）；窗口内事件照常入库但通知静默，`public: true` 的窗口会在 `/status` 展示横幅；
   - `quiet_hours` 配置静默时段（`levels` 默认只静默 `warning/info`，`critical` 仍通知，写 `["*"]` 可全部静默）；
   - `tasks` 配置定时任务（`backup` / `refresh` / `diagnose` / `quick`，`interval_minutes` 调度）；首次启动只登记基线、等一个周期或在「任务中心」手动执行；
   - 指标自动降采样：原始 20 秒数据保留 7 天，小时聚合保留 180 天，天聚合保留 730 天；无需额外配置；
   - 服务目录在服务条目里配置 `group` / `icon` / `order` / `tags`。
8. **多用户、API Token 与新监控（v1.19.0+）**：
   - 首次启动仍使用 `OPSHUB_ADMIN_USER` / `OPSHUB_ADMIN_PASSWORD` 创建管理员；登录后在「团队与令牌」新增成员并分配角色：管理员（全部权限，含凭据库与账号管理）、运维员（查看全部 + 刷新/启停/容器/任务/通知测试/文件下载，不能访问凭据库与账号管理）、只读访客（只读数据、日志与详情）；系统始终要求至少保留一个启用的管理员。
   - 同一页可为账号生成 API Token（`opshub_` 前缀，可选 30/90/365 天或永不过期，可独立吊销）；脚本调用时带请求头 `Authorization: Bearer opshub_…`，权限跟随创建者角色；Token 会话不能创建新 Token。
   - 服务监控在原有 HTTP 基础上新增高级检查字段 `method` / `headers` / `body` / `expect_status` / `expect_contains` / `expect_json`（点路径或数组下标，如 `{"data.healthy": true}`）；新增 `type: tcp`（`target_host` + `port`）、`type: ping`（`target_host`）、`type: dns`（`target_host` + `record: A|AAAA`，可选 `expect_contains`）、`type: push`（`push_token` 8–64 位字母数字 `_`/`-` + `grace_minutes` 1–1440）；Push 服务页面会显示心跳地址 `/api/push/<push_token>`，外部 cron 定时 GET/POST 即可，超过宽限期未收到心跳判定异常。
   - 监控指标自动增加 Swap 与网络吞吐（按网卡累计字节差分，不含 lo），监控页展示 Swap 曲线与网络吞吐图；每 6 小时采集待更新软件包数量与是否需要重启，节点详情展示并在进入/解除状态时写入事件与告警历史（`rule_id: fact-reboot / fact-updates`，走 `resource_alert` / `resource_recovered` 通知）；`alerts` 规则支持 `swap_pct`、`net_rx_bps`、`net_tx_bps`，默认新增 `swap-high`（85%，持续 300 秒）。
   - 容器页支持批量容器操作与 Compose 栈一键启动 / 停止 / 重启（按 `com.docker.compose.project` 标签识别），必须输入动作确认词并逐项写审计。
9. **硬件监控、新探针与多节点拨测（v1.20.0+）**：
   - 指标自动新增每核 CPU、逐网卡吞吐、整盘读写、温度（`/sys/class/thermal`）、电池（`/sys/class/power_supply/BAT*`）；系统有 `smartctl` 时采集 SMART 健康/温度/通电时间，有 `zpool` 时采集 ZFS 池状态，无工具时界面显示「未检测/未安装」而非报错。
   - 新服务监控类型：`tls`（`target_host`、可选 `port` 默认 443）、`dns` 支持 `record: A|AAAA|CNAME|MX|TXT|NS|SRV|CAA`、`mysql/postgresql/redis/mqtt/smtp/ftp/sftp/websocket` 协议探测（协议握手/轻量只读；Redis/SMTP/FTP/SFTP 支持认证，密码可用 `password_vault_id` 引用凭据库）、`docker`（`container` 或 `stack`）；`interval_seconds`（10–3600）控制每服务探测间隔；`probe_from` 可指定另一台源服务器执行 HTTP/TCP/Ping 探测。
   - HTTP 新增 `follow_redirects`、`ignore_tls`、`basic_auth`（`username` + `password`/`password_vault_id`）、`timeout_seconds`、`max_response_kb`；`conditions` 支持 `status` / `latency` / `body_contains` / `json` 与 `consecutive_failures` / `consecutive_successes` / `window_failures` 条件（`mode: all|any`）。
   - `probes` 配置多节点网络质量拨测（`sources` × `targets`：`tcp`/`ping`/`http`，`interval_seconds`）；结果保留 30 天，连续 2 次失败触发 `resource_alert`（`rule_id: netprobe:*`）并在「网络质量」页展示延迟、丢包、抖动、24h 可用率与趋势。
   - `alerts` 新增指标 `temp_max`、`disk_read_bps`、`disk_write_bps`、`battery_pct`、`smart_ok`、`zfs_ok` 与比较符 `op`（`ge/gt/le/lt/eq`）；默认新增 `temp-high`、`smart-failed`、`zfs-degraded`。

10. **通知模板/路由/状态页与告警闭环（v1.28.0+）**：
   - `notifications[]` 新增 `title_template` / `body_template`（占位符 `{{site}}`、`{{level}}`、`{{kind}}`、`{{message}}`、`{{time}}`、`{{server_id}}`、`{{service_key}}`）以及 17 类新渠道：`slack` / `discord` / `teams` / `googlechat` / `gotify` / `pushover` / `pagerduty` / `opsgenie` / `matrix` / `mattermost` / `rocketchat` / `nextcloud` / `pushbullet` / `pushdeer` / `wxpusher` / `resend` / `line`（字段按渠道复用 `url` / `api_base` / `token` / `chat_id` / `smtp_from` / `smtp_to`）；不承诺外部真实账号可发，设置页可测试与查看发送日志/手动重试。
   - `notification_groups` 按 `levels` / `servers` / `kinds` / `services` 路由到不同 `hooks`，`escalate_after_minutes` + `escalate_hooks` 在未恢复 N 分钟后升级；不配置时沿用原 `matching_hooks` 逻辑。
   - `status_pages` 配置多公开状态页（`id`/`slug`、`title`、`description`、`logo`、`services` 白名单、`show_incidents`、`custom_css`、`enabled`），访问 `/status/<slug>`；状态页展示 24h/7d/90d 可用率与公开事故历史（`incidents.public=1` 且 90 天内），摘要不泄露服务器地址/错误原文。
   - `tag_styles` 为标签配置颜色（`#RRGGBB`）；服务器/服务页可按标签筛选，服务器页支持按标签全选批量操作。
   - 告警历史支持确认、手动恢复与 1–1440 分钟静默；审计/事件/告警历史支持 `/api/export/{audit|events|incidents}` 的 `since` / `level` / `server_id` / `fmt=csv|json` 导出，写入审计并限制条数。

11. **容器与 Compose 完整编排（v1.28.0+）**：
   - 容器页新增「镜像 / 数据卷 / 网络 / Compose 部署 / 事件」子页：镜像列表/inspect/拉取/tag/删除/prune（确认词 `PRUNE`）/registry 摘要更新检测；卷与网络列表/inspect/创建/删除（输入名称确认）/prune；容器创建向导（白名单参数 `docker run -d`，env/端口/挂载/网络/restart/CPU/内存/健康检查/labels，支持 `vault_env` 引用凭据库且不回显）；容器暂停/恢复/终止/重命名/删除（确认词 `REMOVE`）/`docker update` 资源限制。
   - `compose_roots`（默认 `/opt/opshub/compose`）限定受管目录；`POST /api/servers/{sid}/compose/deploy` 写入 `docker-compose.yml`/`.env`，先 `docker compose config -q` 校验，保留 `.docker-compose.prev.yml`，`up -d` 失败自动恢复旧文件；支持 `up/down/pull/restart/rollback` 与部署历史 `compose_deployments`；`POST /api/servers/{sid}/compose/git` 支持 Git 仓库/分支/子目录拉取部署（凭据通过 GIT_ASKPASS 临时传递，不写入 URL）。
   - 镜像更新检测对比本地 `RepoDigests` 与 registry manifest digest；Registry 登录/登出通过 `/api/servers/{sid}/registry/login|logout`（密码仅以 base64 临时传给 `docker login --password-stdin`，审计不记录密码）。
   - Docker 事件流读取最近 N 分钟 `docker events`（start/stop/die/health_status 等）并按时间倒序展示。

12. **Cockpit 主机管理（v1.28.0+）**：
   - 节点详情新增「主机」页：防火墙（ufw/firewalld/nftables/iptables 只读状态；ufw/firewalld 支持按端口白名单 allow/delete，预览命令、输入 `APPLY` 确认、写前快照、反向回滚）、存储（`df -PkT` 挂载点用量与 ≥85% 高水位、lsblk/LVM/ZFS 只读）、SMART（`smartctl` 健康/温度/通电/重映射/待映射，管理员输入 `TEST` 触发短自检）、用户与 SSH 公钥（用户/组/最近登录/authorized_keys 摘要；管理员输入 `ADDKEY`/`DELKEY` 添加或按行号删除单行公钥，写前备份原文件）、网络只读（接口/路由/DNS/监听端口）、软件包（apt/rpm 可更新列表与搜索；单包升级需 `UPGRADE` 确认词，全量升级仅管理员）、systemd timers/SELinux/kdump 只读。
   - 所有防火墙/公钥/软件包/自检写操作写审计；不允许远程改网卡/删除用户/修改 root 密码。

13. **1Panel 工具箱（v1.28.0+）**：
   - `file_roots` / `site_roots` / `cert_roots` / `backup_root` 受管目录（默认 `/opt/opshub/{files,sites,certs,backups}`）；工具箱「文件管理」支持新建目录/写入文件（≤1MB）/重命名/删除（`DELETE` 或文件名确认）/chmod/tar.gz 打包与路径安全解压/文本搜索，全部限定根目录白名单并写审计。
   - 「网站配置」保存 `<site_roots>/<name>.conf`，校验 `server {` 与危险指令，使用独立 nginx 包装配置 `nginx -t` 校验（不要求系统主配置整体通过），可选 `reload`；删除先备份。
   - 「SSL 证书」列出受管目录证书（openssl 解析 subject/issuer/notBefore/notAfter）、上传 PEM 证书与私钥（私钥 600 权限）、ACME 命令预览/执行（目标机需已安装 acme.sh，执行前确认）。
   - 「数据库备份」支持 mysql/postgresql（本机客户端或指定 Docker 容器，凭据可用凭据库 ID 引用或临时表单）与 redis，备份文件 600；支持列表、下载、清理过期备份、恢复（必须输入库名确认，恢复前自动备份当前库）。
   - `backup_targets` 声明 s3/webdav/sftp 远程目标，目标机需已配置对应 `rclone` remote；「远程备份」一键把最新备份上传（未安装 rclone 时返回明确原因）。
   - 任务模型新增 `cron`（5 段或 6 段，秒仅支持 0/*）与 `db_backup`/`file_backup`/`remote_sync`/`ssl_renew`/`docker_prune`/`website_check` 任务类型；内置 Nginx/MySQL/PostgreSQL/Redis/MinIO/Uptime Kuma Compose 模板，可复制到「Compose 部署」页使用。

14. **Agent / Widget SDK / 平台能力（v1.25–v1.28.0+）**：
   - 轻量 Agent：`POST /api/agents/{sid}/script` 生成注册令牌与单文件 Python 标准库脚本（无第三方依赖，采集 CPU/内存/Swap/磁盘/负载/运行时长/OS）；目标机运行后每 30s 向 `POST /api/agent/report` 上报（`X-Agent-Token`），服务端按令牌绑定 server_id、写 metrics 并更新在线/最新状态；`GET /api/agents` 查看在线/最后上报/版本/IP，`DELETE /api/agents/tokens/{id}` 吊销。脚本内置失败本地队列，无需 root。
   - Widget SDK：inventory `widgets` 声明 `{id,name,url,method,headers,fields:[{key,label,jsonpath,unit}],cache_ttl,timeout,allow_private}`；默认禁止 localhost/内网/私网地址（显式 `allow_private: true` 才允许），TTL 缓存、并发上限与错误降级；内置 20 个常见产品模板（Docker/Portainer、Proxmox、Cloudflare、GitHub、Nginx Proxy Manager、Uptime Kuma、Beszel、Prometheus、Grafana、Pi-hole、AdGuard、Synology、TrueNAS、Unraid、qBittorrent、Transmission、Jellyfin、Plex、Glances、Tailscale），首页加载为快捷看板卡片；`/api/widgets`、`/api/widgets/test` 可用于调试。
   - SLA：`GET /api/sla?days=30` 按服务统计检查次数/成功/失败/可用率（状态页同时展示 24h/7d/90d）。DDNS：`POST /api/ddns/preview` 生成 Cloudflare/DNSPod/Aliyun 更新命令预览（真实写入与变更历史尚未自动执行，标 `[!]`）。
   - 平台：`/metrics` Prometheus 指标（服务器在线/CPU/内存/磁盘、服务健康/延迟、活跃告警、任务成功状态；设置 `OPSHUB_METRICS_TOKEN` 后需 `Authorization: Bearer`）；`GET /api/sessions` 活跃会话列表与 `DELETE /api/sessions/{id}` 踢出（管理员）；`retention` 配置 metrics/checks/events/audit/incidents/task_runs/notifications 保留天数并接入清理循环；`GET /api/export/inventory` 导出脱敏清单（`***REDACTED***`，仅管理员）。
   - 未完成项已在 `docs/REFERENCE-PLAN.md` 标 `[!]`：Komodo 变量/Procedure/跨服务器批量/资源 ACL，DDNS 实际写入与历史，服务器分组/书签/布局/全局搜索，长尾通知 provider 与 widget 逐项映射（可由通用 webhook/Widget SDK 兜底），前端模块化拆分、Playwright CI、分页、i18n、Passkey 等。

## 部署到一台 Linux 入口机（systemd + Nginx）

```bash
# 1. 代码放到 /opt/opshub（建议使用独立系统用户运行）
useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
git clone https://github.com/badhope/opshub.git /opt/opshub
python3 -m venv /opt/opshub/venv
/opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt

# 2. 生成 OpsHub 专用 SSH 密钥，并把公钥分发到被管机
install -d -m 700 -o opshub -g opshub /opt/opshub/.ssh
ssh-keygen -t ed25519 -N '' -f /opt/opshub/.ssh/id_ed25519 -C opshub@your-host
chown opshub:opshub /opt/opshub/.ssh/id_ed25519

# 3. 环境变量（仅 root 可读，systemd 读取后注入服务）
install -m 600 /dev/null /etc/opshub.env
cat >/etc/opshub.env <<'ENV'
OPSHUB_DATA=/opt/opshub/data
OPSHUB_INVENTORY=/opt/opshub/config/inventory.yml
OPSHUB_ADMIN_USER=admin
OPSHUB_ADMIN_PASSWORD=<强随机密码>
# OPSHUB_VAULT_KEY=<Fernet key，可选；不填则自动生成到 $OPSHUB_DATA/vault.key>
ENV
chown root:root /etc/opshub.env && chmod 600 /etc/opshub.env

# 4. 清单与站点配置（留在服务器上，不进 Git）
cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
chown opshub:opshub /opt/opshub/config/inventory.yml && chmod 600 /opt/opshub/config/inventory.yml
sed 's/ops\.example\.com/your.domain.example/g' /opt/opshub/deploy/nginx-opshub.conf.example \
  > /etc/nginx/sites-available/ops
ln -sf /etc/nginx/sites-available/ops /etc/nginx/sites-enabled/ops
certbot certonly --webroot -w /var/www/certbot -d your.domain.example
nginx -t && systemctl reload nginx

# 5. systemd 服务
install -m 644 /opt/opshub/deploy/opshub.service /etc/systemd/system/opshub.service
systemctl daemon-reload && systemctl enable --now opshub
curl -fsS http://127.0.0.1:17800/api/health
```

- 服务以非 root 的 `opshub` 用户运行；若要让它在入口机上重启 / 停止系统级 systemd 单元（`transport: local` 且 `sudo: true`），才需要给它配置受限或 NOPASSWD 的 sudoers 规则；不需要本机服务控制时可保持 `sudo: false`。
- 被管机的用户级 systemd 单元在 `units` 里写 `{ name: xxx.service, scope: user }`；只读展示的单元写 `control: false`；所有可操作单元必须在 inventory 白名单中，接口不会接受未登记单元。
- 反向代理必须保留 WebSocket 升级头（`Upgrade` / `Connection`），模板已配好；`proxy_read_timeout 3600s` 用于长连接终端。
- 更新版本时只更新代码与静态文件，**不要覆盖服务器上的 `config/inventory.yml`、`/etc/opshub.env`、`.ssh/` 与 `data/`**。

## 清单字段说明

```yaml
site:
  name: OpsHub                       # 站点名（登录页 / 侧栏 / 标题 / 设置页展示）
  public_url: https://ops.example.com
  repo_url: https://github.com/your-org/opshub   # 可选：设置页展示的仓库链接

certificates: [app.example.com, status.example.com]   # 检查 443 证书到期时间的域名

notifications:                                   # 可选：事件 Webhook 通知
  - id: ops-webhook
    url: https://hooks.example.com/opshub        # 仅支持 http(s)；敏感 token 只放私有 inventory.yml
    events: [server_down, server_up, service_down, service_up, cert_expiring]  # 留空 = 订阅全部
    headers: { Authorization: "Bearer <token>" } # 可选：自定义请求头
    enabled: true

servers:
  - id: app-1                        # 唯一标识，出现在 URL 中
    name: 应用服务器 01               # 展示名
    provider: 云厂商                  # 云厂商 / 机房
    region: 华东
    spec: 2C 4G / 60 GB
    host: 203.0.113.20               # 公网 IP 或域名；文档示例地址，请替换
    port: 22
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519 # 可省略，默认同路径
    known_hosts: /opt/opshub/.ssh/known_hosts   # 可选，默认 ~/.ssh/known_hosts
    transport: ssh                   # local（本机执行）| ssh（默认）
    ssh_host: 127.0.0.1              # 可选：实际连接地址（走隧道 / 跳板时用，host 仍作展示）
    ssh_port: 2222                   # 可选：实际 SSH 端口
    sudo: true                       # system 单元操作前加 sudo -n
    short: A1                        # 可选：总览星座图 2-3 字符标签；不填自动取 id 前缀
    desc: 一句话描述
    tags: [应用]
    enabled: true                    # 可选：false 时从纳管中隐藏
    units:                           # systemd 单元（字符串或对象）
      - app.service
      - { name: worker@main.service, scope: user, label: Worker 主实例 }
      - { name: nginx.service, scope: system, control: false, label: Nginx（只读） }
    services:                        # 应用级服务；声明 health_url 才参与健康巡检与统计
      - id: app
        name: App
        desc: 主应用
        unit: app.service            # 关联的 systemd 单元（会合并进 units 列表）
        unit_scope: system           # system（默认）| user
        health_url: https://app.example.com/api/health
        expect_status: 200           # 可选；整数或列表，默认 2xx/3xx
        expect_contains: '"ok":true' # 可选；响应体需要包含的字符串
        link: https://app.example.com
    quick_commands:                  # 白名单只读快捷命令（按数组下标调用）
      - { label: 磁盘占用, cmd: df -h / | tail -1 }
```

## 手机 / 安卓

### PWA（安装到桌面）

1. 用 Android Chrome（或 iPhone Safari「添加到主屏幕」）打开你的 OpsHub 域名并登录；
2. Chrome 右上角菜单 →「安装应用」/「添加到主屏幕」；
3. 桌面出现 OpsHub 图标，点开即全屏 standalone。

实现：`/manifest.webmanifest`、`/static/icons/*`（192 / 512 / maskable）、`/sw.js`（network-first，只缓存静态外壳，不缓存 `/api/` 与 WebSocket；按版本清理旧缓存）。

### Android APK（零依赖 WebView 壳）

仓库 `android/` 提供原生 Java WebView 壳源码（无 AndroidX / Gradle 依赖）：应用名 `OpsHub`，包名 `top.badhope.opshub`，默认站点地址是模板占位 `https://ops.example.com/`。功能：JS / DOM Storage / Cookie 持久化、同域 HTTPS 内留、外链系统浏览器、拒绝混合内容与 SSL 错误、断网重试页、返回键走 WebView 历史、横竖屏不重载、浅色状态栏。

构建需要 Android SDK `build-tools;35.0.0` 与 `platforms;android-35`、JDK 11+（无 `javac` 时安装 / 设置 `ECJ_JAR` 使用 Eclipse ECJ 编译）：

```bash
cd android
OPSHUB_KS=/path/to/your-release.keystore OPSHUB_KS_PASS='<签名密码>' \
OPSHUB_SITE_URL='https://ops.example.com/' OPSHUB_SITE_HOST='ops.example.com' \
ECJ_JAR=/path/to/ecj.jar \
  ./build_apk.sh /path/to/OpsHub-v1.28.0.apk
```

- `OPSHUB_SITE_URL` 与 `OPSHUB_SITE_HOST` 必须同时提供（构建脚本会改写 `build/res-src/values/strings.xml`，不落仓库）；
- `versionCode 12800` / `versionName 1.28.0`；`minSdk 26`（Android 8.0+）、`targetSdk 34`、权限仅 `INTERNET`；
- 自定义包名 / 应用名：改 `AndroidManifest.xml` 的 `package`、`src/top/badhope/opshub/` 路径与 `MainActivity.java` 包声明，或直接用 Android Studio 打开 `android/` 作为源码参考；
- 发布签名密钥只放在本机安全位置；升级 APK 必须使用同一把 keystore，否则手机会要求先卸载旧版；`*.apk` / `*.keystore` 已被 `.gitignore` 忽略。

## 自检、防泄漏与 CI

```bash
# 部署 / 启动前自检：Python 版本、依赖、inventory 占位符、单元名、密钥权限、Cookie/密码/数据目录/vault.key
.venv/bin/python scripts/doctor.py --inventory config/inventory.yml --env-file /etc/opshub.env

# 公开仓隐私检查（CI 与 pre-commit 共用；默认扫描 git 跟踪文件）
python3 scripts/check_privacy.py
git config core.hooksPath .githooks    # 启用提交前检查（只扫描暂存区）
OPSHUB_PRIVACY_DENY_FILE=/path/to/private-terms.txt python3 scripts/check_privacy.py --deny-file /path/to/private-terms.txt
```

- `check_privacy.py` 会拦截：`config/inventory.yml`、`.env`、SSH 私钥、`*.pem/key/keystore/apk/db`、私钥块、常见云厂商 / 模型平台 Token、未占位的 `OPSHUB_ADMIN_PASSWORD` / `OPSHUB_VAULT_KEY`、以及非文档 / 私网 / 回环范围的公网 IPv4；还支持用私有禁止词文件检查自己的域名、机房名与内部项目名（禁止词文件不要进仓库）。
- `.github/workflows/ci.yml` 在每次 push / PR 自动执行：隐私检查、`pytest`、`node --check static/app.js static/status.js static/opsfx.js static/ops3d.js`。

## 测试与检查

```bash
.venv/bin/python -m pytest -q      # 36 项单元测试：Argon2id / TOTP / 指标解析 / 单元名校验 / Pydantic inventory 校验与容错 / 请求体模型 / 凭据库 CRUD / 文件浏览 / 容器解析与命令 / 巡检解析 / 通知渠道（Webhook/飞书/企微/钉钉/邮件/Bark/Telegram/Server酱/PushPlus/ntfy）/ 维护与静默抑制 / 资源告警与防抖 / journal 参数与过滤 / 心跳与公开状态页 / 指标降采样与告警历史 / 任务调度 / 批量与容器 exec 校验 / 备份 / PWA / 示例清单 / 版本一致性 / SQLite WAL
node --check static/app.js && node --check static/status.js && node --check static/opsfx.js && node --check static/ops3d.js   # 前端语法
python3 scripts/check_privacy.py    # 公开仓隐私 / 密钥扫描
```

## 项目结构

```
backend/        FastAPI 应用（app.py / schemas.py / collector.py / tasks.py / auth.py / db.py / inventory.py / metrics.py / sshutil.py / files.py / containers.py / diag.py / journal.py / status.py / notify.py / vault.py / vault_import.py）
static/         index.html / app.css / app.js / status.html / status.css / status.js / ops3d.js / opsfx.js / sw.js / manifest.webmanifest / textures（高清贴图与法线图）/ vendor（xterm.js、xterm-addon-fit、echarts.min.js、fuse.min.js、three.module.min.js、OrbitControls.js、postprocessing/ + 许可证）
config/         inventory.example.yml（模板）；真实 inventory.yml 与 inventory.local.yml 已被 git 忽略
deploy/         opshub.service、nginx-opshub.conf.example、opshub.env.example
android/        零依赖 Android WebView 壳源码与 build_apk.sh
scripts/        check_privacy.py（防泄漏扫描）、doctor.py（部署自检）
tests/          pytest 单元测试（conftest.py、test_core.py）
docs/           部署指南、API 速览与脱敏界面截图
.github/        ci.yml（测试 + 隐私检查）、uptime.yml（可选外部拨测，读取仓库变量 OPSHUB_URL）
SECURITY.md     漏洞报告与部署安全底线
```

## 排查提示

- **启动报找不到 inventory**：确认 `OPSHUB_INVENTORY` 指向已复制的 `config/inventory.yml`（模板文件不会自动生效）。
- **Web 终端连不上**：确认反向代理保留 `Upgrade` / `Connection` 头，且 `proxy_read_timeout` 足够长；确认被管机 SSH 公钥已授权、`known_hosts` 包含目标主机指纹。
- **Android WebView 白屏**：确认手机能直接访问 `OPSHUB_SITE_URL`；壳只允许同域 HTTPS 在应用内加载，模板占位 `ops.example.com` 未替换时会打不开。
- **更改域名 / 版本**：同步改 inventory 的 `site.public_url`、Nginx 模板域名、Android 构建时的 `OPSHUB_SITE_URL/HOST`；发版时同步更新 `backend/app.py` 的 `VERSION`、`static/index.html` 的 `?v=`、`static/sw.js` 的缓存名与 `AndroidManifest.xml` 的版本号。
- **容器标签显示「未启用」**：确认被管机已安装 Docker 且 SSH 用户属于 `docker` 组（或具备权限）；容器操作只接受 `start / stop / restart`，不会执行任意命令。
- **3D 核心未出现**：桌面端需浏览器支持 WebGL；移动端（<760px）或 `prefers-reduced-motion` 会自动使用轻量 SVG 资源环与静态背景，不影响数据与操作。连续慢帧时会先降低像素比，仍慢则自动关闭 Bloom 回退直出渲染。
- **测试 Webhook 失败**：检查入口机到目标 URL 的网络与 TLS、URL 路径以及 `headers` 鉴权配置；设置页显示的是脱敏地址（保留 host 与前两段 path，隐藏后续可能携带密钥的路径、query 内容与 userinfo），不代表真实请求地址缺参数。
- **系统日志提示无 journalctl 权限**：服务器详情「日志」标签以被管机 SSH 用户读取 journald；把该用户加入 `systemd-journal` 组，或允许其执行 `sudo -n journalctl`（仅查询参数，无 shell），OpsHub 会在 `sudo -n` 可用时自动使用。
- **公开状态页为空**：确认至少一个服务同时配置了 `health_url` 与 `public: true`，保存 inventory 后等待一轮采集或重启 `opshub.service` 再访问 `/status`。
- **维护/静默期间收不到通知**：事件仍会记入「事件告警」与「告警历史」，但通知渠道在 `maintenance` 生效范围或 `quiet_hours` 级别内会被静默；检查设置页「维护窗口与静默时段」或 `/api/maintenance`。
- **定时任务没有自动运行**：首次登记只写基线，首个周期到达后才执行；可在「任务中心」点「立即执行」验证；任务定义在 `inventory.yml` 的 `tasks`，运行历史会写入 `task_runs`。
- **30/90/180 天曲线为空**：历史降采样由后台清理循环生成（启动后首轮 + 每 6 小时），刚升级时只覆盖仍保留在 `metrics` 的原始 7 天数据，之后随时间自然累积。
- **容器执行失败**：exec 在容器内通过 `sh -lc` 执行，distroless / 无 shell 镜像会失败；超时 20 秒，命令与输出会写入审计。inspect 只返回环境变量键名，不返回值，避免密钥进入浏览器。

## 多公开状态页与自定义域名（v1.28.0+）

- 在 `inventory.yml` 配置 `status_pages`：`id`/`slug`、`title`、`description`、`logo`、`services`（`['*']` 或服务 id/key 列表）、`show_incidents`、`custom_css`（仅保留纯 CSS，服务端剥离 `</style>` 与 `<` 标签，最多 4000 字符）、`enabled`。
- 访问 `https://<站点>/status/<slug>` 展示对应页面；无 slug 的 `/status` 继续使用服务上的 `public: true` 白名单，行为不变。状态页只读，不暴露服务器地址、错误原文与内部健康检查 URL。
- 自定义域名：在 DNS 服务商添加 `CNAME status.example.com → ops.example.com`，HTTPS 证书用当前入口的 Caddy/反向代理自动签发；本系统只生成验证说明，不自动修改 DNS。公开事故只展示 `public=1` 且 90 天内的记录，服务可用率同时展示 24h / 7d / 90d。
