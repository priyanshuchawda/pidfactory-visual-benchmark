# 03 — Architecture, design and data boundaries

## Architecture rule: earn complexity

Start with a **single deployable package** unless requirements demonstrably need services. A small CLI does not need domain-driven microservices, message queues or 12 layers. Keep top-level directory layout boring:

```text
src/<package>/
    __init__.py
    domain/        # business rules, independent of external systems (when needed)
    services/      # orchestration/use cases (when needed)
    adapters/      # database/API/filesystem integrations (when needed)
    cli.py         # entry point, only if there is a CLI
 tests/
    unit/
    integration/
```

Do not make empty folders solely to match this example. A simple `src/<package>/core.py` plus tests is fine. Choose modular boundaries by capability and cohesive behavior, not by framework artifact names.

## Key design decisions

1. **Boundaries:** keep parsing/validation at entry points and side effects at edges; isolate external API/database calls for determinism and testability.
2. **Contracts:** explicitly define input/output schemas, error semantics, units, data ownership, idempotency and backward compatibility.
3. **Reliability:** timeouts for external I/O, bounded retries with exponential backoff/jitter for transient *idempotent* operations, caps on concurrency/memory, and no silent data loss.
4. **Persistence:** migrations reversible or forward-recoverable; transactions for multi-step writes; indexes backed by query evidence; safe schema evolution; backups before destructive operations.
5. **Concurrency:** articulate shared state, locking, ordering, thread/async safety; prefer no shared mutable state.
6. **Performance:** profile before optimization; optimize relevant bottlenecks, use streaming for large data, benchmark under representative workloads, document complexity when material.
7. **Privacy:** minimum necessary data collection and retention; isolate credentials; redact sensitive logs; document threats and trust boundaries.
8. **External dependencies:** set network timeouts, retries/circuit-breakers only where they solve known problems; fail closed for auth/security and make errors actionable.
9. **Deployment:** config via environment, reproducible builds, health/readiness when applicable, graceful shutdown, rollback and migrations.

## Changes with elevated review

Architecture changes, persisted-data migrations, authentication/authorization modifications, payment or sensitive-data handling, infrastructure cost, third-party data transmission, public API changes, or bulk deletion need an ADR and approval before implementation. Use `docs/ADR.template.md`.

## Design anti-pattern test

For every new abstraction, service, class or dependency, answer: "What existing complexity does this remove today?" If you can't answer, don't add it. Make interfaces easy to mock at boundaries, not an excuse to mock everything.
