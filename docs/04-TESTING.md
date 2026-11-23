# 04 — Testing and verification policy

## Testing principle

Test **observable requirements, invariants and failure modes**, not implementation trivia. Every accepted issue should have a test/evidence plan. Test names should explain behavior. New bugs should gain a regression test that fails before the fix when feasible.

## Test levels

| Level | Purpose | Practices |
|---|---|---|
| Unit | Fast isolated domain behavior | edge cases, parameterization, deterministic fixtures, no network |
| Integration | Contracts with real collaborators | real DB, filesystem, API stub/provider sandbox, migrations, serialization |
| End-to-end | User-visible workflow | run key happy path + critical failure paths with real entrypoints |
| Property/fuzz | Invariants and unexpected inputs | add Hypothesis/fuzzing where parsing/algorithms justify it |
| Performance | Latency/throughput regressions | measure representative workloads, compare baselines |
| Security | trust boundary threats | unauthorized access, path traversal, SQL injection, secret leaks as applicable |

- Prefer fixtures with explicit scope and cleanup; avoid order-dependent tests, shared mutable global fixtures or sleeps. Freeze time / seed RNG in tests when deterministic behavior matters.
- Separate unit vs integration tests if real services or credentials are required. Do not make CI depend on secrets to run basic tests.
- For HTTP behavior, test status, headers, content, authorization, validation, timeout/retry and error behavior; do not prove correctness by mocking the entire code under test.
- For CLI, test exit codes, stdout/stderr, invalid arguments and filesystem effects.
- Use coverage to discover untested critical branches; **no universal 100% demand**. Raising coverage by meaningless assertions is forbidden. Set coverage floors based on project risk and baseline.
- Add test cases to cover boundaries, empty/malformed inputs, duplicate/retry behavior, failure injection, timezones, encodings, concurrency or large inputs *where relevant*.

## Local gates (sample)

```bash
uv sync --locked --dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
uv build
```

Run targeted tests while coding (`uv run pytest tests/test_core.py -q`), then full gates before PR. Run `git diff --check`. CI must repeat required checks in a clean environment with the committed lockfile.

## Test evidence rules

- Report command, environment (when relevant), passed/failed/skipped, and any partial coverage. A zero exit code means only that the command succeeded under its conditions.
- No "tests pass" if the command wasn't run. If the command fails for infrastructure reasons, classify as blocked, attach exact error and remaining uncertainty.
- Never rewrite/delete tests to make a bad implementation appear successful; updating tests is legitimate when acceptance criteria have intentionally changed and the PR explains why.
- Don't ignore warnings or xfails forever. Known failures need linked issues and ownership.

## Done means

Acceptance criteria covered; no new regressions in required gates; nontrivial risks tested or disclosed; tests reproducible locally/CI; docs updated; performance and security assessed where applicable.
