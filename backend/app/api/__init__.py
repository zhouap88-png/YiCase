"""API router 集中导出,挂载到 /api 前缀。"""
from fastapi import APIRouter

from app.api import auth

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
