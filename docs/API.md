# API 速览

除 `/api/health`、`/api/site`、`/api/login`、`/api/public/status`、`/api/push/{token}` 外都要登录：支持会话 Cookie，或 `Authorization: Bearer opshub_…` API Token；Cookie 写接口还需要 `X-CSRF-Token` 请求头（登录与 `/api/me` 返回），Token 会话跳过 CSRF。角色分 `admin` / `operator` / `viewer`：写操作、Web 终端与文件下载需 `operator` 及以上，凭据库、账号管理需 `admin`，只读接口 `viewer` 可用。公开状态页 `/status` 使用 `/api/public/status`，不暴露服务器地址或探测错误详情。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET / HEAD | `/api/health` | 健康检查（名称、版本、时间戳） |
| GET | `/api/site` | 公开的站点信息：`{name, version}`（登录页展示用，不含敏感配置） |
| GET | `/api/public/status` | 公开状态页数据（无需登录）：仅返回 `public: true` 且已监控的服务（HTTP health_url 或 tcp / ping / dns / push），含 `group`、`under_maintenance`、24h / 7d 可用率与 48 格心跳桶，以及公开维护窗口 `maintenance`；不含服务器地址与错误信息 |
| GET / POST | `/api/push/{token}` | 被动 Push 心跳公开端点（无需登录），命中 `type: push` 的 `push_token` 返回 `OK` 并刷新心跳时间，未知令牌 404 |
| GET, HEAD | `/status` | 公开只读服务状态页（静态 HTML，每 30 秒刷新 `/api/public/status`） |
| POST | `/api/login` | 登录（账号 + 密码 + 可选 TOTP；失败 5 次锁 10 分钟） |
| POST | `/api/logout` | 退出 |
| GET | `/api/me` | 当前用户 / 角色 / 权限（`permissions.admin` / `permissions.operate`）/ CSRF / 版本 / 站点信息（含可选 `repo_url`） |
| GET / POST | `/api/users` | 管理员：成员列表（含角色列表）/ 新增成员（`username`、`password`、`role`） |
| PUT / DELETE | `/api/users/{id}` | 管理员：修改角色 / 启停 / 重置密码（`role`、`active`、`password`）或删除成员；不能删除自己或最后一个启用管理员 |
| GET / POST | `/api/tokens` | 列出 API Token（管理员看全部，其他角色只看自己的）/ 生成令牌（`name`、`expires_days`；明文仅返回一次；Token 会话不能创建） |
| DELETE | `/api/tokens/{id}` | 吊销 Token（管理员任意，其他角色仅自己的） |
| GET | `/api/probes` | 多节点网络质量拨测：返回规则、源/目标与每条链路的 `ok`、`latency_ms`、`loss_pct`、`avg_ms`、`jitter_ms`、`uptime_24h`、`history` |
| POST | `/api/probes/{id}/run` | 立即执行指定拨测规则（需 CSRF / 运维员以上，写审计），返回本次结果与刷新后的 `/api/probes` 数据 |
| GET | `/api/overview` | 总览（摘要含 `alerts_active`、`incidents_active`、`incidents_24h`、`maintenance_active`、`events_24h`；含服务器、服务、证书、最近事件与生效中的 `maintenance`） |
| GET | `/api/alerts` | 资源告警规则与当前触发状态（`rules` / `states`） |
| GET | `/api/incidents?limit=100&active_only=&kind=&server_id=` | 告警历史 / 事件闭环列表 + 摘要（`active`、`last_24h`、`mttr_30d`） |
| GET | `/api/maintenance` | 维护窗口列表及生效状态、`quiet_hours` 配置与 `quiet_active` |
| GET | `/api/catalog` | 服务目录：按 `group` 分组返回服务入口、`icon`、`tags`、健康状态、24h 可用率、维护态 |
| GET | `/api/tasks` | 定时任务定义 + 最近运行状态 + `runs` 最近 80 条运行记录 |
| POST | `/api/tasks/{id}/run` | 手动立即执行任务（需 CSRF，写审计，返回 `ok/duration_ms/summary/detail`） |
| GET | `/api/tasks/runs?task_id=&limit=80` | 任务运行历史 |
| POST | `/api/batch/refresh` | `{server_ids:[...]}` 批量刷新采集与服务健康检查（需 CSRF，写审计） |
| POST | `/api/batch/diagnose` | `{server_ids:[...]}` 批量只读巡检，返回每台端口 / 进程 / 磁盘数量与根分区使用率（需 CSRF，写审计） |
| POST | `/api/batch/units/action` | `{confirm, items:[{server_id,unit,scope,action}]}` 白名单批量启停 / 重启；`confirm` 必须等于动作大写（`RESTART`/`START`/`STOP`），需 CSRF，逐项写审计 |
| GET | `/api/servers`、`/api/servers/{id}` | 服务器列表 / 详情（含单元状态、事件、最近 20 次真实采样 `spark`） |
| GET | `/api/servers/{id}/metrics?hours=1` | 监控曲线（0.25–8760 小时；≤72h 用原始数据，≤2160h 用小时降采样，更长用天降采样；返回 `source: raw\|hour\|day`；点含 `cpu/mem_pct/disk_pct/load1/swap_pct/net_rx_bps/net_tx_bps/disk_read_bps/disk_write_bps/temp_max`） |
| POST | `/api/servers/{id}/refresh` | 立即重新采集 |
| GET | `/api/servers/{id}/files?path=/` | 只读浏览服务器目录（本地直读 / 远端 SFTP，最多 500 项） |
| GET | `/api/servers/{id}/files/preview?path=` | 文本文件预览（≤ 192 KB，二进制标记；≤ 64 KB 时可选 Pygments 高亮） |
| GET | `/api/servers/{id}/files/download?path=` | 下载文件（≤ 5 MB，写审计） |
| GET | `/api/servers/{id}/containers` | Docker 容器列表 + 瞬时 CPU / 内存统计 + `stacks`（按 Compose 标签聚合的栈视图）；无 Docker 时 `available:false` + 原因 |
| GET | `/api/servers/{id}/stacks` | Compose 栈视图摘要（栈名、服务、总 / 运行数量、状态） |
| GET | `/api/servers/{id}/containers/{cid}/inspect` | 容器只读详情（脱敏摘要：状态 / 健康 / 重启策略 / 端口 / 挂载 / 网络 / 环境变量键名，不返回变量值；写审计） |
| POST | `/api/servers/{id}/containers/{cid}/exec` | `{cmd}` 在容器内 `sh -lc` 执行一次性命令（≤500 字符，20s 超时，输出 ≤8KB，需 CSRF，写审计） |
| POST | `/api/servers/{id}/containers/{cid}/action` | `{action: start\|stop\|restart}`，容器标识正则校验，写审计 |
| POST | `/api/servers/{id}/stacks/{stack}/action` | `{action: start\|stop\|restart}` 对 Compose 栈内全部容器逐项执行，逐项写审计 |
| POST | `/api/batch/containers/action` | `{confirm, items:[{server_id, cid, name?, action}]}` 批量容器操作；`confirm` 必须等于动作大写（`RESTART`/`START`/`STOP`），逐项写审计 |
| GET | `/api/servers/{id}/containers/{cid}/logs?tail=200` | 容器最近 50–500 行日志（保留 ANSI 颜色，最多 96 KB），写审计 |
| GET | `/api/servers/{id}/diagnostics` | 只读巡检：监听端口、Top 20 进程、磁盘分区快照 |
| GET | `/api/servers/{id}/journal?unit=&lines=200&since=1h&grep=` | 只读 systemd / journald 系统日志：`since` 支持 15m/1h/6h/24h/7d，`lines` 20–500，`grep` 在本地过滤不拼 shell；写审计 |
| GET | `/api/notifications` | 事件通知渠道列表（含 `type` / `type_label` / `has_secret`，目标脱敏，不返回密钥 / 鉴权头）；支持 `webhook`、`feishu`、`wecom`、`dingtalk`（可选 `secret` 加签）、`email`（SMTP）、`bark`、`telegram`、`serverchan`、`pushplus`、`ntfy` |
| POST | `/api/notifications/{id}/test` | 向指定 Webhook 发送 `kind=test` 测试通知（需 CSRF，写审计） |
| POST | `/api/servers/{id}/units/action` | `{unit, scope, action: restart\|start\|stop}`，白名单校验 |
| POST | `/api/servers/{id}/run` | `{index}` 执行 inventory 里的快捷命令 |
| GET | `/api/services` | 全部服务健康 + 24h / 7d 可用率、48 格心跳条与 `public` 标记 |
| GET | `/api/events?level=` | 事件告警（含 `resource_alert` / `resource_recovered` 资源阈值事件） |
| GET | `/api/audit?server_id=` | 操作审计 |
| WS | `/api/servers/{id}/terminal` | Web 终端（JSON：input / resize / data / exit） |
| GET | `/api/vault` | 凭据库列表（只返回标题、分类、备注等元信息） |
| POST | `/api/vault` | 新增凭据（需 CSRF，加密存库，记审计） |
| PUT | `/api/vault/{id}` | 编辑凭据（账号 / 密码留空保持原值，需 CSRF，记审计） |
| DELETE | `/api/vault/{id}` | 删除凭据（需 CSRF，记审计） |
| POST | `/api/vault/{id}/reveal` | 解密查看单条凭据的账号 / 密码（需 CSRF，记审计） |
| POST | `/api/settings/password` | 修改密码（改后全部会话失效） |
| POST | `/api/settings/2fa/init\|enable\|disable` | TOTP 二次验证 |