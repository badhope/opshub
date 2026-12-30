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


# ==========================================================================
# v1.22.0 · 镜像 / 卷 / 网络 / 生命周期 / Compose 部署 / 事件 / Registry
# ==========================================================================
IMAGE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,254}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
ROOT_RE = re.compile(r"^/[A-Za-z0-9_./-]{1,180}$")
PORT_RE = re.compile(r"^(?:\d{1,5}:)?\d{1,5}(?:/(?:tcp|udp))?$")
SAFE_OPTS_RE = re.compile(r"^[A-Za-z0-9_.:/-]{1,200}$")


def _check_name(value: str, label: str) -> str:
    v = str(value or "").strip()
    if not NAME_RE.match(v):
        raise ContainerError(400, f"{label}非法（仅允许字母数字与 _ . -，最长 80）")
    return v


def _check_image_ref(value: str) -> str:
    v = str(value or "").strip()
    if not IMAGE_REF_RE.match(v) or ".." in v or "//" in v:
        raise ContainerError(400, "镜像名称非法")
    return v


def _check_root(value: str, roots: list[str] | None = None) -> str:
    v = str(value or "").strip().rstrip("/")
    if not v or not ROOT_RE.match(v) or "/../" in (v + "/") or v.startswith("/.."):
        raise ContainerError(400, "受管目录路径非法")
    allowed = [str(r).rstrip("/") for r in roots] if roots else ["/opt/opshub/compose"]
    if v not in allowed:
        raise ContainerError(403, "目录不在 compose_roots 受管范围内")
    return v


def _docker_ok(res: sshutil.RunResult, label: str) -> None:
    if res.timed_out:
        raise ContainerError(504, f"{label}超时")
    if res.rc != 0:
        err = (res.err or res.out or "").strip().lower()
        if res.rc == 127 or "docker: command not found" in err or "docker: not found" in err:
            raise ContainerError(502, "该服务器未安装 Docker")
        raise ContainerError(502, _err_line(res))


def _parse_json_lines(out: str) -> list[dict]:
    items = []
    for line in (out or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            items.append(obj)
    return items


async def list_images(server: dict) -> dict:
    res = await _run(server, ["images", "--no-trunc", "--format", "{{json .}}"], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "镜像列表超时")
    if res.rc != 0:
        err = (res.err or res.out or "").strip()
        low = err.lower()
        if res.rc == 127 or "command not found" in low or "not found" in low:
            return {"available": False, "reason": "该服务器未安装 Docker", "images": []}
        if "cannot connect" in low or "permission denied" in low:
            return {"available": False, "reason": "Docker 不可用或当前用户无权访问", "images": []}
        raise ContainerError(502, _err_line(res))
    out = []
    for obj in _parse_json_lines(res.out):
        repo = str(obj.get("Repository") or obj.get("RepoTags") or "<none>")
        tag = str(obj.get("Tag") or "latest")
        dangling = repo in ("<none>", "") or tag == "<none>"
        out.append({"id": str(obj.get("ID") or ""), "short_id": str(obj.get("ID") or "")[:12],
                    "repository": repo, "tag": tag, "ref": "" if dangling else f"{repo}:{tag}",
                    "digest": str(obj.get("Digest") or ""), "created": str(obj.get("CreatedSince") or obj.get("CreatedAt") or ""),
                    "size": str(obj.get("Size") or ""), "dangling": dangling})
    out.sort(key=lambda x: (x["dangling"], x["repository"].lower(), x["tag"]))
    return {"available": True, "reason": "", "images": out, "total": len(out),
            "dangling": sum(1 for x in out if x["dangling"])}


async def image_inspect(server: dict, ref: str) -> dict:
    ref = _check_image_ref(ref)
    res = await _run(server, ["image", "inspect", ref], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "读取镜像详情超时")
    if res.rc != 0:
        raise ContainerError(404 if "no such image" in (res.err or "").lower() else 502, _err_line(res))
    try:
        raw = json.loads(res.out)
        obj = raw[0] if isinstance(raw, list) and raw else {}
    except json.JSONDecodeError:
        raise ContainerError(502, "镜像详情解析失败") from None
    cfg = obj.get("Config") if isinstance(obj.get("Config"), dict) else {}
    env_keys = [str(x).split("=", 1)[0][:80] for x in (cfg.get("Env") or []) if isinstance(x, str)]
    labels = cfg.get("Labels") if isinstance(cfg.get("Labels"), dict) else {}
    return {"id": str(obj.get("Id") or ""), "repo_tags": obj.get("RepoTags") or [], "repo_digests": obj.get("RepoDigests") or [],
            "created": str(obj.get("Created") or ""), "size": int(obj.get("Size") or 0),
            "architecture": str(obj.get("Architecture") or ""), "os": str(obj.get("Os") or ""),
            "env_keys": env_keys[:80], "cmd": [str(x)[:120] for x in (cfg.get("Cmd") or [])][:20],
            "entrypoint": [str(x)[:120] for x in (cfg.get("Entrypoint") or [])][:20],
            "labels": {str(k)[:80]: str(v)[:120] for k, v in list(labels.items())[:40]}}


async def image_pull(server: dict, ref: str) -> dict:
    ref = _check_image_ref(ref)
    res = await _run(server, ["pull", ref], timeout=180)
    _docker_ok(res, "拉取镜像")
    text = ((res.out or "") + "\n" + (res.err or "")).strip()
    return {"ok": True, "ref": ref, "output": text[-4000:]}


async def image_tag(server: dict, ref: str, target: str) -> dict:
    ref = _check_image_ref(ref)
    target = _check_image_ref(target)
    res = await _run(server, ["tag", ref, target], timeout=20)
    _docker_ok(res, "镜像标记")
    return {"ok": True, "ref": ref, "target": target}


async def image_remove(server: dict, ref: str, force: bool = False) -> dict:
    ref = _check_image_ref(ref)
    args = ["rmi"] + (["-f"] if force else []) + [ref]
    res = await _run(server, args, timeout=30)
    _docker_ok(res, "删除镜像")
    return {"ok": True, "ref": ref, "output": (res.out or "").strip()[:1000]}


async def image_prune(server: dict, all_images: bool = False, confirm: str = "") -> dict:
    if str(confirm or "").strip().upper() != "PRUNE":
        raise ContainerError(400, "需要输入确认词 PRUNE 才能清理镜像")
    args = ["image", "prune"] + (["-a"] if all_images else []) + ["-f"]
    res = await _run(server, args, timeout=60)
    _docker_ok(res, "清理镜像")
    return {"ok": True, "all": bool(all_images), "output": (res.out or "").strip()[:1200]}


async def list_volumes(server: dict) -> dict:
    res = await _run(server, ["volume", "ls", "--format", "{{json .}}"], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "卷列表超时")
    if res.rc != 0:
        err = (res.err or res.out or "").lower()
        if res.rc == 127 or "command not found" in err:
            return {"available": False, "reason": "该服务器未安装 Docker", "volumes": []}
        raise ContainerError(502, _err_line(res))
    vols = []
    for obj in _parse_json_lines(res.out):
        name = str(obj.get("Name") or "").strip()
        if not name:
            continue
        vols.append({"name": name, "driver": str(obj.get("Driver") or ""), "scope": str(obj.get("Scope") or ""),
                     "mountpoint": str(obj.get("Mountpoint") or ""), "labels": str(obj.get("Labels") or ""),
                     "created": str(obj.get("CreatedAt") or "")})
    vols.sort(key=lambda x: x["name"].lower())
    return {"available": True, "reason": "", "volumes": vols, "total": len(vols)}


async def volume_inspect(server: dict, name: str) -> dict:
    name = _check_name(name, "卷名")
    res = await _run(server, ["volume", "inspect", name], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "读取卷详情超时")
    if res.rc != 0:
        raise ContainerError(404 if "no such volume" in (res.err or "").lower() else 502, _err_line(res))
    try:
        raw = json.loads(res.out)
        obj = raw[0] if isinstance(raw, list) and raw else {}
    except json.JSONDecodeError:
        raise ContainerError(502, "卷详情解析失败") from None
    return {"name": str(obj.get("Name") or name), "driver": str(obj.get("Driver") or ""),
            "mountpoint": str(obj.get("Mountpoint") or ""), "scope": str(obj.get("Scope") or ""),
            "labels": obj.get("Labels") or {}, "options": obj.get("Options") or {},
            "created": str(obj.get("CreatedAt") or "")}


async def volume_create(server: dict, name: str, driver: str = "local") -> dict:
    name = _check_name(name, "卷名")
    driver = _check_name(driver or "local", "驱动")
    res = await _run(server, ["volume", "create", "--driver", driver, name], timeout=25)
    _docker_ok(res, "创建卷")
    return {"ok": True, "name": name, "output": (res.out or "").strip()[:500]}


async def volume_remove(server: dict, name: str, confirm: str = "") -> dict:
    name = _check_name(name, "卷名")
    if str(confirm or "").strip() != name:
        raise ContainerError(400, "需要输入卷名作为确认词")
    res = await _run(server, ["volume", "rm", name], timeout=25)
    _docker_ok(res, "删除卷")
    return {"ok": True, "name": name}


async def volume_prune(server: dict, confirm: str = "") -> dict:
    if str(confirm or "").strip().upper() != "PRUNE":
        raise ContainerError(400, "需要输入确认词 PRUNE")
    res = await _run(server, ["volume", "prune", "-f"], timeout=40)
    _docker_ok(res, "清理卷")
    return {"ok": True, "output": (res.out or "").strip()[:1000]}


async def list_networks(server: dict) -> dict:
    res = await _run(server, ["network", "ls", "--format", "{{json .}}"], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "网络列表超时")
    if res.rc != 0:
        err = (res.err or res.out or "").lower()
        if res.rc == 127 or "command not found" in err:
            return {"available": False, "reason": "该服务器未安装 Docker", "networks": []}
        raise ContainerError(502, _err_line(res))
    nets = []
    for obj in _parse_json_lines(res.out):
        name = str(obj.get("Name") or "").strip()
        if not name:
            continue
        nets.append({"id": str(obj.get("ID") or ""), "name": name, "driver": str(obj.get("Driver") or ""),
                     "scope": str(obj.get("Scope") or ""), "ipv6": str(obj.get("IPv6") or ""),
                     "internal": str(obj.get("Internal") or "")})
    nets.sort(key=lambda x: x["name"].lower())
    return {"available": True, "reason": "", "networks": nets, "total": len(nets)}


async def network_inspect(server: dict, name: str) -> dict:
    name = _check_name(name, "网络名")
    res = await _run(server, ["network", "inspect", name], timeout=20)
    if res.timed_out:
        raise ContainerError(504, "读取网络详情超时")
    if res.rc != 0:
        raise ContainerError(404 if "no such network" in (res.err or "").lower() else 502, _err_line(res))
    try:
        raw = json.loads(res.out)
        obj = raw[0] if isinstance(raw, list) and raw else {}
    except json.JSONDecodeError:
        raise ContainerError(502, "网络详情解析失败") from None
    containers = []
    for cid, info in (obj.get("Containers") or {}).items():
        if isinstance(info, dict):
            containers.append({"id": str(cid)[:12], "name": str(info.get("Name") or ""),
                               "ipv4": str(info.get("IPv4Address") or ""), "ipv6": str(info.get("IPv6Address") or "")})
    return {"id": str(obj.get("Id") or ""), "name": str(obj.get("Name") or name), "driver": str(obj.get("Driver") or ""),
            "scope": str(obj.get("Scope") or ""), "subnet": ", ".join(
                str(x.get("Subnet") or "") for x in (obj.get("IPAM") or {}).get("Config") or [] if isinstance(x, dict)),
            "gateway": ", ".join(str(x.get("Gateway") or "") for x in (obj.get("IPAM") or {}).get("Config") or [] if isinstance(x, dict)),
            "internal": bool(obj.get("Internal")), "containers": containers[:80]}


async def network_create(server: dict, name: str, driver: str = "bridge") -> dict:
    name = _check_name(name, "网络名")
    driver = _check_name(driver or "bridge", "驱动")
    res = await _run(server, ["network", "create", "--driver", driver, name], timeout=25)
    _docker_ok(res, "创建网络")
    return {"ok": True, "name": name, "output": (res.out or "").strip()[:500]}


async def network_remove(server: dict, name: str, confirm: str = "") -> dict:
    name = _check_name(name, "网络名")
    if str(confirm or "").strip() != name:
        raise ContainerError(400, "需要输入网络名作为确认词")
    res = await _run(server, ["network", "rm", name], timeout=25)
    _docker_ok(res, "删除网络")
    return {"ok": True, "name": name}


LIFECYCLE_ACTIONS = ("pause", "unpause", "kill", "remove")


async def container_lifecycle(server: dict, container_id: str, action: str, confirm: str = "",
                              force: bool = False) -> dict:
    cid = _check_ref(container_id)
    if action not in LIFECYCLE_ACTIONS:
        raise ContainerError(400, "不支持的生命周期操作")
    if action == "remove":
        if str(confirm or "").strip().upper() not in ("REMOVE", "删除"):
            raise ContainerError(400, "删除容器需要输入确认词 REMOVE")
        args = ["rm"] + (["-f"] if force else []) + [cid]
    else:
        args = [action, cid]
    res = await _run(server, args, timeout=30)
    _docker_ok(res, "容器生命周期操作")
    return {"ok": True, "action": action, "container_id": cid, "output": (res.out or "").strip()[:1000]}


async def container_rename(server: dict, container_id: str, new_name: str) -> dict:
    cid = _check_ref(container_id)
    new_name = _check_name(new_name, "新容器名")
    res = await _run(server, ["rename", cid, new_name], timeout=20)
    _docker_ok(res, "容器重命名")
    return {"ok": True, "container_id": cid, "name": new_name}


async def container_update(server: dict, container_id: str, cpus: float | None, memory_mb: int | None,
                           restart_policy: str = "", pids_limit: int | None = None) -> dict:
    cid = _check_ref(container_id)
    args = ["update"]
    changed = []
    if cpus is not None:
        if not (0.01 <= float(cpus) <= 256):
            raise ContainerError(400, "CPU 限制需要在 0.01–256 之间")
        args += ["--cpus", str(float(cpus))]
        changed.append(f"cpus={cpus}")
    if memory_mb is not None:
        if not (16 <= int(memory_mb) <= 1048576):
            raise ContainerError(400, "内存限制需要在 16–1048576 MB 之间")
        args += ["--memory", f"{int(memory_mb)}m"]
        changed.append(f"memory_mb={memory_mb}")
    if restart_policy:
        rp = str(restart_policy).strip()
        if not re.match(r"^(no|always|unless-stopped|on-failure(?::\d{1,3})?)$", rp):
            raise ContainerError(400, "重启策略非法")
        args += ["--restart", rp]
        changed.append(f"restart={rp}")
    if pids_limit is not None:
        if not (1 <= int(pids_limit) <= 1048576):
            raise ContainerError(400, "PIDs 限制范围非法")
        args += ["--pids-limit", str(int(pids_limit))]
        changed.append(f"pids_limit={pids_limit}")
    if not changed:
        raise ContainerError(400, "没有需要更新的参数")
    args.append(cid)
    res = await _run(server, args, timeout=25)
    _docker_ok(res, "更新容器资源")
    return {"ok": True, "container_id": cid, "changed": changed, "output": (res.out or "").strip()[:800]}


async def container_create(server: dict, spec: dict) -> dict:
    """按白名单参数生成 docker run -d（调用方已解析 vault 机密，这里只接收明文参数且不写日志）。"""
    image = _check_image_ref(str(spec.get("image") or ""))
    name = _check_name(str(spec.get("name") or ""), "容器名")
    if not image or not name:
        raise ContainerError(400, "镜像与容器名必填")
    args = ["run", "-d", "--name", name]
    restart = str(spec.get("restart") or "unless-stopped").strip()
    if not re.match(r"^(no|always|unless-stopped|on-failure(?::\d{1,3})?)$", restart):
        raise ContainerError(400, "重启策略非法")
    args += ["--restart", restart]
    for p in spec.get("ports") or []:
        pp = str(p).strip()
        if not PORT_RE.match(pp):
            raise ContainerError(400, f"端口映射非法：{pp[:40]}")
        args += ["-p", pp]
    for v in spec.get("volumes") or []:
        vv = str(v).strip()
        if not vv or len(vv) > 400 or not SAFE_OPTS_RE.match(vv.replace(",", ":")):
            raise ContainerError(400, "挂载卷格式非法（示例 /data/a:/app/data:ro）")
        args += ["-v", vv]
    for k, val in (spec.get("env") or {}).items():
        key = str(k).strip()
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]{0,80}$", key):
            raise ContainerError(400, f"环境变量名非法：{key[:40]}")
        args += ["-e", f"{key}={str(val)[:4000]}"]
    net = str(spec.get("network") or "").strip()
    if net:
        args += ["--network", _check_name(net, "网络名")]
    for k, val in (spec.get("labels") or {}).items():
        key = str(k).strip()
        if not re.match(r"^[A-Za-z0-9_.-]{1,80}$", key):
            raise ContainerError(400, "标签名非法")
        args += ["--label", f"{key}={str(val)[:200]}"]
    if spec.get("cpus") is not None:
        c = float(spec["cpus"])
        if not (0.01 <= c <= 256):
            raise ContainerError(400, "CPU 限制非法")
        args += ["--cpus", str(c)]
    if spec.get("memory_mb") is not None:
        m = int(spec["memory_mb"])
        if not (16 <= m <= 1048576):
            raise ContainerError(400, "内存限制非法")
        args += ["--memory", f"{m}m"]
    hc = str(spec.get("health_cmd") or "").strip()
    if hc:
        if len(hc) > 300 or "\n" in hc or "\x00" in hc:
            raise ContainerError(400, "健康检查命令非法")
        args += ["--health-cmd", hc, "--health-interval", "30s", "--health-retries", "3"]
    # 预检：容器名已存在则拒绝
    pre = await _run(server, ["ps", "-a", "--format", "{{.Names}}"], timeout=15)
    if pre.rc == 0 and name in [x.strip() for x in (pre.out or "").splitlines() if x.strip()]:
        raise ContainerError(409, f"容器名已存在：{name}")
    args.append(image)
    res = await _run(server, args, timeout=90)
    _docker_ok(res, "创建并启动容器")
    return {"ok": True, "name": name, "image": image, "container_id": (res.out or "").strip()[:64]}


async def list_events(server: dict, since_minutes: int = 60, limit: int = 200) -> dict:
    since_minutes = max(1, min(int(since_minutes), 1440))
    limit = max(1, min(int(limit), 500))
    res = await _run(server, ["events", "--since", f"{since_minutes}m", "--until", "now", "--format", "{{json .}}"], timeout=25)
    if res.timed_out:
        raise ContainerError(504, "读取 Docker 事件超时")
    if res.rc != 0:
        err = (res.err or res.out or "").lower()
        if res.rc == 127 or "command not found" in err:
            return {"available": False, "reason": "该服务器未安装 Docker", "events": []}
        raise ContainerError(502, _err_line(res))
    events = []
    for obj in _parse_json_lines(res.out):
        actor = obj.get("Actor") if isinstance(obj.get("Actor"), dict) else {}
        attrs = actor.get("Attributes") if isinstance(actor.get("Attributes"), dict) else {}
        events.append({"type": str(obj.get("Type") or ""), "action": str(obj.get("Action") or ""),
                       "actor_id": str(actor.get("ID") or "")[:12], "name": str(attrs.get("name") or ""),
                       "image": str(attrs.get("image") or attrs.get("containerImage") or ""),
                       "time": int(obj.get("time") or 0), "time_nano": str(obj.get("timeNano") or "")})
    events.sort(key=lambda x: (x["time"], x["time_nano"]), reverse=True)
    return {"available": True, "reason": "", "events": events[:limit], "total": len(events),
            "since_minutes": since_minutes}


async def compose_deploy(server: dict, root: str, stack: str, yaml_content: str, env_content: str = "",
                         action: str = "up", username: str = "", allowed_roots: list[str] | None = None) -> dict:
    """把 compose 文件写入受管目录、校验、备份旧版并执行 up；失败自动回滚上一版。"""
    root = _check_root(root, allowed_roots)
    stack = _check_name(stack, "栈名")
    action = str(action or "up").strip()
    if action not in ("up", "down", "pull", "restart", "rollback"):
        raise ContainerError(400, "不支持的 Compose 操作")
    workdir = f"{root}/{stack}"
    script = ["set -e", f"mkdir -p {shlex.quote(workdir)}"]
    if action in ("up", "rollback") and action != "rollback":
        yaml_content = str(yaml_content or "")
        env_content = str(env_content or "")
        if not yaml_content.strip() or len(yaml_content) > 65536:
            raise ContainerError(400, "compose YAML 不能为空且不超过 64KB")
        if len(env_content) > 32768:
            raise ContainerError(400, ".env 内容不能超过 32KB")
        import base64
        b64y = base64.b64encode(yaml_content.encode("utf-8")).decode("ascii")
        b64e = base64.b64encode(env_content.encode("utf-8")).decode("ascii")
        script += [
            "cd " + shlex.quote(workdir),
            "if [ -f docker-compose.yml ]; then cp docker-compose.yml .docker-compose.prev.yml; fi",
            f"printf '%s' {shlex.quote(b64y)} | base64 -d > .docker-compose.new.yml",
            "if ! docker compose -f .docker-compose.new.yml config -q >/dev/null 2>.compose-err.txt; then head -c 500 .compose-err.txt >&2; rm -f .docker-compose.new.yml; exit 20; fi",
            "mv .docker-compose.new.yml docker-compose.yml",
        ]
        if env_content:
            script.append(f"printf '%s' {shlex.quote(b64e)} | base64 -d > .env.tmp && mv .env.tmp .env")
    else:
        script.append("cd " + shlex.quote(workdir))
    if action == "up":
        script.append("out=$(docker compose up -d --remove-orphans 2>&1); code=$?; if [ $code -ne 0 ]; then if [ -f .docker-compose.prev.yml ]; then cp .docker-compose.prev.yml docker-compose.yml; fi; printf '%s\\n' \"$out\" >&2; exit $code; fi; printf '%s\\n' \"$out\"")
    elif action == "down":
        script.append("out=$(docker compose down 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code")
    elif action == "pull":
        script.append("out=$(docker compose pull 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code")
    elif action == "restart":
        script.append("out=$(docker compose restart 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code")
    elif action == "rollback":
        script.append("if [ ! -f .docker-compose.prev.yml ]; then echo '没有可回滚的上一版 compose 文件' >&2; exit 21; fi; cp .docker-compose.prev.yml docker-compose.yml; out=$(docker compose up -d --remove-orphans 2>&1); code=$?; printf '%s\\n' \"$out\"; exit $code")
    script_text = "\n".join(script)
    res = await sshutil.run_script(server, script_text, timeout=180)
    if res.timed_out:
        raise ContainerError(504, "Compose 操作超时")
    if res.rc != 0:
        raise ContainerError(400 if res.rc in (20, 21) else 502, _err_line(res) if res.rc not in (20, 21) else ((res.err or res.out or "compose 校验失败").strip()[:400]))
    return {"ok": True, "stack": stack, "root": root, "action": action,
            "output": ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()[:4000]}


async def compose_list_managed(server: dict, roots: list[str]) -> list[dict]:
    """列出受管目录下实际存在的 compose 文件（只读）。"""
    out = []
    for root in roots:
        root = _check_root(root, roots)
        script = f"find {shlex.quote(root)} -maxdepth 2 \\( -name docker-compose.yml -o -name compose.yml \\) -type f 2>/dev/null | head -60"
        res = await sshutil.run_script(server, script, timeout=15)
        for line in (res.out or "").splitlines():
            if not line.strip():
                continue
            out.append({"path": line.strip(), "root": root, "stack": line.strip().split("/")[-2] if "/" in line else ""})
    return out


async def compose_git_deploy(server: dict, root: str, stack: str, repo_url: str, branch: str = "main",
                             subdir: str = "", username: str = "", password: str = "",
                             allowed_roots: list[str] | None = None) -> dict:
    """Git 源 Compose 部署：拉取代码到受管目录后执行 compose up。凭据仅本次命令环境使用。"""
    root = _check_root(root, allowed_roots)
    stack = _check_name(stack, "栈名")
    repo = str(repo_url or "").strip()
    if not re.match(r"^(https://|http://|ssh://|git@)[^\s]{3,400}$", repo):
        raise ContainerError(400, "Git 仓库地址仅支持 http(s)/ssh")
    branch = str(branch or "main").strip()
    if not re.match(r"^[A-Za-z0-9._/-]{1,80}$", branch) or ".." in branch:
        raise ContainerError(400, "分支名非法")
    sub = str(subdir or "").strip().strip("/")
    if sub and (".." in sub or not re.match(r"^[A-Za-z0-9_./-]{1,160}$", sub)):
        raise ContainerError(400, "仓库子目录非法")
    workdir = f"{root}/{stack}"
    script = ["set -e", f"mkdir -p {shlex.quote(root)}"]
    if username or password:
        u = shlex.quote(username or "x-access-token")
        p = shlex.quote(password or "")
        # 通过 GIT_ASKPASS 避免把凭据写进 URL 与磁盘
        script += ["ASKPASS=$(mktemp)", "printf '#!/bin/sh\\ncase \"$1\" in *Username*) echo " + u + ";; *) echo " + p + ";; esac\\n' > \"$ASKPASS\"", "chmod 700 \"$ASKPASS\"", "export GIT_ASKPASS=$ASKPASS GIT_TERMINAL_PROMPT=0"]
        cleanup = "rm -f $ASKPASS"
    else:
        cleanup = "true"
    script += [
        f"if [ -d {shlex.quote(workdir)}/.git ]; then cd {shlex.quote(workdir)} && out=$(git fetch --depth 1 origin {shlex.quote(branch)} 2>&1 && git checkout -q FETCH_HEAD 2>&1); else rm -rf {shlex.quote(workdir)} && out=$(git clone --depth 1 -b {shlex.quote(branch)} {shlex.quote(repo)} {shlex.quote(workdir)} 2>&1); fi",
        "code=$?; if [ $code -ne 0 ]; then " + cleanup + "; echo \"${out: -600}\" >&2; exit $code; fi",
        "cd " + shlex.quote(workdir + ("/" + sub if sub else "")),
        "if [ ! -f docker-compose.yml ] && [ ! -f compose.yml ]; then " + cleanup + "; echo '仓库目标目录缺少 compose 文件' >&2; exit 22; fi",
        "out2=$(docker compose up -d --remove-orphans 2>&1); code=$?; " + cleanup + "; printf '%s\\n' \"$out2\"; exit $code",
    ]
    res = await sshutil.run_script(server, "\n".join(script), timeout=240)
    if res.timed_out:
        raise ContainerError(504, "Git 源 Compose 部署超时")
    if res.rc != 0:
        raise ContainerError(400 if res.rc == 22 else 502, _err_line(res))
    commit = ""
    r2 = await sshutil.run_script(server, f"cd {shlex.quote(workdir)} && git rev-parse --short HEAD 2>/dev/null || true", timeout=10)
    commit = (r2.out or "").strip()[:40]
    return {"ok": True, "stack": stack, "repo_url": repo, "branch": branch, "subdir": sub,
            "commit": commit, "output": (res.out or "").strip()[:3000]}


async def registry_login(server: dict, registry: str, username: str, password: str) -> dict:
    registry = str(registry or "").strip() or "docker.io"
    if not re.match(r"^[A-Za-z0-9._:-]{1,120}$", registry):
        raise ContainerError(400, "Registry 地址非法")
    if not username or not password:
        raise ContainerError(400, "Registry 用户名与密码必填")
    import base64
    b64 = base64.b64encode(password.encode("utf-8")).decode("ascii")
    script = f"printf '%s' {shlex.quote(b64)} | base64 -d | docker login {shlex.quote(registry)} --username {shlex.quote(username[:120])} --password-stdin 2>&1"
    res = await sshutil.run_script(server, script, timeout=30)
    if res.timed_out:
        raise ContainerError(504, "Registry 登录超时")
    out = (res.out or "").strip()
    if res.rc != 0:
        raise ContainerError(502, out[:300] or "Registry 登录失败")
    return {"ok": True, "registry": registry, "output": out[:500]}


async def registry_logout(server: dict, registry: str) -> dict:
    registry = str(registry or "").strip() or "docker.io"
    if not re.match(r"^[A-Za-z0-9._:-]{1,120}$", registry):
        raise ContainerError(400, "Registry 地址非法")
    res = await _run(server, ["logout", registry], timeout=20)
    _docker_ok(res, "Registry 登出")
    return {"ok": True, "registry": registry, "output": (res.out or "").strip()[:300]}


async def image_updates(server: dict) -> dict:
    """镜像更新检测：对比本地 RepoDigests 与 registry manifest digest（尽力而为，网络不可达则标 unknown）。"""
    listing = await list_images(server)
    if not listing.get("available"):
        return {"available": False, "reason": listing.get("reason", ""), "items": []}
    items = []
    for img in listing.get("images", []):
        if img.get("dangling") or not img.get("ref"):
            continue
        ref = img["ref"]
        if len(items) >= 20:
            break
        r = await _run(server, ["manifest", "inspect", "--verbose", ref], timeout=20)
        status, remote = "unknown", ""
        if r.rc == 0:
            # 从输出中提取 digest 摘要（兼容 JSON 数组或纯文本）
            m = re.findall(r'"Digest"\s*:\s*"(sha256:[a-f0-9]{64})"|Digest:\s*(sha256:[a-f0-9]{64})', r.out or "")
            flat = [a or b for a, b in m]
            remote = flat[-1] if flat else ""
            local = str(img.get("digest") or "")
            if remote and local:
                status = "update" if remote not in local and local not in remote else "current"
            elif remote:
                rr = await _run(server, ["image", "inspect", "--format", '{{json .RepoDigests}}', ref], timeout=15)
                if rr.rc == 0 and remote in (rr.out or ""):
                    status = "current"
                elif rr.rc == 0:
                    status = "update"
        items.append({"ref": ref, "repository": img["repository"], "tag": img["tag"], "local_digest": img.get("digest", ""),
                      "remote_digest": remote, "status": status, "error": "" if r.rc == 0 else (r.err or "")[:120]})
    return {"available": True, "items": items, "updates": sum(1 for x in items if x["status"] == "update")}
