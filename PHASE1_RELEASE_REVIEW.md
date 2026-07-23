# PharmaIQ Phase 1 Release Review

Review date: 2026-07-23
Reviewed package: `PharmaIQ-Phase-2-Identity-Tenancy-v0.2.0.zip`
Hardened checkpoint: `v0.2.1`

## Executive decision

**No-go for a Phase 1/MVP pharmacy release. Conditional go for an engineering-foundation
checkpoint after the external validation gates below pass.**

The previous package was described as a completed Phase 1/Phase 2 foundation, but the product
specification defines Phase 1/MVP as an installable offline pharmacy operating system. The current
code implements identity, tenancy, RBAC, migrations, an API shell, and web/Electron shells. It does
not implement medicine catalog operations, purchasing, batch inventory, POS, payments, returns,
expiry, offline storage/sync, owner reports, or pilot onboarding. Calling this a stable Phase 1
release would be false.

There is also no evidence in the project package that the non-code validation gate has passed:
15–20 real operator interviews, three full workflow observations, five written pilot commitments
with two willing to pay PKR 2,000+, and 1,000 verified medicine SKUs. Simulated interviews are not
market validation.

## Current implementation state

| Area | State | Release assessment |
| --- | --- | --- |
| Repository/API/web/Electron shells | Implemented | Foundation only |
| Tenant, branch, user, role, permission persistence | Implemented | Hardened in v0.2.1 |
| JWT access and rotating refresh tokens | Implemented | Family replay revocation added |
| Tenant isolation | Application-query enforcement only | Database enforcement and broader tests required |
| Audit trail | Auth/user events implemented | Business-event coverage remains |
| Database migrations | Two reversible migrations | Live PostgreSQL execution still required |
| Dependency and CI controls | Locked and audited | CI must run in the real repository |
| Device registration | Missing | Blocks Sprint 1 exit |
| Medicine catalog and 1,000-SKU import | Missing | Blocks Sprint 2 |
| Purchasing and batch inventory | Missing | Blocks Sprint 3 |
| Offline POS and receipt | Missing | Blocks Sprint 4 |
| Payments, shifts, returns | Missing | Blocks Sprint 5 |
| Expiry and supplier returns | Missing | Blocks Sprint 6 |
| Offline sync/conflict tooling | Missing | Blocks Sprint 7 |
| Reports, pilot onboarding, telemetry | Missing | Blocks Sprint 8 |

## Highest-priority gaps resolved in v0.2.1

- Fixed the environment-variable mismatch that prevented documented production mode from activating.
- Added fail-fast rejection of the development signing key, SQLite, wildcard CORS, and non-HTTPS
  origins in production.
- Added JWT issuer/audience validation and mandatory claim validation.
- Denied access and refresh for inactive tenants and inactive user branches.
- Added refresh-token family tracking, row locking, atomic rotation, and descendant revocation on
  replay.
- Prevented malformed Argon2 hashes from causing login HTTP 500 responses.
- Added a minimum password policy for new credentials while preserving login compatibility.
- Added append-only PostgreSQL protection for audit events and emitted audit events for login,
  refresh, logout, and user creation.
- Made readiness fail when migrations are missing or stale.
- Made the API container apply migrations before serving and run as an unprivileged user.
- Removed hard-coded database credentials from Compose and bound database/cache ports to localhost.
- Bounded and ordered the tenant user-list endpoint.
- Replaced floating frontend/Electron versions with exact versions and generated Python/npm locks.
- Upgraded vulnerable framework dependencies and added Python/npm audits to CI.

## Foundation release blockers

Do not tag even the foundation checkpoint until all of these pass:

1. Connect the actual GitHub repository and run CI on a protected pull request.
2. Run the full Docker Compose stack using PostgreSQL 16 and Redis 7.
3. Execute both Alembic migrations against PostgreSQL, verify downgrade/upgrade in a disposable
   database, and prove that `UPDATE` or `DELETE` on `audit_events` is rejected.
4. Add PostgreSQL integration tests for concurrent refresh rotation and tenant isolation.
5. Implement distributed login throttling and abuse telemetry. An in-memory limiter is not
   acceptable because it fails across API workers.
6. Implement device registration, credential rotation/revocation, and device-bound sessions.
7. Enforce tenant integrity below the route layer through tenant-scoped repositories plus database
   constraints or PostgreSQL row-level security.
8. Define signing-key rotation, encrypted backup, restore-test, log retention, and incident
   procedures.

## Concrete development plan

### Gate 0 — real validation before more business modules

Owner: product founder
Exit: 15–20 interviews; at least 10 of 15 confirm the same top-three pains; three observed live
workflows; five written pilot commitments; two pharmacies accept PKR 2,000+; 1,000 verified SKUs.

Prototype only POS, purchase receiving, and expiry workbench. Test them inside pharmacies. Freeze
scope from observed friction, not feature brainstorming.

### Sprint 1 completion — stable platform boundary

- Add `devices`, device credentials, registration/revocation, and device-to-user/branch binding.
- Add Redis-backed login throttling keyed by normalized account plus trusted client IP.
- Introduce tenant-scoped repository interfaces; prohibit unscoped ORM access in business modules.
- Add PostgreSQL test containers to CI and a cross-tenant negative-test matrix.
- Add structured RFC 7807 errors, cursor pagination, and OpenTelemetry/error reporting.
- Exit: one-command startup, live PostgreSQL CI, device flow, security tests, zero critical/high
  defects.

### Sprint 2 — medicine catalog and provenance

- Model medicines, generics, manufacturers, dosage forms, strengths, pack definitions, barcodes,
  price history, and tenant overrides.
- Import CSV/XLSX through staging tables with row-level validation, provenance, approval, and
  rollback; never write imports directly into canonical tables.
- Use PostgreSQL trigram/full-text search and a local SQLite search index.
- Exit: 1,000 verified SKUs; barcode/brand/generic search; global updates preserve tenant overrides.

### Sprint 3 — purchase receiving and append-only inventory

- Implement suppliers, receipts, batch/expiry capture, bonus units, MRP, cost, and atomic posting.
- Store exact base units as integers and money as `NUMERIC`; never use binary floating point.
- Derive balances from append-only stock movements and enforce idempotency on posting.
- Exit: receipt and balanced stock movements commit in one transaction; FEFO and conversion
  property tests pass.

### Sprint 4 — offline POS

- Build keyboard-first sale flow, barcode/search, loose-unit conversion, FEFO selection, payment,
  receipt, and local atomic commit.
- Use SQLite as the checkout system of record with an outbox entry in the same local transaction.
- Exit: offline cash sale under 10 seconds; 95th-percentile local search below 300 ms; no rounding
  drift.

### Sprints 5–7 — controls, expiry, and sync

- Sprint 5: shifts, payments, reconciliation, controlled refunds, reasons, and full business audit.
- Sprint 6: 30/60/90 expiry exposure, quarantine, supplier returns, and credit-note tracking.
- Sprint 7: device sequence, operation UUID, idempotent push/pull, signed catalog deltas, conflict
  workbench, and recovery.
- Exit: repeated sync produces no duplicate financial effect; disconnect/restart/clock-drift tests
  pass.

### Sprints 8–9 — pilot and stabilization

- Owner reports, telemetry, backup/restore, support runbook, printer golden tests, and guided
  onboarding.
- Run five paid or deposit-backed pilots. Require at least 80% of eligible sales in PharmaIQ.
- Exit: 99.5% successful sync operations, median checkout below 10 seconds, fewer than two material
  tickets per branch per week after week two, and no critical/high defects.

## Code recommendations

- Keep the modular monolith. Microservices, Kubernetes, and event streaming are unjustified.
- Put transaction rules in domain services; routes should validate/authorize and delegate.
- Require `tenant_id` in every tenant-owned repository method and include cross-tenant negative
  tests for every module.
- Use `NUMERIC`/Python `Decimal` for money and integer base units for quantities.
- Make posted sales, stock movements, payments, and refunds append-only; correct with compensating
  records.
- Require idempotency keys on every financial write and unique database constraints on operation
  IDs.
- Use an outbox table for cloud side effects; never call external services inside the financial
  transaction.
- Keep AI outside operational mutation until clean pilot data exists.

## Validation commands

Backend:

```bash
python3 -m venv .venv
.venv/bin/pip install -r apps/api/requirements-dev.lock
.venv/bin/ruff check apps/api
.venv/bin/ruff format --check apps/api
PYTHONPATH=apps/api .venv/bin/pytest -q
.venv/bin/pip-audit -r apps/api/requirements.lock
```

Migrations:

```bash
cd apps/api
alembic upgrade head
alembic current
alembic downgrade base
alembic upgrade head
```

Web:

```bash
cd apps/web
npm ci
npm run lint
npm test -- --run
npm run build
npm audit --omit=dev --audit-level=high
```

Full stack:

```bash
cp .env.example .env
# Replace every placeholder secret and make DATABASE_URL match POSTGRES_PASSWORD.
docker compose config
docker compose up --build
```

Then validate health/readiness, bootstrap, login/refresh/replay/logout, cross-tenant denial, user
creation, restart persistence, stale-migration readiness failure, PostgreSQL audit immutability, and
backup restore. The release candidate must be built from the exact commit that passed these checks.

## Verification performed in this review

- Ruff lint and format: passed.
- Backend: 17 tests passed.
- SQLite migration upgrade/downgrade/upgrade: passed.
- PostgreSQL migration SQL generation: passed.
- Bootstrap plus live health/readiness/login/current-user smoke: passed.
- Web lint, one component test, and production build: passed.
- Python production dependency audit: no known vulnerabilities.
- npm production dependency audit: no known vulnerabilities.
- Docker Compose live stack and live PostgreSQL behavior: not run because Docker is unavailable in
  this environment.
