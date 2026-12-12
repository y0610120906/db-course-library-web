"""路由层：只做"收参数 → 调 service/dao → 渲染页面"。

三层结构：
    app.py     路由（controller）
    service.py 业务 + 事务边界
    dao.py     SQL
"""

from __future__ import annotations

import os

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for

import dao
import service
from bootstrap import ensure_schema
from db import cursor, init_pool
from service import ServiceError

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "db-course-demo-secret")


# ---------------------------------------------------------------- 生命周期

@app.before_request
def _ensure_pool() -> None:
    """第一个请求到来前把连接池建好（带重试，等数据库 ready），并保证表已存在。"""
    init_pool()
    ensure_schema()


# ---------------------------------------------------------------- 页面

@app.get("/")
def index():
    return redirect(url_for("books"))


@app.get("/books")
def books():
    keyword = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", type=int)
    return render_template(
        "books.html",
        books=dao.list_books(keyword, category_id),
        categories=dao.list_categories(),
        readers=dao.list_readers(),
        stats=dao.stats(),
        keyword=keyword,
        category_id=category_id,
    )


@app.post("/books/<int:book_id>/borrow")
def borrow(book_id: int):
    reader_id = request.form.get("reader_id", type=int)
    if not reader_id:
        flash("请选择借阅人", "error")
        return redirect(url_for("books"))
    try:
        borrow_id = service.borrow_book(reader_id, book_id)
        flash(f"借阅成功，借阅号 {borrow_id}", "ok")
    except ServiceError as e:
        flash(str(e), "error")
    except Exception as e:                       # noqa: BLE001 - 演示项目，兜底成提示
        flash(f"借阅失败：{e}", "error")
    return redirect(url_for("books"))


@app.get("/borrows")
def borrows():
    status = request.args.get("status", "").strip().upper()
    return render_template("borrows.html", borrows=dao.list_borrows(status), status=status)


@app.post("/borrows/<int:borrow_id>/return")
def do_return(borrow_id: int):
    try:
        service.return_book(borrow_id)
        flash("归还成功，库存已加回", "ok")
    except ServiceError as e:
        flash(str(e), "error")
    except Exception as e:                       # noqa: BLE001
        flash(f"归还失败：{e}", "error")
    return redirect(url_for("borrows"))


@app.get("/overdue")
def overdue():
    return render_template("overdue.html", rows=dao.list_overdue())


# ---------------------------------------------------------------- 运维接口

@app.get("/health")
def health():
    """给 docker healthcheck / 演示用。"""
    try:
        with cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return jsonify(status="ok", db="ok")
    except Exception as e:                       # noqa: BLE001
        return jsonify(status="error", db=str(e)), 500


if __name__ == "__main__":
    init_pool()
    app.run(host="0.0.0.0", port=5000, debug=False)
