import argparse
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.models import Branch, Device, DeviceCredential, Permission, Role, Tenant, User
from app.core.security import (
    device_secret_digest,
    generate_device_secret,
    hash_password,
)

PERMISSIONS = {
    "users.read": "View tenant users",
    "users.write": "Create and update tenant users",
    "devices.read": "View tenant devices",
    "devices.write": "Provision and revoke tenant devices",
    "inventory.read": "View inventory",
    "inventory.write": "Manage inventory",
    "sales.write": "Process sales",
}


def bootstrap(
    tenant_name: str,
    tenant_slug: str,
    admin_email: str,
    password: str,
    device_name: str,
    device_platform: str,
) -> None:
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
        db.flush()
        device_secret = generate_device_secret()
        device = Device(
            tenant_id=tenant.id,
            branch_id=branch.id,
            user_id=admin.id,
            name=device_name,
            platform=device_platform.lower(),
        )
        db.add(device)
        db.flush()
        db.add(
            DeviceCredential(
                device_id=device.id,
                secret_hash=device_secret_digest(device_secret),
                expires_at=datetime.now(UTC)
                + timedelta(days=get_settings().device_credential_days),
            )
        )
        db.commit()
        print(
            f"Created tenant={tenant.slug} tenant_id={tenant.id} admin={admin.email} "
            f"device_id={device.id} device_secret={device_secret}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap the first PharmaIQ tenant")
    parser.add_argument("--tenant-name", required=True)
    parser.add_argument("--tenant-slug", required=True)
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--device-name", default="Primary Admin Device")
    parser.add_argument("--device-platform", default="web")
    args = parser.parse_args()
    bootstrap(
        args.tenant_name,
        args.tenant_slug.lower(),
        args.admin_email,
        args.password,
        args.device_name,
        args.device_platform,
    )


if __name__ == "__main__":
    main()
