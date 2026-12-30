"""定时巡检 / 备份 / 刷新 / 快捷命令任务中心：执行逻辑与历史记录。"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import db
import diag
import sshutil


def _targets(inv, server_id: str) -> list[dict]:
    if server_id == "*":
        return inv.servers()
    s = inv.server(server_id)
    return [s] if s and s.get("enabled", True) else []


async def execute_task(coll, task: dict, manual: bool = False, username: str = "", ip: str = "") -> dict:
    """执行单个任务并写入 task_runs / task_state；异常转换为失败结果，不向上抛出。"""
    t0 = time.monotonic()
    ts = int(time.time())
    tid = task["id"]
    name = task.get("name") or tid
    typ = task.get("type") or "backup"
    sid = task.get("server_id") or "*"
    inv = coll.inv
    ok, summary, detail = True, "", ""
    try:
        if typ == "backup":
            path = db.backup_db(force=manual)
            if path:
                summary = f"已生成备份 {Path(path).name}"
                detail = path
            else:
                summary = "今日备份已存在（未重复创建）"
        elif typ == "refresh":
            targets = _targets(inv, sid)
            results = await asyncio.gather(*(coll.refresh_server(s["id"]) for s in targets), return_exceptions=True)
            errs = [f"{s['name']}: {type(r).__name__}" for s, r in zip(targets, results) if isinstance(r, Exception)]
            online = sum(1 for s in targets if coll.online.get(s["id"]))
            summary = f"已刷新 {len(targets)} 台服务器（在线 {online} 台）"
            detail = "\n".join(errs) if errs else "采集与服务检查已完成"
            if errs:
                ok = False
        elif typ == "diagnose":
            targets = _targets(inv, sid)
            lines, failed = [], 0
            for s in targets:
                try:
                    res = await diag.inspect(s)
                    lines.append(f"{s['name']}: 端口 {len(res.get('ports') or [])} · 进程 {len(res.get('processes') or [])} · 磁盘 {len(res.get('disks') or [])}")
                except Exception as e:
                    failed += 1
                    lines.append(f"{s['name']}: 巡检失败（{type(e).__name__}: {str(e)[:100]}）")
            ok = failed == 0
            summary = f"巡检 {len(targets)} 台：成功 {len(targets) - failed}，失败 {failed}"
            detail = "\n".join(lines)
        elif typ == "quick":
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            quick = s.get("quick_commands") or []
            idx = int(task.get("index") if task.get("index") is not None else -1)
            if not (0 <= idx < len(quick)):
                raise ValueError("快捷命令下标超出范围")
            qc = quick[idx]
            res = await sshutil.run_script(s, qc["cmd"], timeout=30)
            output = (res.out + ("\n" + res.err if res.err.strip() else "")).strip()
            ok = res.rc == 0 and not res.timed_out
            summary = f"快捷命令「{qc.get('label', '快捷命令')}」{'执行成功' if ok else '执行失败'}"
            detail = output[:8000] or f"退出码 {res.rc}"
        elif typ == "db_backup":
            import panel
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            r = await panel.db_backup(s, task.get("kind") or "mysql", task.get("database") or "",
                                      task.get("container") or "", root=inv.backup_root())
            ok, summary, detail = True, f"数据库备份已生成：{r['name']}", r.get("file", "")
        elif typ == "file_backup":
            import panel
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            roots = inv.file_roots()
            r = await panel.snapshot_files(s, roots[0], roots)
            ok, summary, detail = True, f"文件快照已生成：{r['name']}", r.get("archive", "")
        elif typ == "remote_sync":
            import panel
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            fname = str(task.get("backup_file") or "").strip()
            if not fname:
                backups = (await panel.db_list(s, inv.backup_root())).get("backups") or []
                fname = backups[0]["name"] if backups else ""
            target = next((tg for tg in inv.backup_targets() if tg.get("id") == task.get("target_id")), None)
            if not target:
                raise ValueError("远程备份目标不存在")
            if not fname:
                raise ValueError("没有可上传的备份文件")
            r = await panel.remote_backup(s, target, fname, root=inv.backup_root())
            ok, summary, detail = True, f"已上传 {fname} 至 {r['dest']}", r.get("output", "")
        elif typ == "ssl_renew":
            import panel
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            r = await panel.ssl_issue(s, task.get("domain") or "", "", task.get("webroot") or "/var/www/certbot", dry_run=False)
            ok, summary, detail = True, f"证书申请完成：{r['domain']}", r.get("output", "") or r.get("command", "")
        elif typ == "docker_prune":
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            res = await sshutil.run_script(s, "docker system prune -f 2>&1 | tail -40", timeout=120)
            out = ((res.out or "") + ("\n" + res.err if (res.err or "").strip() else "")).strip()
            ok = res.rc == 0 and not res.timed_out
            summary, detail = ("Docker 清理完成" if ok else "Docker 清理失败"), out[:4000]
        elif typ == "website_check":
            import urllib.request
            s = inv.server(sid)
            if not s:
                raise ValueError("服务器不存在")
            url = str(task.get("domain") or "").strip()
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            try:
                with urllib.request.urlopen(url, timeout=10) as r:
                    code = r.status
                ok, summary, detail = 200 <= code < 400, f"站点可达（HTTP {code}）", url
            except Exception as e:
                ok, summary, detail = False, f"站点不可达：{type(e).__name__}", f"{url}: {str(e)[:200]}"
        elif typ == "procedure":
            import automation
            pid = int(task.get("procedure_id") or 0)
            proc = db.procedure_get(pid)
            if not proc:
                raise ValueError("Procedure 不存在")
            r = await automation.run_procedure(coll, proc, username or "system")
            ok, summary, detail = r["ok"], f"Procedure {proc.get('name')} {'成功' if r['ok'] else '失败'}", r["detail"][:8000]
        elif typ == "ddns_update":
            import automation
            import vault
            rec = db.ddns_get(int(task.get("ddns_id") or 0))
            if not rec:
                raise ValueError("DDNS 记录不存在")
            item = vault.reveal(int(rec["vault_id"])) if rec.get("vault_id") else None
            r = await automation.ddns_apply(rec, item)
            db.ddns_result(int(rec["id"]), r.get("ip", ""), bool(r.get("ok")), r.get("error") or r.get("detail") or "")
            ok, summary, detail = bool(r.get("ok")), f"DDNS {rec['record']} → {r.get('ip', '')}", r.get("error") or r.get("detail") or ""
        else:
            ok, summary, detail = False, f"不支持的任务类型：{typ}", ""
    except Exception as e:
        ok, summary, detail = False, f"执行异常：{type(e).__name__}: {str(e)[:180]}", ""
    duration_ms = int((time.monotonic() - t0) * 1000)
    db.task_run_add(tid, name, typ, ts, duration_ms, ok, summary, detail)
    db.task_state_set(tid, ts, ok, summary, duration_ms)
    if manual and username:
        db.add_audit(username, "运行定时任务", f"{name} / {tid}", summary[:300], ip)
    return {"ok": ok, "task_id": tid, "name": name, "type": typ, "ts": ts,
            "duration_ms": duration_ms, "summary": summary, "detail": detail[:8000]}
