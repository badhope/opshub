"""远端指标采集脚本（POSIX sh）与解析。一次 SSH 往返拿齐主机指标 + systemd 单元状态。"""
from __future__ import annotations

import json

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
awk 'NR>2{name=$1; sub(":", "", name); if(name!="lo") printf "netif:%s=%.0f:%.0f\n", name, $2, $10}' /proc/net/dev
awk 'BEGIN{
  while ((getline l < "/proc/stat") > 0) {
    if (l ~ /^cpu[0-9]+ /) {
      split(l, a, " "); n++; id[n]=a[1]; t1[n]=0; for (i=2;i<=10;i++) t1[n]+=a[i]; i1[n]=a[5]+a[6];
    }
  }
  close("/proc/stat"); system("sleep 0.3");
  while ((getline l < "/proc/stat") > 0) {
    if (l ~ /^cpu[0-9]+ /) {
      split(l, a, " ");
      for (k=1;k<=n;k++) if (id[k]==a[1]) {
        t2=0; for (i=2;i<=10;i++) t2+=a[i]; i2=a[5]+a[6]; dt=t2-t1[k]; di=i2-i1[k];
        pct=(dt>0)?(dt-di)*100/dt:0; printf "core:%s=%.1f\n", substr(a[1],4), pct; break;
      }
    }
  }
}' /proc/stat 2>/dev/null
awk '$3 ~ /^(sd[a-z]+|vd[a-z]+|xvd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+|hd[a-z]+)$/ {rd+=$6; wr+=$10} END{printf "disk_read_bytes=%.0f\ndisk_write_bytes=%.0f\n", rd*512, wr*512}' /proc/diskstats 2>/dev/null
mt=""
for z in /sys/class/thermal/thermal_zone*/temp; do
  [ -r "$z" ] || continue
  v=$(cat "$z" 2>/dev/null)
  case "$v" in ''|*[!0-9-]*) continue;; esac
  if [ "$v" -gt 1000 ]; then v=$((v/1000)); fi
  if [ "$v" -gt 0 ] && [ "$v" -lt 150 ] && [ "$v" -gt "${mt:-0}" ]; then mt=$v; fi
done
[ -n "$mt" ] && printf 'temp_max=%s\n' "$mt"
for b in /sys/class/power_supply/BAT*/capacity; do
  [ -r "$b" ] || continue
  printf 'battery_pct=%s\n' "$(cat "$b" 2>/dev/null)"
  break
done
if command -v smartctl >/dev/null 2>&1; then
  for d in /dev/sd[a-z] /dev/vd[a-z] /dev/xvd[a-z] /dev/nvme[0-9]*n[0-9]*; do
    [ -b "$d" ] || continue
    dev=${d##*/}
    h=$(timeout 3 smartctl -H "$d" 2>/dev/null)
    if echo "$h" | grep -qE 'PASSED|OK'; then st=ok; elif echo "$h" | grep -qE 'FAILED|FAIL'; then st=fail; else st=unknown; fi
    printf 'smart:%s=%s\n' "$dev" "$st"
    a=$(timeout 3 smartctl -A "$d" 2>/dev/null)
    t=$(echo "$a" | awk '/Temperature_Celsius/{print $10; exit} /^Temperature:/{print $2; exit}')
    case "$t" in ''|*[!0-9]*) ;; *) printf 'smart_temp:%s=%s\n' "$dev" "$t";; esac
    hrs=$(echo "$a" | awk '/Power_On_Hours/{print $10; exit} /Power On Hours:/{print $4; exit}')
    case "$hrs" in ''|*[!0-9]*) ;; *) printf 'smart_hours:%s=%s\n' "$dev" "$hrs";; esac
  done
fi
if command -v zpool >/dev/null 2>&1; then
  zpool list -H -o name,health 2>/dev/null | while read -r zn zh; do
    [ -n "$zn" ] && printf 'zfs_pool:%s=%s\n' "$zn" "$zh"
  done
fi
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
    cores: dict[int, float] = {}
    net_ifaces: list[dict] = []
    smart_map: dict[str, dict] = {}
    zfs: list[dict] = []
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
        if line.startswith("core:"):
            left, _, val = line.partition("=")
            try:
                cores[int(left[5:])] = float(val)
            except (TypeError, ValueError):
                pass
            continue
        if line.startswith("netif:"):
            left, _, val = line.partition("=")
            name = left[6:]
            rx, _, tx = val.partition(":")
            try:
                net_ifaces.append({"name": name, "rx_bytes": int(float(rx)), "tx_bytes": int(float(tx))})
            except (TypeError, ValueError):
                pass
            continue
        if line.startswith("smart:"):
            left, _, state = line.partition("=")
            dev = left[6:]
            smart_map.setdefault(dev, {"device": dev, "ok": None, "temp_c": None, "power_on_hours": None})
            smart_map[dev]["ok"] = (state == "ok") if state in ("ok", "fail") else None
            continue
        if line.startswith("smart_temp:") or line.startswith("smart_hours:"):
            is_temp = line.startswith("smart_temp:")
            left, _, val = line.partition("=")
            dev = left.split(":", 1)[1]
            item = smart_map.setdefault(dev, {"device": dev, "ok": None, "temp_c": None, "power_on_hours": None})
            try:
                item["temp_c" if is_temp else "power_on_hours"] = int(float(val))
            except (TypeError, ValueError):
                pass
            continue
        if line.startswith("zfs_pool:"):
            left, _, state = line.partition("=")
            zfs.append({"name": left[9:], "state": state or "UNKNOWN"})
            continue
        k, _, v = line.partition("=")
        kv[k] = v
    cpus = [cores[k] for k in sorted(cores)]
    smart = [smart_map[k] for k in sorted(smart_map)]
    smart_ok = None
    if smart:
        smart_ok = 0 if any(x["ok"] is False for x in smart) else (1 if any(x["ok"] is True for x in smart) else None)
    zfs_ok = None
    if zfs:
        zfs_ok = 1 if all(str(x["state"]).upper() == "ONLINE" for x in zfs) else 0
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
        "cpu_per_core": cpus,
        "disk_read_bytes": _to_int(kv.get("disk_read_bytes")),
        "disk_write_bytes": _to_int(kv.get("disk_write_bytes")),
        "net_ifaces": net_ifaces,
        "temp_max": _to_float(kv.get("temp_max")),
        "smart": smart,
        "smart_ok": smart_ok,
        "zfs": zfs,
        "zfs_ok": zfs_ok,
        "battery_pct": _to_float(kv.get("battery_pct")),
        "units": units,
    }

def _rate(cur, old, dt: int) -> float | None:
    if cur is None or old is None or dt <= 0:
        return None
    try:
        c, o = float(cur), float(old)
    except (TypeError, ValueError):
        return None
    if c < o:
        return None
    return round((c - o) / dt, 1)


def compute_rates(prev: dict | None, data: dict, now: int) -> tuple[float | None, float | None]:
    """根据上一轮累计网卡字节数计算上下行速率（bytes/s）；计数器回落视为重启返回 None。"""
    if not prev or not prev.get("ts") or int(prev["ts"]) >= now:
        return None, None
    dt = now - int(prev["ts"])
    return _rate(data.get("net_rx_bytes"), prev.get("net_rx_bytes"), dt), _rate(data.get("net_tx_bytes"), prev.get("net_tx_bytes"), dt)


def compute_disk_rates(prev: dict | None, data: dict, now: int) -> tuple[float | None, float | None]:
    if not prev or not prev.get("ts") or int(prev["ts"]) >= now:
        return None, None
    dt = now - int(prev["ts"])
    return _rate(data.get("disk_read_bytes"), prev.get("disk_read_bytes"), dt), _rate(data.get("disk_write_bytes"), prev.get("disk_write_bytes"), dt)


def compute_iface_rates(prev: dict | None, data: dict, now: int) -> list[dict]:
    """逐接口计算速率；新接口或计数器重置时该接口速率为 None。"""
    raw_ifaces = (prev or {}).get("net_ifaces") or []
    if isinstance(raw_ifaces, str):
        try:
            raw_ifaces = json.loads(raw_ifaces)
        except Exception:
            raw_ifaces = []
    prev_map = {str(x.get("name")): x for x in raw_ifaces if isinstance(x, dict)}
    dt = (now - int(prev["ts"])) if (prev and prev.get("ts") and int(prev["ts"]) < now) else 0
    out = []
    for it in data.get("net_ifaces") or []:
        old = prev_map.get(str(it.get("name")))
        rx_bps = _rate(it.get("rx_bytes"), (old or {}).get("rx_bytes"), dt) if old else None
        tx_bps = _rate(it.get("tx_bytes"), (old or {}).get("tx_bytes"), dt) if old else None
        out.append({"name": it.get("name"), "rx_bytes": it.get("rx_bytes"), "tx_bytes": it.get("tx_bytes"),
                    "rx_bps": rx_bps, "tx_bps": tx_bps})
    return out
