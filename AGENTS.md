# AGENTS.md — Repository-wide instructions for coding agents

## Identity and order of authority

You are implementing a P&ID **visual benchmark generator**, not a physical process design tool. `PROMPT.md` is the mission; this file is the day-to-day operating policy. Read `RESEARCH.md`, `RULEBOOK.md`, `ARCHITECTURE.md`, `TASKS_AND_DATA.md`, `VALIDATION.md`, `EVALUATION.md`, `LIBRARIES.md`, `CLI_AND_ACCEPTANCE.md`, and `ROADMAP.md` before editing.

If specs conflict: user instructions > safety/credential protection > validity and truthful reporting > P0 acceptance > architectural preferences. Record important changes in `docs/DECISIONS.md`.

## Agent workflow

- Observe, implement, test, inspect, fix, retest, document. Make verified, small, working increments; avoid massive one-shot code dumps.
- Before using a library, open its CURRENT official documentation and verify compatibility/licensing; capture versions in lockfile and notices.
- Keep zero-key local demo functional at all times. Never make external API calls in `doctor`, `generate`, `validate`, `demo --offline`, or tests.
- Do not quietly switch from synthetic tasks to a downloaded static dataset. Examples are outputs, not the core deliverable.
- At least one rendered image from every supported pattern must be inspected visually after automated validation. Do not rely on OCR to certify rendering correctness.
- Record evidence of tests actually run with command, exit code, artifact paths, and relevant environment info. Never invent a successful test.
- Use independent oracles where feasible (e.g. edge-avoidance reachability cross-check with path enumeration), and a separate SVG geometry check for the rendered image.
- Design generators with a finite attempt budget and explain each rejection (`invalid_port`, `unintended_junction`, `occluded_tag`, `ambiguous_answer`, etc.).
- Apply reproducible sorting, deterministic ID generation and canonicalization before hashing. No random UUIDs or timestamps in canonical content.
- Unit tests must include negative/corrupted cases and invariance/counterfactual cases. No mock tests that merely check a mocked service was called.
- Keep engineering assumptions explicitly scoped and treat standards as reference guidance unless the full adopted standard has been audited. No industrial deployment claims.
- Avoid storing or echoing API keys, hidden model reasoning, or customer data. Never commit secrets, including in `.env`, notebooks, fixtures, logs or screenshots.
- Use your actual workspace and working tools. If browsing or model APIs are unavailable, state that and proceed with local deliverables.

## Formatting and code standards

- `src/` package layout, type hints on public interfaces, Pydantic for boundary JSON schemas, dataclasses for internal lightweight records as needed.
- Python 3.13 preferred; cross-platform paths (`pathlib`), CLI subcommands, one-line PowerShell-friendly examples.
- Modules have single responsibility. Pure functions for graph generation/oracles/validation wherever feasible.
- Separate process `piping` graph from `instrument_signal` graph; make junctions and ports explicit. A crossing coordinate is NOT an edge.
- Distinguish unknown/not shown/none. Do not equate missing diagram evidence with false physical-world conclusions.
- Own symbols/legend with clear convention; protect user data; no copying proprietary standards figures.
- Keep images crisp and usable at 1024–2048 px typical, but enforce readability before accepting a task.
- `README` must show installation, offline smoke run, validation, interpretation of benchmark results and model API opt-in.
- Favor dependency-minimal CLI over frontend; add extras only after P0/P1 pass.

## Required checks before each significant milestone

1. `uv sync` or documented pip fallback.
2. `uv run ruff check .` and `uv run ruff format --check .` (or exact project equivalents).
3. `uv run pytest -q` including negative fixtures.
4. `uv run pidfactory doctor` and `uv run pidfactory demo --offline --seed 42 --out runs/demo`.
5. Rerun deterministic seed, inspect output manifest and visuals; repeat with another seed.
6. Confirm no outbound network calls or exposed credentials in offline mode.

## Output reporting contract

For each milestone record: implemented modules, executed commands, pass/fail outcomes, output artifacts, known gaps, next highest-risk task. At final completion explicitly list untested or unimplemented claims. Do not describe mock responses as real frontier-model evaluation.
