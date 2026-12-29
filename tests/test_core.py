import asyncio
import json
import os
import re
import sqlite3
from pathlib import Path

import pyotp
import pytest

import auth
import containers
import db
import diag
import files
import inventory
import metrics
import notify
import schemas
import sshutil
import vault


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
