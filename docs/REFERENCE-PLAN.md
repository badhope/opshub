# 开源参考学习计划与能力覆盖矩阵

目标：从成熟开源项目**学做法、不照搬代码**（各项目许可证与命名体系不同），按 OpsHub 的 FastAPI + SQLite + 零构建前端架构逐项补齐能力、修正现有问题。参考仓浅克隆在仓库外的只读 `refs/` 目录，不进入公开仓库。

> **当前状态（2026-12-30）**：第一批（v1.17.0）、第二批（v1.18.0）与第三批（v1.19.0）均已完成并通过单测、本地/线上验收。v1.19.0 在原有 backlog 上继续补齐跨项目缺口：多用户 RBAC + API Token、HTTP 高级检查 + TCP/Ping/DNS/Push 探针、Swap/网络吞吐/更新与重启提醒、批量容器与 Compose 栈操作；仍保留少量「深度可选」候选（见文末），不声称逐文件覆盖参考项目全部供应商/Widget 目录。

## 参考仓与许可

| 项目 | 许可 | 重点阅读 | 对 OpsHub 的价值 |
|---|---|---|---|
| [Uptime Kuma](https://github.com/louislam/uptime-kuma) | MIT | `server/model/heartbeat.js`、`maintenance.js`、`incident.js`、`server/notification-providers/*`、状态页模型 | 心跳桶、公开状态页字段最小暴露、维护窗口模型、事件闭环、通知渠道体 |
| [Beszel](https://github.com/henrygd/beszel) | MIT | `internal/alerts/alerts.go`、`alerts_history.go`、`alerts_quiet_hours_test.go` | 资源阈值告警、持续时长、静默时段、告警历史与恢复 |
| [Cockpit](https://github.com/cockpit-project/cockpit) | LGPL-2.1 | `pkg/lib/journal.js`、`pkg/systemd/logsJournal.jsx` | journald 日志读取参数（`--since`、`-u`、行数上限）与日志查看器信息架构 |
| [Portainer](https://github.com/portainer/portainer) | Zlib | 容器日志、inspect、exec 与 compose 栈交互 | 容器日志 tail/过滤/下载、只读 inspect、一次性 exec、Compose 栈聚合 |
| [1Panel](https://github.com/1Panel-dev/1Panel) | GPL-3.0 | `cronjob.go` 等定时任务模型与记录 | 备份 / 巡检 / 刷新 / 快捷命令任务中心与运行历史（只参考产品设计） |
| [Komodo](https://github.com/moghtech/komodo) | GPL-3.0 | `batch-confirm-modal.tsx`、`batch.ts` | 批量操作预览、输入动作词确认与防重复提交（只参考产品设计） |
| [Homepage](https://github.com/gethomepage/homepage) | GPL-3.0 | 服务卡片 / 分组 / 图标配置 | 服务目录分组、图标、标签与快速入口（只参考产品设计） |
| [Nezha Monitoring](https://github.com/nezhahq/nezha) | WTFPL | 状态页与通知模型 | 国内常用轻量监控面板的状态页与通知渠道思路 |

> 许可证边界：GPL/LGPL 项目只学习产品思路、交互与数据模型，不复制源码；MIT / Zlib / WTFPL 同样以本项目命名、数据结构和代码风格重写，不整段搬用。

## 能力覆盖矩阵（参考项目 → OpsHub v1.19.0）

| 参考项目 | 参考项目核心能力 | OpsHub 对应能力 | OpsHub 超出项 |
|---|---|---|---|
| Uptime Kuma | 心跳、状态页、维护窗口、事件/事故、多渠道通知 | 48 格心跳、`/status` 公开状态页（白名单字段最小化）、单次/每日维护窗口 + 公开维护横幅、`incidents` 告警历史闭环、Webhook/飞书/企微/钉钉/邮件/Bark/Telegram/Server酱/PushPlus/ntfy | 状态页零构建无登录、维护窗口按服务器/服务/事件类型限定；另含 SSH 服务器监控、Web 终端与 3D 观测台 |
| Beszel | CPU/内存/磁盘/负载阈值告警、持续时长、静默时段、告警历史 | 6 类指标阈值规则（含 load1/5/15）、`sustain` 持续判定、回落恢复、`alert_state` 持久化、`quiet_hours` 级别感知静默、告警历史与 30 天 MTTR | 规则在 `inventory.yml` 声明式配置 + 实时触发状态展示；服务器级别指标与 SSH 采集 |
| Cockpit | journald 日志、systemd 服务管理、终端、文件 | journald 只读日志（unit / 15m–7d / 行数 / 安全关键词过滤）、白名单 systemd 启停、Web 终端、只读文件浏览/下载/语法高亮 | 一次登录跨多台服务器（SSH/本地/隧道）、可审计操作、批量白名单操作 |
| Portainer | 容器启停、日志、inspect、exec、Compose 栈 | 容器列表/启停/重启、ANSI 着色日志 + tail/过滤/刷新/下载、inspect 脱敏摘要、一次性 exec、Compose 栈聚合与筛选 | 跨主机容器管理、容器日志/执行写审计、与服务器巡检/监控/告警联动 |
| Komodo | 批量选择、确认模态、批量执行 | 批量刷新、批量只读巡检、白名单批量启停/重启（必须输入动作确认词，全项预检，逐项审计） | 批量操作内嵌在云服务器列表与节点服务白名单，不绕过清单与只读标记 |
| Homepage | 服务分组、图标、标签、入口卡片 | 服务目录页：分组、图标、标签、排序、健康状态、24h 可用率、维护态、模糊搜索与一键访问 | 目录实时联动真实健康检查与公开状态页，内置服务器节点跳转 |
| 1Panel | 定时任务中心、运行记录、备份 | `tasks` 调度（backup/refresh/diagnose/quick）、`task_runs` 历史、`task_state` 基线、任务中心页与手动执行 | 备份/巡检/快捷命令直接复用 OpsHub 采集、SSH 与审计链路 |
| Nezha | 状态页、通知渠道模板 | 公开状态页、10 种通知渠道、模板化请求体 | 维护横幅、告警历史 MTTR、渠道密钥脱敏与非对称权限边界 |

## 实施批次

### v1.17.0 · 第一批（已完成）

- **告警降噪**：服务器连续 2 次采集失败才判离线、连续 2 次成功才恢复；服务探测默认重试 1 次（`retries` 0–5）。
- **资源阈值告警**：`inventory.alerts` 规则、5 条默认规则、`alert_state` 持久化、`resource_alert` / `resource_recovered`；`GET /api/alerts` 与设置页规则卡片。
- **通知渠道模板**：`webhook / feishu / wecom / dingtalk` 请求体、地址脱敏加强。
- **服务心跳与公开状态页**：48 格 30 分钟心跳桶、7 天可用率；`/api/public/status` 与 `/status` 只读状态页。
- **journald 系统日志**：unit / 时间范围 / 行数 / 关键词，只读写审计；容器日志弹窗 tail/过滤/刷新/下载。
- 发布记录：测试 29 passed，本地 + 线上验证，APK v1.17.0。

### v1.18.0 · 第二批（已完成，原 P1/P2 backlog 全覆盖）

- **维护窗口与静默时段**：`maintenance`（单次 ISO 窗口 / 每日重复窗口，支持 `weekdays`、`days_of_month`、跨午夜、`servers` / `services` / `kinds` 范围、`public` 状态页可见）与 `quiet_hours`（按级别 `levels` 静默，默认只静默 `warning/info`）；`/api/maintenance` 与设置页「维护窗口与静默时段」卡片；通知抑制发生在渠道匹配前，事件与告警历史仍完整记录。
- **告警历史 / 事件闭环**：`incidents` 表记录 server / service / resource / cert 的 `started_ts / last_ts / resolved_ts / peak_value / last_value / threshold / unit`；`/api/incidents` 返回 `summary`（active、last_24h、mttr_30d）；前端「告警历史」页支持状态、类型筛选。
- **通知渠道扩展**：新增 `email`（SMTP，SSL/STARTTLS/明文、多收件人、主题前缀）、`bark`、`telegram`、`serverchan`、`pushplus`、`ntfy`；钉钉支持 `secret` 加签；`describe_hooks` 只暴露脱敏目标与密钥状态。
- **监控保留期与降采样**：`metrics_rollup` 保存小时（180 天）与天（730 天）聚合，原始指标 7 天；`db.rollup_metrics()` 由清理循环调用；`/api/servers/{sid}/metrics?hours=` 0.25–8760h 自动切换 `raw / hour / day`；监控页新增 7 天 / 30 天 / 90 天 / 180 天并显示数据源。
- **批量操作**：`/api/batch/refresh`、`/api/batch/diagnose`、`/api/batch/units/action`（必须输入动作大写确认词 `RESTART/START/STOP`，全项预检白名单与 `control: true`，逐项审计）；服务器页多选与批量操作栏、批量确认弹窗。
- **服务目录**：Service 新增 `group / icon / order / tags`；`/api/catalog` 分组聚合；前端「服务目录」页支持分组筛选、模糊搜索、健康/维护态与入口跳转。
- **任务中心**：`tasks`（`backup / refresh / diagnose / quick`，`interval_minutes`、`server_id`、`index`）、`task_runs`、`task_state`；后台 30 秒调度循环，首次启动只写基线、不立刻执行；`/api/tasks`、`POST /api/tasks/{id}/run`、`/api/tasks/runs`；前端「任务中心」页可立即执行并查看完整输出；默认内置每日数据库备份。
- **Docker 增强**：Compose 栈聚合（按 `com.docker.compose.project` 标签）与栈筛选；inspect 脱敏摘要（环境变量仅键名）；容器内一次性 exec（`sh -lc`，20s 超时，写审计）；修复系统日志刷新后不重载、任务基线误计成功等问题。
- **界面与导航**：侧栏新增 服务目录 / 告警历史 / 任务中心（共 10 项），顶栏计入进行中事件与维护中数量，总览与目录显示维护横幅，公开状态页展示维护横幅与维护态服务。
- 发布记录：测试 36 passed；本地 + 线上验证，APK v1.18.0。

### v1.19.0 · 第三批（已完成，跨项目工程化缺口）

- **多用户 RBAC**：三角色（admin / operator / viewer）、成员管理（新增 / 角色 / 启停 / 重置密码 / 删除）、最后管理员保护、停用清会话；前后端按角色隐藏/拒绝终端、写操作、文件下载、凭据库与账号管理。参考 1Panel/Cockpit/Portainer 的用户与权限产品设计，按 OpsHub 命名与单进程 SQLite 模型重写。
- **API Token**：`opshub_` 前缀、SHA-256 摘要存储、过期时间、最近使用时间 / IP、独立吊销、Bearer 鉴权、Token 不能创建 Token；补足 Uptime Kuma/Komodo API 集成场景。
- **HTTP 高级检查 + 多类型探针**：HTTP 方法/头/体/状态码/文本包含/JSON 路径断言；TCP 连接、ICMP Ping、DNS A/AAAA、Push 被动心跳（`/api/push/{token}` + 宽限期）；服务页面展示类型、目标与心跳地址复制。参考 Uptime Kuma 监控类型思路，不引入 Node 运行时或大量供应商目录。
- **监控与提醒**：Swap 使用率、网卡累计字节差分上下行速率、独立网络吞吐图；待更新软件包数量 / 重启标志事实采集（apt/dnf/yum，每 6 小时）；重启/更新提醒事件闭环；`alerts` 支持 `swap_pct` / `net_rx_bps` / `net_tx_bps` 阈值，默认新增 `swap-high`。对应 Beszel 网络/Swap/package/reboot 提醒。
- **批量容器与 Compose 栈操作**：栈内全部容器启动/停止/重启、单机/跨机批量容器操作（确认词 + 预检 + 逐项审计）；参考 Portainer/Komodo 批量确认交互。
- **验证**：单元测试 40 passed；本地 Playwright 覆盖管理员 / 运维员 / 只读访客三角色与桌面 / 移动端截图；ruff / node --check / 隐私扫描 / doctor 全部通过；线上部署 HK2 后验收 6/6 服务器在线、服务健康与角色接口。
- **仍属可选深度项（未声称全量复制）**：Uptime Kuma 约 120 个通知 provider（OpsHub 已有 10 类主力渠道）、Homepage 约 170 个 Widget（OpsHub 为服务目录 + 状态入口）、Cockpit 防火墙/存储管理、1Panel 数据库备份/网站/SSL 管理、Nezha 分布式 Agent 多探针、远程备份任务与浏览器端自动化测试进 CI；这些属于后续候选，可按同样「学做法、按需补齐」方式继续演进。

## 后续候选（按需再迭代）

- 维护窗口按 cron 表达式与节假日日历（当前单次 / 每日 / 周 / 月已覆盖日常场景）；
- 通知模板自定义（自定义标题/正文、飞书卡片交互）与更多推送渠道；
- 容器批量启停 / 重启（沿用确认词与逐项审计模型）；
- 网络拨测（HTTP/TCP/ICMP/Ping）与延迟探测节点；
- 监控异常检测 / 趋势预测（仅在数据量与需求明确后引入轻量算法，不引入重型依赖）。
