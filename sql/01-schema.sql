-- =============================================================
-- 图书借阅管理系统 · 建库脚本（openGauss）
-- 说明：openGauss 与 PostgreSQL 高度兼容，本脚本两边都能跑
-- =============================================================

DROP VIEW  IF EXISTS v_overdue;
DROP TABLE IF EXISTS borrow;
DROP TABLE IF EXISTS book;
DROP TABLE IF EXISTS reader;
DROP TABLE IF EXISTS category;

-- ------------------------------------------------------------
-- 分类
-- ------------------------------------------------------------
CREATE TABLE category (
    category_id  SERIAL PRIMARY KEY,
    name         VARCHAR(32) NOT NULL UNIQUE
);

-- ------------------------------------------------------------
-- 图书：total 为馆藏总数，available 为可借数量
-- ------------------------------------------------------------
CREATE TABLE book (
    book_id      SERIAL PRIMARY KEY,
    isbn         VARCHAR(20)  NOT NULL UNIQUE,
    title        VARCHAR(128) NOT NULL,
    author       VARCHAR(64)  NOT NULL,
    category_id  INT          REFERENCES category(category_id),
    total        INT          NOT NULL DEFAULT 1,
    available    INT          NOT NULL DEFAULT 1,
    created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_book_stock CHECK (available >= 0 AND available <= total)
);

-- ------------------------------------------------------------
-- 读者
-- ------------------------------------------------------------
CREATE TABLE reader (
    reader_id    SERIAL PRIMARY KEY,
    name         VARCHAR(32) NOT NULL,
    reader_type  VARCHAR(16) NOT NULL DEFAULT 'STUDENT',   -- STUDENT / TEACHER
    phone        VARCHAR(20),
    created_at   TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------
-- 借阅记录
-- ------------------------------------------------------------
CREATE TABLE borrow (
    borrow_id    SERIAL PRIMARY KEY,
    reader_id    INT  NOT NULL REFERENCES reader(reader_id),
    book_id      INT  NOT NULL REFERENCES book(book_id),
    borrow_date  DATE NOT NULL,
    due_date     DATE NOT NULL,
    return_date  DATE,
    status       VARCHAR(16) NOT NULL DEFAULT 'BORROWED',  -- BORROWED / RETURNED
    CONSTRAINT ck_borrow_status CHECK (status IN ('BORROWED', 'RETURNED')),
    CONSTRAINT ck_borrow_date   CHECK (due_date >= borrow_date)
);

-- ============================================================
-- 索引：按查询场景建，而不是给每列都建
-- ============================================================
-- 首页按书名 / 作者搜索（LIKE 前缀匹配用不上，这里给精确列排序用）
CREATE INDEX idx_book_title    ON book (title);
CREATE INDEX idx_book_category ON book (category_id);
-- 查询某读者的在借记录（借书页、还书页都要用）
CREATE INDEX idx_borrow_reader ON borrow (reader_id, status);
-- 按书查借阅历史、还书时反查
CREATE INDEX idx_borrow_book   ON borrow (book_id, status);
-- 逾期清单按到期日过滤
CREATE INDEX idx_borrow_due    ON borrow (due_date);

-- ============================================================
-- 视图：逾期未还清单，把三表连接封装起来
-- ============================================================
CREATE VIEW v_overdue AS
SELECT br.borrow_id,
       r.reader_id,
       r.name  AS reader_name,
       b.book_id,
       b.title,
       br.borrow_date,
       br.due_date,
       (CURRENT_DATE - br.due_date) AS overdue_days
  FROM borrow br
  JOIN reader r ON br.reader_id = r.reader_id
  JOIN book   b ON br.book_id   = b.book_id
 WHERE br.status = 'BORROWED'
   AND br.due_date < CURRENT_DATE;
