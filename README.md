# 图书借阅管理系统（Flask + openGauss + Docker）

数据库课程实验「基于 Web 的应用开发」的小组项目：
一个三层架构的图书借阅管理系统，后端访问**国产数据库 openGauss**，整套服务用 Docker 封装，一条命令起环境。

## 功能

| 模块 | 说明 |
|---|---|
| 图书列表 | 按书名/作者模糊搜索、按分类过滤、显示馆藏与可借数量 |
| 借书 | 选择读者借阅；扣库存与写借阅记录在**同一事务**内，`SELECT ... FOR UPDATE` 防超借 |
| 借阅记录 | 按状态过滤，可归还；归还时把库存加回（同一事务） |
| 逾期清单 | 数据直接来自数据库视图 `v_overdue`，应用端不做过滤 |
| 健康检查 | `/health` 返回应用与数据库连通状态，供 docker healthcheck 使用 |

## 技术栈

- Web：Python 3.12 + Flask 3 + Gunicorn
- 数据库：openGauss 5.0（Docker 镜像 `enmotech/opengauss:5.0.0`）
- 驱动：psycopg2（openGauss 与 PostgreSQL 共享前后端协议）
- 部署：Docker + docker compose（应用镜像 + 数据库 + 数据卷）

## 三层结构

```
web-app/
├─ app.py           路由层（controller）：接参数、调服务、渲染页面
├─ service.py       业务层：借书 / 还书，事务边界在这一层
├─ dao.py           数据访问层：纯 SQL，全部参数化
├─ db.py            连接池（带启动重试，等数据库 ready）
├─ bootstrap.py     首次启动自动建表灌数据
├─ sql/
│  ├─ 01-schema.sql 建表 + 索引 + 视图
│  └─ 02-seed.sql   初始数据
├─ templates/       Jinja2 页面
├─ static/style.css
├─ Dockerfile
└─ docker-compose.yml
```

## 快速开始

```bash
# 1. 启动（首次会拉镜像 + 自动建表，约 2~3 分钟）
docker compose up -d --build

# 2. 打开浏览器
#    http://localhost:8000

# 3. 看日志 / 停止
docker compose logs -f app
docker compose down          # 停服务，数据保留
docker compose down -v       # 连数据卷一起删（重置数据库）
```

数据库端口映射在 `5432`，需要直连时：

```bash
docker exec -it lib-db gsql -U gaussdb -d postgres -c "select * from v_overdue;"
```

## 本地开发（不用 Docker）

```bash
pip install -r requirements.txt
# 先把 config.py 或环境变量里的 DB_HOST 指向一个可用的 openGauss / PostgreSQL
python app.py        # http://127.0.0.1:5000
```

## 数据库设计要点

- **表**：`category` / `book` / `reader` / `borrow`，主外键完整，`available <= total` 有 CHECK 约束。
- **索引**：按真实查询建——`book(title)`、`book(category_id)`、`borrow(reader_id, status)`、`borrow(book_id, status)`、`borrow(due_date)`，不是每列都建。
- **视图**：`v_overdue` 把三表连接与逾期判断封装在库里，应用只做展示。
- **事务**：借书 = 扣库存 + 插借阅记录，还书 = 改状态 + 加库存，都必须原子完成。
- **行锁**：借书前 `SELECT ... FOR UPDATE`，避免两个请求同时借走最后一本。

## 已知限制

- 没有登录与权限体系（演示项目，接口开放）；
- 分页与并发压测未做；
- openGauss 若使用 sha256 口令认证，标准 libpq 可能握手失败，见下方“常见问题”。

## 常见问题

**1. 应用起不来，日志报 `none of the server's SASL authentication mechanisms are supported`**
openGauss 默认用 sha256 口令认证，标准 libpq 不支持。两种解法：
- 把数据库认证改成 md5（容器内执行）：
  ```bash
  docker exec -it lib-db bash -c "gs_guc set -N all -I all -c 'password_encryption_type=0'"
  docker restart lib-db
  ```
  然后重新建用户口令（或直接 `down -v` 重来）。
- 或把 `requirements.txt` 里的 `psycopg2-binary` 换成 openGauss 官方驱动 `gaussdb`，
  `db.py` 会自动优先使用它。

**2. 数据库健康检查一直不通过**
openGauss 首次初始化要 1~2 分钟，`start_period: 60s` + 30 次重试一般够；机器慢就调大。

## 组员分工

| 成员 | 负责内容 |
|---|---|
| 组员甲 | 数据库设计、DAO 层 SQL、借还书事务、Docker 编排 |
| 组员乙 | 页面与交互、借阅流程测试、部署验证 |

> 课程要求：报告第 4 节（详细设计）与第 5 节（项目实现）组内每人写自己负责的部分，不能相同。
