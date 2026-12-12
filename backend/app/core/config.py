from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "SignalCare Backend"
    environment: str = "development"
    mongodb_uri: str = ""
    mongodb_database: str = "signalcare"
    jwt_secret_key: str = ""
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"
    gnani_api_key: str = ""
    gnani_base_url: str = ""
    featherless_api_key: str = ""
    featherless_base_url: str = "https://api.featherless.ai/v1"
    featherless_model: str = ""
    adaption_api_key: str = ""
    adaption_base_url: str = ""
    provider_timeout_seconds: float = 15.0
    provider_retry_limit: int = 2

    @property
    def cors_origins(self) -> list[str]:
        if self.allowed_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
