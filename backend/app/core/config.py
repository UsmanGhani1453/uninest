from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "UniNest API"
    ENVIRONMENT: str = "local"
    API_V1_PREFIX: str = "/api/v1"
    FRONTEND_ORIGINS: str = "http://localhost:5173"
    MONGODB_URL: str = "mongodb://localhost:27017/uninest?directConnection=true"
    DATABASE_NAME: str = "uninest"
    JWT_SECRET: str = "replace-this-with-a-long-random-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    BOOKING_COMMISSION_RATE: float = 0.20
    # Owners have this long to answer a request before it closes by itself.
    BOOKING_REQUEST_DAYS: int = Field(default=7, ge=1)
    UPLOAD_DIR: str = "uploads"
    # Where links in emails point; blank means the first of FRONTEND_ORIGINS.
    FRONTEND_URL: str = ""
    # The defaults deliver to Mailpit, the local test inbox from docker-compose.yml.
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: int = 1025
    SMTP_SECURITY: Literal["none", "starttls", "ssl"] = "none"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "UniNest <no-reply@uninest.example>"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def frontend_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.FRONTEND_ORIGINS.split(",") if origin.strip()]

    @property
    def frontend_url(self) -> str:
        return (self.FRONTEND_URL.strip() or self.frontend_origins_list[0]).rstrip("/")


settings = Settings()
