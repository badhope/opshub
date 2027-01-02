import asyncio
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pyotp
import pytest

import auth
import automation
import collector
import containers
import db
import edge
import diag
import files
import hostmgr
import inventory
import journal
import panel
import cronutil
import metrics
import notify
import schemas
import sshutil
import status
import tasks
import vault
import widgets


def test_password_hash_argon2_only():
    h = auth.hash_password("s3cret-pass")
    assert h.startswith("$argon2id$")
    assert auth.verify_password("s3cret-pass", h)
    assert not auth.verify_password("wrong", h)
    assert not auth.verify_password("", h)
    assert not auth.verify_password("s3cret-pass", "pbkdf2_sha256$1$x$y")
    assert not auth.needs_rehash(h)
    assert not auth.needs_rehash("pbkdf2_sha256$1$x$y")


def test_totp_roundtrip_and_uri():
    secret = auth.new_totp_secret()
    assert len(secret) == 32
    code = pyotp.TOTP(secret).now()
    assert auth.verify_totp(secret, code)
    assert auth.verify_totp(secret, code[:3] + " " + code[3:])
    assert not auth.verify_totp(secret, "000000")
    assert not auth.verify_totp(secret, "abc")
    uri = auth.totp_uri("admin", secret)
    assert uri.startswith("otpauth://totp/OpsHub:admin?")
    assert f"secret={secret}" in uri


def test_metrics_parse():
    out = "\n".join([
        "hostname=edge-1", "os=Debian GNU/Linux 13", "kernel=6.6.0", "cores=4",
        "load1=0.12", "load5=0.20", "load15=0.30", "uptime_s=12345",
        "cpu_pct=12.5", "mem_pct=40.0", "mem_total_kb=4096000", "mem_used_kb=1638400",
        "disk_pct=58", "disk_total_kb=40000000", "disk_used_kb=23200000",
        "unit:system:nginx.service=active", "unit:user:app.service=inactive",
    ])
    data = metrics.parse_metrics(out)
    assert data["hostname"] == "edge-1"
    assert data["cores"] == 4
    assert data["cpu"] == 12.5
    assert data["disk_pct"] == 58.0
    assert data["units"] == [
        {"scope": "system", "name": "nginx.service", "state": "active"},
        {"scope": "user", "name": "app.service", "state": "inactive"},
    ]


def test_valid_unit():
    assert sshutil.valid_unit("nginx.service")
    assert sshutil.valid_unit("app-worker@1.service")
    assert sshutil.valid_unit("worker@1:2.service")
    assert not sshutil.valid_unit("nginx.service; rm -rf /")
    assert not sshutil.valid_unit("")


def test_inventory_normalizes_fields(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n"
        "  - id: a\n"
        "    name: A\n"
        "    host: 203.0.113.5\n"
        "    port: '2222'\n"
        "    ssh_port: '2222'\n"
        "    services:\n"
        "      - id: s1\n"
        "        name: S1\n"
        "        unit: s1.service\n"
        "        health_url: https://example.com/health\n"
        "        expect_status: '204'\n"
        "      - id: s2\n"
        "        name: S2\n"
        "        expect_status: [200, '301']\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    s = inv.server("a")
    assert s["port"] == 2222
    assert s["ssh_port"] == 2222
    assert s["services"][0]["expect_status"] == [204]
    assert s["services"][1]["expect_status"] == [200, 301]
    units = inv.all_units(s)
    assert any(u["name"] == "s1.service" and u["service_id"] == "s1" for u in units)


@pytest.fixture()
def fresh_db():
    db.init_db()
    yield


def test_vault_roundtrip_and_masking(fresh_db):
    item_id = vault.upsert({"category": "测试", "title": "demo", "username": "alice", "password": "p@ss!", "url": "https://example.com"})
    items = vault.list_items()
    row = next(x for x in items if x["id"] == item_id)
    assert row["has_username"] and row["has_password"]
    assert "password" not in row and "username" not in row
    full = vault.reveal(item_id)
    assert full["username"] == "alice" and full["password"] == "p@ss!"


def test_vault_crud_keeps_secret_on_blank_update(fresh_db):
    vid = vault.create_item({"category": "CRUD测试", "title": "demo", "username": "alice",
                             "password": "p@ss!", "url": "https://example.com", "note": "n1"})
    with pytest.raises(ValueError):
        vault.create_item({"category": "CRUD测试", "title": "demo"})
    assert vault.update_item(vid, {"title": "demo2", "category": "CRUD测试", "username": "",
                                   "password": "", "url": "https://new.example.com", "note": "n2"}) is True
    full = vault.reveal(vid)
    assert full["username"] == "alice" and full["password"] == "p@ss!"
    assert full["url"] == "https://new.example.com" and full["note"] == "n2"
    assert vault.update_item(vid, {"title": "demo2", "username": "bob", "password": "new-pass"}) is True
    full = vault.reveal(vid)
    assert full["username"] == "bob" and full["password"] == "new-pass"
    other = vault.create_item({"category": "CRUD测试", "title": "other"})
    with pytest.raises(ValueError):
        vault.update_item(other, {"title": "demo2"})
    assert vault.delete_item(vid) is True
    assert vault.reveal(vid) is None
    assert vault.delete_item(999999) is False


def test_backup_db_once_per_day(fresh_db, tmp_path):
    db.ex("INSERT INTO kv(key, value) VALUES(?, ?)", ("backup-test", "1"))
    first = db.backup_db()
    assert first and str(db.DATA_DIR) in first
    assert db.backup_db() is None
    con = sqlite3.connect(first)
    assert con.execute("SELECT value FROM kv WHERE key='backup-test'").fetchone()[0] == "1"
    con.close()


def test_pwa_assets():
    root = Path(__file__).resolve().parents[1] / "static"
    manifest = json.loads((root / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    for icon in manifest["icons"]:
        path = root / icon["src"].replace("/static/", "")
        assert path.exists() and path.stat().st_size > 100
    sw = (root / "sw.js").read_text(encoding="utf-8")
    assert "addEventListener('fetch'" in sw
    assert "opshub-shell-" in sw
    for asset in (
        "vendor/postprocessing/EffectComposer.js", "vendor/postprocessing/RenderPass.js",
        "vendor/postprocessing/UnrealBloomPass.js", "vendor/postprocessing/AlphaBloomOutputPass.js",
        "vendor/postprocessing/shaders/CopyShader.js",
    ):
        assert (root / asset).is_file(), asset
        assert asset in sw, asset


def test_example_inventory_loads():
    example = Path(__file__).resolve().parents[1] / "config" / "inventory.example.yml"
    inv = inventory.Inventory(example)
    ids = [s["id"] for s in inv.servers()]
    assert ids == ["edge", "app-1", "worker", "tunneled"]
    assert inv.server("worker")["short"] == ""
    assert inv.server("edge")["short"] == "ED"
    assert inv.cert_hosts() == ["app.example.com", "status.example.com"]
    assert len(inv.services()) == 4
    assert [n["id"] for n in inv.data["notifications"]] == ["ops-webhook"]


def test_inventory_bad_reload_keeps_previous(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text("servers:\n  - id: a\n    name: A\n    host: 203.0.113.5\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    assert inv.server("a")["transport"] == "ssh"
    p.write_text("servers: [broken", encoding="utf-8")
    st = p.stat()
    os.utime(p, (st.st_atime, st.st_mtime + 10))
    inv.maybe_reload()
    assert inv.server("a")["id"] == "a"


def test_inventory_rejects_bad_transport(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n  - id: a\n    name: A\n    host: 203.0.113.5\n    transport: telnet\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        inventory.Inventory(p)


def test_version_consistency():
    root = Path(__file__).resolve().parents[1]
    backend = (root / "backend" / "app.py").read_text(encoding="utf-8")
    version = re.search(r'^VERSION = "([0-9.]+)"', backend, re.M).group(1)
    index = (root / "static" / "index.html").read_text(encoding="utf-8")
    sw = (root / "static" / "sw.js").read_text(encoding="utf-8")
    manifest = (root / "android" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert f"app.js?v={version}" in index and f"app.css?v={version}" in index
    assert f"opshub-shell-v{version}" in sw and f"app.js?v={version}" in sw
    assert f'android:versionName="{version}"' in manifest
    major, minor, patch = (int(x) for x in version.split("."))
    assert f'android:versionCode="{major * 10000 + minor * 100 + patch:05d}"' in manifest


def test_inventory_validation_rejects_duplicates_and_bad_unit(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n  - id: a\n    host: 203.0.113.5\n  - id: a\n    host: 203.0.113.6\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="重复"):
        inventory.Inventory(p)
    p.write_text("servers:\n  - id: a\n    host: 203.0.113.5\n    units: [bad unit; rm]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="非法 systemd 单元名"):
        inventory.Inventory(p)
    p.write_text("servers:\n  - id: a\n    host: 203.0.113.5\n    quick_commands: [{}]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="quick_commands"):
        inventory.Inventory(p)


def test_db_wal_persists_after_init(fresh_db):
    con = db.connect()
    try:
        assert con.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    finally:
        con.close()


def test_files_local_browse_preview_download(tmp_path):
    (tmp_path / "b.txt").write_text("hello 文件\n", encoding="utf-8")
    (tmp_path / "a_dir").mkdir()
    (tmp_path / "bin.dat").write_bytes(b"\x00\x01\x02")
    os.symlink(tmp_path / "b.txt", tmp_path / "link.txt")
    srv = {"transport": "local"}
    res = asyncio.run(files.list_dir(srv, str(tmp_path)))
    names = [e["name"] for e in res["entries"]]
    assert names[0] == "a_dir" and "b.txt" in names and "link.txt" in names
    assert res["entries"][names.index("link.txt")]["is_link"] is True
    pv = asyncio.run(files.preview_file(srv, str(tmp_path / "b.txt")))
    assert pv["binary"] is False and "hello 文件" in pv["content"] and pv["name"] == "b.txt"
    py = tmp_path / "sample.py"
    py.write_text("def hi():\n    return '<script>alert(1)</script>'\n", encoding="utf-8")
    hp = asyncio.run(files.preview_file(srv, str(py)))
    assert hp["syntax"] and "<span" in hp["highlighted"]
    assert "<script>" not in hp["highlighted"] and "&lt;script&gt;" in hp["highlighted"]
    bv = asyncio.run(files.preview_file(srv, str(tmp_path / "bin.dat")))
    assert bv["binary"] is True
    name, data = asyncio.run(files.download_file(srv, str(tmp_path / "b.txt")))
    assert name == "b.txt" and "hello".encode() in data
    with pytest.raises(files.FileError) as err:
        asyncio.run(files.list_dir(srv, str(tmp_path / "missing")))
    assert err.value.status == 404
    big = tmp_path / "big.bin"
    big.write_bytes(b"x" * (files.MAX_DOWNLOAD + 1))
    with pytest.raises(files.FileError) as err2:
        asyncio.run(files.download_file(srv, str(big)))
    assert err2.value.status == 413
    assert files.normalize_path("/../etc//passwd") == "/etc/passwd"
    assert files.normalize_path("etc/hosts") == "/etc/hosts"


def test_notify_filters_and_send_webhook():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    inv_data = {"notifications": [
        {"id": "a", "url": "http://127.0.0.1:1/x", "events": ["server_down"], "enabled": True},
        {"id": "b", "url": "http://127.0.0.1:1/y", "events": [], "enabled": False},
    ]}
    hooks = notify.matching_hooks(inv_data, "server_down")
    assert [h["id"] for h in hooks] == ["a"]
    assert notify.matching_hooks(inv_data, "service_down") == []
    payload = notify.build_payload("站点", {"ts": 1, "level": "critical", "kind": "server_down",
                                          "message": "m", "server_id": "x", "service_key": None})
    got = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            got["body"] = json.loads(self.rfile.read(length))
            got["auth"] = self.headers.get("Authorization")
            got["path"] = self.path
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{httpd.server_port}/hook"

        async def go():
            import httpx
            async with httpx.AsyncClient() as client:
                return await notify.send_webhook(client, {"id": "a", "url": url,
                                                          "headers": {"Authorization": "Bearer test"}}, payload)

        assert asyncio.run(go()) is True
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert got["body"] == payload and got["auth"] == "Bearer test" and got["path"] == "/hook"


def test_containers_parse_and_stats():
    out = (
        '{"ID":"abc123def456","Names":"web","Image":"nginx:latest","State":"running","Status":"Up 2 hours","Ports":"0.0.0.0:80->80/tcp"}\n'
        '{"ID":"ddd444eee555","Names":"db","Image":"postgres:16","State":"exited","Status":"Exited (0) 3 hours ago","Ports":""}\n'
    )
    items = containers.parse_ps_output(out)
    assert [c["name"] for c in items] == ["web", "db"]
    assert items[0]["state"] == "running" and items[0]["ports"].endswith("80/tcp")
    stats = containers.parse_stats_output(
        '{"ID":"abc123def456","Name":"web","CPUPerc":"1.25%","MemPerc":"3.5%","MemUsage":"50MiB / 1GiB"}\n'
    )
    containers.merge_stats(items, stats)
    assert items[0]["cpu"] == 1.25 and items[0]["mem_pct"] == 3.5
    assert items[0]["mem_usage"] == "50MiB / 1GiB" and items[1]["cpu"] is None
    assert containers.valid_ref("abc123def456")
    assert not containers.valid_ref("../etc")
    assert not containers.valid_ref("bad id")
    assert not containers.valid_ref("")


def test_containers_commands_and_missing_docker(monkeypatch):
    calls = []

    async def fake(server, script, timeout=25.0):
        calls.append(script)
        if "ps -a" in script:
            return sshutil.RunResult(0, '{"ID":"aaa111bbb222","Names":"web","Image":"nginx","State":"running","Status":"Up","Ports":"80/tcp"}\n', "", 5)
        if "stats" in script:
            return sshutil.RunResult(0, '{"ID":"aaa111bbb222","CPUPerc":"0.5%","MemPerc":"1.2%","MemUsage":"10MiB / 1GiB"}\n', "", 5)
        if "logs" in script:
            return sshutil.RunResult(0, "\x1b[31mline1\x1b[0m\nline2\n", "", 4)
        return sshutil.RunResult(0, "aaa111bbb222\n", "", 5)

    monkeypatch.setattr(containers.sshutil, "run_script", fake)
    res = asyncio.run(containers.list_containers({"transport": "local"}))
    assert res["available"] is True
    assert res["counts"] == {"total": 1, "running": 1, "stopped": 0}
    assert res["containers"][0]["cpu"] == 0.5
    assert calls[0].startswith("docker ps -a --format")
    out = asyncio.run(containers.container_action({"transport": "local"}, "aaa111bbb222", "restart"))
    assert out["ok"] is True and "docker restart aaa111bbb222" in calls[-1]
    logs = asyncio.run(containers.container_logs({"transport": "local"}, "aaa111bbb222", tail=999))
    assert logs["tail"] == 500 and "line1" in logs["text"] and "\x1b[31m" in logs["text"]
    with pytest.raises(containers.ContainerError) as err:
        asyncio.run(containers.container_action({}, "bad id", "restart"))
    assert err.value.status == 400
    with pytest.raises(containers.ContainerError) as err2:
        asyncio.run(containers.container_action({}, "abc123def456", "rm"))
    assert err2.value.status == 400

    async def no_docker(server, script, timeout=25.0):
        return sshutil.RunResult(127, "", "bash: line 1: docker: command not found", 2)

    monkeypatch.setattr(containers.sshutil, "run_script", no_docker)
    empty = asyncio.run(containers.list_containers({}))
    assert empty["available"] is False and "未安装" in empty["reason"]


def test_diag_parsers():
    ports_out = (
        'udp UNCONN 0 0 127.0.0.1:323 0.0.0.0:*\n'
        'tcp LISTEN 0 4096 127.0.0.1:18081 0.0.0.0:* users:(("gost",pid=365,fd=3))\n'
        'tcp LISTEN 0 511 [::1]:8080 [::]:* users:(("nginx",pid=42,fd=6))\n'
    )
    ports, truncated = diag.parse_ports(ports_out)
    assert not truncated and len(ports) == 3
    gost = next(x for x in ports if x["port"] == 18081)
    assert gost["process"] == "gost" and gost["pid"] == 365 and gost["state"] == "LISTEN"
    v6 = next(x for x in ports if x["port"] == 8080)
    assert v6["host"] == "::1" and v6["process"] == "nginx"
    net_ports, _ = diag.parse_ports("tcp 0 0 0.0.0.0:22 0.0.0.0:* LISTEN 123/sshd\n")
    assert net_ports[0]["port"] == 22 and net_ports[0]["state"] == "LISTEN"
    assert net_ports[0]["pid"] == 123 and net_ports[0]["process"] == "sshd"
    procs = diag.parse_processes(" 386 99 user 13.1 0.6 52548 chrome /opt/chrome --flag\n12 1 root 0.0 0.1 1000 sshd /usr/sbin/sshd -D\n")
    assert procs[0]["pid"] == 386 and procs[0]["comm"] == "chrome" and procs[0]["cpu"] == 13.1
    assert procs[1]["args"] == "/usr/sbin/sshd -D" and procs[1]["rss_kb"] == 1000
    disks = diag.parse_disks("Filesystem Size Used Avail Use% Mounted on\n/dev/sda1 40G 12G 28G 30% /\ntmpfs 64M 0 64M 0% /dev\n")
    assert disks[0]["mount"] == "/" and disks[0]["use_pct"] == 30
    assert disks[1]["mount"] == "/dev"


def test_diag_inspect_and_errors(monkeypatch):
    out = "__PORTS__\ntcp LISTEN 0 1 127.0.0.1:22 0.0.0.0:* users:((\"sshd\",pid=7,fd=3))\n__PROCS__\n7 1 root 0.1 0.2 2048 sshd /usr/sbin/sshd\n__DISKS__\nFilesystem Size Used Avail Use% Mounted on\n/dev/vda1 20G 5G 15G 25% /\n"

    async def fake(server, script, timeout=25.0):
        return sshutil.RunResult(0, out, "", 8)

    monkeypatch.setattr(diag.sshutil, "run_script", fake)
    res = asyncio.run(diag.inspect({"transport": "local"}))
    assert res["ports"][0]["port"] == 22 and res["processes"][0]["comm"] == "sshd"
    assert res["disks"][0]["use_pct"] == 25

    async def timeout(server, script, timeout=25.0):
        return sshutil.RunResult(-1, "", "timeout", 15000, True)

    monkeypatch.setattr(diag.sshutil, "run_script", timeout)
    with pytest.raises(diag.DiagError) as err:
        asyncio.run(diag.inspect({}))
    assert err.value.status == 504

    async def down(server, script, timeout=25.0):
        return sshutil.RunResult(255, "", "ConnectionRefusedError: refused", 5)

    monkeypatch.setattr(diag.sshutil, "run_script", down)
    with pytest.raises(diag.DiagError) as err2:
        asyncio.run(diag.inspect({}))
    assert err2.value.status == 502 and "ConnectionRefusedError" in err2.value.detail


def test_notify_describe_and_test_webhook():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    desc = notify.describe_hooks({"notifications": [{
        "id": "ops", "url": "https://user:pass@hooks.example.com/hook?token=SECRET",
        "events": ["server_down"], "headers": {"Authorization": "Bearer x"}, "enabled": True,
    }]})
    assert desc[0]["id"] == "ops" and desc[0]["has_headers"] is True and desc[0]["events"] == ["server_down"]
    assert desc[0]["target"] == "https://hooks.example.com/hook?…"
    assert "SECRET" not in json.dumps(desc) and "user:pass" not in json.dumps(desc)
    got = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            got["body"] = json.loads(self.rfile.read(n))
            got["auth"] = self.headers.get("Authorization")
            if self.path == "/fail":
                self.send_response(500)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{httpd.server_port}"
        ok, detail = asyncio.run(notify.test_webhook({"id": "a", "url": base + "/ok", "headers": {"Authorization": "Bearer test"}}, "站点"))
        assert ok is True and detail == "HTTP 200"
        assert got["body"]["event"]["kind"] == "test" and got["auth"] == "Bearer test"
        ok2, detail2 = asyncio.run(notify.test_webhook({"id": "b", "url": base + "/fail"}, "站点"))
        assert ok2 is False and "500" in detail2
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_request_schemas_validate():
    assert schemas.LoginIn.model_validate({"remember": True}).remember is True
    with pytest.raises(Exception):
        schemas.LoginIn.model_validate({"remember": "yes"})
    with pytest.raises(Exception):
        schemas.QuickRunIn.model_validate({"index": True})
    with pytest.raises(Exception):
        schemas.ContainerActionIn.model_validate({"action": "kill"})
    with pytest.raises(Exception):
        schemas.UnitActionIn.model_validate({"unit": "x.service", "scope": "bad", "action": "restart"})
    v = schemas.VaultIn.model_validate({"title": "demo", "username": "alice"})
    assert v.model_dump(exclude_unset=True) == {"title": "demo", "username": "alice"}


def test_inventory_service_and_notification_errors(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n"
        "  - id: a\n"
        "    host: 203.0.113.5\n"
        "    services:\n"
        "      - id: s1\n"
        "        name: S1\n"
        "      - id: s1\n"
        "        name: S2\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="service id 重复"):
        inventory.Inventory(p)
    p.write_text("notifications:\n  - id: h1\n    url: ftp://x\n    events: [server_down]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="http"):
        inventory.Inventory(p)


def test_inventory_alert_rules_and_service_extras(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n"
        "  - id: a\n"
        "    host: 203.0.113.5\n"
        "    services:\n"
        "      - id: s1\n"
        "        name: S1\n"
        "        health_url: https://app.example.com/health\n"
        "        public: true\n"
        "        retries: 2\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    svc = inv.server("a")["services"][0]
    assert svc["public"] is True and svc["retries"] == 2
    assert [r["id"] for r in inv.alert_rules()] == ["disk-critical", "cpu-high", "mem-high", "disk-high", "load1-high", "swap-high", "temp-high", "smart-failed", "zfs-degraded"]
    p.write_text("alerts: []\nservers:\n  - id: a\n    host: 203.0.113.5\n", encoding="utf-8")
    assert inventory.Inventory(p).alert_rules() == []
    p.write_text(
        "alerts:\n"
        "  - id: custom\n    metric: disk_pct\n    threshold: 80\n    sustain: 30\n    level: warning\n    servers: a\n"
        "servers:\n  - id: a\n    host: 203.0.113.5\n",
        encoding="utf-8",
    )
    rules = inventory.Inventory(p).alert_rules()
    assert rules[0]["servers"] == ["a"] and rules[0]["threshold"] == 80 and rules[0]["sustain"] == 30
    p.write_text("alerts:\n  - id: bad\n    metric: nope\n    threshold: 10\n", encoding="utf-8")
    with pytest.raises(ValueError, match="alerts"):
        inventory.Inventory(p)
    p.write_text("alerts:\n  - id: x\n    metric: cpu\n    threshold: 1\n  - id: x\n    metric: cpu\n    threshold: 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="alerts id 重复"):
        inventory.Inventory(p)


def test_notification_provider_payloads_and_url_case(tmp_path):
    p = tmp_path / "inv.yml"
    url = "https://open.feishu.cn/open-apis/bot/v2/hook/AbC123"
    p.write_text(
        "notifications:\n"
        f"  - id: fei\n    type: feishu\n    url: {url}\n"
        "  - id: wecom\n    type: wecom\n    url: https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=k\n"
        "  - id: ding\n    type: dingtalk\n    url: https://oapi.dingtalk.com/robot/send?access_token=t\n"
        "  - id: generic\n    url: https://hooks.example.com/opshub\n"
        "servers:\n  - id: a\n    host: 203.0.113.5\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    hooks = {h["id"]: h for h in inv.data["notifications"]}
    assert hooks["fei"]["url"] == url
    desc = {h["id"]: h for h in notify.describe_hooks(inv.data)}
    assert desc["fei"]["type"] == "feishu" and desc["fei"]["type_label"] == "飞书机器人"
    assert "AbC123" not in desc["fei"]["target"] and desc["fei"]["target"].startswith("https://open.feishu.cn/open-apis/bot/…")
    assert "?…" in desc["wecom"]["target"] and "key=k" not in desc["wecom"]["target"]
    payload = notify.build_payload("Demo", {"ts": 1700000000, "level": "critical", "kind": "resource_alert",
                                            "message": "CPU 过高", "server_id": "a", "service_key": None})
    fei = notify.format_payload(hooks["fei"], payload)
    assert fei["msg_type"] == "text" and "CPU 过高" in fei["content"]["text"] and "Demo" in fei["content"]["text"]
    wecom = notify.format_payload(hooks["wecom"], payload)
    assert wecom["msgtype"] == "text" and "CPU 过高" in wecom["text"]["content"]
    ding = notify.format_payload(hooks["ding"], payload)
    assert ding["msgtype"] == "markdown" and "### [CRITICAL] CPU 过高" in ding["markdown"]["text"]
    generic = notify.format_payload(hooks["generic"], payload)
    assert generic == payload


def test_journal_params_script_and_filtering():
    with pytest.raises(journal.JournalError):
        journal.normalize_params(unit="nginx.service; rm -rf /")
    with pytest.raises(journal.JournalError):
        journal.normalize_params(since="30d")
    unit, lines, since, grep = journal.normalize_params("nginx.service", 9999, "6h", "error")
    assert unit == "nginx.service" and lines == 500 and since == "6h" and grep == "error"
    script = journal.build_journal_script({"sudo": True}, "nginx.service", 200, "1h")
    assert "journalctl" in script and "--unit nginx.service" in script and "--since '1 hour ago'" in script
    assert "sudo -n" in script
    rows = journal.filter_lines("2026 A Error one\n2026 b info\n2026 c ERROR two\n2026 d error three", "error", 2)
    assert rows == ["2026 c ERROR two", "2026 d error three"]
    tiny, cut = journal.clip_bytes("a" * 100, 10)
    assert cut and len(tiny) == 10


def test_status_heartbeats_and_public_payload(fresh_db):
    now = 1_800_000_000
    bucket = (now // status.BUCKET_SEC) * status.BUCKET_SEC
    db.ex("INSERT INTO service_checks(service_key, ts, ok, status_code, latency_ms, detail) VALUES(?,?,?,?,?,?)",
          ("srv/web", bucket, 1, 200, 12, "HTTP 200"))
    db.ex("INSERT INTO service_checks(service_key, ts, ok, status_code, latency_ms, detail) VALUES(?,?,?,?,?,?)",
          ("srv/web", bucket + 30, 0, 502, 18, "HTTP 502"))
    db.ex("INSERT INTO service_checks(service_key, ts, ok, status_code, latency_ms, detail) VALUES(?,?,?,?,?,?)",
          ("srv/private", bucket, 0, 500, 25, "secret detail"))
    hb = status.heartbeats("srv/web", now)
    assert len(hb) == 48 and hb[-1]["ok_rate"] == 50.0 and hb[-2]["total"] == 0
    st = status.service_stats("srv/web", now)
    assert st["uptime_24h"] == 50.0 and st["checks_24h"] == 2

    class FakeInv:
        data = {"site": {"name": "Demo"}}
        def services(self):
            return [
                ({"id": "srv"}, {"id": "web", "name": "Web", "desc": "Public web", "public": True,
                                 "health_url": "http://127.0.0.1:17800/health", "link": "https://app.example.com"}),
                ({"id": "srv"}, {"id": "private", "name": "Hidden", "public": False,
                                 "health_url": "http://127.0.0.1:17800/private"}),
            ]
        @staticmethod
        def service_key(sid, svc_id): return f"{sid}/{svc_id}"
    class FakeColl:
        health = {"srv/web": {"ok": False, "status_code": 502, "latency_ms": 18, "detail": "ConnectError secret", "ts": now},
                  "srv/private": {"ok": True}}
    pub = status.build_public_status(FakeInv(), FakeColl())
    assert pub["site"]["name"] == "Demo" and pub["summary"] == {"total": 1, "ok": 0, "bad": 1, "status": "down", "maintenance": 0}
    only = pub["services"][0]
    assert only["name"] == "Web" and "127.0.0.1" not in json.dumps(only) and "ConnectError" not in json.dumps(only)
    assert "health_url" not in only and only["link"] == "https://app.example.com"


def test_collector_debounce_and_resource_alerts(tmp_path, fresh_db):
    p = tmp_path / "inv.yml"
    p.write_text(
        "alerts:\n"
        "  - id: cpu-test\n    metric: cpu\n    threshold: 80\n    sustain: 60\n    level: critical\n    servers: ['*']\n"
        "servers:\n  - id: srv\n    name: 测试机\n    host: 203.0.113.9\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    server = inv.server("srv")
    # 服务器采集：连续 2 次失败才离线，连续 2 次成功才恢复
    col._record_failure(server, "采集超时")
    assert col.online.get("srv") is None
    col._record_failure(server, "采集超时")
    assert col.online["srv"] is False
    assert db.q1("SELECT COUNT(*) AS c FROM events WHERE kind='server_down'")["c"] == 1
    assert db.q1("SELECT COUNT(*) AS c FROM incidents WHERE kind='server' AND resolved_ts IS NULL")["c"] == 1
    col._record_success(server)
    assert col.online["srv"] is False
    col._record_success(server)
    assert col.online["srv"] is True
    assert db.q1("SELECT COUNT(*) AS c FROM events WHERE kind='server_up'")["c"] == 1
    assert db.q1("SELECT COUNT(*) AS c FROM incidents WHERE kind='server' AND resolved_ts IS NULL")["c"] == 0
    # 资源阈值：未达持续时长不告警，达到后告警，回落恢复
    data = {"cpu": 91.5}
    col.evaluate_alerts(server, data)
    assert db.q1("SELECT COUNT(*) AS c FROM events WHERE kind='resource_alert'")["c"] == 0
    st = col.alert_states[("cpu-test", "srv")]
    assert st["above_since"] is not None and not st["active"]
    st["above_since"] -= 61
    col.evaluate_alerts(server, data)
    row = db.q1("SELECT * FROM events WHERE kind='resource_alert' ORDER BY id DESC LIMIT 1")
    assert row and "资源告警：测试机" in row["message"] and row["level"] == "critical"
    col.evaluate_alerts(server, {"cpu": 20.0})
    row2 = db.q1("SELECT * FROM events WHERE kind='resource_recovered' ORDER BY id DESC LIMIT 1")
    assert row2 and "资源恢复：测试机" in row2["message"]
    saved = db.q1("SELECT active FROM alert_state WHERE rule_id='cpu-test' AND server_id='srv'")
    assert saved["active"] == 0
    inc = db.q1("SELECT * FROM incidents WHERE kind='resource' ORDER BY id DESC LIMIT 1")
    assert inc and inc["resolved_ts"] is not None and inc["peak_value"] == 91.5 and inc["threshold"] == 80.0
    assert db.incident_list(kind="resource")[0]["rule_id"] == "cpu-test"


def test_inventory_v118_maintenance_quiet_providers_tasks(tmp_path):
    p = tmp_path / "inv.yml"
    now = int(datetime(2026, 12, 30, 23, 30).timestamp())  # 周三 23:30 本地时间
    p.write_text(
        "site: {name: Demo}\n"
        "servers:\n"
        "  - id: a\n    host: 203.0.113.5\n    quick_commands:\n      - {label: echo, cmd: echo ok}\n"
        "    services:\n"
        "      - {id: web, name: Web, link: https://a.example.com, group: 业务, icon: globe, order: 5, tags: [核心, web], public: true}\n"
        "      - {id: api, name: API, link: https://api.example.com, group: 业务, order: 1}\n"
        "  - id: b\n    host: 203.0.113.6\n"
        "maintenance:\n"
        "  - id: night\n    name: 夜间维护\n    daily_start: '23:00'\n    daily_end: '07:00'\n    servers: [a]\n    kinds: [service_down, server_down]\n"
        "  - id: oneoff\n    name: 单次升级\n    start: '2026-12-30T10:00:00'\n    end: '2026-12-30T12:00:00'\n    public: false\n"
        "quiet_hours:\n  enabled: true\n  start: '23:00'\n  end: '07:00'\n  levels: [warning, info]\n"
        "tasks:\n"
        "  - {id: t-echo, name: 回显, type: quick, server_id: a, index: 0, interval_minutes: 30}\n"
        "notifications:\n"
        "  - {id: mail, type: email, smtp_host: smtp.example.com, smtp_to: [ops@example.com]}\n"
        "  - {id: tg, type: telegram, token: tg-token, chat_id: '123456'}\n"
        "  - {id: bark, type: bark, token: bark-key}\n"
        "  - {id: sc, type: serverchan, token: sct-key}\n"
        "  - {id: pp, type: pushplus, token: pp-token}\n"
        "  - {id: ntfy, type: ntfy, api_base: https://ntfy.example.com, topic: opshub}\n"
        "  - {id: ding, type: dingtalk, url: 'https://oapi.dingtalk.com/robot/send?access_token=t', secret: SECabc}\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    svcs = {s["id"]: s for s in inv.server("a")["services"]}
    assert svcs["web"]["group"] == "业务" and svcs["web"]["icon"] == "globe" and svcs["web"]["order"] == 5
    assert svcs["web"]["tags"] == ["核心", "web"] and svcs["web"]["public"] is True
    assert inventory.daily_window_hit(now, "23:00", "07:00")
    assert inventory.daily_window_hit(now + 3600, "23:00", "07:00")  # 00:30 跨午夜
    assert not inventory.daily_window_hit(now + 12 * 3600, "23:00", "07:00")
    assert inv.active_maintenance(now, "a", "a/web", "service_down")
    assert not inv.active_maintenance(now, "b", None, "server_down")
    assert not inv.active_maintenance(now, "a", "a/web", "service_up")
    assert inv.quiet_hours_active(now, "warning") is True
    assert inv.quiet_hours_active(now, "critical") is False
    st = inv.maintenance_status(now)
    assert {w["id"]: w["active"] for w in st}["night"] is True
    assert len(inv.task_rules()) == 1 and inv.task("t-echo")["index"] == 0
    hooks = {h["id"]: h for h in notify.describe_hooks(inv.data)}
    assert hooks["mail"]["type_label"] == "邮件 SMTP" and "smtp://smtp.example.com:465" in hooks["mail"]["target"]
    assert hooks["tg"]["target"].startswith("telegram://bot…") and "123456" not in hooks["tg"]["target"]
    assert "bark-key" not in hooks["bark"]["target"] and "sct-key" not in hooks["sc"]["target"] and "pp-token" not in hooks["pp"]["target"]
    raw = {h["id"]: h for h in inv.data["notifications"]}
    assert notify.format_payload(raw["tg"], notify.build_payload("Demo", {"ts": 1, "level": "info", "kind": "test", "message": "hi"}))["chat_id"] == "123456"
    bark = notify.format_payload(raw["bark"], notify.build_payload("Demo", {"ts": 1, "level": "info", "kind": "test", "message": "hi"}))
    assert bark["title"].endswith("hi") and bark["group"] == "OpsHub"
    assert "token" in notify.format_payload(raw["pp"], notify.build_payload("Demo", {"ts": 1, "level": "info", "kind": "test", "message": "hi"}))
    assert "sign=" in notify._dingtalk_url(raw["ding"]) and "timestamp=" in notify._dingtalk_url(raw["ding"])
    # 邮件目标校验
    p.write_text("notifications:\n  - {id: mail, type: email, smtp_host: smtp.example.com}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="smtp_to"):
        inventory.Inventory(p)
    p.write_text("maintenance:\n  - {id: bad, daily_start: '25:00', daily_end: '07:00'}\nservers: []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="maintenance"):
        inventory.Inventory(p)
    p.write_text("tasks:\n  - {id: t, type: quick, server_id: a, index: 0}\nservers:\n  - id: a\n    host: 203.0.113.5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="tasks"):
        inventory.Inventory(p)


def test_notify_email_smtp_and_more_payloads(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            sent["host"], sent["port"] = host, port
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, user, password): sent["auth"] = (user, password)
        def send_message(self, msg):
            sent["subject"] = msg["Subject"]
            sent["to"] = msg["To"]
            sent["body"] = msg.get_content()

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    hook = {"type": "email", "smtp_host": "smtp.example.com", "smtp_port": 465, "smtp_secure": "ssl",
            "smtp_user": "u@example.com", "smtp_pass": "secret-pass", "smtp_to": ["ops@example.com"], "subject_prefix": "[OpsHub]"}
    ok, detail = notify.send_email(hook, notify.build_payload("Demo", {"ts": 1700000000, "level": "critical", "kind": "server_down", "message": "服务器离线"}))
    assert ok and "已投递" in detail and sent["port"] == 465
    assert sent["subject"].startswith("[OpsHub] [CRITICAL] 服务器离线") and "ops@example.com" in sent["to"] and "Demo" in sent["body"]
    assert "secret-pass" not in json.dumps(notify.describe_hooks({"notifications": [dict(hook, id="mail")]}))


def test_db_rollup_incidents_and_metrics_points(fresh_db):
    import time
    day0 = (1800000000 // 86400) * 86400
    hour = day0 + 3600
    now = day0 + 7200
    for i, cpu in enumerate((10.0, 30.0)):
        db.ex("INSERT INTO metrics(server_id, ts, cpu, mem_pct, disk_pct, load1, uptime_s, latency_ms) VALUES(?,?,?,?,?,?,?,?)",
              ("s1", hour + 10 + i * 20, cpu, 40.0, 50.0, 1.0, 100, 20))
    db.ex("INSERT INTO metrics(server_id, ts, cpu, mem_pct, disk_pct, load1, uptime_s, latency_ms) VALUES(?,?,?,?,?,?,?,?)",
          ("s1", hour - 3600 + 10, 99.0, 40.0, 50.0, 1.0, 100, 30))
    res = db.rollup_metrics(now)
    assert res["hourly"] >= 2 and res["daily"] >= 1
    hr = {r["ts"]: r for r in db.q("SELECT * FROM metrics_rollup WHERE server_id='s1' AND bucket='hour'")}
    assert hr[hour]["samples"] == 2 and hr[hour]["cpu"] == 20.0
    day = db.q1("SELECT * FROM metrics_rollup WHERE server_id='s1' AND bucket='day' AND ts=?", (day0,))
    assert day["samples"] == 3 and abs(day["cpu"] - (99 + 20 * 2) / 3) < 0.01
    raw_pts = db.metrics_points("s1", 1, now=now)
    assert raw_pts["source"] == "raw" and len(raw_pts["points"]) == 2
    hp = db.metrics_points("s1", 100, now=now)
    assert hp["source"] == "hour" and len(hp["points"]) >= 1 and hp["points"][0]["samples"] >= 1
    dp = db.metrics_points("s1", 5000, now=now)
    assert dp["source"] == "day"
    # 旧原始数据：先降采样再清理，小时/天聚合保留
    old = int(time.time()) - 20 * 86400
    db.ex("INSERT INTO metrics(server_id, ts, cpu, mem_pct, disk_pct, load1) VALUES(?,?,?,?,?,?)", ("s2", old, 12.0, 20.0, 30.0, 0.5))
    db.cleanup_old()
    assert db.q1("SELECT COUNT(*) AS c FROM metrics WHERE server_id='s2'")["c"] == 0
    assert db.q1("SELECT COUNT(*) AS c FROM metrics_rollup WHERE server_id='s2' AND bucket='day'")["c"] == 1
    # 告警历史闭环
    iid = db.incident_open("resource", "resource:cpu:s1", "s1 CPU 过高", "critical", server_id="s1", rule_id="cpu", threshold=90, unit="%", value=92, ts=100)
    db.incident_open("resource", "resource:cpu:s1", "s1 CPU 过高", "critical", server_id="s1", rule_id="cpu", threshold=90, unit="%", value=97, ts=110)
    row = db.q1("SELECT * FROM incidents WHERE id=?", (iid,))
    assert row["peak_value"] == 97 and row["last_value"] == 97 and row["last_ts"] == 110
    assert db.incident_summary()["active"] == 1
    assert db.incident_resolve("resource:cpu:s1", ts=200, detail="恢复") == 1
    assert db.incident_summary()["active"] == 0 and db.incident_list(active_only=True) == []
    assert db.q1("SELECT resolved_ts FROM incidents WHERE id=?", (iid,))["resolved_ts"] == 200


def test_containers_stacks_inspect_and_exec(monkeypatch):
    lines = "\n".join([
        json.dumps({"ID": "aaa111", "Names": "proj-web-1", "Image": "nginx:alpine", "State": "running", "Status": "Up 2h", "Labels": "com.docker.compose.project=proj,com.docker.compose.service=web"}),
        json.dumps({"ID": "bbb222", "Names": "proj-db-1", "Image": "postgres:16", "State": "exited", "Status": "Exited (1)", "Labels": "com.docker.compose.project=proj,com.docker.compose.service=db"}),
        json.dumps({"ID": "ccc333", "Names": "lonely", "Image": "alpine", "State": "running", "Status": "Up", "Labels": ""}),
    ])
    items = containers.parse_ps_output(lines)
    by_id = {c["short_id"]: c for c in items}
    assert len(items) == 3 and by_id["aaa111"]["compose_project"] == "proj" and by_id["aaa111"]["compose_service"] == "web"
    assert by_id["ccc333"]["compose_project"] == ""
    stacks = containers.build_stacks(items)
    assert len(stacks) == 1 and stacks[0]["name"] == "proj" and stacks[0]["total"] == 2
    assert stacks[0]["running"] == 1 and stacks[0]["state"] == "degraded" and stacks[0]["services"] == ["db", "web"]
    raw = [{"Id": "abc123", "Name": "/proj-web-1", "Created": "2026-01-01T00:00:00Z",
            "State": {"Status": "running", "Running": True, "ExitCode": 0, "Health": {"Status": "healthy"}},
            "Config": {"Image": "nginx:1.27", "Env": ["DB_PASSWORD=super-secret", "PATH=/usr/bin"], "Labels": {"com.docker.compose.project": "proj", "secret.label": "hide-me"}},
            "HostConfig": {"RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0}, "LogConfig": {"Type": "json-file"}},
            "NetworkSettings": {"Ports": {"80/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}]}, "Networks": {"bridge": {"IPAddress": "172.17.0.2"}}},
            "Mounts": [{"Type": "volume", "Source": "/var/lib/x", "Destination": "/data", "RW": True}], "RestartCount": 2}]
    s = containers.sanitize_inspect(raw)
    blob = json.dumps(s)
    assert s["name"] == "proj-web-1" and s["health"] == "healthy" and s["ports"] == ["0.0.0.0:8080 -> 80/tcp"]
    assert "super-secret" not in blob and "DB_PASSWORD" in s["env_keys"] and "hide-me" not in blob
    assert s["mounts"][0]["destination"] == "/data" and s["labels"]["com.docker.compose.project"] == "proj"
    # exec：命令使用 sh -lc 且经过 shlex 引用，不直接拼接危险片段
    called = {}

    async def fake_run(server, script, timeout=30):
        called["script"] = script
        return sshutil.RunResult(0, "hello\n", "", 12)

    monkeypatch.setattr(sshutil, "run_script", fake_run)
    out = asyncio.run(containers.container_exec({"id": "s", "host": "203.0.113.5"}, "abc123", "echo 'hi; rm -rf /'"))
    assert out["ok"] is True and out["output"] == "hello"
    assert "docker exec abc123 sh -lc" in called["script"] and "rm -rf /" in called["script"]
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.container_exec({"id": "s"}, "../bad", "id"))


def test_tasks_execute_and_due_schedule(tmp_path, fresh_db, monkeypatch):
    p = tmp_path / "inv.yml"
    p.write_text(
        "tasks:\n"
        "  - {id: t-backup, name: 备份, type: backup, interval_minutes: 60}\n"
        "  - {id: t-refresh, name: 刷新, type: refresh, server_id: s1, interval_minutes: 60}\n"
        "  - {id: t-diag, name: 巡检, type: diagnose, server_id: s1, interval_minutes: 60}\n"
        "  - {id: t-quick, name: 快捷, type: quick, server_id: s1, index: 0, interval_minutes: 60}\n"
        "servers:\n  - id: s1\n    name: 一号机\n    host: 203.0.113.5\n    quick_commands:\n      - {label: 回显, cmd: echo ok}\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    refreshed = []

    async def fake_refresh(sid): refreshed.append(sid)
    col.refresh_server = fake_refresh
    async def fake_inspect(server):
        return {"ports": [1, 2], "processes": [{"comm": "nginx"}], "disks": [{"mount": "/", "use_pct": 42}]}
    monkeypatch.setattr(diag, "inspect", fake_inspect)
    async def fake_run(server, script, timeout=30):
        return sshutil.RunResult(0, "ok-out", "", 5)
    monkeypatch.setattr(sshutil, "run_script", fake_run)
    monkeypatch.setattr(db, "backup_db", lambda keep=7, force=False: "/tmp/fake-backup.db" if force else None)
    res1 = asyncio.run(tasks.execute_task(col, inv.task("t-backup"), manual=True, username="admin", ip="192.0.2.10"))
    assert res1["ok"] and "已生成备份" in res1["summary"]
    assert db.q1("SELECT COUNT(*) AS c FROM task_runs WHERE task_id='t-backup'")["c"] == 1
    res2 = asyncio.run(tasks.execute_task(col, inv.task("t-refresh"), manual=True))
    assert res2["ok"] and refreshed == ["s1"]
    res3 = asyncio.run(tasks.execute_task(col, inv.task("t-diag"), manual=True))
    assert res3["ok"] and "端口 2" in res3["detail"] and "nginx" not in res3["detail"]
    res4 = asyncio.run(tasks.execute_task(col, inv.task("t-quick"), manual=True))
    assert res4["ok"] and "ok-out" in res4["detail"] and "回显" in res4["summary"]
    # 首次 run_due_tasks 只写基线；下一个周期到点才触发
    called = []
    async def fake_execute(coll, task, manual=False, username="", ip=""):
        called.append(task["id"])
        return {"ok": True}
    monkeypatch.setattr(tasks, "execute_task", fake_execute)
    db.ex("DELETE FROM task_state")
    async def drive_scheduled():
        await col.run_due_tasks(now=1000)
        assert db.task_state_all()["t-backup"]["last_summary"] == "等待首个周期" and called == []
        await col.run_due_tasks(now=1000 + 3601)
        for _ in range(5):
            await asyncio.sleep(0)
    asyncio.run(drive_scheduled())
    assert "t-backup" in called and "t-quick" in called
    assert not col.task_running("t-backup") and not col.task_running("t-quick")
    # 调度任务完成后锁已释放，手动 run_task 不应误报“任务正在执行中”
    res5 = asyncio.run(col.run_task("t-backup"))
    assert res5["ok"] and called.count("t-backup") == 2


def test_schemas_batch_and_maintenance_public_status():
    with pytest.raises(Exception):
        schemas.BatchUnitsIn.model_validate({"items": [], "confirm": "RESTART"})
    b = schemas.BatchUnitsIn.model_validate({"items": [{"server_id": "s1", "unit": "nginx.service", "action": "restart"}], "confirm": "RESTART"})
    assert b.items[0].action == "restart"
    with pytest.raises(Exception):
        schemas.ContainerExecIn.model_validate({"cmd": ""})
    # 公开状态页：维护窗口信息 + under_maintenance 字段（不泄露服务器地址）
    inv = inventory.Inventory(Path(__file__).resolve().parents[1] / "config" / "inventory.example.yml")
    inv._data["maintenance"] = [{"id": "m1", "name": "公共维护", "description": "升级", "enabled": True, "public": True,
                                 "start": "2020-01-01T00:00:00", "end": "2099-01-01T00:00:00", "daily_start": "", "daily_end": "",
                                 "weekdays": [], "days_of_month": [], "servers": ["*"], "services": ["*"], "kinds": ["*"]}]
    class C:
        health = {}
    pub = status.build_public_status(inv, C())
    assert pub["maintenance"][0]["name"] == "公共维护" and pub["summary"]["maintenance"] >= 0
    assert all("health_url" not in json.dumps(x) for x in pub.get("services", []))


def test_collector_notification_suppression(tmp_path, fresh_db, monkeypatch):
    import time
    p = tmp_path / "inv.yml"
    p.write_text(
        "maintenance:\n  - {id: m1, name: 维护, daily_start: '00:00', daily_end: '23:59', servers: ['*'], services: ['*'], kinds: ['*']}\n"
        "quiet_hours:\n  enabled: true\n  start: '00:00'\n  end: '23:59'\n  levels: [warning]\n"
        "servers:\n  - id: s1\n    host: 203.0.113.5\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    col._client = object()
    calls = []
    monkeypatch.setattr(notify, "matching_hooks", lambda data, kind: calls.append(kind) or [])
    now = int(time.time())
    col._dispatch_notifications({"ts": now, "level": "critical", "kind": "server_down", "message": "x", "server_id": "s1", "service_key": None})
    assert calls == []  # 维护窗口静默全部通知
    inv._data["maintenance"] = []
    col._dispatch_notifications({"ts": now, "level": "warning", "kind": "service_down", "message": "x", "server_id": "s1", "service_key": "s1/web"})
    assert calls == []  # 静默时段按级别抑制 warning
    col._dispatch_notifications({"ts": now, "level": "critical", "kind": "server_down", "message": "x", "server_id": "s1", "service_key": None})
    assert calls == ["server_down"]  # critical 不受 warning 级静默影响


def test_v119_service_types_and_facts_metrics(fresh_db):
    import time as _t
    p = Path(__file__).resolve().parent / "_inv119.yml"
    p.write_text(
        "servers:\n"
        "  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
        "    services:\n"
        "      - id: h1\n        name: H1\n        health_url: https://example.com/health\n        method: POST\n"
        "        headers: {X-Test: '1'}\n        body: 'a=1'\n        expect_status: [200]\n"
        "        expect_json: {ok: 'true'}\n"
        "      - id: t1\n        name: TCP\n        type: tcp\n        target_host: 192.0.2.10\n        port: 443\n"
        "      - id: p1\n        name: Ping\n        type: ping\n        target_host: 192.0.2.10\n"
        "      - id: d1\n        name: DNS\n        type: dns\n        target_host: example.com\n"
        "      - id: u1\n        name: Push\n        type: push\n        push_token: push_token_12345\n"
        "      - id: plain\n        name: 仅登记\n",
        encoding="utf-8",
    )
    try:
        inv = inventory.Inventory(p)
        svcs = {svc["id"]: svc for _, svc in inv.services()}
        assert svcs["h1"]["method"] == "POST" and svcs["h1"]["expect_json"] == {"ok": "true"}
        assert svcs["t1"]["type"] == "tcp" and svcs["t1"]["port"] == 443
        assert all(inventory.is_monitored(svcs[k]) for k in ("h1", "t1", "p1", "d1", "u1"))
        assert not inventory.is_monitored(svcs["plain"])
    finally:
        p.unlink(missing_ok=True)
    with pytest.raises(ValueError):
        _inv_bad = inventory.ServiceModel(id="x", name="x", type="tcp", target_host="example.com")
        _ = _inv_bad
    with pytest.raises(ValueError):
        _inv_bad = inventory.ServiceModel(id="x", name="x", type="push", push_token="short")
        _ = _inv_bad
    assert metrics.compute_rates({"ts": 100, "net_rx_bytes": 500, "net_tx_bytes": 100},
                                 {"net_rx_bytes": 900, "net_tx_bytes": 400}, 110) == (40.0, 30.0)
    assert metrics.compute_rates({"ts": 100, "net_rx_bytes": 900, "net_tx_bytes": 100},
                                 {"net_rx_bytes": 100, "net_tx_bytes": 400}, 110) == (None, 30.0)
    data = metrics.parse_metrics("swap_pct=12.5\nnet_rx_bytes=1000\nnet_tx_bytes=2000\n")
    assert data["swap_pct"] == 12.5 and data["net_rx_bytes"] == 1000 and data["net_tx_bytes"] == 2000
    ts = int(_t.time())
    db.facts_set("s1", ts, 5, True, "apt", "")
    f = db.facts_get("s1")
    assert f["pending_updates"] == 5 and f["reboot_required"] == 1 and "s1" in db.facts_all()


def test_v119_collector_probes_and_stack_action(tmp_path, fresh_db, monkeypatch):
    import time as _t
    p = tmp_path / "inv.yml"
    p.write_text("servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
                 "    services:\n      - id: u1\n        name: Push\n        type: push\n        push_token: push_token_12345\n",
                 encoding="utf-8")
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    s = inv.server("s1")
    svc = s["services"][0]

    class FakeResp:
        status_code = 200
        text = '{"ok": true, "data": {"n": 3}}'
        def json(self):
            return {"ok": True, "data": {"n": 3}}

    seen = {}
    class FakeClient:
        async def request(self, method, url, headers=None, content=None, timeout=8.0):
            seen.update(method=method, url=url, headers=headers, content=content)
            return FakeResp()

    col._client = FakeClient()
    http_svc = {"type": "http", "health_url": "https://example.com/health", "method": "post",
                "headers": {"X-Test": "1"}, "body": "a=1", "expect_status": [200],
                "expect_contains": '"ok"', "expect_json": {"data.n": "3"}}
    ok, code, ms, detail = asyncio.run(col._probe_http(http_svc))
    assert ok and code == 200 and seen["method"] == "POST" and seen["content"] == b"a=1"
    assert seen["headers"] == {"X-Test": "1"}
    http_svc["expect_json"] = {"data.n": "9"}
    ok, code, ms, detail = asyncio.run(col._probe_http(http_svc))
    assert not ok and "不匹配" in detail
    ok, code, ms, detail = asyncio.run(col._probe_dns({"type": "dns", "target_host": "localhost", "record": "A"}))
    assert ok and "127.0.0.1" in detail

    # Push 心跳：未推送 → 失败；推送后 → 成功；超时 → 失败
    asyncio.run(col.check_service(s, svc))
    assert col.health["s1/u1"]["ok"] is False and "尚未收到" in col.health["s1/u1"]["detail"]
    h = col.record_push(s, svc)
    assert h["ok"] is True and db.kv_get("push_ts:s1/u1")
    asyncio.run(col.check_service(s, svc))
    assert col.health["s1/u1"]["ok"] is True
    db.kv_set("push_ts:s1/u1", str(int(_t.time()) - 3600))
    asyncio.run(col.check_service(s, svc))
    assert col.health["s1/u1"]["ok"] is False and "未收到心跳" in col.health["s1/u1"]["detail"]

    # Compose 栈动作：只操作对应 project 容器
    async def fake_list(server):
        return {"available": True, "containers": [
            {"id": "a1", "name": "web", "compose_project": "app"},
            {"id": "b2", "name": "db", "compose_project": "app"},
            {"id": "c3", "name": "other", "compose_project": "other"},
        ]}
    calls = []
    async def fake_action(server, cid, action):
        calls.append((cid, action))
        if cid == "b2":
            raise containers.ContainerError(502, "boom")
        return {"ok": True, "output": "done"}
    monkeypatch.setattr(containers, "list_containers", fake_list)
    monkeypatch.setattr(containers, "container_action", fake_action)
    res = asyncio.run(containers.stack_action(s, "app", "restart"))
    assert res["total"] == 2 and res["ok_count"] == 1 and calls == [("a1", "restart"), ("b2", "restart")]
    assert res["items"][1]["ok"] is False
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.stack_action(s, "bad stack", "restart"))
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.stack_action(s, "missing", "restart"))


def test_v119_rbac_users_tokens_and_push_route(tmp_path, fresh_db, monkeypatch):
    import time as _t
    from fastapi.testclient import TestClient
    import app as app_mod
    p = tmp_path / "inv.yml"
    p.write_text("servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
                 "    services:\n      - id: u1\n        name: Push\n        type: push\n        push_token: push_token_12345\n",
                 encoding="utf-8")
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    monkeypatch.setattr(app_mod, "inv", inv)
    monkeypatch.setattr(app_mod, "coll", col)
    monkeypatch.setattr(app_mod, "SECURE_COOKIES", False)
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("admin", auth.hash_password("admin-pass-123"), "admin", 1, int(_t.time())))
    c = TestClient(app_mod.app)
    r = c.post("/api/login", json={"username": "admin", "password": "admin-pass-123"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    me = c.get("/api/me").json()
    assert me["role"] == "admin" and me["permissions"] == {"admin": True, "operate": True}
    c.headers.update({"X-CSRF-Token": me["csrf_token"]})
    r = c.post("/api/users", json={"username": "op1", "password": "operator-pass-1", "role": "operator"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "operator"
    uid_op = r.json()["user"]["id"]
    r = c.post("/api/users", json={"username": "vw1", "password": "viewer-pass-1", "role": "viewer"})
    assert r.status_code == 200
    uid_vw = r.json()["user"]["id"]
    assert c.post("/api/users", json={"username": "vw1", "password": "viewer-pass-1", "role": "viewer"}).status_code == 400
    # 最后管理员保护 / 不能删除自己
    admin_id = me["user_id"]
    assert c.put(f"/api/users/{admin_id}", json={"role": "viewer"}).status_code == 400
    assert c.delete(f"/api/users/{admin_id}").status_code == 400

    v = TestClient(app_mod.app)
    r = v.post("/api/login", json={"username": "vw1", "password": "viewer-pass-1"})
    assert r.status_code == 200 and r.json()["role"] == "viewer"
    v.headers.update({"X-CSRF-Token": v.get("/api/me").json()["csrf_token"]})
    assert v.get("/api/servers").status_code == 200
    assert v.get("/api/users").status_code == 403
    assert v.get("/api/vault").status_code == 403
    assert v.post("/api/servers/s1/refresh").status_code == 403
    assert v.post("/api/batch/containers/action", json={"items": [{"server_id": "s1", "cid": "a1", "action": "restart"}], "confirm": "RESTART"}).status_code == 403

    o = TestClient(app_mod.app)
    assert o.post("/api/login", json={"username": "op1", "password": "operator-pass-1"}).json()["role"] == "operator"
    o.headers.update({"X-CSRF-Token": o.get("/api/me").json()["csrf_token"]})
    assert o.get("/api/vault").status_code == 403
    assert o.post("/api/servers/nope/refresh").status_code == 404
    assert o.post("/api/batch/containers/action", json={"items": [{"server_id": "s1", "cid": "a1", "action": "restart"}], "confirm": "bad"}).status_code == 400
    # 运维员可创建自己的 Token
    r = o.post("/api/tokens", json={"name": "ci", "expires_days": 30})
    assert r.status_code == 200 and r.json()["token"].startswith("opshub_")
    raw_op = r.json()["token"]
    tb = TestClient(app_mod.app)
    tok_me = tb.get("/api/me", headers={"Authorization": f"Bearer {raw_op}"}).json()
    assert tok_me["via_token"] is True and tok_me["role"] == "operator"
    # Token 不能创建 Token；吊销后失效（无 Cookie 的独立客户端验证）
    assert tb.post("/api/tokens", json={"name": "x"}, headers={"Authorization": f"Bearer {raw_op}"}).status_code == 403
    tid = r.json()["token_info"]["id"]
    assert o.delete(f"/api/tokens/{tid}").status_code == 200
    assert tb.get("/api/me", headers={"Authorization": f"Bearer {raw_op}"}).status_code == 401
    # 停用账号后无法登录、旧会话失效
    assert c.put(f"/api/users/{uid_vw}", json={"active": False}).status_code == 200
    assert v.get("/api/me").status_code == 401
    assert TestClient(app_mod.app).post("/api/login", json={"username": "vw1", "password": "viewer-pass-1"}).status_code == 403
    # Push 心跳公开端点
    assert c.get("/api/push/unknown_token_123").status_code == 404
    r = c.post("/api/push/push_token_12345")
    assert r.status_code == 200 and r.text == "OK"
    assert col.health["s1/u1"]["ok"] is True and db.kv_get("push_ts:s1/u1")
    del uid_op


def test_v119_fact_reminders_and_new_metric_alerts(tmp_path, fresh_db, monkeypatch):
    p = tmp_path / "inv.yml"
    p.write_text(
        "alerts:\n"
        "  - {id: swap-test, metric: swap_pct, threshold: 80, sustain: 0, level: warning}\n"
        "  - {id: net-test, metric: net_rx_bps, threshold: 1024, sustain: 0, level: warning}\n"
        "servers:\n  - id: s1\n    name: 节点一\n    host: 192.0.2.10\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    calls = []
    def fake_emit(*args, **kwargs):
        calls.append((args, kwargs))
    monkeypatch.setattr(col, "emit", fake_emit)
    col.evaluate_alerts(inv.server("s1"), {"swap_pct": 91.5, "net_rx_bps": 2048.0})
    msgs = [c[0][2] for c in calls if c[0][1] == "resource_alert"]
    assert any("Swap 使用率" in m and "91.5%" in m for m in msgs)
    assert any("网络下行速率" in m and "2.0 KB/s" in m for m in msgs)
    calls.clear()
    col._emit_fact_alerts(inv.server("s1"), {"pending_updates": 0, "reboot_required": False},
                          {"pending_updates": 4, "reboot_required": True, "pkg_manager": "apt"})
    kinds = [(c[0][1], c[1].get("rule_id")) for c in calls]
    assert ("resource_alert", "fact-reboot") in kinds and ("resource_alert", "fact-updates") in kinds
    calls.clear()
    col._emit_fact_alerts(inv.server("s1"), {"pending_updates": 4, "reboot_required": True},
                          {"pending_updates": 0, "reboot_required": False, "pkg_manager": "apt"})
    kinds = [(c[0][1], c[1].get("rule_id")) for c in calls]
    assert ("resource_recovered", "fact-reboot") in kinds and ("resource_recovered", "fact-updates") in kinds


def test_v120_metrics_parse_rates_and_rollup(fresh_db):
    out = "\n".join([
        "hostname=hw", "cpu_pct=12.5", "mem_pct=40.0", "disk_pct=50.0",
        "core:0=10.0", "core:1=30.0", "netif:eth0=1000:500", "netif:eth1=2000:600",
        "disk_read_bytes=4096", "disk_write_bytes=8192", "temp_max=47", "battery_pct=88",
        "smart:sda=ok", "smart_temp:sda=35", "smart_hours:sda=1200", "smart:nvme0n1=fail",
        "zfs_pool:tank=DEGRADED", "unit:system:nginx.service=active",
    ])
    d = metrics.parse_metrics(out)
    assert d["cpu_per_core"] == [10.0, 30.0] and len(d["net_ifaces"]) == 2
    assert d["disk_read_bytes"] == 4096 and d["temp_max"] == 47.0 and d["battery_pct"] == 88.0
    by_dev = {x["device"]: x for x in d["smart"]}
    assert d["smart_ok"] == 0 and by_dev["sda"]["temp_c"] == 35 and d["zfs_ok"] == 0
    assert metrics.compute_disk_rates({"ts": 100, "disk_read_bytes": 1000, "disk_write_bytes": 2000},
                                      {"disk_read_bytes": 1600, "disk_write_bytes": 2600}, 110) == (60.0, 60.0)
    ifs = metrics.compute_iface_rates({"ts": 100, "net_ifaces": [{"name": "eth0", "rx_bytes": 100, "tx_bytes": 200}]},
                                      {"net_ifaces": [{"name": "eth0", "rx_bytes": 1100, "tx_bytes": 1200}]}, 110)
    assert ifs[0]["rx_bps"] == 100.0 and ifs[0]["tx_bps"] == 100.0
    # 从 DB 读取的 JSON 字符串也能差分
    ifs2 = metrics.compute_iface_rates({"ts": 100, "net_ifaces": '[{"name":"eth0","rx_bytes":100,"tx_bytes":200}]'},
                                       {"net_ifaces": [{"name": "eth0", "rx_bytes": 1100, "tx_bytes": 1200}]}, 110)
    assert ifs2[0]["rx_bps"] == 100.0
    now = 1800007200
    db.ex("INSERT INTO metrics(server_id, ts, cpu, mem_pct, disk_pct, load1, disk_read_bps, disk_write_bps, temp_max) VALUES(?,?,?,?,?,?,?,?,?)",
          ("s1", now - 10, 10.0, 20.0, 30.0, 1.0, 100.0, 200.0, 55.0))
    res = db.rollup_metrics(now)
    assert res["hourly"] >= 1
    pts = db.metrics_points("s1", 168, now=now)
    assert pts["source"] == "hour" and pts["points"][-1]["disk_read_bps"] == 100.0 and pts["points"][-1]["temp_max"] == 55.0
    raw = db.metrics_points("s1", 1, now=now)
    assert raw["points"] and "disk_write_bps" in raw["points"][0] and "temp_max" in raw["points"][0]


def test_v120_inventory_service_types_conditions_and_probes(tmp_path):
    p = tmp_path / "inv.yml"
    p.write_text(
        "servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n    services:\n"
        "      - id: tls1\n        name: TLS\n        type: tls\n        target_host: example.com\n"
        "      - id: db1\n        name: MySQL\n        type: mysql\n        target_host: 192.0.2.10\n"
        "      - id: cache1\n        name: Redis\n        type: redis\n        target_host: 192.0.2.10\n        port: 6379\n        username: u\n        password_vault_id: 3\n"
        "      - id: ws1\n        name: WS\n        type: websocket\n        health_url: wss://example.com/ws\n"
        "      - id: dk1\n        name: Docker\n        type: docker\n        container: web\n"
        "      - id: dns1\n        name: MX\n        type: dns\n        target_host: example.com\n        record: MX\n"
        "      - id: cond1\n        name: Cond\n        health_url: https://example.com/h\n        interval_seconds: 120\n"
        "        conditions: {mode: all, rules: [{type: status, values: [200]}, {type: latency, op: lte, value: 500}, {type: consecutive_failures, value: 2}]}\n"
        "probes:\n  - id: mesh\n    name: 多节点\n    sources: [s1]\n    interval_seconds: 60\n    targets:\n"
        "      - {id: web, name: Web, type: http, url: 'https://example.com/'}\n"
        "      - {id: dns, name: DNS, type: tcp, host: example.com, port: 443}\n"
        "      - {id: ping, name: Ping, type: ping, host: example.com}\n",
        encoding="utf-8",
    )
    inv = inventory.Inventory(p)
    svcs = {svc["id"]: svc for _, svc in inv.services()}
    assert all(inventory.is_monitored(svcs[k]) for k in ("tls1", "db1", "cache1", "ws1", "dk1", "dns1", "cond1"))
    assert svcs["cond1"]["conditions"]["mode"] == "all" and len(svcs["cond1"]["conditions"]["rules"]) == 3
    assert svcs["cond1"]["interval_seconds"] == 120
    rules = inv.probe_rules()
    assert len(rules) == 1 and len(rules[0]["targets"]) == 3 and inv.probe("mesh")["name"] == "多节点"
    with pytest.raises(ValueError):
        inventory.ServiceModel(id="x", name="x", type="websocket", health_url="https://example.com")
    with pytest.raises(ValueError):
        inventory.ServiceModel(id="x", name="x", type="docker")
    with pytest.raises(ValueError):
        inventory.ServiceModel(id="x", name="x", type="dns", target_host="example.com", record="BAD")
    bad = tmp_path / "bad.yml"
    bad.write_text("servers:\n  - id: s1\n    host: 192.0.2.10\nprobes:\n  - id: p1\n    sources: [nope]\n    targets: [{id: t, type: ping, host: example.com}]\n", encoding="utf-8")
    with pytest.raises(ValueError):
        inventory.Inventory(bad)


def test_v120_conditions_probes_and_alerts(tmp_path, fresh_db, monkeypatch):
    p = tmp_path / "inv.yml"
    p.write_text("servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\nprobes:\n"
                 "  - id: mesh\n    name: 网格\n    sources: [s1]\n    interval_seconds: 60\n"
                 "    targets: [{id: t1, name: TCP, type: tcp, host: 192.0.2.10, port: 443}]\n"
                 "alerts:\n  - {id: smart, metric: smart_ok, op: lt, threshold: 1, sustain: 0, level: critical}\n",
                 encoding="utf-8")
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    # 直接条件 + 文本/JSON
    svc = {"conditions": {"mode": "all", "rules": [
        {"type": "status", "values": [200]}, {"type": "latency", "op": "lte", "value": 200},
        {"type": "body_contains", "value": "ok"}, {"type": "json", "path": "data.n", "value": "3"}]}}
    ok, detail = col._apply_condition_wrap(True, 200, 100, svc, "HTTP 200", text='{"ok":true,"data":{"n":3}}',
                                            json_obj={"ok": True, "data": {"n": 3}})
    assert ok and detail == "HTTP 200"
    ok, detail = col._apply_condition_wrap(True, 200, 900, svc, "HTTP 200", text="{}", json_obj={})
    assert not ok and "条件不满足" in detail
    # 历史条件：连续失败 2 次才判失败
    svc2 = {"conditions": {"mode": "all", "rules": [{"type": "consecutive_failures", "value": 2}]}}
    db.ex("INSERT OR REPLACE INTO service_checks(service_key, ts, ok, detail) VALUES(?,?,?,?)", ("s1/c", 100, 1, "ok"))
    ok1, detail1 = col._apply_history_conditions("s1/c", svc2, False, "x")
    assert ok1 is True and "暂缓告警" in detail1
    db.ex("INSERT OR REPLACE INTO service_checks(service_key, ts, ok, detail) VALUES(?,?,?,?)", ("s1/c", 101, 0, "bad"))
    ok2, _ = col._apply_history_conditions("s1/c", svc2, False, "x")
    assert ok2 is False
    # 窗口失败
    svc3 = {"conditions": {"mode": "all", "rules": [{"type": "window_failures", "window": 3, "value": 2}]}}
    assert col._apply_history_conditions("s1/c", svc3, False, "x")[0] is False
    # 连续成功恢复
    svc4 = {"conditions": {"mode": "all", "rules": [{"type": "consecutive_successes", "value": 2}]}}
    col.health["s1/c"] = {"ok": False, "ts": 102}
    db.ex("DELETE FROM service_checks WHERE service_key=?", ("s1/c",))
    ok, _ = col._apply_history_conditions("s1/c", svc4, True, "ok")
    assert ok is False  # 仅 1 次成功
    # 告警 op=lt
    calls = []
    monkeypatch.setattr(col, "emit", lambda *a, **k: calls.append(a))
    col.evaluate_alerts(inv.server("s1"), {"smart_ok": 0})
    assert calls and calls[0][1] == "resource_alert" and "SMART" in calls[0][2]
    # 网络拨测：连续 2 次失败告警，恢复闭环
    calls.clear()
    async def fake_probe(server, target):
        return (fake_probe.ok, 12.5, "fake")
    fake_probe.ok = False
    monkeypatch.setattr(col, "_run_probe_target", fake_probe)
    asyncio.run(col.check_probes(force=True, rule_id="mesh"))
    asyncio.run(col.check_probes(force=True, rule_id="mesh"))
    assert len(db.probe_results("mesh")) == 2 and len(calls) == 1 and calls[0][1] == "resource_alert"
    fake_probe.ok = True
    asyncio.run(col.check_probes(force=True, rule_id="mesh"))
    assert calls[-1][1] == "resource_recovered" and len(db.probe_results("mesh")) == 3
    # 旧探针类型：Redis 假服务、Docker、TLS mock
    async def fake_list(server):
        return {"available": True, "containers": [{"id": "abcdef123456", "name": "web", "state": "running", "status": "Up", "compose_project": "app", "short_id": "abcdef123456"}]}
    monkeypatch.setattr(containers, "list_containers", fake_list)
    ok, _, _, detail = asyncio.run(col._probe_service(inv.server("s1"), {"type": "docker", "container": "web"}))
    assert ok and "运行正常" in detail
    async def fake_cert(host, port=443):
        return {"ok": True, "days_left": 30, "not_after": "Jan 30 00:00:00 2027 GMT", "issuer": "Test CA"}
    monkeypatch.setattr(col, "_fetch_cert_info", fake_cert)
    ok, _, _, detail = asyncio.run(col._probe_service(inv.server("s1"), {"type": "tls", "target_host": "example.com"}))
    assert ok and "30 天" in detail


def test_v120_redis_probe_and_interval(tmp_path, fresh_db, monkeypatch):
    async def fake_redis(reader, writer):
        async def skip_bulk():
            await reader.readline()
            await reader.readline()
        line = await reader.readline()
        if line.startswith(b"*2"):
            await skip_bulk()
            await skip_bulk()
            writer.write(b"+OK\r\n")
            await writer.drain()
        line = await reader.readline()
        if line.startswith(b"*1"):
            await skip_bulk()
            writer.write(b"+PONG\r\n")
            await writer.drain()
        writer.close()
    async def run():
        srv = await asyncio.start_server(fake_redis, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        p = tmp_path / "inv.yml"
        p.write_text("servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n", encoding="utf-8")
        col = collector.Collector(inventory.Inventory(p))
        ok, _, _, detail = await col._probe_service({}, {"type": "redis", "target_host": "127.0.0.1", "port": port, "password": "pw"})
        srv.close()
        await srv.wait_closed()
        return ok, detail
    ok, detail = asyncio.run(run())
    assert ok and "PING" in detail
    # check_health 遵守 interval_seconds
    p = tmp_path / "inv2.yml"
    p.write_text("servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n    services:\n"
                 "      - {id: a, name: A, health_url: 'https://example.com/a', interval_seconds: 300}\n"
                 "      - {id: b, name: B, health_url: 'https://example.com/b', interval_seconds: 10}\n", encoding="utf-8")
    col = collector.Collector(inventory.Inventory(p))
    col._client = object()
    col.health["s1/a"] = {"ok": True, "ts": int(__import__("time").time())}
    called = []
    async def fake_check(s, svc):
        called.append(svc["id"])
    monkeypatch.setattr(col, "check_service", fake_check)
    asyncio.run(col.check_health())
    assert called == ["b"]


def test_v121_notify_templates_and_new_channels(tmp_path, fresh_db):
    db.ex("DELETE FROM incidents")
    p = tmp_path / "inv.yml"
    p.write_text(
        "site:\n  name: 测试站\n"
        "servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
        "    services:\n      - {id: web, name: Web, health_url: 'http://127.0.0.1:1', public: true}\n"
        "      - {id: api, name: API, health_url: 'http://127.0.0.1:1', public: true}\n"
        "notifications:\n"
        "  - {id: n1, type: slack, url: 'https://hooks.slack.example/x', events: [service_down], title_template: '[{{level}}] {{site}} · {{service_key}}', body_template: '{{message}} @ {{time}}'}\n"
        "  - {id: n2, type: discord, url: 'https://discord.example/api/webhooks/1/x', events: [service_down]}\n"
        "  - {id: n3, type: gotify, api_base: 'https://gotify.example', token: 'tok123', events: [service_down]}\n"
        "  - {id: n4, type: pagerduty, token: 'routing-key', events: [service_down]}\n"
        "notification_groups:\n"
        "  - id: g1\n    name: 关键组\n    hooks: [n1, n3]\n    levels: [critical, warning]\n    servers: [s1]\n"
        "    escalate_after_minutes: 5\n    escalate_hooks: [n2]\n"
        "  - id: g2\n    hooks: [n2]\n    levels: [info]\n"
        "status_pages:\n"
        "  - id: demo\n    title: 演示状态\n    description: 仅演示服务\n    services: [web]\n    show_incidents: true\n    custom_css: 'body{color:red}</style><script>x</script>'\n"
        "  - id: hidden\n    enabled: false\n"
        "tag_styles:\n  prod: '#e11d48'\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    assert inv.status_page("demo")["title"] == "演示状态"
    assert inv.status_page("hidden")["enabled"] is False
    assert inv.notify_groups()[0]["id"] == "g1" and len(inv.notify_groups()) == 2
    assert inv.tag_styles()["prod"] == "#e11d48"
    assert "slack" in notify.TYPE_LABELS and "wxpusher" in notify.TYPE_LABELS and "line" in notify.TYPE_LABELS
    payload = notify.build_payload("测试站", {"ts": 1700000000, "level": "warning", "kind": "service_down",
                                            "message": "Web 挂了", "server_id": "s1", "service_key": "s1/web"})
    slack = inv.data["notifications"][0]
    title, body = notify._text_body(payload, slack)
    assert title == "[warning] 测试站 · s1/web" and "Web 挂了 @ " in body
    assert notify.format_payload(slack, payload)["text"].startswith("*[warning]")
    assert "content" in notify.format_payload(inv.data["notifications"][1], payload)
    desc = notify.describe_hooks(inv.data)
    assert desc[0]["title_template"] and desc[2]["target"].startswith("gotify://")
    # 状态页按页面筛选 + 公开事故 + CSS 净化
    db.init_db()
    db.incident_open("service_down", "s1/web:down", "Web 故障", "warning", "s1", "s1/web")
    col = collector.Collector(inv)
    page = status.build_public_status(inv, col, "demo")
    assert page is not None and [s["name"] for s in page["services"]] == ["Web"]
    assert page["page"]["title"] == "演示状态" and len(page["incidents"]) == 1
    assert "</style" not in page["page"]["custom_css"] and "<" not in page["page"]["custom_css"]
    assert status.build_public_status(inv, col, "hidden") is None and status.build_public_status(inv, col, "nope") is None


def test_v121_silence_logs_groups_retry(tmp_path, fresh_db, monkeypatch):
    import time as _t
    for t in ("notification_logs", "silences", "incidents"):
        db.ex(f"DELETE FROM {t}")
    p = tmp_path / "inv.yml"
    p.write_text(
        "site:\n  name: 测试站\n"
        "servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
        "notifications:\n"
        "  - {id: n1, type: webhook, url: 'https://example.com/hook', events: [service_down]}\n"
        "  - {id: n2, type: webhook, url: 'https://example.com/hook2', events: [service_down]}\n"
        "notification_groups:\n  - id: g1\n    hooks: [n1]\n    levels: [warning]\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    col._client = object()
    sent, attempts = [], []

    async def fake_send(client, hook, payload):
        attempts.append(hook["id"])
        if len(attempts) == 1:
            return False, "temporary error"
        sent.append((hook["id"], payload["event"]["kind"]))
        return True, "ok"

    monkeypatch.setattr(notify, "send_hook", fake_send)
    ev = {"ts": int(_t.time()), "level": "warning", "kind": "service_down", "message": "服务异常",
          "server_id": "s1", "service_key": "s1/web", "rule_id": "service-down"}

    async def run():
        col._dispatch_notifications(ev)
        if col._notify_tasks:
            await asyncio.gather(*list(col._notify_tasks))
    asyncio.run(run())
    assert sent == [("n1", "service_down")] and attempts == ["n1", "n1"]
    logs = db.notification_logs()
    assert len(logs) == 1 and logs[0]["ok"] == 1 and logs[0]["attempts"] == 2
    # 静默生效：不再发送、不写新日志
    until = int(_t.time()) + 3600
    sid = db.silence_add("service-down", "s1", "", until, "admin", "维护")
    assert db.silence_active("service-down", "s1", "s1/web") is True
    asyncio.run(run())
    assert len(db.notification_logs()) == 1
    assert db.silence_list()[0]["id"] == sid
    assert db.silence_active("other-rule", "s1", "", int(_t.time()) + 7200) is False
    # 手动确认 / 恢复 / 活跃检查
    iid = db.incident_open("service_down", "s1/web:down", "Web 故障", "warning", "s1", "s1/web", "service-down")
    assert db.incident_ack(iid, "alice", "已知晓") is True
    assert db.incident_get(iid)["acked"] == 1 and db.incident_get(iid)["ack_by"] == "alice"
    assert db.incident_manual_resolve(iid, "alice", "已修复") is True
    assert db.incident_manual_resolve(iid, "alice", "重复") is False
    assert db.incident_active_any("s1", "s1/web", "service-down") is False


def test_v121_api_incident_actions_exports_and_status_slug(tmp_path, fresh_db, monkeypatch):
    import time as _t
    for t in ("notification_logs", "silences", "incidents"):
        db.ex(f"DELETE FROM {t}")
    from fastapi.testclient import TestClient
    import app as app_mod
    p = tmp_path / "inv.yml"
    p.write_text(
        "site:\n  name: 测试站\n"
        "servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
        "    services:\n      - {id: web, name: Web, health_url: 'http://127.0.0.1:1', public: true}\n"
        "status_pages:\n  - {id: demo, title: 演示状态页, services: [web], show_incidents: true}\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    col = collector.Collector(inv)
    monkeypatch.setattr(app_mod, "inv", inv)
    monkeypatch.setattr(app_mod, "coll", col)
    monkeypatch.setattr(app_mod, "SECURE_COOKIES", False)
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("admin121", auth.hash_password("admin-pass-123"), "admin", 1, int(_t.time())))
    iid = db.incident_open("service_down", "s1/web:down", "Web 故障", "warning", "s1", "s1/web", "service-down")
    c = TestClient(app_mod.app)
    assert c.post("/api/login", json={"username": "admin121", "password": "admin-pass-123"}).status_code == 200
    c.headers.update({"X-CSRF-Token": c.get("/api/me").json()["csrf_token"]})
    r = c.post(f"/api/incidents/{iid}/ack", json={"note": "处理中"})
    assert r.status_code == 200 and r.json()["incident"]["acked"] == 1
    r = c.post(f"/api/incidents/{iid}/silence", json={"minutes": 30, "note": "发布窗口"})
    assert r.status_code == 200 and r.json()["silence_id"] > 0
    assert len(c.get("/api/notifications").json()["silences"]) == 1
    r = c.post(f"/api/incidents/{iid}/resolve", json={"note": "已恢复"})
    assert r.status_code == 200 and r.json()["incident"]["resolved_ts"] is not None
    assert c.post(f"/api/incidents/{iid}/resolve", json={}).status_code == 400
    assert c.post("/api/incidents/9999/ack", json={}).status_code == 404
    # 模板预览 / 导出 / 静默解除
    r = c.post("/api/notifications/template-preview", json={"title_template": "{{level}} {{site}}", "body_template": "{{message}}"})
    assert r.status_code == 200 and r.json()["title"].startswith("warning 测试站")
    for kind, ctype in (("incidents", "告警"), ("events", "事件"), ("audit", "操作")):
        r = c.get(f"/api/export/{kind}")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "ts" in r.text
    assert c.get("/api/export/nope").status_code == 404
    assert c.get("/api/services").json()["tag_styles"] == {}
    # 多状态页公开访问（无需登录）
    pub = TestClient(app_mod.app)
    assert pub.get("/status/demo").status_code == 200 and "服务状态" in pub.get("/status/demo").text
    r = pub.get("/api/public/status?page=demo")
    assert r.status_code == 200 and r.json()["page"]["title"] == "演示状态页" and r.json()["incidents"][0]["title"] == "Web 故障"
    assert pub.get("/api/public/status?page=nope").status_code == 404


def test_v122_images_volumes_networks_and_container_create(monkeypatch):
    calls = []
    async def fake_run(server, args, timeout=15.0):
        calls.append(args)
        if args[:2] == ["images", "--no-trunc"]:
            return sshutil.RunResult(0, '{"ID":"sha256:aaa111","Repository":"nginx","Tag":"latest","Digest":"sha256:remote","CreatedSince":"2 days ago","Size":"25MB"}\n{"ID":"sha256:bbb222","Repository":"<none>","Tag":"<none>","Digest":"","CreatedSince":"1 week ago","Size":"10MB"}\n', "", 5)
        if args[:2] == ["volume", "ls"]:
            return sshutil.RunResult(0, '{"Name":"data","Driver":"local","Scope":"local","Mountpoint":"/var/lib/docker/volumes/data/_data"}\n', "", 5)
        if args[:2] == ["network", "ls"]:
            return sshutil.RunResult(0, '{"ID":"net1234567890","Name":"bridge","Driver":"bridge","Scope":"local"}\n{"ID":"net9999999999","Name":"appnet","Driver":"bridge","Scope":"local"}\n', "", 5)
        if args[:2] == ["ps", "-a"]:
            return sshutil.RunResult(0, "existing\n", "", 5)
        if args[:2] == ["manifest", "inspect"]:
            return sshutil.RunResult(0, '[{"Digest":"sha256:' + 'a' * 64 + '"}]', "", 5)
        return sshutil.RunResult(0, "ok", "", 5)
    monkeypatch.setattr(containers, "_run", fake_run)
    imgs = asyncio.run(containers.list_images({"id": "s1"}))
    assert imgs["total"] == 2 and imgs["dangling"] == 1 and imgs["images"][0]["ref"] == "nginx:latest"
    vols = asyncio.run(containers.list_volumes({"id": "s1"}))
    assert vols["volumes"][0]["name"] == "data"
    nets = asyncio.run(containers.list_networks({"id": "s1"}))
    assert [n["name"] for n in nets["networks"]] == ["appnet", "bridge"]
    # 白名单参数生成 docker run
    calls.clear()
    res = asyncio.run(containers.container_create({"id": "s1"}, {"image": "nginx:latest", "name": "web1",
        "ports": ["8080:80"], "env": {"TZ": "Asia/Shanghai"}, "volumes": ["/data/web:/data:ro"],
        "network": "appnet", "restart": "unless-stopped", "cpus": 1.5, "memory_mb": 512,
        "labels": {"app": "demo"}, "health_cmd": "curl -fsS http://127.0.0.1/ || exit 1"}))
    assert res["ok"] and res["name"] == "web1"
    run_args = calls[-1]
    assert run_args[:3] == ["run", "-d", "--name"] and run_args[3] == "web1"
    assert "-p" in run_args and "8080:80" in run_args and "-v" in run_args and "appnet" in run_args
    assert "--memory" in run_args and "512m" in run_args and "--cpus" in run_args and "1.5" in run_args
    assert run_args[-1] == "nginx:latest"
    # 非法参数与名称冲突
    for bad in ({"image": "nginx:latest", "name": "existing"}, {"image": "bad image", "name": "x"}, {"image": "nginx:latest", "name": "x", "ports": ["80;rm -rf /"]}):
        with pytest.raises(containers.ContainerError):
            asyncio.run(containers.container_create({"id": "s1"}, bad))
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.container_create({"id": "s1"}, {"image": "nginx:latest", "name": "existing"}))
    # prune 确认词
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.image_prune({"id": "s1"}, False, "yes"))
    assert asyncio.run(containers.image_prune({"id": "s1"}, False, "prune"))["ok"]
    # 更新检测：本地 digest 不含远端 → 可更新
    upd = asyncio.run(containers.image_updates({"id": "s1"}))
    assert upd["available"] and upd["items"][0]["status"] == "update"


def test_v122_lifecycle_update_and_compose_deploy(tmp_path, fresh_db, monkeypatch):
    import base64
    calls, scripts = [], []
    async def fake_run(server, args, timeout=15.0):
        calls.append(args)
        if args[0] == "ps":
            return sshutil.RunResult(0, "", "", 5)
        return sshutil.RunResult(0, "ok", "", 5)
    async def fake_script(server, script, timeout=25.0):
        scripts.append(script)
        if "git rev-parse" in script:
            return sshutil.RunResult(0, "abc1234\n", "", 5)
        if "exit 21" in script and "NO_PREV" in script:
            return sshutil.RunResult(21, "", "no prev", 5)
        if "docker compose -f .docker-compose.new.yml config -q" in script and "badstack" in script:
            return sshutil.RunResult(20, "", "yaml invalid", 5)
        return sshutil.RunResult(0, "deployed", "", 5)
    monkeypatch.setattr(containers, "_run", fake_run)
    monkeypatch.setattr(sshutil, "run_script", fake_script)
    # 生命周期与重命名 / 更新限制
    assert asyncio.run(containers.container_lifecycle({"id": "s1"}, "abc123", "pause"))["ok"]
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.container_lifecycle({"id": "s1"}, "abc123", "remove", "nope"))
    assert asyncio.run(containers.container_lifecycle({"id": "s1"}, "abc123", "remove", "REMOVE"))["ok"]
    assert asyncio.run(containers.container_rename({"id": "s1"}, "abc123", "newname"))["ok"]
    res = asyncio.run(containers.container_update({"id": "s1"}, "abc123", 2.0, 1024, "on-failure:5", 256))
    assert res["ok"] and "cpus=2.0" in res["changed"]
    assert "--restart" in calls[-1] and "on-failure:5" in calls[-1]
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.container_update({"id": "s1"}, "abc123", None, None, "", None))
    # Compose 部署 + 校验失败回滚逻辑
    res = asyncio.run(containers.compose_deploy({"id": "s1"}, "/opt/opshub/compose", "demo",
        "services:\n  web:\n    image: nginx:latest\n", "FOO=bar\n", "up", "admin"))
    assert res["ok"] and res["stack"] == "demo"
    script = scripts[-1]
    assert "docker compose -f .docker-compose.new.yml config -q" in script
    assert ".docker-compose.prev.yml" in script and "docker compose up -d --remove-orphans" in script
    assert base64.b64encode(b"services:\n  web:\n    image: nginx:latest\n").decode() in script
    with pytest.raises(containers.ContainerError) as ei:
        asyncio.run(containers.compose_deploy({"id": "s1"}, "/opt/opshub/compose", "badstack", "services: {}", "", "up"))
    assert ei.value.status == 400
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.compose_deploy({"id": "s1"}, "/etc", "demo", "x", "", "up"))
    # 回滚动作脚本
    r = asyncio.run(containers.compose_deploy({"id": "s1"}, "/opt/opshub/compose", "demo", "", "", "rollback"))
    assert r["ok"] and ".docker-compose.prev.yml" in scripts[-1] and "cp .docker-compose.prev.yml docker-compose.yml" in scripts[-1]
    # Git 源部署：使用 GIT_ASKPASS 不把密码写进 URL；commit 解析
    g = asyncio.run(containers.compose_git_deploy({"id": "s1"}, "/opt/opshub/compose", "gitdemo",
        "https://example.com/repo.git", "main", "deploy", "bot", "secretpw"))
    assert g["ok"] and g["commit"] == "abc1234"
    git_scripts = [x for x in scripts if "GIT_ASKPASS=" in x]
    assert git_scripts and "secretpw@" not in "\n".join(git_scripts) and "git clone --depth 1" in git_scripts[-1]
    with pytest.raises(containers.ContainerError):
        asyncio.run(containers.compose_git_deploy({"id": "s1"}, "/opt/opshub/compose", "x", "file:///etc/passwd"))
    # Registry 登录：密码只以 base64 形式出现，不出现在命令明文
    rl = asyncio.run(containers.registry_login({"id": "s1"}, "registry.example.com", "bot", "pw-secret-123"))
    assert rl["ok"]
    reg_script = scripts[-1]
    assert "pw-secret-123" not in reg_script and base64.b64encode(b"pw-secret-123").decode() in reg_script
    # 部署历史落库
    db.compose_deployment_add("s1", "demo", "up", "yaml", "/opt/opshub/compose/demo", True, "ok", "admin")
    rows = db.compose_deployments(server_id="s1", stack="demo")
    assert rows and rows[0]["action"] == "up" and rows[0]["ok"] == 1



def test_v123_host_parsers_and_validations():
    ufw = hostmgr.parse_ufw_status("Status: active\nDefault: deny (incoming), allow (outgoing)\n[ 1] 22/tcp ALLOW IN Anywhere\n[ 2] 443/tcp ALLOW IN 192.0.2.0/24  # web\n")
    assert ufw["active"] and len(ufw["rules"]) == 2 and "443/tcp" in ufw["rules"][1]["rule"]
    df = hostmgr.parse_df("Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/vda1 40000000 20000000 20000000 50% /\n/dev/vdb1 1000000 900000 100000 90% /data\n")
    assert len(df) == 2 and df[1]["mount"] == "/data" and df[1]["use_pct"] == 90
    sm = hostmgr.parse_smart("SMART overall-health self-assessment test result: PASSED\nTemperature: 38 Celsius\nPower_On_Hours 0x0032 099 099 000 Old_age Always - 1234\nReallocated_Sector_Ct 0x0033 100 100 010 Pre-fail Always - 2\nCurrent_Pending_Sector 0x0012 100 100 000 Old_age Always - 1\n")
    assert sm["health"] == "healthy" and sm["temperature_c"] == 38 and sm["power_on_hours"] == 1234
    assert sm["reallocated_sectors"] == 2 and sm["pending_sectors"] == 1
    up = hostmgr.parse_apt_upgradable("Listing...\ncurl/jammy-updates 7.81.0-1ubuntu1.16 amd64 [upgradable from: 7.81.0-1ubuntu1.15]\nopenssl/jammy-security 3.0.2-0ubuntu1.15 amd64 [upgradable from: 3.0.2-0ubuntu1.14]\n")
    assert len(up) == 2 and up[0]["name"] == "curl" and up[0]["installed"] == "7.81.0-1ubuntu1.15"
    with pytest.raises(hostmgr.HostError):
        hostmgr.valid_port_spec("8080; rm -rf /")
    with pytest.raises(hostmgr.HostError):
        hostmgr.valid_port_spec("70000")
    assert hostmgr.valid_port_spec("443/tcp") == "443/tcp"


def test_v123_firewall_apply_rollback_and_keys_packages(monkeypatch):
    scripts = []
    async def fake_script(server, script, timeout=25.0):
        scripts.append(script)
        if "===UFW===" in script:
            return sshutil.RunResult(0, "===UFW===\nStatus: active\nDefault: deny (incoming), allow (outgoing)\n[ 1] 22/tcp ALLOW IN Anywhere\n===FIREWALLD===\n===NFT===\n===IPTABLES===\n", "", 5)
        if "tail -n 1" in script:
            return sshutil.RunResult(0, '{"ts":1,"inverse":"ufw delete allow 8080/tcp","backend":"ufw","action":"allow"}\n', "", 5)
        if "===PM:apt===" in script:
            return sshutil.RunResult(0, "===PM:apt===\n---UPGRADABLE---\ncurl/jammy-updates 7.81.0-1ubuntu1.16 amd64 [upgradable from: 7.81.0-1ubuntu1.15]\n---INSTALLED---\ncurl\t7.81.0-1ubuntu1.15\nbash\t5.1\n", "", 5)
        return sshutil.RunResult(0, "ok output", "", 5)
    monkeypatch.setattr(sshutil, "run_script", fake_script)
    pv = asyncio.run(hostmgr.firewall_preview({"id": "s1"}, "allow", "8080", "tcp", ""))
    assert pv["backend"] == "ufw" and "ufw allow 8080/tcp" in pv["command"]
    pv2 = asyncio.run(hostmgr.firewall_preview({"id": "s1"}, "allow", "8080", "tcp", "192.0.2.10"))
    assert "from 192.0.2.10 to any port 8080/tcp" in pv2["command"]
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.firewall_preview({"id": "s1"}, "allow", "8080", "icmp"))
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.firewall_apply({"id": "s1"}, "allow", "8080", "tcp", "", "nope", "admin"))
    res = asyncio.run(hostmgr.firewall_apply({"id": "s1"}, "allow", "8080", "tcp", "", "APPLY", "admin"))
    assert res["ok"] and "ufw allow 8080/tcp" in res["command"]
    assert any("ufw status numbered >" in x for x in scripts)
    rb = asyncio.run(hostmgr.firewall_rollback({"id": "s1"}, "APPLY"))
    assert rb["ok"] and "ufw delete allow 8080/tcp" in scripts[-1]
    good_key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAbcdefghijklmnopqrstuvwxyz0123456789ABCDEF opshub@test"
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.ssh_key_add({"id": "s1"}, "root", "command=\"rm -rf /\" " + good_key, confirm="ADDKEY"))
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.ssh_key_add({"id": "s1"}, "root", good_key, confirm="yes"))
    r = asyncio.run(hostmgr.ssh_key_add({"id": "s1"}, "root", good_key, confirm="ADDKEY"))
    assert r["ok"] and any("opshub-bak" in x for x in scripts)
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.ssh_key_remove({"id": "s1"}, "root", "1", confirm="nope"))
    r = asyncio.run(hostmgr.ssh_key_remove({"id": "s1"}, "root", "1", confirm="DELKEY"))
    assert r["ok"] and "sed -i 1d" in scripts[-1]
    pk = asyncio.run(hostmgr.packages_overview({"id": "s1"}, "curl"))
    assert pk["manager"] == "apt" and pk["upgradable_count"] == 1 and pk["installed"][0]["name"] == "curl"
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.package_upgrade({"id": "s1"}, "curl;rm -rf /", confirm="UPGRADE"))
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.package_upgrade({"id": "s1"}, "curl", confirm="no"))
    up = asyncio.run(hostmgr.package_upgrade({"id": "s1"}, "curl", confirm="UPGRADE"))
    assert up["ok"] and "apt-get install --only-upgrade -y curl" in scripts[-1]


def test_v123_storage_smart_network_users_timers(monkeypatch):
    async def fake_script(server, script, timeout=25.0):
        if "===DF===" in script:
            return sshutil.RunResult(0, "===DF===\n/dev/vda1 40000000 36000000 4000000 90% /\n===LSBLK===\n{}\n===LVM===\n===ZFS===\n", "", 5)
        if "smartctl -H -A -i" in script:
            return sshutil.RunResult(0, "===DEV:/dev/sda===\nSMART overall-health self-assessment test result: PASSED\nTemperature: 35 Celsius\n", "", 5)
        if "===USERS===" in script:
            return sshutil.RunResult(0, "===USERS===\nroot|0|/root|/bin/bash\nops|1000|/home/ops|/bin/bash\n===GROUPS===\nsudo|27|ops\n===LAST===\nops pts/0\n===KEYS===\n@@ops|2|/home/ops/.ssh/authorized_keys\n", "", 5)
        if "===ADDR===" in script:
            return sshutil.RunResult(0, '===ADDR===\n[{"ifname":"eth0","address":"52:54:00:12:34:56","operstate":"up","mtu":1500,"addr_info":[{"local":"192.0.2.10","prefixlen":24}]}]\n===ROUTE===\ndefault via 192.0.2.1\n===DNS===\nnameserver 192.0.2.53\n===LISTEN===\ntcp LISTEN 0 128 0.0.0.0:22\n', "", 5)
        if "===TIMERS===" in script:
            return sshutil.RunResult(0, "===TIMERS===\nNEXT LEFT LAST PASSED UNIT ACTIVATES\n===SELINUX===\nEnforcing\n===KDUMP===\nkdumpctl 不可用\n", "", 5)
        return sshutil.RunResult(0, "", "", 5)
    monkeypatch.setattr(sshutil, "run_script", fake_script)
    st = asyncio.run(hostmgr.storage_overview({"id": "s1"}))
    assert len(st["high_mounts"]) == 1 and st["high_mounts"][0]["mount"] == "/"
    sm = asyncio.run(hostmgr.smart_devices({"id": "s1"}))
    assert sm["available"] and sm["devices"][0]["health"] == "healthy" and sm["devices"][0]["temperature_c"] == 35
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.smart_short_test({"id": "s1"}, "/dev/sda;reboot", confirm="TEST"))
    with pytest.raises(hostmgr.HostError):
        asyncio.run(hostmgr.smart_short_test({"id": "s1"}, "/dev/sda", confirm="no"))
    assert asyncio.run(hostmgr.smart_short_test({"id": "s1"}, "/dev/sda", confirm="TEST"))["ok"]
    us = asyncio.run(hostmgr.users_overview({"id": "s1"}))
    assert [u["name"] for u in us["users"]] == ["root", "ops"] and us["key_summary"][0]["count"] == 2
    nw = asyncio.run(hostmgr.network_overview({"id": "s1"}))
    assert nw["interfaces"][0]["name"] == "eth0" and nw["interfaces"][0]["addrs"] == ["192.0.2.10/24"]
    tm = asyncio.run(hostmgr.timers_overview({"id": "s1"}))
    assert "Enforcing" in tm["selinux"] and len(tm["timers"]) >= 1


def test_v124_cron_expr_and_task_validation(tmp_path):
    assert cronutil.validate_cron("*/5 * * * *") == "*/5 * * * *"
    assert cronutil.validate_cron("0 3 * * 1-5") == "0 3 * * 1-5"
    assert cronutil.validate_cron("0 0 3 * * *") == "0 0 3 * * *"
    with pytest.raises(cronutil.CronError):
        cronutil.validate_cron("61 * * * *")
    with pytest.raises(cronutil.CronError):
        cronutil.validate_cron("* * *")
    import time as _t
    base = int(_t.mktime((2026, 12, 30, 10, 7, 30, 0, 0, -1)))
    nxt = cronutil.next_run("*/5 * * * *", base)
    assert _t.localtime(nxt).tm_min == 10 and _t.localtime(nxt).tm_sec == 0 and nxt > base
    nxt2 = cronutil.next_run("0 12 * * *", base)
    assert _t.localtime(nxt2).tm_hour == 12 and _t.localtime(nxt2).tm_min == 0
    assert cronutil.is_due("*/5 * * * *", base - 600, base) is True
    assert cronutil.is_due("*/5 * * * *", base - 60, base) is False
    p = tmp_path / "inv.yml"
    p.write_text("tasks:\n  - {id: cron1, name: C, type: refresh, cron: '*/10 * * * *'}\n  - {id: db1, name: DB, type: db_backup, server_id: s1, kind: mysql, database: app, cron: '0 3 * * *'}\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    assert inv.task("cron1")["cron"] == "*/10 * * * *" and inv.task("db1")["type"] == "db_backup"
    bad = tmp_path / "bad.yml"
    bad.write_text("tasks:\n  - {id: c, type: refresh, cron: '99 * * * *'}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        inventory.Inventory(bad)
    bad.write_text("tasks:\n  - {id: c, type: db_backup, server_id: '*'}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        inventory.Inventory(bad)


def test_v124_panel_file_ops_sites_ssl_db_and_guard(tmp_path, fresh_db, monkeypatch):
    root = tmp_path / "files"
    root.mkdir()
    sroot = tmp_path / "sites"
    sroot.mkdir()
    croot = tmp_path / "certs"
    croot.mkdir()
    srv = {"id": "s1", "name": "S1", "host": "127.0.0.1", "transport": "local"}
    roots = [str(root)]
    # 文件写操作限定根目录
    r = asyncio.run(panel.fs_mkdir(srv, str(root), "sub/dir", roots))
    assert r["ok"]
    r = asyncio.run(panel.fs_write(srv, str(root), "sub/dir/a.txt", "hello 世界\nline2\n", roots))
    assert r["bytes"] > 0
    assert (root / "sub/dir/a.txt").read_text(encoding="utf-8").startswith("hello")
    r = asyncio.run(panel.fs_write(srv, str(root), "../escape.txt", "x", roots))
    assert (root / "escape.txt").exists() and not (root.parent / "escape.txt").exists()
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.fs_mkdir(srv, "/etc", "x", roots))
    r = asyncio.run(panel.fs_rename(srv, str(root), "sub/dir/a.txt", "b.txt", roots))
    assert (root / "sub/dir/b.txt").exists()
    r = asyncio.run(panel.fs_chmod(srv, str(root), "sub/dir/b.txt", "600", roots))
    assert r["mode"] == "600"
    r = asyncio.run(panel.fs_search(srv, str(root), "sub", "世界", roots))
    assert r["matches"] and "b.txt" in r["matches"][0]
    r = asyncio.run(panel.fs_archive(srv, str(root), "sub/dir", "pack", roots))
    assert r["ok"] and (root / "sub/dir.tar.gz").exists()
    r = asyncio.run(panel.fs_archive(srv, str(root), "sub/dir.tar.gz", "unpack", roots))
    assert r["ok"] and (root / "sub/dir.tar.gz").exists()
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.fs_delete(srv, str(root), "sub/dir/b.txt", "wrong", roots))
    r = asyncio.run(panel.fs_delete(srv, str(root), "sub/dir/b.txt", "b.txt", roots))
    assert not (root / "sub/dir/b.txt").exists()
    # 站点配置校验与写入
    site = "server {\n    listen 8080;\n    server_name demo.example.com;\n    location / { proxy_pass http://127.0.0.1:3000; }\n}\n"
    with pytest.raises(panel.PanelError):
        panel.validate_site_conf("include /etc/nginx/secret;")
    with pytest.raises(panel.PanelError):
        panel.validate_site_conf("server { proxy_pass file:///etc/passwd; }")
    r = asyncio.run(panel.site_save(srv, str(sroot), "demo", site, [str(sroot)]))
    assert r["ok"] and (sroot / "demo.conf").exists()
    lst = asyncio.run(panel.site_list(srv, [str(sroot)]))
    assert [x["name"] for x in lst["sites"]] == ["demo"]
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.site_delete(srv, str(sroot), "demo", "bad", [str(sroot)]))
    r = asyncio.run(panel.site_delete(srv, str(sroot), "demo", "demo", [str(sroot)]))
    assert not (sroot / "demo.conf").exists()
    # SSL 上传校验与写入
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.ssl_upload(srv, str(croot), "bad", "not a cert", "-----BEGIN " + "PRIVATE KEY-----x", [str(croot)]))
    r = asyncio.run(panel.ssl_issue(srv, "not a domain", "", "/var/www/certbot", True)) if False else None
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.ssl_issue(srv, "bad_domain", "", "/var/www/certbot", True))
    r = asyncio.run(panel.ssl_issue(srv, "demo.example.com", "", "/var/www/certbot", dry_run=True))
    assert r["dry_run"] and "acme.sh --issue -d demo.example.com" in r["command"] and not r["output"]
    # 数据库备份：模拟命令输出，校验确认词与路径
    async def fake_run(server, script, timeout=30.0):
        return sshutil.RunResult(0, "-rw------- 1 root root 1234 Jan 1 file\nfile\n", "", 10)
    monkeypatch.setattr(panel, "_run", fake_run)
    b = asyncio.run(panel.db_backup(srv, "mysql", "app", "", "root", "pw"))
    assert b["ok"] and b["name"].startswith("mysql-app-") and b["file"].startswith("/opt/opshub/backups/")
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.db_backup(srv, "oracle", "app"))
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.db_restore(srv, "mysql", "app", "mysql-app-x.sql.gz", "", "root", "pw", "", root="/opt/opshub/backups"))
    with pytest.raises(panel.PanelError):
        asyncio.run(panel.db_restore(srv, "mysql", "app", "../evil.sql.gz", "", "root", "pw", "app", root="/opt/opshub/backups"))
    # 模板与远程检查
    assert "nginx" in panel.COMPOSE_TEMPLATES and "server" not in panel.COMPOSE_TEMPLATES["nginx"]["yaml"].lower().replace("services", "")
    async def fake_remote(server, script, timeout=15.0):
        return sshutil.RunResult(0, "RCLONE_MISSING\n", "", 5)
    monkeypatch.setattr(panel, "_run", fake_remote)
    rc = asyncio.run(panel.remote_check(srv))
    assert rc["available"] is False
    # 配置默认值/非法值
    p = tmp_path / "inv.yml"
    p.write_text("servers:\n  - {id: s1, host: 192.0.2.10}\nbackup_targets:\n  - {id: t1, type: s3, remote: 'bucket/opshub'}\n", encoding="utf-8")
    inv = inventory.Inventory(p)
    assert inv.file_roots() == ["/opt/opshub/files"] and inv.backup_root() == "/opt/opshub/backups" and inv.backup_targets()[0]["type"] == "s3"
    p.write_text("servers: []\nbackup_targets:\n  - {id: t1, type: ftp}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        inventory.Inventory(p)


def test_v125_v126_agent_ddns_sla_and_widgets(fresh_db, monkeypatch):
    for t in ("agent_tokens", "agent_reports", "metrics", "service_checks"):
        db.ex(f"DELETE FROM {t}")
    import time as _t
    raw = edge.TOKEN_PREFIX + "testtoken1234567890"
    db.agent_token_add(edge.token_hash(raw), raw[:22], "s1", "测试机", int(_t.time()))
    r = edge.report(raw, "192.0.2.5", {"server_id": "spoof", "data": {"cpu": 12.5, "mem_pct": 40, "disk_pct": 55, "load1": 0.4, "hostname": "box", "os": "Linux"}})
    assert r["ok"] and r["server_id"] == "s1"
    row = db.q1("SELECT * FROM metrics WHERE server_id='s1'")
    assert row and row["cpu"] == 12.5 and row["mem_pct"] == 40
    assert edge.report("bad-token", "192.0.2.5", {"data": {}})["ok"] is False
    assert len(edge.list_agents()["agents"]) == 1 and edge.list_agents()["agents"][0]["online"] is True
    db.ex("DELETE FROM agent_tokens"); db.ex("DELETE FROM agent_reports")  # noqa: E702
    # DDNS 预览参数校验
    with pytest.raises(ValueError):
        edge.ddns_update("bad", "example.com", "home.example.com", "A", "", "192.0.2.1")
    with pytest.raises(ValueError):
        edge.ddns_update("cloudflare", "example.com", "home.example.com", "MX", "", "192.0.2.1")
    d = edge.ddns_update("cloudflare", "zoneid", "recid", "A", "", "192.0.2.10", dry_run=True)
    assert d["ok"] and "api.cloudflare.com" in d["command"] and d["ip"] == "192.0.2.10"
    # SLA 统计
    _now = int(_t.time())
    db.ex("INSERT INTO service_checks(service_key, ts, ok, latency_ms) VALUES('s1/web', ?, 1, 5), ('s1/web', ?, 0, 9)", (_now - 10, _now))
    sla = edge.sla_summary(30)
    assert sla["services"][0]["checks"] == 2 and sla["services"][0]["uptime_pct"] == 50.0
    # Widget SDK：20 模板、JSONPath、SSRF、缓存
    assert len(widgets.WIDGET_TEMPLATES) >= 168 and "adguard" in widgets.WIDGET_TEMPLATES
    assert widgets.extract_json({"data": {"result": [1, 2, 3], "x": 7}}, "data.result.length") == 3
    assert widgets.extract_json({"items": [{"name": "a"}, {"name": "b"}]}, "items[1].name") == "b"
    assert widgets.extract_json({"a": 1}, "missing.x") is None
    for bad in ("http://127.0.0.1:9000/api", "http://localhost/x", "http://10.0.0.2/x", "file:///etc/passwd", "http://192.168.1.1/x"):
        with pytest.raises(ValueError):
            widgets.validate_widget_url(bad)
    assert widgets.validate_widget_url("http://127.0.0.1:9000/api", allow_private=True).startswith("http://127.0.0.1")
    assert widgets.validate_widget_url("https://example.com/api")
    ws = widgets.normalize_widgets([{"id": "w1", "name": "Demo", "url": "http://127.0.0.1:1/x", "allow_private": True,
                                     "fields": [{"key": "n", "label": "数量", "jsonpath": "data.count"}], "cache_ttl": 60}])
    calls = []
    class FakeResp:
        status_code = 200
        def json(self): return {"data": {"count": 42}}
    class FakeClient:
        async def request(self, method, url, headers=None):
            calls.append((method, url))
            return FakeResp()
    async def run():
        a = await widgets.fetch_widget(ws[0], FakeClient(), now=1000)
        b = await widgets.fetch_widget(ws[0], FakeClient(), now=1010)
        c = await widgets.fetch_widget(ws[0], FakeClient(), now=2000)
        return a, b, c
    a, b, c = asyncio.run(run())
    assert a["fields"]["n"]["value"] == 42 and b["cached"] is True and c["cached"] is False and len(calls) == 2


def test_v128_platform_metrics_sessions_export_and_widgets(tmp_path, fresh_db, monkeypatch):
    import time as _t
    from fastapi.testclient import TestClient
    import app as app_mod
    for t in ("agent_tokens", "agent_reports", "sessions", "service_checks"):
        db.ex(f"DELETE FROM {t}")
    p = tmp_path / "inv.yml"
    p.write_text(
        "site:\n  name: 测试站\n  public_url: https://ops.example.com\n"
        "servers:\n  - id: s1\n    name: S1\n    host: 192.0.2.10\n"
        "    services:\n      - {id: web, name: Web, health_url: 'http://127.0.0.1:1'}\n"
        "notifications:\n  - {id: n1, type: webhook, url: 'https://example.com/hook', headers: {Authorization: 'Bearer secret-token'}}\n"
        "retention:\n  audit: 30\n  events: 60\n"
        "widgets:\n  - id: w1\n    name: 内网看板\n    url: 'http://127.0.0.1:9000/api'\n    allow_private: true\n    fields: [{key: n, label: 数量, jsonpath: 'data.count'}]\n", encoding="utf-8")
    inv = inventory.Inventory(p); col = collector.Collector(inv)  # noqa: E702
    col.online["s1"] = True; col.latest["s1"] = {"ts": int(_t.time()), "cpu": 12.0, "mem_pct": 30.0, "disk_pct": 50.0}  # noqa: E702
    col.health["s1/web"] = {"ok": True, "latency_ms": 8}
    monkeypatch.setattr(app_mod, "inv", inv); monkeypatch.setattr(app_mod, "coll", col); monkeypatch.setattr(app_mod, "SECURE_COOKIES", False)  # noqa: E702
    assert inv.retention()["audit"] == 30 and inv.retention()["metrics"] == 7
    # 公开 metrics
    c0 = TestClient(app_mod.app)
    r = c0.get("/metrics")
    assert r.status_code == 200 and "opshub_server_online{server=\"s1\"} 1" in r.text and "opshub_service_up" in r.text
    assert "webhook" not in r.text and "secret-token" not in r.text
    # 管理员登录
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("admin128", auth.hash_password("admin-pass-123"), "admin", 1, int(_t.time())))
    c = TestClient(app_mod.app)
    assert c.post("/api/login", json={"username": "admin128", "password": "admin-pass-123"}).status_code == 200
    me = c.get("/api/me").json(); c.headers.update({"X-CSRF-Token": me["csrf_token"]})  # noqa: E702
    # 会话列表 / 保留策略
    ss = c.get("/api/sessions").json()["sessions"]; assert len(ss) >= 1 and len(ss[0]["id"]) == 16  # noqa: E702
    assert c.get("/api/settings/retention").json()["retention"]["events"] == 60
    # 脱敏导出清单
    r = c.get("/api/export/inventory"); assert r.status_code == 200 and "***REDACTED***" in r.text and "secret-token" not in r.text  # noqa: E702
    # Agent 安装脚本与列表
    r = c.post("/api/agents/s1/script", json={}); assert r.status_code == 200 and r.json()["token"].startswith("opshub_agent_") and "/api/agent/report" in r.json()["script"]  # noqa: E702
    assert len(c.get("/api/agents").json()["agents"]) >= 1
    assert len(c.get("/api/widgets/templates").json()["templates"]) >= 168
    # DDNS 预览
    r = c.post("/api/ddns/preview", json={"provider": "cloudflare", "zone": "z", "record": "r", "record_type": "A", "ip": "192.0.2.88"})
    assert r.status_code == 200 and r.json()["ip"] == "192.0.2.88"
    assert c.post("/api/ddns/preview", json={"provider": "bad", "zone": "z", "record": "r"}).status_code == 400
    r = c.get("/api/sla?days=30"); assert r.status_code == 200 and "services" in r.json()  # noqa: E702
    # 踢出会话（先重建一个客户端）
    victim = TestClient(app_mod.app)
    assert victim.post("/api/login", json={"username": "admin128", "password": "admin-pass-123"}).status_code == 200
    rows = c.get("/api/sessions").json()["sessions"]
    target = rows[0] if len(rows) == 1 else rows[1]
    rr = c.delete(f"/api/sessions/{target['id']}"); assert rr.status_code == 200  # noqa: E702


def test_v129_automation_acl_vars_procedures_batch_ddns_and_probes(tmp_path, fresh_db, monkeypatch):
    pass
    for t in ("server_acl", "deploy_vars", "procedures", "procedure_runs", "ddns_records", "ddns_history", "server_groups", "bookmarks", "vault_items"):
        db.ex(f"DELETE FROM {t}")
    db.kv_set("acl_enabled", "0")
    # 变量：普通明文可见，密钥进 vault 不回显；render_vars 可注入
    v1 = automation.var_set("app", "APP_ENV", "production", False, "admin")
    automation.var_set("app", "DB_PASSWORD", "super-secret-pw", True, "admin")
    assert v1["value"] if "value" in v1 else True
    pub = automation.vars_public()
    assert any(v["key"] == "DB_PASSWORD" and v["is_secret"] and v["value"] == "" for v in pub)
    assert "DB_PASSWORD=super-secret-pw" in automation.render_vars("app")
    assert "APP_ENV=production" in automation.render_vars("app")
    with pytest.raises(ValueError):
        automation.var_set("app", "bad key", "x", False, "admin")
    # 分组 / 书签
    gid = db.group_upsert("prod", ["s1"]); assert gid > 0 and db.group_list()[0]["name"] == "prod"  # noqa: E702
    bid = db.bookmark_add("文档", "https://example.com/docs", "常用")
    assert db.bookmark_list()[0]["title"] == "文档" and db.bookmark_delete(bid) is True
    # Procedure：单步骤 + 失败中止
    async def fake_refresh(sid):
        return {"id": sid}
    async def fake_script(server, script, timeout=25.0):
        return sshutil.RunResult(0, "ok", "", 5)

    # 用简单假 coll 运行 procedure
    class FakeInv:
        def servers(self): return [{"id": "s1", "name": "S1", "host": "192.0.2.10"}]
        def server(self, sid): return self.servers()[0] if sid == "s1" else None
    class FakeColl:
        inv = FakeInv()
        async def refresh_server(self, sid): return {"id": sid}
    monkeypatch.setattr(sshutil, "run_script", fake_script)
    pid_c = db.procedure_add("c", "", json.dumps([{"type": "refresh", "server_id": "s1"}, {"type": "wait", "seconds": 0}]))
    pid_b = db.procedure_add("bad", "", json.dumps([{"type": "quick", "server_id": "s1", "cmd": "echo ok"}, {"type": "nope"}]))
    r = asyncio.run(automation.run_procedure(FakeColl(), db.procedure_get(pid_c), "admin"))
    assert r["ok"] and "刷新" in r["detail"] and len(db.procedure_runs(pid_c)) == 1
    r = asyncio.run(automation.run_procedure(FakeColl(), db.procedure_get(pid_b), "admin"))
    assert not r["ok"]  # 未知步骤失败并中止
    # 跨服批量：确认词、按标签选中、stack + unit 模拟
    batch_calls = []
    async def fake_stack(server, stack, action):
        batch_calls.append((server["id"], stack, action))
        return {"ok_count": 1, "total": 1}
    monkeypatch.setattr(containers, "stack_action", fake_stack)
    class BatchInv:
        def servers(self): return [{"id": "s1", "name": "S1", "tags": ["prod"], "host": "192.0.2.10"}, {"id": "s2", "name": "S2", "tags": ["dev"], "host": "192.0.2.11"}]
    class BatchColl:
        inv = BatchInv()
    with pytest.raises(ValueError):
        asyncio.run(automation.batch_resources(BatchColl(), {"action": "restart", "tags": ["prod"], "stacks": ["web"], "confirm": "bad"}, "admin"))
    res = asyncio.run(automation.batch_resources(BatchColl(), {"action": "restart", "tags": ["prod"], "stacks": ["web"], "confirm": "RESTART"}, "admin"))
    assert res["ok"] and batch_calls == [("s1", "web", "restart")] and res["ok_count"] == 1
    # DDNS 实际调用（mock httpx）与历史
    class FakeResp:
        status_code = 200
        content = b'{"success": true}'
        text = '{"success": true}'
        def json(self): return {"success": True}
    class FakeClient:
        def __init__(self, *a, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def put(self, url, headers=None, json=None):
            FakeClient.last = (url, headers, json)
            return FakeResp()
        async def get(self, url, **kw):
            class R:
                text = "192.0.2.200"
            return R()
    monkeypatch.setattr(automation.httpx, "AsyncClient", FakeClient)
    rec_id = db.ddns_add("cloudflare", "zone123", "rec456", "A", "home.example.com", 7)
    rr = asyncio.run(automation.ddns_apply(db.ddns_get(rec_id), {"password": "cf-token"}, "192.0.2.77"))
    assert rr["ok"] and "zones/zone123/dns_records/rec456" in FakeClient.last[0] and FakeClient.last[2]["content"] == "192.0.2.77"
    db.ddns_result(rec_id, rr["ip"], True, "updated")
    assert db.ddns_history(rec_id)[0]["ip"] == "192.0.2.77" and db.ddns_get(rec_id)["last_ok"] == 1
    # 新协议探针：Memcached/IMAP/POP3/AMQP 用本地假服务，UDP 只验证不抛异常
    async def fake_server(kind):
        async def handler(reader, writer):
            if kind == "memcached":
                await reader.readline(); writer.write(b"VERSION 1.6.0\\r\\n")  # noqa: E702
            elif kind == "imap":
                writer.write(b"* OK IMAP ready\\r\\n")
            elif kind == "pop3":
                writer.write(b"+OK POP3 ready\\r\\n")
            else:
                await reader.read(8); writer.write(b"AMQP\\x00\\x00\\x09\\x01")  # noqa: E702
            await writer.drain(); writer.close()  # noqa: E702
        srv = await asyncio.start_server(handler, "127.0.0.1", 0)
        return srv, srv.sockets[0].getsockname()[1]
    async def probe_all():
        out = {}
        for kind, typ in (("memcached", "memcached"), ("imap", "imap"), ("pop3", "pop3"), ("amqp", "amqp")):
            srv, port = await fake_server(kind)
            out[typ] = await collector.Collector.__new__(collector.Collector)._probe_service({}, {"type": typ, "target_host": "127.0.0.1", "port": port})
            srv.close(); await srv.wait_closed()  # noqa: E702
        return out
    out = asyncio.run(probe_all())
    assert all(v[0] for v in out.values()), out
    u = asyncio.run(collector.Collector.__new__(collector.Collector)._probe_service({}, {"type": "udp", "target_host": "127.0.0.1", "port": 9}))
    assert isinstance(u[0], bool)


def test_v129_acl_filter_and_api_endpoints(tmp_path, fresh_db, monkeypatch):
    import time as _t
    from fastapi.testclient import TestClient
    import app as app_mod
    for t in ("server_acl", "deploy_vars", "procedures", "procedure_runs", "ddns_records", "ddns_history", "server_groups", "bookmarks"):
        db.ex(f"DELETE FROM {t}")
    db.kv_set("acl_enabled", "0")
    p = tmp_path / "inv.yml"
    p.write_text(
        "site:\n  name: 测试站\n"
        "servers:\n"
        "  - id: s1\n    name: S1\n    host: 192.0.2.10\n    tags: [prod]\n"
        "  - id: s2\n    name: S2\n    host: 192.0.2.11\n    tags: [dev]\n"
        "    services:\n      - {id: web, name: Web, health_url: 'http://127.0.0.1:1'}\n", encoding="utf-8")
    inv = inventory.Inventory(p); col = collector.Collector(inv)  # noqa: E702
    monkeypatch.setattr(app_mod, "inv", inv); monkeypatch.setattr(app_mod, "coll", col); monkeypatch.setattr(app_mod, "SECURE_COOKIES", False)  # noqa: E702
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("admin129", auth.hash_password("admin-pass-123"), "admin", 1, int(_t.time())))
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("op129", auth.hash_password("operator-pass-1"), "operator", 1, int(_t.time())))
    c = TestClient(app_mod.app)
    assert c.post("/api/login", json={"username": "admin129", "password": "admin-pass-123"}).status_code == 200
    c.headers.update({"X-CSRF-Token": c.get("/api/me").json()["csrf_token"]})
    r = c.post("/api/acl/rules", json={"username": "op129", "tag": "prod"})
    assert r.status_code == 200 and r.json()["rules"][0]["tag"] == "prod"
    assert c.post("/api/acl/toggle", json={"enabled": True}).json()["enabled"] is True
    assert c.get("/api/acl").json()["enabled"] is True
    op = TestClient(app_mod.app)
    assert op.post("/api/login", json={"username": "op129", "password": "operator-pass-1"}).status_code == 200
    op.headers.update({"X-CSRF-Token": op.get("/api/me").json()["csrf_token"]})
    ov = op.get("/api/overview").json(); assert [s["id"] for s in ov["servers"]] == ["s1"]  # noqa: E702
    assert op.get("/api/servers/s2").status_code == 403
    assert op.get("/api/servers/s1").status_code == 200
    assert [s["id"] for s in op.get("/api/servers").json()["servers"]] == ["s1"]
    # 变量 API：secret 不回显
    r = c.post("/api/vars", json={"scope": "app", "key": "SECRET_K", "value": "topsecret", "is_secret": True})
    assert r.status_code == 200 and r.json()["variable"]["is_secret"] is True
    pub = c.get("/api/vars").json()["variables"]
    assert pub[0]["value"] == "" and pub[0]["vault_id"]
    # Procedure API 校验/运行
    assert c.post("/api/procedures", json={"name": "bad", "steps": [{"type": "nope"}]}).status_code == 400
    r = c.post("/api/procedures", json={"name": "p1", "steps": [{"type": "wait", "seconds": 0}]})
    assert r.status_code == 200
    pr = c.post(f"/api/procedures/{r.json()['id']}/run", json={}); assert pr.status_code == 200 and pr.json()["ok"] is True  # noqa: E702
    # 分组/书签/搜索
    assert c.post("/api/groups", json={"name": "prod", "server_ids": ["s1"]}).status_code == 200
    assert c.get("/api/groups").json()["groups"][0]["name"] == "prod"
    assert c.post("/api/bookmarks", json={"title": "Docs", "url": "https://example.com/docs"}).status_code == 200
    sr = c.get("/api/search?q=prod").json()["results"]; assert any(x["type"] == "server" for x in sr)  # noqa: E702
    # DDNS 记录新增/列表/删除
    r = c.post("/api/ddns", json={"provider": "cloudflare", "zone": "z1", "record": "r1", "record_type": "A", "sub_domain": "home.example.com"})
    assert r.status_code == 200
    did = r.json()["id"]; assert len(c.get("/api/ddns").json()["records"]) == 1  # noqa: E702
    assert c.delete(f"/api/ddns/{did}").status_code == 200
    # 关闭 ACL 后重新可见
    c.post("/api/acl/toggle", json={"enabled": False})
    assert len(op.get("/api/servers").json()["servers"]) == 2


def test_v130_openapi_recovery_codes_and_widget_registry(monkeypatch):
    import time as _t
    from fastapi.testclient import TestClient
    import app as app_mod
    import providers
    db.ex("INSERT INTO users(username, password_hash, role, active, created_at) VALUES(?,?,?,?,?)",
          ("recover130", auth.hash_password("recover-pass-123"), "admin", 1, int(_t.time())))
    user = db.q1("SELECT * FROM users WHERE username=?", ("recover130",))
    codes = auth.generate_recovery_codes(user["id"], 4)
    assert len(codes) == 4 and auth.recovery_code_status(user["id"])["unused"] == 4
    assert auth.verify_recovery_code(user["id"], codes[0].lower()) is True
    assert auth.verify_recovery_code(user["id"], codes[0]) is False
    assert auth.recovery_code_status(user["id"])["unused"] == 3
    c = TestClient(app_mod.app)
    monkeypatch.delenv("OPSHUB_ENABLE_DOCS", raising=False)
    assert c.get("/api/openapi.json").status_code == 404
    monkeypatch.setenv("OPSHUB_ENABLE_DOCS", "1")
    r = c.get("/api/openapi.json")
    assert r.status_code == 200 and "/api/overview" in r.json()["paths"]
    assert len(providers.list_providers()) >= 119
    assert len(widgets.ALL_WIDGET_NAMES) >= 168
