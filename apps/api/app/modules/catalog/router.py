from typing import Annotated

from app.core.audit import record_audit_event
from app.core.database import get_db
from app.core.dependencies import RequestPrincipal, require_permissions
from app.core.pagination import decode_cursor, encode_cursor
from app.modules.catalog.schemas import (
    MedicineCreate,
    MedicineListResponse,
    MedicineResponse,
    MedicineUpdate,
)
from app.repositories.catalog import CatalogRepository
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

router = APIRouter(prefix="/catalog/medicines")
DatabaseSession = Annotated[Session, Depends(get_db)]
CatalogReader = Annotated[RequestPrincipal, Depends(require_permissions("inventory.read"))]
CatalogWriter = Annotated[RequestPrincipal, Depends(require_permissions("inventory.write"))]


@router.get("", response_model=MedicineListResponse)
def list_medicines(
    principal: CatalogReader,
    db: DatabaseSession,
    q: str | None = None,
    barcode: str | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> MedicineListResponse:
    cursor_values = {"brand_name": None, "id": None}
    if cursor:
        try:
            decoded = decode_cursor(cursor, {"brand_name", "id"})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        cursor_values = {"brand_name": decoded["brand_name"], "id": decoded["id"]}

    repo = CatalogRepository(db, principal.tenant_id)
    medicines = repo.list_medicines(
        q=q,
        barcode=barcode,
        cursor_brand_name=cursor_values["brand_name"],
        cursor_id=cursor_values["id"],
        limit=limit + 1,
    )
    has_more = len(medicines) > limit
    items = medicines[:limit]
    next_cursor = None
    if has_more and items:
        next_cursor = encode_cursor({"brand_name": items[-1].brand_name, "id": items[-1].id})

    return MedicineListResponse(
        items=[MedicineResponse.model_validate(m) for m in items],
        next_cursor=next_cursor,
    )


@router.post("", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def create_medicine(
    payload: MedicineCreate,
    principal: CatalogWriter,
    db: DatabaseSession,
) -> MedicineResponse:
    repo = CatalogRepository(db, principal.tenant_id)
    if payload.barcode:
        existing = repo.get_medicine_by_barcode(payload.barcode)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Medicine with this barcode already exists",
            )
    medicine = repo.create_medicine(
        brand_name=payload.brand_name,
        generic_id=payload.generic_id,
        manufacturer_id=payload.manufacturer_id,
        dosage_form_id=payload.dosage_form_id,
        pack_size=payload.pack_size,
        barcode=payload.barcode,
        unit_price=float(payload.unit_price),
        mrp=float(payload.mrp),
    )
    record_audit_event(
        db,
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user.id,
        action="medicine.create",
        entity_type="medicine",
        entity_id=medicine.id,
        details={"brand_name": medicine.brand_name, "barcode": medicine.barcode},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Medicine specification conflict",
        ) from exc
    db.refresh(medicine)
    return MedicineResponse.model_validate(medicine)


@router.get("/{medicine_id}", response_model=MedicineResponse)
def get_medicine(
    medicine_id: str,
    principal: CatalogReader,
    db: DatabaseSession,
) -> MedicineResponse:
    repo = CatalogRepository(db, principal.tenant_id)
    medicine = repo.get_medicine(medicine_id)
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found",
        )
    return MedicineResponse.model_validate(medicine)


@router.put("/{medicine_id}", response_model=MedicineResponse)
def update_medicine(
    medicine_id: str,
    payload: MedicineUpdate,
    principal: CatalogWriter,
    db: DatabaseSession,
) -> MedicineResponse:
    repo = CatalogRepository(db, principal.tenant_id)
    medicine = repo.get_medicine(medicine_id)
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found",
        )

    if payload.brand_name is not None:
        medicine.brand_name = payload.brand_name
    if payload.generic_id is not None:
        medicine.generic_id = payload.generic_id
    if payload.manufacturer_id is not None:
        medicine.manufacturer_id = payload.manufacturer_id
    if payload.dosage_form_id is not None:
        medicine.dosage_form_id = payload.dosage_form_id
    if payload.pack_size is not None:
        medicine.pack_size = payload.pack_size
    if payload.barcode is not None:
        medicine.barcode = payload.barcode
    if payload.unit_price is not None:
        medicine.unit_price = float(payload.unit_price)
    if payload.mrp is not None:
        medicine.mrp = float(payload.mrp)
    if payload.is_active is not None:
        medicine.is_active = payload.is_active

    record_audit_event(
        db,
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user.id,
        action="medicine.update",
        entity_type="medicine",
        entity_id=medicine.id,
        details={"brand_name": medicine.brand_name},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Medicine specification conflict",
        ) from exc
    db.refresh(medicine)
    return MedicineResponse.model_validate(medicine)
