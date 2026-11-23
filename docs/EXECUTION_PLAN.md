# Execution plan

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
- [ ] Verify current official library docs/versions and create `pyproject.toml` + `uv.lock`.
- [ ] Add CI, pre-commit-equivalent checks, and repository hygiene.

## Phase 1 — P0 vertical slice

- [ ] Typed domain schema for components, ports, connections, junctions, and diagrams.
- [ ] One explicit pattern with typed ports and deterministic composition.
- [ ] Deterministic layout, SVG renderer, PNG raster adapter.
- [ ] One executable question family with independent cross-check.
- [ ] Geometry and answerability validators.
- [ ] CLI: `doctor`, `generate`, `validate`, `inspect`, `evaluate --provider mock`, `report`, `demo`, `self-test`.
- [ ] Negative fixtures for bad port, missing tag, false junction, wrong oracle.
- [ ] Actually inspect rendered SVG/PNG.
- [ ] Commit and push.

## Phase 2 — P1 benchmark factory

- [ ] Expand to 5–8 scoped process patterns.
- [ ] Six question families with balanced positive/negative answers.
- [ ] Layout-invariant and one-relation counterfactual pairs.
- [ ] Canonical deduplication, rejection histogram, stratified splits.
- [ ] Independent SVG geometry parser and PNG QA.
- [ ] Full negative fixture matrix and property/metamorphic tests.
- [ ] Static HTML/JSON/CSV report with explicit MOCK banner.
- [ ] 30+ accepted tasks evidence and human image audit notes.
- [ ] Commit and push.

## Phase 3 — P2 company hardening

- [ ] Optional provider adapters behind `--allow-network`/`--allow-spend`/`--max-usd`.
- [ ] Evaluation cache keyed by content hash; retries/backoff; cost guards.
- [ ] Evaluate pyDEXPI only where it adds concrete DEXPI interop value.
- [ ] GitHub Actions: Ruff, mypy, pytest, offline demo, artifact upload.
- [ ] Security scan for secrets and dependency advisories.
- [ ] Complete docs: README, implementation notes, validation evidence, benchmark protocol, licensing, known limitations.
- [ ] Adversarial self-review using `REVIEW_PROMPT.md`.
- [ ] Commit and push.

## Phase 4 — Final acceptance

- [ ] Run full `CLI_AND_ACCEPTANCE.md` matrix from a clean install.
- [ ] Replay seed 42 twice and seed 43 once; compare semantic/render hashes.
- [ ] Inspect images from every pattern.
- [ ] Record command, exit code, artifact paths, environment.
- [ ] Publish final honest report with untested/unimplemented claims listed.
