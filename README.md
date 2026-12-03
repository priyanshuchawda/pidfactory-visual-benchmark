# PIDFactory

Deterministic, graph-grounded P&ID **visual benchmark generator** for synthetic visual-reasoning evaluation. Generation, validation, mock scoring and reporting run locally without API keys or network access.

> **Safety:** These are original synthetic schematics for benchmarking. They are **not** engineering designs and make no claim of industrial safety, standards certification, or operational validity.

## Current research status — 2026-12-04

The local branch `codex/industrial-cad-final-sprint` is based on [`de7a1b4`](https://github.com/priyanshuchawda/pidfactory-visual-benchmark/commit/de7a1b45ad1fd8208d89c87db203cb7478ada80f) and has uncommitted generator/evaluation changes. PIDFactory retains the validated 96-task **foundational development** dataset, a separate 63-request **advanced diagnostic candidate**, and an opt-in port-aware industrial-style profile. On the frozen 64-request primary package, Qwen3-VL-2B-Instruct scored 40/64 semantically (62.5%), InternVL3.5-8B 47/64 (73.4%), SmolVLM2-2.2B 27/64 (42.2%), Gemma 4 E2B-it 32/64 (50.0%), and Gemma 4 E4B-it 47/64 (73.4%). These are descriptive pilot results with small capability cells and a topology-overlapping holdout, not stable rankings. The advanced candidate has no new model results, and independent human review remains pending. Its masked cases are development-only, and its source archives used different protocols.

- [Current implementation tracker](docs/handoff/FINAL_IMPLEMENTATION_TRACKER.md) records completed work, acceptance evidence and open release gates.
- [Industrial dense v1 M1 evidence](docs/evidence/industrial_dense_v1_m1/README.md): three standard-CLI generated 24-component process sheets, with port-aware route/instrument questions and saved-byte validation. The run accepted 3 in 17 attempts; all examples share one typed topology class. They have no new AI responses.
- [96-task dataset and validation evidence](docs/evidence/research_v4_common_development_20261203/README.md): nine question-operation families, 96 semantic graph instances, 45 typed topology classes, and five answer-preserving layout variants. Saved-byte validation passed; broader shortcut coverage remains incomplete.
- [63-request advanced diagnostic candidate](docs/evidence/advanced_diagnostic_v1/README.md): 16 matched direction pairs, signal-assignment states, capability-pilot tasks, a larger witness graph, and three certified masked-evidence cases. This is prepared data, not model evaluation.
- [Saved-SVG reconstruction audit](docs/evidence/research_v4_svg_reconstruction_audit_v1/README.md): exact typed-relationship reconstruction on 61/96 saved SVGs. It does not parse PNG pixels or independently recompute question answers; incomplete records remain unsupported.
- [Compact-arrow rerender probe](docs/evidence/svg_compact_arrow_repair_probe_v1/README.md): after adding arrowheads to short inline spans, 10/11 previously incomplete instrument/control cases reconstruct exactly from fresh SVGs; one label-association case remains ambiguous. Historical PNGs were not changed.
- [Offline research studio instructions](docs/RESEARCH_STUDIO.md): build a local evidence browser for the advanced candidate and historical aggregates. It includes local reference answers and must not be distributed as a blinded or model-facing package.
- [Blinded review package](docs/evidence/human_review_common_development_v1/README.md): 101 answer-free items are prepared. No human responses have been collected.
- Historical model evaluations cover six configurations and 432 requests on a small four-family dataset ([comparison report](docs/evidence/model_comparison_dev_v4/README.md)). These historical results are not results on the new 96-task dataset.
- GitHub Actions run [47090744562](https://github.com/priyanshuchawda/pidfactory-visual-benchmark/actions/runs/47090744562) passed on the previous `14e4729` checkpoint. The local full suite passes 375 tests in 386.80 seconds on `f747ac2`; Ruff, formatting, mypy and package build also pass. Remote CI for this newer checkpoint is pending.

This snapshot does not claim release readiness. Current gaps include broader shortcut audits, independent branching PNG verification, a common adapter for the advanced request schema, evaluation of the advanced request set, independent human review, and a complete research studio. See the [handoff index](docs/handoff/README.md), [final implementation tracker](docs/handoff/FINAL_IMPLEMENTATION_TRACKER.md), [studio instructions](docs/RESEARCH_STUDIO.md), [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [current work plan](docs/handoff/WORK_PLAN.md), [repository map](docs/handoff/REPOSITORY_MAP.md), [platform guide](docs/handoff/PLATFORMS.md), [model evaluation runbook](docs/handoff/EVALUATION_RUNBOOK.md), [testing and release gates](docs/handoff/TEST_RELEASE.md), and [evidence protocol](docs/handoff/EVIDENCE.md).

### Current evaluation handoff

The generator is frozen for the current evaluation transition. A balanced
[64-request primary package](docs/evidence/final_evaluation_v1/README.md) is
prepared, with a separate 63-request advanced diagnostic candidate, 11 paired
CAD appearance controls, and one new industrial-CAD probe. Qwen3-VL-2B-Instruct
completed all 64 primary requests at 40/64 semantically correct (62.5%);
InternVL3.5-8B completed on Kaggle GPUs at 47/64 (73.4%), SmolVLM2-2.2B at
27/64 (42.2%), Gemma 4 E2B-it at 32/64 (50.0%), and Gemma 4 E4B-it at 47/64
(73.4%). Results, capability-level scores
and limitations are in the
[five-model comparison](docs/evidence/final_evaluation_v1/multi_model_primary64_comparison.md).
See the [run log](docs/evidence/FINAL_EVALUATION_RUN_LOG.md) for the pinned
revision, runtime protocol, request hash, raw-response location and scoring
command. The final package's contact sheets and actual diagrams are linked in
the handoff. Historical six-model results remain separate from new-set
evaluation.

## Start here — contributors and AI agents

The rest of this README documents the core CLI and its legacy benchmark behavior. It should not be read as evidence that every newer research capability is integrated into the standard CLI. Older M19 checkpoint descriptions below are historical; consult the tracker for current status.

Windows is the original measured environment. Fedora, Arch and other platforms should add separate OS-specific launchers/configuration and reports; preserve the existing Windows workflows and historical data. Python 3.13 and uv are the shared baseline. The source run under ignored `runs/` is not guaranteed to exist in a clone; retrieve exact historical artifacts from the owner before reproducing frozen experiments. The current package metadata declares a proprietary license; publication requires owner approval.

## Quick start (Windows PowerShell)

Verified with Python 3.13.17, uv 0.13.9, Windows 11, and the versions in `uv.lock`:

```powershell
py -3.13 --version
uv python install 3.13
uv sync --locked --dev
uv run pidfactory --help
uv run pidfactory doctor
uv run pidfactory demo --offline --seed 42 --out runs/demo
uv run pidfactory validate --run runs/demo
uv run pidfactory evaluate --run runs/demo --provider mock --out runs/demo/evaluations/mock
uv run pidfactory report --run runs/demo
uv run pytest -q -m "not integration and not slow and not research"
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

`python -m pidfactory ...` is equivalent to `pidfactory ...` after `uv sync`.

## What the demo produces

```text
runs/demo/
  manifest.json                 counts, diversity, canonical hashes, environment
  tasks.jsonl                   one JSON object per benchmark task
  graphs/*.json                 persisted semantic graphs for independent re-validation
  diagrams/*.svg, *.png         rendered source and evaluation images
  pairs/*.svg, *.png, *.json    layout-invariant and topology-counterfactual variants
  validations/*.json            per-task four-layer validation reports
  validation_report.json        result of the independent `validate` command
  evaluations/mock/             responses.jsonl, failures.jsonl, metrics.json, metrics.csv
  report/index.html             local static report with a MOCK DATA banner
```

## Industrial-style synthetic diagrams

The opt-in `industrial_dense_v1` profile constructs functional process regions
instead of padding a serial/parallel tree. It currently composes a separation
column and vessels, a two-circuit heat exchanger with a process bypass, parallel
pumps, valves, and three measurement/control chains. Schema v2 keeps distinct
equipment ports and explicit internal circuit transitions; its route oracle
traverses port-level process connections and cannot jump between independent
exchanger circuits.

Generate and validate a small regional network:

```bash
uv run pidfactory generate --config examples/industrial_dense_v1.yaml --count 3 --out runs/industrial-dense
uv run pidfactory validate --run runs/industrial-dense
```

The [M1 archive](docs/evidence/industrial_dense_v1_m1/README.md) contains three
actual saved PNG/SVG diagrams and their graph-derived questions. This profile is
an initial supported layout: three-pump variants are not yet accepted reliably,
and generation yield/compactness still need improvement. Symbols are original
synthetic graphics, not standards-conforming or operational plant designs.

Run `generate` for a larger, reproducible run:

```powershell
uv run pidfactory generate --config examples/config.yaml --seed 42 --count 30 --out runs/sample
uv run pidfactory validate --run runs/sample
uv run pidfactory report --run runs/sample
```

## Commands

| Command | Purpose |
|---|---|
| `pidfactory doctor` | Inspect Python, libraries, Cairo PNG smoke test, fonts; no network calls |
| `pidfactory generate --config ... --seed ... --count ... --out ...` | Generate and validate a run with a finite attempt budget; `--image-profile benchmark_clean\|audit_preview`, `--debug-overlays`, `--rewrite-steps-min/max`, `--max-components`, `--rewrite-operators`, `--balance-families` and `--fixed-motifs` are available |
| `pidfactory validate --run ...` | Verify the **saved bytes** of graphs, SVG, PNG, tasks, pairs and provenance; never substitutes regenerated files |
| `pidfactory analyze-diversity --run ...` | Report tag-distinct vs typed-topology-distinct graph counts, class sizes, structural distributions and hard-negative pairs |
| `pidfactory screen-shortcuts --run ...` | Screen all scored tasks (main plus pair variants) for answer/identifier leakage and trivial no-image baselines |
| `pidfactory review-pack --run ...` | Build a contact sheet, exact Q/A JSON/CSV, evidence overlays and objective pixel measurements with **HUMAN_SIGNOFF: PENDING** |
| `pidfactory blind-review-export --run ... --out ... --mapping ... --seed 42` | Export a neutral image-and-question package; keep the separate owner mapping private |
| `pidfactory inspect --run ... --task <id>` | Print task provenance, oracle program and pair summary |
| `pidfactory evaluate --run ... --provider mock --out ...` | Deterministic fake responses through the real scoring pipeline |
| `pidfactory report --run ...` | Build local HTML/JSON/CSV report and example gallery |
| `pidfactory demo --offline --seed ... --out ...` | Generate → validate → mock-evaluate → report end to end |
| `pidfactory self-test` | Replay every pattern, render SVG/PNG and check determinism |

Structured failures are printed as JSON with a stable `error.code` and a nonzero exit code. Important codes include `attempt_budget_exhausted`, `validation_failed`, `live_provider_not_permitted`, and `budget_exceeded`.

## Benchmark design

- Six legacy synthetic pattern families: transfer, split/merge, bypass, measurement/control, exchanger bypass, and explicit line crossing.
- Typed semantic graph with separate process, measurement and signal edge classes. A crossing coordinate is **not** a junction.
- Industrial scope is deliberately limited: see [engineering reference and gaps](docs/ENGINEERING_REFERENCE.md) and the [machine-readable rule registry](docs/RULE_TRACEABILITY.json). Current motifs use simplified project-owned symbols; they are not DEXPI exports or ISO/ISA-conforming engineering drawings.
- Grammar expansion is opt-in: `legacy_v1` preserves the original six motifs and five operators; `expanded_v2` includes multi-stage and asymmetric parallel-equipment graphs, a six-route dense process-sheet pattern, a stage-insertion rewrite, and additional route questions. See [M18 grammar expansion](docs/GRAMMAR_EXPANSION.md) and the [generated dense-sheet example](docs/evidence/dense_process_sheet_cli_v1/README.md).
- Project-owned simplified symbols and legend; no proprietary standards figures are copied.
- Nine executable question families with graph-derived answers: count, tag, direct connection, path/reachability, bypass, branch, instrument, control, and crossing.
- Four validation layers: semantic graph, SVG geometry + raster QA, fail-closed oracle recomputation, and task/leakage integrity. `validate` checks the actual persisted files and pairs before any regeneration cross-check.
- Canonical hashing excludes timestamps and run paths. The same seed/config/code/graphics stack reproduces semantic, render and task hashes.
- Two rendering profiles: `benchmark_clean` (model-facing; compact legend, no pattern/seed/task/answer metadata) and `audit_preview` (diagnostics only).
- Diversity is reported honestly: `tag_distinct_graph_count` (tag-bearing graph hashes) is **not** the same as `topology_distinct_graph_count` (typed-isomorphism classes). The 30-task baseline had 30 tag-distinct but only 6 topology-distinct graphs; the bounded rewrite grammar raises that to 30 vs 16 at seed 42.
- The default `legacy_v1` profile keeps the original six seed motifs and five typed rewrite operators. Opt-in `expanded_v2` includes additional multi-stage, parallel, instrumentation and dense-sheet motifs plus a typed equipment-stage rewrite. Every attempt records preconditions, assumptions, hash-chained provenance and rejection reasons; `--fixed-motifs` reproduces the legacy motifs.
- To generate a dense, multi-train sheet from the standard CLI, use `uv run pidfactory generate --config examples/dense_process_sheet.yaml --out runs/dense-process-sheet` and then `uv run pidfactory validate --run runs/dense-process-sheet`. The generator constructs a typed graph with process alternatives and instrument chains, renders it, and computes the question answer from the graph; it does not place decorative symbols onto a mock background. See the saved [PNG, question and validation evidence](docs/evidence/dense_process_sheet_cli_v1/README.md).
- Graph and drawing complexity is computed from the final graph/geometry and saved with each task. The 30-task seed-42 run contains 12 hard and 18 moderate diagrams.
- Placement is topology-aware (process hubs placed first, collision-free lanes). Routing tries four deterministic layouts with adaptive port stubs, obstacle-aware orthogonal candidates and a bounded A* fallback; any graph whose every variant still has a visual violation is rejected as `layout_infeasible`. Accepted tasks persist routing/retry diagnostics in the manifest.
- Saved SVG bytes are classified for visual quality with typed codes. Authorized port contacts and declared, visibly marked crossings are exempt; everything else is fatal. `visual_quality.json`, generation, `validate` and `verify_run` share the classifier. Crossing markers are matched by position, not ID, because stable declaration IDs are remapped after layout probing.
- `validate` recomputes declared family/count/diversity/family-quota fields from saved artifacts and checks rewrite-history integrity, not just file hashes.
- `--balance-families` schedules an equal integer target per question family (recommended for benchmark runs; default off so earlier runs stay reproducible). Bounded miss retries are large enough to fill late deficits within the overall attempt cap.
- `difficulty` factors are a **structural proxy** from the synthetic graph and question demands. Layout variant status is never used as a difficulty factor, so a mirrored drawing cannot manufacture a harder task.
- No-image shortcut screening checks answer text leakage, identifier leakage, missing visual-evidence declarations and trivial majority baselines. Passing is necessary but not sufficient to prove a task needs the image.
- `review-pack` supplies a Pillow contact sheet, per-image raster measurements, audit-only evidence overlays, `audit_questions.json` / `audit_questions.csv` with exact questions and reference answers, and a manual rubric. It is objective preparation evidence only: **human visual sign-off remains pending**.
- `blind-review-export` writes opaque pseudonymous review IDs, neutral PNG filenames, question rows and reviewer instructions. Each row includes the delivered PNG hash; a separate owner mapping links it to the source PNG hash and task. Keep the owner mapping private. The deterministic IDs are not a cryptographic confidentiality guarantee. Earlier inspection of answer-bearing pair cards means no review completed by that same reviewer counts as a blind result.
- Routine pytest command above excludes marked integration and slow saved-run checks. The manual GitHub Actions “Release verification” workflow retains the full suite and release CLI checks; it is not the default per-edit test.
- The refreshed M10-M14 review material is collected in `docs/evidence/visual_repair_bundle/`: refreshed model-facing PNGs, exact Q/A exports, before/after comparison sheets, pair cards, and the original answer-withheld review package.
- Layout-invariant pairs mirror the drawing while preserving the answer; topology counterfactuals remove one bypass branch and flip the answer (they now also work on operator-generated bypasses). Both pair members are scored by `evaluate` under a shared answer-key contract.

## Interpreting evaluation results

`evaluate --provider mock` produces **fake deterministic responses**, not model results. `metrics.json` reports:

- `label`: always `MOCK` for this adapter.
- `model`: `mock/deterministic-v1`.
- `denominators.scored`: correct + incorrect only.
- `denominators.attempted`: completed model responses, including abstentions and invalid responses but excluding request errors and unscorable inputs.
- `denominators.excluded`: tasks outside scored accuracy (abstentions, invalid responses, request errors and unscorable inputs).
- `accuracy_scored`: correct / scored, or `null` when nothing is scored.
- `accuracy_attempted`: correct / attempted, counting abstentions and invalid responses as not correct.
- `state_counts`: correct, incorrect, abstain, invalid_response, request_error, unscorable.
- `real_models_evaluated`: `0`, with the explicit statement `No real multimodal models were evaluated in this run.`
- `pairs`: first-class paired scoring (`pair_scores.jsonl`, `pair_responses.jsonl`, `pair_metrics.json`). For each pair the base response is reused from the main evaluation and the variant is scored once; `expected_relation` is `equal` for layout pairs and `different` for topology counterfactuals. `relation_accuracy` checks that contract independently of `both_correct`, and `strict_pair_accuracy` requires both correct answers plus the right relation.

The mock answer pattern is deterministic by task index: correct, wrong, abstain, malformed, simulated request error, then repeat. It exists to exercise every scoring branch and to prove that wrong, abstain, invalid and error responses are separated from correct answers. These are mock pair results, not model measurements.

Do not interpret mock accuracy as a measurement of any VLM.

## Report contents

`pidfactory report --run <dir>` writes a static `report/index.html` plus `summary.json` and `tasks.csv`. It shows run and saved-run-validation status, tag-vs-topology diversity, the per-family quota table, rejection reasons, provider-labeled evaluation metrics, per-pair contract results, an example gallery, and an explicit **Untested / unimplemented claims** list. Machine-readable summaries include `family_quota`, `pair_metrics`, `saved_run_validation_ok` and `untested_or_unimplemented_claims`.

## Optional local VLM evaluation

PIDFactory supports an opt-in local llama.cpp server adapter. It sends only validated PNG bytes, the question, a scalar JSON response schema and sampling settings to a loopback server. Model weights and the vision projector stay on the machine; the adapter starts llama-server in offline mode and binds to `127.0.0.1`.

After installing llama.cpp with a multimodal backend and downloading compatible model and projector files outside the repository, run:

```powershell
uv run pidfactory evaluate --run runs/sample --provider local `
  --model Qwen/Qwen3-VL-2B-Instruct-GGUF `
  --model-revision 52d6c8ffea26cc873ac5ad116f8631268d7eb503 `
  --model-license Apache-2.0 `
  --weight-quantization Q4_K_M --projector-quantization Q8_0 `
  --model-file $env:PIDFACTORY_MODEL --mmproj $env:PIDFACTORY_MMPROJ `
  --llama-server llama-server --gpu-device Vulkan0 --gpu-layers 99 `
  --context-size 2048 --task-id <validated-task-id> --pair-id <pair-id> `
  --total-timeout-seconds 600 `
  --out runs/sample/evaluations/local
```

Use `--no-pairs` to disable paired requests. Each completed response is saved immediately; `--resume` requires an identical frozen input/model/config fingerprint and skips completed responses. Add `--retry-errors` with `--resume` to retry only request errors. The PowerShell runner snapshots previous responses, metrics and telemetry before a resumed attempt. Local model runs require an explicit model ID, revision, license, and both quantization labels. Sampling and image-token settings are configurable and frozen per run. See [the local VLM evaluation record](docs/LOCAL_VLM_EVALUATION.md) and M19.2 comparison protocol for measured hardware and evidence. A successful `LOCAL` run means real model inference occurred; it does not imply correct answers or continuous 100% GPU utilization.

The standard `pidfactory evaluate` CLI's cloud-provider adapter remains a guarded, unavailable placeholder:

```powershell
uv run pidfactory evaluate --run runs/sample --provider <provider> --model <model-id> --allow-network --allow-spend --max-usd 1.00
```

Without all three flags, the command fails before any network call with `live_provider_not_permitted`. Even with them, the CLI placeholder fails with `live_provider_adapter_unavailable`. Separate historical cloud inference scripts produced archived evaluations for six model configurations (432 requests on four graph families); those scripts and results are not the same as a supported live provider in this CLI and were not run on the new 96-task dataset. Never put API keys in command-line arguments or commit `.env` files.

## Reported evidence and known gaps

- Verified commands, exit codes, hashes, counts and artifact paths are recorded in `docs/VALIDATION_EVIDENCE.md`.
- Historical automated evidence and the measured fast test tier are recorded in [validation evidence](docs/VALIDATION_EVIDENCE.md); targeted local VLM regression results are recorded in the M19 evaluation report.
- Historical contact-sheet and visual repair reviews are not independent answer-first review of the current dataset. The 101-item blind review package is prepared, but **human responses and sign-off are still pending**; automated geometry and raster QA do not certify legibility or question fairness.
- pyDEXPI is permitted by the owner (`docs/DECISIONS.md`, ADR-001) but is not bundled: the current deterministic, project-owned graph format already satisfies the P0/P1 requirements.
- The current 96-task development dataset has not been model-evaluated. Historical six-model scores are limited to the small earlier benchmark and are not a leaderboard. Domain review and standards certification are not implemented or claimed. See the current status and tracker above for remaining gates.

## Repository layout

```text
src/pidfactory/domain/     typed schema, graph queries, patterns, seeding, legend
src/pidfactory/layout/     geometry, planner, orthogonal routing
src/pidfactory/...         config, oracle, validators, renderer, pairs, tasks, evaluation, report, CLI
tests/unit/                focused unit tests
tests/property/            Hypothesis and metamorphic tests
tests/integration/         CLI end-to-end tests
tests/negative/            real graph/SVG/image mutations with expected rejection codes
docs/VALIDATION_EVIDENCE.md  actual run evidence
```

See `docs/DECISIONS.md`, `docs/EXECUTION_PLAN.md`, and `docs/LIBRARY_NOTICES.md` for scope and dependency decisions.
