"""把一份 JSON 种子里的凭据（加密）导入 OpsHub 的凭据库。

用法（在 backend 目录、带 OPSHUB_DATA 环境变量）：
    python vault_import.py /path/to/seed.json

种子格式：[{category, title, username, password, url, note, sort}, ...]
按 (category, title) 幂等：已存在则更新，不存在则新增。
"""
from __future__ import annotations

import json
import sys

import db
import vault


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: vault_import.py <seed.json>")
        return 2
    db.init_db()
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        items = json.load(f)
    if not isinstance(items, list):
        print("seed json must be a list")
        return 2
    ok = 0
    for it in items:
        vault.upsert(it)
        ok += 1
    print(f"imported {ok} items; total in vault: {len(vault.list_items())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())