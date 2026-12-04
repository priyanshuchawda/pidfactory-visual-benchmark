# Question taxonomy, controlled variation, reference answers, and task schema

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

> This document defines design and acceptance contracts, including proposed capabilities. For demonstrated behavior, use the current source and [research evidence](docs/RESULTS.md); do not interpret every specification as implemented.

## 1. Scientific target

Test visual understanding of simplified, engineering-grounded P&IDs **as depicted**, not full plant design safety. A model should see the image and question alone; image evidence must determine the answer. Negative answers must be derivable from an unambiguous complete visual scope, not missing unknown design data.

## 2. Question families and executable oracle types

| ID | Ability | Question template | Oracle / evidence | Pitfalls |
|---|---|---|---|---|
| COUNT | Object detection | How many pumps are visible on this drawing? | count graph nodes of specified type and ensure each is visible | multiple symbols/legend icons shouldn't be counted |
| TAG | Tag grounding | What tag is printed on the vessel connected to pump P-101? | filter process neighbors + render text verification | tag must be legible; answers not guessed from sequence |
| DIRECT | Direct connection | Is valve XV-102 physically connected to the outlet line of V-101? | typed adjacent process-port edge / declared segment | signal edges and false visual crossings |
| PATH | Directed/topological reach | Does a depicted process-piping route exist from source A to B? | typed process-route query + stated direction assumption | no claim of actual fluid movement |
| HOPS | Multi-hop | Which components are on the specified unique visible route between A and B? | unique path or explicitly restrict to shortest route | multiple equally valid routes -> reject or specify |
| BYPASS | Alternate path | Is there a depicted route from A to B that does not pass through exchanger E-101? | remove node / component, then check reachability | must distinguish diagrammed path from physically open path |
| BRANCH | Branch count | How many physical branches leave junction J-1? | degree over process edges and explicit junction display | visual crossings not connected |
| INST | Instrument link | Which pressure transmitter is attached to vessel V-101? | typed measurement edge | visual tag must be clear |
| CTRL | Control relation | Which controller sends a depicted signal to valve CV-101? | traverse instrument-signal edges | controller and line type visibly distinguished |
| CROSS | Connected or crossing? | Are the two depicted lines connected at marker X? | junction node presence + geometry validator | convention explicit in legend |
| CF | Minimal counterfactual | Does path A–B bypass C in this diagram? (paired versions) | oracle before/after one graph edit | visual change must be obvious enough yet diagnostic |
| INVAR | Layout invariance | Same question on alternate layout with same topology | answer must be invariant | avoid label collision and different crop |

Start with 6 families (`COUNT/TAG`, `DIRECT`, `HOPS/PATH`, `BYPASS/BRANCH`, `INST/CTRL`, `CROSS`). Add others only with a validated oracle.

## 3. Variation vs cosmetic noise

- **Semantic variations:** node-type combinations, directed path length, connectivity, branch degree, bypass existence, cycle presence, valid instrument relationship, multi-stream separation.
- **Perceptual variations:** line crossings, closely spaced but distinct pipes, diagram density, font placement, layout orientation, consistent line style variations, different legible symbol scales. Preserve visual sufficiency.
- **Nuisance-only variations:** colors/tag letters alone; useful for robustness but **not counted as core reasoning diversity**.
- **Difficulty vector** should record exact factors `hops`, `relevant_branches`, `crossings`, `label_density`, `instrument_steps`, `number_of_candidate_answers`, `layout_complexity` rather than only one subjective label. Calibrate bands using observed performance, not 'hard because it looks hard'.
- Count independent diagrams, graph isomorphism classes, question templates, underlying graph patterns and question-type balance. A million paraphrases of one image are NOT broad coverage.

## 4. Paired tests (mandatory P1)

**Meaning-preserving pair:** same graph/program/answer, two separately accepted layouts. Record `pair_type=layout_invariant`, graph hash same, image hashes different, reference answer same. Any label occlusion invalidates one or both.

**Minimal counterfactual pair:** modify exactly one typed graph fact (add/remove a process junction, reroute one branch, change intended signal association), and generate a corresponding visible change. State `changed_edge_ids`, before/after graph hashes, intended question's before/after answer. Confirm no other intended semantics changed. Do not accept pair if rendered visual change is ambiguous.

**Text-only control:** send the question without image to an evaluated model (or use static analysis heuristics) to identify common-answer shortcuts; it is diagnostic and should not be confused with actual image accuracy.

**Graph-text privileged diagnostic:** provide an explicit structured graph serialization to the model as a separate research condition to distinguish visual extraction from path reasoning. Never mix with image-only scores.

## 5. Answer classes and normalization

Use strongly typed answers: Boolean, integer, one tag, unordered tag set, ordered path, junction classification, or `unknown/insufficient_evidence` ONLY if such questions are intentionally supported and validated. For the initial official benchmark favor unambiguous positive and negative cases, not trick missing-evidence queries.

- Boolean: accept explicitly `yes`, `no` and controlled schema values; do not substring-match explanation.
- Tag: exact canonical token with safe whitespace/hyphen normalization; avoid matching a wrong tag embedded in explanatory text.
- Count: integer with exact match; numeric tolerance only where task truly needs it.
- Set: compare canonicalized members; order-insensitive if documented.
- Ordered path: preserve order; reject missing intermediate steps.
- Ambiguous/multiple paths: specify path criterion or exclude.
- Reject/reference-invalid question if visible evidence incomplete, multiple legitimate interpretations, or unsupported operating-state assumption.

## 6. Proposed serialized task format

Use one JSON object per JSONL line. A **minimal example** is in `examples/task.schema.example.json`. `image_ref`, `question`, `answer`, `solution` are common visual question-answering fields; the remaining fields capture PIDFactory-specific provenance and validation contracts. Do not send oracle, answer, evidence, or graph metadata to the evaluated model.

Recommended fields:

```
{
  "schema_version": "1.0",
  "task_id": "deterministic-string",
  "diagram_id": "deterministic-string",
  "image_ref": "diagrams/pid_x.png",
  "question": "...",
  "answer": true,
  "answer_type": "boolean",
  "accepted_answers": [true],
  "solution": "The displayed process route ...",
  "question_family": "bypass",
  "difficulty": {"hops": 3, "branches": 2, "crossings": 1},
  "oracle": {"program": "exists_path_avoiding", "arguments": {...}},
  "visual_evidence": {"component_ids": [...], "edge_ids": [...], "image_regions": [...]},
  "validation": {"status": "passed", "checks": [...]},
  "provenance": {"seed": 42, "generator_version": "...", "graph_hash": "...", "svg_hash": "..."},
  "pair_id": null,
  "pair_type": null
}
```

A `solution` should be grounded in the graph and evidence rather than invented conversational explanation. If no screenshot-level evidence can be established, reject the task or mark it as pending audit.

## 7. Dataset partitioning and balance

- `pilot`: small held-back development QA sample for functionality (may be inspected and iterated).
- `evaluation`: immutable seeded balanced task set **preselected** before analyzing model scores; same tasks across models.
- `stress`: separately generated controlled difficulty and counterfactual pairs; may be adaptive as an optional add-on, but is not commingled with fixed-set accuracy.
- Use disjoint generator seeds and where possible graph structural families across splits, report overlap/canonical graph similarity. Note that adjacent question variants from one diagram are statistically correlated.
- Store rejected tasks and reason codes so 'accepted-only' filtering doesn't hide a generator weakness.
- For yes/no tasks, target near-balanced true/false within categories; if impossible, disclose achieved rates. No answer option index prior bias.

## 8. Avoid dangerous/invalid question patterns

Never ask, unless the exact relevant evidence is explicitly in the image and allowed task contract: "Is this plant safe?", "Is PSV capacity sufficient?", "Is pump correctly sized?", "Is valve currently open?", "Will fluid definitely flow?", "Does the real plant meet IEC 61511?", "Is this system fit for human operation?". The scope is **visible, synthetic diagram relationships**, not industrial safety certification.
