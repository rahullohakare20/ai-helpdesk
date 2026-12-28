from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration in one place, read from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )

    environment: str = "local"
    gemini_api_key: SecretStr
    groq_api_key: SecretStr | None = None
    
    database_url: SecretStr = SecretStr(
        "postgresql://helpdesk:local-only@127.0.0.1:5433/helpdesk"
    )

    triage_model: str = "gemini-3.1-flash-lite"
    judge_model: str = "gemini-3.8-flash"
    fallback_model: str = "openai/gpt-oss-20b"


@lru_cache
def get_settings() -> Settings:
    return Settings()
