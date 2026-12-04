# User guide

[Documentation home](README.md) · [Product overview](../README.md)

This guide describes the standard CLI and its supported profiles. Advanced research packages may use separate scripts and schemas; consult the linked protocol for each experiment. Commands are run from the repository root in fresh output directories. Historical measurements are tied to their original checkpoints, not a guarantee of the current environment.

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

The [industrial dense archive](evidence/industrial_dense_v1_m1/README.md) contains three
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
- Industrial scope is deliberately limited: see [engineering reference and gaps](ENGINEERING_REFERENCE.md) and the [machine-readable rule registry](RULE_TRACEABILITY.json). Current motifs use simplified project-owned symbols; they are not DEXPI exports or ISO/ISA-conforming engineering drawings.
- Grammar expansion is opt-in: `legacy_v1` preserves the original six motifs and five operators; `expanded_v2` includes multi-stage and asymmetric parallel-equipment graphs, a six-route dense process-sheet pattern, a stage-insertion rewrite, and additional route questions. See [M18 grammar expansion](GRAMMAR_EXPANSION.md) and the [generated dense-sheet example](evidence/dense_process_sheet_cli_v1/README.md).
- Project-owned simplified symbols and legend; no proprietary standards figures are copied.
- Nine executable question families with graph-derived answers: count, tag, direct connection, path/reachability, bypass, branch, instrument, control, and crossing.
- Four validation layers: semantic graph, SVG geometry + raster QA, fail-closed oracle recomputation, and task/leakage integrity. `validate` checks the actual persisted files and pairs before any regeneration cross-check.
- Canonical hashing excludes timestamps and run paths. The same seed/config/code/graphics stack reproduces semantic, render and task hashes.
- Two rendering profiles: `benchmark_clean` (model-facing; compact legend, no pattern/seed/task/answer metadata) and `audit_preview` (diagnostics only).
- Diversity is reported honestly: `tag_distinct_graph_count` (tag-bearing graph hashes) is **not** the same as `topology_distinct_graph_count` (typed-isomorphism classes). The 30-task baseline had 30 tag-distinct but only 6 topology-distinct graphs; the bounded rewrite grammar raises that to 30 vs 16 at seed 42.
- The default `legacy_v1` profile keeps the original six seed motifs and five typed rewrite operators. Opt-in `expanded_v2` includes additional multi-stage, parallel, instrumentation and dense-sheet motifs plus a typed equipment-stage rewrite. Every attempt records preconditions, assumptions, hash-chained provenance and rejection reasons; `--fixed-motifs` reproduces the legacy motifs.
- To generate a dense, multi-train sheet from the standard CLI, use `uv run pidfactory generate --config examples/dense_process_sheet.yaml --out runs/dense-process-sheet` and then `uv run pidfactory validate --run runs/dense-process-sheet`. The generator constructs a typed graph with process alternatives and instrument chains, renders it, and computes the question answer from the graph; it does not place decorative symbols onto a mock background. See the saved [PNG, question and validation evidence](evidence/dense_process_sheet_cli_v1/README.md).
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

Use `--no-pairs` to disable paired requests. Each completed response is saved immediately; `--resume` requires an identical frozen input/model/config fingerprint and skips completed responses. Add `--retry-errors` with `--resume` to retry only request errors. The PowerShell runner snapshots previous responses, metrics and telemetry before a resumed attempt. Local model runs require an explicit model ID, revision, license, and both quantization labels. Sampling and image-token settings are configurable and frozen per run. See [the local VLM evaluation record](LOCAL_VLM_EVALUATION.md) and M19.2 comparison protocol for measured hardware and evidence. A successful `LOCAL` run means real model inference occurred; it does not imply correct answers or continuous 100% GPU utilization.

The standard `pidfactory evaluate` CLI's cloud-provider adapter remains a guarded, unavailable placeholder:

```powershell
uv run pidfactory evaluate --run runs/sample --provider <provider> --model <model-id> --allow-network --allow-spend --max-usd 1.00
```

Without all three flags, the command fails before any network call with `live_provider_not_permitted`. Even with them, the CLI placeholder fails with `live_provider_adapter_unavailable`. Separate historical cloud inference scripts produced archived evaluations for six model configurations (432 requests on four graph families); those scripts and results are not the same as a supported live provider in this CLI and were not run on the new 96-task dataset. Never put API keys in command-line arguments or commit `.env` files.


## Further reading

- [Research evidence](RESULTS.md)
- [Platform guide](handoff/PLATFORMS.md)
- [Model evaluation runbook](handoff/EVALUATION_RUNBOOK.md)
- [Repository map](handoff/REPOSITORY_MAP.md)
