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
