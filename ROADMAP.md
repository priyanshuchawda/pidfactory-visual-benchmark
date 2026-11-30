# Agent implementation roadmap and prioritization

> Historical P0–P3 planning document. Current M19.3 checkpoint, remaining milestones and open gates: [docs/handoff/WORK_PLAN.md](docs/handoff/WORK_PLAN.md). Do not repeat completed work or treat historical dates as current verification.

**Hackathon timeline:** public event lists submission deadline **December 6, 2026** and finale December 20. Current research date Nov 23, 2026. Verify organizer portal for any updates. Timebox strictly; don't trade away valid P0 task evidence for unproven advanced features.

## P0 — Functional, completely offline vertical slice (must complete first)

**Deliverables:** installable Python project, docs, `pidfactory demo --offline`, one carefully scoped educational process pattern with typed ports, source graph, deterministic SVG and PNG, one executable graph-question oracle, geometry/answerability check, JSONL task package, mock scorer and static report. Include nontrivial negative test.

**Acceptance:** run from clean setup; inspect visual output; repeat seed with same normalized hash; zero API calls. If P0 fails, stop expanding architecture and fix it.

## P1 — Full credible benchmark factory (highest scoring work)

- 5–8 reviewed/explicitly limited process patterns, grammar composition, small connected graphs.
- Six task categories; deterministic oracles, known answers, question quality and answer class balancing.
- Visual variation that preserves topology; graph changes that flip known answers; pair manifests.
- Strong independent geometry checks, negative fixtures and human review evidence.
- Deduplication/canonical graph identifiers, bounded attempt loops, rejection histogram, stratification.
- Distinct fixed benchmark and exploratory stress splits.
- CLI commands `generate`, `validate`, `evaluate --provider mock`, `report`; README and research/limitations.

**Acceptance:** meet `CLI_AND_ACCEPTANCE.md` with real artifacts and evidence. Prefer 30 thoroughly valid tasks over 500 questionable ones.

## P2 — Useful comparative research and integration

- Optional real model adapters when API keys/budget provided, batch/evaluation caching, retry policies, hard spend cap.
- Better static report and error taxonomy with visual excerpts and case studies.
- Larger pattern library or more advanced ELK layout only when all P1 invariants persist.
- Limited human engineering review and detailed traceability of reviewed vs unreviewed rules.
- One preregistered, fair comparison of two or more advanced multimodal models if credentials, access and budget exist; otherwise correctly state no live results.

## P3 — Stretch goals, never at expense of P0/P1

- Adaptive difficulty after measured model failure, reported separately from fixed leaderboard.
- Automated semantic graph reconstruction from rendered paths for additional independent validation.
- DEXPI import/export (ensure proper license, validation and schema support).
- Screenshot-like noise robustness only when image evidence remains sufficient.
- Full graphical UI, advanced editor, elaborate deployment.

## Decision gates

- **Gate 1:** Is image answerability demonstrable at the final output PNG size? If no, stop and repair renderer/questions.
- **Gate 2:** Do deliberate invalid diagrams get rejected, including line crossing/incorrect port cases? If no, improve validity.
- **Gate 3:** Does changing seed produce genuine graph/task diversity? If no, improve grammar before image count.
- **Gate 4:** Do paired tests show known answer invariance/change? If no, don't claim diagnostic benchmark.
- **Gate 5:** Can we fairly evaluate a model without leaking answer key? If no, fix adapter boundaries before live calls.

## Competitive positioning

Use Innodata's documented benchmark principles: **seeded generation; construction-derived answers; balanced hard distinctions; controlled variation; interpretable failure taxonomy**. Differentiate our proposed project with P&ID domain-specific typed graph patterns, visible topological counterfactuals and independent geometry verification. Never claim it's a novel invention of all these methods or a production-grade industrial CAD package.

## Submission checklist (verify live portal)

- [ ] Public repository with real runnable source
- [ ] Clean installation, CLI help, sample command
- [ ] Generator and evaluator are repeatable
- [ ] Sample SVG+PNG and JSONL tasks
- [ ] Validity/rule coverage evidence and negative tests
- [ ] Multiple reasoning variations and counterfactual case
- [ ] Actual, honest model evaluation results if available; otherwise distinguish demo mocks
- [ ] Model strengths/weaknesses, limitations, costs, validation reject rates
- [ ] Architecture, study methodology and citations
- [ ] Demo video
- [ ] Organizer's mandatory slide deck template (per Nov 19 explainer; check portal)
- [ ] No secrets/passwords/access tokens committed
- [ ] Synthetic test-only/safety caveat visible
