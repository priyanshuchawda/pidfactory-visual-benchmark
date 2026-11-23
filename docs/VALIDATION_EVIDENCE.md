# Verification evidence — 2026-11-23

This file records commands actually run in the workspace. Exit codes are from the local PowerShell session. All commands were offline except dependency installation from the locked package index during `uv sync`.

## Environment

| Item | Value |
|---|---|
| OS | Windows 11 (`Windows-11-10.0.26300-SP0`) |
| Python | 3.13.17 |
| uv | 0.13.9 |
| git | 2.56.0.windows.4 |
| gh | 2.105.0, authenticated as `priyanshuchawda` |
| Generator | 0.1.0 |
| Key libraries | cairosvg 2.9.1, networkx 3.7, pillow 13.0.0, pydantic 2.14.4, pyyaml 6.0.4, rich 14.3.4, svgwrite 1.4.3, typer 0.29.2 |
| Networked model calls | none |
| API spend | USD 0.00 |

## Quality gates

| Command | Exit | Result |
|---|---:|---|
| `uv sync --locked --dev` | 0 | Resolved and checked 39 packages |
| `uv run ruff check .` | 0 | All checks passed |
| `uv run ruff format --check .` | 0 | 74 files already formatted |
| `uv run mypy` | 0 | Success, 26 source files |
| `uv run pytest -q` | 0 | 47 passed |
| `uv run pidfactory doctor` | 0 | Cairo PNG smoke OK, offline suitability PASS |
| `uv run pidfactory self-test` | 0 | Seed replay and SVG/PNG render passed for all six patterns |
| `uv run pidfactory --help` | 0 | All documented commands listed |
| `python -m pidfactory --help` | 0 | Module entry point works via integration test |

Test suites are split into `tests/unit`, `tests/property`, `tests/integration`, and `tests/negative`. Negative tests mutate real generated graphs, questions, SVG strings and PNG bytes; they do not merely assert that a mock was called.

## Reproducibility

| Command | Exit | Artifact |
|---|---:|---|
| `uv run pidfactory demo --offline --seed 42 --out runs/demo_42a` | 0 | accepted 12/12 |
| `uv run pidfactory demo --offline --seed 42 --out runs/demo_42b` | 0 | accepted 12/12 |
| `uv run pidfactory demo --offline --seed 43 --out runs/demo_43` | 0 | accepted 12/12 |

| Run | Semantic hash | Render hash | Families |
|---|---|---|---:|
| `demo_42a` | `1b8e138a95dac80b81f3fda558892acf76fa215a667600f8a987ba57fa7c392e` | `a09b5d19c0a729c0bea348966c2eed41471c0ca2fb8b10b2ce3ae3221c6a4076` | 6 |
| `demo_42b` | `1b8e138a95dac80b81f3fda558892acf76fa215a667600f8a987ba57fa7c392e` | `a09b5d19c0a729c0bea348966c2eed41471c0ca2fb8b10b2ce3ae3221c6a4076` | 6 |
| `demo_43` | `1bc257463eb1bac2e6cae19752cc2a50ccf9297fdbccb1d317197c4bb5958769` | `561f0abda8adfebb369259f6a6ba190db832aa879be5c67fc3207d51f5aad906` | 7 |

Same seed reproduced both canonical hashes exactly. The different seed produced different hashes and different family coverage.

## 30-task run and independent validation

| Command | Exit | Result |
|---|---:|---|
| `uv run pidfactory generate --config examples/config.yaml --seed 42 --count 30 --out runs/sample` | 0 | 30 accepted in 31 attempts |
| `uv run pidfactory validate --run runs/sample` | 0 | VALIDATION PASS, 30 tasks checked |
| `uv run pidfactory evaluate --run runs/sample --provider mock --out runs/sample/evaluations/mock` | 0 | label MOCK, scored 12/30, accuracy 0.500 |
| `uv run pidfactory report --run runs/sample` | 0 | `runs/sample/report/index.html` |
| `uv run pidfactory validate --run runs/demo_42a` | 0 | VALIDATION PASS, 12 tasks checked |
| `uv run pidfactory report --run runs/demo_42a` | 0 | `runs/demo_42a/report/index.html` |

`runs/sample/manifest.json` recorded:

- attempts 31, accepted 30, rejected 1 (`near_duplicate`), max attempts 120.
- family counts: branch 5, bypass 1, control 1, count 8, crossing 4, direct 4, instrument 1, path 2, tag 4.
- pattern counts: bypass 6, crossing 5, exchanger_bypass 4, measurement_control 5, split_merge 5, transfer 5.
- diversity: 30 distinct graphs, 6 patterns, 9 question families.
- semantic hash `18587e95b5dc3bd000da6ba3a88cfe934e996f54ce98065cfca664276c0f7056`.
- render hash `8bca94c10b1e4085414294fc2eaccb1feaddc8f8cd4bf92abcaff7bde7ec9183`.
- one layout-invariant pair (`answer_equal: true`, graph hash equal) and one topology counterfactual (`answer_equal: false`, changed edges `L004`, `L005`).

The mock evaluation deliberately produced 5 scoring states. Scored denominator 12/30 is expected: with five deterministic branches, only correct and incorrect count as scored.

## Image audit

A contact sheet containing one generated PNG for each of the six patterns was produced at `docs/evidence/contact_sheet.png` (source script output: `runs/visual_audit/contact_sheet.png`, 2100×960). Automated raster checks confirmed each PNG decodes at 1600×1000, is nonblank, and keeps all label boxes inside the frame. SVG geometry checks confirmed all tags are present, junction/crossing markers match the graph, and process/signal styles are distinguishable.

**Limitation:** the coding agent's image-reading tool reported that this model does not support image input. Therefore no human-equivalent visual legibility sign-off was performed by the agent. The contact sheet is committed for human review; OCR was not used as a substitute. This remains an open acceptance item.

## Defects found and fixed during verification

1. `stage_seed` initially derived its integer from the first eight bytes of the canonical JSON payload, so different stages and sample indices collided. It now derives the seed from the full SHA-256 digest. This was found by a property test and confirmed by seed replay.
2. `MockAdapter` branch 4 emitted a simulated request error with `status="ok"`, causing it to be scored as `invalid_response`. It now sets `status="error"` so request errors are counted separately.
3. Bypass/exchanger waypoints produced undeclared line crossings. Explicit waypoints were added so rendered crossing counts match graph declarations.
4. Counterfactual construction required exactly one non-terminal component on the main route; this was fixed so bypass topology pairs are generated instead of silently skipped.

## Known gaps

- No live provider SDK adapter is bundled; guarded live commands fail before network use.
- No evaluation cache, retries/backoff, or cost estimation beyond the explicit cap guard is implemented.
- Human visual audit and external domain-review coverage are not complete.
- No claim is made about ISO/ISA/DEXPI compliance, industrial safety, or real-plant deployment.

## Milestone 2 — saved-run integrity and honest diversity (2026-11-23)

This section supersedes the earlier validation claims where they conflict. It records work actually executed after the prompt-author review.

### Implemented modules

- `src/pidfactory/oracle_registry.py` — fail-closed registry for all 9 families; typed argument/reference checks, independent reachability cross-check, answer-type/accepted-answer/evidence verification.
- `src/pidfactory/runverifier.py` — verifies **persisted bytes only** first (manifest self-hash, graph/SVG/PNG hashes, SVG structure and endpoint anchors, PNG decode/scale/contrast, oracle recomputation, task integrity, path containment, pair consistency); regeneration is a secondary cross-check. Never modifies submitted inputs.
- `src/pidfactory/diversity.py` — tag-distinct vs typed-topology-distinct counts; WL-4 bucketing confirmed by NetworkX typed `MultiDiGraph` isomorphism.
- `src/pidfactory/render.py` — stable `data-*` IDs for glyph/port/edge/junction/label; `benchmark_clean` (model-facing) and `audit_preview` (diagnostic) profiles; compact legend; no pattern/seed/task/difficulty/oracle/answer text in clean output; neutral crossing marker; no long text inside glyphs.
- CLI: `validate` and `validate_impl` now call `verify_run`; added `analyze-diversity`, `--image-profile`, `--debug-overlays`.

### Commands actually run (all exit 0 unless stated)

| Command | Exit | Result |
|---|---:|---|
| `uv run ruff format .` | 0 | 82 files unchanged/formatted |
| `uv run ruff check .` | 0 | All checks passed |
| `uv run mypy src/pidfactory` | 0 | Success, 29 source files |
| `uv run pytest -q` | 0 | **76 passed** (was 47) |
| `uv run pidfactory doctor` | 0 | Offline suitability PASS |
| `uv run pidfactory self-test` | 0 | All six patterns replay/render |
| `uv run pidfactory generate --seed 42 --count 12 --out runs/milestone2` | 0 | 12/12 accepted in 12 attempts |
| `uv run pidfactory validate --run runs/milestone2` | 0 | 12 tasks + 2 pair variants checked |
| `uv run pidfactory demo --offline --seed 42 --out runs/demo2` | 0 | offline, mock only |
| `uv run pidfactory generate --seed 42 --count 30 --out runs/final` | 0 | 30/30 accepted in 31 attempts |
| `uv run pidfactory validate --run runs/final` | 0 | 30 tasks + 2 pair variants checked |
| `uv run pidfactory analyze-diversity --run runs/final` | 0 | 30 tag-distinct, **6 topology-distinct** |
| `uv run pidfactory evaluate --run runs/final --provider mock --out runs/final/evaluations/mock` | 0 | MOCK, scored 12/30, accuracy 0.500 |
| `uv run pidfactory report --run runs/final` | 0 | `runs/final/report/index.html` |
| `uv run pidfactory generate --seed 42 --count 30 --out runs/replay` | 0 | deterministic replay |
| replay hash comparison | 0 | semantic and render hashes identical to `runs/final` |
| `uv run python scripts/contact_sheet.py --run runs/final --out docs/evidence/contact_sheet.png` | 0 | human-review sheet regenerated |

Artifacts: `runs/final/manifest.json`, `runs/final/tasks.jsonl`, `runs/final/pairs.jsonl`, `runs/final/graphs/`, `runs/final/diagrams/`, `runs/final/pairs/`, `runs/final/validation_report.json`, `runs/final/diversity.json`, `runs/final/evaluations/mock/metrics.json`, `runs/final/report/index.html`, `docs/evidence/contact_sheet.png`.

`runs/final/manifest.json` recorded: semantic hash `18587e95b5dc3bd000da6ba3a88cfe934e996f54ce98065cfca664276c0f7056`; render hash `77490ea9894d4d3d0bf55161e2cb0b957f0593b046a1c3e892e27d352180bc85`; 9 families; 6 patterns; 1 `near_duplicate` rejection.

### Adversarial regressions added

`tests/negative/test_oracle_registry.py` (9 tests) and `tests/negative/test_run_verifier.py` (15 tests) cover: flipped PNG pixel, altered SVG path endpoint, deleted valve glyph, replaced displayed tag, deleted junction marker, changed saved oracle answer, corrupted paired variant, `../` image path, missing artifact, manifest tamper, every unknown/mistyped oracle program, flipped booleans, forged accepted answers, and missing structured IDs. Each asserts a named code from `verify_run`/`validate_oracle`; all pass.

### Key measured finding (pseudoreplication)

With 30 accepted tasks, `tag_distinct_graph_count = 30` but `topology_distinct_graph_count = 6` (class sizes 6/5/5/5/5/4). The earlier claim of "30 distinct graphs" was tag-bearing and **must not** be read as structural diversity. Compositional rewrites to raise the topology count are still open.

### Visual fixes implemented vs still open

Implemented: removed `pattern=...` and all generator metadata from model-facing images; compact full legend on every page; compact safety notice; neutral open-marker crossing in clean profile (no red-X shortcut); no text inside glyph interiors; tags rendered outside glyphs; stable SVG IDs; explicit endpoint validation.

Open: no human-equivalent visual sign-off was possible in this session — the image-reading tool reported that this model does not support image input. The regenerated contact sheet is committed for human inspection; OCR was not used as a substitute. Spacious teaching layout, type-aware routing for rewritten graphs, and signal-line/tag collision review remain unverified visually.

### Evaluation and cost status

**MOCK only.** No provider credentials, no live API requests, USD 0.00 spend, zero real models evaluated. No frontier-model accuracy claim is made.

### Next highest risk

Raise typed topology diversity beyond the six fixed motifs via documented bounded rewrite operators, then validate that rewrites preserve oracle grounding and legibility.

## Milestone M0 — correct typed multigraph topology comparator (2026-11-23)

Reproduced the reported defect directly in this runtime: NetworkX 3.7 calls `edge_match` with `{0: {'kind': 'process_pipe'}}`, so the prior predicate compared `None == None` and reported two graphs with different edge kinds as isomorphic. Added 9 adversarial tests in `tests/unit/test_topology_isomorphism.py` before the fix; 3 failed as expected.

| Command | Exit | Result |
|---|---:|---|
| `uv sync --locked --dev` | 0 | 39 packages checked |
| `uv run ruff check .` / `ruff format --check .` / `mypy src/pidfactory` | 0 | clean, 29 source files |
| `uv run pytest -q` | 0 | **85 passed** (76 + 9 new) |
| `uv run pidfactory generate --seed 42 --count 30 --out runs/next_30` | 0 | 30 accepted in 31 attempts |
| `uv run pidfactory validate --run runs/next_30` | 0 | 30 tasks + 2 pair variants |
| `uv run pidfactory analyze-diversity --run runs/next_30` | 0 | 30 tag-distinct, **6 topology-distinct** (unchanged) |

The corrected comparator keeps 6 classes (sizes 6/5/5/5/5/4) because the six seed motifs genuinely differ. The old comparator was nevertheless invalid: it could not distinguish a pipe from a signal edge. `runs/next_30/manifest.json` and `diversity.json` now store per-class representative and member task IDs. See ADR-008 for the documented structural semantics.
