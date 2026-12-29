"""服务器只读文件浏览、文本预览与下载（本机直接读文件，远端走 SFTP）。"""
from __future__ import annotations

import asyncio
import os
import posixpath
import stat as statmod
from contextlib import asynccontextmanager

import asyncssh

import sshutil

try:
    from pygments import highlight as pygments_highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import TextLexer, guess_lexer_for_filename
    _HL_FORMATTER = HtmlFormatter(style="monokai", noclasses=True, nowrap=True)
    HAS_PYGMENTS = True
except ImportError:  # 未安装 pygments 时降级为纯文本预览
    HAS_PYGMENTS = False
    _HL_FORMATTER = None

MAX_ENTRIES = 500
MAX_PREVIEW = 192 * 1024
MAX_DOWNLOAD = 5 * 1024 * 1024
MAX_HIGHLIGHT = 64 * 1024


class FileError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def normalize_path(path: str | None) -> str:
    raw = str(path or "/").strip() or "/"
    if "\x00" in raw:
        raise FileError(400, "路径非法")
    if not raw.startswith("/"):
        raw = "/" + raw
    return posixpath.normpath("/" + raw.lstrip("/"))


def _entry(name: str, path: str, mode: int, size: int | None, mtime: int, is_link: bool) -> dict:
    return {
        "name": name,
        "path": path,
        "is_dir": statmod.S_ISDIR(mode),
        "is_link": is_link,
        "size": None if statmod.S_ISDIR(mode) else size,
        "mtime": mtime,
        "mode": statmod.filemode(mode),
    }


def _sort_entries(entries: list[dict]) -> list[dict]:
    entries.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
    return entries


def _local_entries(path: str) -> tuple[list[dict], bool]:
    try:
        with os.scandir(path) as it:
            items = list(it)
    except FileNotFoundError:
        raise FileError(404, "目录不存在") from None
    except NotADirectoryError:
        raise FileError(400, "不是目录") from None
    except PermissionError:
        raise FileError(403, "没有权限读取该目录") from None
    except OSError as e:
        raise FileError(500, f"读取失败：{e}") from None
    entries = []
    for entry in items:
        try:
            st = entry.stat(follow_symlinks=False)
        except OSError:
            continue
        entries.append(_entry(entry.name, posixpath.join(path, entry.name), st.st_mode, st.st_size,
                              int(st.st_mtime), statmod.S_ISLNK(st.st_mode)))
    _sort_entries(entries)
    return entries[:MAX_ENTRIES], len(entries) > MAX_ENTRIES


@asynccontextmanager
async def _sftp(server: dict):
    try:
        conn = await asyncio.wait_for(sshutil.connect(server), timeout=12)
    except asyncio.TimeoutError:
        raise FileError(504, "SSH 连接超时") from None
    except Exception as e:
        raise FileError(502, f"SSH 连接失败：{sshutil._err_text(e)}") from None
    try:
        async with conn.start_sftp_client() as sftp:
            yield sftp
    except FileError:
        raise
    except asyncssh.SFTPNoSuchFile:
        raise FileError(404, "文件或目录不存在") from None
    except asyncssh.SFTPPermissionDenied:
        raise FileError(403, "没有权限访问该路径") from None
    except asyncssh.SFTPError as e:
        raise FileError(400, f"SFTP 错误：{e}") from None
    except asyncio.TimeoutError:
        raise FileError(504, "读取超时") from None
    finally:
        conn.close()
        try:
            await asyncio.wait_for(conn.wait_closed(), timeout=3)
        except Exception:
            pass


async def _remote_entries(server: dict, path: str) -> tuple[list[dict], bool]:
    async with _sftp(server) as sftp:
        names = list(await sftp.listdir(path))
        names.sort()
        truncated = len(names) > MAX_ENTRIES
        names = names[:MAX_ENTRIES]

        async def stat_one(name: str) -> dict | None:
            full = posixpath.join(path, name)
            try:
                attrs = await sftp.lstat(full)
            except Exception:
                return None
            mode = attrs.permissions or 0
            return _entry(name, full, mode, attrs.size or 0, int(attrs.mtime or 0),
                          statmod.S_ISLNK(mode))

        found = await asyncio.gather(*(stat_one(n) for n in names))
        entries = [e for e in found if e is not None]
        _sort_entries(entries)
        return entries, truncated


async def _remote_read(server: dict, path: str, max_bytes: int, check_limit: int | None = None) -> tuple[int, bytes]:
    async with _sftp(server) as sftp:
        attrs = await sftp.stat(path)
        mode = attrs.permissions or 0
        if statmod.S_ISDIR(mode):
            raise FileError(400, "这是一个目录，无法读取为文件")
        size = int(attrs.size or 0)
        if check_limit is not None and size > check_limit:
            raise FileError(413, f"文件超过 {check_limit // 1024 // 1024} MB，请使用 Web 终端查看")
        async with sftp.open(path, "rb", encoding=None) as fh:
            data = await fh.read(max_bytes)
        return size, data


def _local_read(path: str, max_bytes: int, check_limit: int | None = None) -> tuple[int, bytes]:
    try:
        st = os.stat(path)
    except FileNotFoundError:
        raise FileError(404, "文件不存在") from None
    except PermissionError:
        raise FileError(403, "没有权限读取该文件") from None
    except OSError as e:
        raise FileError(500, f"读取失败：{e}") from None
    if statmod.S_ISDIR(st.st_mode):
        raise FileError(400, "这是一个目录，无法读取为文件")
    if not statmod.S_ISREG(st.st_mode):
        raise FileError(400, "只能读取普通文件")
    if check_limit is not None and st.st_size > check_limit:
        raise FileError(413, f"文件超过 {check_limit // 1024 // 1024} MB，请使用 Web 终端查看")
    try:
        with open(path, "rb") as fh:
            return st.st_size, fh.read(max_bytes)
    except PermissionError:
        raise FileError(403, "没有权限读取该文件") from None
    except OSError as e:
        raise FileError(500, f"读取失败：{e}") from None


async def list_dir(server: dict, path: str | None) -> dict:
    p = normalize_path(path)
    if server.get("transport") == "local":
        try:
            entries, truncated = await asyncio.to_thread(_local_entries, p)
        except FileError:
            raise
    else:
        entries, truncated = await _remote_entries(server, p)
    return {"path": p, "parent": None if p == "/" else posixpath.dirname(p), "entries": entries, "truncated": truncated}


def highlight_text(text: str, filename: str) -> tuple[str, str]:
    """用 Pygments 做只读语法高亮：返回 (语言名, HTML)；超长/未知类型/未安装时返回 ("", "")。"""
    if not HAS_PYGMENTS or not text or len(text) > MAX_HIGHLIGHT:
        return "", ""
    try:
        lexer = guess_lexer_for_filename(filename or "", text)
        if isinstance(lexer, TextLexer):
            return "", ""
        return str(lexer.name), str(pygments_highlight(text, lexer, _HL_FORMATTER))
    except Exception:
        return "", ""


async def preview_file(server: dict, path: str | None) -> dict:
    p = normalize_path(path)
    try:
        if server.get("transport") == "local":
            size, data = await asyncio.to_thread(_local_read, p, MAX_PREVIEW)
        else:
            size, data = await _remote_read(server, p, MAX_PREVIEW)
    except FileError:
        raise
    truncated = size > MAX_PREVIEW
    binary = b"\x00" in data[:4096]
    text = ""
    if not binary:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            if truncated:
                text = data.decode("utf-8", "ignore")
            else:
                binary = True
    name = posixpath.basename(p) or "/"
    syntax, highlighted = ("", "") if binary else highlight_text(text, name)
    return {"path": p, "name": name, "size": size, "binary": binary, "truncated": truncated,
            "content": text, "syntax": syntax, "highlighted": highlighted}


async def download_file(server: dict, path: str | None) -> tuple[str, bytes]:
    p = normalize_path(path)
    try:
        if server.get("transport") == "local":
            _, data = await asyncio.to_thread(_local_read, p, MAX_DOWNLOAD + 1, MAX_DOWNLOAD)
        else:
            _, data = await _remote_read(server, p, MAX_DOWNLOAD + 1, MAX_DOWNLOAD)
    except FileError:
        raise
    if len(data) > MAX_DOWNLOAD:
        raise FileError(413, "文件超过 5 MB，请使用 Web 终端查看")
    return posixpath.basename(p) or "download.bin", data
