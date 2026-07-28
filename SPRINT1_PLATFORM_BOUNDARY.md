# Sprint 1 Platform Boundary

Status date: 2026-07-28  
Candidate version: `0.3.0`  
Database revision: `20260728_0003`

## Outcome

Sprint 1 is implemented as a release candidate, not yet approved for a production tag. The
application now has device-bound sessions, distributed login throttling, tenant-scoped data access,
database-enforced device bindings, RFC 7807 errors, signed cursor pagination, and integration tests
for PostgreSQL and Redis.

## Implemented

| Boundary | Implementation | Validation |
| --- | --- | --- |
| Device identity | Provision, rotate, revoke, device-bound JWT/refresh tokens | API security tests |
| Login abuse control | Atomic Redis counter, trusted-proxy IP resolution, fail-closed behavior | Unit tests plus Redis integration test |
| Tenant access | Tenant-required repositories for users, branches, roles, devices | Cross-tenant API and PostgreSQL tests |
| Database integrity | Composite tenant/branch binding for users and tenant/user/branch binding for devices | Reversible migration and PostgreSQL tests |
| Refresh safety | Device binding, revocation, family replay protection, row locking | Unit and concurrency integration tests |
| API contract | RFC 7807 errors and HMAC-signed cursors | API tests |
| Observability baseline | JSON logs, request IDs, W3C trace context | System tests |

## Release gates

Do not tag or merge as a stable checkpoint until all gates are green:

1. GitHub Actions runs successfully on the real repository; the current account billing lock must
   be cleared first.
2. PostgreSQL 16 integration tests prove tenant-binding rejection, audit immutability, and
   concurrent refresh locking.
3. Redis 7 integration tests prove a shared counter across limiter instances and successful reset.
4. Python and npm production dependency audits report no high or critical findings.
5. The full Compose stack starts from a clean machine and readiness reaches HTTP 200.
6. An operator runbook documents device-secret capture, credential rotation, signing-key rotation,
   backup/restore testing, log retention, and incident response.
7. OpenTelemetry export and production error reporting are implemented and exercised; current
   trace propagation and JSON logs are only the baseline.

## Local validation evidence

- Ruff lint and format: passed.
- Backend: 29 tests passed; five live-service tests collected and skipped locally.
- Python bytecode compilation: passed.
- SQLite migration upgrade/downgrade/upgrade: passed.
- PostgreSQL offline migration generation: passed.
- Web lint, component test, and production build: passed.
- npm production dependency audit: no vulnerabilities.
- Python dependency audit, live PostgreSQL/Redis tests, Compose startup, and GitHub Actions remain
  external gates for the reasons listed above.

## Validation commands

```bash
./scripts/verify.sh
docker compose up --build
```

In CI, run the migration and integration suite against PostgreSQL 16 and Redis 7:

```bash
cd apps/api
alembic upgrade head
pytest tests/integration -m integration
```

## Next product phase

After every gate above passes, begin Sprint 2: medicine catalog and provenance. Keep imports staged
and reversible, require provenance on canonical records, and prove barcode/brand/generic search
against 1,000 pharmacist-verified SKUs before starting purchasing.
