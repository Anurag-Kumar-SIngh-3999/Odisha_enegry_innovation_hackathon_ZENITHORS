from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GRIDWISE"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://gridwise:gridwise@localhost:5432/gridwise"
    frontend_origins: str = "http://localhost:3000"
    upload_dir: str = "./data/uploads"
    max_upload_size_mb: int = 10
    site_timezone: str = "Asia/Kolkata"
    auth_secret_key: SecretStr
    auth_access_token_minutes: int = 15
    auth_cookie_name: str = "gridwise_access"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("auth_secret_key")
    @classmethod
    def validate_auth_secret_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("AUTH_SECRET_KEY must contain at least 32 characters")
        return value

    @field_validator("site_timezone")
    @classmethod
    def validate_site_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"SITE_TIMEZONE is not a known time zone: {value}") from error
        return value

    @field_validator("auth_access_token_minutes")
    @classmethod
    def validate_token_lifetime(cls, value: int) -> int:
        if not 1 <= value <= 60:
            raise ValueError("AUTH_ACCESS_TOKEN_MINUTES must be between 1 and 60")
        return value

    @model_validator(mode="after")
    def validate_cookie_configuration(self) -> "Settings":
        if self.auth_cookie_samesite == "none" and not self.secure_auth_cookie:
            raise ValueError("SameSite=None requires Secure authentication cookies")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    @property
    def secure_auth_cookie(self) -> bool:
        return self.auth_cookie_secure or self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
