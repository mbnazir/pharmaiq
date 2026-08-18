# Phase 2 — Authentication and Multi-Tenant Foundation

## Delivered capabilities

- Tenant, branch, user, role, permission, and refresh-token persistence.
- Argon2 password hashing.
- Short-lived JWT access tokens.
- Rotating, server-tracked refresh tokens with replay prevention and logout revocation.
- Refresh-token family invalidation when a rotated token is replayed.
- Tenant identity embedded in signed access and refresh tokens.
- Device identity embedded in new access and refresh tokens.
- Device provisioning, credential rotation, revocation, and refresh-session invalidation.
- Redis-backed login throttling shared across API workers.
- Optional `X-Tenant-ID` request header validated against the signed tenant claim.
- Permission dependencies for protected routes.
- Tenant-scoped repositories for user, role, branch, and device access.
- Tenant-filtered user listing and creation with signed cursor pagination.
- RFC 7807 problem responses, request/trace IDs, JSON timing logs, and security headers.
- Composite database constraints for device-to-tenant/user/branch integrity.
- Append-only PostgreSQL audit events for authentication and user creation.
- Production configuration fail-fast checks and migration-aware readiness.
- Alembic migrations and first-tenant bootstrap command.

## Security boundary

The tenant ID is derived from the validated access token. A caller cannot switch tenants by changing
`X-Tenant-ID`; a mismatch returns HTTP 403. Business queries must additionally filter by the
principal's tenant ID, as demonstrated by the users module.

## API endpoints

- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `GET /api/v1/users` (`users.read`)
- `POST /api/v1/users` (`users.write`)
- `GET /api/v1/devices` (`devices.read`)
- `POST /api/v1/devices` (`devices.write`)
- `POST /api/v1/devices/{device_id}/credentials/rotate` (`devices.write`)
- `POST /api/v1/devices/{device_id}/revoke` (`devices.write`)

## Database setup

From `apps/api`:

```bash
alembic upgrade head
python -m app.seed \
  --tenant-name "Demo Pharmacy" \
  --tenant-slug demo \
  --admin-email admin@demo.pk \
  --password 'replace-with-a-strong-password'
```

The bootstrap command creates a tenant, main branch, administrator role, baseline permissions,
administrator account, and initial device. It prints the initial device secret exactly once. Capture
that output in an approved secret store; only its digest is persisted.

Upgrading to database revision `20260728_0003` adds device tables and device binding to refresh
tokens. Production requires device authentication, so existing sessions must sign in again after
deployment. Communicate the session reset and provision device credentials before enforcing the
new boundary.

## Authentication example

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{
    "tenant_slug":"demo",
    "email":"admin@demo.pk",
    "password":"replace-with-a-strong-password",
    "device_id":"DEVICE_ID",
    "device_secret":"ONE_TIME_DEVICE_SECRET"
  }'
```

Use the returned access token:

```bash
curl http://localhost:8000/api/v1/auth/me \
  -H 'Authorization: Bearer ACCESS_TOKEN' \
  -H 'X-Tenant-ID: TENANT_ID'
```

The API fails closed with HTTP 503 if Redis is unavailable during login. Failed attempts are keyed
by normalized tenant/account and a trusted client IP; `X-Forwarded-For` is accepted only when the
direct peer is in `PHARMAIQ_TRUSTED_PROXY_CIDRS`.

## Remaining items

Password-reset delivery, email verification, MFA, tenant administration UI, PostgreSQL row-level
security, fine-grained branch scoping, OpenTelemetry export/error reporting, signing-key rotation,
backup/restore drills, and incident procedures remain release work. Device self-enrollment is not
implemented; provisioning is an administrator action. These gaps must not be mistaken for completed
MVP scope.
