"""Docker 容器概览与启停控制（本地 / SSH 均通过 bash -s 执行 docker CLI）。"""
from __future__ import annotations

import json
import re
import shlex

import sshutil

ACTIONS = ("start", "stop", "restart")
CONTAINER_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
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
    return {"available": True, "reason": "", "containers": items, "counts": _counts(items)}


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
    text = ANSI_RE.sub("", (res.out or "") + (res.err or ""))
    truncated = len(text.encode("utf-8", "ignore")) > MAX_LOGS
    if truncated:
        raw = text.encode("utf-8", "ignore")[-MAX_LOGS:]
        text = raw.decode("utf-8", "ignore")
    return {"id": cid, "tail": tail, "truncated": truncated, "text": text}
