"""用户相关 schema。"""
from sqlmodel import SQLModel


class UserCreate(SQLModel):
    username: str
    password: str
    email: str | None = None
    full_name: str | None = None


class UserPublic(SQLModel):
    id: int
    username: str
    email: str | None
    full_name: str | None
    is_active: bool


class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"
