"""远端指标采集脚本（POSIX sh）与解析。一次 SSH 往返拿齐主机指标 + systemd 单元状态。"""
from __future__ import annotations

import inventory
import sshutil

SCRIPT_TEMPLATE = r"""
export LC_ALL=C
printf 'hostname=%s\n' "$(cat /proc/sys/kernel/hostname 2>/dev/null || hostname 2>/dev/null)"
osn=$( (. /etc/os-release 2>/dev/null; printf '%s' "${PRETTY_NAME:-Linux}") )
printf 'os=%s\n' "$osn"
printf 'kernel=%s\n' "$(uname -r 2>/dev/null)"
printf 'cores=%s\n' "$(nproc 2>/dev/null || grep -c '^processor' /proc/cpuinfo 2>/dev/null)"
set -- $(cat /proc/loadavg 2>/dev/null)
printf 'load1=%s\nload5=%s\nload15=%s\n' "${1:-0}" "${2:-0}" "${3:-0}"
up=$(cut -d. -f1 /proc/uptime 2>/dev/null)
printf 'uptime_s=%s\n' "${up:-0}"
s1=$(awk '/^cpu /{print $2+$3+$4+$5+$6+$7+$8+$9, $5+$6; exit}' /proc/stat 2>/dev/null)
sleep 0.3
s2=$(awk '/^cpu /{print $2+$3+$4+$5+$6+$7+$8+$9, $5+$6; exit}' /proc/stat 2>/dev/null)
awk -v a="$s1" -v b="$s2" 'BEGIN{split(a,x," ");split(b,y," ");dt=y[1]-x[1];di=y[2]-x[2]; if(dt<=0) printf "cpu_pct=0\n"; else printf "cpu_pct=%.1f\n", (dt-di)*100/dt}'
awk '/^MemTotal:/{t=$2} /^MemAvailable:/{a=$2} /^MemFree:/{f=$2} /^Buffers:/{b=$2} /^Cached:/{c=$2} END{if(a=="") a=f+b+c; if(t>0) printf "mem_pct=%.1f\nmem_total_kb=%d\nmem_used_kb=%d\n", (t-a)*100/t, t, t-a}' /proc/meminfo
df -Pk / 2>/dev/null | awk 'NR==2{gsub("%","",$5); printf "disk_pct=%s\ndisk_total_kb=%s\ndisk_used_kb=%s\n", $5, $2, $3}'
awk '/^SwapTotal:/{t=$2} /^SwapFree:/{f=$2} END{if(t>0) printf "swap_pct=%.1f\n", (t-f)*100/t; else printf "swap_pct=0\n"}' /proc/meminfo
awk 'NR>2{name=$1; sub(":", "", name); if(name!="lo"){rx+=$2; tx+=$10}} END{printf "net_rx_bytes=%.0f\nnet_tx_bytes=%.0f\n", rx, tx}' /proc/net/dev
for u in __UNITS_SYSTEM__; do
  st=$(systemctl is-active "$u" 2>/dev/null)
  printf 'unit:system:%s=%s\n' "$u" "${st:-unknown}"
done
if [ -n "__UNITS_USER__" ]; then
  export XDG_RUNTIME_DIR="/run/user/$(id -u)"
  for u in __UNITS_USER__; do
    st=$(systemctl --user is-active "$u" 2>/dev/null)
    printf 'unit:user:%s=%s\n' "$u" "${st:-unknown}"
  done
fi
"""


def _safe_units(names: list[str]) -> str:
    return " ".join(u for u in names if sshutil.valid_unit(u))


def build_metrics_script(inv: inventory.Inventory, server: dict) -> str:
    units = inv.all_units(server)
    sys_units = _safe_units([u["name"] for u in units if u["scope"] != "user"])
    user_units = _safe_units([u["name"] for u in units if u["scope"] == "user"])
    return SCRIPT_TEMPLATE.replace("__UNITS_SYSTEM__", sys_units).replace("__UNITS_USER__", user_units)


def _to_float(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _to_int(v, default=None):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def parse_metrics(stdout: str) -> dict:
    kv: dict[str, str] = {}
    units: list[dict] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("unit:"):
            left, _, state = line.partition("=")
            parts = left.split(":", 2)
            if len(parts) == 3:
                units.append({"scope": parts[1], "name": parts[2], "state": state or "unknown"})
            continue
        k, _, v = line.partition("=")
        kv[k] = v
    return {
        "hostname": kv.get("hostname") or "",
        "os": kv.get("os") or "",
        "kernel": kv.get("kernel") or "",
        "cores": _to_int(kv.get("cores")),
        "load1": _to_float(kv.get("load1"), 0.0),
        "load5": _to_float(kv.get("load5"), 0.0),
        "load15": _to_float(kv.get("load15"), 0.0),
        "uptime_s": _to_int(kv.get("uptime_s"), 0),
        "cpu": _to_float(kv.get("cpu_pct")),
        "mem_pct": _to_float(kv.get("mem_pct")),
        "mem_total_kb": _to_int(kv.get("mem_total_kb")),
        "mem_used_kb": _to_int(kv.get("mem_used_kb")),
        "disk_pct": _to_float(kv.get("disk_pct")),
        "disk_total_kb": _to_int(kv.get("disk_total_kb")),
        "disk_used_kb": _to_int(kv.get("disk_used_kb")),
        "swap_pct": _to_float(kv.get("swap_pct")),
        "net_rx_bytes": _to_int(kv.get("net_rx_bytes")),
        "net_tx_bytes": _to_int(kv.get("net_tx_bytes")),
        "units": units,
    }

def compute_rates(prev: dict | None, data: dict, now: int) -> tuple[float | None, float | None]:
    """根据上一轮累计网卡字节数计算上下行速率（bytes/s）；计数器回落视为重启返回 None。"""
    if not prev or not prev.get("ts") or int(prev["ts"]) >= now:
        return None, None
    dt = now - int(prev["ts"])
    out = []
    for key in ("net_rx_bytes", "net_tx_bytes"):
        cur, old = data.get(key), prev.get(key)
        if cur is None or old is None or int(cur) < int(old):
            out.append(None)
        else:
            out.append(round((int(cur) - int(old)) / dt, 1))
    return out[0], out[1]
