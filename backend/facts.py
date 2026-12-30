"""服务器事实采集：待更新软件包数量、是否需要重启、包管理器（只读命令，SSH/本地均通过 bash -s）。"""
from __future__ import annotations

import time

import sshutil

_SCRIPT = r"""
export LC_ALL=C
if [ -f /var/run/reboot-required ] || [ -f /run/reboot-required ]; then echo reboot_required=1; else echo reboot_required=0; fi
if command -v apt-get >/dev/null 2>&1; then
  echo pkg_manager=apt
  n=$(timeout 14 apt-get -s -o Debug::NoLocking=1 upgrade 2>/dev/null | grep -c '^Inst ' || true)
  echo pending_updates=${n:-0}
elif command -v dnf >/dev/null 2>&1; then
  echo pkg_manager=dnf
  n=$(timeout 14 dnf -q --cacheonly check-update 2>/dev/null | grep -cvE '^(Loaded plugins|Last metadata|$)' || true)
  echo pending_updates=${n:-0}
elif command -v yum >/dev/null 2>&1; then
  echo pkg_manager=yum
  echo pending_updates=
else
  echo pkg_manager=unknown
  echo pending_updates=
fi
"""


def parse_facts(stdout: str) -> dict:
    kv: dict[str, str] = {}
    for line in (stdout or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()
    pending = None
    if kv.get("pending_updates", "").isdigit():
        pending = int(kv["pending_updates"])
    return {
        "pending_updates": pending,
        "reboot_required": kv.get("reboot_required") == "1",
        "pkg_manager": kv.get("pkg_manager", "")[:40],
    }


async def inspect(server: dict) -> dict:
    res = await sshutil.run_script(server, _SCRIPT, timeout=22.0)
    if res.timed_out:
        raise RuntimeError("事实采集超时")
    if res.rc != 0 and not res.out.strip():
        err = (res.err or "").strip().splitlines()
        raise RuntimeError((err[0] if err else "无法连接服务器")[:200])
    data = parse_facts(res.out)
    data["ts"] = int(time.time())
    data["error"] = ""
    return data
