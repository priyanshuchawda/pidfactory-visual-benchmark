# PIDFactory

**A graph-grounded visual reasoning benchmark factory for engineering diagrams.**

PIDFactory generates synthetic piping and instrumentation diagrams (P&IDs), creates questions whose answers are derived from executable graph operations, validates the saved visual artifacts, and evaluates how multimodal models interpret structured technical imagery.

The goal is not simply to produce more images. It is to build a repeatable way to measure whether a model can read a diagram, follow its connections, distinguish visual conventions, and reason about relationships that matter.

[Explore the documentation](docs/README.md) · [Architecture](ARCHITECTURE.md) · [Benchmark methodology](EVALUATION.md) · [Research evidence](docs/RESULTS.md) · [Run locally](#quick-start)

![Actual PIDFactory industrial-style generated diagram](docs/evidence/industrial_capability_v2_gallery/industrial_cad_seed620/diagrams/industrial-dense-7156.png)

*Generated industrial-style synthetic schematic. The graph, question and validation artifacts are retained in the [industrial capability gallery](docs/evidence/industrial_capability_v2_gallery/README.md).*

## Why PIDFactory?

Technical diagrams are a demanding test of visual intelligence: a model must interpret symbols, text, arrow direction, connections, branches, crossings, and measurement/control relationships together. Recognizing individual objects does not establish that the model understands the system.

Manually building such benchmark tasks is expensive and makes it difficult to systematically vary one relationship while preserving the others. PIDFactory approaches this as a **controlled generation and evaluation problem**, with the reference answer established independently of the model being tested.

| Design principle | What it enables |
| --- | --- |
| Graph as source of truth | Executable, reproducible answers and typed connectivity |
| Controlled structural variation | Meaningful new reasoning problems rather than cosmetic duplicates |
| Paired visual interventions | Answer-preserving layout changes and answer-changing topology controls |
| Validation before evaluation | Rejection of ambiguous, corrupt or infeasible generated artifacts |
| Answer-free model inputs | Separation of model inference from reference answers and provenance |
| Diagnostic reporting | Capability-level errors, response format, pair behavior and experimental limitations |

## How it works

```mermaid
flowchart TD
    A[Seed + generation profile] --> B[Typed semantic graph]
    B --> C[Layout and routing]
    B --> D[Question program + executable oracle]
    C --> E[SVG and PNG]
    E --> F[Saved-artifact validation]
    D --> F
    F -->|Accepted| G[Versioned task package]
    F -->|Rejected| H[Recorded rejection reason]
    G --> I[Answer-free image + question]
    I --> J[Model inference]
    J --> K[Independent scoring and diagnostics]
    D --> K
```

The semantic graph models equipment, ports, junctions and typed connections. The renderer and oracle consume the graph through separate paths. Validation checks the persisted graph, drawings, task records and provenance; the evaluated model receives only the permitted request inputs.

## What the benchmark measures

- **Visual perception:** symbol recognition, tag reading and line-type discrimination.
- **Graph understanding:** direct and directional connectivity, branch reasoning, crossing versus junction, and constrained reachability.
- **Compositional reasoning:** following process routes across equipment, selecting relevant measurements and tracing control signals.
- **Robustness:** controlled layout or appearance variation, matched direction/topology interventions and evidence-sufficiency diagnostics.

The foundational generator supports nine executable question families. Advanced diagnostics extend the research scope through separately packaged experiments; not all research capabilities are integrated into the standard CLI.

## A reasoning task, not just image recognition

[![Generated route and instrumentation task](docs/evidence/industrial_capability_v2_gallery/structural_v2_current/diagrams/industrial-dense-1390.png)](docs/evidence/industrial_capability_v2_gallery/structural_v2_current/diagrams/industrial-dense-1390.png)

> On a depicted process route from boundary IN-3346 to boundary OUT-6716 that passes through E-4384 and avoids P-4946, which control valve is connected to the controller receiving the measurement from the first vessel downstream of E-4384 on that route?

This actual generated task requires constrained process traversal, vessel identification, measurement association and control-signal tracing. A tag reader alone cannot establish the answer.

<details>
<summary>Graph-derived reference answer and provenance</summary>

**Reference answer:** `CV-1129`. This is an executable oracle result, not a model prediction. Inspect the [task records](docs/evidence/industrial_capability_v2_gallery/structural_v2_current/tasks.jsonl) and [generation evidence](docs/evidence/industrial_capability_v2_gallery/README.md). No model response was collected for this particular task.

</details>

## Explore the generated data

| Collection | Demonstrated scope |
| --- | --- |
| [Foundational development set](docs/evidence/research_v4_common_development_20261203/README.md) | 96 accepted tasks, nine question families, 45 typed topology classes, five layout variants; saved-byte validation passed |
| [Primary model evaluation](docs/evidence/final_evaluation_v1/README.md) | 64 frozen image-question requests, eight capability groups, five evaluated model configurations |
| [Advanced diagnostics](docs/evidence/advanced_diagnostic_v1/README.md) | 63 answer-free requests including 16 matched direction pairs, signal assignment and evidence-sufficiency cases |
| [Industrial-style gallery](docs/evidence/industrial_capability_v2_gallery/README.md) | Generated regional process networks, port-aware exchanger circuits, parallel pumps and instrumentation |
| [CAD appearance controls](docs/evidence/final_evaluation_v1/cad_style_controls_frozen/README.md) | 11 matched appearance pairs for controlled visual-style experiments |

![Foundational benchmark complexity gallery](docs/evidence/final_evaluation_v1/primary/complexity_gallery.png)

*Actual generated examples; component-count bands describe construction complexity, not calibrated reasoning difficulty.*

## Model evaluation: a research preview

Five model configurations were evaluated on the same frozen 64 image-question requests. The following are semantic correctness counts, not a general-purpose leaderboard.

| Model | Correct / 64 | Semantic accuracy |
| --- | ---: | ---: |
| Qwen3-VL-2B-Instruct | 40 | 62.5% |
| InternVL3.5-8B-Instruct | 47 | 73.4% |
| SmolVLM2-2.2B-Instruct | 27 | 42.2% |
| Gemma 4 E2B-it | 32 | 50.0% |
| Gemma 4 E4B-it | 47 | 73.4% |

The most useful signal is the variation in failures across capability groups, not the ordering of aggregate scores. This small development-derived sample has topology overlap across its inherited split, model-specific preprocessing and no independent human review. The advanced and CAD-control packages have no new model scores in this snapshot.

See the [full comparison](docs/evidence/final_evaluation_v1/multi_model_primary64_comparison.md), [research evidence guide](docs/RESULTS.md) and [evaluation protocol](EVALUATION.md).

## Quick start

Python 3.13 and [uv](https://docs.astral.sh/uv/) are the shared baseline. Install native Cairo dependencies as required by your platform; see the [platform guide](docs/handoff/PLATFORMS.md). From the repository root:

```bash
uv python install 3.13
uv sync --locked --dev
uv run pidfactory doctor
uv run pidfactory demo --offline --seed 42 --out runs/demo
uv run pidfactory validate --run runs/demo
```

The offline demo generates diagrams, graph-backed questions, validation reports, **mock** responses and a static HTML report. Mock scores exercise the scoring system; they are not model measurements.

Generate a denser industrial-style example in a fresh output directory:

```bash
uv run pidfactory generate --config examples/industrial_dense_v1.yaml --count 3 --out runs/industrial-dense
uv run pidfactory validate --run runs/industrial-dense
uv run pidfactory report --run runs/industrial-dense
```

For command reference, output formats, local inference and reproducibility, see the [user guide](docs/USAGE.md).

## Documentation

| Start here | Purpose |
| --- | --- |
| [Product vision](docs/VISION.md) | Problem, intended users, design philosophy and direction |
| [Documentation index](docs/README.md) | Guided reading paths across technical and research material |
| [Architecture](ARCHITECTURE.md) | Graph, layout, rendering, oracle and validation contracts |
| [Tasks and data](TASKS_AND_DATA.md) | Task schema, question taxonomy and controlled variants |
| [Validation](VALIDATION.md) | Quality gates, negative tests and evidence boundaries |
| [Evaluation](EVALUATION.md) | Model protocols, scoring and diagnostic controls |
| [Research evidence](docs/RESULTS.md) | Traceable results, generated examples and interpretation |
| [Development direction](ROADMAP.md) | Research and product priorities |
| [Contributing](CONTRIBUTING.md) | Engineering workflow and verification |

## Scope and responsible use

PIDFactory is an actively developed research and evaluation system. All generated diagrams use original synthetic symbols and conventions. They are not operational plant designs, engineering advice, or certified ISA/ISO/DEXPI drawings. Automated acceptance does not replace independent human review, and pilot results do not establish performance on real industrial diagrams.

The package metadata declares a proprietary license. Access does not grant redistribution or publication rights. See [library notices](docs/LIBRARY_NOTICES.md) for dependency licensing.
