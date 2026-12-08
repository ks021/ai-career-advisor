# 读取 schema.sql 执行建表
from pathlib import Path

from sqlalchemy import create_engine, text

from app.config import settings


def init_db():
    # 1. 根据配置里的连接串建引擎
    engine = create_engine(settings.DB_URL)

    # 2. 读取同目录下的 schema.sql
    raw = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

    # 3. 兜底:剥除 # 开头的整行注释(SQLite 只认 -- 注释,防止误粘 Markdown 标题)
    sql = "\n".join(
        line for line in raw.splitlines() if not line.lstrip().startswith("#")
    )

    # 4. 按分号切出每条语句,逐条执行;begin() 结束后自动提交事务
    with engine.begin() as conn:
        for stmt in sql.split(";"):
            if stmt.strip():
                conn.execute(text(stmt))

    print("数据库表初始化完成:", settings.DB_URL)
if __name__ == "__main__":
    init_db()
