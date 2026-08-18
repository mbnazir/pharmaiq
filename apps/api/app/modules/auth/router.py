from datetime import UTC, datetime
from typing import Annotated

import jwt
from app.core.audit import record_audit_event
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import Principal
from app.core.models import Device, RefreshToken, Tenant, User
from app.core.rate_limit import (
    LoginRateLimiter,
    RateLimiterUnavailable,
    get_login_rate_limiter,
    login_throttle_key,
    resolve_client_ip,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    device_secret_digest,
    token_digest,
    verify_password,
)
from app.modules.auth.schemas import (
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
)
from app.repositories.tenant import DeviceRepository, UserRepository
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

router = APIRouter(prefix="/auth")
DatabaseSession = Annotated[Session, Depends(get_db)]
RateLimiter = Annotated[LoginRateLimiter, Depends(get_login_rate_limiter)]


def issue_tokens(
    db: Session,
    user: User,
    *,
    device_id: str | None,
    family_id: str | None = None,
) -> TokenResponse:
    settings = get_settings()
    access = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        device_id=device_id,
    )
    refresh, expires_at, token_family_id = create_refresh_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        device_id=device_id,
        family_id=family_id,
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            device_id=device_id,
            family_id=token_family_id,
            token_hash=token_digest(refresh),
            expires_at=expires_at,
        )
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
        device_id=device_id,
    )


def authenticate_device(
    db: Session,
    *,
    user: User,
    device_id: str | None,
    device_secret: str | None,
) -> Device | None:
    settings = get_settings()
    if device_id is None or device_secret is None:
        if settings.require_device_auth:
            raise HTTPException(
                status_code=401,
                detail="Registered device credentials are required",
            )
        return None
    repository = DeviceRepository(db, user.tenant_id)
    device = repository.get_active_for_user(device_id, user.id)
    credential = repository.active_credential(
        device_id,
        device_secret_digest(device_secret),
    )
    now = datetime.now(UTC)
    if device is None or credential is None:
        raise HTTPException(status_code=401, detail="Invalid device credentials")
    if device.branch_id != user.branch_id:
        raise HTTPException(status_code=401, detail="Device branch binding is invalid")
    if credential.expires_at is not None:
        expires_at = credential.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            raise HTTPException(status_code=401, detail="Device credential has expired")
    device.last_seen_at = now
    return device


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: DatabaseSession,
    rate_limiter: RateLimiter,
) -> TokenResponse:
    throttle_key = login_throttle_key(
        tenant_slug=payload.tenant_slug,
        email=payload.email,
        client_ip=resolve_client_ip(request),
    )
    try:
        decision = rate_limiter.hit(throttle_key)
    except RateLimiterUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="Authentication service is temporarily unavailable",
        ) from exc
    if not decision.allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    tenant = db.scalar(
        select(Tenant).where(
            Tenant.slug == payload.tenant_slug.lower(),
            Tenant.is_active.is_(True),
        )
    )
    user = None
    if tenant is not None:
        user = UserRepository(db, tenant.id).get_by_email(str(payload.email))
        if user is not None and not user.is_active:
            user = None
    if user is None or not verify_password(payload.password, user.password_hash):
        if tenant is not None:
            record_audit_event(
                db,
                tenant_id=tenant.id,
                actor_user_id=user.id if user else None,
                action="auth.login_failed",
                entity_type="user",
                entity_id=user.id if user else None,
            )
            db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    device = authenticate_device(
        db,
        user=user,
        device_id=payload.device_id,
        device_secret=payload.device_secret,
    )
    response = issue_tokens(db, user, device_id=device.id if device else None)
    record_audit_event(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        details={"device_id": device.id if device else None},
    )
    db.commit()
    try:
        rate_limiter.reset(throttle_key)
    except RateLimiterUnavailable:
        pass
    return response


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: DatabaseSession) -> TokenResponse:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc
    family_id = str(claims["family_id"])
    user_id = str(claims["sub"])
    device_id = str(claims["device_id"]) if claims.get("device_id") else None
    stored = db.scalar(
        select(RefreshToken)
        .where(
            RefreshToken.token_hash == token_digest(payload.refresh_token),
            RefreshToken.user_id == user_id,
            RefreshToken.family_id == family_id,
            RefreshToken.device_id == device_id,
        )
        .with_for_update()
    )
    now = datetime.now(UTC)
    if stored is None or stored.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        replay_user = db.get(User, user_id)
        if replay_user is not None and replay_user.tenant_id == str(claims["tenant_id"]):
            record_audit_event(
                db,
                tenant_id=replay_user.tenant_id,
                actor_user_id=replay_user.id,
                action="auth.refresh_replay",
                entity_type="refresh_token_family",
                entity_id=family_id,
            )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token unavailable",
        )
    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        stored.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token unavailable",
        )
    user = db.scalar(
        select(User)
        .join(Tenant)
        .where(
            User.id == stored.user_id,
            User.is_active.is_(True),
            Tenant.is_active.is_(True),
        )
    )
    if user is None or user.tenant_id != str(claims["tenant_id"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable")
    if device_id is not None:
        device = DeviceRepository(db, user.tenant_id).get_active_for_user(device_id, user.id)
        if device is None or device.branch_id != user.branch_id:
            raise HTTPException(status_code=401, detail="Device unavailable")
    elif get_settings().require_device_auth:
        raise HTTPException(status_code=401, detail="Device-bound refresh token is required")
    stored.revoked_at = now
    response = issue_tokens(
        db,
        user,
        device_id=device_id,
        family_id=stored.family_id,
    )
    record_audit_event(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.refresh",
        entity_type="user",
        entity_id=user.id,
        details={"device_id": device_id},
    )
    db.commit()
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest, db: DatabaseSession) -> None:
    stored = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_digest(payload.refresh_token))
        .with_for_update()
    )
    if stored and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        user = db.get(User, stored.user_id)
        if user is not None:
            record_audit_event(
                db,
                tenant_id=user.tenant_id,
                actor_user_id=user.id,
                action="auth.logout",
                entity_type="user",
                entity_id=user.id,
            )
        db.commit()


@router.get("/me", response_model=MeResponse)
def me(principal: Principal) -> MeResponse:
    return MeResponse(
        id=principal.user.id,
        tenant_id=principal.tenant_id,
        branch_id=principal.user.branch_id,
        email=principal.user.email,
        full_name=principal.user.full_name,
        device_id=principal.device_id,
        roles=sorted(role.name for role in principal.user.roles),
        permissions=sorted(principal.permissions),
    )
