from datetime import datetime, timezone
from typing import Literal
from beanie import Document, Indexed
from pydantic import EmailStr, Field


class User(Document):
    full_name: str = Field(min_length=2, max_length=100)
    email: Indexed(EmailStr, unique=True)
    phone: str | None = None
    # An uploaded picture, e.g. "/uploads/<name>.jpg".
    avatar_url: str | None = None
    password_hash: str
    # Goes up when the password changes; sign-ins from before then stop working.
    token_version: int = 0
    role: Literal["student", "owner", "admin"] = "student"
    # False while an admin has suspended the account.
    is_active: bool = True
    suspended_at: datetime | None = None
    suspended_by: str | None = None
    # For the admins only.
    suspension_reason: str | None = None
    is_verified: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "users"
