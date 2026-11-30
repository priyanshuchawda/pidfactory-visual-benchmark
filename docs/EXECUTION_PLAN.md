# Execution plan

> Historical execution record. See [current checkpoint and remaining work](handoff/WORK_PLAN.md) and [release matrix](handoff/TEST_RELEASE.md). Checkbox status below is not a current release signoff.

## Guiding constraints

1. Read every spec before editing — completed 2026-11-23.
2. Keep `pidfactory demo --offline` working at every milestone.
3. Separate semantic graph, geometry, rendered image, oracle, model output, and report.
4. Fail with named codes; bounded retries; no silent discard.
5. Deterministic canonical content; no random UUIDs/timestamps in hashes.
6. Commit and push after each verified milestone.

## Phase 0 — Repository and environment foundation

- [x] Read all repository spec files.
- [x] Verify Python, uv, git, gh authentication.
- [x] Create private GitHub remote.
- [x] Add decision record, ignore rules, env template.
- [x] Verify current official library docs/versions and create `pyproject.toml` + `uv.lock`.
- [x] Add CI, pre-commit-equivalent checks, and repository hygiene.

## Phase 1 — P0 vertical slice

- [x] Typed domain schema for components, ports, connections, junctions, and diagrams.
- [x] Six explicit patterns with typed ports and deterministic composition.
- [x] Deterministic layout, SVG renderer, PNG raster adapter.
- [x] Nine executable question families with independent cross-checks.
- [x] Geometry and answerability validators.
- [x] CLI: `doctor`, `generate`, `validate`, `inspect`, `evaluate --provider mock`, `report`, `demo`, `self-test`.
- [x] Negative fixtures for bad port, missing tag, false junction, wrong oracle, etc.
- [ ] Human visual inspection of rendered images — contact sheet prepared; agent could not view images.
- [x] Commit and push.

## Phase 2 — P1 benchmark factory

- [x] Expand to 5–8 scoped process patterns.
- [x] Six or more question families with balanced positive/negative answers.
- [x] Layout-invariant and one-relation counterfactual pairs.
- [x] Canonical deduplication, rejection histogram, diversity report.
- [x] Independent SVG geometry parser and PNG QA.
- [x] Full negative fixture matrix and property/metamorphic tests.
- [x] Static HTML/JSON/CSV report with explicit MOCK banner.
- [x] 30+ accepted tasks evidence; human image audit notes recorded as pending.
- [x] Commit and push.

## Phase 3 — P2 company hardening

- [x] Optional provider gate: `--allow-network`, `--allow-spend`, positive `--max-usd`.
- [ ] Live provider adapters behind the gate — placeholder refuses before network use.
- [ ] Evaluation cache keyed by content hash; retries/backoff; full cost accounting.
- [ ] Evaluate pyDEXPI only where it adds concrete DEXPI interop value — permitted but not adopted.
- [x] GitHub Actions: Ruff, mypy, pytest, offline demo, validation, build.
- [ ] Security scan for secrets and dependency advisories.
- [x] Core docs: README, decisions, execution plan, validation evidence, library notices.
- [ ] Adversarial self-review using `REVIEW_PROMPT.md`.
- [x] Commit and push verified implementation milestone.

## Phase 4 — Final acceptance

- [ ] Run full `CLI_AND_ACCEPTANCE.md` matrix from a clean install.
- [x] Replay seed 42 twice and seed 43 once; compare semantic/render hashes.
- [ ] Inspect images from every pattern — contact sheet exists; human review pending.
- [x] Record command, exit code, artifact paths, environment.
- [x] Publish honest interim report with untested/unimplemented claims listed.

Evidence: `docs/VALIDATION_EVIDENCE.md`.
