# 数据库引擎 / 会话工厂 / 依赖注入
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

# SQLite 默认禁止多线程共用连接,Web 服务器是多线程的,所以关掉这个检查;
# MySQL/PostgreSQL 不需要,走空参数
_connect_args = {"check_same_thread": False} if settings.DB_URL.startswith("sqlite") else {}

# 引擎:全局唯一的数据库连接通道
engine = create_engine(settings.DB_URL, connect_args=_connect_args)

# 会话工厂:bind=engine 表示会话都走上面这个引擎
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""
    pass


def get_db():
    """接口依赖:每个请求开一个 Session,用完自动关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
