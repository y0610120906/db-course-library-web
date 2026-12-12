-- 初始数据：3 个分类、8 本书、4 个读者、几条借阅记录（含 1 条逾期）

INSERT INTO category (name) VALUES
 ('计算机'), ('文学'), ('数学');

INSERT INTO book (isbn, title, author, category_id, total, available) VALUES
 ('9787111213826', '数据库系统概念', 'Silberschatz', 1, 3, 3),
 ('9787115546081', '数据库系统实现', 'Garcia-Molina', 1, 2, 2),
 ('9787111544937', '深入理解计算机系统', 'Bryant', 1, 2, 2),
 ('9787020002207', '红楼梦', '曹雪芹', 2, 4, 4),
 ('9787020008735', '围城', '钱钟书', 2, 2, 2),
 ('9787040396638', '高等数学（上册）', '同济大学', 3, 5, 5),
 ('9787040396621', '线性代数', '同济大学', 3, 3, 3),
 ('9787115428028', '算法导论', 'Cormen', 1, 2, 2);

INSERT INTO reader (name, reader_type, phone) VALUES
 ('张三', 'STUDENT', '13800000001'),
 ('李四', 'STUDENT', '13800000002'),
 ('王老师', 'TEACHER', '13800000003'),
 ('赵六', 'STUDENT', '13800000004');

-- 两条正常在借，一条已归还（逾期），一条 30 天后到期
INSERT INTO borrow (reader_id, book_id, borrow_date, due_date, return_date, status) VALUES
 (1, 1, CURRENT_DATE - 10, CURRENT_DATE + 20, NULL, 'BORROWED'),
 (2, 4, CURRENT_DATE - 45, CURRENT_DATE - 15, NULL, 'BORROWED'),
 (3, 6, CURRENT_DATE - 30, CURRENT_DATE - 5,  CURRENT_DATE - 3, 'RETURNED'),
 (4, 3, CURRENT_DATE - 3,  CURRENT_DATE + 27, NULL, 'BORROWED');

-- 让借出去的书的库存对得上
UPDATE book SET available = available - 1 WHERE book_id IN (1, 4, 3);
UPDATE book SET available = total WHERE book_id = 6;   -- 第 6 本已归还，库存回满
