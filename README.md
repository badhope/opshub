# OpsHub · 统一服务器观测台

一个部署在单台服务器上的轻量云控制台：把散落在不同机房的服务器收进一个网页里，看状态、看监控、连 Web 终端、控制 systemd 与 Docker 容器、收告警、管加密凭据；总览与节点页带真实数据驱动的 3D 观测核心和高清动态背景。

- 版本：**v1.16.0**
- 形态：FastAPI + SQLite + 零构建原生前端（xterm.js、ECharts、Fuse.js、three.js + OrbitControls + Bloom 后处理，全部本地打包），单进程、单文件数据库、无需在被管机安装 agent
- 适用：个人 / 小团队的多服务器运维；一台入口机通过 SSH 纳管其余机器，自带 PWA 与零依赖 Android WebView 壳
- 协议：MIT

> **本仓库不包含任何真实服务器信息或密钥。** `config/inventory.example.yml`、`deploy/nginx-opshub.conf.example`、`deploy/opshub.env.example` 都是模板；把真实清单放进 `config/inventory.yml`（已被 `.gitignore` 忽略），不要提交到 Git。

## 功能

| 模块 | 说明 |
|---|---|
| 总览 | 服务器在线数 / 服务健康数 / 24h 事件 / 最早证书到期；3D 观测核心（真实节点刀片阵列，OrbitControls 拖拽/缩放/双击复位，Bloom 辉光后处理，悬停查看数据、点击进入节点；降级为 SVG 星座图）、资源仪表卡、服务健康与最近事件 |
| 云服务器 | 列表（搜索 / 状态筛选）、CPU / 内存 / 磁盘 / 负载 / 运行时长 / 采集延迟 |
| 服务器详情 | 概览（含 3D 节点核心，三环实时映射 CPU / 内存 / 磁盘）、监控曲线（1h / 6h / 24h / 72h，ECharts 本地渲染）、systemd 服务启停、Docker 容器（列表 / 启停 / 重启 / ANSI 着色日志）、只读文件浏览/预览（Pygments 语法高亮）/下载、Web 终端、操作记录 |
| 服务状态 | 所有声明了 `health_url` 的应用服务健康检查、24h 可用率与响应延迟 |
| 事件告警 | 服务器离线/恢复、服务异常/恢复、证书临期；状态翻转才记录，带冷却去重；可选 Webhook 推送 |
| 操作审计 | 登录、退出、单元启停、快捷命令、打开终端、改密、二次验证、凭据增删改查、文件下载，统一留痕；支持搜索 |
| 凭据库 | 服务器/云平台/站点/邮箱等账号密码，Fernet 加密存 SQLite；列表默认掩码，支持新增/编辑/删除（编辑时账号密码留空保持原值），查看/复制写审计 |
| 设置 | 修改密码、TOTP 二次验证（pyotp + segno 二维码）、事件通知 Webhook 列表（脱敏地址 / 事件 / 启用状态）与一键测试发送、可选仓库链接 |
| 命令面板 | `Ctrl / Cmd + K` 全局搜索页面、服务器、当前节点标签与刷新操作，支持键盘上下选择与回车打开 |
| 手机 | 响应式 390px 移动端；WebGL 3D 自动降级为轻量 SVG 资源环与静态背景，保留全部管理功能；支持安装为 PWA；仓库附带 Android WebView 壳工程，可自行签名打 APK |

## 模块能力与补充说明

- **凭据库**：除列表/查看/复制外，网页端可直接新增、编辑、删除凭据；编辑时账号和密码留空会保留原有密文，不会覆盖成空；所有变更写操作审计。
- **服务器文件（只读）**：服务器详情新增「文件」标签，可沿路径浏览目录、预览 UTF-8 文本（≤ 192 KB）、下载文件（≤ 5 MB，记审计）；本机服务器直接读取，远端服务器走 SSH SFTP；文件修改仍走 Web 终端，避免网页误操作写坏配置。
- **事件 Webhook**：在 `inventory.yml` 的 `notifications` 里配置 Webhook 地址与订阅事件；事件触发时异步 POST JSON（`{source, site, event}`），支持自定义请求头鉴权，失败只记日志不影响采集；敏感 URL/Token 只放私有 `inventory.yml`。
- **监控与审计**：监控图新增 72 小时区间；操作审计支持按用户/操作/对象/详情/IP 实时搜索。
- **Docker 容器**：服务器详情新增「容器」标签，读取 `docker ps -a` 与 `docker stats --no-stream`，支持启动 / 停止 / 重启（确认弹窗 + 写审计）和查看最近 200 行日志；容器标识严格正则校验，不执行任意 shell；被管机未安装 Docker、守护进程未运行或无权限时给出明确提示，不影响其他功能。
- **3D 观测核心与高清贴图**：three.js r160 本地模块 + OrbitControls + UnrealBloomPass 后处理，总览是 6+ 节点刀片阵列、服务器详情是单节点资源环、登录页是观测信标；材质使用仓库内高清贴图（`static/textures/`：天空环境贴图、浅色陶瓷拉丝、香槟金拉丝、穿孔散热面板及对应法线贴图），经 PMREM 环境反射呈现金属与陶瓷质感。节点颜色、CPU 状态、悬停提示与点击跳转都读取真实接口数据；支持拖拽旋转、滚轮缩放、双击复位、阻尼巡航、悬停弹簧抬升与浮尘弹簧回位。Emissive / LED 点缀按真实状态着色并以 HDR 驱动 Bloom，经保留透明通道的自定义合成 Pass 叠加（低曝光线性色调映射保留金/青绿饱和度）；连续慢帧先降像素比、仍慢则自动关闭 Bloom 回退直出。
- **全站动态背景**：高清天空层跟随指针缓慢视差平移，2D canvas 绘制观测轨道弧与物理浮尘（指针斥力、阻尼、漂移回卷）；后台标签暂停，`prefers-reduced-motion` 下保持静态帧；3D 连续慢帧时先降低像素比，仍慢则关闭 Bloom 后处理回退直出保交互流畅。
- **服务器巡检（只读）**：服务器详情新增「巡检」标签，一次只读脚本采集并解析 `ss -tulpnH` 监听端口、`ps` Top 20 进程与 `df -hP` 磁盘分区，展示协议、状态、PID/进程、CPU/内存/RSS、使用率进度条；不执行任何写操作。
- **通知测试**：设置页新增「事件通知 Webhook」卡片，展示 inventory 中已配置通道的脱敏地址、订阅事件、鉴权头标记与启用状态；「测试」按钮发送一条 `kind=test` 的示例通知并记录操作审计，发送失败在界面提示具体原因。

## 快速开始（本地）

要求：Python 3.11+（推荐 3.12）。

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config/inventory.example.yml config/inventory.yml     # 改成自己的服务器，已被 git 忽略
cd backend
OPSHUB_DATA=/tmp/opshub-dev \
OPSHUB_INVENTORY=../config/inventory.yml \
OPSHUB_ADMIN_PASSWORD='replace-with-a-strong-password' \
OPSHUB_INSECURE_COOKIE=1 \
../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 17800
```

打开 <http://127.0.0.1:17800>，用 `admin` 与上面的密码登录。启动前可先跑一次自检：`.venv/bin/python scripts/doctor.py --inventory config/inventory.yml`。
`OPSHUB_INSECURE_COOKIE=1` 只用于本地 HTTP 调试；生产必须走 HTTPS 并去掉该变量。

> 不设置 `OPSHUB_ADMIN_PASSWORD` 时，首次启动会自动生成随机初始密码写入 `$OPSHUB_DATA/initial-password.txt`（0600），登录后请立即在「设置」改密。

## 给别人复用：需要改什么

这套代码本身就是可复用的框架，不需要改后端代码；只需要提供**你自己的配置**：

1. **服务器清单**：复制 `config/inventory.example.yml` → `config/inventory.yml`，按自己的机器改 `site`（`name` 会显示在登录页/侧栏/浏览器标题，`repo_url` 可选）、`certificates`、`servers`。采集器检测文件 mtime，保存后下一轮自动重载，无需重启。
2. **SSH 密钥**：在部署机上生成一把专用 `ed25519` 密钥（建议 `/opt/opshub/.ssh/id_ed25519`，`0600`），把公钥追加到各被管机对应用户的 `~/.ssh/authorized_keys`；`inventory` 里 `key` 指向它，`known_hosts` 可省略（默认 `~/.ssh/known_hosts`，也可在服务器条目里用 `known_hosts` 指定）。
3. **环境变量**：按 `deploy/opshub.env.example` 生成 `/etc/opshub.env`（`0600`），至少设置 `OPSHUB_DATA`、`OPSHUB_INVENTORY`、强随机 `OPSHUB_ADMIN_PASSWORD`；凭据库密钥可放 `OPSHUB_VAULT_KEY` 或让程序生成 `$OPSHUB_DATA/vault.key`（**务必备份**）。
4. **反向代理与 HTTPS**：把 `deploy/nginx-opshub.conf.example` 里的 `ops.example.com` 换成自己的域名，复制到 `/etc/nginx/sites-available/ops`；用 certbot 签发证书；uvicorn 只监听 `127.0.0.1:17800`。模板使用 `http2 on`，需要 **Nginx 1.25.1+**（Debian 13 / Ubuntu 25.04+ 自带版本满足；更早系统请自行升级 Nginx）。
5. **可选项**：在仓库 `Settings → Secrets and variables → Actions → Variables` 设置 `OPSHUB_URL`，启用 `.github/workflows/uptime.yml` 的外部拨测；设置 `inventory.yml` 里的 `site.repo_url` 让「设置 → 关于」显示你的仓库链接。

### 部署到一台 Linux 入口机（systemd + Nginx）

```bash
# 1. 代码放到 /opt/opshub（建议使用独立系统用户运行）
useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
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

- 服务以非 root 的 `opshub` 用户运行；若要让它在入口机上重启/停止系统级 systemd 单元（`transport: local` 且 `sudo: true`），才需要给它配置受限或 NOPASSWD 的 sudoers 规则；不需要本机服务控制时可保持 `sudo: false`。
- 被管机的用户级 systemd 单元在 `units` 里写 `{ name: xxx.service, scope: user }`；只读展示的单元写 `control: false`；所有可操作单元必须在 inventory 白名单中，接口不会接受未登记单元。
- 反向代理必须保留 WebSocket 升级头（`Upgrade` / `Connection`），模板已配好；`proxy_read_timeout 3600s` 用于长连接终端。
- 更新版本时只更新代码与静态文件，**不要覆盖服务器上的 `config/inventory.yml`、`/etc/opshub.env`、`.ssh/` 与 `data/`**。

## 清单字段说明（`config/inventory.yml`）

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
    ssh_host: 127.0.0.1              # 可选：实际连接地址（走隧道/跳板时用，host 仍作展示）
    ssh_port: 2222                  # 可选：实际 SSH 端口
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

## 项目结构

```
backend/        FastAPI 应用（app.py / schemas.py / collector.py / auth.py / db.py / inventory.py / metrics.py / sshutil.py / files.py / containers.py / diag.py / notify.py / vault.py / vault_import.py）
static/         index.html / app.css / app.js / ops3d.js / opsfx.js / sw.js / manifest.webmanifest / textures（高清贴图与法线图）/ vendor（xterm.js、xterm-addon-fit、echarts.min.js、fuse.min.js、three.module.min.js、OrbitControls.js、postprocessing/ + 许可证）
config/         inventory.example.yml（模板）；真实 inventory.yml 与 inventory.local.yml 已被 git 忽略
deploy/         opshub.service、nginx-opshub.conf.example、opshub.env.example
android/        零依赖 Android WebView 壳源码与 build_apk.sh
scripts/        check_privacy.py（防泄漏扫描）、doctor.py（部署自检）
tests/          pytest 单元测试（conftest.py、test_core.py）
.github/        ci.yml（测试 + 隐私检查）、uptime.yml（可选外部拨测，读取仓库变量 OPSHUB_URL）
SECURITY.md     漏洞报告与部署安全底线
```

## 技术选型

| 能力 | 选用 | 说明 |
|---|---|---|
| Web 框架 / ASGI / HTTP | FastAPI / uvicorn / httpx | 单进程服务 API、WebSocket 终端与健康检查 |
| 请求校验 / 清单模型 | Pydantic v2（FastAPI 依赖） | `inventory.yml` 模型校验与归一化；API 请求体模型取代手写字段检查，统一返回 400 中文错误 |
| 路由鉴权 / 错误处理 | FastAPI Depends + exception_handler | 会话与 CSRF 依赖注入；文件/容器/巡检自定义异常统一映射 JSON HTTP 错误 |
| 环境变量解析 | python-dotenv | `doctor.py` 读取 `/etc/opshub.env` 与引号/注释解析 |
| SSH / PTY 终端 | asyncssh + ptyprocess | 连接、`bash -s` 执行、PTY 交互走协议库；校验密钥与 known_hosts |
| TOTP 二次验证 | pyotp + segno | 生成密钥、校验、`otpauth://` URI 与本地二维码 SVG |
| 密码哈希 | argon2-cffi | 仅使用 Argon2id |
| 凭据加密 | cryptography.Fernet | AES-128-CBC + HMAC，密钥独立存放 0600 |
| 监控图表 | Apache ECharts 5.5.1 | 本地 `static/vendor/echarts.min.js`（Apache-2.0，附 LICENSE） |
| 3D 观测核心 / 相机 | three.js r160 + OrbitControls + Bloom 后处理 | 本地 `three.module.min.js`、`OrbitControls.js` 与 `postprocessing/`（MIT）；PBR 贴图放 `static/textures/`，不请求外部 CDN；总览与节点支持拖拽旋转、滚轮缩放、双击复位与阻尼巡航；隔离 Bloom 纹理 + 保透明合成 Pass + 低曝光线性色调映射，慢帧自动降级 |
| Web 终端 / 日志前端 | xterm.js 5.3 + fit addon | 本地 vendor，附 `xterm.LICENSE.txt`；终端交互与容器日志只读着色（保留 Docker ANSI 颜色） |
| 模糊搜索 | Fuse.js 7.1.0 | 本地 `static/vendor/fuse.min.js`（Apache-2.0，附 `fuse.LICENSE.txt`）；服务器、审计、凭据与命令面板支持模糊匹配 |
| 文件语法高亮 | Pygments | 服务端只读高亮（monokai、仅 ≤64 KB、HTML 转义），未知类型降级纯文本 |
| 配置 / 数据库 | PyYAML / SQLite 标准库 | SQLite 单文件 + WAL，每日在线备份保留 7 天；表结构与查询保持轻量封装 |

刻意保留的轻量边界：前端零构建原生 JS SPA；采集只通过 SSH 执行一段只读 POSIX 脚本，不在被管机安装 agent 或 psutil。已评估但不引入的生态：SQLAlchemy/Alembic（单文件 SQLite 与固定表结构，封装已够小）、Docker Python SDK（远端无 agent，CLI 更通用）、Workbox（当前 service worker 仅网络优先 + 离线回退约 54 行）、UI 组件库（会引入构建链并推翻现有「夜间观测站」视觉）。服务器概览的 CPU/内存/磁盘迷你趋势来自 `/api/servers/{sid}` 返回的最近 20 次真实 `metrics` 采样。

## 安全模型

- 面板是「一把钥匙开所有门」：必须使用强密码；建议登录后在「设置」开启 TOTP 二次验证。
- 会话 Cookie：`HttpOnly; Secure; SameSite=Lax`，12 小时（勾选记住设备 7 天）；写接口要求 `X-CSRF-Token`；登录失败限流（同 IP 10 分钟内 5 次）；WebSocket 校验 Origin。
- 安全响应头：`Content-Security-Policy`、`Permissions-Policy`、`X-Frame-Options`、`X-Content-Type-Options`、`Referrer-Policy`。
- 只暴露 inventory 里登记的服务器、服务与白名单 systemd 单元；所有快捷命令都是显式配置的命令字符串，不接受前端任意命令。
- 不存明文登录密码：控制台密码只存 Argon2id 哈希；被管机仅使用 SSH 私钥；凭据库账号密码用 Fernet 加密存 `vault_items`，列表接口不返回账号/密码密文。
- 公开仓库只放代码与模板；真实 IP、域名、端口、用户名、单元名、`inventory.yml`、`.env`、SSH 私钥、`vault.key`、`data/` 与签名 keystore 都不要提交。
- 数据备份：`$OPSHUB_DATA/backups/opshub-YYYYMMDD.db` 每日在线备份、保留 7 天（同盘备份，防误删/损坏；异地容灾请另行同步 `opshub.db` 与 `vault.key`）。
- 凭据库种子导入：`backend/vault_import.py <seed.json>`（幂等，按 分类+标题 更新）；种子文件包含明文凭据，导入后请安全删除，不要进仓库。

## 手机 / 安卓

### PWA（安装到桌面）

1. 用 Android Chrome（或 iPhone Safari「添加到主屏幕」）打开你的 OpsHub 域名并登录；
2. Chrome 右上角菜单 →「安装应用」/「添加到主屏幕」；
3. 桌面出现 OpsHub 图标，点开即全屏 standalone。

实现：`/manifest.webmanifest`、`/static/icons/*`（192/512/maskable）、`/sw.js`（network-first，只缓存静态外壳，不缓存 `/api/` 与 WebSocket；按版本清理旧缓存）。

### Android APK（零依赖 WebView 壳）

仓库 `android/` 提供原生 Java WebView 壳源码（无 AndroidX / Gradle 依赖）：应用名 `OpsHub`，包名 `top.badhope.opshub`，默认站点地址是模板占位 `https://ops.example.com/`。功能：JS / DOM Storage / Cookie 持久化、同域 HTTPS 内留、外链系统浏览器、拒绝混合内容与 SSL 错误、断网重试页、返回键走 WebView 历史、横竖屏不重载、浅色状态栏。

构建需要 Android SDK `build-tools;35.0.0` 与 `platforms;android-35`、JDK 11+（无 `javac` 时安装/设置 `ECJ_JAR` 使用 Eclipse ECJ 编译）：

```bash
cd android
OPSHUB_KS=/path/to/your-release.keystore OPSHUB_KS_PASS='<签名密码>' \
OPSHUB_SITE_URL='https://ops.example.com/' OPSHUB_SITE_HOST='ops.example.com' \
ECJ_JAR=/path/to/ecj.jar \
  ./build_apk.sh /path/to/OpsHub-v1.16.0.apk
```

- `OPSHUB_SITE_URL` 与 `OPSHUB_SITE_HOST` 必须同时提供（构建脚本会改写 `build/res-src/values/strings.xml`，不落仓库）；
- `versionCode 11600` / `versionName 1.16.0`；`minSdk 26`（Android 8.0+）、`targetSdk 34`、权限仅 `INTERNET`；
- 自定义包名/应用名：改 `AndroidManifest.xml` 的 `package`、`src/top/badhope/opshub/` 路径与 `MainActivity.java` 包声明，或直接用 Android Studio 打开 `android/` 作为源码参考；
- 发布签名密钥只放在本机安全位置；升级 APK 必须使用同一把 keystore，否则手机会要求先卸载旧版；`*.apk` / `*.keystore` 已被 `.gitignore` 忽略。

## API 速览

除 `/api/health`、`/api/site`、`/api/login` 外都要登录 Cookie；写接口还需要 `X-CSRF-Token` 请求头（登录与 `/api/me` 返回）。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET / HEAD | `/api/health` | 健康检查（名称、版本、时间戳） |
| GET | `/api/site` | 公开的站点信息：`{name, version}`（登录页展示用，不含敏感配置） |
| POST | `/api/login` | 登录（账号 + 密码 + 可选 TOTP；失败 5 次锁 10 分钟） |
| POST | `/api/logout` | 退出 |
| GET | `/api/me` | 当前用户 / CSRF / 版本 / 站点信息（含可选 `repo_url`） |
| GET | `/api/overview` | 总览（摘要、服务器、服务、证书、最近事件） |
| GET | `/api/servers`、`/api/servers/{id}` | 服务器列表 / 详情（含单元状态、事件） |
| GET | `/api/servers/{id}/metrics?hours=1` | 监控曲线（1–72 小时，自动分桶） |
| POST | `/api/servers/{id}/refresh` | 立即重新采集 |
| GET | `/api/servers/{id}/files?path=/` | 只读浏览服务器目录（本地直读 / 远端 SFTP，最多 500 项） |
| GET | `/api/servers/{id}/files/preview?path=` | 文本文件预览（≤ 192 KB，二进制标记） |
| GET | `/api/servers/{id}/files/download?path=` | 下载文件（≤ 5 MB，写审计） |
| GET | `/api/servers/{id}/containers` | Docker 容器列表 + 瞬时 CPU / 内存统计（无 Docker 时 `available:false` + 原因） |
| POST | `/api/servers/{id}/containers/{cid}/action` | `{action: start\|stop\|restart}`，容器标识正则校验，写审计 |
| GET | `/api/servers/{id}/containers/{cid}/logs?tail=200` | 容器最近 50–500 行日志（ANSI 清理、最多 96 KB），写审计 |
| GET | `/api/servers/{id}/diagnostics` | 只读巡检：监听端口、Top 20 进程、磁盘分区快照 |
| GET | `/api/notifications` | 事件 Webhook 通知列表（地址脱敏，不返回鉴权头内容） |
| POST | `/api/notifications/{id}/test` | 向指定 Webhook 发送 `kind=test` 测试通知（需 CSRF，写审计） |
| POST | `/api/servers/{id}/units/action` | `{unit, scope, action: restart\|start\|stop}`，白名单校验 |
| POST | `/api/servers/{id}/run` | `{index}` 执行 inventory 里的快捷命令 |
| GET | `/api/services` | 全部服务健康 + 24h 可用率 |
| GET | `/api/events?level=` | 事件告警 |
| GET | `/api/audit?server_id=` | 操作审计 |
| WS | `/api/servers/{id}/terminal` | Web 终端（JSON：input / resize / data / exit） |
| GET | `/api/vault` | 凭据库列表（只返回标题、分类、备注等元信息） |
| POST | `/api/vault` | 新增凭据（需 CSRF，加密存库，记审计） |
| PUT | `/api/vault/{id}` | 编辑凭据（账号/密码留空保持原值，需 CSRF，记审计） |
| DELETE | `/api/vault/{id}` | 删除凭据（需 CSRF，记审计） |
| POST | `/api/vault/{id}/reveal` | 解密查看单条凭据的账号 / 密码（需 CSRF，记审计） |
| POST | `/api/settings/password` | 修改密码（改后全部会话失效） |
| POST | `/api/settings/2fa/init\|enable\|disable` | TOTP 二次验证 |

## 自检、防泄漏与 CI

```bash
# 部署 / 启动前自检：Python 版本、依赖、inventory 占位符、单元名、密钥权限、Cookie/密码/数据目录/vault.key
.venv/bin/python scripts/doctor.py --inventory config/inventory.yml --env-file /etc/opshub.env

# 公开仓隐私检查（CI 与 pre-commit 共用；默认扫描 git 跟踪文件）
python3 scripts/check_privacy.py
git config core.hooksPath .githooks    # 启用提交前检查（只扫描暂存区）
OPSHUB_PRIVACY_DENY_FILE=/path/to/private-terms.txt python3 scripts/check_privacy.py --deny-file /path/to/private-terms.txt
```

- `check_privacy.py` 会拦截：`config/inventory.yml`、`.env`、SSH 私钥、`*.pem/key/keystore/apk/db`、私钥块、常见云厂商/模型平台 Token、未占位的 `OPSHUB_ADMIN_PASSWORD`/`OPSHUB_VAULT_KEY`、以及非文档/私网/回环范围的公网 IPv4；还支持用私有禁止词文件检查自己的域名、机房名与内部项目名（禁止词文件不要进仓库）。
- `.github/workflows/ci.yml` 在每次 push / PR 自动执行：隐私检查、`pytest`、`node --check static/app.js static/opsfx.js static/ops3d.js`。
- 漏洞报告与部署底线见 [`SECURITY.md`](SECURITY.md)。

## 测试与检查

```bash
.venv/bin/python -m pytest -q      # 24 项单元测试：Argon2id / TOTP / 指标解析 / 单元名校验 / Pydantic inventory 校验与容错 / 请求体模型 / 凭据库 CRUD / 文件浏览 / 容器解析与命令 / 巡检解析 / Webhook 列表与测试 / 备份 / PWA / 示例清单 / 版本一致性 / SQLite WAL
node --check static/app.js && node --check static/opsfx.js && node --check static/ops3d.js   # 前端语法
python3 scripts/check_privacy.py    # 公开仓隐私/密钥扫描
```


## 排查提示

- **启动报找不到 inventory**：确认 `OPSHUB_INVENTORY` 指向已复制的 `config/inventory.yml`（模板文件不会自动生效）。
- **Web 终端连不上**：确认反向代理保留 `Upgrade` / `Connection` 头，且 `proxy_read_timeout` 足够长；确认被管机 SSH 公钥已授权、`known_hosts` 包含目标主机指纹。
- **Android WebView 白屏**：确认手机能直接访问 `OPSHUB_SITE_URL`；壳只允许同域 HTTPS 在应用内加载，模板占位 `ops.example.com` 未替换时会打不开。
- **更改域名/版本**：同步改 inventory 的 `site.public_url`、Nginx 模板域名、Android 构建时的 `OPSHUB_SITE_URL/HOST`；发版时同步更新 `backend/app.py` 的 `VERSION`、`static/index.html` 的 `?v=`、`static/sw.js` 的缓存名与 `AndroidManifest.xml` 的版本号。
- **容器标签显示「未启用」**：确认被管机已安装 Docker 且 SSH 用户属于 `docker` 组（或具备权限）；容器操作只接受 `start / stop / restart`，不会执行任意命令。
- **3D 核心未出现**：桌面端需浏览器支持 WebGL；移动端（<760px）或 `prefers-reduced-motion` 会自动使用轻量 SVG 资源环与静态背景，不影响数据与操作。
- **测试 Webhook 失败**：检查入口机到目标 URL 的网络与 TLS、URL 路径以及 `headers` 鉴权配置；设置页显示的是脱敏地址（保留 host/path，隐藏 query 内容与 userinfo），不代表真实请求地址缺参数。

MIT License.
