from datetime import UTC, datetime
from typing import Annotated

import jwt
from app.core.audit import record_audit_event
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import Principal
from app.core.models import RefreshToken, Tenant, User
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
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
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

router = APIRouter(prefix="/auth")
DatabaseSession = Annotated[Session, Depends(get_db)]


def issue_tokens(db: Session, user: User, family_id: str | None = None) -> TokenResponse:
    settings = get_settings()
    access = create_access_token(user_id=user.id, tenant_id=user.tenant_id)
    refresh, expires_at, token_family_id = create_refresh_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        family_id=family_id,
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=token_family_id,
            token_hash=token_digest(refresh),
            expires_at=expires_at,
        )
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DatabaseSession) -> TokenResponse:
    user = db.scalar(
        select(User)
        .join(Tenant)
        .where(
            Tenant.slug == payload.tenant_slug.lower(),
            Tenant.is_active.is_(True),
            User.email == payload.email.lower(),
            User.is_active.is_(True),
        )
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    response = issue_tokens(db, user)
    record_audit_event(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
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
    stored = db.scalar(
        select(RefreshToken)
        .where(
            RefreshToken.token_hash == token_digest(payload.refresh_token),
            RefreshToken.user_id == user_id,
            RefreshToken.family_id == family_id,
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
    stored.revoked_at = now
    response = issue_tokens(db, user, family_id=stored.family_id)
    record_audit_event(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="auth.refresh",
        entity_type="user",
        entity_id=user.id,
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
        roles=sorted(role.name for role in principal.user.roles),
        permissions=sorted(principal.permissions),
    )
