<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · 统一服务器观测台" width="100%">
</p>

# OpsHub · 统一服务器观测台

**把散落在不同机房的服务器，收进一个网页里。** 一台入口机通过 SSH 纳管其余机器，看状态、看 30/90/180 天监控、查 journald 系统日志、连 Web 终端、控制 systemd 与 Docker（容器/镜像/卷/网络/Compose YAML 与 Git 源部署/事件流/inspect/exec）、收多渠道降噪告警（模板 / 路由分组 / 发送重试 / 确认静默）、多公开状态页与公开事故历史、管加密凭据，支持多用户角色与 API Token、HTTP 高级检查与 TCP / Ping / DNS / Push 探针、网络吞吐与 Swap / 更新 / 重启提醒，还能把白名单服务发布成只读公开状态页。总览与节点页带真实数据驱动的 3D 观测核心与 Bloom 辉光后处理。

[English](README.en.md) · 简体中文

[![Version](https://img.shields.io/badge/version-v1.29.0-142a36?style=flat-square)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-MIT-d99a24?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square)](https://fastapi.tiangolo.com/)
[![three.js](https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square)](https://threejs.org/)

> **关于截图**：下面截图为功能演示，使用脱敏演示数据（`演示云`、`203.0.113.x`、`*.example.com`），不代表任何真实服务器。仓库不包含真实清单、IP、域名或密钥。

## 界面预览

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="总览：3D 观测核心、服务健康与证书状态" width="100%">
</p>
<p align="center"><sub><b>总览</b> · 3D 节点刀片阵列实时映射服务器状态，支持拖拽旋转、滚轮缩放、双击复位；右侧汇总服务健康与证书有效期</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/overview-hover.png" alt="总览悬停查看节点真实数据" width="100%">
  <p align="center"><sub><b>悬停查看</b> · CPU / 内存 / 磁盘与地址直接浮在 3D 节点上</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="服务器详情：3D 节点核心与实时指标" width="100%">
  <p align="center"><sub><b>服务器详情</b> · 3D 节点核心三环实时映射 CPU / 内存 / 磁盘，配合监控曲线与快捷命令</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/login.png" alt="登录页：3D 观测信标与 Bloom 辉光" width="100%">
  <p align="center"><sub><b>登录页</b> · 观测信标 3D 场景，Bloom 后处理 + OrbitControls</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="移动端响应式总览" width="100%">
  <p align="center"><sub><b>手机端</b> · 390px 响应式布局，3D 自动降级为轻量 SVG 资源环</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="公开状态页：维护横幅、48 格心跳条、24h / 7d / 90d 可用率与公开事故历史" width="100%">
  <p align="center"><sub><b>公开状态页</b> · <span class="mono">/status</span> 只读展示白名单服务、维护窗口、48 格心跳与 24h / 7d 可用率，不暴露服务器地址与内部错误</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="服务状态：每个服务带心跳条与 7 天可用率" width="100%">
  <p align="center"><sub><b>服务状态</b> · 每个服务自带 48 格心跳与 7 天可用率；探测失败默认重试，过滤瞬时抖动</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/catalog.png" alt="服务目录：按分组展示服务入口、图标、标签与健康状态" width="100%">
  <p align="center"><sub><b>服务目录</b> · 按业务分组汇总全部服务入口，支持图标、标签、搜索与一键访问</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/incidents.png" alt="告警历史：事件从触发到恢复的完整记录，支持确认、静默与手动恢复" width="100%">
  <p align="center"><sub><b>告警历史</b> · 服务器 / 服务 / 资源阈值 / 证书的完整闭环，含持续时长与 30 天 MTTR</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/tasks.png" alt="任务中心：定时备份、巡检、刷新与快捷命令" width="100%">
  <p align="center"><sub><b>任务中心</b> · 定时备份 / 巡检 / 刷新 / 白名单快捷命令，可手动执行并查看每次输出</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Docker Compose 栈视图、inspect 与 exec" width="100%">
  <p align="center"><sub><b>Docker 容器</b> · Compose 栈聚合、inspect 脱敏详情、容器内一次性执行与带过滤下载的日志</sub></p>
</td>
</tr>
<tr>
<td colspan="2" width="100%">
  <img src="docs/assets/screenshots/team.png" alt="团队与令牌：多用户角色与 API Token 管理" width="100%">
  <p align="center"><sub><b>团队与令牌</b> · 管理员 / 运维员 / 只读访客三角色，支持成员启停、密码重置与带过期时间的 API Token</sub></p>
</td>
</tr>
</table>

## 它能做什么

- **实时观测**：CPU（每核与总览）/ 内存 / 磁盘 / 负载 / Swap / 网络上下行吞吐（整体与逐网卡）/ 磁盘 I/O / 温度 / 电池 / SMART 健康 / ZFS 池状态 / 延迟 / 运行时长，20 秒一轮采样，支持 1h–180 天多档监控曲线、独立网络吞吐与磁盘吞吐图、存储硬件卡与最近 20 次真实迷你趋势；每 6 小时采集待更新软件包数量、是否需要重启与包管理器。
- **3D 夜间观测核心**：总览机群、服务器节点核心、登录信标三套 three.js 场景；本地打包 r160 + OrbitControls + Bloom 后处理，高清贴图，真实状态驱动颜色与数据环。
- **服务与告警**：应用服务健康巡检（HTTP 高级检查支持方法 / 请求头 / 请求体 / 状态码 / 文本包含 / JSON 路径断言 / 重定向 / 忽略证书 / Basic Auth / 条件规则；另支持 TCP、Ping、DNS 多记录、TLS 证书、MySQL/PostgreSQL/Redis/MQTT/SMTP/FTP/SFTP/WebSocket 协议、Docker 容器/堆栈与被动 Push 心跳；每服务可设独立探测间隔与 `probe_from` 源服务器）、48 格心跳条、24h / 7d 可用率与可配置重试；服务器连续失败防抖；CPU / 内存 / 磁盘 / Swap / 负载 / 网络吞吐 / 磁盘 I/O / 温度 / 电池 / SMART / ZFS 资源阈值告警（比较符 + 持续时长 + 自动恢复），以及待更新软件包与需要重启提醒；告警历史闭环与 30 天 MTTR；维护窗口与按级别静默时段；通知支持 Webhook、飞书、企业微信、钉钉（加签）、邮件 SMTP、Bark、Telegram、Server酱、PushPlus、ntfy；`public: true` 的服务可发布为只读公开状态页 `/status`。
- **多节点网络拨测**：按源服务器 × 目标（TCP / Ping / HTTP）定时测量延迟、丢包、抖动与 24h 可用率，独立「网络质量」页面与立即拨测，连续 2 次失败告警并自动闭环。
- **服务目录与任务中心**：按分组 / 图标 / 标签汇总服务入口；定时数据库备份、刷新采集、只读巡检与白名单快捷命令，保留每次运行摘要与输出。
- **服务器与容器控制**：白名单 systemd 启停、批量刷新 / 只读巡检 / 需输入确认词的白名单批量重启；Docker 容器列表 / 启停 / 重启、批量容器操作与 Compose 栈一键启动 / 停止 / 重启（确认词 + 逐台审计）、Compose 栈聚合、inspect 脱敏详情（环境变量值隐藏）、容器内一次性 exec、带过滤与下载的 ANSI 着色日志；只读 journald 系统日志（unit / 时间范围 / 行数 / 关键词）、只读文件浏览与语法高亮预览、巡检（端口 / 进程 / 磁盘）、浏览器 Web 终端。
- **安全与凭据**：多用户 RBAC（管理员 / 运维员 / 只读访客，最后管理员保护、停用即清会话）、API Token（`opshub_` 前缀、可设过期时间、独立吊销、跟随角色权限）、Fernet 加密凭据库（仅管理员可见，新增 / 编辑 / 删除 / 查看审计）、操作审计、TOTP 二次验证、登录限流、CSRF 与严格安全响应头。
- **随手可用**：`Ctrl / Cmd + K` 命令面板、Webhook 通知设置、PWA 安装、响应式移动端，以及零第三方依赖的 Android WebView 壳工程。

## 功能一览

| 模块 | 说明 |
|---|---|
| 总览 | 在线 / 健康 / 证书摘要、3D 机群、资源仪表、服务健康与最近事件 |
| 云服务器 | 列表搜索与状态筛选、真实指标与迷你趋势 |
| 服务器详情 | 概览（含 Swap / 网络 / 磁盘 I/O / 温度电池 / 更新 / 重启事实条，存储与硬件卡，每核 CPU/网卡、SMART/ZFS）、1h–180 天监控曲线（原始 + 小时 / 天降采样 + 网络吞吐/磁盘吞吐图）、systemd 服务、Docker 容器（批量操作 / Compose 栈启停 / inspect / exec / 日志）、文件浏览与预览、巡检、系统日志、Web 终端、操作记录 |
| 服务状态 | HTTP 高级检查与条件规则、TCP / Ping / DNS 多记录 / TLS / 数据库协议 / Docker / Push 探针、48 格心跳条、24h / 7d 可用率、响应延迟、失败重试、每服务探测间隔；Push 心跳地址一键复制 |
| 网络质量 | 多源 × 多目标 TCP/Ping/HTTP 拨测矩阵、延迟/丢包/抖动/24h 可用率、迷你趋势与立即拨测 |
| 服务目录 | 按分组 / 图标 / 标签展示服务入口、健康状态与一键访问 |
| 公开状态页 | `/status` 无需登录，只展示公开白名单服务的名称 / 描述 / 链接 / 可用率 / 心跳与公开维护窗口 |
| 事件告警 | 服务器 / 服务 / 资源 / 证书事件，连续失败防抖、持续时长判定、冷却去重，多渠道推送 |
| 告警历史 | 事件触发到恢复闭环、持续时长、峰值 / 阈值、30 天 MTTR，按状态与类型筛选 |
| 任务中心 | 定时备份 / 刷新 / 只读巡检 / 白名单快捷命令，可手动执行并查看历史输出 |
| 操作审计 | 登录与全部写操作留痕，支持搜索 |
| 凭据库 | 仅管理员可见；账号密码加密存储，列表脱敏，查看 / 复制写审计 |
| 团队与令牌 | 成员账号与角色管理（新增 / 角色调整 / 启停 / 重置密码 / 删除）、API Token 创建 / 过期 / 吊销；非管理员只看到自己的 Token |
| 设置 | 修改密码、TOTP 二次验证、资源告警规则与触发状态、维护窗口 / 静默时段、多渠道通知列表与测试 |
| 命令面板 | 全局搜索页面、服务器、节点标签与刷新操作 |
| 移动端 / 安卓 | PWA + Android WebView 壳；小屏自动降级 3D 为 SVG 资源环 |

## 快速开始（本地）

要求：Python 3.11+（推荐 3.12）。

```bash
git clone https://github.com/badhope/opshub.git && cd opshub
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config/inventory.example.yml config/inventory.yml     # 改成自己的服务器，已被 git 忽略
cd backend
OPSHUB_DATA=/tmp/opshub-dev \
OPSHUB_INVENTORY=../config/inventory.yml \
OPSHUB_ADMIN_PASSWORD='replace-with-a-strong-password' \
OPSHUB_INSECURE_COOKIE=1 \
../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 17800
```

打开 <http://127.0.0.1:17800>，用 `admin` 与上面的密码登录。启动前可先自检：`.venv/bin/python scripts/doctor.py --inventory config/inventory.yml`。
`OPSHUB_INSECURE_COOKIE=1` 只用于本地 HTTP 调试；生产环境必须走 HTTPS 并去掉该变量。不设置 `OPSHUB_ADMIN_PASSWORD` 时首次启动会生成随机初始密码写入 `$OPSHUB_DATA/initial-password.txt`（0600）。

## 部署到一台 Linux 服务器

一台入口机即可管理其余所有服务器，被管机无需安装 agent。完整步骤、Nginx 配置、环境变量与清单字段见 **[部署与复用指南](docs/DEPLOY.md)**。

```bash
# 1. 代码与依赖
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt

# 2. 清单（不进 Git）
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
sudo vim /opt/opshub/config/inventory.yml   # 改成你的服务器

# 3. 环境变量（/etc/opshub.env，0600，至少设置 OPSHUB_DATA / OPSHUB_INVENTORY / 强密码）
# 4. Nginx 反向代理 + HTTPS（模板：deploy/nginx-opshub.conf.example）
# 5. systemd（模板：deploy/opshub.service）
sudo systemctl enable --now opshub && curl -fsS http://127.0.0.1:17800/api/health
```

## 配置自己的服务器

只需要一份 `config/inventory.yml`（已被 `.gitignore` 忽略，保存后采集器自动重载，无需重启）：

```yaml
site:
  name: OpsHub
  public_url: https://ops.example.com
  repo_url: https://github.com/your-org/opshub   # 可选

servers:
  - id: app-1
    name: 应用服务器 01
    provider: 云厂商
    region: 华东
    spec: 2C 4G / 60 GB
    host: 203.0.113.20
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519
    transport: ssh            # 本机入口机用 local
    short: A1
    desc: 主应用与后台任务
    units: [app.service, nginx.service]
    services:
      - id: app
        name: App
        desc: 主应用
        unit: app.service
        health_url: https://app.example.com/api/health
      - id: ssh
        name: SSH 端口
        type: tcp                 # 主动 TCP 探测
        target_host: app-1.example.com
        port: 22
      - id: cron
        name: 备份任务心跳
        type: push                # 被动心跳：外部 cron 请求 /api/push/<push_token>
        push_token: change_me_to_a_long_random_token
        grace_minutes: 5
      # 也支持 type: ping（target_host）与 type: dns（target_host + record: A/AAAA）
      # HTTP 高级检查可选 method / headers / body / expect_status / expect_contains / expect_json
```

完整字段（`certificates`、`notifications`、`quick_commands`、隧道 / 跳板、只读单元、维护窗口、定时任务等）见 [部署与复用指南](docs/DEPLOY.md#清单字段说明)。

## 安全与边界

- 支持多用户 RBAC：管理员（全部权限，含凭据库与账号管理）、运维员（查看全部并执行刷新 / 启停 / 容器 / 任务 / 通知测试，不能访问凭据库与账号管理）、只读访客（只读数据、日志与详情）；必须使用强密码，建议开启 TOTP 二次验证，并至少保留一个启用的管理员。
- API Token 以 `opshub_` 开头，库中只存 SHA-256 摘要，明文仅生成时显示一次；可用于脚本 / CI，权限跟随创建者角色，管理员可在「团队与令牌」统一查看与吊销。
- 只暴露 inventory 中登记的服务器、服务与白名单 systemd 单元；快捷命令全部是显式配置的只读命令字符串，不接受前端任意命令。
- 控制台密码只存 Argon2id 哈希；被管机仅使用 SSH 私钥；凭据库用 Fernet 加密存 SQLite，列表接口不返回账号与密码。
- 会话 Cookie 为 `HttpOnly; Secure; SameSite=Lax`，写接口要求 `X-CSRF-Token`，登录失败限流，WebSocket 校验 Origin，并带 CSP 等安全响应头。
- 公开仓库只放代码、模板与脱敏演示截图；真实 `inventory.yml`、`.env`、SSH 私钥、`vault.key`、`data/`、签名 keystore 与 APK 均不提交，CI 内置隐私扫描。

漏洞报告与部署底线见 [`SECURITY.md`](SECURITY.md)。

## 技术选型

| 能力 | 选用 |
|---|---|
| Web 框架 / 校验 | FastAPI + uvicorn + httpx；Pydantic v2 清单与请求模型 |
| SSH / 终端 / 高亮 | asyncssh + ptyprocess + xterm.js 5.3；Pygments 只读高亮 |
| 监控图表 / 模糊搜索 | ECharts 5.5.1；Fuse.js 7.1.0 |
| 3D 观测核心 | three.js r160 + OrbitControls + Bloom 后处理（本地 vendor，含高清 PBR 贴图与保透明合成 Pass） |
| 安全 / 数据 | Argon2id、cryptography.Fernet、pyotp + segno；SQLite WAL 单文件 |
| 移动端 / 安卓 | 响应式 PWA；零第三方依赖 Android WebView 壳源码（`android/`） |

前端为零构建原生 JS SPA，所有第三方前端资源均已本地打包，不请求外部 CDN；采集仅通过 SSH 执行只读 POSIX 脚本，不在被管机安装 agent。

## 文档

- [部署与复用指南](docs/DEPLOY.md)：服务器部署、Nginx + HTTPS、清单字段、Android / PWA 构建、排查与自检
- [API 速览](docs/API.md)：登录鉴权与全部接口
- [更新日志](CHANGELOG.md)
- [开源对标总计划书（全量 Backlog 与自主推进队列）](docs/REFERENCE-PLAN.md)
- [安全说明](SECURITY.md)

## 许可

[MIT](LICENSE)