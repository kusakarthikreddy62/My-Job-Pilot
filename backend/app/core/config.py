"""Centralised configuration. All secrets come from environment variables / .env, never from code."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.dburl import normalize_db_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    auth_mode: str = "dev"  # dev | firebase
    frontend_origins: str = "http://localhost:5173"
    database_url: str = "sqlite:///./jobpilot.db"
    firebase_credentials_file: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "in"
    max_resume_mb: int = Field(default=5, gt=0)
    ai_provider: str = "gemini"
    auto_create_tables: bool = True  # set false in production and run `alembic upgrade head`

    @property
    def db_url(self) -> str:
        return normalize_db_url(self.database_url)

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.auth_mode != "firebase":
        raise RuntimeError("AUTH_MODE must be 'firebase' when APP_ENV=production.")
    return s
