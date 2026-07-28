import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.integration


def postgres_url() -> str:
    value = os.environ.get("PHARMAIQ_TEST_POSTGRES_URL")
    if not value:
        pytest.skip("PHARMAIQ_TEST_POSTGRES_URL is not configured")
    return value


def test_cross_tenant_device_binding_is_rejected() -> None:
    tenant_a = str(uuid4())
    tenant_b = str(uuid4())
    branch_a = str(uuid4())
    branch_b = str(uuid4())
    user_a = str(uuid4())
    device_id = str(uuid4())
    with psycopg.connect(postgres_url()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO tenants (id, name, slug)
                VALUES (%s, %s, %s), (%s, %s, %s)
                """,
                (
                    tenant_a,
                    f"Tenant {tenant_a}",
                    f"tenant-{tenant_a}",
                    tenant_b,
                    f"Tenant {tenant_b}",
                    f"tenant-{tenant_b}",
                ),
            )
            cursor.execute(
                """
                INSERT INTO branches (id, tenant_id, name, code)
                VALUES (%s, %s, 'A', 'MAIN'), (%s, %s, 'B', 'MAIN')
                """,
                (branch_a, tenant_a, branch_b, tenant_b),
            )
            cursor.execute(
                """
                INSERT INTO users (
                    id, tenant_id, branch_id, email, full_name, password_hash
                ) VALUES (%s, %s, %s, %s, 'Admin', 'not-used')
                """,
                (user_a, tenant_a, branch_a, f"{user_a}@example.com"),
            )
            with pytest.raises(errors.ForeignKeyViolation):
                cursor.execute(
                    """
                    INSERT INTO devices (
                        id, tenant_id, branch_id, user_id, name, platform
                    ) VALUES (%s, %s, %s, %s, 'Invalid Device', 'test')
                    """,
                    (device_id, tenant_b, branch_b, user_a),
                )
        connection.rollback()


def test_cross_tenant_user_branch_binding_is_rejected() -> None:
    tenant_a = str(uuid4())
    tenant_b = str(uuid4())
    branch_b = str(uuid4())
    user_id = str(uuid4())
    with psycopg.connect(postgres_url()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO tenants (id, name, slug)
                VALUES (%s, %s, %s), (%s, %s, %s)
                """,
                (
                    tenant_a,
                    f"Tenant {tenant_a}",
                    f"tenant-{tenant_a}",
                    tenant_b,
                    f"Tenant {tenant_b}",
                    f"tenant-{tenant_b}",
                ),
            )
            cursor.execute(
                """
                INSERT INTO branches (id, tenant_id, name, code)
                VALUES (%s, %s, 'B', 'MAIN')
                """,
                (branch_b, tenant_b),
            )
            with pytest.raises(errors.ForeignKeyViolation):
                cursor.execute(
                    """
                    INSERT INTO users (
                        id, tenant_id, branch_id, email, full_name, password_hash
                    ) VALUES (%s, %s, %s, %s, 'Admin', 'not-used')
                    """,
                    (user_id, tenant_a, branch_b, f"{user_id}@example.com"),
                )
        connection.rollback()


def test_audit_events_are_database_immutable() -> None:
    tenant_id = str(uuid4())
    event_id = str(uuid4())
    with psycopg.connect(postgres_url()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tenants (id, name, slug) VALUES (%s, %s, %s)",
                (tenant_id, f"Tenant {tenant_id}", f"tenant-{tenant_id}"),
            )
            cursor.execute(
                """
                INSERT INTO audit_events (
                    id, tenant_id, action, entity_type, request_id, details
                ) VALUES (%s, %s, 'test', 'test', 'integration-test', '{}'::jsonb)
                """,
                (event_id, tenant_id),
            )
        connection.commit()

        with pytest.raises(errors.RaiseException):
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE audit_events SET action = 'tampered' WHERE id = %s",
                    (event_id,),
                )
        connection.rollback()


def test_concurrent_refresh_rotation_observes_prior_revocation() -> None:
    tenant_id = str(uuid4())
    branch_id = str(uuid4())
    user_id = str(uuid4())
    token_id = str(uuid4())
    family_id = str(uuid4())
    token_hash = uuid4().hex + uuid4().hex
    with psycopg.connect(postgres_url()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tenants (id, name, slug) VALUES (%s, %s, %s)",
                (tenant_id, f"Tenant {tenant_id}", f"tenant-{tenant_id}"),
            )
            cursor.execute(
                """
                INSERT INTO branches (id, tenant_id, name, code)
                VALUES (%s, %s, 'Main', 'MAIN')
                """,
                (branch_id, tenant_id),
            )
            cursor.execute(
                """
                INSERT INTO users (
                    id, tenant_id, branch_id, email, full_name, password_hash
                ) VALUES (%s, %s, %s, %s, 'Admin', 'not-used')
                """,
                (user_id, tenant_id, branch_id, f"{user_id}@example.com"),
            )
            cursor.execute(
                """
                INSERT INTO refresh_tokens (
                    id, user_id, family_id, token_hash, expires_at
                ) VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    token_id,
                    user_id,
                    family_id,
                    token_hash,
                    datetime.now(UTC) + timedelta(days=1),
                ),
            )
        connection.commit()

    first_has_lock = threading.Event()

    def first_rotation() -> None:
        with psycopg.connect(postgres_url()) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT revoked_at FROM refresh_tokens WHERE id = %s FOR UPDATE",
                    (token_id,),
                )
                assert cursor.fetchone()[0] is None
                first_has_lock.set()
                time.sleep(0.25)
                cursor.execute(
                    "UPDATE refresh_tokens SET revoked_at = NOW() WHERE id = %s",
                    (token_id,),
                )
            connection.commit()

    def competing_rotation() -> datetime | None:
        assert first_has_lock.wait(timeout=5)
        with psycopg.connect(postgres_url()) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT revoked_at FROM refresh_tokens WHERE id = %s FOR UPDATE",
                    (token_id,),
                )
                return cursor.fetchone()[0]

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(first_rotation)
        second = executor.submit(competing_rotation)
        first.result(timeout=5)
        observed_revocation = second.result(timeout=5)

    assert observed_revocation is not None
