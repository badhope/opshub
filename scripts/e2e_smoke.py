#!/usr/bin/env python3
"""Playwright 冒烟（CI 用）：启动本地 OpsHub + 假 docker，桌面/移动端登录并巡检关键页面。"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FAKE_DOCKER = '''#!/bin/sh
cmd="$1"
case "$cmd" in
  ps)
    echo '{"ID":"abc123456789","Image":"nginx:latest","Names":"demo-web","State":"running","Status":"Up 1h","Ports":"80/tcp","Labels":"com.docker.compose.project=demo"}'
    ;;
  stats)
    echo '{"ID":"abc123456789","Name":"demo-web","CPUPerc":"1.2%","MemPerc":"3.4%","MemUsage":"40MiB / 1GiB"}'
    ;;
  images)
    echo '{"ID":"sha256:aaa","Repository":"nginx","Tag":"latest","Digest":"sha256:local","CreatedSince":"2 days ago","Size":"25MB"}'
    ;;
  *)
    echo ok
    ;;
esac
'''


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("SKIP: playwright 未安装")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="opshub-e2e-"))
    fake = tmp / "fakebin"
    fake.mkdir()
    docker = fake / "docker"
    docker.write_text(FAKE_DOCKER, encoding="utf-8")
    docker.chmod(0o755)
    inv = tmp / "inv.yml"
    inv.write_text(
        "site:\n  name: E2E演示\n"
        "servers:\n  - id: demo\n    name: 演示节点\n    host: 127.0.0.1\n    transport: local\n"
        "    tags: [prod]\n    services:\n"
        "      - {id: web, name: 演示网站, health_url: 'http://127.0.0.1:1', public: true}\n",
        encoding="utf-8",
    )
    port = free_port()
    env = dict(os.environ)
    env.update({
        "PATH": f"{fake}:{env.get('PATH', '')}",
        "OPSHUB_DATA": str(tmp / "data"),
        "OPSHUB_INVENTORY": str(inv),
        "OPSHUB_ADMIN_PASSWORD": "e2e-pass-12345",
        "OPSHUB_INSECURE_COOKIE": "1",
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT / "backend"), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(base + "/api/health", timeout=1).read()
                break
            except Exception:
                time.sleep(0.25)
        else:
            print("服务未启动")
            return 1
        errors: list[str] = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            for name, viewport in (("desktop", {"width": 1440, "height": 900}), ("mobile", {"width": 390, "height": 844})):
                ctx = browser.new_context(viewport=viewport)
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(f"{name}:pageerror:{e}"))
                page.goto(base + "/", wait_until="domcontentloaded")
                page.fill("#login-user", "admin")
                page.fill("#login-pass", "e2e-pass-12345")
                page.click("#login-submit")
                if name == "desktop":
                    page.wait_for_selector(".shell", timeout=15000)
                else:
                    page.wait_for_selector("#sidebar", state="attached", timeout=15000)
                page.wait_for_timeout(1000)
                for route in ("#/dashboard", "#/servers", "#/services", "#/incidents", "#/settings", "#/team", "#/toolbox"):
                    page.evaluate(f"location.hash='{route}'")
                    page.wait_for_timeout(900)
                    ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                    if ov > 1:
                        errors.append(f"{name}:{route}:overflow={ov}")
                ctx.close()
            browser.close()
        if errors:
            print("E2E FAIL:", json.dumps(errors, ensure_ascii=False))
            return 1
        print("E2E OK: desktop + mobile login & 7 pages, 0 pageerror, 0 overflow")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())