"""TestFlow 后端入口。Week 1 阶段:仅提供健康检查,路由后续按业务补全。"""
from fastapi import FastAPI

app = FastAPI(
    title="TestFlow API",
    version="2.0.0-rebuild",
    description="AI 驱动的测试用例生成与管理平台。",
)


@app.get("/health")
def health() -> dict[str, str]:
    """容器健康检查端点。"""
    return {"status": "ok", "version": app.version}


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "TestFlow API · rebuild in progress"}
