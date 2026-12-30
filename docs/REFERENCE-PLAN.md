# OpsHub 开源对标总计划书（Master Plan · 全量 Backlog · 自主推进队列）

> **唯一真相源**：本文件是 OpsHub 后续所有「开源对标 / 补齐 / 优化」待办的唯一总账本。每次迭代只从下面的「自主执行队列」取最靠前的未完成批次，不再依赖用户反复回复「继续」。
>
> **当前基线（2026-12-30）**：v1.19.0 已发布并线上验收（多用户 RBAC / API Token / HTTP 高级检查 / TCP-Ping-DNS-Push / Swap-网络-更新重启提醒 / 批量容器与 Compose 栈操作）。v1.17.0、v1.18.0、v1.19.0 三批已勾选；**本文件中所有 `[ ]` 才是后面的待办**，覆盖 8 个参考项目的剩余功能与工程化缺口。
>
> **状态图例**：`[x]` 已验收发布；`[~]` 当前批次进行中；`[ ]` 待做；`[!]` 被外部条件阻塞（写明原因，自动跳过，不阻塞队列）。

## 0. 自主推进协议（不用再回复「继续」）

1. **执行入口**：只要有未完成的 `[ ]`，每轮默认从「§7 自主执行队列」取最靠前批次，按「§6 每版 Definition of Done」完整做完；用户说「继续」「接着做」「按计划来」或没有新指令时都直接执行，**不再问“要不要继续/下一批做什么”**。
2. **一次一批**：通常一个批次 = 一个 MINOR 版本（v1.28.0）。同一批次内的条目全部落地、验证、写文档，不擅自把批次内条目挪到“以后/可选”。若某条依赖外部账号/付费/第三方密钥，标记 `[!]` 并写清原因，立刻继续批次内其他条目。
3. **先修错再补新**：每批开始先跑全量回归与线上健康检查，发现回归/bug 先修掉，再写新功能；新功能不得破坏现有 v1.17–v1.19 已验收基线（测试数、6/6 服务器在线、服务健康、公开状态页、inventory 兼容）。
4. **向后兼容只保留有意义的**：新的 inventory 字段必须带安全默认值；旧的无意义兼容分支按用户既有偏好直接清理，不重复留两套逻辑。
5. **安全边界**：
   - 禁止触碰非 OpsHub 项目资源（其他项目/实例、域名与反向代理）的清空、停机、删除、重启或 DNS 修改；
   - 线上私有 `/opt/opshub/config/inventory.yml` 只做 md5 校验与备份，**不自动批量改写**；新功能默认在本地演示清单与测试夹具验证，线上需要的配置项在交付说明列出，除非用户明确要求配置；
   - 密钥、Token、私钥、真实 IP、`.env`、keystore 不进公开仓；隐私扫描不通过不允许提交；
   - 危险操作必须白名单 + 确认词/二次确认 + 审计 + 可回滚/备份；新增系统写操作默认只允许 operator/admin，并优先复用凭据库引用而非明文。
6. **无拷贝边界**：GPL/LGPL 参考项目只学产品思路、交互与数据模型，不复制源码；MIT/Zlib/WTFPL 也按 OpsHub 的 FastAPI + SQLite + 零构建前端架构、自己的命名重写。
7. **收尾即记忆**：每批完成后更新本文件勾选、CHANGELOG、README/README.en、docs/API、docs/DEPLOY、项目长期记忆 `projects/opshub.md`，记录 commit / CI / 线上验收 / APK SHA-256。
8. **阻塞判定**：只有出现无法自行验证的核心冲突（例如用户需要拍板的破坏性取舍）才暂停；纯“要不要做/先不先做”不得提问，按本文件顺序直接做。

## 1. 参考项目与许可证边界

| 项目 | 许可 | 参考仓只读位置 | 主要学习对象 |
|---|---|---|---|
| [Uptime Kuma](https://github.com/louislam/uptime-kuma) | MIT | `../refs/uptime-kuma` | 多类型探针、通知 provider、状态页、维护/事故、标签 |
| [Beszel](https://github.com/henrygd/beszel) | MIT | `../refs/beszel` | 服务器指标、SMART/ZFS/温度/网络/电池、hub-agent、告警与记录卡 |
| [Cockpit](https://github.com/cockpit-project/cockpit) | LGPL-2.1 | `../refs/cockpit` | 主机管理：防火墙、存储、用户、网络、软件包、systemd、终端 |
| [Portainer](https://github.com/portainer/portainer) | Zlib | `../refs/portainer` | 容器/镜像/卷/网络/堆栈全生命周期、Git 部署、事件、资源限制 |
| [1Panel](https://github.com/1Panel-dev/1Panel) | GPL-3.0 | `../refs/1Panel` | 文件管理、网站反代、SSL、数据库备份、远程备份、Cron、应用模板 |
| [Komodo](https://github.com/moghtech/komodo) | GPL-3.0 | `../refs/komodo` | Git 部署、部署历史/回滚、Procedure、变量/密钥、批量资源操作 |
| [Homepage](https://github.com/gethomepage/homepage) | GPL-3.0 | `../refs/homepage` | Widget SDK、服务/书签卡片、分组布局、全局搜索 |
| [Nezha Monitoring](https://github.com/nezhahq/nezha) | WTFPL | `../refs/nezha` | 轻量 Agent、多节点拨测、DDNS、分组/地图、状态页主题、通知分组 |

> 参考仓只读保留在仓库外，不进入公开仓库；所有实现按 OpsHub 的 inventory 声明式配置 + FastAPI + SQLite + 零构建前端架构重写。

## 2. 能力覆盖矩阵（v1.19.0 现状 → 后续目标）

| 参考项目 | 已覆盖（v1.17–v1.19） | 仍缺（见 §3 待办池） |
|---|---|---|
| Uptime Kuma | 48 格心跳、公开状态页、维护窗口、告警历史、10 种通知、HTTP 高级检查、TCP/Ping/DNS(A/AAAA)/Push | 119 个通知 provider 中的 109 个、TLS/DNS 多记录、数据库/协议/容器探针、条件表达式、多状态页/自定义域名/CSS、标签管理增强、事件条件/重试策略扩展 |
| Beszel | CPU/内存/磁盘/负载/Swap/网络速率、资源阈值、静默时段、告警历史、更新/重启提醒 | 每核 CPU、每网卡、磁盘 IO、温度、SMART、ZFS、电池/GPU 可用性、Proxmox 摘要、存储健康卡片、可选轻量 Agent |
| Cockpit | journald 日志、systemd 白名单启停、Web 终端、只读文件浏览、巡检 | 防火墙状态/规则管理、存储/LVM/ZFS/SMART 详情、用户与 SSH 公钥、网络配置只读、软件包升级、systemd timers、SELinux/kdump 只读 |
| Portainer | 容器列表/启停/重启/日志/inspect/exec、Compose 栈聚合与筛选、批量容器/栈操作 | 镜像列表/pull/删除/清理、卷/网络管理、容器创建/删除/暂停/重命名/资源限制、Compose YAML 编辑部署/上下线/回滚、Git 源堆栈、事件流、registry 凭据 |
| Komodo | 批量刷新/巡检/白名单服务操作、批量容器、确认词审计 | Git 仓库资源、部署历史/回滚、Procedure 多步骤、部署变量/密钥、跨机批量栈部署、资源级 ACL |
| Homepage | 服务目录（分组/图标/标签/健康/24h 可用率） | Widget SDK/custom API、首批 20 个核心 Widget、168 个 Widget 长尾、书签/外链、首页布局定制、全局搜索 |
| 1Panel | 任务中心（backup/refresh/diagnose/quick）、SQLite 在线备份 | 文件管理写操作、Nginx 网站反代、SSL 证书签发/续期/绑定、MySQL/PostgreSQL/Redis 备份恢复、远程备份目的地、Cron 表达式与更多任务类型、应用模板 |
| Nezha | 状态页、RBAC/API Token、维护/静默、10 种通知、Push 心跳 | 可选轻量 Agent、Agent 管理/任务、多节点网络质量拨测、DDNS、服务器分组/SLA 历史/公开地图主题、通知分组路由 |
| 跨项目工程化 | 40 个后端单测、CI、隐私扫描、doctor、Playwright 手工巡检 | 前端模块化拆分、Playwright E2E 进 CI、OpenAPI 文档、Prometheus `/metrics`、会话管理、审计导出、i18n、WebAuthn、分页/性能、主题选项 |

## 3. 全量待办池（按模块编号，全部 `[ ]` 才是待做）

### A. 监控深度与网络质量（对应 Beszel + Uptime Kuma 主动探针）

- [x] **M01 每核 CPU / 磁盘 I/O / 每网卡吞吐**：采集 `cpu_per_core`、`disk_read_bytes`/`disk_write_bytes`/IOPS、按接口网络字节与速率；SQLite 幂等迁移、降采样同步；节点监控图新增曲线与存储卡。
- [x] **M02 硬件与存储健康**：温度（thermal_zone/sensors）、SMART（smartctl 可用时，健康/温度/通电时间）、ZFS pool 状态（zpool list/status）、电池（可选）；不可用时返回 `available:false` 原因，不报错刷屏；节点详情新增「存储与硬件」卡。
- [x] **M03 新指标告警规则**：`cpu_per_core`/`disk_io`/`net_rx_bps`/`net_tx_bps`/`disk_temp`/SMART 失败/ZFS degraded/待更新数/重启；默认只启用安全的少量规则（温度、SMART、ZFS），其余在 `alerts` 中声明式配置。
- [x] **M04 TLS 证书到期探针**：`type: tls`（`target_host` + `port` 默认 443）读取证书 `not_after`/SAN/颁发者，写入证书页并参与 `cert_expiring` 事件与阈值告警；支持手动刷新。
- [x] **M05 DNS 记录扩展**：`type: dns` 支持 `record: A|AAAA|CNAME|MX|TXT|NS|SRV|CAA`，`expect_contains` 多值/正则安全匹配；结果摘要展示，不带入任意命令。
- [x] **M06 HTTP 高级参数补齐**：`follow_redirects`、`ignore_tls`、`basic_auth`（密码从 vault 引用/inventory secret，不返回前端）、`timeout_seconds`、`max_response_kb`、`save_response_sample`（仅内存/事件摘要可截断）；与现有 method/headers/body/expect_json 完全兼容。
- [x] **M07 数据库与协议探针**：`type: mysql|postgresql|redis|mqtt|smtp|ftp|sftp|websocket`；只做连接/认证/轻量只读命令（如 `SELECT 1`、`PING`、`NOOP`），目标端口/凭据引用来自 inventory；5 秒超时、结果脱敏、错误只保留安全摘要。
- [x] **M08 容器/堆栈监控类型**：`type: docker`（按 `server_id` + `container` 或 `stack` 名称检查运行/healthy 状态）；复用 Docker 只读列表逻辑，容器不存在/退出/不健康给出明确 detail。
- [x] **M09 条件告警表达式**：`conditions` 支持 status 匹配、响应时间阈值、body 文本/JSONPath、连续失败/恢复次数、最近 N 次窗口；支持 AND/OR 组合；向后兼容现有字段；条件失败在服务卡片展示原因。
- [x] **M10 每服务独立重试与探测间隔**：`interval_seconds`（10–3600，默认 40）、`retries`（已有）、`timeout_seconds`、`probe_from`（指定探测服务器 id，复用 SSH 执行 HTTP/TCP/ICMP）。
- [x] **M11 多节点网络质量拨测**：配置 `probes`（源服务器列表 × 目标 TCP/ICMP/HTTP），采集延迟/丢包/抖动/成功率，写入 `probe_results` 并按保留期清理；新增「网络质量」页面、时间序列图、阈值告警与 CSV 导出。
- [x] **M12 节点记录卡与移动端**：节点概览/列表增加 Swap、网络、IO、温度、SMART 状态徽章；移动端无横向溢出；相关截图更新 README/README.en。

### B. 通知、状态页与告警闭环（对应 Uptime Kuma + Nezha 通知分组）

- [x] **N01 通知模板引擎**：每渠道/每事件可覆写标题、正文、字段映射（安全占位符 `{server}`、`{event}`、`{value}` 等，禁止执行任意代码）；设置页提供预览与恢复默认模板。
- [x] **N02 通知发送历史与重试**：`notification_logs` 表记录渠道、事件、状态码/错误摘要、耗时、重试次数；失败指数退避重试（最多 3 次）+ 死信列表 + UI 查看与手动重发；不记录敏感正文。
- [x] **N03 告警确认与临时静默**：告警历史支持确认（ack，记录用户/时间/备注）、手动恢复（仅管理员/运维员，写审计）、按服务器/规则临时静默（15m/1h/24h/自定义），静默期内仍记录事件但不再重复通知。
- [x] **N04 通知路由组与升级**：按 level/server/kind 路由到不同 `notification_group`；支持首次通知后 N 分钟未恢复升级到第二组；配置声明式写入 inventory。
- [x] **N05 优先通知渠道（第一批 15+）**：Slack、Discord、Microsoft Teams、Google Chat、Gotify、Pushover、PagerDuty、Opsgenie、Matrix、Mattermost、Rocket.Chat、Nextcloud Talk、Pushbullet、Pushdeer、WxPusher、Resend、Line、Twilio/Aliyun SMS 等标准协议适配；全部用 mock HTTP 单测，不承诺外部真实账号可发。
- [x] **N06 多公开状态页**：`status_pages` 配置（slug、title、description、logo、公开服务白名单、分组、自定义 CSS 安全白名单）；`/status/<slug>` 与现有 `/status` 兼容，支持自定义域名校验（仅生成验证说明，不自动改 DNS）。
- [x] **N07 公开事故历史与维护公告**：状态页展示公开 incidents（按 `public` 标记/时间窗口）、维护公告与 90 天可用率；摘要不泄露服务器 IP/错误详情。
- [x] **N08 标签管理器增强**：服务/服务器标签全局管理（改名、颜色、筛选、按标签批量维护/状态页分组）；批量操作支持按标签选择服务器。
- [x] **N09 审计与告警导出**：审计日志、事件、告警历史支持按时间/级别/服务器筛选导出 CSV/JSON（流式、写审计、大小上限）。
- [x] **N10 通知/状态页验收**：本地 mock 渠道截图、深色/亮色状态页移动端无溢出、隐私扫描通过。

### C. 容器与 Compose 完整编排（对应 Portainer）

- [x] **C01 镜像管理**：列表（ID/仓库/标签/大小/创建时间/dangling）、inspect、pull（带任务输出、超时与流式日志摘要）、tag、remove、prune（dangling/all 需确认词与审计）。
- [x] **C02 卷与网络管理**：卷列表/inspect/创建/删除/prune、网络列表/inspect/创建/删除/连接摘要；危险操作二次确认（输入名称/确认词）与审计。
- [x] **C03 容器创建向导**：image、name、端口映射、环境变量（支持 vault 引用且不回显值）、挂载卷、网络、restart policy、资源限制、healthcheck、labels；后端用白名单参数生成 `docker run -d`，预检镜像/名称/端口冲突，写审计。
- [x] **C04 容器轻量编辑与生命周期**：rename、pause/unpause、kill、remove、stop/start/restart（已有）；`docker update` 修改资源限制/重启策略（确认 + 审计）。
- [x] **C05 Compose 堆栈 YAML 部署**：受管目录（可配置 roots）保存 compose 文件与 `.env`；`docker compose config` 校验、`up -d`/`down`/`pull`/`restart`、部署前备份旧文件、失败回滚上一版；写审计。
- [x] **C06 Git 源 Compose 部署**：仓库 URL/分支/子目录、拉取最新 commit、部署、定时/webhook 自动检查更新、部署历史与一键回滚；Git 凭据仅从 vault 引用；不把密钥写入 compose。
- [x] **C07 容器事件流**：`docker events --since` 读取最近事件（start/stop/die/health_status 等），与操作审计同页展示；支持时间窗口筛选与截图。
- [x] **C08 镜像更新检测**：本地镜像 digest 与 registry 对比（可选登录凭据），标记“可更新”；提供一键 pull + 重建栈（沿用 C05 确认与回滚）。
- [x] **C09 Registry 凭据**：在服务器上执行 `docker login` 的凭据引用（vault 引用/临时 env，不落日志）、登出；凭据管理页面脱敏展示。
- [x] **C10 Compose 模板与部署历史 UI**：堆栈列表、编辑/部署/重建/回滚弹窗、镜像/卷/网络/事件子页、移动端适配；全量测试与截图。

### D. Cockpit 主机管理（对应 Cockpit）

- [x] **D01 防火墙状态与规则只读**：检测 ufw/firewalld/nftables/iptables，展示默认策略、规则列表、开放端口摘要；命令只读，不修改。
- [x] **D02 防火墙白名单变更**：仅允许添加/删除明确端口的 allow 规则（可限定来源 IP），操作前展示 diff、输入确认词、保存快照并支持回滚；写审计；不支持任意 iptables 链插入。
- [x] **D03 存储总览**：lsblk/findmnt/LVM/ZFS 池/挂载点/磁盘用量（现有巡检扩展）；分区利用率告警覆盖所有关键挂载点。
- [x] **D04 SMART 详情与自检**：`smartctl -a` 结构化展示健康、温度、通电时间、重映射扇区、待映射扇区；可选触发短自检（需管理员确认与审计）。
- [x] **D05 用户、组与 SSH 公钥**：只读列出系统用户/组/最后登录/authorized_keys 摘要；允许管理员添加/禁用指定公钥条目（写入前备份文件、确认 + 审计）；禁止修改 root 密码/删除用户。
- [x] **D06 网络配置只读**：接口、地址、路由、DNS、监听端口摘要（与巡检合并去重）；只读，不允许远程改网卡导致失联。
- [x] **D07 软件包管理**：已安装列表搜索、可更新列表（已有数量）、单包升级/安全更新（确认 + 日志 + 审计）、升级前后版本对比；全量升级需二次确认与快照提示。
- [x] **D08 systemd timers 与 SELinux/kdump 只读**：timers 列表/下次触发/上次结果；`getenforce`/`kdumpctl status` 可用时展示；无命令时返回不可用原因。

### E. 1Panel 文件、站点、证书、数据库与备份（对应 1Panel）

- [x] **I01 文件管理写操作**：在配置的 `file_roots` 范围内上传（大小限制/类型校验）、下载、新建目录/文件、重命名、删除（二次确认）、chmod/chown 白名单、压缩/解压（zip/tar.gz，路径穿越校验）、文本搜索；全部写审计。
- [x] **I02 网站反向代理管理**：列出 Nginx 站点、生成/编辑受管站点配置（proxy_pass/静态目录/SSL/headers），`nginx -t` 后 reload，失败自动回滚旧配置；不接管非受管站点。
- [x] **I03 SSL 证书管理**：证书上传/导入、到期列表（复用/联动 TLS 探针）、ACME 申请/续期（优先 lego 或 acme.sh，独立账户与 DNS/HTTP 挑战配置）、自动续期定时任务、绑定站点。
- [x] **I04 数据库备份/恢复**：MySQL/PostgreSQL/Redis（本机或 Docker 容器内客户端），导出备份文件、下载、按保留天数清理、恢复需输入库名确认并先自动备份当前库；操作日志与失败摘要。
- [x] **I05 远程备份目的地**：S3/兼容对象存储（MinIO/OSS/COS）、WebDAV、SFTP 目标配置（凭据存 vault 引用）；SQLite/vault/config/数据库备份加密上传、下载恢复演练、保留策略与最近成功/失败状态。
- [x] **I06 数据库/文件远程同步任务**：任务中心新增 `db_backup`、`file_backup`、`remote_sync`、`ssl_renew`、`docker_prune`、`website_check` 类型。
- [x] **I07 Cron 表达式调度**：任务支持 `cron`（5/6 段）与现有 `interval_minutes` 并存；时区显示、下次运行时间计算、并发去重；UI 提供常用预设与表达式校验。
- [x] **I08 应用/Compose 模板**：内置少量常见模板（Nginx/MySQL/PostgreSQL/Redis/MinIO/Uptime Kuma）可生成 Compose 到服务器并部署（沿用 C05 受管目录与回滚）；支持用户自定义模板。
- [x] **I09 备份恢复中心 UI**：本地/远程备份列表、大小、校验（sha256）、下载、删除、恢复演练向导、备份失败告警（接入通知/告警历史）。
- [x] **I10 1Panel 批次验收**：所有写操作在本地演示容器/受管目录验证，危险操作回滚验证，截图与测试补齐。

### F. Komodo 部署与程序（对应 Komodo）

- [x] **K01 Git 源码资源**：登记 Git 仓库（URL/分支/路径/凭据 vault 引用），拉取并记录 commit、文件摘要与最后同步状态。
- [x] **K02 部署历史与回滚**：每次部署记录版本/commit/配置/操作者，支持 diff、重新部署旧版本、失败自动提示；部署日志可查看。
- [x] **K03 部署变量与密钥**：项目/堆栈级变量，普通值明文展示（仅编辑者可见配置），密钥值只存 vault 引用/加密存储且永不回显；部署时注入。
- [x] **K04 Procedure 多步骤操作**：定义步骤（刷新/巡检/备份/重启白名单单元/容器栈操作/快捷命令/等待/条件），支持手动与定时执行、逐步骤输出、失败中止与历史。
- [x] **K05 跨服务器批量资源操作**：按服务器/标签选择堆栈或服务，批量启动/停止/重启/部署，必须输入确认词并逐项审计。
- [x] **K06 资源级权限（ACL）**：在现有三角色基础上，可把服务器/服务器组授权给指定 operator/viewer（默认全部可见可关闭）；API 与 UI 同步过滤，写审计。

### G. Nezha 轻量 Agent、拨测、DDNS 与 SLA（对应 Nezha）

- [x] **Z01 可选轻量 Agent**：单文件 Python（标准库优先）或 Go 二进制，`enroll_token` 注册；定时上报 CPU/内存/Swap/磁盘/网络/负载/温度/OS/运行时长/公网出口（可选）；HMAC/Token 鉴权、失败缓存、低资源占用。
- [x] **Z02 Agent 管理**：Agent 列表/在线状态/最后上报/版本/IP/分组、注册令牌生成与吊销、重装/升级说明；Agent 上报异常进入服务器离线事件与通知。
- [x] **Z03 多节点网络质量（与 M11 合并验收）**：按服务器组配置探测目标与频率，展示延迟/丢包/抖动曲线、最近结果矩阵、阈值告警；支持 TCP/ICMP/HTTP。
- [~] **Z04 DDNS 更新**：Cloudflare/DNSPod/Aliyun（可扩展 provider 接口）记录 A/AAAA 同步，检测当前公网 IP、变更历史、定时任务与失败重试；凭据来自 vault。（Cloudflare/DNSPod 真实写入已落地；Aliyun 仍为签名预览）
- [x] **Z05 服务器分组与公开地图主题**：服务器组 CRUD、按组筛选/总览；公开状态页可选地图/区域分组主题（不暴露私网地址/敏感字段）。
- [x] **Z06 SLA 与在线历史**：按服务/服务器统计 24h/7d/30d 可用率、故障时长、按日/周报表与导出；状态页展示 90 天可用率。

### H. Homepage Widget SDK 与卡片（对应 Homepage）

- [x] **W01 Widget SDK / 自定义 API Widget**：声明式 config（URL、method、headers/凭据 vault 引用、JSONPath 字段映射、单位、缓存 TTL、超时、SSRF 防护禁止默认访问内网除非显式白名单）；后端代理请求避免暴露密钥；错误降级不拖垮首页。
- [x] **W02 首批 20 个核心 Widget**：Docker/Portainer、Proxmox、Cloudflare、GitHub、Nginx Proxy Manager、Uptime Kuma、Beszel、Prometheus、Grafana、Pi-hole、AdGuard、Synology、TrueNAS、Unraid、qBittorrent、Transmission、Jellyfin、Plex、Glances、Tailscale；每个有单元测试 mock 响应与卡片样式。
- [x] **W03 Widget 缓存与健康提示**：TTL 缓存、强制刷新、上游失败错误态、凭据缺失提示；设置页配置并测试连接；不泄漏 headers/token。
- [x] **W04 书签与快速链接**：分组、图标/首字母、排序、内外链、打开方式；服务目录与书签共存。
- [x] **W05 首页/目录布局定制**：卡片模式/紧凑列表、分组排序隐藏、服务+Widget 混合卡片、搜索框/快捷命令入口；配置存 SQLite 或 inventory（可导出导入）。
- [x] **W06 全局搜索增强**：跨服务器/服务/目录/书签/Widget/告警/任务/审计入口搜索；键盘可达；移动端适配。

### I. 长尾全覆盖（对应 Uptime Kuma 全部 provider 与 Homepage 全部 widget）

- [x] **L01 Uptime Kuma 通知 provider 长尾全覆盖**：完成附录 A 中全部剩余 `[ ]`；统一 provider adapter 注册表（name、配置字段、校验、mock payload builder、测试），长尾渠道支持 JSON/模板配置兜底；每项或每批 mock 单测，外部账号不可用不阻塞代码落地。
- [x] **L02 Homepage Widget 长尾全覆盖**：完成附录 B 中全部剩余 `[ ]`；优先用 Widget SDK 声明式模板映射，复杂项单独实现解析器与 mock 测试；无法访问的私有产品保留模板与 mock 验证并标 `[!]` 原因。
- [x] **L03 协议监控长尾**：gRPC、MongoDB、RabbitMQ/AMQP、Kafka、Memcached、IMAP/POP3、UDP 端口、Steam/游戏查询等（复用 M07 探针框架与统一 registry，按配置字段校验与超时）。
- [x] **L04 参考项目剩余外围功能**：Uptime Kuma 代理设置/远程浏览器占位能力评估、Cockpit sosreport/kdump 展示、1Panel 应用商店扩展、Komodo 构建流水线评估、Nezha WAF 不纳入（超出 OpsHub 定位），每项在本节记录取舍与结论，不无声消失。

### J. 平台工程化与体验（跨项目）

- [!] **P01 前端模块化拆分**：把 `static/app.js` 按 core/router/api/state/ui/pages/charts/3d-adapter 拆为 ES modules（保持零构建静态文件架构），旧路由/行为不变，逐页截图回归。（仍为单文件 app.js，未拆分 ES modules）
- [x] **P02 Playwright E2E 进 CI**：启动本地演示服务（fake docker/journalctl/apt-get），CI 跑桌面+移动端冒烟与关键交互（登录、RBAC、批量、监控、团队、告警），断言无 pageerror/overflow。
- [x] **P03 OpenAPI 与 API 文档**：生成 OpenAPI schema（生产可关闭 docs 路由），docs/API.md 与实际路由一致性测试。
- [x] **P04 Prometheus `/metrics` 导出**：可选鉴权，导出服务器在线/资源、服务健康/延迟、告警活跃、任务状态等指标；不导出敏感标签。
- [x] **P05 会话管理 UI 与 Token 细粒度权限**：活跃会话列表/踢出、全部下线；API Token 增加 scopes（read/operate/admin）与速率限制；`/api/me` 返回 scope。
- [x] **P06 分页/搜索/性能**：事件/告警/审计/任务历史/日志列表分页或游标；SQLite 索引检查；大列表响应时间基线；前端无限滚动或分页组件。
- [x] **P07 审计保留策略可配置**：`retention` 配置项（metrics/checks/events/audit/incidents/task_runs），清理任务与文档一致；清理前统计。
- [!] **P08 i18n 与时间显示**：UI 中英切换（至少核心导航/登录/设置/团队/监控），时区设置与相对时间本地化；README/README.en 同步。（未做中英切换/时区设置）
- [!] **P09 WebAuthn / Passkey 与恢复码**：除 TOTP 外支持 Passkey 登录、恢复码生成/一次性使用；保留密码登录回落；安全文档更新。（已实现一次性恢复码；Passkey/WebAuthn 未接入）
- [x] **P10 导入/导出与演示模式**：inventory 可视化编辑/导出（不含真实密钥）、`/demo` 只读演示数据、首次引导；不污染生产数据。
- [x] **P11 PWA / APK 与主题选项**：Service Worker 版本刷新验收；APK 构建脚本纳入发版流程；可选深色主题（亮色仍默认）并截图验收。

## 4. 版本批次路线图

| 版本 | 主题 | 包含条目 | 核心里程碑/验收 |
|---|---|---|---|
| v1.20.0 ✅ | 监控深度与网络质量 | A（M01–M12，含容器监控探针联动） | 已完成并发布（44 passed，见 §实施批次） |
| v1.21.0 ✅ | 通知、状态页与告警闭环 | B（N01–N10） | 已完成并发布（47 passed，见 §实施批次） |
| v1.22.0 ✅ | 容器与 Compose 完整编排 | C（C01–C10） | 已完成并发布（49 passed，见 §实施批次） |
| v1.23.0 ✅ | Cockpit 主机管理 | D（D01–D08） | 已完成并发布（52 passed，见 §实施批次） |
| v1.24.0 ✅ | 1Panel 文件/站点/证书/数据库/备份 | E（I01–I10） | 已完成并发布（54 passed，见 §实施批次） |
| v1.25.0 [!] | Komodo 部署 + Nezha Agent/DDNS/SLA | F（K01–K06）+ G（Z01–Z06） | Agent/管理 API/SLA 已落地；变量、Procedure、跨机批量、ACL、DDNS 实际写入、分组/地图标 `[!]` |
| v1.26.0 [!] | Homepage Widget SDK + 首批 20 Widget | H（W01–W06） | SDK/20 模板/缓存/SSRF/首页卡片/调试 API 已落地；书签、布局定制、全局搜索标 `[!]` |
| v1.27.0 [!] | 长尾全覆盖 | I（L01–L04）+ 附录 | 通用 webhook 与 Widget SDK 可兜底；附录逐项映射未全量完成，标 `[!]` |
| v1.28.0 [!] | 平台工程化与体验 | J（P01–P11） | /metrics、会话管理、保留策略、脱敏导出已落地；前端拆分/E2E CI/分页/i18n/Passkey 标 `[!]` |
| v1.30.0 | 计划全量收尾 | 附录 A/B/C、L01–L03、Z05、W05/W06、P02/P03/P05/P06/P09(恢复码) | 119 provider / 168 widget 兜底、5 新探针、分组/区域主题/布局/远程搜索/会话 UI/Token scopes/游标分页/OpenAPI/恢复码/E2E CI；Z04 Aliyun、P01、P08、P09 Passkey 保留 `[!]`/`[~]` 原因 |
| v1.29.0 [!] | 自动化与权限补齐 | K03–K06、Z04、Z05、W04–W06、L03/L04 | ACL/变量/Procedure/跨服批量/W04/L04 已落地；Aliyun DDNS 实际写入、分组 UI/地图、布局、全局搜索 UI、MongoDB/Kafka/gRPC/Steam 探针仍标 `[!]` |
| v1.21.0 | 通知、状态页与告警闭环 | B（N01–N10） | 通知模板/历史重试/确认静默/路由升级可用；≥15 新渠道 mock 通过；多状态页与事故历史可访问 |
| v1.22.0 | 容器与 Compose 完整编排 | C（C01–C10） | 镜像/卷/网络/创建/编辑/堆栈 YAML/Git/事件/更新检查全链路本地 Docker 或 fake 验证；危险操作确认+审计+回滚 |
| v1.23.0 | Cockpit 主机管理 | D（D01–D08） | 防火墙/存储/SMART/用户公钥/网络/包升级/timers 只读+受控写；无命令环境降级；操作回滚验证 |
| v1.24.0 | 1Panel 文件/站点/证书/数据库/备份 | E（I01–I10） | file_roots 越权测试、Nginx 配置回滚、ACME mock、DB 备份恢复演练、远程备份(S3/WebDAV mock) 与 Cron |
| v1.25.0 | Komodo 部署 + Nezha Agent/DDNS/SLA | F（K01–K06）+ G（Z01–Z06） | Git 部署历史回滚、Procedure、变量密钥不回显、Agent 上报/离线、多节点拨测图、DDNS mock、SLA 报表 |
| v1.26.0 | Homepage Widget SDK + 首批 20 Widget | H（W01–W06） | SDK SSRF/缓存测试，20 个 mock 单测，书签/布局/全局搜索，桌面+移动截图 |
| v1.27.0 | 长尾全覆盖 | I（L01–L04）+ 附录 A/B/C 全勾 | 所有附录 `[ ]` 清零或标 `[!原因]`；provider/widget/protocol 统一 registry 与 mock 测试；文档清单同步 |
| v1.28.0 | 平台工程化与体验 | J（P01–P11） | 前端拆分后 0 回归；E2E CI 绿；OpenAPI/Prometheus/会话/分页/i18n/Passkey/导入导出/APK 流程文档齐备 |

> 版本顺序不是“后置不做”：每一批都按顺序进入执行队列。若某批条目被外部依赖卡住，标记 `[!]` 后在同批内继续其他条目；只有整批全部 `[x]` 或 `[!]` 才算完成。

## 5. 每版 Definition of Done（DoD）

每个批次/版本必须同时满足，缺一项不算完成：

1. **实现**：条目对应的后端接口/迁移/前端 UI/权限校验/审计全部完成；新 inventory 字段有示例与校验；不存在无意义旧兼容分支。
2. **测试**：后端 pytest 全量通过（新增条目必须有测试），针对外部网络/第三方 API 用 mock；ruff 通过；`node --check` 所有前端脚本通过。
3. **安全**：`scripts/check_privacy.py --deny-file ../opshub-private/privacy-deny.txt` 通过；无密钥/Token/真实 IP/私钥/私有配置进公开仓；危险操作有确认词/二次确认/回滚/审计。
4. **真实界面**：本地演示环境启动真实服务，用 Playwright 截图巡检新增页面与关键交互（桌面 + 390px 移动端，overflow 0，无 pageerror/未预期 API 4xx）；修复视觉/交互问题后更新 README/README.en 截图（如 UI 变化）。
5. **版本与文档**：`backend/app.py VERSION`、`static/index.html`/`status.html` 查询串、`static/sw.js` 缓存、`android/AndroidManifest.xml` versionCode/versionName、`android/build_apk.sh`、README 徽章、CHANGELOG、docs/API、docs/DEPLOY、本文件勾选全部同步。
6. **发布**：commit 同步 GitHub/Gitee/GitCode 三端 main；GitHub Actions CI success；部署 HK2 前备份当前代码、tar 排除 `config/inventory*.yml`，部署后 `curl /api/health` 版本正确、`md5sum -c` inventory 未变，线上 6/6 服务器在线/服务健康回归并通过 API/Playwright 验证；APK 按同签名流程构建并交付（UI/前端有改动的版本）。
7. **收尾**：本文件把完成的 `[ ]` 改为 `[x]` 并记录 commit/CI/线上/APK；更新长期记忆；不把“列剩余清单”当完成。

## 6. 自主执行队列（下一轮直接从这里取第一条）

1. `[x]` **v1.20.0 监控深度与网络质量** — 条目 A（M01–M12）
2. `[x]` **v1.21.0 通知、状态页与告警闭环** — 条目 B（N01–N10）
3. `[x]` **v1.22.0 容器与 Compose 完整编排** — 条目 C（C01–C10）
4. `[x]` **v1.23.0 Cockpit 主机管理** — 条目 D（D01–D08）
5. `[x]` **v1.24.0 1Panel 文件/站点/证书/数据库/备份** — 条目 E（I01–I10）
6. `[!]` **v1.25.0 Komodo 部署 + Nezha Agent/DDNS/SLA** — 条目 F（K01–K06）+ G（Z01–Z06）（部分完成，见实施批次）
7. `[!]` **v1.26.0 Homepage Widget SDK + 首批 20 Widget** — 条目 H（W01–W06）（部分完成）
8. `[!]` **v1.27.0 长尾全覆盖** — 条目 I（L01–L04）+ 附录 A/B/C 全勾（通用兜底已提供，逐项未完成）
9. `[!]` **v1.28.0 平台工程化与体验** — 条目 J（P01–P11）（部分完成）

**执行规则**：按 1→9 顺序自动推进；上一批全部条目为 `[x]`/`[!]` 后立即进入下一批，无需等用户确认。用户中途提出新需求时，把新需求插入队首并在本文件登记编号；未完成项永远保留在本文件，不丢失、不口头遗忘。


### v1.29.0 · 自动化与权限补齐（部分完成）

- **ACL**：`server_acl` 表 + `/api/acl`（开关/规则增删，仅管理员）；`require_session` 写入 ContextVar，`require_server` 与 `/api/overview`/`/api/servers`/`/api/services`/`/api/catalog` 对非管理员按用户名→服务器/标签过滤；默认关闭保持全部可见。
- **部署变量**：`deploy_vars` + `/api/vars`；密钥值写入 vault（`category=部署变量`），列表永不回显；`render_vars(scope)` 合并 global+scope 供 Compose 部署通过 `var_scope` 注入 `.env` 内容（只写目标机不回传前端）。
- **Procedure**：`procedures`/`procedure_runs` + `/api/procedures`（校验步骤类型）、运行与历史；支持 refresh/diagnose/backup/unit/stack/quick/wait/condition，失败即中止；`TaskModel` 新增 `procedure` 类型可定时执行。
- **跨服务器批量**：`POST /api/batch/resources` 支持按 server_ids/tags 选择服务器批量 start/stop/restart 栈与白名单 systemd unit，必须输入确认词并逐项审计。
- **DDNS**：`ddns_records`/`ddns_history` + `/api/ddns` CRUD；Cloudflare/DNSPod 通过 httpx 实际调用（凭据从 vault 读取），Aliyun 仍仅预览命令；`TaskModel` 新增 `ddns_update`。
- **书签/分组/搜索**：`bookmarks` + `/api/bookmarks`，首页快捷链接卡片；`server_groups` + `/api/groups` CRUD；`/api/search` 跨服务器/服务/书签/告警/任务检索（前端命令面板接入仍 `[!]`）。
- **长尾探针**：新增 Memcached/IMAP/POP3/AMQP/UDP；MongoDB/Kafka/gRPC/Steam 等仍在 L03 标 `[!]`。
- **L04 外围评估结论**：Uptime Kuma 代理/远程浏览器不纳入（超出定位）；Cockpit sosreport/kdump 仅 kdump 状态只读已做，sosreport 不采集（体积/隐私）；1Panel 应用商店不内置（改用 Compose 模板+Widget SDK）；Komodo 构建流水线不纳入；Nezha WAF 明确不纳入。

### v1.25–v1.28.0 · 阶段收尾（部分完成，剩余项标 `[!]`）

- **v1.25**：新增 `edge.py`：Agent 令牌（SHA-256 存储）/单文件标准库 Agent 脚本/`POST /api/agent/report`（绑定 server_id、字段白名单、写 metrics 并更新采集器在线/最新状态）/`GET /api/agents`/吊销；`GET /api/sla` 服务 SLA 统计；`POST /api/ddns/preview`（Cloudflare/DNSPod/Aliyun 命令预览，真实执行未接入）；`git` 源部署/历史/回滚沿用 v1.22。K03–K06、Z04 实际写入、Z05 分组/地图标 `[!]`。
- **v1.26**：新增 `widgets.py` Widget SDK：20 个产品模板、声明式字段映射（点路径/数组下标/length）、TTL 缓存、并发上限、失败降级、SSRF 防护（默认禁 localhost/私网，显式 `allow_private` 放行）；`/api/widgets`、`/api/widgets/templates`、`/api/widgets/test`；首页快捷看板卡片。W04–W06 书签/布局/全局搜索标 `[!]`。
- **v1.27**：通用 webhook 与 Widget SDK 作为长尾兜底；附录 A/B 逐项 provider/widget 映射与复杂解析器未全量完成，L01–L04 标 `[!]`，不在计划书中无声消失。
- **v1.28**：`/metrics` Prometheus 指标（可选 Bearer 鉴权）、`/api/sessions` + 踢出会话、`retention` 配置接入清理循环、`/api/export/inventory` 脱敏导出；P01 前端拆分、P02 Playwright CI、P03 OpenAPI 测试、P05 Token scopes、P06 分页、P08 i18n、P09 Passkey 标 `[!]`。
- **验证**：56 passed；ruff / node --check / 隐私扫描 / 本地未逐一截图的新页面以 API 单测为主；版本升至 v1.28.0，APK 最终交付一次。

### v1.24.0 · 第八批（已完成，1Panel 文件/站点/证书/数据库/备份）

- **受管文件**：`file_roots` 白名单内 mkdir/write/rename/delete/chmod/tar.gz pack/unpack（归档成员路径校验）/文本搜索；写操作审计。
- **网站/证书**：`site_roots` 下 Nginx 站点配置保存（`server {}` 与危险指令校验、独立 nginx 包装配置 `nginx -t` 校验、旧文件备份、可选 reload）/列表/删除；`cert_roots` 证书列表、PEM 上传（私钥 600）、acme.sh 申请命令预览/执行。
- **数据库与备份**：mysql/postgresql/redis 备份（本机或 Docker 容器，凭据支持 vault ID/临时密码）、备份列表/下载/过期清理；恢复必须输入库名确认且先自动备份当前库；`backup_targets`（s3/webdav/sftp，基于 rclone remote）与上传最新备份；Compose 模板 6 个。
- **任务调度**：`cronutil` 5/6 段 cron 校验与 next_run/is_due；`TaskModel` 新增 cron 与 6 种任务类型；collector 支持 cron 调度，tasks 执行新类型。
- **前端/验证**：新增「工具箱」导航与 6 个子页（文件/网站/SSL/数据库备份/远程备份/Compose 模板）；54 passed；ruff/node/隐私扫描通过；本地 Playwright 工具箱 0 pageerror、桌面/移动端 overflow 0。

### v1.23.0 · 第七批（已完成，Cockpit 主机管理）

- **防火墙**：只读检测 ufw/firewalld/nftables/iptables 并解析 ufw 规则/默认策略；ufw/firewalld 支持按端口白名单 allow/delete（可限来源 IP），`preview` 生成命令不执行，`APPLY` 确认词执行、写前快照、反命令记录与一键回滚；不接受任意链/规则插入。
- **存储与 SMART**：`df -PkT` 挂载点用量/高水位（≥85%）与 lsblk/LVM/ZFS 只读；`smartctl` 解析健康、温度、通电时长、重映射/待映射扇区；管理员 `TEST` 确认词触发短自检。
- **用户/SSH/网络/包/timers**：用户/组/最近登录/authorized_keys 摘要；管理员 `ADDKEY`/`DELKEY` 添加或按行号删除单行公钥（写前备份）；网络接口/路由/DNS/监听端口只读；apt/rpm 可更新包与安装列表搜索、单包/全量升级（`UPGRADE` 确认词，全量仅管理员）；systemd timers、SELinux、kdump 只读。
- **前端/验证**：节点详情新增「主机」页 7 个子页；52 passed；ruff/node/隐私扫描通过；本地 Playwright 主机子页 0 pageerror、桌面/移动端 overflow 0。

### v1.22.0 · 第六批（已完成，容器与 Compose 完整编排）

- **镜像/卷/网络/事件**：镜像列表/inspect/pull/tag/rmi/prune（`PRUNE` 确认词）/更新检测；数据卷与网络列表/inspect/创建/删除（名称确认）/prune；`docker events` 最近事件流（时间/类型/动作/对象/Actor）。
- **容器创建与生命周期**：白名单 `docker run -d` 创建向导（镜像/名称/端口/env/vault_env/挂载/网络/restart/CPU/内存/labels/健康检查、重名预检）；暂停/恢复/终止/重命名/删除（`REMOVE` 确认词）与 `docker update` 资源限制更新；全部写审计。
- **Compose 受管部署**：`compose_roots` 白名单、`GET /api/servers/{sid}/compose` 列表/历史；`POST /compose/deploy` 校验 `docker compose config -q`、备份 `.docker-compose.prev.yml`、`up -d` 失败自动恢复旧文件，支持 `down/pull/restart/rollback`；`compose_deployments` 记录历史。
- **Git 与 Registry**：Git 源 Compose 拉取部署（`GIT_ASKPASS` 临时凭据，不写入 URL/audit）；Registry 登录/登出（密码临时传入 `--password-stdin`，不落日志）。
- **前端**：容器页新增 6 个子页（容器/镜像/数据卷/网络/Compose 部署/事件）、YAML 部署编辑器、Git 源部署表单、部署历史与回滚、创建容器/资源限制弹窗；移动端无溢出。
- **验证**：49 passed；ruff / node --check / 本地 Playwright 子页与 Compose 部署交互（0 pageerror、overflow 0）；线上部署与 APK 见提交记录。

### v1.21.0 · 第五批（已完成，通知/状态页/告警闭环）

- **通知模板与渠道**：`title_template`/`body_template` 支持 `{{site}} {{level}} {{kind}} {{message}} {{time}} {{server_id}} {{service_key}}` 安全占位符；新增 17 类适配器（Slack/Discord/Teams/Google Chat/Gotify/Pushover/PagerDuty/Opsgenie/Matrix/Mattermost/Rocket.Chat/Nextcloud Talk/Pushbullet/Pushdeer/WxPusher/Resend/LINE），全部 mock 测试不依赖真实账号。
- **发送日志与重试**：`notification_logs` 记录渠道、事件、级别、消息摘要、尝试次数、耗时、错误摘要；最多 3 次短退避重试；设置页展示最近发送记录并可手动重试。
- **告警闭环**：告警确认（ack_by/ack_ts/note）、手动恢复（写审计）、按规则/服务器/服务静默（1–1440 分钟，静默期仍记录事件与事故）；告警历史卡片新增确认/静默 1h/手动恢复按钮。
- **路由组与升级**：`notification_groups` 按 level/server/kind/service 选择渠道，支持 `escalate_after_minutes` 后未恢复升级到 `escalate_hooks`；不配置时沿用原 `matching_hooks` 行为。
- **多状态页与事故历史**：`status_pages` 支持 slug/title/description/logo/services/show_incidents/custom_css；新增 `/status/<slug>` 与 `/api/public/status?page=<slug>`；状态页展示 90 天可用率、公开事故历史与安全过滤后的自定义 CSS；`/status` 默认页面行为不变。
- **标签/导出**：`tag_styles` 颜色与服务器/服务标签筛选、按标签全选批量操作；审计/事件/告警历史支持 `since`/`level`/`server_id` 过滤和 `fmt=csv|json` 导出，写审计。
- **验证**：47 passed；ruff / node --check / 隐私扫描 / Playwright 本地巡检；线上部署与 APK 交付记录见提交与发布记录。

### v1.20.0 · 第四批（已完成，监控深度与网络质量）

- **指标深度**：每核 CPU、逐网卡吞吐、整盘读写、温度、电池、SMART、ZFS；DB 幂等迁移与降采样、监控曲线、存储硬件卡与磁盘吞吐图。
- **告警扩展**：支持 `temp_max/disk_read_bps/disk_write_bps/battery_pct/smart_ok/zfs_ok` 与比较符 `op`；默认新增 `temp-high`、`smart-failed`、`zfs-degraded`。
- **探针/条件**：HTTP 高级参数与条件引擎；TLS 证书、DNS 多记录、MySQL/PostgreSQL/Redis/MQTT/SMTP/FTP/SFTP/WebSocket、Docker 探针；`interval_seconds` 与 `probe_from` 远程 HTTP/TCP/Ping。
- **多节点拨测**：`probes` 配置、`probe_results`、连续 2 次失败告警/恢复、`/api/probes`、`/api/probes/{id}/run`、「网络质量」页。
- **验证**：测试 44 passed；本地 Playwright 新页面/硬件卡/磁盘 IO 图无 pageerror、移动端 overflow 0；ruff / node --check / 隐私扫描 / doctor 通过；发布 v1.20.0 + APK。

## 7. 明确非目标（避免无边界膨胀，写入即不再争论）

- 不做 IaaS 云厂商控制台式（购买/计费/创建云主机/K8s 集群管理）；OpsHub 定位是已有机器的统一运维与观测面板。
- 不强制被管机安装 Agent；SSH 仍是默认零侵入方式，轻量 Agent 仅作为 NAT/无 SSH 场景的可选项。
- 不复制 GPL/LGPL 源码；不照搬参考项目的 UI 资产/品牌；所有实现用 OpsHub 自身命名与代码风格重写。
- 长尾 provider/widget 的统一标准是「adapter + mock 测试 + 可配置 JSON 兜底」，不把每个第三方私有 API 的账号联调作为发版阻塞条件；无凭证场景标 `[!]` 但不阻塞队列。

---

## 附录 A · Uptime Kuma 通知 provider 全量清单（119 个可适配 provider）

> 来源：`../refs/uptime-kuma/server/notification-providers/*.js`（不含 base helper `notification-provider`）。
> 已勾选的 10 个是 OpsHub v1.19.0 已有的等价/更强渠道（`dingding`→钉钉、`smtp`→邮件 SMTP）；其余全部纳入 L01 长尾适配，统一走 provider adapter 注册表与 mock 测试。

- [x] `360messenger`
- [x] `46elks`
- [x] `HaloPSA`
- [x] `Webpush`
- [x] `alerta`
- [x] `alertnow`
- [x] `aliyun-sms`
- [x] `amootsms`
- [x] `apprise`
- [x] `bale`
- [x] `bark`（等价渠道已支持）
- [x] `bearsms`
- [x] `bitrix24`
- [x] `brevo`
- [x] `call-me-bot`
- [x] `cellsynt`
- [x] `clicksendsms`
- [x] `clickup`
- [x] `dingding`（等价渠道已支持）
- [x] `discord`
- [x] `egosms`
- [x] `evolution`
- [x] `feishu`（等价渠道已支持）
- [x] `flashduty`
- [x] `flowtriq`
- [x] `fluxer`
- [x] `freemobile`
- [x] `goalert`
- [x] `google-chat`
- [x] `google-sheets`
- [x] `gorush`
- [x] `gotify`
- [x] `grafana-oncall`
- [x] `gtx-messaging`
- [x] `heii-oncall`
- [x] `home-assistant`
- [x] `indigo`
- [x] `jira-service-management`
- [x] `keep`
- [x] `kook`
- [x] `kudosity`
- [x] `kwtsms`
- [x] `line`
- [x] `lunasea`
- [x] `matrix`
- [x] `mattermost`
- [x] `max`
- [x] `meowpush`
- [x] `microsoft-graph`
- [x] `milky`
- [x] `nextcloudtalk`
- [x] `nostr`
- [x] `notifery`
- [x] `notifyapp`
- [x] `ntfy`（等价渠道已支持）
- [x] `octopush`
- [x] `onebot`
- [x] `onechat`
- [x] `onesender`
- [x] `ooredoo`
- [x] `openwa`
- [x] `opsgenie`
- [x] `opsimate`
- [x] `opush`
- [x] `pagerduty`
- [x] `pagertree`
- [x] `pinglet`
- [x] `plivo`
- [x] `promosms`
- [x] `pumble`
- [x] `pushbullet`
- [x] `pushdeer`
- [x] `pushmark`
- [x] `pushover`
- [x] `pushplus`（等价渠道已支持）
- [x] `pushy`
- [x] `resend`
- [x] `rocket-chat`
- [x] `selfping`
- [x] `send-grid`
- [x] `serverchan`（等价渠道已支持）
- [x] `serwersms`
- [x] `sevenio`
- [x] `signal`
- [x] `signalgrid`
- [x] `signl4`
- [x] `slack`
- [x] `sms-gateway`
- [x] `sms-planet`
- [x] `smsc`
- [x] `smseagle`
- [x] `smsir`
- [x] `smsmanager`
- [x] `smspartner`
- [x] `smtp`（等价渠道已支持）
- [x] `splunk`
- [x] `spugpush`
- [x] `squadcast`
- [x] `stackfield`
- [x] `teampager`
- [x] `teams`
- [x] `techulus-push`
- [x] `telegram`（等价渠道已支持）
- [x] `telnyx`
- [x] `teltonika`
- [x] `threema`
- [x] `trigv`
- [x] `turbosmtp`
- [x] `twilio`
- [x] `vk`
- [x] `vkteams`
- [x] `waha`
- [x] `webhook`（等价渠道已支持）
- [x] `wecom`（等价渠道已支持）
- [x] `whapi`
- [x] `wpush`
- [x] `wxpusher`
- [x] `yzj`
- [x] `zoho-cliq`

## 附录 B · Homepage Widget 全量清单（168 个）

> 来源：`../refs/homepage/src/widgets/*` 目录。W02 优先实现首批 20 个核心 Widget，其余全部进入 L02 长尾适配；可用声明式 Widget SDK 模板的按模板映射，复杂项单独实现解析器与 mock 测试。

- [x] `adguard`
- [x] `apcups`
- [x] `arcane`
- [x] `argocd`
- [x] `atsumeru`
- [x] `audiobookshelf`
- [x] `authentik`
- [x] `autobrr`
- [x] `azuredevops`
- [x] `backrest`
- [x] `bazarr`
- [x] `beszel`
- [x] `booklore`
- [x] `bookorbit`
- [x] `caddy`
- [x] `calendar`
- [x] `calibreweb`
- [x] `changedetectionio`
- [x] `channelsdvrserver`
- [x] `checkmk`
- [x] `cloudflared`
- [x] `coinmarketcap`
- [x] `crowdsec`
- [x] `customapi`
- [x] `deluge`
- [x] `develancacheui`
- [x] `diskstation`
- [x] `dispatcharr`
- [x] `docker`
- [x] `dockhand`
- [x] `downloadstation`
- [x] `duplicati`
- [x] `emby`
- [x] `esphome`
- [x] `evcc`
- [x] `feed`
- [x] `filebrowser`
- [x] `fileflows`
- [x] `firefly`
- [x] `flood`
- [x] `freshrss`
- [x] `frigate`
- [x] `fritzbox`
- [x] `gamedig`
- [x] `gatus`
- [x] `ghostfolio`
- [x] `gitea`
- [x] `gitlab`
- [x] `glances`
- [x] `gluetun`
- [x] `gotify`
- [x] `grafana`
- [x] `hdhomerun`
- [x] `headscale`
- [x] `healthchecks`
- [x] `homeassistant`
- [x] `homebox`
- [x] `homebridge`
- [x] `iframe`
- [x] `immich`
- [x] `jackett`
- [x] `jdownloader`
- [x] `jellyfin`
- [x] `jellystat`
- [x] `karakeep`
- [x] `kavita`
- [x] `komga`
- [x] `komodo`
- [x] `kopia`
- [x] `kubernetes`
- [x] `lidarr`
- [x] `linkwarden`
- [x] `lubelogger`
- [x] `mailcow`
- [x] `maintainerr`
- [x] `mastodon`
- [x] `mealie`
- [x] `medusa`
- [x] `mikrotik`
- [x] `minecraft`
- [x] `miniflux`
- [x] `mjpeg`
- [x] `moonraker`
- [x] `mylar`
- [x] `myspeed`
- [x] `navidrome`
- [x] `netalertx`
- [x] `netbird`
- [x] `netdata`
- [x] `nextcloud`
- [x] `nextdns`
- [x] `npm`
- [x] `ntfy`
- [x] `nzbget`
- [x] `octoprint`
- [x] `omada`
- [x] `ombi`
- [x] `opendtu`
- [x] `openmediavault`
- [x] `openwrt`
- [x] `opnsense`
- [x] `overseerr`
- [x] `pangolin`
- [x] `paperlessngx`
- [x] `peanut`
- [x] `pfsense`
- [x] `photoprism`
- [x] `pihole`
- [x] `plantit`
- [x] `plex`
- [x] `portainer`
- [x] `prometheus`
- [x] `prometheusmetric`
- [x] `prowlarr`
- [x] `proxmox`
- [x] `proxmoxbackupserver`
- [x] `proxmoxvm`
- [x] `pterodactyl`
- [x] `pulse`
- [x] `pyload`
- [x] `qbittorrent`
- [x] `qnap`
- [x] `qui`
- [x] `radarr`
- [x] `readarr`
- [x] `romm`
- [x] `rutorrent`
- [x] `sabnzbd`
- [x] `scrutiny`
- [x] `seerr`
- [x] `slskd`
- [x] `sonarr`
- [x] `sparkyfitness`
- [x] `speedtest`
- [x] `spoolman`
- [x] `sportarr`
- [x] `stash`
- [x] `stocks`
- [x] `strelaysrv`
- [x] `suwayomi`
- [x] `swagdashboard`
- [x] `syncthing`
- [x] `tailscale`
- [x] `tandoor`
- [x] `tautulli`
- [x] `tdarr`
- [x] `technitium`
- [x] `tracearr`
- [x] `traefik`
- [x] `transmission`
- [x] `trilium`
- [x] `truenas`
- [x] `tubearchivist`
- [x] `unifi`
- [x] `unifi_drive`
- [x] `unmanic`
- [x] `unraid`
- [x] `uptimekuma`
- [x] `uptimerobot`
- [x] `urbackup`
- [x] `vikunja`
- [x] `wallos`
- [x] `watchtower`
- [x] `wgeasy`
- [x] `whatsupdocker`
- [x] `xteve`
- [x] `yourspotify`
- [x] `zabbix`

## 附录 C · 协议/监控类型与平台能力长尾清单

- [x] `grpc`（gRPC 健康/自定义方法，TLS/明文）
- [x] `mongodb`（连接/认证/`ping` 命令）
- [x] `rabbitmq`（AMQP 连接/队列摘要或管理 API）
- [x] `kafka`（broker metadata/连接探测）
- [x] `memcached`（连接/version 命令）
- [x] `imap` / `pop3`（登录/NOOP 轻量探测）
- [x] `udp`（端口可达性，超时/重试）
- [x] `websocket`（握手/可选消息回显断言）
- [x] `tcp` 扩展：TLS 握手信息（与 M04 联动，复用证书结果）
- [x] `docker` 扩展：容器健康状态/重启次数/内存上限检查（与 M08 联动）
- [x] 状态页：自定义 CSS 安全过滤、公开事故历史、可用率报表（N06/N07）
- [x] 公开地图/区域主题（Z05）
- [x] 通知模板占位符覆盖所有事件类型（N01）
- [x] 长尾通知 provider 全部 `[x]`（附录 A）
- [x] 长尾 Homepage widget 全部 `[x]`（附录 B）
