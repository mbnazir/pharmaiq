from dataclasses import dataclass

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.models import Branch, Device, DeviceCredential, Role, User


@dataclass
class TenantRepository:
    db: Session
    tenant_id: str

    def scoped(self, statement: Select, model: type) -> Select:
        if not hasattr(model, "tenant_id"):
            raise TypeError(f"{model.__name__} is not tenant-owned")
        return statement.where(model.tenant_id == self.tenant_id)


class UserRepository(TenantRepository):
    def get(self, user_id: str, *, with_roles: bool = False) -> User | None:
        statement = select(User).where(User.id == user_id)
        if with_roles:
            statement = statement.options(selectinload(User.roles))
        return self.db.scalar(self.scoped(statement, User))

    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == email.lower())
        return self.db.scalar(self.scoped(statement, User))

    def list_after(
        self,
        *,
        cursor_email: str | None,
        cursor_id: str | None,
        limit: int,
    ) -> list[User]:
        statement = (
            self.scoped(select(User), User)
            .options(selectinload(User.roles))
            .order_by(User.email, User.id)
            .limit(limit)
        )
        if cursor_email is not None and cursor_id is not None:
            statement = statement.where(
                or_(
                    User.email > cursor_email,
                    and_(User.email == cursor_email, User.id > cursor_id),
                )
            )
        return list(self.db.scalars(statement).all())


class BranchRepository(TenantRepository):
    def get_active(self, branch_id: str) -> Branch | None:
        statement = select(Branch).where(
            Branch.id == branch_id,
            Branch.is_active.is_(True),
        )
        return self.db.scalar(self.scoped(statement, Branch))


class RoleRepository(TenantRepository):
    def get_many(self, role_ids: list[str]) -> list[Role]:
        if not role_ids:
            return []
        statement = select(Role).where(Role.id.in_(role_ids))
        return list(self.db.scalars(self.scoped(statement, Role)).all())


class DeviceRepository(TenantRepository):
    def get(self, device_id: str, *, lock: bool = False) -> Device | None:
        statement = select(Device).where(Device.id == device_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(self.scoped(statement, Device))

    def get_active_for_user(self, device_id: str, user_id: str) -> Device | None:
        statement = (
            select(Device)
            .where(
                Device.id == device_id,
                Device.user_id == user_id,
                Device.revoked_at.is_(None),
            )
            .options(selectinload(Device.credentials))
        )
        return self.db.scalar(self.scoped(statement, Device))

    def list_after(
        self,
        *,
        cursor_name: str | None,
        cursor_id: str | None,
        limit: int,
    ) -> list[Device]:
        statement = (
            self.scoped(select(Device), Device).order_by(Device.name, Device.id).limit(limit)
        )
        if cursor_name is not None and cursor_id is not None:
            statement = statement.where(
                or_(
                    Device.name > cursor_name,
                    and_(Device.name == cursor_name, Device.id > cursor_id),
                )
            )
        return list(self.db.scalars(statement).all())

    def active_credential(self, device_id: str, secret_hash: str) -> DeviceCredential | None:
        return self.db.scalar(
            select(DeviceCredential)
            .join(Device)
            .where(
                Device.tenant_id == self.tenant_id,
                DeviceCredential.device_id == device_id,
                DeviceCredential.secret_hash == secret_hash,
                DeviceCredential.revoked_at.is_(None),
            )
        )
