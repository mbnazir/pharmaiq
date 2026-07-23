from typing import Annotated

from app.core.audit import record_audit_event
from app.core.database import get_db
from app.core.dependencies import RequestPrincipal, require_permissions
from app.core.models import Branch, Role, User
from app.core.security import hash_password
from app.modules.identity.schemas import UserCreate, UserResponse
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

router = APIRouter(prefix="/users")
DatabaseSession = Annotated[Session, Depends(get_db)]
UsersReader = Annotated[RequestPrincipal, Depends(require_permissions("users.read"))]
UsersWriter = Annotated[RequestPrincipal, Depends(require_permissions("users.write"))]


def serialize(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        tenant_id=user.tenant_id,
        branch_id=user.branch_id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        roles=sorted(role.name for role in user.roles),
    )


@router.get("", response_model=list[UserResponse])
def list_users(
    principal: UsersReader,
    db: DatabaseSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[UserResponse]:
    users = db.scalars(
        select(User)
        .options(selectinload(User.roles))
        .where(User.tenant_id == principal.tenant_id)
        .order_by(User.email, User.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return [serialize(user) for user in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    principal: UsersWriter,
    db: DatabaseSession,
) -> UserResponse:
    existing = db.scalar(
        select(User).where(
            User.tenant_id == principal.tenant_id,
            User.email == payload.email.lower(),
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")
    if payload.branch_id:
        branch = db.scalar(
            select(Branch).where(
                Branch.id == payload.branch_id,
                Branch.tenant_id == principal.tenant_id,
                Branch.is_active.is_(True),
            )
        )
        if branch is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid branch")
    roles = list(
        db.scalars(
            select(Role).where(
                Role.id.in_(payload.role_ids),
                Role.tenant_id == principal.tenant_id,
            )
        ).all()
    )
    if len(roles) != len(set(payload.role_ids)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
    user = User(
        tenant_id=principal.tenant_id,
        branch_id=payload.branch_id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        roles=roles,
    )
    db.add(user)
    record_audit_event(
        db,
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user.id,
        action="user.create",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "branch_id": user.branch_id},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User could not be created because a unique value already exists",
        ) from exc
    db.refresh(user)
    return serialize(user)
