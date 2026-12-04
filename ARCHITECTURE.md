# System architecture

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

> This document defines design and acceptance contracts, including proposed capabilities. For demonstrated behavior, use the current source and [research evidence](docs/RESULTS.md); do not interpret every specification as implemented.

## 1. Architectural separation (do not collapse)

```
Config + Seed + Source/Rule Profile
        |
   Pattern Grammar ---> Pattern Contracts + Engineering Validators
        |
   Semantic P&ID Graph (canonical; ports, junctions, typed edges)
        |                                         |
    Layout/Router                           Question Sampler
        |                                         |
   Geometry IR + SVG                           Executable Oracle
        |                                         |
   PNG Raster                              Answer + Evidence Trace
        |                  |                      |
        +------ Independent Validity Gates ------+
                              |
              Validated Task Package + Manifest
                              |
            Offline Mock or Opt-in VLM Evaluation
                              |
              Score + Stratified Failure Report
```

`Graph` is not a rendered picture. `Geometry IR` contains segments, object bbox, label bbox, port coords, junction markers, z-order, legend. `Oracle` is not text generation. `Validator` is not the generator calling itself. `ModelRunner` cannot see ground-truth metadata. Store each artifact separately.

## 2. Reference module design (historical specification; actual source may differ)

```
src/pidfactory/
    __init__.py
    __main__.py
    cli.py                 # typer commands
    config.py              # typed config; seed and profiles
    domain/
        schema.py          # Component, Port, Connection, Junction, Instrument, Signal
        symbol_legend.py   # owned SVG symbols + line style legend
        patterns.py        # small library of explicit process pattern contracts
        grammar.py         # typed pattern composition and bounded sampling
        graph.py           # directed multigraph adapters, canonicalization
        engineering.py     # rules and scoped domain plausibility checks
    layout/
        planner.py         # deterministic layout with fixed fallback patterns
        routing.py         # Manhattan/orthogonal routing; keep crossings explicit
        geometry.py        # crossing, collision, bbox, port checks
    render/
        svg.py             # symbol drawing, paths, labels, legend/title
        png.py             # raster adapter; deterministic dimensions
    questions/
        catalog.py         # supported visual question programs
        sampler.py         # stratified sampling, target balance
        oracles.py         # primary graph queries
        crosscheck.py      # independent checks where feasible
        text.py            # natural-language templates, neutral wording
    validation/
        graph_rules.py
        render_rules.py
        answerability.py
        task_rules.py
        evidence.py
    artifacts/
        manifest.py
        export.py
        schema.py
    benchmark/
        provider_base.py
        mock_provider.py
        providers/         # optional opt-in provider imports
        runner.py
        normalize.py
        scoring.py
        statistics.py
        reports.py
```

## 3. Domain model and edge semantics

Use stable IDs independent of display tags. Suggested Pydantic/internal types:

- `Diagram`: id, seed, profile, pattern references, component records, junctions, edges, annotation records, metadata, declared assumptions.
- `Component`: stable id, type enum, display tag, role, typed ports, attributes allowed by profile, optional position hints.
- `Port`: id, owning component, semantic role (`inlet`, `outlet`, `suction`, `discharge`, `nozzle`, `measurement`, `signal_in`, `signal_out`), compatible medium and edge types, cardinality.
- `Connection`: unique ID, kind (`process_pipe`, `instrument_signal`, `annotation`), endpoint port/junction IDs, optional directed-design-flow, service/line metadata, state of knowledge.
- `Junction`: explicit object with edge-kind, connected endpoints, visual marker convention and location computed later.
- `Instrument`: as a component with role, measured variable, explicit measurement attachment; controller/actuator signal arcs are NOT process pipes.
- `Pattern`: composable subgraph with typed external connectors, preconditions/postconditions, assumptions, and reviewed status.
- `Drawing`: semantic diagram ID, symbol definitions, component geometry, polyline segments, text bounding boxes, page bounds, raster parameters and legend.
- `QuestionProgram`: typed task category, operands/referenced objects, graph operation, answer type, required visible evidence, assumptions and allowed alternative labels.
- `TaskPackage`: documented in `TASKS_AND_DATA.md`.

**Graph choices:** For multiple distinct physical lines or connection types between the same objects, use `MultiDiGraph` or a purpose-built structure. Avoid reifying every crossing as a graph node. For graph algorithms, project onto the correct typed edge subset. A valve inline between line segments can be represented as a component with input/output ports and a traversable internal relation only under declared conditions; **operational fluid passage is unknown if valve state is unknown**. Consider using structural route reachability versus operational flow reachability as separate operations; v1 uses structural connectivity only.

**Unknown semantics:** Use a tri-state or richer status (`known_true`, `known_false`, `unknown`, `not_applicable`) when physical/operating facts are queried. Reject tasks asking about unknown real-world facts, rather than scoring guessing as wrong.

## 4. Constrained pattern grammar

Pattern examples (subject to declared educational scope and review):

1. Vessel outlet -> isolation valve -> pump -> process outlet.
2. Source line -> explicit tee -> two downstream branches.
3. Split -> unit equipment -> merge, with a separate bypass line.
4. Two parallel pump branches joined by common suction/discharge manifolds.
5. Inline valve with pressure/flow measurement association; optional controller signal to actuated valve.
6. Exchanger with two **separate** process circuits; never mix their flow graphs.
7. Inlet/outlet with measurement devices and an independent signal network.
8. Closed/recycle path with explicit graph cycles.

For every pattern: typed connectors, valid ports, valid insertions, invariants, possible question families, external process assumptions, sample images and review evidence. Pattern grammar chooses combinations from approved patterns and forbids random joining of arbitrary nodes. Make generation rejection bounded with diagnostics and histogram of causes. Distinguish uniform random generation from coverage-driven sampling; use quotas to avoid oversampling simplest graphs.

## 5. Deterministic graph generator pseudo-flow

```
config = validate_config(...)
rng = random.Random(seed)
for attempt in bounded_attempts:
    pattern_plan = choose_compatible_patterns(rng, coverage_targets)
    graph = compose_typed_ports(pattern_plan)
    assign_stable_tags_deterministically(graph)
    if structural_rule_failures(graph): reject_with_codes(); continue
    layout = layout_with_fixed_fallback(graph, rng)
    geometry = route_process_and_signal_lines(graph, layout)
    svg = render_owned_symbols_with_legend(graph, geometry)
    png = rasterize(svg, width=config.image_width)
    if geometry_or_image_checks_fail(): reject_with_codes(); continue
    question = sample_executable_question(graph, geometry, coverage_targets)
    answer = primary_oracle(graph, question)
    evidence = secondary_oracle_and_visible_evidence_checks(...)
    if not valid(...): reject_with_codes(); continue
    if duplicate(...): reject_with_codes(); continue
    save_versioned_task(...)
```

Do not accidentally bias sampling through shuffled tags or a shared global RNG. Use consistent seed derived substreams for graph/layout/question sampling (`hash(master_seed, sample_id, stage)`). Keep local RNG rather than `random` global state.

## 6. Rendering quality and geometry semantics

- Maintain a clear graph-to-geometry map: component ID -> bbox + anchor ports; edge ID -> exact polyline (not only a stroke); junction ID -> visible marker coordinates and connected line IDs.
- Route process/measurement/signal paths using profile-specific styles; avoid overlaps that visually imply extra topology.
- Manhattan orthogonal edges are useful for technical style. When crossings cannot be avoided, introduce a **specified and consistently rendered unconnected crossing convention** and test it visually.
- A crossing is not connected unless there is an explicit semantic junction and a corresponding render marker; a dot is not enough unless shown in the legend and rendered at adequate size.
- Label placement can use candidates along edges, deterministic collision penalty, and fallback to extra whitespace; never shrink all fonts arbitrarily to fit.
- Enforce minimum margins, min legible font/line thickness and text bounding boxes at output PNG resolution. Record target raster dimensions (e.g. 1600×1000) and font fallback.
- Avoid using page coordinate distance to infer industrial pipe length, elevation or process safety.
- Use one renderer for SVG, a converter for PNG. Preserve original SVG for provenance. Rerendering same graph with a new layout seed is a deliberate visual-invariance test.

## 7. Core invariants

I1: Every question reference maps to a visible object, valid graph ID or relevant line.
I2: Every physical route oracle excludes signal/annotation edges.
I3: Every graph junction's geometry corresponds to a unique intended connection; no accidental junction from line crossing.
I4: Every rendered object and label is visible at test resolution.
I5: Every output answer has provenance including executable query/trace.
I6: A layout-only edit changes no semantic answer; graph-changing counterfactual edits change the intended specific answer.
I7: No task accepted without all required validators passing; failures are recorded.
I8: Same config+seed+code/asset versions -> same canonical outputs; different seeds change some semantic examples.
I9: Unique task IDs across runs and no seed leakage to evaluated models.
I10: No real industrial-plant operation claims.

## 8. Export structure

```
runs/<run_id>/
    manifest.json
    config.snapshot.yaml
    generation_report.json
    validation_summary.json
    diagrams/<diagram_id>.svg
    diagrams/<diagram_id>.png
    diagrams/<diagram_id>.graph.json
    tasks.jsonl
    task_rejections.jsonl
    evaluations/<model>/responses.jsonl    # opt-in live or identified mock
    evaluations/<model>/scores.jsonl
    report/index.html
    report/metrics.json
```

Mark `image_ref`, `question`, `answer`, `solution` as friendly aligned fields, adding deterministic IDs, difficulty, capabilities, evidence, accepted answers, versioned provenance, validation outcomes and optional paired IDs. Formal shape in `TASKS_AND_DATA.md`.
