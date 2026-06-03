"""TestFlow 后端入口。

启动时运行 alembic upgrade head 做数据库迁移(替代旧的 create_all)。
Alembic 保证:新安装→建全部表;升级→只 ALTER 变化的列;重复执行→幂等。
"""
import subprocess
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import api_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """启动时执行数据库迁移。"""
    subprocess.run(
        ["python", "-m", "alembic", "upgrade", "head"],
        check=True,
        capture_output=True,
        text=True,
    )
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
