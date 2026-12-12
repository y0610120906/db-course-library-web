"""数据访问层（DAO）：只写 SQL，不掺业务判断。

所有语句一律参数化（%s 占位），杜绝 SQL 注入；
需要事务的地方由 service 层用 cursor(commit=True) 包起来。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from db import cursor

# ---------------------------------------------------------------- 图书

BOOK_COLUMNS = "b.book_id, b.isbn, b.title, b.author, b.category_id, c.name AS category, b.total, b.available"


def list_books(keyword: str = "", category_id: Optional[int] = None) -> List[Tuple]:
    """图书列表，支持按书名/作者模糊搜索、按分类过滤。"""
    sql = f"""
        SELECT {BOOK_COLUMNS}
        FROM book b LEFT JOIN category c ON b.category_id = c.category_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if keyword:
        sql += " AND (b.title ILIKE %s OR b.author ILIKE %s)"
        params += [f"%{keyword}%", f"%{keyword}%"]
    if category_id:
        sql += " AND b.category_id = %s"
        params.append(category_id)
    sql += " ORDER BY b.book_id"
    with cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def get_book(book_id: int) -> Optional[Tuple]:
    with cursor() as cur:
        cur.execute("SELECT book_id, title, total, available FROM book WHERE book_id = %s", (book_id,))
        return cur.fetchone()


def lock_book(book_id: int) -> Optional[Tuple]:
    """借书前锁住这一行，避免并发下超借（行级锁 FOR UPDATE）。"""
    with cursor() as cur:
        cur.execute("SELECT available FROM book WHERE book_id = %s FOR UPDATE", (book_id,))
        return cur.fetchone()


def decrease_available(book_id: int) -> int:
    with cursor() as cur:
        cur.execute("UPDATE book SET available = available - 1 WHERE book_id = %s AND available > 0", (book_id,))
        return cur.rowcount


def increase_available(book_id: int) -> int:
    with cursor() as cur:
        cur.execute("UPDATE book SET available = available + 1 WHERE book_id = %s", (book_id,))
        return cur.rowcount


# ---------------------------------------------------------------- 分类 / 读者

def list_categories() -> List[Tuple]:
    with cursor() as cur:
        cur.execute("SELECT category_id, name FROM category ORDER BY category_id")
        return cur.fetchall()


def list_readers() -> List[Tuple]:
    with cursor() as cur:
        cur.execute("SELECT reader_id, name, reader_type, phone FROM reader ORDER BY reader_id")
        return cur.fetchall()


def get_reader(reader_id: int) -> Optional[Tuple]:
    with cursor() as cur:
        cur.execute("SELECT reader_id, name, reader_type FROM reader WHERE reader_id = %s", (reader_id,))
        return cur.fetchone()


# ---------------------------------------------------------------- 借阅

def insert_borrow(reader_id: int, book_id: int, days: int = 30) -> int:
    """插入一条借阅记录，返回借阅号。"""
    with cursor() as cur:
        cur.execute(
            """
            INSERT INTO borrow (reader_id, book_id, borrow_date, due_date, status)
            VALUES (%s, %s, CURRENT_DATE, CURRENT_DATE + %s, 'BORROWED')
            RETURNING borrow_id
            """,
            (reader_id, book_id, days),
        )
        return cur.fetchone()[0]


def get_active_borrow(borrow_id: int) -> Optional[Tuple]:
    with cursor() as cur:
        cur.execute(
            "SELECT borrow_id, book_id, status, due_date FROM borrow WHERE borrow_id = %s",
            (borrow_id,),
        )
        return cur.fetchone()


def return_borrow(borrow_id: int) -> int:
    with cursor() as cur:
        cur.execute(
            """
            UPDATE borrow
               SET return_date = CURRENT_DATE, status = 'RETURNED'
             WHERE borrow_id = %s AND status = 'BORROWED'
            """,
            (borrow_id,),
        )
        return cur.rowcount


def list_borrows(status: str = "") -> List[Tuple]:
    sql = """
        SELECT br.borrow_id, r.name AS reader, b.title, br.borrow_date, br.due_date,
               br.return_date, br.status,
               CASE WHEN br.status = 'BORROWED' AND br.due_date < CURRENT_DATE THEN '已逾期' ELSE '' END AS overdue
          FROM borrow br
          JOIN reader r ON br.reader_id = r.reader_id
          JOIN book   b ON br.book_id   = b.book_id
    """
    params: List[Any] = []
    if status:
        sql += " WHERE br.status = %s"
        params.append(status)
    sql += " ORDER BY br.borrow_id DESC"
    with cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def list_overdue() -> List[Tuple]:
    """直接读视图 v_overdue，演示"视图"这一层封装。"""
    with cursor() as cur:
        cur.execute("SELECT * FROM v_overdue ORDER BY overdue_days DESC")
        return cur.fetchall()


# ---------------------------------------------------------------- 统计

def stats() -> Dict[str, Any]:
    with cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM book")
        books = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM reader")
        readers = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM borrow WHERE status = 'BORROWED'")
        borrowing = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(SUM(total - available), 0) FROM book")
        out = cur.fetchone()[0]
    return {"books": books, "readers": readers, "borrowing": borrowing, "out": out}
