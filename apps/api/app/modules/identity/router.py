from typing import Annotated

from app.core.audit import record_audit_event
from app.core.database import get_db
from app.core.dependencies import RequestPrincipal, require_permissions
from app.core.models import User
from app.core.pagination import decode_cursor, encode_cursor
from app.core.security import hash_password
from app.modules.identity.schemas import UserCreate, UserListResponse, UserResponse
from app.repositories.tenant import BranchRepository, RoleRepository, UserRepository
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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


@router.get("", response_model=UserListResponse)
def list_users(
    principal: UsersReader,
    db: DatabaseSession,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> UserListResponse:
    cursor_values = {"email": None, "id": None}
    if cursor:
        try:
            decoded = decode_cursor(cursor, {"email", "id"})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        cursor_values = {"email": decoded["email"], "id": decoded["id"]}
    users = UserRepository(db, principal.tenant_id).list_after(
        cursor_email=cursor_values["email"],
        cursor_id=cursor_values["id"],
        limit=limit + 1,
    )
    has_more = len(users) > limit
    items = users[:limit]
    next_cursor = None
    if has_more and items:
        next_cursor = encode_cursor({"email": items[-1].email, "id": items[-1].id})
    return UserListResponse(items=[serialize(user) for user in items], next_cursor=next_cursor)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    principal: UsersWriter,
    db: DatabaseSession,
) -> UserResponse:
    users = UserRepository(db, principal.tenant_id)
    existing = users.get_by_email(str(payload.email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")
    if payload.branch_id:
        branch = BranchRepository(db, principal.tenant_id).get_active(payload.branch_id)
        if branch is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid branch")
    roles = RoleRepository(db, principal.tenant_id).get_many(payload.role_ids)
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
