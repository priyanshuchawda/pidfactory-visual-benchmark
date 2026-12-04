# CLI contract, cross-platform execution and verifiable acceptance tests

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

> This document defines design and acceptance contracts, including proposed capabilities. For demonstrated behavior, use the current source and [research evidence](docs/RESULTS.md); do not interpret every specification as implemented.

> Historical CLI design/acceptance contract; the CLI is now implemented. Use [current README](README.md), [evaluation runbook](docs/handoff/EVALUATION_RUNBOOK.md), current `pidfactory --help`, and [release matrix](docs/handoff/TEST_RELEASE.md) for current commands. Full tests are release gates, not routine per-edit commands; local VLM support is implemented but cloud providers remain unavailable.

The **real** project built by the agent must expose `pidfactory` and `python -m pidfactory` entry points. This document is a contract for the coding agent; commands below will **not run from this handoff pack alone**.

## 1. CLI syntax and desired behavior

| Command | Behavior | Offline default |
|---|---|---|
| `pidfactory --help` | list documented commands/options | yes |
| `pidfactory doctor` | inspect Python/libs/fonts/Cairo/paths, show warning/health and offline suitability | yes |
| `pidfactory generate --config examples/config.yaml --seed 42 --count 30 --out runs/sample` | generate new diagrams, questions, oracle answers, validation reports; finite retry budget | yes |
| `pidfactory validate --run runs/sample` | independently rerun graph/geometry/task validators and produce report; nonzero on critical failure | yes |
| `pidfactory inspect --run runs/sample --task <id>` | print detailed task provenance, evidence, rejected status | yes |
| `pidfactory evaluate --run runs/sample --provider mock --out runs/sample/evaluations/mock` | deterministic fake correct/incorrect/abstain responses through real scoring pipeline | yes |
| `pidfactory evaluate --run runs/sample --provider <real-provider> --model <model-id> --allow-network --allow-spend --max-usd 1.00` | optional paid real model testing with explicit consent and cap | NO without flags |
| `pidfactory report --run runs/sample` | create local report HTML, JSON, CSV and example gallery | yes |
| `pidfactory demo --offline --seed 42 --out runs/demo` | one-command true end-to-end local demo including generation, validation, mock scoring and report | yes |
| `pidfactory self-test` | run targeted library smoke/seed/replay tests or call existing test runner | yes |

The agent should implement meaningful `--help` and allow `python -m pidfactory ...` equivalents. Use `pathlib`, `typer`, structured exit codes and machine-readable diagnostic JSON. The `doctor` command must **not** contact remote services. This CLI is a suggested interface and can evolve provided all documented acceptance commands stay working.

## 2. One-line Windows PowerShell setup

The implemented project's README should contain tested one-line instructions similar to:

```powershell
py -3.13 --version
uv python install 3.13
uv sync
uv run pidfactory --help
uv run pidfactory doctor
uv run pidfactory demo --offline --seed 42 --out runs/demo
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Do NOT instruct users to type API credentials into command-line arguments (shell history). With a pip fallback, use a virtual environment; no `sudo` or global `pip install` needed. If Cairo native dependencies are missing on Windows, `doctor` should diagnose them and README should show a verified fallback, not generic guesswork.

## 3. Main acceptance matrix

| ID | Procedure | Must demonstrate |
|---|---|---|
| ACC-01 | Offline clean install | dependencies install and no API key needed |
| ACC-02 | Run `demo` | SVG+PNG+tasks+oracle+validation+mock scores+static report actually exist |
| ACC-03 | Inspect generated PNGs | readable tags/legend, clear intended physical/signal topology, no accidental junctions |
| ACC-04 | Same seed twice | identical semantic graph/question/answer hashes; PNG identical under pinned graphics stack |
| ACC-05 | Different seed | multiple distinct accepted graph structures and/or question programs, measurable diversity |
| ACC-06 | Generate at least 30 attempts/tasks | report accepted/rejected counts, max attempts, reason codes and family distribution |
| ACC-07 | Test each pattern | each has passing graph and drawing validation with checked fixtures |
| ACC-08 | Counterfactual | one explicit graph edit, visibly changed image, expected answer flipped; otherwise reject |
| ACC-09 | Layout invariance | same answer after new valid layout with source graph unchanged |
| ACC-10 | Negative fixtures | missing tag/junction, wrong port, ambiguous path, wrong reference answer are rejected |
| ACC-11 | Process/signal distinction | signal edge never creates physical process path |
| ACC-12 | Mock correctness | correct vs incorrect vs abstain vs error scored separately |
| ACC-13 | API permission | real provider blocked without network/spend permission and defined spending limit |
| ACC-14 | Reports | results carry actual model/mock labels, count denominators, limitations and provenance |
| ACC-15 | `pytest` + Ruff | checks pass; errors if not, no fake success |
| ACC-16 | Source/licensing docs | documented standards scope, library version/license, no copied restricted glyph tables |
| ACC-17 | Reproducibility | task IDs and canonical hashing deterministic; lock and manifest included |
| ACC-18 | Bounded execution | generation fails gracefully after finite invalid-attempt cap; no infinite loop |
| ACC-19 | File security | `.env` ignored, secrets not exported, no remote calls offline |
| ACC-20 | Honest scope | no claim of industrial safety or standard certification |

## 4. Specific test commands to implement

```
uv run pytest -q tests/unit
uv run pytest -q tests/property
uv run pytest -q tests/integration
uv run pytest -q tests/negative
uv run pidfactory demo --offline --seed 42 --out runs/demo_42a
uv run pidfactory demo --offline --seed 42 --out runs/demo_42b
uv run pidfactory demo --offline --seed 43 --out runs/demo_43
uv run pidfactory validate --run runs/demo_42a
uv run pidfactory report --run runs/demo_42a
```

Do **not** hash entire manifests naively if they include timestamps/path differences. Implement `semantic_hash` over canonical graph/task data and `render_hash` over stable SVG/PNG content. Record platform/font/converter differences in manifest. Test that human-readable CLI output doesn't include model answer keys while evaluating unless in post-scoring audit mode.

## 5. Offline demo goldens

- 5 or more accepted distinct diagrams (if generation target configured accordingly).
- 4 or more implemented question families in P0; six in P1 target.
- A validated `yes` case and corresponding `no` case for physical connection/bypass, with clear image evidence.
- One layout variant pair retaining ground truth and one topology counterfactual pair changing ground truth.
- A synthetic mock response giving correct answer and a mock response giving wrong answer, producing different scored states.
- An actual `report/index.html` viewable by local browser and clear **MOCK DATA** banner.

These numbers are project-defined verification targets, not evidence of a completed run.

## 6. End-of-run agent report format

The agent must show:

```
Implemented: <features verified>
Environment: <OS/Python/dependency versions>
Tests run: <commands, exit codes, pass/fail counts>
Accepted/rejected tasks: <counts with reason distribution>
Generated files: <exact paths>
Image inspection: <what was inspected and any issues>
Models evaluated: <none / mock / exact live IDs>
API cost: <observed if any, else zero>
Known gaps: <honest list>
Reproduce: <one line command>
```
