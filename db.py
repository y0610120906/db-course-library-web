"""数据库连接层：连接池 + 统一的 cursor 上下文。

openGauss 与 PostgreSQL 共享前后端协议，所以驱动用 psycopg2 即可；
但如果数据库端开了 sha256 认证，标准 libpq 会握手失败，
这时改用 openGauss 官方驱动 gaussdb（API 与 psycopg2 兼容）。
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from queue import Empty, Queue

try:                                    # 优先用 openGauss 官方驱动
    import gaussdb as _driver
except ImportError:                      # 回落到标准 psycopg2
    import psycopg2 as _driver

import config

_pool: "Queue" = Queue()
_initialized = False


def _dsn() -> dict:
    return dict(
        host=os.environ.get("DB_HOST", config.DB_HOST),
        port=int(os.environ.get("DB_PORT", config.DB_PORT)),
        dbname=os.environ.get("DB_NAME", config.DB_NAME),
        user=os.environ.get("DB_USER", config.DB_USER),
        password=os.environ.get("DB_PASSWORD", config.DB_PASSWORD),
        connect_timeout=5,
    )


def init_pool(size: int = config.POOL_SIZE, retry: int = 30, interval: float = 2.0) -> None:
    """建立连接池。

    容器启动时数据库可能还没 ready，所以这里带重试，
    避免应用比数据库先起来就崩掉。
    """
    global _initialized
    if _initialized:
        return
    import time

    last_err = None
    for attempt in range(1, retry + 1):
        try:
            conns = [_driver.connect(**_dsn()) for _ in range(size)]
            for c in conns:
                _pool.put(c)
            _initialized = True
            print(f"[db] 连接池就绪，{size} 条连接", flush=True)
            return
        except Exception as e:            # noqa: BLE001 - 启动期要把错误都吃掉
            last_err = e
            print(f"[db] 第 {attempt} 次连接失败：{e}", flush=True)
            time.sleep(interval)
    raise RuntimeError(f"数据库连接失败：{last_err}")


def get_conn():
    if not _initialized:
        init_pool()
    try:
        return _pool.get_nowait()
    except Empty:
        return _driver.connect(**_dsn())


def put_conn(conn) -> None:
    try:
        if not conn.closed:
            _pool.put_nowait(conn)
            return
    except Exception:                     # noqa: BLE001
        pass
    try:
        conn.close()
    except Exception:                     # noqa: BLE001
        pass


@contextmanager
def cursor(commit: bool = False):
    """取连接、拿游标、用完归还；commit=True 时提交事务。"""
    conn = get_conn()
    try:
        cur = conn.cursor()
        yield cur
        if commit:
            conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:                 # noqa: BLE001
            pass
        raise
    finally:
        try:
            cur.close()
        except Exception:                 # noqa: BLE001
            pass
        put_conn(conn)
