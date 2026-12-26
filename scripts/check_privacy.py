#!/usr/bin/env python3
"""公开仓隐私与密钥防泄漏检查。

用法：
  python scripts/check_privacy.py                  # 扫描所有被 git 跟踪的文件
  python scripts/check_privacy.py --staged         # 只扫描暂存区（pre-commit 用）
  python scripts/check_privacy.py --deny-file P    # 追加自定义禁止词文件（每行一个，私有）

退出码 0 = 通过；1 = 发现敏感文件、密钥、Token、疑似真实 IP 或自定义禁止词。
"""
from __future__ import annotations

import argparse
import ipaddress
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PATH_RES = [
    re.compile(r"(^|/)config/inventory\.yml$"),
    re.compile(r"(^|/)config/inventory\.local\.yml$"),
    re.compile(r"(^|/)\.env$"),
    re.compile(r"(^|/)initial-password\.txt$"),
    re.compile(r"(^|/)\.ssh/"),
    re.compile(r"(^|/)data/"),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore|apk|db|sqlite3?)$", re.I),
    re.compile(r"(^|/)(id_rsa|id_ed25519|id_ecdsa)$"),
]
SKIP_CONTENT_PREFIXES = ("static/vendor/",)
SKIP_CONTENT_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".min.js", ".min.css")

SECRET_PATTERNS = [
    ("私钥块", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("GitHub Token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("OpenAI 风格 Key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
]
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
ALLOWED_IP_NETS = [
    ipaddress.ip_network("192.0.2.0/24"),      # RFC 5737 文档示例
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("127.0.0.0/8"),       # 回环
    ipaddress.ip_network("10.0.0.0/8"),        # 私网
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("0.0.0.0/32"),
    ipaddress.ip_network("255.255.255.255/32"),
]
PLACEHOLDER_HINTS = ("<", "replace", "change", "your-", "请替换", "example", "...")
ENV_ASSIGN_RE = re.compile(r"^\s*(?:export\s+)?(OPSHUB_ADMIN_PASSWORD|OPSHUB_VAULT_KEY)\s*=\s*(.*)$")


def git(args: list[str]) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def list_files(staged: bool) -> list[str]:
    if staged:
        raw = git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"])
        return [p for p in raw.decode("utf-8", "ignore").split("\0") if p]
    raw = git(["ls-files", "-z"])
    return [p for p in raw.decode("utf-8", "ignore").split("\0") if p]


def read_content(path: str, staged: bool) -> bytes | None:
    if staged:
        try:
            return git(["show", f":{path}"])
        except subprocess.CalledProcessError:
            return None
    fp = ROOT / path
    try:
        return fp.read_bytes() if fp.is_file() else None
    except OSError:
        return None


def looks_placeholder(value: str) -> bool:
    low = value.strip().strip("'\"").lower()
    if not low:
        return True
    return any(h in low for h in PLACEHOLDER_HINTS)


def load_deny_terms(path: str | None) -> list[str]:
    if not path:
        return []
    terms = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        t = line.strip()
        if t and not t.startswith("#"):
            terms.append(t)
    return terms


def scan(staged: bool, deny_terms: list[str]) -> list[str]:
    problems: list[str] = []
    files = list_files(staged)
    for path in files:
        for rx in FORBIDDEN_PATH_RES:
            if rx.search(path):
                problems.append(f"{path}: 禁止提交的私有/敏感文件类型")
                break
        if path.startswith(SKIP_CONTENT_PREFIXES) or path.endswith(SKIP_CONTENT_SUFFIXES):
            continue
        raw = read_content(path, staged)
        if raw is None or len(raw) > 600_000 or b"\x00" in raw[:4096]:
            continue
        text = raw.decode("utf-8", "ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, rx in SECRET_PATTERNS:
                if rx.search(line):
                    problems.append(f"{path}:{lineno}: 疑似 {label}")
            m = ENV_ASSIGN_RE.match(line)
            if m:
                key, val = m.group(1), m.group(2).split("#", 1)[0].strip()
                if key == "OPSHUB_ADMIN_PASSWORD" and not looks_placeholder(val):
                    problems.append(f"{path}:{lineno}: 疑似真实 OPSHUB_ADMIN_PASSWORD")
                if key == "OPSHUB_VAULT_KEY" and not looks_placeholder(val):
                    problems.append(f"{path}:{lineno}: 疑似真实 OPSHUB_VAULT_KEY")
            for ip_str in IPV4_RE.findall(line):
                try:
                    ip = ipaddress.ip_address(ip_str)
                except ValueError:
                    continue
                if not any(ip in net for net in ALLOWED_IP_NETS):
                    problems.append(f"{path}:{lineno}: 疑似真实公网 IP {ip_str}（模板请用 RFC 5737 文档地址）")
            for term in deny_terms:
                if term.lower() in line.lower():
                    problems.append(f"{path}:{lineno}: 命中私有禁止词（{len(term)} 字符）")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description="OpsHub 公开仓隐私/密钥检查")
    ap.add_argument("--staged", action="store_true", help="只扫描 git 暂存区")
    ap.add_argument("--deny-file", default=None, help="自定义禁止词文件，每行一个词（本地私有文件，不进仓库）")
    args = ap.parse_args()
    deny = load_deny_terms(args.deny_file)
    try:
        problems = scan(args.staged, deny)
    except subprocess.CalledProcessError as e:
        print(f"[privacy] 无法读取 git 索引: {e}", file=sys.stderr)
        return 2
    if problems:
        print(f"[privacy] 发现 {len(problems)} 处风险，已拒绝：", file=sys.stderr)
        for p in problems[:80]:
            print("  - " + p, file=sys.stderr)
        if len(problems) > 80:
            print(f"  ... 其余 {len(problems) - 80} 处省略", file=sys.stderr)
        return 1
    print("[privacy] OK：未发现禁止文件、私钥/Token、真实 IP" + ("或私有禁止词" if deny else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
