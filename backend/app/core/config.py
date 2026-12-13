from functools import lru_cache
from pathlib import Path
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "SignalCare Backend"
    environment: str = "development"
    mongodb_uri: str = ""
    mongodb_database: str = Field(
        default="signalcare",
        validation_alias=AliasChoices("DATABASE_NAME", "MONGODB_DATABASE"),
    )
    jwt_secret_key: str = ""
    jwt_access_token_minutes: int = Field(default=480, ge=1, le=1440)
    enable_development_token: bool = False
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    gnani_api_key: str = ""
    gnani_base_url: str = "https://api.vachana.ai"
    gnani_ws_url: str = "wss://api.vachana.ai/stt/v3/stream"
    gnani_model: str = "prisma-v3.0"
    gnani_language_code: str = "en-IN"
    gnani_sample_rate: int = 16000

    featherless_api_key: str = ""
    featherless_base_url: str = "https://api.featherless.ai/v1"
    featherless_model: str = ""

    adaption_api_key: str = ""
    adaption_base_url: str = "https://api.prod.adaptionlabs.ai"

    provider_timeout_seconds: float = 15.0
    provider_retry_limit: int = 2
    rate_limit_per_minute: int = 120

    @property
    def database_name(self) -> str:
        return self.mongodb_database

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def cors_origins(self) -> list[str]:
        if self.allowed_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
