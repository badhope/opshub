<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · 统一服务器观测台" width="100%">
</p>

<h1 align="center">OpsHub · 统一服务器观测台</h1>

<p align="center"><b>把散落在不同机房的服务器，收进一个网页里。</b><br>
一台入口机通过 SSH 纳管所有节点：实时观测、告警值班、Web 终端、容器管理、定时任务与公开状态页，一个面板全部搞定。</p>

<p align="center">
  <a href="README.en.md">English</a> · <a href="README.ja.md">日本語</a> · <a href="README.es.md">Español</a> · <b>简体中文</b>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-v1.31.1-142a36?style=flat-square" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d99a24?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square" alt="FastAPI"></a>
  <a href="https://threejs.org/"><img src="https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square" alt="three.js"></a>
  <a href="android/"><img src="https://img.shields.io/badge/Android-WebView%20shell-142a36?style=flat-square" alt="Android"></a>
</p>

<p align="center"><b>三分钟上手</b>：<code>git clone</code> → 安装依赖 → 填一份 YAML → 打开浏览器。被管机无需安装任何 Agent。</p>

> **关于演示数据**：动态图与截图均为功能演示，使用脱敏合成数据（`演示云`、`203.0.113.x`、`*.example.com`），不代表任何真实服务器；仓库不包含真实清单、IP、域名或密钥。

## 30 秒看懂

<p align="center">
  <img src="docs/assets/brand/demo.gif" alt="OpsHub 动态演示：总览 → 服务状态 → 服务目录 → 节点详情 → 容器 → 网络质量" width="94%">
</p>
<p align="center"><sub><b>动态演示</b> · 总览 3D 观测台 → 服务状态 → 服务目录 → 节点详情 → Docker 容器 → 网络质量拨测</sub></p>

## 为什么是 OpsHub

- **一个面板看全部**：CPU / 内存 / 磁盘 / 负载 / Swap / 网络吞吐 / 磁盘 I/O / 温度 / SMART / ZFS / 证书 / 软件更新与重启提醒；20 秒一轮采样，1h–180 天监控曲线，总览与节点页带数据驱动的 3D 观测核心。
- **不只会看，还能动手**：浏览器 Web 终端、白名单 systemd 启停、Docker 容器与 Compose 栈启停 / 重启 / 批量操作 / inspect / exec / 日志、只读文件浏览、巡检与 journald 系统日志，全部写操作留审计。
- **告警、值班与对外状态页**：HTTP 高级检查、TCP / Ping / DNS / TLS / 数据库协议 / Push 心跳，多节点网络拨测，48 格心跳与 24h / 7d / 90d 可用率；告警历史闭环与 MTTR、维护窗口、静默时段、20+ 通知渠道、多公开状态页与公开事故历史。
- **安全可落地**：多用户 RBAC（管理员 / 运维员 / 只读访客）、API Token、TOTP 二次验证、Fernet 加密凭据库、CSRF 与 CSP、登录限流；密码只存 Argon2id 哈希，被管机只用 SSH 密钥。
- **轻量零构建**：单进程 FastAPI + SQLite 单文件；原生 JS SPA + 本地打包 three.js / ECharts / xterm.js，不加载外部 CDN，也不需要 Node 构建链；同时提供 PWA 与零第三方依赖的 Android WebView 壳。

## 界面预览

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="总览：3D 观测核心、服务健康与证书状态" width="100%">
</p>
<p align="center"><sub><b>总览</b> · 3D 节点刀片阵列实时映射服务器状态，支持拖拽旋转、滚轮缩放、双击复位；右侧汇总服务健康与证书有效期</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="服务器详情：3D 节点核心与实时指标" width="100%">
  <p align="center"><sub><b>服务器详情</b> · 3D 节点核心与三环资源仪表，配合实时指标、监控曲线、硬件卡与快捷命令</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Docker 容器：Compose 栈聚合、inspect 与 exec" width="100%">
  <p align="center"><sub><b>Docker 容器</b> · Compose 栈聚合、批量操作、inspect 脱敏详情、exec 与日志下载</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="服务状态：每个服务带心跳条与 7 天可用率" width="100%">
  <p align="center"><sub><b>服务状态</b> · HTTP / TCP / Ping / DNS / TLS / 协议 / Push 探针，48 格心跳与 7 天可用率</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/probes.png" alt="网络质量：多源多目标拨测矩阵" width="100%">
  <p align="center"><sub><b>网络质量</b> · 多源 × 多目标 TCP / Ping / HTTP 拨测，延迟、丢包、抖动与迷你趋势</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="公开状态页：维护横幅、48 格心跳条与可用率" width="100%">
  <p align="center"><sub><b>公开状态页</b> · <span class="mono">/status</span> 无需登录，展示白名单服务、维护窗口、心跳与 24h / 7d / 90d 可用率</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/catalog.png" alt="服务目录：分组展示服务入口与健康状态" width="100%">
  <p align="center"><sub><b>服务目录</b> · 按业务分组汇总服务入口，支持图标、标签、搜索与一键访问</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/incidents.png" alt="告警历史：事件从触发到恢复的完整记录" width="100%">
  <p align="center"><sub><b>告警历史</b> · 服务器 / 服务 / 资源阈值 / 证书闭环，含持续时长、峰值与 30 天 MTTR</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/tasks.png" alt="任务中心：定时备份、巡检、刷新与快捷命令" width="100%">
  <p align="center"><sub><b>任务中心</b> · 定时备份 / 巡检 / 刷新 / 白名单快捷命令，保留每次运行摘要与输出</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/login.png" alt="登录页：3D 观测信标与 Bloom 辉光" width="100%">
  <p align="center"><sub><b>登录页</b> · 观测信标 3D 场景，Bloom 后处理 + OrbitControls</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="移动端响应式总览" width="100%">
  <p align="center"><sub><b>手机端</b> · 390px 响应式布局，小屏自动降级 3D 为轻量 SVG 资源环</sub></p>
</td>
</tr>
<tr>
<td colspan="2">
  <img src="docs/assets/screenshots/team.png" alt="团队与令牌：多用户角色与 API Token 管理" width="100%">
  <p align="center"><sub><b>团队与令牌</b> · 管理员 / 运维员 / 只读访客三角色，支持成员启停、密码重置与带过期时间的 API Token</sub></p>
</td>
</tr>
</table>

## 功能一览

| 模块 | 说明 |
|---|---|
| 总览 | 在线 / 健康 / 证书摘要、3D 机群、资源仪表、服务健康与最近事件 |
| 云服务器 | 列表搜索与分组 / 状态筛选、真实指标、迷你趋势与 1h–180 天监控曲线 |
| 服务器详情 | 概览（Swap / 网络 / 磁盘 I/O / 温度电池 / 更新 / 重启）、每核 CPU 与 SMART / ZFS、systemd 服务、Docker 容器与 Compose 栈、文件管理、巡检、journald 日志、Web 终端、操作记录 |
| 服务与网络 | HTTP 高级检查、TCP / Ping / DNS / TLS / MySQL / PostgreSQL / Redis / MQTT / SMTP / FTP / SFTP / WebSocket / Docker / Push 等探针，多节点网络拨测 |
| 服务目录与状态页 | 分组 / 图标 / 标签的服务入口；`/status` 只读公开状态页、维护窗口与公开事故历史 |
| 告警与任务 | 资源阈值 + 持续时长、事件闭环与 MTTR、静默时段、Webhook / 飞书 / 企业微信 / 钉钉 / 邮件 / Bark / Telegram 等通知；定时备份 / 刷新 / 巡检 / 快捷命令 |
| 团队与安全 | RBAC 多角色、API Token、TOTP、加密凭据库、操作审计、活跃会话管理 |
| 扩展能力 | 资源 ACL、部署变量、多步骤 Procedure、跨机批量操作、DDNS、轻量 Agent、Widget SDK、Prometheus `/metrics`、书签 / 分组 / 全局搜索、工具箱 |
| 客户端 | 响应式 PWA；Android WebView 壳（`android/`，Gradle 无关，仅需 Android SDK 与 JDK） |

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
`OPSHUB_INSECURE_COOKIE=1` 只用于本地 HTTP 调试；生产环境请走 HTTPS 并去掉该变量。不设置 `OPSHUB_ADMIN_PASSWORD` 时，首次启动会生成随机初始密码写入 `$OPSHUB_DATA/initial-password.txt`（0600）。

## 部署到一台 Linux 服务器

一台入口机即可管理其余所有服务器，被管机无需安装 Agent。完整步骤、Nginx 配置、环境变量与清单字段见 **[部署与复用指南](docs/DEPLOY.md)**。

```bash
# 1. 代码与依赖
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt

# 2. 清单（不进 Git）
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
sudo vim /opt/opshub/config/inventory.yml   # 改成你的服务器

# 3. 写入 /etc/opshub.env（0600，至少 OPSHUB_DATA / OPSHUB_INVENTORY / 强密码）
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

完整字段（`certificates`、`notifications`、`quick_commands`、隧道 / 跳板、只读单元、维护窗口、定时任务、拨测规则、状态页等）见 [部署与复用指南](docs/DEPLOY.md#清单字段说明)。

## 安全与边界

- 多用户 RBAC：管理员（全部权限，含凭据库与账号管理）、运维员（查看全部并执行刷新 / 启停 / 容器 / 任务 / 通知测试）、只读访客（只读数据、日志与详情）；建议开启 TOTP 二次验证，并至少保留一个启用的管理员。
- API Token 以 `opshub_` 开头，库中只存 SHA-256 摘要，明文仅生成时显示一次；权限跟随创建者角色，支持过期时间与单独吊销。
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

前端为零构建原生 JS SPA，所有第三方前端资源均已本地打包，不请求外部 CDN；采集仅通过 SSH 执行只读 POSIX 脚本，不在被管机安装 Agent。

## 文档

- [部署与复用指南](docs/DEPLOY.md)：服务器部署、Nginx + HTTPS、清单字段、Android / PWA 构建、排查与自检
- [API 速览](docs/API.md)：登录鉴权与全部接口
- [更新日志](CHANGELOG.md)
- [安全说明](SECURITY.md)

## 许可

[MIT](LICENSE)
