# AGENTS.md — Repository-wide instructions for coding agents

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

## Identity and order of authority

You are implementing a P&ID **visual benchmark generator**, not a physical process design tool. `PROMPT.md` is the mission; this file is the day-to-day operating policy. Read `RESEARCH.md`, `RULEBOOK.md`, `ARCHITECTURE.md`, `TASKS_AND_DATA.md`, `VALIDATION.md`, `EVALUATION.md`, `LIBRARIES.md`, `CLI_AND_ACCEPTANCE.md`, and `ROADMAP.md` before editing.

If specs conflict: user instructions > safety/credential protection > validity and truthful reporting > P0 acceptance > architectural preferences. Record important changes in `docs/DECISIONS.md`.

## Current handoff and platform contract

Read [docs/handoff/README.md](docs/handoff/README.md) and [WORK_PLAN](docs/handoff/WORK_PLAN.md) first for current status. Resolve the current branch HEAD and consult the current tracker before choosing work. Historical checkpoints are not the active branch state. Do only the next authorized task. Current source and the handoff's current-state/test guidance take precedence over historical plans; preserve technical validity requirements.

- Protect historical evidence and existing Windows launchers. For Fedora, Arch, Linux, macOS or other hardware, add new platform-specific files, configs and reports, do not replace existing files or global defaults. Shared portability fixes require explicit justification, approval and regression evidence. See [platform policy](docs/handoff/PLATFORMS.md).
- Keep runs, weights and credentials outside tracked source; use fresh output directories. Ignored historical runs are not guaranteed in a clone. Require exact hashes before replay; never substitute a regenerated dataset for a frozen one.
- Do not merge/publish/force-push/delete/reset or change system configuration without owner authorization. Work in a dedicated branch/worktree and preserve human changes. No paid API calls authorized. Use separate isolated environments for optional inference dependencies.
- Distinguish model/backend probe, actual inference, scoring success, review and final acceptance. Keep mock, local, question-only, graph diagnostic and changed configurations labeled separately. Never expose keys/answers/oracles to image or question-only provider. Follow [evaluation runbook](docs/handoff/EVALUATION_RUNBOOK.md) and [evidence protocol](docs/handoff/EVIDENCE.md).

## Agent workflow

- Observe, implement, test, inspect, fix, retest, document. Make verified, small, working increments; avoid massive one-shot code dumps.
- Before using a library, open its CURRENT official documentation and verify compatibility/licensing; capture versions in lockfile and notices.
- Keep zero-key local demo functional at all times. Never make external API calls in `doctor`, `generate`, `validate`, `demo --offline`, or tests.
- Do not quietly switch from synthetic tasks to a downloaded static dataset. Examples are outputs, not the core deliverable.
- For visual changes inspect representative affected native images after automated validation; at release inspect every supported pattern/profile. Do not rely on OCR to certify rendering correctness.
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

## Risk-based verification (current policy)

Use [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md) and [handoff test/release matrix](docs/handoff/TEST_RELEASE.md). Do not run full pytest or regenerate datasets after every edit.

1. Use locked dependencies (`uv sync --locked --dev`); don't update the lock merely to install.
2. For code changes run relevant Ruff, mypy, and focused positive/negative tests of changed contracts. Run fast tier at meaningful checkpoints: `uv run pytest -q -m "not integration and not slow and not research"`.
3. Run minimal offline integration when CLI/pipeline contracts change. Inspect native PNGs when visual behavior changes. Avoid expensive redundant renders; use graph-only checks for grammar iteration.
4. Docs-only changes need diff/link/command/status checks, not full tests or inference.
5. Full pytest, clean-install, deterministic multi-seed replay, visual/domain review and release CLI gates are explicit release acceptance, not routine per-edit work. Preserve all gates and never claim unrun checks.
6. No paid or external inference in offline commands/tests; respect memory/time/disk guards.

## Output reporting contract

For each milestone record: implemented modules, executed commands, pass/fail outcomes, output artifacts, known gaps, next highest-risk task. At final completion explicitly list untested or unimplemented claims. Do not describe mock responses as real frontier-model evaluation.
