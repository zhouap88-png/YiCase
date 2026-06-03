"""TestFlow 后端入口。

启动时:1) alembic upgrade head  2) 若无用户则自动灌入演示数据。
Alembic 保证:新安装→建全部表;升级→只 ALTER 变化的列;重复执行→幂等。
"""
import subprocess
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import api_router


def _auto_seed():
    """首次启动时自动创建演示用户 + 项目 + 数据(幂等)。"""
    from sqlmodel import Session, select
    from app.database import engine
    from app.models.user import User
    from app.core.security import hash_password

    with Session(engine) as db:
        if db.exec(select(User)).first():
            return  # 已有用户,跳过
        user = User(
            username="alice",
            hashed_password=hash_password("alice123"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    # 灌演示数据(复用 seed_demo.py 的 main)
    subprocess.run(["python", "seed_demo.py"], check=False, capture_output=True)
    print("[auto-seed] 已创建演示用户 alice + 项目 + 测试数据", flush=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """启动时执行数据库迁移 + 自动种子。"""
    subprocess.run(
        ["python", "-m", "alembic", "upgrade", "head"],
        check=True,
        capture_output=True,
        text=True,
    )
    _auto_seed()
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
