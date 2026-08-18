from app.core.security import validate_password
from pydantic import BaseModel, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=128)
    branch_id: str | None = None
    role_ids: list[str] = Field(default_factory=list, min_length=1, max_length=10)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("password")
    @classmethod
    def enforce_password_policy(cls, value: str) -> str:
        return validate_password(value)


class UserResponse(BaseModel):
    id: str
    tenant_id: str
    branch_id: str | None
    email: EmailStr
    full_name: str
    is_active: bool
    roles: list[str]


class UserListResponse(BaseModel):
    items: list[UserResponse]
    next_cursor: str | None
