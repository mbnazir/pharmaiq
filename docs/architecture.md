# Architecture

PharmaIQ begins as a modular monolith. Domain modules communicate through explicit service interfaces and share one deployment unit. The design avoids premature microservices while preserving module boundaries.

## Runtime

- FastAPI API with versioned REST endpoints
- PostgreSQL system of record
- Redis reserved for cache, locks and jobs
- React web client
- Electron desktop shell; SQLite and synchronization arrive in the offline milestone

## Invariants

1. Tenant-owned data always carries `tenant_id`.
2. Posted commercial transactions are immutable; corrections use compensating entries.
3. Inventory is derived from append-only stock movements, not blind quantity overwrites.
4. Monetary values use fixed precision, never floating point.
5. AI cannot mutate operational records without explicit approval.
