"""服务器只读巡检：监听端口、Top 进程与磁盘分区（本地 / SSH 均执行只读快照）。"""
from __future__ import annotations

import time

import sshutil

MAX_PORTS = 80
MAX_PROCESSES = 20
MAX_DISKS = 30
MAX_ARGS = 160

_MARK_PORTS = "__PORTS__"
_MARK_PROCS = "__PROCS__"
_MARK_DISKS = "__DISKS__"

_SCRIPT = f"""echo {_MARK_PORTS}
(ss -tulpnH 2>/dev/null || netstat -tulpn 2>/dev/null || true)
echo {_MARK_PROCS}
(LC_ALL=C ps -eo pid=,ppid=,user=,pcpu=,pmem=,rss=,comm=,args= --sort=-pcpu 2>/dev/null | head -n {MAX_PROCESSES + 1} || true)
echo {_MARK_DISKS}
(df -hP 2>/dev/null || true)
"""


class DiagError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _split_sections(out: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"ports": [], "procs": [], "disks": []}
    cur = ""
    for line in (out or "").splitlines():
        s = line.strip()
        if s == _MARK_PORTS:
            cur = "ports"
            continue
        if s == _MARK_PROCS:
            cur = "procs"
            continue
        if s == _MARK_DISKS:
            cur = "disks"
            continue
        if cur:
            sections[cur].append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


def parse_ports(out: str) -> tuple[list[dict], bool]:
    import re
    items: list[dict] = []
    for raw in (out or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 5)
        if len(parts) < 5:
            continue
        raw_proto = parts[0]
        proto = "tcp" if raw_proto.startswith("tcp") else "udp" if raw_proto.startswith("udp") else raw_proto[:8]
        extra = parts[5] if len(parts) > 5 else ""
        if parts[1] in ("LISTEN", "UNCONN", "ESTAB", "TIME-WAIT", "SYN-SENT", "CLOSE-WAIT"):
            # iproute2 ss -tulpnH: proto state recvq sendq local peer [users:(...)]
            state, local = parts[1], parts[4]
        else:
            # net-tools netstat -tulpn: proto recvq sendq local peer state pid/name
            if len(parts) < 6:
                continue
            local = parts[3]
            tail = parts[5].split()
            state = tail[0] if tail else ""
        host, port = local, None
        if local.startswith("["):
            m = re.match(r"^\[(.*)\]:([0-9]+)$", local)
            if m:
                host, port = m.group(1), int(m.group(2))
        elif ":" in local:
            host, p = local.rsplit(":", 1)
            if p.isdigit():
                port = int(p)
        if port is None:
            continue
        proc, pid = "", None
        m = re.search(r'\("([^"]+)",pid=(\d+)', extra)
        if m:
            proc, pid = m.group(1)[:60], int(m.group(2))
        elif not extra.startswith("users:"):
            m2 = re.search(r"\s(\d+)/(\S+)$", extra)
            if m2:
                pid, proc = int(m2.group(1)), m2.group(2)[:60]
        items.append({
            "proto": proto, "state": state[:12], "local": local[:80],
            "host": host[:64], "port": port, "process": proc, "pid": pid,
        })
    items.sort(key=lambda x: (0 if x["state"] == "LISTEN" else 1, x["port"], x["proto"], x["local"]))
    total = len(items)
    return items[:MAX_PORTS], total > MAX_PORTS


def parse_processes(out: str) -> list[dict]:
    items: list[dict] = []
    for raw in (out or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 7)
        if len(parts) < 7:
            continue
        pid, ppid, user, cpu, mem, rss, comm = parts[:7]
        args = parts[7] if len(parts) > 7 else comm
        try:
            item = {
                "pid": int(pid), "ppid": int(ppid), "user": user[:32],
                "cpu": round(float(cpu.replace(",", ".")), 1),
                "mem": round(float(mem.replace(",", ".")), 1),
                "rss_kb": int(rss), "comm": comm[:48],
                "args": args[:MAX_ARGS],
            }
        except ValueError:
            continue
        items.append(item)
    return items[:MAX_PROCESSES]


def parse_disks(out: str) -> list[dict]:
    items: list[dict] = []
    for raw in (out or "").splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("filesystem"):
            continue
        parts = line.split(None, 5)
        if len(parts) < 6:
            # 极长设备名时 df -P 可能折行：尝试把前 5 列后作为 mount 的做法已覆盖；跳过坏行
            continue
        fs, size, used, avail, use, mount = parts
        pct = None
        if use.endswith("%"):
            try:
                pct = int(use[:-1])
            except ValueError:
                pct = None
        items.append({
            "filesystem": fs[:80], "size": size[:16], "used": used[:16], "avail": avail[:16],
            "use_pct": pct, "mount": mount[:120],
        })
    # 根分区优先，其余按使用率倒序
    items.sort(key=lambda x: (0 if x["mount"] == "/" else 1, -(x["use_pct"] or 0), x["mount"]))
    return items[:MAX_DISKS]


async def inspect(server: dict) -> dict:
    res = await sshutil.run_script(server, _SCRIPT, timeout=15.0)
    if res.timed_out:
        raise DiagError(504, "巡检命令超时，请稍后重试")
    if res.rc != 0 and not res.out.strip():
        msg = (res.err or "").strip().splitlines()
        raise DiagError(502, (msg[0] if msg else "无法连接服务器执行巡检")[:200])
    sections = _split_sections(res.out)
    ports, truncated = parse_ports(sections["ports"])
    procs = parse_processes(sections["procs"])
    disks = parse_disks(sections["disks"])
    return {
        "ts": int(time.time()),
        "ports": ports, "ports_truncated": truncated,
        "processes": procs, "disks": disks,
    }
