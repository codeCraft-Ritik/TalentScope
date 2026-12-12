"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for the Talent Market Scout backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM settings
    llm_provider: Literal["gemini", "openai", "anthropic", "ollama"] = "gemini"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_fallback_provider: str = ""
    llm_fallback_model: str = ""
    llm_temperature: float = 0.1
    llm_timeout_seconds: float = 25.0

    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # Jobs API provider selection (auto picks serpapi if SERPAPI_API_KEY is set, else adzuna)
    jobs_provider: Literal["auto", "serpapi", "adzuna", "remotive"] = "auto"

    # SerpApi Google Jobs settings (https://serpapi.com/google-jobs-api)
    serpapi_api_key: str = ""
    serpapi_base_url: str = "https://serpapi.com/search.json"
    serpapi_timeout_seconds: float = 20.0

    # Adzuna Jobs API settings
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_base_url: str = "https://api.adzuna.com/v1/api/jobs"
    adzuna_default_country: str = "us"
    adzuna_timeout_seconds: float = 15.0
    enable_public_fallback_api: bool = True

    # Graph & analysis thresholds
    min_postings_threshold: int = Field(default=10, ge=1)
    max_search_retries: int = Field(default=2, ge=0, le=2)
    batch_size: int = Field(default=12, ge=5, le=200)
    default_target_postings: int = Field(default=100, ge=10, le=500)
    default_date_range_days: int = Field(default=30, ge=1, le=90)
    default_currency: str = "USD"

    # Deterministic confidence scoring thresholds
    confidence_high_min_postings: int = 25
    confidence_medium_min_postings: int = 8

    # Server & CORS
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_serpapi_credentials(self) -> bool:
        return bool(self.serpapi_api_key.strip())

    @property
    def has_adzuna_credentials(self) -> bool:
        return bool(self.adzuna_app_id.strip() and self.adzuna_app_key.strip())

    @property
    def active_jobs_provider(self) -> str:
        mode = self.jobs_provider.lower()
        if mode == "serpapi":
            return "serpapi" if self.has_serpapi_credentials else "remotive"
        if mode == "adzuna":
            return "adzuna" if self.has_adzuna_credentials else "remotive"
        if mode == "remotive":
            return "remotive"
        # auto
        if self.has_serpapi_credentials:
            return "serpapi"
        if self.has_adzuna_credentials:
            return "adzuna"
        return "remotive"

    def has_llm_credentials(self, provider: str | None = None) -> bool:
        target = (provider or self.llm_provider).lower()
        if target == "gemini":
            return bool(self.gemini_api_key.strip())
        if target == "openai":
            return bool(self.openai_api_key.strip())
        if target == "anthropic":
            return bool(self.anthropic_api_key.strip())
        if target == "ollama":
            return True
        return False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
