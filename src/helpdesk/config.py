from functools import lru_cache
from typing import Literal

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
    auto_send: bool = False  # True lets safe questions go out without a person
    # inline: the request waits for the AI. worker: helpdesk.worker does it later
    processing: Literal["inline", "worker"] = "inline"
    triage_examples: bool = False  # measured: no gain on 20 test tickets
    # the customer screen is switched off until this is set (12+ characters)
    demo_code: SecretStr | None = None
    daily_message_limit: int = 50  # all customers together: caps model use
    api_docs: bool = False  # True shows /docs; keep it off on a public server
    review_api_key: SecretStr | None = None  # without it the API stays closed
    database_url: SecretStr = SecretStr(
        "postgresql://helpdesk:local-only@127.0.0.1:5433/helpdesk"
    )

    # monitoring: see each ticket's steps, time and tokens in LangSmith
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_endpoint: str = "https://api.smith.langchain.com"  # your region's
    langsmith_project: str = "ai-helpdesk"

    triage_model: str = "gemini-3.1-flash-lite"
    judge_model: str = "openai/gpt-oss-120b"
    fallback_model: str = "openai/gpt-oss-20b"  # backup writer
    judge_fallback_model: str = "gemini-3.8-flash"  # backup judge


@lru_cache
def get_settings() -> Settings:
    return Settings()
