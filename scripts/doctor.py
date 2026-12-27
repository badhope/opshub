#!/usr/bin/env python3
"""OpsHub 部署自检：在真正启动前检查环境、清单、密钥与安全配置。

用法：
  python scripts/doctor.py
  python scripts/doctor.py --inventory config/inventory.yml --env-file /etc/opshub.env
"""
from __future__ import annotations

import argparse
import ipaddress
import os
import re
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
UNIT_RE = re.compile(r"^[A-Za-z0-9_.@:-]+$")
PLACEHOLDER_WORDS = ("example.com", "example.org", "replace", "your-org", "请替换", "your.domain")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.oks: list[str] = []

    def ok(self, msg: str) -> None:
        self.oks.append(msg)
        print(f"  [OK]   {msg}")

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print(f"  [WARN] {msg}")

    def err(self, msg: str) -> None:
        self.errors.append(msg)
        print(f"  [FAIL] {msg}")


def read_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip("'\"")
    return out


def is_doc_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(ip in net for net in DOC_NETS)


def check_unit_name(name: str, report: Report, where: str) -> None:
    if not isinstance(name, str) or not UNIT_RE.match(name):
        report.err(f"{where}: 非法 systemd 单元名 {name!r}（只允许字母数字 _ . @ : -）")


def main() -> int:
    ap = argparse.ArgumentParser(description="OpsHub 部署自检")
    ap.add_argument("--inventory", default=None, help="inventory.yml 路径（默认取 OPSHUB_INVENTORY 或 config/inventory.yml）")
    ap.add_argument("--env-file", default="/etc/opshub.env" if Path("/etc/opshub.env").is_file() else None,
                    help="环境变量文件（默认 /etc/opshub.env，存在时读取）")
    ap.add_argument("--data-dir", default=None, help="数据目录（默认 OPSHUB_DATA 或 /opt/opshub/data）")
    args = ap.parse_args()
    r = Report()

    print("== Python 与依赖 ==")
    if sys.version_info >= (3, 11):
        r.ok(f"Python {sys.version_info.major}.{sys.version_info.minor}")
    else:
        r.err(f"需要 Python 3.11+，当前 {sys.version.split()[0]}")
    missing = []
    for mod in ("fastapi", "uvicorn", "httpx", "yaml", "cryptography", "asyncssh", "pyotp", "argon2", "ptyprocess", "segno"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    if missing:
        r.err("缺少依赖：" + ", ".join(missing) + "（请先 pip install -r requirements.txt）")
    else:
        r.ok("运行依赖齐全")
    required_static = [
        "app.js", "app.css", "ops3d.js", "opsfx.js", "vendor/three.module.min.js", "vendor/three.LICENSE.txt",
        "textures/sky.jpg", "textures/ceramic.jpg", "textures/ceramic-normal.jpg", "textures/gold.jpg",
        "textures/gold-normal.jpg", "textures/vent.jpg", "textures/vent-normal.jpg",
    ]
    missing_static = [name for name in required_static if not (ROOT / "static" / name).is_file()]
    if missing_static:
        r.err("静态资源缺失：" + ", ".join(missing_static) + "（请完整部署 static/ 目录）")
    else:
        r.ok("静态资源齐全（three.js 与 7 张高清贴图）")

    env = read_env_file(Path(args.env_file)) if args.env_file else {}
    env.update({k: v for k, v in os.environ.items() if k.startswith("OPSHUB_")})
    if args.env_file:
        print(f"  环境文件：{args.env_file}" + ("" if Path(args.env_file).is_file() else "（不存在，忽略）"))

    inv_path = Path(args.inventory or env.get("OPSHUB_INVENTORY") or ROOT / "config/inventory.yml")
    print("== 清单 ==")
    data: dict = {}
    if not inv_path.is_file():
        r.err(f"找不到清单 {inv_path}；执行 cp config/inventory.example.yml config/inventory.yml 后填写")
    else:
        try:
            import yaml
            data = yaml.safe_load(inv_path.read_text(encoding="utf-8")) or {}
            r.ok(f"清单可解析：{inv_path}")
        except Exception as e:
            r.err(f"清单 YAML 解析失败：{e}")
    servers = data.get("servers") or []
    if inv_path.is_file() and not servers:
        r.err("清单里没有任何 servers")
    seen_ids: set[str] = set()
    for idx, s in enumerate(servers, 1):
        sid = str(s.get("id", "")).strip()
        where = f"servers[{idx}]" + (f"({sid})" if sid else "")
        if not sid:
            r.err(f"{where}: 缺少 id")
            continue
        if sid in seen_ids:
            r.err(f"{where}: id 重复")
            continue
        seen_ids.add(sid)
        if not s.get("name"):
            r.warn(f"{where}: 缺少 name（展示名）")
        host = str(s.get("host", "")).strip()
        if not host:
            r.err(f"{where}: 缺少 host")
        elif is_doc_ip(host) or any(w in host.lower() for w in PLACEHOLDER_WORDS):
            r.err(f"{where}: host 仍是示例占位地址（{host}），请换成自己的服务器地址")
        for key in ("host", "ssh_host"):
            h = s.get(key)
            if h and "example." in str(h).lower():
                r.err(f"{where}: {key} 仍是 example.com 占位")
        transport = s.get("transport", "ssh")
        if transport not in ("ssh", "local"):
            r.err(f"{where}: transport 只能是 ssh 或 local")
        try:
            port = int(s.get("port", 22))
            if not 1 <= port <= 65535:
                raise ValueError
        except Exception:
            r.err(f"{where}: port 非法")
        if s.get("ssh_port") is not None:
            try:
                sp = int(s["ssh_port"])
                if not 1 <= sp <= 65535:
                    raise ValueError
            except Exception:
                r.err(f"{where}: ssh_port 非法")
        key = str(s.get("key", "")).strip()
        if key:
            kp = Path(os.path.expanduser(key))
            if not kp.is_file():
                r.warn(f"{where}: SSH 密钥不存在（本机检查）：{key}")
            else:
                mode = stat.S_IMODE(kp.stat().st_mode)
                if mode & 0o077:
                    r.warn(f"{where}: SSH 密钥权限过宽（{oct(mode)}），建议 chmod 600")
        elif transport == "ssh":
            r.warn(f"{where}: 未指定 key，将使用 SSH agent / 默认密钥")
        unit_seen: set[tuple[str, str]] = set()
        for u in s.get("units") or []:
            if isinstance(u, str):
                uname, scope = u, "system"
            elif isinstance(u, dict):
                uname, scope = u.get("name", ""), u.get("scope", "system")
            else:
                r.err(f"{where}: units 条目格式错误")
                continue
            check_unit_name(uname, r, where)
            if scope not in ("system", "user"):
                r.err(f"{where}: 单元 {uname} 的 scope 只能是 system/user")
            if (uname, scope) in unit_seen:
                r.warn(f"{where}: 单元 {uname}（{scope}）重复声明")
            unit_seen.add((uname, scope))
        svc_ids: set[str] = set()
        for svc in s.get("services") or []:
            svcid = str(svc.get("id", "")).strip()
            if not svcid:
                r.err(f"{where}: service 缺少 id")
                continue
            if svcid in svc_ids:
                r.err(f"{where}: service id 重复：{svcid}")
            svc_ids.add(svcid)
            if svc.get("unit"):
                check_unit_name(svc["unit"], r, f"{where}/{svcid}")
            url = str(svc.get("health_url", "")).strip()
            if url:
                if not url.startswith(("http://", "https://")):
                    r.err(f"{where}/{svcid}: health_url 必须是 http(s) URL")
                if any(w in url.lower() for w in PLACEHOLDER_WORDS):
                    r.err(f"{where}/{svcid}: health_url 仍是 example.com 占位")
    for cert in [c if isinstance(c, str) else (c or {}).get("host", "") for c in (data.get("certificates") or [])]:
        if any(w in str(cert).lower() for w in ("example.com", "example.org")):
            r.err(f"certificates 里仍有示例域名 {cert}，请换成自己的域名")
    for hook in data.get("notifications") or []:
        url = str(hook.get("url", "")).lower()
        if any(w in url for w in ("example.com", "example.org")):
            r.err(f"notifications[{hook.get('id')}] 仍是示例地址，请换成自己的 Webhook URL 或删除")
    if inv_path.is_file() and servers and not any(e.startswith("servers[") for e in r.errors):
        r.ok(f"服务器 {len(servers)} 台，id 唯一，字段基本合法")

    print("== 安全配置 ==")
    pw = env.get("OPSHUB_ADMIN_PASSWORD", "")
    if not pw:
        r.warn("未设置 OPSHUB_ADMIN_PASSWORD：首次启动会把随机密码写入 $OPSHUB_DATA/initial-password.txt，登录后请立即改密")
    elif any(w in pw.lower() for w in ("replace", "change", "请替换", "your-")) or len(pw) < 12:
        r.err("OPSHUB_ADMIN_PASSWORD 仍是占位值或长度不足 12 位，请换强随机密码")
    else:
        r.ok("OPSHUB_ADMIN_PASSWORD 已设置")
    if env.get("OPSHUB_INSECURE_COOKIE") == "1":
        r.warn("OPSHUB_INSECURE_COOKIE=1：Cookie 不带 Secure，只能用于本地 HTTP 调试，生产请去掉")
    else:
        r.ok("Cookie 安全模式开启（仅 HTTPS）")
    data_dir = Path(args.data_dir or env.get("OPSHUB_DATA") or "/opt/opshub/data")
    if data_dir.exists():
        if os.access(data_dir, os.W_OK):
            r.ok(f"数据目录可写：{data_dir}")
        else:
            r.err(f"数据目录不可写：{data_dir}（检查目录属主与权限）")
        mode = stat.S_IMODE(data_dir.stat().st_mode)
        if mode & 0o077:
            r.warn(f"数据目录权限较宽（{oct(mode)}），建议 chmod 700")
    else:
        parent = data_dir.parent if data_dir.parent.exists() else None
        if parent and os.access(parent, os.W_OK):
            r.warn(f"数据目录尚不存在（首次启动会创建）：{data_dir}")
        else:
            r.warn(f"数据目录尚不存在且父目录不可写（若在此机运行请先创建）：{data_dir}")
    vk = env.get("OPSHUB_VAULT_KEY", "")
    vkfile = data_dir / "vault.key"
    if vk:
        r.ok("OPSHUB_VAULT_KEY 已通过环境变量设置")
    elif vkfile.is_file():
        mode = stat.S_IMODE(vkfile.stat().st_mode)
        if mode & 0o077:
            r.warn(f"vault.key 权限过宽（{oct(mode)}），建议 chmod 600")
        else:
            r.ok("vault.key 存在且权限安全（请记得异地备份）")
    else:
        r.warn("尚无凭据库密钥：首次启动会生成 $OPSHUB_DATA/vault.key，务必备份")

    print()
    print(f"自检结果：{len(r.oks)} 项通过 · {len(r.warnings)} 项提醒 · {len(r.errors)} 项失败")
    if r.errors:
        print("请先修复 FAIL 项再启动。")
        return 1
    print("doctor: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
