# PharmaIQ Foundation Hardening Verification

Verification completed on 2026-07-23.

## Backend

- `ruff format --check apps/api`: passed.
- `ruff check apps/api`: passed.
- `PYTHONPATH=apps/api pytest -q`: 17 tests passed.
- Python bytecode compilation: passed.
- Production Python dependency audit: no known vulnerabilities.

Coverage includes health/readiness, tenant-header validation, login, current-user lookup, refresh-token
rotation, token-family replay revocation, logout revocation, disabled-tenant rejection, malformed hash
handling, production configuration rejection, tenant mismatch rejection, user audit events, and
rejection of a foreign-tenant role during user creation.

## Database lifecycle

- Alembic `upgrade head` against a fresh SQLite database: passed.
- Alembic `downgrade base` and second `upgrade head`: passed.
- PostgreSQL offline SQL generation, including append-only audit trigger: passed.
- First tenant/branch/administrator bootstrap command: passed.
- Live Uvicorn health, readiness, login, and current-user smoke test: passed.

## Frontend

- `npm ci`: passed.
- ESLint: passed.
- Vitest: 1 test passed.
- TypeScript and Vite production build: passed.
- Production npm dependency audit: no known vulnerabilities.

## Notes

Docker is unavailable in this execution environment. The full Compose stack and live PostgreSQL
trigger behavior must pass on the target workstation or CI before tagging a release. This package is
not an MVP/pilot release; see `PHASE1_RELEASE_REVIEW.md`.
