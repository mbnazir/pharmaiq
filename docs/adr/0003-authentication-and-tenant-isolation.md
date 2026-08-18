# ADR 0003: JWT authentication with server-side refresh-token rotation

## Status

Accepted

## Context

PharmaIQ needs stateless access-token validation while retaining the ability to revoke long-lived
sessions and detect refresh-token replay. Every authenticated request must be bound to one tenant.

## Decision

Use short-lived HS256 JWT access tokens and rotating JWT refresh tokens. Store only SHA-256 refresh
token digests in the database. Revoke the previous refresh token before issuing a replacement. Group
refresh tokens into families; replay of a rotated token revokes every active descendant in that
family.
Include `user_id`, `tenant_id`, token type, expiry, and a unique token identifier in signed claims.
Resolve the active user using both user and tenant IDs, then enforce permissions through FastAPI
dependencies. Business queries must explicitly filter by the principal tenant.

Passwords are hashed using Argon2. Access tokens are not persisted.

## Consequences

- Access-token validation remains inexpensive.
- Logout and refresh-token replay protection are supported.
- Concurrent refresh rotation requires a row lock and PostgreSQL integration coverage.
- A compromised signing key remains high impact and must be rotated securely.
- Tenant filtering remains an application-layer invariant and must be tested in every new module.
- Asymmetric signing or an external identity provider can replace HS256 later without changing API
  semantics.
