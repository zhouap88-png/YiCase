"""认证 API:注册、登录、当前用户。"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import select

from app.core.dependencies import CurrentUser, SessionDep
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserPublic

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    summary="注册新用户",
)
def register(payload: UserCreate, session: SessionDep) -> User:
    if session.exec(select(User).where(User.username == payload.username)).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Username already exists")
    if payload.email and session.exec(
        select(User).where(User.email == payload.email)
    ).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already exists")

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post("/login", response_model=Token, summary="用户名密码登录,返回 JWT")
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
) -> Token:
    user = session.exec(select(User).where(User.username == form_data.username)).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User inactive")

    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserPublic, summary="获取当前登录用户")
def me(current_user: CurrentUser) -> User:
    return current_user


@router.post("/demo-login", response_model=Token, summary="演示模式自动登录(alice)")
def demo_login(session: SessionDep) -> Token:
    """一键体验:自动以 alice 身份登录。仅当 alice 用户存在时可用。"""
    user = session.exec(select(User).where(User.username == "alice")).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo user not found. Seed data first.")
    return Token(access_token=create_access_token(user.id))
