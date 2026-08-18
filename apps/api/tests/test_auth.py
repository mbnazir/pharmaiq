from app.core.database import SessionLocal
from app.core.models import AuditEvent, Branch, Permission, Role, Tenant, User
from app.core.rate_limit import RateLimiterUnavailable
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
        devices_read = db.scalar(select(Permission).where(Permission.code == "devices.read"))
        if devices_read is None:
            devices_read = Permission(code="devices.read", description="read devices")
        devices_write = db.scalar(select(Permission).where(Permission.code == "devices.write"))
        if devices_write is None:
            devices_write = Permission(code="devices.write", description="write devices")
        inventory_read = db.scalar(select(Permission).where(Permission.code == "inventory.read"))
        if inventory_read is None:
            inventory_read = Permission(code="inventory.read", description="read inventory")
        inventory_write = db.scalar(select(Permission).where(Permission.code == "inventory.write"))
        if inventory_write is None:
            inventory_write = Permission(code="inventory.write", description="write inventory")
        role = Role(
            tenant_id=tenant.id,
            name="Administrator",
            permissions=[
                permission,
                users_read,
                users_write,
                devices_read,
                devices_write,
                inventory_read,
                inventory_write,
            ],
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


def test_device_provision_rotation_and_revocation(client):
    tenant_id, _ = seed()
    admin_tokens = login(client)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "admin@example.com"))
        user_id = user.id
        branch_id = user.branch_id
    headers = {
        "Authorization": f"Bearer {admin_tokens['access_token']}",
        "X-Tenant-ID": tenant_id,
    }
    created = client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "name": "Counter 1",
            "platform": "desktop",
            "user_id": user_id,
            "branch_id": branch_id,
        },
    )
    assert created.status_code == 201
    device_id = created.json()["device"]["id"]
    first_secret = created.json()["device_secret"]

    device_login = client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha",
            "email": "admin@example.com",
            "password": "StrongPass123!",
            "device_id": device_id,
            "device_secret": first_secret,
        },
    )
    assert device_login.status_code == 200
    assert device_login.json()["device_id"] == device_id

    rotated = client.post(f"/api/v1/devices/{device_id}/credentials/rotate", headers=headers)
    assert rotated.status_code == 200
    second_secret = rotated.json()["device_secret"]
    assert second_secret != first_secret

    rejected_old_secret = client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha",
            "email": "admin@example.com",
            "password": "StrongPass123!",
            "device_id": device_id,
            "device_secret": first_secret,
        },
    )
    assert rejected_old_secret.status_code == 401

    accepted_new_secret = client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha",
            "email": "admin@example.com",
            "password": "StrongPass123!",
            "device_id": device_id,
            "device_secret": second_secret,
        },
    )
    assert accepted_new_secret.status_code == 200
    device_tokens = accepted_new_secret.json()

    revoked = client.post(f"/api/v1/devices/{device_id}/revoke", headers=headers)
    assert revoked.status_code == 204
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": device_tokens["refresh_token"]},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={
                "Authorization": f"Bearer {device_tokens['access_token']}",
                "X-Tenant-ID": tenant_id,
            },
        ).status_code
        == 401
    )


def test_device_cannot_bind_to_another_tenant(client):
    tenant_id, _ = seed()
    seed("other@example.com", "beta")
    tokens = login(client)
    with SessionLocal() as db:
        local_user = db.scalar(select(User).where(User.email == "admin@example.com"))
        foreign_user = db.scalar(select(User).where(User.email == "other@example.com"))
    response = client.post(
        "/api/v1/devices",
        headers={
            "Authorization": f"Bearer {tokens['access_token']}",
            "X-Tenant-ID": tenant_id,
        },
        json={
            "name": "Foreign Device",
            "platform": "desktop",
            "user_id": foreign_user.id,
            "branch_id": local_user.branch_id,
        },
    )
    assert response.status_code == 400


def test_login_is_rate_limited_with_problem_details(client):
    seed()
    response = None
    for _ in range(6):
        response = client.post(
            "/api/v1/auth/login",
            json={
                "tenant_slug": "alpha",
                "email": "admin@example.com",
                "password": "wrong-password",
            },
        )
    assert response is not None
    assert response.status_code == 429
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["retry-after"] == "60"
    assert response.json()["status"] == 429


def test_login_fails_closed_when_rate_limiter_is_unavailable(client, rate_limiter):
    def unavailable(_: str):
        raise RateLimiterUnavailable("Redis unavailable")

    rate_limiter.hit = unavailable
    response = client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha",
            "email": "admin@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["detail"] == "Authentication service is temporarily unavailable"


def test_users_use_signed_cursor_pagination(client):
    tenant_id, role_id = seed()
    tokens = login(client)
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Tenant-ID": tenant_id,
    }
    for index in range(3):
        created = client.post(
            "/api/v1/users",
            headers=headers,
            json={
                "email": f"user{index}@example.com",
                "full_name": f"User {index}",
                "password": "StrongPass123!",
                "role_ids": [role_id],
            },
        )
        assert created.status_code == 201

    first = client.get("/api/v1/users?limit=2", headers=headers)
    assert first.status_code == 200
    assert len(first.json()["items"]) == 2
    cursor = first.json()["next_cursor"]
    assert cursor

    second = client.get(f"/api/v1/users?limit=2&cursor={cursor}", headers=headers)
    assert second.status_code == 200
    first_ids = {item["id"] for item in first.json()["items"]}
    second_ids = {item["id"] for item in second.json()["items"]}
    assert first_ids.isdisjoint(second_ids)

    invalid = client.get("/api/v1/users?cursor=tampered", headers=headers)
    assert invalid.status_code == 400
