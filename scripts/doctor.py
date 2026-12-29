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
import stat
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import inventory as inventory_mod  # noqa: E402

DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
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
    if not path.is_file():
        return {}
    return {k: str(v or "") for k, v in dotenv_values(path).items()}


def is_doc_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(ip in net for net in DOC_NETS)


def check_static(report: Report) -> None:
    required_static = [
        "app.js", "app.css", "ops3d.js", "opsfx.js", "sw.js",
        "status.html", "status.css", "status.js",
        "vendor/xterm.js", "vendor/xterm-addon-fit.js", "vendor/xterm.css",
        "vendor/echarts.min.js", "vendor/fuse.min.js", "vendor/three.module.min.js", "vendor/OrbitControls.js", "vendor/three.LICENSE.txt",
        "vendor/postprocessing/EffectComposer.js", "vendor/postprocessing/RenderPass.js", "vendor/postprocessing/ShaderPass.js",
        "vendor/postprocessing/UnrealBloomPass.js", "vendor/postprocessing/AlphaBloomOutputPass.js", "vendor/postprocessing/Pass.js",
        "vendor/postprocessing/MaskPass.js", "vendor/postprocessing/shaders/CopyShader.js", "vendor/postprocessing/shaders/LuminosityHighPassShader.js",
        "textures/sky.jpg", "textures/ceramic.jpg", "textures/ceramic-normal.jpg",
        "textures/gold.jpg", "textures/gold-normal.jpg", "textures/vent.jpg", "textures/vent-normal.jpg",
    ]
    missing_static = [name for name in required_static if not (ROOT / "static" / name).is_file()]
    if missing_static:
        report.err("静态资源缺失：" + ", ".join(missing_static) + "（请完整部署 static/ 目录）")
    else:
        report.ok("静态资源齐全（xterm.js / ECharts / Fuse.js / three.js + Bloom 后处理与 7 张高清贴图）")


def check_server_placeholders(report: Report, servers: list[dict], certs: list[str]) -> None:
    for idx, s in enumerate(servers, 1):
        where = f"servers[{idx}]({s.get('id', '')})"
        host = str(s.get("host", "")).strip()
        if is_doc_ip(host) or any(w in host.lower() for w in PLACEHOLDER_WORDS):
            report.err(f"{where}: host 仍是示例占位地址（{host}），请换成自己的服务器地址")
        for key in ("host", "ssh_host"):
            h = s.get(key)
            if h and "example." in str(h).lower():
                report.err(f"{where}: {key} 仍是 example.com 占位")
        key = str(s.get("key", "")).strip()
        if key:
            kp = Path(os.path.expanduser(key))
            if not kp.is_file():
                report.warn(f"{where}: SSH 密钥不存在（本机检查）：{key}")
            else:
                mode = stat.S_IMODE(kp.stat().st_mode)
                if mode & 0o077:
                    report.warn(f"{where}: SSH 密钥权限过宽（{oct(mode)}），建议 chmod 600")
        elif s.get("transport", "ssh") == "ssh":
            report.warn(f"{where}: 未指定 key，将使用默认 SSH 密钥（~/.ssh/id_ed25519）")
    for cert in certs:
        if any(w in cert.lower() for w in ("example.com", "example.org")):
            report.err(f"certificates 里仍有示例域名 {cert}，请换成自己的域名")


def check_inventory(report: Report, inv_path: Path) -> dict:
    if not inv_path.is_file():
        report.err(f"找不到清单 {inv_path}；执行 cp config/inventory.example.yml config/inventory.yml 后填写")
        return {}
    try:
        inv = inventory_mod.Inventory(inv_path)
    except Exception as e:
        report.err(f"清单校验失败：{e}")
        return {}
    data = inv.data
    report.ok(f"清单校验通过（Pydantic 模型）：{inv_path}")
    servers = data.get("servers") or []
    if not servers:
        report.err("清单里没有任何 servers")
    check_server_placeholders(report, servers, data.get("certificates") or [])
    for hook in data.get("notifications") or []:
        url = str(hook.get("url", "")).lower()
        if any(w in url for w in ("example.com", "example.org")):
            report.err(f"notifications[{hook.get('id')}] 仍是示例地址，请换成自己的 Webhook URL 或删除")
    if servers:
        report.ok(f"服务器 {len(servers)} 台，id 唯一，字段校验通过")
    return data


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
    for mod in ("fastapi", "uvicorn", "httpx", "yaml", "cryptography", "asyncssh", "pyotp", "argon2", "ptyprocess", "segno", "pydantic", "dotenv", "pygments"):
        try:
            __import__(mod)
        except Exception:
            missing.append(mod)
    if missing:
        r.err("缺少依赖：" + ", ".join(missing) + "（请先 pip install -r requirements.txt）")
    else:
        r.ok("运行依赖齐全")
    check_static(r)

    env = read_env_file(Path(args.env_file)) if args.env_file else {}
    env.update({k: v for k, v in os.environ.items() if k.startswith("OPSHUB_")})
    if args.env_file:
        print(f"  环境文件：{args.env_file}" + ("" if Path(args.env_file).is_file() else "（不存在，忽略）"))

    inv_path = Path(args.inventory or env.get("OPSHUB_INVENTORY") or ROOT / "config/inventory.yml")
    print("== 清单 ==")
    check_inventory(r, inv_path)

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