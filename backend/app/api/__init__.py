"""API router 集中导出,挂载到 /api 前缀。"""
from fastapi import APIRouter

from app.api import auth, executions, files, generation, projects, test_cases
from app.api import ai_config, jobs, interface_automation

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(test_cases.router)
api_router.include_router(executions.router)
api_router.include_router(files.router)
api_router.include_router(generation.router)
api_router.include_router(ai_config.router)
api_router.include_router(jobs.router)
api_router.include_router(interface_automation.router)
