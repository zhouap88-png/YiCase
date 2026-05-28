"""应用配置。所有运行时参数从环境变量读取(支持 .env)。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # 数据库
    database_url: str = "postgresql+psycopg2://testflow:changeme@postgres:5432/testflow"

    # Redis
    redis_url: str = "redis://redis:6379/0"

    # JWT
    secret_key: str = "changeme"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 天

    # 文件上传
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 50

    # LLM
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: str | None = None
    anthropic_base_url: str = "https://api.anthropic.com"
    default_model: str = "gpt-4-turbo"


settings = Settings()
