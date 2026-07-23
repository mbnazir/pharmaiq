import argparse

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.models import Branch, Permission, Role, Tenant, User
from app.core.security import hash_password

PERMISSIONS = {
    "users.read": "View tenant users",
    "users.write": "Create and update tenant users",
    "inventory.read": "View inventory",
    "inventory.write": "Manage inventory",
    "sales.write": "Process sales",
}


def bootstrap(tenant_name: str, tenant_slug: str, admin_email: str, password: str) -> None:
    with SessionLocal() as db:
        if db.scalar(select(Tenant).where(Tenant.slug == tenant_slug)):
            raise SystemExit(f"Tenant '{tenant_slug}' already exists")
        permissions = []
        for code, description in PERMISSIONS.items():
            permission = db.scalar(select(Permission).where(Permission.code == code))
            if permission is None:
                permission = Permission(code=code, description=description)
                db.add(permission)
            permissions.append(permission)
        tenant = Tenant(name=tenant_name, slug=tenant_slug)
        db.add(tenant)
        db.flush()
        branch = Branch(tenant_id=tenant.id, name="Main Branch", code="MAIN")
        role = Role(tenant_id=tenant.id, name="Administrator", permissions=permissions)
        db.add_all([branch, role])
        db.flush()
        admin = User(
            tenant_id=tenant.id,
            branch_id=branch.id,
            email=admin_email.lower(),
            full_name="Pharmacy Administrator",
            password_hash=hash_password(password),
            roles=[role],
        )
        db.add(admin)
        db.commit()
        print(f"Created tenant={tenant.slug} tenant_id={tenant.id} admin={admin.email}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap the first PharmaIQ tenant")
    parser.add_argument("--tenant-name", required=True)
    parser.add_argument("--tenant-slug", required=True)
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    bootstrap(args.tenant_name, args.tenant_slug.lower(), args.admin_email, args.password)


if __name__ == "__main__":
    main()
