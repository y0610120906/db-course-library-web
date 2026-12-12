"""首次启动时自动建表：让" docker compose up "真正做到一键可用。

逻辑很简单：连接上之后看 book 表在不在，不在就把 sql/ 下的两个脚本跑一遍。
生产环境不会这么干（应该用迁移工具），但作为课程演示项目，
它能让老师拉下来一条命令就跑起来。
"""

from __future__ import annotations

import os

from db import cursor

SQL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sql")


def _split(sql: str):
    """按分号切语句，跳过字符串里的分号，并剔除只有注释的段落。"""
    buf, in_str = [], False

    def emit(text: str):
        # 去掉整行注释后再判断，避免把 "-- 说明" 这种片段当 SQL 发出去
        body = "\n".join(
            line for line in text.splitlines() if not line.strip().startswith("--")
        ).strip()
        return body or None

    for ch in sql:
        if ch == "'":
            in_str = not in_str
        if ch == ";" and not in_str:
            stmt = emit("".join(buf))
            if stmt:
                yield stmt
            buf = []
            continue
        buf.append(ch)
    tail = emit("".join(buf))
    if tail:
        yield tail


def _table_exists() -> bool:
    with cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'book'"
        )
        return cur.fetchone()[0] > 0


def ensure_schema() -> None:
    if _table_exists():
        return
    print("[bootstrap] 检测到空库，开始初始化表结构 ...", flush=True)
    for name in ("01-schema.sql", "02-seed.sql"):
        path = os.path.join(SQL_DIR, name)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        with cursor(commit=True) as cur:
            for stmt in _split(content):
                cur.execute(stmt)
        print(f"[bootstrap] 已执行 {name}", flush=True)
