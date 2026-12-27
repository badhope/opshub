"""SSH / 本地命令执行与终端封装。

- 远端（transport=ssh）：使用 asyncssh（成熟 SSH 协议库）完成连接、执行脚本与 PTY 终端。
- 本机（transport=local）：执行用 asyncio 子进程；交互终端用 ptyprocess 伪终端。
统一返回 RunResult，业务层不需要关心底层走哪条路。
"""
from __future__ import annotations

import abc
import asyncio
import os
import re
import time

import asyncssh
import ptyprocess

UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:\-]+$")


class RunResult:
    __slots__ = ("rc", "out", "err", "ms", "timed_out")

    def __init__(self, rc: int, out: str, err: str, ms: int, timed_out: bool = False):
        self.rc = rc
        self.out = out
        self.err = err
        self.ms = ms
        self.timed_out = timed_out


def valid_unit(name: str) -> bool:
    return bool(name) and bool(UNIT_RE.match(name))


def _known_hosts(server: dict) -> str:
    return server.get("known_hosts") or os.path.expanduser("~/.ssh/known_hosts")


def _key_path(server: dict) -> str:
    return server.get("key") or os.path.expanduser("~/.ssh/id_ed25519")


async def _connect(server: dict) -> asyncssh.SSHClientConnection:
    """按 inventory 里的 host / ssh_host、port / ssh_port、user、key 建立 SSH 连接。"""
    return await asyncssh.connect(
        host=server.get("ssh_host") or server["host"],
        port=int(server.get("ssh_port") or server.get("port", 22)),
        username=server.get("user", "root"),
        client_keys=[_key_path(server)],
        known_hosts=_known_hosts(server),
        agent_path=None,
        connect_timeout=7,
        login_timeout=8,
        keepalive_interval=15,
        keepalive_count_max=2,
    )


def _err_text(e: BaseException) -> str:
    if isinstance(e, asyncio.TimeoutError):
        return "连接超时"
    if isinstance(e, asyncssh.PermissionDenied):
        return "Permission denied（密钥未授权）"
    if isinstance(e, asyncssh.HostKeyNotVerifiable):
        return "主机密钥校验失败"
    msg = str(e).strip() or type(e).__name__
    return f"{type(e).__name__}: {msg}"[:200]


async def run_script(server: dict, script: str, timeout: float = 25.0) -> RunResult:
    """在目标机上用 `bash -s` 执行一段 shell 脚本（脚本通过 stdin 传入）。"""
    t0 = time.monotonic()
    if server.get("transport") == "local":
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        env.setdefault("LANG", "C")
        try:
            proc = await asyncio.create_subprocess_exec(
                "bash", "-s", stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env,
            )
        except Exception as e:
            return RunResult(255, "", f"exec error: {e}", 0)
        try:
            out, err = await asyncio.wait_for(proc.communicate(script.encode()), timeout=timeout)
            return RunResult(proc.returncode if proc.returncode is not None else -1,
                             out.decode("utf-8", "replace"), err.decode("utf-8", "replace"),
                             int((time.monotonic() - t0) * 1000))
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await asyncio.wait_for(proc.wait(), timeout=2)
            except (ProcessLookupError, asyncio.TimeoutError):
                pass
            return RunResult(-1, "", "timeout", int((time.monotonic() - t0) * 1000), True)

    conn = None
    try:
        conn = await asyncio.wait_for(_connect(server), timeout=min(10.0, timeout))
        res = await asyncio.wait_for(conn.run("bash -s", input=script, check=False), timeout=timeout)
        ms = int((time.monotonic() - t0) * 1000)
        rc = res.exit_status if res.exit_status is not None else -1
        return RunResult(rc, res.stdout or "", res.stderr or "", ms)
    except asyncio.TimeoutError:
        return RunResult(-1, "", "timeout", int((time.monotonic() - t0) * 1000), True)
    except Exception as e:
        return RunResult(255, "", _err_text(e), int((time.monotonic() - t0) * 1000))
    finally:
        if conn is not None:
            conn.close()
            try:
                await asyncio.wait_for(conn.wait_closed(), timeout=3)
            except Exception:
                pass


# ==========================================================================
# 交互式终端（WebSocket ↔ PTY）
# ==========================================================================

class TerminalSession(abc.ABC):
    """统一终端会话接口：read()/write()/resize()/wait()/close()。"""

    @abc.abstractmethod
    async def read(self, n: int = 65536) -> bytes: ...

    @abc.abstractmethod
    async def write(self, data: str) -> None: ...

    @abc.abstractmethod
    def resize(self, cols: int, rows: int) -> None: ...

    @abc.abstractmethod
    async def wait(self) -> int: ...

    @abc.abstractmethod
    async def close(self) -> None: ...


class LocalTerminal(TerminalSession):
    """本机 shell：ptyprocess 伪终端（读取在线程池里做，避免阻塞事件循环）。"""

    def __init__(self, cols: int = 80, rows: int = 24):
        env = dict(os.environ)
        env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"})
        self.proc = ptyprocess.PtyProcess.spawn(["bash", "-l"], env=env, dimensions=(rows, cols))

    async def read(self, n: int = 65536) -> bytes:
        try:
            return await asyncio.to_thread(self.proc.read, n)
        except (EOFError, OSError):
            return b""

    async def write(self, data: str) -> None:
        try:
            self.proc.write(data.encode("utf-8"))
        except OSError:
            pass

    def resize(self, cols: int, rows: int) -> None:
        try:
            self.proc.setwinsize(rows, cols)
        except OSError:
            pass

    async def wait(self) -> int:
        try:
            return await asyncio.to_thread(self.proc.wait)
        except Exception:
            return -1

    async def close(self) -> None:
        try:
            if self.proc.isalive():
                self.proc.terminate(force=True)
        except Exception:
            pass
        try:
            self.proc.close(force=True)
        except Exception:
            pass


class SSHTerminal(TerminalSession):
    """远端 shell：asyncssh 的 PTY 通道。"""

    def __init__(self, conn: asyncssh.SSHClientConnection, proc: asyncssh.SSHClientProcess):
        self.conn = conn
        self.proc = proc

    async def read(self, n: int = 65536) -> bytes:
        try:
            return await self.proc.stdout.read(n)
        except (asyncssh.Error, OSError):
            return b""

    async def write(self, data: str) -> None:
        try:
            self.proc.stdin.write(data.encode("utf-8"))
            await self.proc.stdin.drain()
        except (asyncssh.Error, OSError):
            pass

    def resize(self, cols: int, rows: int) -> None:
        try:
            self.proc.change_terminal_size(cols, rows)
        except Exception:
            pass

    async def wait(self) -> int:
        try:
            await self.proc.wait()
            return self.proc.exit_status if self.proc.exit_status is not None else 0
        except Exception:
            return -1

    async def close(self) -> None:
        try:
            self.proc.close()
        except Exception:
            pass
        try:
            self.conn.close()
            await asyncio.wait_for(self.conn.wait_closed(), timeout=3)
        except Exception:
            pass


async def open_terminal(server: dict, cols: int = 80, rows: int = 24) -> TerminalSession:
    """建立一个交互式终端会话。"""
    if server.get("transport") == "local":
        return LocalTerminal(cols=cols, rows=rows)
    conn = await asyncio.wait_for(_connect(server), timeout=12)
    try:
        proc = await conn.create_process(term_type="xterm-256color", term_size=(cols, rows), encoding=None)
    except Exception:
        conn.close()
        try:
            await asyncio.wait_for(conn.wait_closed(), timeout=2)
        except Exception:
            pass
        raise
    return SSHTerminal(conn, proc)