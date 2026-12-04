# Validation and testing protocol — prove task integrity independently

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

> This document defines design and acceptance contracts, including proposed capabilities. For demonstrated behavior, use the current source and [research evidence](docs/RESULTS.md); do not interpret every specification as implemented.

**Goal:** One wrong reference answer or visually ambiguous line junction can invalidate a supposedly hard benchmark question. Do NOT only run `graph.validate()` and trust it. We need separate evidence that (i) structured graph is internally consistent, (ii) SVG represents that graph, (iii) final PNG communicates the same relationships legibly, (iv) graph-derived answer is correct for the question, and (v) question truly requires seeing the image.

## 1. Four mandatory validation layers

### A. Semantic/engineering graph (`G`)

- Typed components/ports/connectors present and compatible.
- No process-pipe connection to signal-only port; no unexpected dangling endpoints.
- Every junction intentional, explicit, typed, correctly linked.
- Pattern composition complies with its **documented scoped** pre/postconditions.
- Flow direction is a declared design direction, not an inference of real-time fluid motion.
- No accidental unconnected or unreachable equipment for required pattern contracts.
- All question references exist in graph, and instrument associations use correct edge class.
- Collisions of display tags rejected, except documented same-loop conventions.

### B. Independent drawing geometry and image validity (`R`)

- SVG parsed independently; bounds/viewBox valid, symbols visible, complete and not clipped.
- Read geometry IR **derived from final renderer output** (or parse SVG paths independently); check endpoints actually coincide with target component ports.
- For each polylined physical edge, check no unintended endpoint, crossing, overlap or visually merged collinear segment. All intentional junctions have explicit marker and sufficiently clear legend.
- Validate signal lines and process lines are visibly distinguishable. Check labels and arrows do not cross question-critical features.
- Raster PNG exists, decodes, has expected size, sufficient contrast/text stroke and nonblank content. Check label boxes in pixel space after scaling.
- Automated geometry checks are insufficient to prove legibility; require human visual audit on representative patterns and stress cases.

### C. Oracle/reference answer validity (`Q`)

- Formal question program has a unique typed answer, or explicit accepted-answer set.
- Cross-check reachability/avoidance via two independently implemented strategies where feasible (e.g. restricted adjacency BFS and explicit bounded path enumeration); compare outputs.
- Ensure shortest-path question has a specified direction/metric and no ambiguous ties unless accepted-answer set defines all.
- `is_directly_connected` must distinguish immediate process port adjacency from a route through valves/junctions.
- Do not use language model, unverified OCR, or unseen data as answer oracle.
- For negative questions, prove the depicted boundary is complete enough to establish absence.
- Ensure `solution` trace matches exact visible objects and/or connection paths.

### D. Task + benchmark validity (`T`)

- Question is answerable from the rendered **evaluation** PNG at its actual size. No need for hidden graph tags or unspecified plant state.
- No reference answer, graph adjacency, metadata, or answer letters accidentally printed in title/filename/question.
- Correct/incorrect options and answer positions balanced when using MCQ; prefer typed answers in v1.
- Text-only baseline risk flagged if question alone predicts the answer.
- Accepted tasks structurally diverse with near-duplicate rejection using canonical graph fingerprints + question-program signatures.
- Capture validation provenance at per-task level and reject codes for invalid tasks.

## 2. Independence threat model

**Bad validation:** generation graph says "connected", validation reads that same edge and asserts true. If the renderer drew separate lines, test passes incorrectly.

**Better:** oracle reads source graph, geometry checker verifies every indicated edge terminates on the rendered port and checks crossings, and a human audits samples at raster resolution. Use SVG parsing/geometry derived from output, not just internal render instructions, when feasible.

**Additional blind spot:** even two graph algorithms can agree on a flawed abstraction. Reviewer must evaluate visual and domain plausibility on a separate sample. Claim only the level of independence actually achieved.

## 3. Property-based and metamorphic tests

- Seed replay: same seed/config/code/asset versions -> same normalized graph, question list, SVG; same raster hash if converter/fonts/platform pinned. Record known font-dependent differences otherwise.
- Seed diversity: across 30–100 seeds, obtain >1 structural graph fingerprint, >1 task family and >1 difficulty factor (report actual counts).
- Pattern port property: every generated edge endpoints point to real, compatible ports.
- Semantic/visual crossing property: add two visually crossing but disconnected lines -> graph oracle still says disconnected; move one across another -> still disconnected.
- Junction property: add explicit junction with valid piping -> graph reachability and visible junction state agree.
- No leakage: no reference answer in model prompt, image file basename, title block, overlay, or legend.
- Layout invariance: re-layout/re-tag only per allowed transformation -> correct answer remains invariant. Tags in questions require consistent translation if retagging.
- Counterfactual sensitivity: minimally add/remove typed edge; designated answer flips when mathematically required, while unrelated question programs remain unchanged.
- Edge-class exclusion: a path through signal edges does not make process piping reachability true.
- Component traversal: path through inline valve uses declared structural traversal, not current valve state.
- Insufficient evidence: remove relevant tag/arrow/legend -> task should be rejected with specific code.
- Ambiguity: multiple equally valid shortest paths should reject question or list accepted paths.
- Oracle mutation: deliberately inject an incorrect reference answer -> task validation fails.
- Render mutation: deliberately remove an SVG stroke, reroute an edge incorrectly, occlude a label, remove junction marker -> validation fails.
- Cost guard: offline mode cannot call network; live mode blocked without opt-in; retry attempts bounded.
- Model response: normalize correct/incorrect/abstention/malformed/request_error separately.

## 4. Negative fixtures matrix

| Fixture | Mutation | Expected outcome / rejection code |
|---|---|---|
| `bad_port` | process pipe attached to signal port | reject `incompatible_port` |
| `missing_port` | edge endpoint doesn't exist | reject `dangling_endpoint` |
| `phantom_connection` | SVG visually joins unrelated lines | reject `unintended_junction` |
| `missing_junction_marker` | graph says joined, image depicts crossing only | reject `junction_not_rendered` |
| `bad_line_type` | signal line rendered as process pipe | reject `line_style_ambiguous` |
| `bad_tag` | same display tag assigned to two different pumps | reject `ambiguous_tag` |
| `missing_tag` | question references occluded tag | reject `insufficient_visual_evidence` |
| `wrong_oracle` | ref answer manually inverted | reject `oracle_mismatch` |
| `ambiguous_path` | two route answers and question says 'the path' | reject `ambiguous_question` |
| `unsafe_question` | asks whether real plant is safe | reject `unsupported_external_evidence` |
| `duplicate` | clone of graph + question under new IDs | reject `near_duplicate` |
| `over_budget` | API estimated spend exceeds cap | stop with `budget_exceeded` |
| `no_api_key` | live model requested without required env credentials | fail clearly before sending requests |

**Do not accept unit tests that simply assert these string codes without executing a real generator/validator mutation.**

## 5. Acceptance gates and metrics

These are **engineering targets** to pursue, not certified thresholds or guarantees:

- P0: 100% of saved `accepted` tasks must have all supported *mandatory* validators `passed` (none `skipped` silently).
- P0: all negative fixtures must fail with the intended code; at least one geometry-breaking fixture tested against final SVG.
- P0: same seed reproducibility check passes for canonical graph/task content.
- P1: each implemented question family has positive and negative examples where the answer type admits both.
- P1: all paired layout invariance/counterfactual checks pass; sample pairs manually audited.
- P1: report `attempts`, `accepted`, `rejected`, `reject_reason_counts`, per-category counts, graph diversity, average generation time and image size.
- P1: report external domain-review coverage; e.g., `4/5 patterns manually reviewed` rather than blanket 'industry valid'.
- P2: live provider failures/limits recorded separately and don't cause bad task to be marked wrong.

## 6. Quality-control process

1. Write the test before the feature when possible (particularly connection/junction behavior).
2. Build 1 valid graph/image and 1 corresponding deliberately invalid image. Ensure the invalid one is rejected.
3. Add one rule/pattern and one negative fixture at a time.
4. Execute unit suite, property suite, integration suite, CLI smoke, visual inspection.
5. Review acceptance summary; don't increase dataset count until invalid tasks are reliably excluded.
6. Store any **manual corrections** as explicit trace events. For the official factory output prefer rejecting/regenerating instead of hand editing accepted diagrams.

## 7. Source hierarchy

`RULEBOOK.md` lists source types. Where a rule is only a chosen project invariant, label it as such. A published owner rule is valid for that owner's drawing profile, not automatically the whole chemical industry. Safety adequacy depends on external engineering calculations and is outside factory v1.
