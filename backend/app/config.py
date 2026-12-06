from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Uygulama ayarları. Tüm değerler ortam değişkenleri ile ezilebilir."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Harita Pusulası API"
    app_version: str = "1.0.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://harita:harita@localhost:5432/harita"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_wait_attempts: int = 30
    db_wait_delay_seconds: float = 1.0
    seed_data: bool = True

    cors_origins: str = "http://localhost:5173,http://localhost:8080,http://127.0.0.1:8080"
    allowed_hosts: str = "*"

    # RAG / AI
    embedding_dim: int = 384
    rag_top_k: int = 5
    rag_candidate_limit: int = 60
    llm_enabled: bool = False
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str | None = None
    llm_auth_header: str = "Authorization"
    llm_auth_scheme: str = "Bearer"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 25.0
    llm_temperature: float = 0.25
    llm_max_tokens: int = 420
    ai_rate_limit_per_minute: int = Field(default=30, ge=1, le=300)

    # oyun levellari
    xp_per_correct_base: int = 10
    level_xp_step: int = 250
    default_knowledge_level: int = Field(default=1, ge=1, le=4)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_host_list(self) -> list[str]:
        hosts = [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]
        return hosts or ["*"]

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_enabled and self.llm_base_url and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
