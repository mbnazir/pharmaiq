from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import RequestPrincipal, require_permissions
from app.core.models import Device, DeviceCredential, RefreshToken
from app.core.pagination import decode_cursor, encode_cursor
from app.core.security import device_secret_digest, generate_device_secret
from app.modules.devices.schemas import (
    DeviceCreate,
    DeviceListResponse,
    DeviceProvisionResponse,
    DeviceResponse,
)
from app.repositories.tenant import BranchRepository, DeviceRepository, UserRepository

router = APIRouter(prefix="/devices")
DatabaseSession = Annotated[Session, Depends(get_db)]
DevicesReader = Annotated[RequestPrincipal, Depends(require_permissions("devices.read"))]
DevicesWriter = Annotated[RequestPrincipal, Depends(require_permissions("devices.write"))]


def serialize(device: Device) -> DeviceResponse:
    return DeviceResponse(
        id=device.id,
        tenant_id=device.tenant_id,
        branch_id=device.branch_id,
        user_id=device.user_id,
        name=device.name,
        platform=device.platform,
        last_seen_at=device.last_seen_at,
        revoked_at=device.revoked_at,
        created_at=device.created_at,
    )


def provision_credential(device: Device, db: Session) -> tuple[str, datetime]:
    secret = generate_device_secret()
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().device_credential_days)
    db.add(
        DeviceCredential(
            device_id=device.id,
            secret_hash=device_secret_digest(secret),
            expires_at=expires_at,
        )
    )
    return secret, expires_at


@router.get("", response_model=DeviceListResponse)
def list_devices(
    principal: DevicesReader,
    db: DatabaseSession,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> DeviceListResponse:
    cursor_values = {"name": None, "id": None}
    if cursor:
        try:
            decoded = decode_cursor(cursor, {"name", "id"})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        cursor_values = {"name": decoded["name"], "id": decoded["id"]}
    devices = DeviceRepository(db, principal.tenant_id).list_after(
        cursor_name=cursor_values["name"],
        cursor_id=cursor_values["id"],
        limit=limit + 1,
    )
    has_more = len(devices) > limit
    items = devices[:limit]
    next_cursor = None
    if has_more and items:
        next_cursor = encode_cursor({"name": items[-1].name, "id": items[-1].id})
    return DeviceListResponse(
        items=[serialize(device) for device in items],
        next_cursor=next_cursor,
    )


@router.post("", response_model=DeviceProvisionResponse, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    principal: DevicesWriter,
    db: DatabaseSession,
) -> DeviceProvisionResponse:
    user = UserRepository(db, principal.tenant_id).get(payload.user_id)
    branch = BranchRepository(db, principal.tenant_id).get_active(payload.branch_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="Invalid device user")
    if branch is None:
        raise HTTPException(status_code=400, detail="Invalid device branch")
    if user.branch_id is not None and user.branch_id != branch.id:
        raise HTTPException(status_code=400, detail="Device branch must match the user branch")
    device = Device(
        tenant_id=principal.tenant_id,
        branch_id=branch.id,
        user_id=user.id,
        name=payload.name,
        platform=payload.platform.lower(),
    )
    db.add(device)
    db.flush()
    secret, expires_at = provision_credential(device, db)
    record_audit_event(
        db,
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user.id,
        action="device.create",
        entity_type="device",
        entity_id=device.id,
        details={"user_id": user.id, "branch_id": branch.id, "platform": device.platform},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Device name already exists") from exc
    db.refresh(device)
    return DeviceProvisionResponse(
        device=serialize(device),
        device_secret=secret,
        credential_expires_at=expires_at,
    )


@router.post("/{device_id}/credentials/rotate", response_model=DeviceProvisionResponse)
def rotate_credential(
    device_id: str,
    principal: DevicesWriter,
    db: DatabaseSession,
) -> DeviceProvisionResponse:
    device = DeviceRepository(db, principal.tenant_id).get(device_id, lock=True)
    if device is None or device.revoked_at is not None:
        raise HTTPException(status_code=404, detail="Active device not found")
    now = datetime.now(UTC)
    db.execute(
        update(DeviceCredential)
        .where(
            DeviceCredential.device_id == device.id,
            DeviceCredential.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    secret, expires_at = provision_credential(device, db)
    record_audit_event(
        db,
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user.id,
        action="device.credential.rotate",
        entity_type="device",
        entity_id=device.id,
    )
    db.commit()
    db.refresh(device)
    return DeviceProvisionResponse(
        device=serialize(device),
        device_secret=secret,
        credential_expires_at=expires_at,
    )


@router.post("/{device_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
def revoke_device(
    device_id: str,
    principal: DevicesWriter,
    db: DatabaseSession,
) -> None:
    device = DeviceRepository(db, principal.tenant_id).get(device_id, lock=True)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    if device.revoked_at is None:
        now = datetime.now(UTC)
        device.revoked_at = now
        db.execute(
            update(DeviceCredential)
            .where(
                DeviceCredential.device_id == device.id,
                DeviceCredential.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.device_id == device.id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        record_audit_event(
            db,
            tenant_id=principal.tenant_id,
            actor_user_id=principal.user.id,
            action="device.revoke",
            entity_type="device",
            entity_id=device.id,
        )
        db.commit()
