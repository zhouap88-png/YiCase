"""数据库连接与 session 工厂。

每个 HTTP 请求一个 session,请求结束自动关闭。
后台异步任务请使用单独的 session(后续 Week 2 接入)。
"""
from collections.abc import Generator

from sqlmodel import Session, create_engine

from app.config import settings

engine = create_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
)


def get_session() -> Generator[Session, None, None]:
    """FastAPI 依赖:每个请求一个 session。"""
    with Session(engine) as session:
        yield session
