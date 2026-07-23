from app.core.database import SessionLocal
from app.core.models import AuditEvent, Branch, Permission, Role, Tenant, User
from app.core.security import hash_password
from sqlalchemy import select


def seed(email: str = "admin@example.com", slug: str = "alpha") -> tuple[str, str]:
    with SessionLocal() as db:
        tenant = Tenant(name=slug.title(), slug=slug)
        db.add(tenant)
        db.flush()
        branch = Branch(tenant_id=tenant.id, name="Main", code="MAIN")
        permission = Permission(code=f"users.read.{slug}", description="test")
        users_read = db.scalar(select(Permission).where(Permission.code == "users.read"))
        if users_read is None:
            users_read = Permission(code="users.read", description="read users")
        users_write = db.scalar(select(Permission).where(Permission.code == "users.write"))
        if users_write is None:
            users_write = Permission(code="users.write", description="write users")
        role = Role(
            tenant_id=tenant.id,
            name="Administrator",
            permissions=[permission, users_read, users_write],
        )
        db.add_all([branch, role])
        db.flush()
        user = User(
            tenant_id=tenant.id,
            branch_id=branch.id,
            email=email,
            full_name="Admin",
            password_hash=hash_password("StrongPass123!"),
            roles=[role],
        )
        db.add(user)
        db.commit()
        return tenant.id, role.id


def login(client, slug: str = "alpha", email: str = "admin@example.com") -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": slug, "email": email, "password": "StrongPass123!"},
    )
    assert response.status_code == 200
    return response.json()


def test_login_me_refresh_and_logout(client):
    tenant_id, _ = seed()
    tokens = login(client)
    headers = {"Authorization": f"Bearer {tokens['access_token']}", "X-Tenant-ID": tenant_id}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["tenant_id"] == tenant_id
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert replay.status_code == 401
    descendant_replay = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refreshed.json()["refresh_token"]},
    )
    assert descendant_replay.status_code == 401
    logout = client.post(
        "/api/v1/auth/logout", json={"refresh_token": refreshed.json()["refresh_token"]}
    )
    assert logout.status_code == 204
    with SessionLocal() as db:
        actions = list(db.scalars(select(AuditEvent.action)).all())
    assert "auth.login" in actions
    assert "auth.refresh" in actions
    assert "auth.refresh_replay" in actions


def test_tenant_mismatch_is_denied(client):
    tenant_id, _ = seed()
    other_id, _ = seed("other@example.com", "beta")
    tokens = login(client)
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}", "X-Tenant-ID": other_id},
    )
    assert tenant_id != other_id
    assert response.status_code == 403


def test_user_creation_cannot_use_another_tenants_role(client):
    tenant_id, _ = seed()
    _, foreign_role_id = seed("other@example.com", "beta")
    tokens = login(client)
    response = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {tokens['access_token']}", "X-Tenant-ID": tenant_id},
        json={
            "email": "new@example.com",
            "full_name": "New User",
            "password": "StrongPass123!",
            "role_ids": [foreign_role_id],
        },
    )
    assert response.status_code == 400


def test_inactive_tenant_cannot_use_access_or_refresh_tokens(client):
    tenant_id, _ = seed()
    tokens = login(client)
    with SessionLocal() as db:
        tenant = db.get(Tenant, tenant_id)
        tenant.is_active = False
        db.commit()

    headers = {"Authorization": f"Bearer {tokens['access_token']}", "X-Tenant-ID": tenant_id}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )


def test_malformed_password_hash_is_rejected_without_server_error(client):
    seed()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "admin@example.com"))
        user.password_hash = "not-an-argon2-hash"
        db.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha",
            "email": "admin@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 401
