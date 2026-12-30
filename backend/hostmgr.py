"""v1.23.0 Cockpit 主机管理：防火墙只读/白名单变更、存储/SMART、用户 SSH 公钥、网络、软件包、timers/SELinux。"""
from __future__ import annotations

import json
import re
import shlex
import time

import sshutil

PKG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9+._-]{0,80}$")
USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
PORT_SPEC_RE = re.compile(r"^\d{1,5}(?:/(?:tcp|udp))?$")
IP_RE = re.compile(r"^[0-9a-fA-F:.]{2,45}$")


class HostError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


async def _script(server: dict, script: str, timeout: float = 25.0) -> sshutil.RunResult:
    return await sshutil.run_script(server, script, timeout=timeout)


def _out(res: sshutil.RunResult) -> str:
    if res.timed_out:
        raise HostError(504, "主机命令执行超时")
    return (res.out or "").strip()


# ---------------- D01/D02 防火墙 ----------------

def parse_ufw_status(text: str) -> dict:
    lines = (text or "").splitlines()
    active = any("status: active" in x.lower() for x in lines)
    default = ""
    rules = []
    for line in lines:
        low = line.lower().strip()
        if low.startswith("default:"):
            default = line.strip()
        m = re.match(r"^\[\s*(\d+)\]\s+(.+)$", line.strip())
        if m:
            body = m.group(2).strip()
            body = re.sub(r"\s+#.*$", "", body)
            rules.append({"num": int(m.group(1)), "rule": body.strip()})
    return {"active": active, "default": default, "rules": rules}


def parse_iptables_rules(text: str) -> list[dict]:
    rules = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("-P") or line.startswith("Chain "):
            continue
        if line.startswith("-A "):
            rules.append({"rule": line})
    return rules


async def firewall_status(server: dict) -> dict:
    script = r'''
echo "===UFW==="
if command -v ufw >/dev/null 2>&1; then ufw status verbose 2>&1 | head -200; fi
echo "===FIREWALLD==="
if command -v firewall-cmd >/dev/null 2>&1; then firewall-cmd --state 2>&1; firewall-cmd --list-all 2>&1 | head -120; fi
echo "===NFT==="
if command -v nft >/dev/null 2>&1; then nft list ruleset 2>&1 | head -120; fi
echo "===IPTABLES==="
if command -v iptables >/dev/null 2>&1; then iptables -S 2>&1 | head -120; fi
'''
    res = await _script(server, script, timeout=20)
    txt = _out(res)
    sections = {}
    cur = ""
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            cur = line.strip("=").lower()
        else:
            sections.setdefault(cur, []).append(line)
    ufw_text = "\n".join(sections.get("ufw", []))
    ufw = parse_ufw_status(ufw_text)
    fw_text = "\n".join(sections.get("firewalld", []))
    nft_text = "\n".join(sections.get("nft", []))
    ipt_text = "\n".join(sections.get("iptables", []))
    backend = "none"
    if ufw_text.strip():
        backend = "ufw"
    elif "running" in fw_text.lower() or fw_text.strip():
        backend = "firewalld"
    elif nft_text.strip() and not nft_text.strip().startswith("Error"):
        backend = "nftables"
    elif ipt_text.strip():
        backend = "iptables"
    return {"backend": backend, "ufw": ufw, "firewalld": fw_text[:4000], "nftables": nft_text[:4000],
            "iptables": parse_iptables_rules(ipt_text), "iptables_raw": ipt_text[:4000],
            "error": (res.err or "")[:300]}


def valid_port_spec(spec: str) -> str:
    s = str(spec or "").strip()
    if not PORT_SPEC_RE.match(s):
        raise HostError(400, "端口格式非法（例：8080 或 443/tcp）")
    port = int(s.split("/")[0])
    if port < 1 or port > 65535:
        raise HostError(400, "端口范围 1–65535")
    return s


async def firewall_preview(server: dict, action: str, port: str, proto: str = "tcp", source: str = "") -> dict:
    """仅生成变更计划，不执行任何写入。"""
    action = str(action or "allow").strip()
    if action not in ("allow", "delete"):
        raise HostError(400, "仅支持 allow / delete 白名单端口规则")
    port_spec = valid_port_spec(port)
    proto = str(proto or "tcp").strip().lower()
    if proto not in ("tcp", "udp"):
        raise HostError(400, "协议仅支持 tcp/udp")
    src = str(source or "").strip()
    if src and (not IP_RE.match(src) or " " in src):
        raise HostError(400, "来源 IP 非法")
    st = await firewall_status(server)
    backend = st.get("backend")
    if backend == "ufw":
        spec = f"{port_spec.split('/')[0]}/{proto}"
        if src:
            cmd = f"ufw {action} from {shlex.quote(src)} to any port {shlex.quote(spec)}"
        else:
            cmd = f"ufw {action} {shlex.quote(spec)}"
        rules = st["ufw"]["rules"]
    elif backend == "firewalld":
        cmd = f"firewall-cmd --permanent --add-port={port_spec.split('/')[0]}/{proto}" if action == "allow" else f"firewall-cmd --permanent --remove-port={port_spec.split('/')[0]}/{proto}"
        rules = []
    else:
        raise HostError(400, "当前主机未检测到受支持的 ufw/firewalld，只提供只读防火墙视图")
    return {"backend": backend, "action": action, "port": port_spec, "proto": proto, "source": src,
            "command": cmd, "rules": rules, "status": st}


def _fw_snapshot_dir() -> str:
    return "$HOME/.opshub/firewall"


async def firewall_apply(server: dict, action: str, port: str, proto: str = "tcp", source: str = "",
                         confirm: str = "", username: str = "") -> dict:
    if str(confirm or "").strip().upper() != "APPLY":
        raise HostError(400, "需要输入确认词 APPLY 才能变更防火墙")
    prev = await firewall_preview(server, action, port, proto, source)
    backend = prev["backend"]
    cmd = prev["command"]
    snap_dir = _fw_snapshot_dir()
    script = ["set -e", f"mkdir -p {snap_dir}"]
    if backend == "ufw":
        script.append(f"ufw status numbered > {snap_dir}/before-$(date +%s).txt 2>&1 || true")
    else:
        script.append(f"firewall-cmd --list-all > {snap_dir}/before-$(date +%s).txt 2>&1 || true")
    script.append(f"out=$({cmd} 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code")
    if backend == "firewalld" and action == "allow":
        script.append("firewall-cmd --reload 2>&1 || true")
    res = await _script(server, "\n".join(script), timeout=30)
    if res.timed_out:
        raise HostError(504, "防火墙变更超时")
    ok = res.rc == 0
    # 记录变更快照（用于反向回滚）
    inv_cmd = ""
    if ok:
        if backend == "ufw":
            inv_cmd = prev["command"].replace("ufw allow ", "ufw delete allow ").replace("ufw delete ", "ufw allow ") if action == "delete" else prev["command"].replace("ufw allow ", "ufw delete allow ")
        else:
            inv_cmd = cmd.replace("--add-port=", "--remove-port=") if action == "allow" else cmd.replace("--remove-port=", "--add-port=")
        rec = json.dumps({"ts": int(time.time()), "username": username, "cmd": cmd, "inverse": inv_cmd, "backend": backend,
                          "port": prev["port"], "proto": proto, "source": source, "action": action}, ensure_ascii=False)
        script2 = f"mkdir -p {snap_dir} && printf '%s\\n' {shlex.quote(rec)} >> {snap_dir}/changes.log"
        await _script(server, script2, timeout=10)
    return {"ok": ok, "backend": backend, "action": action, "command": cmd, "inverse_command": inv_cmd,
            "output": ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()[:2000],
            "before": prev.get("status", {}).get("ufw" if backend == "ufw" else "iptables_raw", "")}


async def firewall_rollback(server: dict, confirm: str = "") -> dict:
    if str(confirm or "").strip().upper() != "APPLY":
        raise HostError(400, "需要输入确认词 APPLY 才能回滚防火墙")
    snap_dir = _fw_snapshot_dir()
    script = f"tail -n 1 {snap_dir}/changes.log 2>/dev/null || true"
    res = await _script(server, script, timeout=10)
    line = _out(res)
    if not line:
        raise HostError(404, "没有可回滚的防火墙变更记录")
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        raise HostError(500, "防火墙变更记录格式异常") from None
    inv = str(rec.get("inverse") or "")
    if not inv or not inv.startswith(("ufw ", "firewall-cmd ")):
        raise HostError(400, "回滚命令不在白名单")
    script = f"out=$({inv} 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code"
    if rec.get("backend") == "firewalld":
        script += "\nfirewall-cmd --reload 2>&1 || true"
    r = await _script(server, script, timeout=30)
    return {"ok": r.rc == 0, "reverted": rec, "output": ((r.out or "") + ("\n" + r.err if (r.err or "").strip() else "")).strip()[:2000]}


# ---------------- D03/D04 存储与 SMART ----------------

def parse_df(text: str) -> list[dict]:
    rows = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) < 6 or parts[0] == "Filesystem":
            continue
        try:
            size = int(parts[1]) * 1024
            used = int(parts[2]) * 1024
            avail = int(parts[3]) * 1024
            pct = parts[4].rstrip("%")
            use = int(pct) if pct.isdigit() else None
        except (ValueError, IndexError):
            continue
        rows.append({"device": parts[0], "size": size, "used": used, "avail": avail, "use_pct": use, "mount": " ".join(parts[5:])})
    return rows


async def storage_overview(server: dict) -> dict:
    script = r'''
echo "===DF==="
df -PkT -x tmpfs -x devtmpfs -x squashfs -x overlay 2>/dev/null | head -80
echo "===LSBLK==="
lsblk -J -b -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,MODEL 2>/dev/null | head -300
echo "===LVM==="
if command -v pvs >/dev/null 2>&1; then echo "--PV--"; pvs 2>&1 | head -40; echo "--VG--"; vgs 2>&1 | head -40; echo "--LV--"; lvs 2>&1 | head -60; fi
echo "===ZFS==="
if command -v zpool >/dev/null 2>&1; then zpool status 2>&1 | head -120; fi
'''
    res = await _script(server, script, timeout=20)
    txt = _out(res)
    secs: dict[str, list[str]] = {}
    cur = ""
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            cur = line.strip("=").lower()
        else:
            secs.setdefault(cur, []).append(line)
    mounts = parse_df("\n".join(secs.get("df", [])))
    high = [m for m in mounts if m.get("use_pct") is not None and m["use_pct"] >= 85]
    return {"mounts": mounts, "high_mounts": high,
            "lsblk_raw": "\n".join(secs.get("lsblk", []))[:12000],
            "lvm": "\n".join(secs.get("lvm", []))[:4000], "zfs": "\n".join(secs.get("zfs", []))[:4000]}


def parse_smart(text: str) -> dict:
    t = text or ""
    healthy = "healthy" if re.search(r"overall-health self-assessment test result:\s*(PASSED|OK)", t, re.I) or re.search(r"SMART Health Status:\s*OK", t, re.I) else ("failing" if "FAILED" in t else "unknown")
    def grab(pat: str) -> str:
        m = re.search(pat, t, re.I)
        return m.group(1).strip() if m else ""
    temp = grab(r"Temperature(?:\s*Celsius)?:\s*(\d+)") or grab(r"Current Drive Temperature:\s*(\d+)")
    def grab_line(pat: str) -> str:
        m = re.search(pat, t, re.I | re.M)
        return m.group(1).strip() if m else ""
    hours = grab(r"(?:Power_On_Hours|Power on hours|PowerOnHours):\s*([0-9]+)") or grab_line(r"^(?:Power_On_Hours|Power on hours|PowerOnHours)[^\n]*\s([0-9]+)\s*$")
    realloc = grab(r"Reallocated_Sector_Ct:\s*([0-9]+)") or grab_line(r"^Reallocated_Sector_Ct[^\n]*\s([0-9]+)\s*$")
    pending = grab(r"Current_Pending_Sector:\s*([0-9]+)") or grab_line(r"^Current_Pending_Sector[^\n]*\s([0-9]+)\s*$")
    return {"health": healthy, "temperature_c": int(temp) if temp.isdigit() else None,
            "power_on_hours": int(hours) if hours.isdigit() else None,
            "reallocated_sectors": int(realloc) if realloc.isdigit() else None,
            "pending_sectors": int(pending) if pending.isdigit() else None,
            "raw_excerpt": t[:6000]}


async def smart_devices(server: dict) -> dict:
    script = r'''
if ! command -v smartctl >/dev/null 2>&1; then echo "SMARTCTL_MISSING"; exit 0; fi
for d in /dev/sd? /dev/nvme?n1 /dev/vd?; do [ -b "$d" ] || continue; echo "===DEV:$d==="; smartctl -H -A -i "$d" 2>&1 | head -120; done
'''
    res = await _script(server, script, timeout=30)
    txt = _out(res)
    if "SMARTCTL_MISSING" in txt:
        return {"available": False, "reason": "未安装 smartctl", "devices": []}
    devices = []
    cur = ""
    buf: list[str] = []
    for line in txt.splitlines():
        if line.startswith("===DEV:") and line.endswith("==="):
            if cur:
                devices.append({"device": cur, **parse_smart("\n".join(buf))})
            cur = line[8:-3]
            buf = []
        elif cur:
            buf.append(line)
    if cur:
        devices.append({"device": cur, **parse_smart("\n".join(buf))})
    return {"available": bool(devices), "reason": "" if devices else "未检测到块设备", "devices": devices}


async def smart_short_test(server: dict, device: str, confirm: str = "") -> dict:
    dev = str(device or "").strip()
    if not re.match(r"^/dev/(?:sd[a-z]{1,3}|nvme\d+n\d+|vd[a-z])$", dev):
        raise HostError(400, "磁盘设备名非法")
    if str(confirm or "").strip().upper() != "TEST":
        raise HostError(400, "需要输入确认词 TEST 才能触发短自检")
    res = await _script(server, f"smartctl -t short {shlex.quote(dev)} 2>&1", timeout=30)
    return {"ok": res.rc == 0, "device": dev, "output": ((res.out or "") + (res.err or "")).strip()[:1200]}


# ---------------- D05 用户与 SSH 公钥 ----------------

async def users_overview(server: dict) -> dict:
    script = r'''
echo "===USERS==="
getent passwd 2>/dev/null | awk -F: '$3==0 || $3>=1000 {print $1"|"$3"|"$6"|"$7}' | head -100
echo "===GROUPS==="
getent group 2>/dev/null | awk -F: '$3>=1000 || $1=="sudo" || $1=="wheel" || $1=="docker" {print $1"|"$3"|"$4}' | head -120
echo "===LAST==="
last -n 15 -w 2>/dev/null | head -15
echo "===KEYS==="
for u in $(getent passwd | awk -F: '$3==0 || $3>=1000 {print $1}'); do h=$(getent passwd "$u" | cut -d: -f6); f="$h/.ssh/authorized_keys"; if [ -r "$f" ]; then n=$(grep -cE '^(ssh-|ecdsa-|sk-)' "$f" 2>/dev/null); echo "@@$u|$n|$f"; fi; done
'''
    res = await _script(server, script, timeout=20)
    txt = _out(res)
    secs: dict[str, list[str]] = {}
    cur = ""
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            cur = line.strip("=").lower()
        else:
            secs.setdefault(cur, []).append(line)
    users = []
    for line in secs.get("users", []):
        p = line.split("|")
        if len(p) == 4:
            users.append({"name": p[0], "uid": p[1], "home": p[2], "shell": p[3]})
    groups = []
    for line in secs.get("groups", []):
        p = line.split("|")
        if len(p) == 3:
            groups.append({"name": p[0], "gid": p[1], "members": [x for x in p[2].split(",") if x]})
    keys = []
    for line in secs.get("keys", []):
        if line.startswith("@@"):
            p = line[2:].split("|")
            if len(p) == 3:
                keys.append({"user": p[0], "count": int(p[1]) if p[1].isdigit() else 0, "path": p[2]})
    return {"users": users, "groups": groups, "last": secs.get("last", [])[:15], "key_summary": keys}


async def ssh_key_add(server: dict, username: str, public_key: str, comment: str = "", confirm: str = "") -> dict:
    user = str(username or "").strip()
    if not USER_RE.match(user):
        raise HostError(400, "用户名非法")
    key = str(public_key or "").strip()
    if not re.match(r"^(ssh-(?:ed25519|rsa)|ecdsa-sha2-nistp(?:256|384|521)|sk-ssh-ed25519@openssh\.com|sk-ecdsa-sha2-nistp256@openssh\.com)\s+[A-Za-z0-9+/=]{20,500}(?:\s+[^\r\n]{0,120})?$", key):
        raise HostError(400, "SSH 公钥格式非法（仅支持单行公钥，不允许选项或换行）")
    if str(confirm or "").strip().upper() != "ADDKEY":
        raise HostError(400, "需要输入确认词 ADDKEY 才能添加公钥")
    script = f'''set -e
H=$(getent passwd {shlex.quote(user)} | cut -d: -f6)
[ -n "$H" ] || {{ echo "用户不存在" >&2; exit 2; }}
F="$H/.ssh/authorized_keys"
mkdir -p "$H/.ssh"
if [ -f "$F" ]; then cp "$F" "$F.opshub-bak.$(date +%s)"; fi
printf '%s\\n' {shlex.quote(key)} >> "$F"
chmod 700 "$H/.ssh"; chmod 600 "$F"
echo "公钥已追加到 $F（原文件已备份）"
'''
    res = await _script(server, script, timeout=20)
    if res.rc != 0:
        raise HostError(400 if res.rc == 2 else 502, (res.err or res.out or "添加公钥失败").strip()[:300])
    return {"ok": True, "username": user, "output": _out(res)[:500]}


async def ssh_key_remove(server: dict, username: str, key_fingerprint_or_index: str = "", confirm: str = "") -> dict:
    """按行号删除 authorized_keys 中一条公钥（先备份）。"""
    user = str(username or "").strip()
    if not USER_RE.match(user):
        raise HostError(400, "用户名非法")
    idx = str(key_fingerprint_or_index or "").strip()
    if not idx.isdigit() or not (1 <= int(idx) <= 200):
        raise HostError(400, "请提供公钥行号（1-200）")
    if str(confirm or "").strip().upper() != "DELKEY":
        raise HostError(400, "需要输入确认词 DELKEY 才能删除公钥")
    script = f'''set -e
H=$(getent passwd {shlex.quote(user)} | cut -d: -f6)
[ -n "$H" ] || {{ echo "用户不存在" >&2; exit 2; }}
F="$H/.ssh/authorized_keys"
[ -f "$F" ] || {{ echo "authorized_keys 不存在" >&2; exit 3; }}
cp "$F" "$F.opshub-bak.$(date +%s)"
LINE=$(sed -n {shlex.quote(str(int(idx)) + 'p')} "$F")
case "$LINE" in ssh-*|ecdsa-*|sk-*) ;; *) echo "目标行不是 SSH 公钥，拒绝删除" >&2; exit 4;; esac
sed -i {shlex.quote(str(int(idx)) + 'd')} "$F"
echo "已删除第 {int(idx)} 行公钥（原文件已备份）"
'''
    res = await _script(server, script, timeout=20)
    if res.rc != 0:
        raise HostError(400, (res.err or res.out or "删除公钥失败").strip()[:300])
    return {"ok": True, "username": user, "output": _out(res)[:500]}


# ---------------- D06 网络只读 ----------------

async def network_overview(server: dict) -> dict:
    script = r'''
echo "===ADDR==="
if command -v ip >/dev/null 2>&1; then ip -j addr 2>/dev/null | head -c 30000; fi
echo ""
echo "===ROUTE==="
if command -v ip >/dev/null 2>&1; then ip route 2>&1 | head -80; fi
echo "===DNS==="
cat /etc/resolv.conf 2>/dev/null | grep -E '^(nameserver|search|options)' | head -20
echo "===LISTEN==="
if command -v ss >/dev/null 2>&1; then ss -lntup 2>/dev/null | head -100; fi
'''
    res = await _script(server, script, timeout=20)
    txt = _out(res)
    secs: dict[str, str] = {}
    cur = ""
    buf: list[str] = []
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            if cur:
                secs[cur] = "\n".join(buf)
            cur = line.strip("=").lower()
            buf = []
        else:
            buf.append(line)
    if cur:
        secs[cur] = "\n".join(buf)
    ifaces = []
    try:
        raw = json.loads(secs.get("addr", "") or "[]")
        for it in raw:
            if not isinstance(it, dict):
                continue
            addrs = []
            for ai in it.get("addr_info") or []:
                if isinstance(ai, dict) and ai.get("local"):
                    addrs.append(f"{ai.get('local')}/{ai.get('prefixlen', '')}")
            ifaces.append({"name": str(it.get("ifname") or ""), "mac": str(it.get("address") or ""),
                           "state": str(it.get("operstate") or ""), "mtu": it.get("mtu"), "addrs": addrs})
    except json.JSONDecodeError:
        pass
    return {"interfaces": ifaces, "routes": secs.get("route", "").splitlines()[:80],
            "dns": secs.get("dns", "").splitlines()[:20], "listen": secs.get("listen", "").splitlines()[:100]}


# ---------------- D07 软件包 ----------------

def parse_apt_upgradable(text: str) -> list[dict]:
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("Listing") or line.startswith("WARNING"):
            continue
        m = re.match(r"^([^\s/]+)/(\S+)\s+(\S+)\s+(\S+)\s+\[upgradable from:\s*([^\]]+)\]", line)
        if m:
            out.append({"name": m.group(1), "repo": m.group(2), "new_version": m.group(3), "installed": m.group(5)})
        elif " " in line and "/" in line.split()[0]:
            parts = line.split()
            if len(parts) >= 3:
                out.append({"name": parts[0].split("/")[0], "repo": parts[0].split("/")[-1], "new_version": parts[2], "installed": ""})
    return out


async def packages_overview(server: dict, search: str = "") -> dict:
    q = str(search or "").strip().lower()
    if q and not re.match(r"^[a-z0-9+._-]{1,60}$", q):
        raise HostError(400, "搜索词非法")
    script = r'''
if command -v apt >/dev/null 2>&1 || command -v apt-get >/dev/null 2>&1; then
  echo "===PM:apt==="
  echo "---UPGRADABLE---"
  apt list --upgradable 2>/dev/null | head -200
  echo "---INSTALLED---"
  dpkg-query -W -f='${Package}\t${Version}\n' 2>/dev/null | head -2000
elif command -v dnf >/dev/null 2>&1 || command -v yum >/dev/null 2>&1; then
  PM=$(command -v dnf || command -v yum)
  echo "===PM:rpm==="
  echo "---UPGRADABLE---"
  $PM check-update 2>/dev/null | head -200
  echo "---INSTALLED---"
  rpm -qa --qf '%{NAME}\t%{VERSION}-%{RELEASE}\n' 2>/dev/null | head -2000
else
  echo "===PM:none==="
fi
'''
    res = await _script(server, script, timeout=30)
    txt = _out(res)
    secs: dict[str, list[str]] = {}
    cur = ""
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            cur = line.strip("=").lower()
        else:
            secs.setdefault(cur, []).append(line)
    pm = "apt" if "pm:apt" in secs else ("rpm" if "pm:rpm" in secs else "none")
    upgradable = []
    installed = []
    if pm == "apt":
        raw = "\n".join(secs.get("pm:apt", []))
        after_up = raw.split("---UPGRADABLE---", 1)[-1]
        up_part, _, inst_part = after_up.partition("---INSTALLED---")
        upgradable = parse_apt_upgradable(up_part)
        for line in inst_part.splitlines():
            if "\t" in line:
                name, ver = line.split("\t", 1)
                installed.append({"name": name, "version": ver})
    elif pm == "rpm":
        # 由于分段标签，rpm 的 content 在 'pm:rpm' 下，不细分；用原始文本重新按哨兵拆分
        raw = "\n".join(secs.get("pm:rpm", []))
        up_part, _, inst_part = raw.partition("---INSTALLED---")
        for line in up_part.splitlines():
            parts = line.split()
            if len(parts) >= 2 and not line.startswith(("Last metadata", "Obsoleting", "Security", "Updating")):
                upgradable.append({"name": parts[0], "new_version": parts[1], "repo": parts[2] if len(parts) > 2 else "", "installed": ""})
        for line in inst_part.splitlines():
            if "\t" in line:
                name, ver = line.split("\t", 1)
                installed.append({"name": name, "version": ver})
    if q:
        installed = [x for x in installed if q in x["name"].lower()][:200]
        upgradable = [x for x in upgradable if q in x["name"].lower()]
    return {"manager": pm, "upgradable": upgradable[:200], "upgradable_count": len(upgradable),
            "installed": installed[:300], "installed_count": len(installed), "query": q}


async def package_upgrade(server: dict, name: str, security_only: bool = False, confirm: str = "", all_packages: bool = False) -> dict:
    if str(confirm or "").strip().upper() != "UPGRADE":
        raise HostError(400, "需要输入确认词 UPGRADE 才能升级软件包")
    if all_packages:
        script = r'''
set -e
if command -v apt-get >/dev/null 2>&1; then DEBIAN_FRONTEND=noninteractive apt-get upgrade -y 2>&1 | tail -120
elif command -v dnf >/dev/null 2>&1; then dnf upgrade -y 2>&1 | tail -120
elif command -v yum >/dev/null 2>&1; then yum update -y 2>&1 | tail -120
else echo "未找到受支持的包管理器" >&2; exit 2; fi
'''
        res = await _script(server, script, timeout=300)
        if res.rc != 0:
            raise HostError(502, (res.err or res.out or "全量升级失败").strip()[:400])
        return {"ok": True, "all": True, "output": ((res.out or "") + "\n" + (res.err or "")).strip()[-6000:]}
    pkg = str(name or "").strip()
    if not PKG_RE.match(pkg):
        raise HostError(400, "包名非法")
    if security_only:
        script = f"set -e; if command -v apt-get >/dev/null 2>&1; then DEBIAN_FRONTEND=noninteractive apt-get install --only-upgrade -y {shlex.quote(pkg)} 2>&1 | tail -80; elif command -v dnf >/dev/null 2>&1; then dnf upgrade --security -y {shlex.quote(pkg)} 2>&1 | tail -80; elif command -v yum >/dev/null 2>&1; then yum update --security -y {shlex.quote(pkg)} 2>&1 | tail -80; else echo '无包管理器' >&2; exit 2; fi"
    else:
        script = f"set -e; if command -v apt-get >/dev/null 2>&1; then DEBIAN_FRONTEND=noninteractive apt-get install --only-upgrade -y {shlex.quote(pkg)} 2>&1 | tail -80; elif command -v dnf >/dev/null 2>&1; then dnf upgrade -y {shlex.quote(pkg)} 2>&1 | tail -80; elif command -v yum >/dev/null 2>&1; then yum update -y {shlex.quote(pkg)} 2>&1 | tail -80; else echo '无包管理器' >&2; exit 2; fi"
    res = await _script(server, script, timeout=240)
    if res.timed_out:
        raise HostError(504, "软件包升级超时")
    if res.rc != 0:
        raise HostError(420 if res.rc == 100 else 502, (res.err or res.out or "升级失败").strip()[:400])
    return {"ok": True, "package": pkg, "output": ((res.out or "") + "\n" + (res.err or "")).strip()[-5000:]}


# ---------------- D08 timers / SELinux / kdump ----------------

async def timers_overview(server: dict) -> dict:
    script = r'''
echo "===TIMERS==="
if command -v systemctl >/dev/null 2>&1; then systemctl list-timers --all --no-pager 2>&1 | head -80; fi
echo "===SELINUX==="
if command -v getenforce >/dev/null 2>&1; then getenforce 2>&1; else echo "getenforce 不可用"; fi
echo "===KDUMP==="
if command -v kdumpctl >/dev/null 2>&1; then kdumpctl status 2>&1 | head -20; else echo "kdumpctl 不可用"; fi
'''
    res = await _script(server, script, timeout=20)
    txt = _out(res)
    secs: dict[str, list[str]] = {}
    cur = ""
    for line in txt.splitlines():
        if line.startswith("===") and line.endswith("==="):
            cur = line.strip("=").lower()
        else:
            secs.setdefault(cur, []).append(line)
    return {"timers": secs.get("timers", [])[:60], "selinux": "\n".join(secs.get("selinux", []))[:300],
            "kdump": "\n".join(secs.get("kdump", []))[:1000]}
