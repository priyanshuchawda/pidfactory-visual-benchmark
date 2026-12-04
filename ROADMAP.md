# Development direction

[Product vision](docs/VISION.md) · [Research evidence](docs/RESULTS.md) · [Documentation](docs/README.md)

PIDFactory is designed to grow from a reliable graph-grounded generator into a capability-oriented visual evaluation system. The priorities below describe the direction, not promised delivery dates or completed features.

| Direction | Intended outcome |
| --- | --- |
| Structural generation | More meaningful process topologies and combinations, not merely more tag assignments |
| Visual fidelity | Dense but legible technical imagery, reliable port routing and explicit crossing semantics |
| Capability-driven task design | Construct tasks around reasoning operations, answer balance and controlled interventions |
| Evidence verification | Stronger reconstruction and image-level answerability checks, plus independent review |
| Model evaluation | Frozen, topology-disjoint workloads with matched controls and reproducible scoring |
| Research interface | Inspect examples, compare failure modes and explore experiment evidence without leaking keys |

## Engineering priorities

Protect deterministic generation, saved-artifact validation and the zero-key offline workflow. Broaden coverage only when acceptance checks continue to reject invalid candidates. Separate exploratory stress tests from fixed evaluation sets. Track topology diversity separately from tag diversity, and distinguish structural complexity from calibrated difficulty.

## Research quality gates

- Graph and question semantics agree under independent recomputation.
- The delivered visual artifact preserves the required relationships and readable evidence.
- Controlled pairs preserve or change answers as declared.
- Model-facing exports exclude ground truth and provenance.
- Comparative measurements use frozen inputs, declared settings and transparent denominators.
- Independent review and stronger shortcut audits precede claims about generalization.

The detailed implementation and test history belongs in the [engineering work plan](docs/handoff/WORK_PLAN.md) and [implementation tracker](docs/handoff/FINAL_IMPLEMENTATION_TRACKER.md). See [contribution guidance](CONTRIBUTING.md) for how to extend the system.
