# 08 — Configuration, reliability, observability and performance

For operational services (not every small script), deliberately specify:

- **Runtime config:** documented env vars, validation at startup, safe defaults, secrets externally managed; different settings by environment, no production debug mode.
- **Logs:** structured messages with operation and correlation ID; informative levels; avoid secrets/PII and unbounded log volume. Never log full sensitive request bodies.
- **Errors:** distinguish programmer failures, bad user requests, transient dependencies, persistent failures and unauthorized operations; log context without leaking internal detail to clients.
- **Metrics:** latency distributions, throughput, failure rate, dependency health and saturation. Add distributed traces for multi-service requests only when useful.
- **Resilience:** timeouts, budgets, bounded retries/backoff with jitter, idempotency, queues with backpressure, graceful shutdown and startup checks when needed.
- **Data:** schemas, migrations, backup/restore testing, transaction boundaries, retention and cleanup, permission checks and integrity checks.
- **Performance:** document baseline and target, profile before optimization, preserve behavior while optimizing. Use benchmark datasets with representative volume and skew.
- **Cost:** avoid unbounded paid API calls, uncontrolled retries, orphaned cloud resources and runaway processing; estimate recurring costs before deploying.
- **Deploy:** staged rollout/canary if warranted, smoke checks, monitoring and rollback; migrations may be nonreversible, so document forward recovery.

## Bug investigation practice

1. Capture reproducible symptoms and environment, not production secrets.
2. Reproduce with a focused test. Identify the smallest causal defect.
3. Fix without unrelated refactoring. Add negative-path coverage.
4. Verify affected service boundaries; evaluate risk of regression and performance.
5. Document causes and alerts/actions for recurrence where impactful.
