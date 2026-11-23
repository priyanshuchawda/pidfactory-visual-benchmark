# 13 — External APIs, data integrity and compatibility

## Before writing an API integration

Determine the source's authoritative API version, auth mechanism, rate limits, data schema, pagination, timeouts, idempotency and error codes. Write down assumptions and verify with documentation or a small safe request. Prefer officially supported SDKs when they reduce complexity; do not import a large SDK for one trivial request without considering its maintenance cost.

### Request requirements

- Use authenticated, verified HTTPS. Avoid credentials in URL/query params.
- Set connect and read/request timeouts. Limit response size and pagination loops; enforce bounded concurrency.
- Include proper content type, User-Agent, API version, request/correlation identifier where appropriate.
- Validate and encode user-supplied values; carefully handle external URLs and redirects to avoid SSRF.
- For writes, plan duplicate prevention, idempotency keys when the provider supports them, conflicts and retry-safe semantics.

### Response requirements

- Treat response data as untrusted: validate schema, enum values, nullability, sizes, paging cursors and timestamps.
- Handle 2xx variations, auth failures, not-found, bad request, conflicts, rate limits and server faults with distinct actionable errors.
- Avoid retrying permanent 4xx. For 429/5xx/transient errors, use bounded backoff, jitter and `Retry-After` where supplied; never blindly retry non-idempotent writes.
- Do not log tokens or user-private response bodies; redact sensitive fields.

## Persistence and contracts

- Define stable JSON/DB schemas and schema version. Test serialization/deserialization round trips, invalid payloads, old-version migration and index/uniqueness constraints where applicable.
- Document timezone and date precision (prefer UTC internally), units/currency, decimal precision, ordering, missing vs null distinction and identifiers.
- Database migration changes require backwards-compatibility review, backup strategy, safe deployment order and recovery plan. Never delete or rewrite real user data on an agent's initiative.
- Separate DTOs/external schemas from internal domain models so upstream APIs can change without rewriting core algorithms.

## Contract tests

Use recorded or local stub responses without credentials in the repository. Test valid/invalid responses, empty pages, pagination termination, rate limits, timeouts, authorization and duplicate operations. Add live sandbox integration checks only if permitted and scoped to a test account.

## Documentation to update

API schemas, examples, required configuration, errors, quotas, data retention, dependency versions and changelog/migrations. Any public breaking change needs review and an explicit transition strategy.
