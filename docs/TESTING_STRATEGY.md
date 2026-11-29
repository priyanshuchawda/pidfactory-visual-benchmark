# Risk-based testing strategy

Routine changes should run only checks that exercise the changed contract.
The full suite remains available for release checkpoints; it is not a default
per-edit command.

## Test tiers

- **Fast:** `uv run pytest -q -m "not integration and not slow and not research"`
- **Integration:** `uv run pytest -q -m integration`
- **Slow saved-run verification:** `uv run pytest -q -m slow`
- **Release:** `uv run pytest -q --durations=30`
- **Static checks:** `uv run ruff check .` and `uv run ruff format --check .`

The `research` marker is reserved for large benchmark experiments. Those should
usually run through explicit scripts with output artifacts, rather than during
ordinary pytest runs. Add a marker when a test's measured cost or scope warrants
it; do not mark tests merely to hide failures.

## Fixture reuse

`cached_generate_run` generates a deterministic run once per session and
configuration, then copies its saved files to each test's temporary directory.
Each copy gets its own output path and valid manifest hash. Returned task data
is deep-copied because the frozen task models contain mutable nested lists and
dictionaries. Tests that corrupt saved artifacts continue to mutate independent
filesystem copies.

## Evidence status

An owner-reported run completed **157/157 tests in 4,532 seconds**. The local
checkout contains no captured pytest output or machine-readable run record that
binds that result to a source commit, so it is retained as reported evidence,
not as a revision-verified acceptance result. The repository's earlier
`docs/VALIDATION_EVIDENCE.md` records a separate full-suite attempt as
interrupted; the two records must not be conflated. This iteration does not
rerun the full suite to duplicate the report.

Measured checks for this iteration:

- Fast tier: **130 passed, 27 deselected in 98.19 seconds**.
- Focused visual and saved-run regression: **5 passed in 53.13 seconds**.
- Quota, pair-scoring, and report integration: **6 passed in 118.03 seconds**.
- Static checks: Ruff lint, Ruff format, and mypy all passed; individual elapsed
  times were not captured.
- Blind package export from the existing validated M14 run: **25 questions**;
  package contained 27 files and passed neutral-name and text-leakage scans.

The target duration bands in the development plan remain budgets, not measured
guarantees. These focused results do not replace release-time full acceptance.
