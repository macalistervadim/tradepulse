from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegister(BaseModel):
    """Входная схема регистрации нового пользователя."""

    email: EmailStr = Field(..., examples=["trader@tradepulse.io"])
    username: str = Field(
        ...,
        min_length=3,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        examples=["quant_trader"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        examples=["StrongPass123!"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip()


class UserLogin(BaseModel):
    """Входная схема аутентификации по логину (email или username) и паролю."""

    login: str = Field(
        ..., min_length=1, max_length=255, examples=["trader@tradepulse.io"]
    )
    password: str = Field(
        ..., min_length=1, max_length=128, examples=["StrongPass123!"]
    )

    @field_validator("login")
    @classmethod
    def normalize_login(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned.lower() if "@" in cleaned else cleaned


class UserResponse(BaseModel):
    """Публичное представление пользователя без конфиденциальных полей."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    username: str
    is_active: bool
    created_at: datetime
