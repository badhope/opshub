# 安全说明

## 报告漏洞

请不要在公开 Issue 里粘贴真实服务器清单、IP、域名、密钥或会话 Cookie。
请通过 GitHub 仓库的 **Security → Advisories → Report a vulnerability** 私下报告，并附上复现步骤与影响版本。

支持范围：最新发布的 `main` 分支（v1.x）。

## 部署底线

- **不要提交私有配置**：`config/inventory.yml`、`.env`、SSH 私钥、`vault.key`、`data/`、APK 签名 keystore 都只留在服务器本机。
- **HTTPS 必须**：OpsHub 会话 Cookie 带 `HttpOnly; Secure; SameSite=Lax`；生产不要设置 `OPSHUB_INSECURE_COOKIE=1`，不要直接把 uvicorn 暴露到公网。
- **强密码 + TOTP**：建议首次登录后立刻改密，并在「设置」开启二次验证。
- **最小权限**：只把需要操作的 systemd 单元写进 inventory；能不给 `sudo: true` 就不给；快捷命令保持只读诊断。
- **凭据库密钥备份**：`$OPSHUB_DATA/vault.key`（或 `OPSHUB_VAULT_KEY`）丢失后，`vault_items` 里的密文无法恢复；请异地加密备份。
- **公开仓库防泄漏**：提交前启用 `git config core.hooksPath .githooks`（pre-commit 调用 `scripts/check_privacy.py`），CI 也会执行同一检查。

## 安全模型摘要

- 控制台密码只存 Argon2id 哈希；登录失败按 IP 限流；写接口 CSRF 校验；WebSocket 校验 Origin。
- 被管机只通过 inventory 白名单里的 SSH 目标与 systemd 单元操作，不接受任意命令。
- 凭据库使用 Fernet（AES-128-CBC + HMAC）加密，列表接口不返回密文，查看/复制写审计。
- 反代与 HTTP 安全响应头见 `deploy/nginx-opshub.conf.example` 与 `backend/app.py` 的 CSP/Permissions-Policy。
