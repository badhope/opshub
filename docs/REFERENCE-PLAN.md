# 开源参考学习计划

目标：从成熟开源项目**学做法、不照搬代码**（各项目许可证与命名体系不同），按 OpsHub 的 FastAPI + SQLite + 零构建前端架构逐项补齐能力、修正现有问题。参考仓浅克隆在仓库外的只读 `refs/` 目录，不进入公开仓库。

> **当前状态（2026-12-30）**：第一批 P0 能力已随 **v1.17.0** 落地并完成本地与线上验收：告警降噪与资源阈值、飞书 / 企微 / 钉钉通知体、服务心跳条、公开状态页 `/status`、journald 系统日志、容器日志弹窗增强；测试 29 passed。P1/P2 backlog 见文末，留待后续版本逐项推进。

## 参考仓与许可

| 项目 | 许可 | 重点阅读 | 对 OpsHub 的价值 |
|---|---|---|---|
| [Uptime Kuma](https://github.com/louislam/uptime-kuma) | MIT | `server/model/heartbeat.js`、`status_page.js`、`maintenance.js`、`server/notification-providers/*`、`src/pages/StatusPage.vue` | 心跳桶与状态页字段只暴露公开必要信息；维护窗口模型；飞书 / 企微 / 钉钉等通知体 |
| [Beszel](https://github.com/henrygd/beszel) | MIT | `internal/alerts/alerts.go`、`alerts_system.go`、`alerts_status.go` | 资源阈值告警（CPU / 内存 / 磁盘 / 负载）、持续时长、恢复逻辑、静默时段思路 |
| [Cockpit](https://github.com/cockpit-project/cockpit) | LGPL-2.1 | `pkg/lib/journal.js`、`pkg/systemd/logsJournal.jsx` | journald 日志读取参数（`--since`、`-u`、`--grep`、行数上限）与日志查看器信息架构 |
| [Portainer](https://github.com/portainer/portainer) | Zlib | `app/docker/views/containers/logs/*`、日志格式化 helpers | 容器日志的 tail 选择、关键词过滤、时间戳与下载体验 |
| [1Panel](https://github.com/1Panel-dev/1Panel) | GPL-3.0 | 定时任务 / 文件 / 容器 / 监控模块的信息架构 | 中文运维面板的功能分组与操作路径（只参考产品设计） |
| [Komodo](https://github.com/moghtech/komodo) | GPL-3.0 | `ui/src/components/batch-confirm-modal.tsx`、`ui/src/lib/batch.ts` | 批量操作前的确认、预览与影响范围提示（后续批量巡检 / 重启） |
| [Homepage](https://github.com/gethomepage/homepage) | GPL-3.0 | 服务卡片与分组配置 | 服务入口目录与卡片信息层级（后续总览服务目录） |
| [Nezha Monitoring](https://github.com/nezhahq/nezha) | WTFPL | 监控/状态页/通知模型 | 国内常用轻量监控面板的状态页与实时刷新思路 |

> 许可证边界：GPL/LGPL 项目只学习产品思路、交互与数据模型，不复制源码；MIT / Zlib / WTFPL 同样以本项目命名、数据结构和代码风格重写，不整段搬用。

## 逐项目对照与 OpsHub 差距

### Uptime Kuma → 服务心跳与公开状态页

- 参考做法：`heartbeat` 公开 JSON 只保留状态/时间/延迟，隐藏内部错误信息；状态页有整体状态、服务分组、心跳条与可用率；维护窗口独立成模型。
- OpsHub 现状：`service_checks` 已有 40 秒一次的真实检查记录，但只算 24h 可用率，没有心跳条；没有公开状态页；服务检查单次失败即翻转为 `service_down`。
- 本次补齐：
  - `public: true` 白名单服务；`/api/public/status` 只返回名称、描述、链接、状态、延迟、24h/7d 可用率与 48 个 30 分钟心跳桶，不返回服务器地址、错误原文与健康检查原始 URL。
  - 独立 `/status` 公共状态页（零构建 HTML/CSS/JS），每 30 秒刷新，移动端适配。
  - `/api/services` 与网页服务页增加心跳条与 7 天可用率。
  - 服务检查增加可配置重试 `retries`（默认 1 次），避免瞬时抖动刷出 down/up。
  - 维护窗口 / 静默时段列入下一阶段。

### Beszel → 资源阈值告警

- 参考做法：阈值按指标定义，支持持续时长（`min`）后再触发，状态翻转才通知，恢复后清零；每台主机的告警独立持久化。
- OpsHub 现状：只有服务器失联、服务异常、证书临期事件，没有 CPU / 内存 / 磁盘 / 负载阈值告警；服务器采集单次超时即 `server_down`，线上 24h 内曾出现 150+ 次上下线事件噪声。
- 本次补齐：
  - `inventory.yml` 新增顶层 `alerts` 规则：`metric`（`cpu` / `mem_pct` / `disk_pct` / `load1` / `load5` / `load15`）、`threshold`、`sustain`（持续秒数，默认 120）、`level`、`label`、`servers`（`["*"]` 或指定 id）；缺省使用内置默认规则，`alerts: []` 可关闭。
  - 新增 `alert_state` 表持久化 `above_since / active / active_since / last_value`；持续超阈值才触发 `resource_alert`，回落到阈值下触发 `resource_recovered`。
  - 服务器离线判定改为连续 2 次采集失败才离线、连续 2 次成功才恢复，修复事件风暴；服务检查默认重试 1 次。
  - `GET /api/alerts` 返回规则与当前状态，设置页展示告警规则与触发情况。
  - 静默时段 / 告警历史独立页列入下一阶段。

### Cockpit → 服务器系统日志

- 参考做法：journald 查询支持 unit 过滤、时间范围、关键词、行数；日志视图独立于终端，只读、可刷新。
- OpsHub 现状：有 systemd 服务控制、容器日志与 Web 终端，但没有系统日志查看入口；排查 nginx / systemd 问题只能开终端敲 `journalctl`。
- 本次补齐：
  - 新模块 `backend/journal.py`：校验 unit（复用 `sshutil.valid_unit`）、允许时间范围白名单 `15m/1h/6h/24h/7d`、行数 20–500、Python 侧做关键词过滤（不把用户输入拼进 shell）。
  - `GET /api/servers/{sid}/journal` 写操作审计目标记录（只读，记「查看系统日志」）。
  - 服务器详情新增「日志」标签：unit 下拉、时间范围、行数、关键词、刷新；等宽视图展示并提示无 journald 权限时的处理方式。

### Portainer → 容器日志体验

- 参考做法：日志查看器提供 tail 选择、过滤、刷新、下载，保留时间戳。
- OpsHub 现状：容器日志弹窗固定 200 行、xterm 只读渲染，没有过滤、下载或刷新。
- 本次补齐：日志弹窗增加 tail（50 / 100 / 200 / 500）、关键词过滤（客户端按行过滤后再交给 xterm 渲染）、刷新、下载 `.log`；保留 Docker ANSI 颜色。

### 其他项目（下一阶段 backlog）

| 优先级 | 能力 | 参考来源 | 说明 |
|---|---|---|---|
| P1 | 维护窗口 / 静默时段、告警历史页 | Uptime Kuma、Beszel | `maintenance` 配置 + 通知静默；资源告警历史独立展示 |
| P1 | 邮件 SMTP 与更多通知模板 | Uptime Kuma、Nezha | 除飞书 / 企微 / 钉钉 / Webhook 外增加邮件与通知测试 |
| P1 | 批量只读巡检、白名单批量重启 | Komodo | 先只读批量巡检，写操作必须逐项确认 + 操作审计 |
| P1 | 服务入口目录 / 分组 | Homepage | 总览右侧服务卡片增加分组、图标与快速入口 |
| P2 | 监控保留期延长与降采样 | Beszel | 7 天原始指标 → 30/90 天降采样，保持 SQLite 轻量 |
| P2 | Compose 栈视图、容器 inspect / exec | Portainer、1Panel | 在容器标签中按 compose 项目分组，增加只读 inspect |
| P2 | 定时巡检 / 备份任务中心 | 1Panel、Harbor | 白名单命令定时执行、失败告警、历史记录 |

## 实施顺序与验收

1. **v1.17.0 第一批**：告警降噪 + 资源阈值告警 + 通知渠道模板；服务心跳条 + 公开状态页；系统日志 + 容器日志增强；同步单测、文档、线上部署与 APK。
2. 本地演示清单（脱敏数据）+ Playwright 验证桌面/移动端无溢出、0 控制台错误、关键交互与状态断言。
3. 线上真实登录验证 6 台服务器与公开状态页，观察 24h 事件数量是否明显下降。
4. 隐私扫描、pytest、ruff、CI 全绿，三端同步，更新 README 截图与更新日志。