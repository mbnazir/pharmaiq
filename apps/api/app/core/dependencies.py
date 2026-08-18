from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.models import Branch, Role, Tenant, User
from app.core.security import decode_token
from app.repositories.tenant import DeviceRepository

bearer = HTTPBearer(auto_error=False)
DatabaseSession = Annotated[Session, Depends(get_db)]
BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
TenantHeader = Annotated[str | None, Header(alias="X-Tenant-ID")]


@dataclass(frozen=True)
class RequestPrincipal:
    user: User
    tenant_id: str
    device_id: str | None

    @property
    def permissions(self) -> set[str]:
        return {permission.code for role in self.user.roles for permission in role.permissions}


def get_principal(
    credentials: BearerCredentials,
    x_tenant_id: TenantHeader = None,
    db: DatabaseSession = None,
) -> RequestPrincipal:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_token(credentials.credentials, "access")
        user_id = str(payload["sub"])
        tenant_id = str(payload["tenant_id"])
        device_id = str(payload["device_id"]) if payload.get("device_id") else None
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token",
        ) from exc
    if x_tenant_id and x_tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant mismatch")
    user = db.scalar(
        select(User)
        .join(Tenant)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
            Tenant.is_active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive or unavailable",
        )
    if user.branch_id is not None:
        active_branch = db.scalar(
            select(Branch.id).where(
                Branch.id == user.branch_id,
                Branch.tenant_id == tenant_id,
                Branch.is_active.is_(True),
            )
        )
        if active_branch is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User branch is inactive or unavailable",
            )
    if device_id is not None:
        device = DeviceRepository(db, tenant_id).get_active_for_user(device_id, user.id)
        if device is None or device.branch_id != user.branch_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Device is inactive or unavailable",
            )
    return RequestPrincipal(user=user, tenant_id=tenant_id, device_id=device_id)


Principal = Annotated[RequestPrincipal, Depends(get_principal)]


def require_permissions(*required: str) -> Callable[[RequestPrincipal], RequestPrincipal]:
    def dependency(principal: Principal) -> RequestPrincipal:
        missing = set(required) - principal.permissions
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {', '.join(sorted(missing))}",
            )
        return principal

    return dependency
