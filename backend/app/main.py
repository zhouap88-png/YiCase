"""TestFlow 后端入口。

Week 1 阶段:启动时直接 SQLModel.metadata.create_all 建表,简化开发。
后续 schema 演化稳定后接入 alembic 做正经迁移。
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import SQLModel

from app.api import api_router
from app.database import engine
import app.models  # noqa: F401 - 触发所有 table 类注册到 SQLModel.metadata


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """启动时建表。"""
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(
    title="TestFlow API",
    version="2.0.0-rebuild",
    description="AI 驱动的测试用例生成与管理平台。",
    lifespan=lifespan,
)

app.include_router(api_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": app.version}


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "TestFlow API · rebuild in progress"}
