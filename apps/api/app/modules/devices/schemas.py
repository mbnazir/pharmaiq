from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    platform: str = Field(min_length=2, max_length=40)
    user_id: str
    branch_id: str

    @field_validator("name", "platform")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        return value.strip()


class DeviceResponse(BaseModel):
    id: str
    tenant_id: str
    branch_id: str
    user_id: str
    name: str
    platform: str
    last_seen_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class DeviceProvisionResponse(BaseModel):
    device: DeviceResponse
    device_secret: str
    credential_expires_at: datetime


class DeviceListResponse(BaseModel):
    items: list[DeviceResponse]
    next_cursor: str | None
