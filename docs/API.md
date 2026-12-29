# API 速览

除 `/api/health`、`/api/site`、`/api/login`、`/api/public/status` 外都要登录 Cookie；写接口还需要 `X-CSRF-Token` 请求头（登录与 `/api/me` 返回）。公开状态页 `/status` 使用 `/api/public/status`，不暴露服务器地址或探测错误详情。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET / HEAD | `/api/health` | 健康检查（名称、版本、时间戳） |
| GET | `/api/site` | 公开的站点信息：`{name, version}`（登录页展示用，不含敏感配置） |
| GET | `/api/public/status` | 公开状态页数据（无需登录）：仅返回 `public: true` 且有 `health_url` 的服务，含 24h / 7d 可用率与 48 格心跳桶，不含服务器与错误信息 |
| GET, HEAD | `/status` | 公开只读服务状态页（静态 HTML，每 30 秒刷新 `/api/public/status`） |
| POST | `/api/login` | 登录（账号 + 密码 + 可选 TOTP；失败 5 次锁 10 分钟） |
| POST | `/api/logout` | 退出 |
| GET | `/api/me` | 当前用户 / CSRF / 版本 / 站点信息（含可选 `repo_url`） |
| GET | `/api/overview` | 总览（摘要含 `alerts_active`、服务器、服务、证书、最近事件） |
| GET | `/api/alerts` | 资源告警规则与当前触发状态（`rules` / `states`） |
| GET | `/api/servers`、`/api/servers/{id}` | 服务器列表 / 详情（含单元状态、事件、最近 20 次真实采样 `spark`） |
| GET | `/api/servers/{id}/metrics?hours=1` | 监控曲线（1–72 小时，自动分桶） |
| POST | `/api/servers/{id}/refresh` | 立即重新采集 |
| GET | `/api/servers/{id}/files?path=/` | 只读浏览服务器目录（本地直读 / 远端 SFTP，最多 500 项） |
| GET | `/api/servers/{id}/files/preview?path=` | 文本文件预览（≤ 192 KB，二进制标记；≤ 64 KB 时可选 Pygments 高亮） |
| GET | `/api/servers/{id}/files/download?path=` | 下载文件（≤ 5 MB，写审计） |
| GET | `/api/servers/{id}/containers` | Docker 容器列表 + 瞬时 CPU / 内存统计（无 Docker 时 `available:false` + 原因） |
| POST | `/api/servers/{id}/containers/{cid}/action` | `{action: start\|stop\|restart}`，容器标识正则校验，写审计 |
| GET | `/api/servers/{id}/containers/{cid}/logs?tail=200` | 容器最近 50–500 行日志（保留 ANSI 颜色，最多 96 KB），写审计 |
| GET | `/api/servers/{id}/diagnostics` | 只读巡检：监听端口、Top 20 进程、磁盘分区快照 |
| GET | `/api/servers/{id}/journal?unit=&lines=200&since=1h&grep=` | 只读 systemd / journald 系统日志：`since` 支持 15m/1h/6h/24h/7d，`lines` 20–500，`grep` 在本地过滤不拼 shell；写审计 |
| GET | `/api/notifications` | 事件通知渠道列表（含 `type` / `type_label`，地址脱敏，不返回鉴权头内容）；支持 `webhook` / `feishu` / `wecom` / `dingtalk` 请求体模板 |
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