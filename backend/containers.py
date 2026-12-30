"""Docker 容器概览与启停控制（本地 / SSH 均通过 bash -s 执行 docker CLI）。"""
from __future__ import annotations

import json
import re
import shlex

import sshutil

ACTIONS = ("start", "stop", "restart")
CONTAINER_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
MAX_LOGS = 96 * 1024


class ContainerError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def valid_ref(ref: str | None) -> bool:
    return bool(ref and CONTAINER_REF_RE.match(str(ref)))


def _empty(reason: str) -> dict:
    return {"available": False, "reason": reason, "containers": [],
            "counts": {"total": 0, "running": 0, "stopped": 0}}


def _docker_script(args: list[str]) -> str:
    return "docker " + " ".join(shlex.quote(a) for a in args)


async def _run(server: dict, args: list[str], timeout: float = 15.0) -> sshutil.RunResult:
    return await sshutil.run_script(server, _docker_script(args), timeout=timeout)


def _pct_num(raw) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip().rstrip("%").strip()
    try:
        return round(float(text), 2)
    except (TypeError, ValueError):
        return None


def parse_ps_output(out: str) -> list[dict]:
    items: list[dict] = []
    for line in (out or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        cid = str(obj.get("ID") or "").strip()
        if not cid:
            continue
        state = str(obj.get("State") or "").strip().lower() or "unknown"
        labels_raw = str(obj.get("Labels") or "").strip()
        labels: dict[str, str] = {}
        for pair in labels_raw.split(","):
            if "=" in pair:
                k, v = pair.split("=", 1)
                labels[k.strip()] = v.strip()
        items.append({
            "id": cid,
            "short_id": cid[:12],
            "name": str(obj.get("Names") or obj.get("Name") or cid[:12]).strip(),
            "image": str(obj.get("Image") or "").strip(),
            "state": state,
            "status": str(obj.get("Status") or state).strip(),
            "ports": str(obj.get("Ports") or "").strip(),
            "cpu": None,
            "mem_pct": None,
            "mem_usage": "",
            "compose_project": labels.get("com.docker.compose.project", ""),
            "compose_service": labels.get("com.docker.compose.service", ""),
        })
    items.sort(key=lambda c: (c["state"] != "running", c["name"].lower()))
    return items


def parse_stats_output(out: str) -> dict[str, dict]:
    stats: dict[str, dict] = {}
    for line in (out or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        cid = str(obj.get("ID") or obj.get("Container") or "").strip()
        name = str(obj.get("Name") or "").strip()
        if not cid and not name:
            continue
        val = {
            "cpu": _pct_num(obj.get("CPUPerc")),
            "mem_pct": _pct_num(obj.get("MemPerc")),
            "mem_usage": str(obj.get("MemUsage") or "").strip(),
        }
        if cid:
            stats[cid[:12]] = val
        if name:
            stats["name:" + name] = val
    return stats


def merge_stats(items: list[dict], stats: dict[str, dict]) -> None:
    for c in items:
        val = stats.get(c["id"][:12]) or stats.get("name:" + c["name"])
        if not val:
            continue
        c["cpu"] = val.get("cpu")
        c["mem_pct"] = val.get("mem_pct")
        c["mem_usage"] = val.get("mem_usage") or ""


def _counts(items: list[dict]) -> dict:
    running = sum(1 for c in items if c.get("state") == "running")
    return {"total": len(items), "running": running, "stopped": len(items) - running}


def build_stacks(items: list[dict]) -> list[dict]:
    """按 Docker Compose project 标签聚合栈（不依赖 docker compose 命令，单容器也可读）。"""
    stacks: dict[str, dict] = {}
    for c in items:
        project = str(c.get("compose_project") or "").strip()
        if not project:
            continue
        st = stacks.setdefault(project, {"name": project, "services": [], "containers": [], "total": 0, "running": 0})
        svc = str(c.get("compose_service") or c.get("name") or "")
        if svc and svc not in st["services"]:
            st["services"].append(svc)
        st["containers"].append({"id": c.get("id", ""), "name": c.get("name", ""), "state": c.get("state", ""),
                                 "service": svc, "status": c.get("status", "")})
        st["total"] += 1
        if c.get("state") == "running":
            st["running"] += 1
    out = []
    for st in stacks.values():
        st["services"].sort()
        if st["running"] == st["total"]:
            st["state"] = "running"
        elif st["running"] == 0:
            st["state"] = "stopped"
        else:
            st["state"] = "degraded"
        out.append(st)
    out.sort(key=lambda x: x["name"].lower())
    return out


def _err_line(res: sshutil.RunResult) -> str:
    text = (res.err or res.out or "").strip()
    return text.splitlines()[0][:200] if text else "Docker 命令执行失败"


async def list_containers(server: dict) -> dict:
    res = await _run(server, ["ps", "-a", "--format", "{{json .}}"], timeout=15)
    if res.timed_out:
        raise ContainerError(504, "Docker 查询超时")
    if res.rc != 0:
        err = (res.err or res.out or "").strip()
        low = err.lower()
        if res.rc == 127 or "docker: command not found" in low or "docker: not found" in low:
            return _empty("该服务器未安装 Docker")
        if "cannot connect to the docker daemon" in low or "is the docker daemon running" in low:
            return _empty("Docker 服务未运行，或当前用户无权访问 Docker")
        if "permission denied" in low:
            return _empty("当前用户没有访问 Docker 的权限")
        raise ContainerError(502, _err_line(res))
    items = parse_ps_output(res.out)
    if items:
        stats_res = await _run(server, ["stats", "--no-stream", "--format", "{{json .}}"], timeout=12)
        if stats_res.rc == 0 and not stats_res.timed_out:
            merge_stats(items, parse_stats_output(stats_res.out))
    return {"available": True, "reason": "", "containers": items, "counts": _counts(items),
            "stacks": build_stacks(items)}


def _check_ref(container_id: str) -> str:
    if not valid_ref(container_id):
        raise ContainerError(400, "容器标识非法")
    return container_id


async def container_action(server: dict, container_id: str, action: str) -> dict:
    cid = _check_ref(container_id)
    if action not in ACTIONS:
        raise ContainerError(400, "不支持的容器操作")
    res = await _run(server, [action, cid], timeout=25)
    if res.timed_out:
        raise ContainerError(504, "容器操作超时，请稍后刷新状态")
    if res.rc != 0:
        err = (res.err or res.out or "").strip()
        low = err.lower()
        if res.rc == 127 or "docker: command not found" in low:
            raise ContainerError(502, "该服务器未安装 Docker")
        raise ContainerError(502, _err_line(res))
    return {"ok": True, "action": action, "container_id": cid,
            "output": (res.out or "").strip()[:2000]}


async def container_logs(server: dict, container_id: str, tail: int = 200) -> dict:
    cid = _check_ref(container_id)
    tail = max(50, min(int(tail), 500))
    res = await _run(server, ["logs", "--tail", str(tail), "--timestamps", cid], timeout=15)
    if res.timed_out:
        raise ContainerError(504, "读取容器日志超时")
    if res.rc != 0:
        err = (res.err or res.out or "").strip()
        if res.rc == 127 or "docker: command not found" in err.lower():
            raise ContainerError(502, "该服务器未安装 Docker")
        raise ContainerError(502, _err_line(res))
    text = (res.out or "") + (res.err or "")
    truncated = len(text.encode("utf-8", "ignore")) > MAX_LOGS
    if truncated:
        raw = text.encode("utf-8", "ignore")[-MAX_LOGS:]
        text = raw.decode("utf-8", "ignore")
    return {"id": cid, "tail": tail, "truncated": truncated, "text": text}


def sanitize_inspect(raw: object) -> dict:
    """将 docker inspect 原始 JSON 缩减为安全的只读摘要：环境变量只保留键名，不返回值。"""
    if isinstance(raw, list):
        raw = raw[0] if raw else {}
    if not isinstance(raw, dict):
        return {"error": "inspect 返回格式异常"}
    state = raw.get("State") if isinstance(raw.get("State"), dict) else {}
    config = raw.get("Config") if isinstance(raw.get("Config"), dict) else {}
    host = raw.get("HostConfig") if isinstance(raw.get("HostConfig"), dict) else {}
    netbox = raw.get("NetworkSettings") if isinstance(raw.get("NetworkSettings"), dict) else {}
    health = state.get("Health") if isinstance(state.get("Health"), dict) else {}
    ports = []
    raw_ports = netbox.get("Ports") if isinstance(netbox.get("Ports"), dict) else {}
    for cport, binds in raw_ports.items():
        if isinstance(binds, list) and binds:
            for b in binds:
                if isinstance(b, dict):
                    ports.append(f"{b.get('HostIp') or '0.0.0.0'}:{b.get('HostPort')} -> {cport}")
        else:
            ports.append(str(cport))
    mounts = []
    for m in raw.get("Mounts") or []:
        if isinstance(m, dict):
            mounts.append({"type": m.get("Type", ""), "source": m.get("Source", ""),
                           "destination": m.get("Destination", ""), "rw": bool(m.get("RW", False))})
    networks = []
    raw_nets = netbox.get("Networks") if isinstance(netbox.get("Networks"), dict) else {}
    for name, info in raw_nets.items():
        ip = info.get("IPAddress", "") if isinstance(info, dict) else ""
        networks.append({"name": str(name), "ip": ip})
    env_keys = []
    for item in config.get("Env") or []:
        if isinstance(item, str) and item:
            env_keys.append(item.split("=", 1)[0][:80])
    labels = config.get("Labels") if isinstance(config.get("Labels"), dict) else {}
    safe_labels = {k: str(labels[k])[:120] for k in ("com.docker.compose.project", "com.docker.compose.service", "org.opencontainers.image.title", "org.opencontainers.image.version") if k in labels}
    rp = host.get("RestartPolicy") if isinstance(host.get("RestartPolicy"), dict) else {}
    return {
        "id": str(raw.get("Id") or "")[:64],
        "name": str(raw.get("Name") or "").lstrip("/"),
        "image": str(config.get("Image") or raw.get("Image") or ""),
        "created": str(raw.get("Created") or ""),
        "state": str(state.get("Status") or ""),
        "running": bool(state.get("Running")),
        "restarting": bool(state.get("Restarting")),
        "oom_killed": bool(state.get("OOMKilled")),
        "dead": bool(state.get("Dead")),
        "exit_code": state.get("ExitCode"),
        "health": str(health.get("Status") or ""),
        "started_at": str(state.get("StartedAt") or ""),
        "finished_at": str(state.get("FinishedAt") or ""),
        "restart_count": int(raw.get("RestartCount") or 0),
        "restart_policy": {"name": str(rp.get("Name") or ""), "max_retry": rp.get("MaximumRetryCount")},
        "platform": str(raw.get("Platform") or ""),
        "ports": ports[:60],
        "mounts": mounts[:50],
        "networks": networks[:20],
        "env_keys": env_keys[:80],
        "labels": safe_labels,
        "log_driver": str(host.get("LogConfig", {}).get("Type") if isinstance(host.get("LogConfig"), dict) else ""),
    }


async def container_inspect(server: dict, container_id: str) -> dict:
    cid = _check_ref(container_id)
    res = await _run(server, ["inspect", cid], timeout=15)
    if res.timed_out:
        raise ContainerError(504, "读取容器详情超时")
    if res.rc != 0:
        err = (res.err or res.out or "").strip()
        if res.rc == 127 or "docker: command not found" in err.lower():
            raise ContainerError(502, "该服务器未安装 Docker")
        raise ContainerError(502, _err_line(res))
    try:
        raw = json.loads(res.out)
    except json.JSONDecodeError:
        raise ContainerError(502, "容器详情解析失败") from None
    return sanitize_inspect(raw)


async def container_exec(server: dict, container_id: str, cmd: str) -> dict:
    cid = _check_ref(container_id)
    cmd = str(cmd or "").strip()
    if not cmd or len(cmd) > 500 or "\x00" in cmd:
        raise ContainerError(400, "命令不能为空且长度不超过 500 字符")
    inner = shlex.quote(cmd)
    script = f"out=$(docker exec {shlex.quote(cid)} sh -lc {inner} 2>&1); rc=$?; printf '%s\n' \"$out\"; exit $rc"
    res = await sshutil.run_script(server, script, timeout=20)
    if res.timed_out:
        raise ContainerError(504, "容器命令执行超时（20s）")
    output = ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()
    return {"ok": res.rc == 0, "rc": res.rc, "output": output[:8000], "timed_out": False}


STACK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


async def stack_action(server: dict, stack: str, action: str) -> dict:
    """对 Compose 栈内全部容器执行同一种启停/重启动作（按 project 标签识别，不依赖 compose 文件）。"""
    stack = str(stack or "").strip()
    if not STACK_RE.match(stack):
        raise ContainerError(400, "Compose 栈名非法")
    if action not in ACTIONS:
        raise ContainerError(400, "不支持的容器操作")
    data = await list_containers(server)
    if not data.get("available"):
        raise ContainerError(502, data.get("reason") or "Docker 不可用")
    targets = [c for c in data.get("containers") or [] if c.get("compose_project") == stack]
    if not targets:
        raise ContainerError(404, "Compose 栈不存在或没有容器")
    items = []
    for c in targets:
        try:
            res = await container_action(server, c["id"], action)
            items.append({"id": c["id"], "name": c["name"], "ok": True, "output": res.get("output", "")[:400]})
        except ContainerError as e:
            items.append({"id": c["id"], "name": c["name"], "ok": False, "error": e.detail})
    return {"stack": stack, "action": action, "items": items, "total": len(items),
            "ok_count": sum(1 for x in items if x["ok"])}
