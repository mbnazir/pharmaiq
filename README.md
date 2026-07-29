# PharmaIQ

Offline-first pharmacy operating system for Pakistan. This repository contains the hardened
identity, tenancy, device, and delivery foundation. It is not yet the PharmaIQ Phase 1/MVP product
release.

## Repository layout

- `apps/api` — FastAPI modular monolith
- `apps/web` — React + TypeScript web shell
- `apps/desktop` — Electron shell for the future offline-first client
- `packages` — shared contracts and UI packages
- `docs` — product and engineering decisions
- `.github/workflows` — automated verification

## Local setup

1. Copy `.env.example` to `.env`.
2. Start services with `docker compose up --build`.
3. Open API docs at `http://localhost:8000/docs`.
4. Open the web app at `http://localhost:5173`.

## Verification

```bash
make verify
```

The API test suite uses SQLite and does not require Docker. PostgreSQL remains mandatory for release
validation. The web checks require Node dependencies installed with `npm ci`.

## Foundation capabilities

- Health and readiness endpoints
- Versioned API routing
- Production configuration fail-fast validation
- SQLAlchemy session and base model
- Tenant- and device-bound JWT authentication and RBAC
- Refresh-token rotation with family replay revocation
- Device provisioning, credential rotation, revocation, and session invalidation
- Redis-backed distributed login throttling
- Tenant-scoped repositories and database-enforced device bindings
- RFC 7807 errors and signed cursor pagination
- Append-only PostgreSQL audit-event protection
- Migration-aware readiness and automatic container migrations
- React application shell
- Electron bootstrap
- Reproducible dependency locks, Docker Compose, and CI
- Architecture, standards and ADRs

## Release decision

The code is suitable as a Sprint 1 platform-boundary release candidate, not as a pharmacy pilot.
Catalog, purchasing, batch inventory, POS, offline persistence/sync, expiry, returns, reports,
exported telemetry, operational recovery, and pilot validation remain incomplete. Live
PostgreSQL/Redis validation and dependency audits must pass in CI before this checkpoint is tagged.
See `PHASE1_RELEASE_REVIEW.md` and `SPRINT1_PLATFORM_BOUNDARY.md`.

## Full local verification

```bash
./scripts/verify.sh
```


## Identity and multi-tenancy

The platform boundary adds secure authentication, tenant and branch persistence, RBAC, rotating
refresh tokens, device credentials, tenant-aware administration, request tracing, append-only audit
events, and production configuration safeguards.

Run the migration and create the first tenant:

```bash
cd apps/api
alembic upgrade head
python -m app.seed \
  --tenant-name "Demo Pharmacy" \
  --tenant-slug demo \
  --admin-email admin@demo.pk \
  --password 'replace-with-a-strong-password'
```

See `docs/phase2-authentication-tenancy.md` and import
`api-collections/PharmaIQ-Phase2.postman_collection.json` for API testing.
