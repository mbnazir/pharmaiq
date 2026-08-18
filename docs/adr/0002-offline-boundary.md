# ADR 0002: Defer transactional offline sync until core invariants exist

**Status:** Accepted

The desktop shell is included in Phase 1, but local transactional storage and synchronization are deferred. Implementing sync before sales and inventory invariants exist would encode unstable rules and create expensive conflict semantics.
