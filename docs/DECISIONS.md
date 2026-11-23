# Engineering decision record

## ADR-001 — User override on pyDEXPI licensing

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** `PROMPT.md`, `LIBRARIES.md`, `RESEARCH.md`, and `ROADMAP.md` avoid or defer pyDEXPI because upstream code is AGPL-3.0. The user explicitly instructed that licensing need not block the build and that pyDEXPI may be used if needed.
- **Decision:** pyDEXPI is permitted. It will be evaluated against the actual requirement rather than banned by default. If adopted, the exact version, obligations, and integration boundary must still be recorded in `docs/LICENSING.md` and `uv.lock`. If it does not improve determinism, validation independence, or DEXPI interop, the core implementation stays independent.
- **Consequence:** Earlier license-avoidance language is superseded by this explicit user decision. Safety, credential protection, truthful reporting, and offline determinism remain non-negotiable.

## ADR-002 — Repository visibility and remote workflow

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The user requested a GitHub repository for company-oriented work and asked for pushes after each verified milestone.
- **Decision:** Create a private GitHub repository by default. Use `gh` for remote creation and `git` for commits/pushes. Each verified milestone gets a conventional commit and a push. No credentials, `.env` files, generated secrets, or proprietary customer data may be committed. Direct pushes to `main` are explicitly authorized by the owner, overriding the repository template's branch-only default.
- **Consequence:** The remote can be made public later by an explicit owner decision. The local `pyDEXPI_docs/` checkout is reference material and stays untracked/ignored.

## ADR-003 — Company-grade baseline

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The source specs were written for a hackathon, but the user clarified this is a company project.
- **Decision:** Preserve the specs' P0/P1 technical gates because they protect validity and reproducibility. Raise engineering baseline with lockfile, CI, static checks, typed boundaries, security scanning, negative tests, documented evidence, and honest scope. Do not claim industrial certification or model results that were not actually produced.
- **Consequence:** Extra polish is acceptable only after the offline factory, validators, negative fixtures, and paired tests are green.

## ADR-004 — Offline mock evaluation only in this build

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The evaluation spec allows optional paid provider adapters, but no provider SDK has been audited in this workspace and no user consent for network/spend was given.
- **Decision:** Bundle a deterministic mock adapter that exercises every scoring branch. Keep live evaluation behind `--allow-network`, `--allow-spend` and a positive `--max-usd`; with those flags, the current adapter must still refuse before sending any request. Label every mock artifact `MOCK` and state that zero real models were evaluated.
- **Consequence:** No fabricated model scores, API costs, or provider results can enter reports. Paid evaluation remains explicitly unimplemented.

## ADR-005 — Human visual sign-off remains external

- **Date:** 2026-11-23
- **Status:** Open
- **Context:** Automated SVG/raster checks and a per-pattern contact sheet were produced, but the coding agent's image-reading tool reported no image-input support.
- **Decision:** Do not claim visual legibility certification from OCR or geometry checks alone. Publish the contact sheet and record human visual audit as an outstanding acceptance item.
- **Consequence:** The factory is useful and internally validated, but image readability and domain plausibility require a human reviewer before any external benchmark claim.

## ADR-006 — Validate persisted bytes, never regenerated substitutes

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The original `validate` command regenerated artifacts from saved graphs and compared them. That cannot detect a saved image that differs from its declared hash, a corrupted paired variant, a path-traversal `image_ref`, or inconsistent pair metadata; it also overwrote a report file inside the submitted run.
- **Decision:** `verify_run` inspects the actual saved manifest, tasks, graphs, SVG, PNG and pair files first, with containment/symlink checks, SHA-256 provenance checks, stable SVG `data-*` IDs, endpoint-anchor checks, independent oracle recomputation, and pair-consistency checks. Regeneration is only a secondary cross-check after saved bytes pass. Validation writes a separate `validation_report.json` but never modifies submitted evidence. All oracle programs are registered and fail closed.
- **Consequence:** Tampering is detected with named codes. A party able to rewrite every file including the manifest self-hash can still forge a self-consistent run; this layer is integrity QA, not cryptographic authorship.

## ADR-007 — Diversity must distinguish tags from topology

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The baseline reported "30 distinct graphs" using a tag-bearing semantic graph hash. Tag renaming alone created new hashes, so that number overstated structural variety and would support pseudoreplicated benchmark claims.
- **Decision:** Publish both `tag_distinct_graph_count` and `topology_distinct_graph_count`. The latter groups graphs by WL-4 bucketing and confirms each class with typed NetworkX `MultiDiGraph` isomorphism, ignoring tags/IDs/layout while preserving component types, junctions, port roles/mediums and edge kinds. The legacy `distinct_graphs` field remains only for backward compatibility.
- **Consequence:** The measured 30-task baseline is honestly reported as 30 tag-distinct but 6 topology-distinct graphs. Increasing structural variety requires real compositional rewrites, not renames.

## ADR-008 — Correct MultiDiGraph matching and topology semantics

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** NetworkX passes `edge_match` nested `{edge_key: attributes}` mappings for `MultiDiGraph`. The previous predicate called `.get("kind")` on that mapping, comparing `None` to `None`, so edge kinds and port roles were silently ignored. Junction endpoints also leaked raw junction IDs as role values. The undirected WL projection overwrote parallel-edge attributes, making the prefilter unsafe.
- **Decision:** `multi_edge_match` compares `Counter` multisets of full edge attribute tuples. Endpoint semantics use constant `junction` roles and declared mediums, never IDs. Component type, port interface, junction kind, edge kind, port roles/mediums, direction and parallel multiplicity are structural. Free-text `service` captions and layout are not. The WL prefilter encodes sorted parallel-edge kinds so isomorphic inputs always share a bucket. Per-class representative and member task IDs are saved in the manifest and `diversity.json`.
- **Consequence:** The corrected comparator keeps the measured 6 baseline classes for the six fixed motifs, but would now correctly separate graphs that differ only by edge kind, port roles, direction or parallel-edge multiset. Adversarial relabeling/reordering tests guard the invariant.

## ADR-009 — Bounded typed rewrite grammar with provenance

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** ADR-007 showed that the six hand-authored motifs gave only six topology classes at 30 tasks. Tag renaming cannot increase structural diversity, and unconstrained random graph mutation would produce invalid or physically absurd drawings.
- **Decision:** Keep the six reviewed motifs as the only seeds and apply at most three bounded, typed rewrites per graph (configurable 0-8, default 1-3, component cap 16). Five operators are allowed: inline isolation valve, measurement association, inline control valve, control-loop completion, and explicit valve bypass. Each operator declares domain preconditions and engineering assumptions, uses a deterministic substream keyed by `(seed, attempt, rewrite_index)`, records a hash-chained provenance entry with postcondition checks, and is rejected if unique IDs, endpoint validity or recomputed port occupancy fail. `attach_control_loop` is a dependency-closure rewrite attempted after a successful control-valve insertion. `--fixed-motifs` disables rewrites for exact baseline reproduction.
- **Consequence:** Measured seed-42 30-task run: 30 tag-distinct and 16 topology-distinct graphs, five operators all exercised, bounded rejection reasons recorded. Saved-run verification now recomputes declared counts/diversity and checks rewrite records against graph metadata. These are *drawing* productions, not process-engineering legality claims; no plant state or tuning is inferred.

## ADR-010 — Layout metadata reconciled before question generation

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** A typed rewrite can add or remove process line intersections. Seed motifs declare `crossing_ids` as layout hints, so a valid rewritten graph was rejected when the drawing had a different number of crossings (`junction_not_rendered` / `unintended_junction`). Marker ids are referenced by crossing questions, so they cannot be changed after a question is chosen.
- **Decision:** `prepare_graph_geometry()` runs once before question generation. It records the initial declaration count as stable `intended_crossing_count`, builds a geometry probe, and rewrites `crossing_ids` to exactly the crossings the layout draws. Extra crossings get coordinate-derived ids; stale declarations are dropped only before any question can reference them. The semantic graph hash is unchanged. Routing uses `intended_crossing_count` (not the mutable declaration) so probing and final rendering are deterministic and identical. Saved-run verification now checks declared crossings against rendered geometry with code `crossing_declaration_mismatch`.
- **Consequence:** At seed 42, attempts for 30 accepted tasks fell from 34 to 31 and topology classes rose from 16 to 18. Crossing questions still reference markers that exist in the final drawing. This is layout metadata repair, not an oracle change: the legend defines X markers as non-connected crossings.

## ADR-011 — Topology-aware placement and obstacle-aware routing

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** Rewritten components were placed from mid-point hints without collision checks, and pipes used a fixed midpoint L-route. Across a 30-task run this produced 10 component-box overlaps and 52 segment-through-box intersections, which hurts visual legibility even when validators pass.
- **Decision:** `plan_boxes()` places high process-degree hubs first, keeps reviewed hint positions where possible, and searches a bounded deterministic offset ladder for a collision-free lane (junction hints are obstacles). Routing generates up to 41 deterministic orthogonal alternatives per edge and ranks them by component-interior hits, crossing preservation, length and bend count. Custom waypoints remain authoritative for seed motifs.
- **Consequence:** On the same seed-42 run, component overlaps fell from 10 to 0, segment-through-box intersections from 52 to 15, and rendered non-junction crossings from 2 to 5. Remaining intersections occur on a few seed-motif waypoints and dense rewritten bypass lanes; they are documented visual-review items, not correctness failures.

## ADR-012 — Equal family quotas and first-class pair scoring

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** M2 produced only 1 bypass, 1 instrument and 2 control questions in a 30-task seed-42 run, making per-family accuracy unstable. Pair variants were validated and saved but never scored, so the "layout preserves the answer / topology changes the answer" contract was asserted in metadata only.
- **Decision:** `balance_families` (CLI `--balance-families`, default off to preserve earlier deterministic runs) schedules an equal integer target per enabled family: the largest-deficit family is passed as `preferred_family` to the oracle, and an off-quota result is retried up to five times only when the preferred family still has a deficit and the produced family is already at or above target. The oracle never invents an inapplicable question — it falls back to deterministic rotated order. Manifest records `family_quota` targets/achieved/met, and saved-run verification recomputes all three. Evaluation now scores both members of every saved pair: the base response is reused from the main evaluation, the variant is scored once, and per-pair results report `expected_relation` (equal for `layout_invariant`, different for `topology_counterfactual`), `predicted_relation`, `both_correct`, `relation_correct` and strict `pair_correct`.
- **Consequence:** At seed 42 all 9 families met their equal target (4/4/4/3/3/3/3/3/3) with 3 bounded `family_quota_miss` rejections, 30 accepted in 34 attempts, and 18 topology classes. Pair scoring is mock-only (2 pairs, relation accuracy 1.0, strict pair accuracy 0.5, USD 0.00). Quotas change task content and therefore canonical hashes; existing runs remain reproducible with the default (unbalanced) setting.

## ADR-013 — Report discloses quotas, pair contracts and untested claims

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** Earlier reports showed aggregate mock accuracy but hid family coverage, pair consistency and the boundary between verified and unverified claims. That invites over-reading of benchmark results.
- **Decision:** `report/index.html` now displays saved-run validation status, typed-topology diversity, a per-family target/achieved table, per-pair expected-vs-predicted relation results, and an explicit *Untested / unimplemented claims* block. `summary.json` carries `family_quota`, `pair_metrics`, `saved_run_validation_ok` and `untested_or_unimplemented_claims`.
- **Consequence:** The four standing gaps (no human visual sign-off, no live model call, no independent machine-vision geometry proof, no standards/compliance/deployment claim) are visible in every generated report rather than only in agent prose. Existing report consumers remain compatible because no prior key was removed.

