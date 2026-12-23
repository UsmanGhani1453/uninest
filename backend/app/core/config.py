from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "UniNest API"
    # Anything but "local" refuses to start with unsafe settings; see core/production.py.
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"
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
    # Photos are kept in the database. This folder holds only ones uploaded before that.
    UPLOAD_DIR: str = "uploads"
    # The header a trusted proxy puts the visitor's address in. Blank uses the connection's own address.
    CLIENT_IP_HEADER: str = ""
    # True where the host pauses the app between requests. Vercel says so itself, by setting VERCEL.
    SERVERLESS: bool = Field(default=False, validation_alias=AliasChoices("SERVERLESS", "VERCEL"))
    # Lets the host's scheduler, and nobody else, start the regular checks.
    CRON_SECRET: str = ""
    # Where links in emails point; blank means the first of FRONTEND_ORIGINS.
    FRONTEND_URL: str = ""
    # The defaults deliver to Mailpit, the local test inbox from docker-compose.yml.
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: int = 1025
    SMTP_SECURITY: Literal["none", "starttls", "ssl"] = "none"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "UniNest <no-reply@uninest.example>"
    # Keys of a Safepay TEST account. Online deposits are off while either is blank.
    SAFEPAY_PUBLIC_KEY: str = ""
    SAFEPAY_SECRET_KEY: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def frontend_origins_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.FRONTEND_ORIGINS.split(",") if origin.strip()]

    @property
    def frontend_url(self) -> str:
        return (self.FRONTEND_URL.strip() or self.frontend_origins_list[0]).rstrip("/")


settings = Settings()
