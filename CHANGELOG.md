# 更新日志

版本号遵循语义化版本 `vMAJOR.MINOR.PATCH`；本文件只记录主要能力变化，完整提交历史见 Git。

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