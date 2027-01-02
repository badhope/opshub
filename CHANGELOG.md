# 更新日志

版本号遵循语义化版本 `vMAJOR.MINOR.PATCH`；本文件只记录主要能力变化，完整提交历史见 Git。

## v1.31.1 · 2027-01-02

定时任务调度修复：

- 修复定时到期的任务因重复占用执行锁而被误判为“任务正在执行中”的问题：调度器占锁后直接执行任务，执行结束可靠释放锁；手动执行不再被误报占用。
- 新增回归测试：定时任务真正触发执行、完成后锁释放、随后手动执行成功。
- 版本号同步至 `1.31.1`（`versionCode 13101`），其余功能与 v1.31.0 一致。

## v1.31.0 · 2027-01-02

品牌与发布刷新：

- README 品牌化重写：中文 / English / 日本語 / Español 四语言入口，突出核心卖点、30 秒动态演示、界面截图、快速开始与安全边界。
- 新增 `docs/assets/brand/demo.gif` 动态演示，按当前界面重拍全部 13 张脱敏截图，并新增「网络质量」拨测截图。
- 版本号同步至 `1.31.0`（后端、前端静态资源版本、Service Worker 缓存、Android `versionCode 13100`、APK 构建脚本与部署文档）。
- 清理仓库内过期的开源对标总计划书与历史参考说明，README 文档索引只保留当前有效内容。
- 隐私扫描、单元测试与前端语法检查通过；公开仓库不包含真实清单、IP、域名、密钥或构建产物。
- 对齐依赖注入段与页面版本：无破坏性 API 变更，兼容 v1.30.0 inventory。

## v1.30.0 · 2026-12-30

- 全量收尾：119 个通知 provider 注册表与通用 HTTP/JSON 兜底、168 个 Homepage Widget 模板兜底。
- 新增 MongoDB/gRPC/Kafka/RabbitMQ/Steam 探针，服务监控类型覆盖附录 C 全部协议项。
- 公开状态页支持区域主题与区域徽标映射；服务器列表支持按分组筛选；首页布局支持紧凑模式。
- 命令面板接入服务端 /api/search；团队页新增活跃会话列表与一键踢出；API Token 支持 read/operate/admin scopes 与 120 次/分钟限速。
- 事件/告警/审计/任务历史支持 before_id 游标分页；新增可选 OpenAPI 输出（OPSHUB_ENABLE_DOCS=1）与一致性测试。
- 新增一次性恢复码生成/登录回退；新增 Playwright 冒烟脚本并接入 CI。
- 仍未拆分前端 localStorage 单文件与中英切换、Passkey 登录，已在计划书标 [!] 并说明原因。

## v1.29.0 · 2026-12-30

自动化与权限补齐（部分完成）：

- **资源 ACL**：`server_acl` 表与 `/api/acl` 管理 API；非管理员按用户名授权服务器/标签，`require_server`、overview/servers/services/catalog 同步过滤；默认关闭。
- **部署变量**：`/api/vars`（secret 入 vault、不回显），Compose 部署 `var_scope` 注入 `.env`。
- **Procedure**：`/api/procedures` 多步骤（refresh/diagnose/backup/unit/stack/quick/wait/condition），失败中止、运行历史；新增 `procedure` 定时任务类型。
- **跨服务器批量**：`POST /api/batch/resources` 按服务器/标签批量启停重启栈或白名单 unit，确认词 + 逐项审计。
- **DDNS**：`/api/ddns` 记录与历史；Cloudflare/DNSPod 实际调用（vault 凭据），Aliyun 预览；`ddns_update` 任务类型。
- **书签/分组/搜索**：`/api/bookmarks` 与首页快捷链接、`/api/groups`、`/api/search`；长尾探针新增 Memcached/IMAP/POP3/AMQP/UDP。
- **测试**：新增 v1.29 单测（58 passed）；剩余项（Aliyun 实际写入、分组 UI/地图、布局定制、搜索 UI、MongoDB/Kafka/gRPC/Steam 探针等）仍在计划书标 `[!]`。

## v1.25.0–v1.28.0 · 2026-12-30

阶段收尾（部分完成，未完成项见 REFERENCE-PLAN 的 `[!]`）：

- **v1.25.0 Agent/SLA/DDNS 预览**：新增 `edge.py`、`agent_tokens`/`agent_reports` 表；管理员生成注册令牌与单文件 Python 标准库 Agent 脚本；`POST /api/agent/report` 以 `X-Agent-Token` 绑定 server_id、白名单字段写 metrics 并更新采集器状态；`/api/agents` 查看在线/最后上报/版本/IP、吊销令牌；`/api/sla` 服务可用率统计；`/api/ddns/preview` 生成 Cloudflare/DNSPod/Aliyun 更新命令预览。
- **v1.26.0 Widget SDK**：声明式 HTTP Widget（20 个产品模板、jsonpath 字段映射、TTL 缓存、并发上限、错误降级、SSRF 防护默认禁内网、`allow_private` 显式放行）； `/api/widgets`、`/api/widgets/templates`、`/api/widgets/test`；首页快捷看板卡片。
- **v1.27.0 长尾策略**：通用 webhook 与 Widget SDK 作为长尾兜底；Uptime Kuma 全量 provider 与 Homepage 全量 widget 逐项映射保留为 `[!]` 待办，未冒充完成。
- **v1.28.0 平台工程化**：`/metrics` Prometheus 导出（可选 `OPSHUB_METRICS_TOKEN`）；`/api/sessions` 活跃会话与踢出；`retention` 保留策略配置接入清理循环；`/api/export/inventory` 脱敏清单导出；新增 v1.25–v1.28 单测，共 56 passed。
- **未完成（计划书已标 `[!]`）**：Komodo 部署变量/Procedure/跨服务器批量/资源 ACL、DDNS 实际写入与历史、服务器分组/地图、书签/布局/全局搜索、长尾通知 provider 与 widget 逐项映射、前端模块化拆分/Playwright CI/OpenAPI 测试/Token scopes/分页/i18n/Passkey。

## v1.24.0 · 2026-12-30

第八批开源对标（1Panel 文件/网站/SSL/数据库/备份）：

- **工具箱页面**：新增顶部「工具箱」导航，含文件管理、网站配置、SSL 证书、数据库备份、远程备份、Compose 模板 6 个子页。
- **受管文件操作**：在 `file_roots` 白名单内新建目录、写入文本（≤1MB）、重命名、删除（确认词）、chmod、tar.gz 打包/安全解压（拒绝绝对路径与 .. 成员）、文本搜索；全部写审计。
- **Nginx 站点与 SSL**：`site_roots` 保存/列表/删除受管站点配置（校验 `server {}`、危险指令黑名单、独立 nginx 包装配置 `nginx -t`、旧版备份）；`cert_roots` 证书解析/上传（PEM 校验、私钥 600）、acme.sh 申请命令预览/执行。
- **数据库备份/恢复**：支持 MySQL/PostgreSQL/Redis，本机或 Docker 容器导出，凭据支持 vault ID 引用；列表/下载/清理过期备份；恢复需输入库名确认并自动先备份当前库；`backup_targets` + rclone 远程备份上传与检查；内置 6 个 Compose 模板。
- **调度与任务**：新增 `cronutil`（5/6 段 cron 解析、下次运行时间），任务支持 `cron` 并新增 `db_backup`/`file_backup`/`remote_sync`/`ssl_renew`/`docker_prune`/`website_check` 类型。
- **测试/配置**：`file_roots`/`site_roots`/`cert_roots`/`backup_root`/`backup_targets` 配置校验；54 passed。

## v1.23.0 · 2026-12-30

第七批开源对标（Cockpit 主机管理）：

- **防火墙**：读取 ufw/firewalld/nftables/iptables 状态与规则；白名单端口 allow/delete（可限来源 IP）支持预览命令、`APPLY` 确认词、写前快照、反向回滚；写操作写审计。
- **存储与 SMART**：挂载点用量（`df -PkT`）高水位标记、lsblk/LVM/ZFS 只读；smartctl 健康/温度/通电/重映射/待映射解析与管理员短自检（`TEST` 确认词）。
- **用户与 SSH 公钥**：用户/组/最近登录/authorized_keys 摘要；管理员 `ADDKEY`/`DELKEY` 添加/按行号删除公钥（自动备份原文件、单行公钥校验）。
- **网络/软件包/timers**：接口/路由/DNS/监听端口只读；apt/rpm 可更新包、已安装包搜索、单包与全量升级（`UPGRADE` 确认词，全量仅管理员）；systemd timers/SELinux/kdump 只读。
- **前端/测试**：节点详情新增「主机」页 7 个子页，52 passed，计划书 D01–D08 勾选。

## v1.22.0 · 2026-12-30

第六批开源对标（Portainer 容器/Compose 编排）：

- **容器页子模块**：镜像（列表/inspect/pull/tag/rmi/prune/更新检测）、数据卷（列表/inspect/创建/删除/prune）、网络（列表/inspect/创建/删除）、事件流（最近 60 分钟 docker events）；容器创建向导按白名单参数生成 `docker run -d`（端口/env/vault_env/卷/网络/restart/CPU/内存/labels/healthcheck，重名预检）；新增暂停/恢复/终止/重命名/删除（`REMOVE` 确认词）与 `docker update` 资源限制更新。
- **Compose 受管部署**：`compose_roots` 配置（默认 `/opt/opshub/compose`），保存 `docker-compose.yml` 与 `.env`、`docker compose config -q` 校验、旧文件备份、`up` 失败自动回滚；支持 `down`/`pull`/`restart`/`rollback` 与 `compose_deployments` 部署历史；Git 源部署（仓库/分支/子目录，`GIT_ASKPASS` 临时凭据）；Registry login/logout。
- **安全与审计**：目录/名称/镜像/端口/环境变量名/标签全部白名单校验；危险操作确认词（`PRUNE`/`REMOVE`/卷名/网络名）；所有写操作写审计；凭据不回显、不写日志。
- **测试**：新增 v1.22 镜像/卷/网络/容器创建/生命周期/Compose 回滚/Git/Registry 测试，共 49 passed；更新计划书 C01–C10 与文档。

## v1.21.0 · 2026-12-30

第五批开源对标（Uptime Kuma 通知模板/分组 + Nezha 公开状态页/事故历史 + 告警闭环）：

- **通知模板与 17 个新渠道**：通知渠道支持 `title_template` / `body_template` 与安全占位符；新增 Slack、Discord、Microsoft Teams、Google Chat、Gotify、Pushover、PagerDuty、Opsgenie、Matrix、Mattermost、Rocket.Chat、Nextcloud Talk、Pushbullet、Pushdeer、WxPusher、Resend、LINE 适配器（mock 测试，不依赖真实账号）。
- **通知发送日志与重试**：`notification_logs` 记录渠道、事件、级别、消息摘要、尝试次数、耗时、错误摘要；失败最多重试 3 次（短指数退避），设置页可查看历史并手动重发。
- **告警确认/静默/手动恢复**：`incidents` 增加 `ack_ts`/`ack_by`/`public`；告警历史支持确认、手动恢复（写审计）、按规则/服务器/服务临时静默（默认 1 小时）；静默期内仍记录事件与事故但不重复通知。
- **通知路由组与升级**：`notification_groups`（hooks/levels/servers/kinds/services/escalate_after_minutes/escalate_hooks）；支持首次通知后 N 分钟未恢复升级到第二组；未配置路由组时保持原行为。
- **多公开状态页**：`status_pages` 配置（slug、title、description、logo、services 白名单、show_incidents、custom_css 安全过滤、enabled），新增 `/status/<slug>` 与 `/api/public/status?page=<slug>`；展示 24h/7d/90d 可用率、公开事故历史与维护公告；`/status` 默认页面兼容。
- **标签与导出**：`tag_styles` 标签颜色；服务器/服务列表支持标签筛选与按标签全选批量操作；审计、事件、告警历史支持 `since`/`level`/`server_id` 过滤与 CSV/JSON 导出（写审计、条数上限 5000）。
- **测试与文档**：47 passed；更新启动脚本/API/DEPLOY/示例清单/README/计划书，并构建 v1.21.0 APK。

## v1.20.0 · 2026-12-30

第四批开源对标（Beszel 硬件/存储健康 + Uptime Kuma 协议探针 + Nezha 多节点拨测）：

- **指标采集扩展**：指标脚本新增每核 CPU、整盘读写字节、逐网卡累计字节、最高温度（thermal_zone）、电池电量、SMART 健康/温度/通电时间（smartctl，可用时）、ZFS 池状态（zpool，可用时）；`metrics` / `metrics_rollup` 幂等迁移新增列，降采样与监控曲线同步支持 `disk_read_bps` / `disk_write_bps` / `temp_max`。
- **资源告警**：`alerts` 支持 `temp_max`、`disk_read_bps`、`disk_write_bps`、`battery_pct`、`smart_ok`、`zfs_ok` 及比较符 `op`（ge/gt/le/lt/eq）；默认新增 `temp-high`（80°C）、`smart-failed`（SMART&lt;1）、`zfs-degraded`（ZFS&lt;1）三条安全规则，共 9 条默认规则。
- **HTTP 高级参数与条件引擎**：HTTP 探测支持 `follow_redirects`、`ignore_tls`、`basic_auth`（密码可来自 `password_vault_id`）、`timeout_seconds`、`max_response_kb`；`conditions` 支持 `status` / `latency` / `body_contains` / `json` 与连续失败、连续成功恢复、最近 N 次窗口失败阈值（mode all/any），条件不满足在服务详情展示原因。
- **新监控类型**：新增 `tls`（读取证书到期天数、颁发者并联动证书页与 `cert_expiring` 事件）、`dns` 记录扩展 CNAME/MX/TXT/NS/SRV/CAA（纯 Python DNS 解析）、`mysql` / `postgresql` / `redis` / `mqtt` / `smtp` / `ftp` / `sftp` / `websocket` 协议探针、`docker` 容器/堆栈运行与健康检查；`interval_seconds` 每服务独立探测间隔、`probe_from` 指定源服务器执行远程 HTTP/TCP/Ping。
- **多节点网络质量拨测**：inventory 新增 `probes`（sources × targets：tcp/ping/http，独立间隔）；采集器写入 `probe_results` 并连续 2 次失败触发 `resource_alert`、恢复自动闭环；新增 `/api/probes` 与 `POST /api/probes/{id}/run`，新增「网络质量」页面展示延迟、丢包、抖动、24h 可用率、迷你趋势与立即拨测。
- **节点界面**：总览事实条扩展为 6 项（Swap / 网络 / 磁盘读写 / 温度电池 / 更新 / 重启）；节点详情新增「存储与硬件」卡（SMART、ZFS、每核 CPU、每接口吞吐）；监控页新增磁盘吞吐曲线；服务卡与节点卡展示温度/SMART/ZFS 异常提示与探测间隔。
- **文档与计划**：REFERENCE-PLAN 勾选 M01–M12 并记录 v1.20.0；README/README.en、API、DEPLOY、示例清单同步更新。

## v1.19.0 · 2026-12-30

第三批开源对标补齐（Uptime Kuma Push/更多探针、Portainer/Komodo 批量容器与栈操作、Beszel 网络/Swap/更新/重启提醒、Cockpit/1Panel 多用户与令牌）：

- **多用户 RBAC**：`users` 增加 `role`（`admin` 管理员 / `operator` 运维员 / `viewer` 只读访客）与 `active`；新增 `/api/users` 与 `/api/users/{id}` 管理接口，禁止删除自己或停用/删除最后一个启用管理员，停用用户立即清空会话与 Token 失效；权限按角色分层：写接口/终端/文件下载需运维员以上，凭据库与账号管理仅管理员；只读访客隐藏终端标签、操作按钮与批量栏并显示只读模式提示。
- **API Token**：新增 `api_tokens` 表与 `/api/tokens`（列出 / 生成 / 吊销，管理员可看全部，普通成员只看自己的）；`opshub_` 前缀令牌仅存 SHA-256 摘要，明文生成时显示一次，支持 30/90/365 天/永不过期，记录最近使用时间与来源 IP，过期或停用立即失效；支持 `Authorization: Bearer opshub_…` 调用 API（Token 会话跳过 CSRF 且不能创建新 Token）。
- **HTTP 高级检查**：`health_url` 服务支持 `method`（GET/HEAD/POST）、`headers`、`body`、`expect_status`、`expect_contains`、`expect_json`（点路径 / 数组下标断言）。
- **多类型主动/被动监控**：新增 `type: tcp`（`target_host` + `port` 连接探测）、`type: ping`（ICMP）、`type: dns`（A/AAAA，支持 `expect_contains`）、`type: push`（`push_token` + `grace_minutes` 被动心跳，公开 `GET/POST /api/push/{token}` 记录心跳，超时未推送判异常）；`is_monitored()` 统一各接口/状态页/采集器过滤；服务状态与节点服务页展示监控类型、目标与 Push 心跳地址一键复制。
- **监控指标扩展**：指标脚本新增 Swap 使用率与网卡累计收发字节（不含 lo），采集器按上一轮差分计算上下行 bytes/s；`metrics` / `metrics_rollup` 幂等迁移新增列，监控页新增 Swap 曲线与独立网络吞吐图（RX/TX）；资源阈值告警支持 `swap_pct`、`net_rx_bps`、`net_tx_bps`，默认新增 `swap-high`（85% / 300 秒）。
- **系统事实与更新/重启提醒**：新增 `server_facts` 表与每 6 小时事实采集（apt/dnf/yum 待更新软件包数量、`/var/run/reboot-required`、包管理器），节点概览展示 Swap / 网络速率 / 待更新软件包 / 重启状态；需要重启与待更新软件包出现/解除自动发事件、闭环告警历史并走通知渠道。
- **批量容器与 Compose 栈操作**：新增 `/api/servers/{id}/stacks/{stack}/action`（`start/stop/restart` 栈内全部容器，按 `com.docker.compose.project` 标签识别）与 `/api/batch/containers/action`（跨/单机批量，必须输入 `RESTART/START/STOP` 确认词）；容器页新增栈卡片快捷按钮与批量容器弹窗，逐项执行并写审计。
- **界面与文档**：新增「团队与令牌」页（成员管理 + API Token 管理），设置页显示当前角色与令牌入口；服务器列表与详情显示待重启/可更新提示；README / README.en 加入团队与令牌截图及新能力说明，完整更新 API / DEPLOY / REFERENCE-PLAN 与示例清单。

## v1.18.0 · 2026-12-30

第二批开源对标补齐（Uptime Kuma / Beszel / Cockpit / Portainer / 1Panel / Komodo / Homepage / Nezha），“错的改、缺的全加”：

- **维护窗口与静默时段**：`inventory.maintenance` 支持单次（start/end ISO8601）与每日重复窗口（daily_start/daily_end、weekdays、days_of_month、跨午夜），按服务器 / 服务 / 事件类型限定范围；窗口生效时事件照常记录但通知静默，公开状态页展示维护横幅并标记维护中服务。`quiet_hours` 按事件级别（默认 warning/info，critical 仍通知）抑制通知。
- **告警历史闭环**：新增 `incidents` 表与 `/api/incidents`，服务器 / 服务 / 资源阈值 / 证书事件自动从触发到恢复闭环，记录峰值、当前值、阈值、持续时长与恢复时间；新增「告警历史」页，含进行中、24h 新增、30 天平均恢复（MTTR）与状态 / 类型筛选。
- **通知渠道扩展**：新增邮件 SMTP（SSL / STARTTLS / 明文，多收件人、主题前缀）、Bark、Telegram、Server酱、PushPlus、ntfy；钉钉支持加签 secret；`describe_hooks` 展示目标脱敏摘要与密钥状态，不返回密码 / token。
- **监控保留期与降采样**：`metrics_rollup` 表保存小时（180 天）与天（730 天）降采样，原始指标保留 7 天；`/api/servers/{id}/metrics` 支持 1h–8760h 自动切换 raw / hour / day 数据源，监控页新增 7 天 / 30 天 / 90 天 / 180 天范围并标注数据源。
- **批量操作**：`/api/batch/refresh` 批量刷新、`/api/batch/diagnose` 批量只读巡检、`/api/batch/units/action` 白名单批量启停 / 重启（必须输入动作确认词，全部项预检白名单与只读标记，逐台记审计）；服务器列表支持多选与批量操作栏，批量重启使用确认弹窗。
- **服务目录**：服务新增 `group / icon / order / tags` 字段；`/api/catalog` 按分组返回服务入口、健康状态、24h 可用率与维护态；新增「服务目录」页，支持分组筛选、模糊搜索与一键访问。
- **任务中心**：新增 `tasks` 配置（backup / refresh / diagnose / quick）、`task_runs` 历史与 `task_state` 状态；后台每 30 秒检查到期任务，首次登记只写基线不立即执行；新增「任务中心」页，可手动执行、查看摘要与完整输出。
- **Docker 增强**：Compose 栈聚合视图（按 `com.docker.compose.project` 标签）、栈筛选条；容器 inspect 脱敏摘要（环境变量只保留键名，值不离开服务器）；容器内一次性 exec（sh -lc，20s 超时，写审计）；容器日志保留 tail / 过滤 / 刷新 / 下载。
- **修复**：修复系统日志标签在“刷新当前节点”后不重新加载的问题；任务首次登记不再被误计为成功；补齐服务目录图标等界面细节。

## v1.17.0 · 2026-12-30

参考 Uptime Kuma、Beszel、Cockpit、Portainer 等成熟开源项目学做法，补齐运维闭环并治理事件噪声：

- **服务器与服务防抖**：服务器连续 2 次采集失败才判离线、连续 2 次成功才恢复；服务健康检查默认重试 1 次（`retries` 0–5 可配），过滤瞬时超时与 502 抖动。
- **资源阈值告警**：`inventory.yml` 新增 `alerts` 规则（CPU / 内存 / 磁盘 / 负载、阈值、持续秒数、级别、指定服务器），持久化 `alert_state`，持续超阈值才触发 `resource_alert`，回落触发 `resource_recovered`；内置 5 条默认规则，`alerts: []` 可关闭。
- **通知渠道模板**：`notifications` 支持 `type: webhook | feishu | wecom | dingtalk`，自动生成对应机器人请求体；地址脱敏加强，隐藏可能携带密钥的后续路径段与 query。
- **服务心跳条与 7 天可用率**：`/api/services` 返回 48 格 30 分钟心跳桶与 `uptime_7d`；服务状态页展示心跳条与 7 天可用率。
- **公开状态页 `/status`**：服务配置 `public: true` 后即可匿名访问的只读状态页，展示名称 / 描述 / 链接 / 状态 / 延迟 / 24h·7d 可用率与 48 格心跳；不暴露服务器地址、健康检查 URL 或错误详情。`/api/public/status` 同步开放。
- **journald 系统日志**：服务器详情新增「日志」标签，按 unit / 时间范围（15m–7d）/ 行数（20–500）/ 关键词查询，只读、写审计，关键词在 Python 侧过滤不拼 shell；支持 `sudo -n journalctl` 回退。
- **容器日志弹窗增强**：tail 50 / 100 / 200 / 500、关键词过滤、刷新、下载 `.log`，保留 xterm.js ANSI 着色。
- **设置页**：新增资源告警规则与当前触发状态卡片、通知渠道类型标签与公开状态页入口。

## v1.16.0 · 2026-12-29

- 3D 观测核心接入 three.js r160 后处理 Bloom：`EffectComposer` + `RenderPass` + `UnrealBloomPass` + 保留透明通道的自定义 `AlphaBloomOutputPass`。
- 登录信标、机群、节点三套场景支持 HDR 发光点缀（灯条、LED、数据环、顶灯、核心），低曝光线性色调映射保留金 / 青绿饱和度。
- 连续慢帧先降像素比，仍慢则自动关闭 Bloom 回退直出渲染；无 WebGL / 小屏 / `prefers-reduced-motion` 继续使用轻量 SVG 降级。
- 新增脱敏演示截图与中文 / 英文 README 展示页。

## v1.15.0 · 2026-12-29

- 3D 相机全面改用 three.js `OrbitControls`：拖拽旋转、滚轮 / 双指缩放、双击复位、阻尼自动巡航。
- 修复缩放 / 旋转后悬停提示框被 hero 区域裁切的问题；保留真实数据浮层、点击节点跳转与三环资源显示。

## v1.14.0 · 2026-12-29

- 引入 Fuse.js 模糊搜索：服务器、操作审计、凭据库、命令面板均支持近似匹配。
- 文件预览接入 Pygments 只读语法高亮（≤ 64 KB，HTML 转义，未知类型降级纯文本）。
- 容器日志改用 xterm.js 只读渲染并保留 Docker ANSI 颜色。

## v1.13.0 · 2026-12-29

- 清单与请求校验改用 Pydantic v2，FastAPI 依赖注入与统一错误处理替换手写校验代码；`doctor.py` 复用同一清单模型。
- 删除伪随机迷你图：服务器概览的 CPU / 内存 / 磁盘趋势改为最近 20 次真实采样，无数据时显示「等待采样」。

## v1.12.0 · 2026-12-29

- 补齐服务器巡检（监听端口 / Top 进程 / 磁盘）、Docker 容器管理、命令面板、Webhook 通知测试。
- 全宽度界面巡检与移动端适配。

## v1.11.0 · 2026-12-29

- 引入本地 three.js r160、高清 PBR 贴图与法线贴图，新增 3D 观测核心与全站动态背景。

## v1.10.0 · 2026-12-28

- 新增加密凭据库 CRUD、只读文件浏览 / 预览 / 下载、事件 Webhook 通知配置。

## v1.6.0 · 2026-12-27

- 仓库通用化与隐私清理：真实清单 / 域名 / 内部项目名从公开历史移除，新增隐私扫描脚本与 CI。

## v1.0.0 – v1.5.0 · 2026-12-26

- 首个可用版本：FastAPI + SQLite 管理台、SSH 采集与 Web 终端、systemd 控制、服务健康、事件与审计、TOTP、Docker 容器日志、PWA 与 Android WebView 壳。
- 完成亮色「夜间观测站」界面重设计，替换旧界面。