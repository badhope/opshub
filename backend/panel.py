"""v1.24.0 1Panel 能力：受管文件写操作、Nginx 站点、SSL、数据库备份/恢复、远程备份目标与 Compose 模板。"""
from __future__ import annotations

import base64
import posixpath
import re
import shlex
import time

import sshutil

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
DOMAIN_RE = re.compile(r"^(?:\*\.)?[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
DB_NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_$-]{0,63}$")
MODE_RE = re.compile(r"^[0-7]{3,4}$")
MAX_WRITE = 1024 * 1024


class PanelError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _norm_root(root: str, roots: list[str]) -> str:
    r = str(root or "").strip().rstrip("/")
    allowed = [str(x).rstrip("/") for x in roots]
    if not r or r not in allowed:
        raise PanelError(403, "目录不在受管根目录白名单内")
    return r


def _norm_rel(path: str) -> str:
    raw = str(path or "").strip()
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        raise PanelError(400, "路径非法")
    p = posixpath.normpath("/" + raw.replace("\\", "/"))
    if p == "/" or "/../" in (p + "/"):
        raise PanelError(400, "路径不能为空且不允许 ..")
    return p.lstrip("/")


def _full(root: str, rel: str) -> tuple[str, str]:
    r = _norm_rel(rel)
    return r, f"{root.rstrip('/')}/{r}"


async def _run(server: dict, script: str, timeout: float = 30.0) -> sshutil.RunResult:
    return await sshutil.run_script(server, script, timeout=timeout)


def _check(res: sshutil.RunResult, label: str) -> str:
    if res.timed_out:
        raise PanelError(504, f"{label}超时")
    if res.rc != 0:
        raise PanelError(400, (res.err or res.out or f"{label}失败").strip()[:400])
    return (res.out or "").strip()


async def fs_mkdir(server: dict, root: str, rel: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    out = _check(await _run(server, f"mkdir -p {shlex.quote(full)} && echo ok"), "新建目录")
    return {"ok": True, "path": full, "output": out}


async def fs_write(server: dict, root: str, rel: str, content: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    data = str(content if content is not None else "").encode("utf-8")
    if len(data) > MAX_WRITE:
        raise PanelError(400, "写入内容不能超过 1MB")
    b64 = base64.b64encode(data).decode("ascii")
    script = f"mkdir -p {shlex.quote(posixpath.dirname(full))} && printf '%s' {shlex.quote(b64)} | base64 -d > {shlex.quote(full)}.opshub-tmp && mv {shlex.quote(full)}.opshub-tmp {shlex.quote(full)} && echo ok"
    out = _check(await _run(server, script), "写入文件")
    return {"ok": True, "path": full, "bytes": len(data), "output": out}


async def fs_rename(server: dict, root: str, rel: str, new_name: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    nn = str(new_name or "").strip()
    if not NAME_RE.match(nn):
        raise PanelError(400, "新名称非法")
    target = posixpath.join(posixpath.dirname(full), nn)
    out = _check(await _run(server, f"mv {shlex.quote(full)} {shlex.quote(target)} && echo ok"), "重命名")
    return {"ok": True, "path": target, "output": out}


async def fs_delete(server: dict, root: str, rel: str, confirm: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    base = posixpath.basename(rel)
    if str(confirm or "").strip() not in (base, "DELETE"):
        raise PanelError(400, "删除需要输入确认词 DELETE 或文件/目录名")
    script = f'''if [ -d {shlex.quote(full)} ] && [ ! -L {shlex.quote(full)} ]; then rm -rf -- {shlex.quote(full)}; else rm -f -- {shlex.quote(full)}; fi; echo ok'''
    out = _check(await _run(server, script), "删除")
    return {"ok": True, "path": full, "output": out}


async def fs_chmod(server: dict, root: str, rel: str, mode: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    m = str(mode or "").strip()
    if not MODE_RE.match(m):
        raise PanelError(400, "权限模式非法（如 644 / 755）")
    out = _check(await _run(server, f"chmod {m} {shlex.quote(full)} && echo ok"), "修改权限")
    return {"ok": True, "path": full, "mode": m, "output": out}


async def fs_archive(server: dict, root: str, rel: str, action: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    if action == "pack":
        arc = full.rstrip("/") + ".tar.gz"
        script = f"tar -czf {shlex.quote(arc)} -C {shlex.quote(posixpath.dirname(full))} {shlex.quote(posixpath.basename(full))} && echo {shlex.quote(arc)}"
        out = _check(await _run(server, script, timeout=60), "压缩")
        return {"ok": True, "archive": arc, "output": out}
    if action == "unpack":
        if not full.endswith((".tar.gz", ".tgz")):
            raise PanelError(400, "仅支持 .tar.gz / .tgz 解压")
        dest = full[:-7] if full.endswith(".tar.gz") else full[:-4]
        # 先列出归档成员，拒绝绝对路径与 ..
        check_script = f"tar -tzf {shlex.quote(full)} | awk 'BEGIN{{bad=0}} /^\\// || /\\.\\./ || /^~/{{\"bad=1\"}} END{{exit bad}}'"
        _check(await _run(server, check_script), "归档路径安全检查")
        out = _check(await _run(server, f"mkdir -p {shlex.quote(dest)} && tar -xzf {shlex.quote(full)} -C {shlex.quote(dest)} && echo ok", timeout=60), "解压")
        return {"ok": True, "dest": dest, "output": out}
    raise PanelError(400, "仅支持 pack / unpack")


async def fs_search(server: dict, root: str, rel: str, q: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    rel, full = _full(root, rel)
    term = str(q or "").strip()
    if not term or len(term) > 120 or any(c in term for c in "\x00\n\r"):
        raise PanelError(400, "搜索词不能为空且不超过 120 字符")
    script = f"grep -RIn --max-count=5 -- {shlex.quote(term)} {shlex.quote(full)} 2>/dev/null | head -80"
    res = await _run(server, script, timeout=30)
    return {"matches": [x for x in (res.out or "").splitlines() if x][:80]}


# ---------------- 网站管理（受管 Nginx 站点） ----------------

async def site_list(server: dict, roots: list[str]) -> dict:
    out = []
    for root in roots:
        root = _norm_root(root, roots)
        res = await _run(server, f"find {shlex.quote(root)} -maxdepth 1 -name '*.conf' -type f 2>/dev/null | sort | head -100", timeout=15)
        for line in (res.out or "").splitlines():
            line = line.strip()
            if not line:
                continue
            out.append({"name": posixpath.basename(line)[:-5], "root": root, "path": line})
    return {"sites": out}


def validate_site_conf(text: str) -> str:
    t = str(text or "")
    if not t.strip() or len(t) > 65536:
        raise PanelError(400, "站点配置不能为空且不超过 64KB")
    if not re.search(r"\bserver\s*\{", t):
        raise PanelError(400, "站点配置必须包含 server { ... } 块")
    if re.search(r"</?script|;\s*\n?\s*include\s+/etc/nginx|proxy_pass\s+file:|root\s+/;", t, re.I):
        raise PanelError(400, "站点配置包含危险指令")
    return t


async def site_save(server: dict, root: str, name: str, content: str, roots: list[str], reload: bool = False) -> dict:
    root = _norm_root(root, roots)
    name = str(name or "").strip().removesuffix(".conf")
    if not NAME_RE.match(name):
        raise PanelError(400, "站点名非法（字母数字与 _ . -）")
    text = validate_site_conf(content)
    full = f"{root}/{name}.conf"
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    script = ["set -e", f"f={shlex.quote(full)}", "if [ -f \"$f\" ]; then cp \"$f\" \"$f.bak.$(date +%s)\"; fi",
              f"printf '%s' {shlex.quote(b64)} | base64 -d > \"$f.tmp\"",
              "if command -v nginx >/dev/null 2>&1; then w=$(mktemp); printf 'pid /tmp/opshub-nginx-test.pid;\nerror_log stderr;\nevents {}\nhttp {\n    access_log off;\n    include %s;\n}\n' \"$f.tmp\" > \"$w\"; if ! out=$(nginx -t -c \"$w\" -p /tmp 2>&1); then rm -f \"$w\" \"$f.tmp\"; printf '%s\\n' \"$out\" >&2; exit 20; fi; rm -f \"$w\"; fi",
              "mv \"$f.tmp\" \"$f\"",
              "if command -v nginx >/dev/null 2>&1 && [ " + ("1" if reload else "0") + " = 1 ]; then nginx -s reload 2>&1 || true; fi",
              "echo ok"]
    res = await _run(server, "\n".join(script), timeout=30)
    if res.rc != 0:
        raise PanelError(400 if res.rc == 20 else 502, (res.err or res.out or "保存站点配置失败").strip()[:500])
    return {"ok": True, "name": name, "path": full, "reloaded": bool(reload), "output": _check(res, "保存站点")[:300]}


async def site_delete(server: dict, root: str, name: str, confirm: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    name = str(name or "").strip().removesuffix(".conf")
    if not NAME_RE.match(name):
        raise PanelError(400, "站点名非法")
    if str(confirm or "").strip() not in (name, "DELETE"):
        raise PanelError(400, "删除站点需要输入站点名或 DELETE")
    full = f"{root}/{name}.conf"
    script = ["set -e", f"f={shlex.quote(full)}", "[ -f \"$f\" ] || { echo 站点不存在 >&2; exit 2; }",
              "cp \"$f\" \"$f.bak.$(date +%s)\"", "if command -v nginx >/dev/null 2>&1; then rm -f \"$f\" && nginx -t 2>&1 >/dev/null || { cp \"$f.bak.$(date +%s)\" \"$f\" 2>/dev/null || true; }; fi",
              "rm -f \"$f\"", "echo ok"]
    res = await _run(server, "\n".join(script), timeout=20)
    if res.rc != 0:
        raise PanelError(400, (res.err or res.out or "删除站点失败").strip()[:300])
    return {"ok": True, "name": name, "deleted": full}


# ---------------- SSL 证书 ----------------

async def ssl_list(server: dict, roots: list[str]) -> dict:
    certs = []
    for root in roots:
        root = _norm_root(root, roots)
        script = f'''if [ -d {shlex.quote(root)} ]; then for f in {shlex.quote(root)}/*.crt {shlex.quote(root)}/*.pem; do [ -f "$f" ] || continue; echo "===FILE:$f==="; openssl x509 -in "$f" -noout -subject -issuer -dates 2>/dev/null | head -6; done; fi'''
        res = await _run(server, script, timeout=20)
        cur = ""
        buf = []
        for line in (res.out or "").splitlines():
            if line.startswith("===FILE:") and line.endswith("==="):
                if cur:
                    certs.append(_parse_cert(cur, buf))
                cur, buf = line[8:-3], []
            elif cur:
                buf.append(line)
        if cur:
            certs.append(_parse_cert(cur, buf))
    return {"certificates": certs, "roots": roots}


def _parse_cert(path: str, lines: list[str]) -> dict:

    subj = next((x.split("=", 1)[1].strip() for x in lines if x.startswith("subject=")), "")
    issuer = next((x.split("=", 1)[1].strip() for x in lines if x.startswith("issuer=")), "")
    not_after = next((x.split("=", 1)[1].strip() for x in lines if x.startswith("notAfter=")), "")
    return {"path": path, "name": posixpath.basename(path), "subject": subj, "issuer": issuer, "not_after": not_after}


async def ssl_upload(server: dict, root: str, name: str, cert: str, key: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    name = str(name or "").strip().removesuffix(".crt").removesuffix(".pem")
    if not NAME_RE.match(name):
        raise PanelError(400, "证书名称非法")
    c, k = str(cert or "").strip(), str(key or "").strip()
    if "-----BEGIN CERTIFICATE-----" not in c or len(c) > 131072:
        raise PanelError(400, "证书必须是 PEM 格式且不超过 128KB")
    if "-----BEGIN" not in k or "PRIVATE KEY-----" not in k or len(k) > 131072:
        raise PanelError(400, "私钥必须是 PEM 格式且不超过 128KB")
    script = ["set -e", f"mkdir -p {shlex.quote(root)}"]
    for fn, content, mode in ((f"{root}/{name}.crt", c, "644"), (f"{root}/{name}.key", k, "600")):
        b64 = base64.b64encode((content + "\n").encode()).decode("ascii")
        script.append(f"printf '%s' {shlex.quote(b64)} | base64 -d > {shlex.quote(fn)}.tmp && chmod {mode} {shlex.quote(fn)}.tmp && mv {shlex.quote(fn)}.tmp {shlex.quote(fn)}")
    script.append("openssl x509 -in " + shlex.quote(f"{root}/{name}.crt") + " -noout -subject -dates 2>&1 | head -5")
    res = await _run(server, "\n".join(script), timeout=20)
    if res.rc != 0:
        raise PanelError(400, (res.err or res.out or "保存证书失败").strip()[:300])
    return {"ok": True, "name": name, "cert_path": f"{root}/{name}.crt", "key_path": f"{root}/{name}.key", "output": (res.out or "").strip()[:400]}


async def ssl_issue(server: dict, domain: str, email: str, webroot: str, dry_run: bool = True) -> dict:
    dom = str(domain or "").strip().lower()
    if not DOMAIN_RE.match(dom) or len(dom) > 200:
        raise PanelError(400, "域名格式非法")
    email = str(email or "").strip()
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise PanelError(400, "邮箱格式非法")
    webroot = str(webroot or "/var/www/certbot").strip()
    if not webroot.startswith("/") or ".." in webroot or not re.match(r"^/[A-Za-z0-9_./-]{1,160}$", webroot):
        raise PanelError(400, "webroot 路径非法")
    cmd = f"acme.sh --issue -d {shlex.quote(dom)} -w {shlex.quote(webroot)} --keylength ec-256"
    if email:
        cmd += f" --accountemail {shlex.quote(email)}"
    out = ""
    if not dry_run:
        script = f"if ! command -v acme.sh >/dev/null 2>&1; then echo 'acme.sh 未安装（安装后会以 --issue 方式申请）' >&2; exit 2; fi; {cmd}"
        res = await _run(server, script, timeout=180)
        if res.rc != 0:
            raise PanelError(400, (res.err or res.out or "ACME 申请失败").strip()[:400])
        out = _check(res, "ACME 申请")
    return {"ok": True, "domain": dom, "dry_run": bool(dry_run), "command": cmd, "output": out}


# ---------------- 数据库备份 / 恢复 ----------------

async def db_backup(server: dict, kind: str, dbname: str, container: str = "", username: str = "",
                    password: str = "", root: str = "/opt/opshub/backups") -> dict:
    kind = str(kind or "mysql").lower()
    if kind not in ("mysql", "postgresql", "redis"):
        raise PanelError(400, "仅支持 mysql / postgresql / redis")
    if dbname and not DB_NAME_RE.match(dbname):
        raise PanelError(400, "数据库名非法")
    if container and not NAME_RE.match(container):
        raise PanelError(400, "容器名非法")
    root = str(root or "/opt/opshub/backups").strip()
    if not root.startswith("/") or ".." in root or not re.match(r"^/[A-Za-z0-9_./-]{1,160}$", root):
        raise PanelError(400, "备份目录非法")
    ts = time.strftime("%Y%m%d-%H%M%S")
    ext = {"mysql": "sql.gz", "postgresql": "sql.gz", "redis": "rdb"}[kind]
    fname = f"{kind}-{(dbname or 'all')}-{ts}.{ext}"
    outpath = f"{root}/{fname}"
    if kind == "mysql":
        user = username or "root"
        env = f"export MYSQL_PWD={shlex.quote(password)}; " if password else ""
        if dbname:
            dump = f"mysqldump -u {shlex.quote(user)} --single-transaction --routines --triggers {shlex.quote(dbname)} | gzip -c"
        else:
            dump = f"mysqldump -u {shlex.quote(user)} --all-databases --single-transaction --routines --triggers | gzip -c"
        tmpname = "opshub-dump.sql.gz"
    elif kind == "postgresql":
        user = username or "postgres"
        env = f"export PGPASSWORD={shlex.quote(password)}; " if password else ""
        dump = f"pg_dump -U {shlex.quote(user)} {shlex.quote(dbname or 'postgres')} | gzip -c"
        tmpname = "opshub-dump.sql.gz"
    else:
        env = ""
        dump = "redis-cli --rdb /tmp/opshub-dump.rdb >/dev/null 2>&1 && cat /tmp/opshub-dump.rdb"
        tmpname = "opshub-dump.rdb"
    script = ["set -e", f"mkdir -p {shlex.quote(root)}"]
    if container:
        inner = f"{env}{dump} > /tmp/{tmpname}"
        script += [f"docker exec {shlex.quote(container)} sh -c {shlex.quote(inner)}",
                   f"docker cp {shlex.quote(container)}:/tmp/{tmpname} {shlex.quote(outpath)}",
                   f"docker exec {shlex.quote(container)} rm -f /tmp/{tmpname}"]
    else:
        inner = f"{env}{dump} > {shlex.quote(outpath)}"
        script.append(f"sh -c {shlex.quote(inner)}")
    script += [f"chmod 600 {shlex.quote(outpath)}", f"ls -l {shlex.quote(outpath)}", f"echo {shlex.quote(fname)}"]
    res = await _run(server, "\n".join(script), timeout=180)
    if res.rc != 0:
        raise PanelError(502, (res.err or res.out or "数据库备份失败").strip()[:400])
    return {"ok": True, "kind": kind, "database": dbname, "file": outpath, "name": fname, "size": _size_line(res.out)}


def _size_line(out: str) -> str:
    for line in (out or "").splitlines():
        if line.startswith("-"):
            parts = line.split()
            if len(parts) >= 5:
                return parts[4]
    return ""


async def db_list(server: dict, root: str = "/opt/opshub/backups") -> dict:
    script = f"mkdir -p {shlex.quote(root)}; find {shlex.quote(root)} -maxdepth 1 -type f \\( -name '*.sql.gz' -o -name '*.rdb' -o -name '*.tar.gz' \\) -printf '%f|%s|%T@\\n' 2>/dev/null | sort -t'|' -k3 -nr | head -100"
    res = await _run(server, script, timeout=20)
    items = []
    for line in (res.out or "").splitlines():
        p = line.split("|")
        if len(p) == 3:
            items.append({"name": p[0], "path": f"{root}/{p[0]}", "size": int(p[1]) if p[1].isdigit() else 0,
                          "ts": int(float(p[2])) if p[2].replace(".", "", 1).isdigit() else 0})
    return {"backups": items, "total": len(items), "root": root}


async def db_restore(server: dict, kind: str, dbname: str, filename: str, container: str = "",
                     username: str = "", password: str = "", confirm: str = "", root: str = "/opt/opshub/backups") -> dict:
    if str(confirm or "").strip() != dbname:
        raise PanelError(400, "恢复需要输入数据库名作为确认词")
    if kind not in ("mysql", "postgresql") or not DB_NAME_RE.match(dbname or ""):
        raise PanelError(400, "仅支持 mysql/postgresql 恢复且需合法库名")
    if "/" in filename or ".." in filename or not re.match(r"^[A-Za-z0-9_.-]{1,160}$", filename or ""):
        raise PanelError(400, "备份文件名非法")
    # 恢复前先自动备份当前库
    pre = await db_backup(server, kind, dbname, container, username, password, root)
    path = f"{root}/{filename}"
    env = (f"export MYSQL_PWD={shlex.quote(password)}" if kind == "mysql" and password else
           (f"export PGPASSWORD={shlex.quote(password)}" if kind == "postgresql" and password else "true"))
    if kind == "mysql":
        inner = f"gunzip -c - | mysql -u {shlex.quote(username or 'root')} {shlex.quote(dbname)}"
        if container:
            script = f"set -e; {env}; gunzip -c {shlex.quote(path)} > /tmp/opshub-restore.sql; docker exec -i {shlex.quote(container)} sh -c {shlex.quote('mysql -u ' + shlex.quote(username or 'root') + ' ' + shlex.quote(dbname) + ' < /tmp/opshub-restore.sql')} < /tmp/opshub-restore.sql; rm -f /tmp/opshub-restore.sql"
        else:
            script = f"set -e; {env}; gunzip -c {shlex.quote(path)} | mysql -u {shlex.quote(username or 'root')} {shlex.quote(dbname)}"
    else:
        inner = f"gunzip -c {shlex.quote(path)} | psql -U {shlex.quote(username or 'postgres')} -d {shlex.quote(dbname)}"
        if container:
            script = f"set -e; {env}; gunzip -c {shlex.quote(path)} > /tmp/opshub-restore.sql; docker exec -i {shlex.quote(container)} sh -c {shlex.quote('psql -U ' + shlex.quote(username or 'postgres') + ' -d ' + shlex.quote(dbname))} < /tmp/opshub-restore.sql; rm -f /tmp/opshub-restore.sql"
        else:
            script = f"set -e; {env}; {inner}"
    res = await _run(server, script, timeout=300)
    if res.rc != 0:
        raise PanelError(502, (res.err or res.out or "数据库恢复失败").strip()[:400])
    return {"ok": True, "restored": filename, "pre_backup": pre.get("file"), "output": (res.out or "").strip()[:500]}


async def db_prune(server: dict, days: int = 14, root: str = "/opt/opshub/backups") -> dict:
    days = max(1, min(int(days), 3650))
    script = f"find {shlex.quote(root)} -maxdepth 1 -type f \\( -name '*.sql.gz' -o -name '*.rdb' -o -name '*.tar.gz' \\) -mtime +{days} -print -delete 2>/dev/null | head -100"
    res = await _run(server, script, timeout=30)
    deleted = [x for x in (res.out or "").splitlines() if x.strip()]
    return {"ok": True, "deleted": deleted, "count": len(deleted), "days": days}


# ---------------- 远程备份目标 / 模板 ----------------

COMPOSE_TEMPLATES = {
    "nginx": {"name": "Nginx 静态站点", "yaml": "services:\n  nginx:\n    image: nginx:1.27-alpine\n    restart: unless-stopped\n    ports:\n      - \"8080:80\"\n    volumes:\n      - ./html:/usr/share/nginx/html:ro\n"},
    "mysql": {"name": "MySQL 8", "yaml": "services:\n  mysql:\n    image: mysql:8.4\n    restart: unless-stopped\n    environment:\n      MYSQL_ROOT_PASSWORD: change-me\n      MYSQL_DATABASE: app\n    ports:\n      - \"3306:3306\"\n    volumes:\n      - mysql-data:/var/lib/mysql\nvolumes:\n  mysql-data:\n"},
    "postgresql": {"name": "PostgreSQL 16", "yaml": "services:\n  postgres:\n    image: postgres:16-alpine\n    restart: unless-stopped\n    environment:\n      POSTGRES_PASSWORD: change-me\n      POSTGRES_DB: app\n    ports:\n      - \"5432:5432\"\n    volumes:\n      - pg-data:/var/lib/postgresql/data\nvolumes:\n  pg-data:\n"},
    "redis": {"name": "Redis 7", "yaml": "services:\n  redis:\n    image: redis:7-alpine\n    restart: unless-stopped\n    ports:\n      - \"6379:6379\"\n    volumes:\n      - redis-data:/data\nvolumes:\n  redis-data:\n"},
    "minio": {"name": "MinIO 对象存储", "yaml": "services:\n  minio:\n    image: minio/minio:latest\n    restart: unless-stopped\n    command: server /data --console-address \":9001\"\n    environment:\n      MINIO_ROOT_USER: admin\n      MINIO_ROOT_PASSWORD: change-me-now\n    ports:\n      - \"9000:9000\"\n      - \"9001:9001\"\n    volumes:\n      - minio-data:/data\nvolumes:\n  minio-data:\n"},
    "uptime-kuma": {"name": "Uptime Kuma", "yaml": "services:\n  uptime-kuma:\n    image: louislam/uptime-kuma:1\n    restart: unless-stopped\n    ports:\n      - \"3001:3001\"\n    volumes:\n      - kuma-data:/app/data\nvolumes:\n  kuma-data:\n"},
}


async def remote_backup(server: dict, target: dict, filename: str, root: str = "/opt/opshub/backups") -> dict:
    """把备份文件复制到远程目标；优先使用 rclone，对 s3/webdav/sftp 做通用配置（凭据来自调用方，不落日志）。"""
    if "/" in filename or ".." in filename or not re.match(r"^[A-Za-z0-9_.-]{1,160}$", filename or ""):
        raise PanelError(400, "备份文件名非法")
    fpath = f"{root}/{filename}"
    kind = str(target.get("type") or "").lower()
    if kind not in ("s3", "webdav", "sftp"):
        raise PanelError(400, "远程备份目标仅支持 s3/webdav/sftp")
    remote = str(target.get("remote") or "").strip()
    if not re.match(r"^[A-Za-z0-9_.:/@-]{2,300}$", remote) or ".." in remote:
        raise PanelError(400, "远程路径非法")
    # 兼容 rclone 目标写法：s3:bucket/prefix 或 webdav:/path 或 sftp:host/path（需已配置 rclone remote）
    dest = f"{kind}:{remote.lstrip('/')}/{filename}"
    script = f'''if ! command -v rclone >/dev/null 2>&1; then echo "服务器未安装 rclone（请配置对应 remote：{kind}）" >&2; exit 2; fi
[ -f {shlex.quote(fpath)} ] || {{ echo "备份文件不存在" >&2; exit 3; }}
rclone copyto {shlex.quote(fpath)} {shlex.quote(dest)} 2>&1 | tail -20
'''
    res = await _run(server, script, timeout=180)
    if res.rc != 0:
        raise PanelError(400 if res.rc in (2, 3) else 502, (res.err or res.out or "远程备份失败").strip()[:400])
    return {"ok": True, "file": fpath, "dest": dest, "type": kind, "output": (res.out or "").strip()[:500]}


async def remote_check(server: dict) -> dict:
    res = await _run(server, "if command -v rclone >/dev/null 2>&1; then rclone listremotes 2>/dev/null | head -50; else echo RCLONE_MISSING; fi", timeout=15)
    txt = (res.out or "").strip()
    if "RCLONE_MISSING" in txt:
        return {"available": False, "reason": "未安装 rclone", "remotes": []}
    return {"available": True, "reason": "", "remotes": [x.rstrip(":") for x in txt.splitlines() if x.strip()]}


async def snapshot_files(server: dict, root: str, roots: list[str]) -> dict:
    root = _norm_root(root, roots)
    ts = time.strftime("%Y%m%d-%H%M%S")
    arc = f"{root}/snapshot-{ts}.tar.gz"
    out = _check(await _run(server, f"tar -czf {shlex.quote(arc)} -C {shlex.quote(root)} --exclude='snapshot-*.tar.gz' . && ls -l {shlex.quote(arc)}", timeout=120), "文件快照")
    return {"ok": True, "archive": arc, "name": posixpath.basename(arc), "output": out[:300]}
