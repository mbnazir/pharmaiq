from pydantic import BaseModel, EmailStr, Field, model_validator


class LoginRequest(BaseModel):
    tenant_slug: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_id: str | None = None
    device_secret: str | None = Field(default=None, min_length=32, max_length=128)

    @model_validator(mode="after")
    def require_complete_device_credentials(self) -> "LoginRequest":
        if (self.device_id is None) != (self.device_secret is None):
            raise ValueError("device_id and device_secret must be provided together")
        return self


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    device_id: str | None


class MeResponse(BaseModel):
    id: str
    tenant_id: str
    branch_id: str | None
    email: EmailStr
    full_name: str
    device_id: str | None
    roles: list[str]
    permissions: list[str]
