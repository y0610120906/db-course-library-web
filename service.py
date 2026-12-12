"""业务层：借书、还书这类"要么全成、要么全不成"的操作放在这里。

这里体现了两个数据库知识点：
1. 事务：扣库存 + 写借阅记录必须同一事务，否则会出现"书扣了但没记录"；
2. 行级锁：先 SELECT ... FOR UPDATE 锁住图书行，防止两个请求同时借走最后一本。
"""

from __future__ import annotations

from typing import Tuple

import dao


class ServiceError(Exception):
    """业务规则不满足时抛出，由路由层转成提示信息。"""


def borrow_book(reader_id: int, book_id: int, days: int = 30) -> int:
    """借书：校验读者 → 锁行检查库存 → 扣库存 → 写借阅记录（同一事务）。"""
    if dao.get_reader(reader_id) is None:
        raise ServiceError(f"读者 {reader_id} 不存在")

    from db import cursor

    # 同一个连接、同一个事务里完成三件事
    with cursor(commit=True) as cur:
        cur.execute("SELECT available, title FROM book WHERE book_id = %s FOR UPDATE", (book_id,))
        row = cur.fetchone()
        if row is None:
            raise ServiceError(f"图书 {book_id} 不存在")
        available, title = row
        if available <= 0:
            raise ServiceError(f"《{title}》已全部借出")

        cur.execute("UPDATE book SET available = available - 1 WHERE book_id = %s", (book_id,))
        cur.execute(
            """
            INSERT INTO borrow (reader_id, book_id, borrow_date, due_date, status)
            VALUES (%s, %s, CURRENT_DATE, CURRENT_DATE + %s, 'BORROWED')
            RETURNING borrow_id
            """,
            (reader_id, book_id, days),
        )
        borrow_id = cur.fetchone()[0]
    return borrow_id


def return_book(borrow_id: int) -> Tuple[int, int]:
    """还书：把借阅记录置为已还，并把库存加回去（同一事务）。"""
    from db import cursor

    with cursor(commit=True) as cur:
        cur.execute(
            "SELECT book_id, status FROM borrow WHERE borrow_id = %s FOR UPDATE",
            (borrow_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise ServiceError(f"借阅记录 {borrow_id} 不存在")
        book_id, status = row
        if status != "BORROWED":
            raise ServiceError("该记录已经归还过了")

        cur.execute(
            "UPDATE borrow SET return_date = CURRENT_DATE, status = 'RETURNED' WHERE borrow_id = %s",
            (borrow_id,),
        )
        cur.execute("UPDATE book SET available = available + 1 WHERE book_id = %s", (book_id,))
    return borrow_id, book_id
