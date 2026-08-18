from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class DosageFormResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class ManufacturerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class GenericResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class MedicineCreate(BaseModel):
    brand_name: str = Field(..., min_length=1, max_length=160)
    generic_id: str | None = None
    manufacturer_id: str | None = None
    dosage_form_id: str | None = None
    pack_size: str = Field(default="10s", max_length=40)
    barcode: str | None = Field(default=None, max_length=80)
    unit_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    mrp: Decimal = Field(default=Decimal("0.00"), ge=0)


class MedicineUpdate(BaseModel):
    brand_name: str | None = Field(default=None, min_length=1, max_length=160)
    generic_id: str | None = None
    manufacturer_id: str | None = None
    dosage_form_id: str | None = None
    pack_size: str | None = Field(default=None, max_length=40)
    barcode: str | None = Field(default=None, max_length=80)
    unit_price: Decimal | None = Field(default=None, ge=0)
    mrp: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class MedicineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    brand_name: str
    generic_id: str | None = None
    manufacturer_id: str | None = None
    dosage_form_id: str | None = None
    pack_size: str
    barcode: str | None = None
    unit_price: Decimal
    mrp: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime


class MedicineListResponse(BaseModel):
    items: list[MedicineResponse]
    next_cursor: str | None = None
