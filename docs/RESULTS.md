# Research evidence and results

[Documentation home](README.md) · [Evaluation protocol](../EVALUATION.md) · [Validation](../VALIDATION.md)

This guide separates generated data, automated verification, genuine model inference and review. Each collection retains its original provenance; counts from different protocols are not combined.

## Generated benchmark collections

| Collection | Evidence | Interpretation |
| --- | --- | --- |
| [Foundational development](evidence/research_v4_common_development_20261203/README.md) | 96 accepted tasks from 244 attempts; 45 typed topology classes; 5 layout variants | Saved-artifact validation passed; limited shortcut screen; not a fully independently reviewed benchmark |
| [Primary 64](evidence/final_evaluation_v1/README.md) | 64 unique image-question requests, 8 capability groups | Frozen pilot workload derived from the foundational set |
| [Advanced diagnostic candidate](evidence/advanced_diagnostic_v1/README.md) | 63 requests, 16 matched direction pairs; graph-backed splits have zero typed-topology overlap | Prepared research package; masked cases and the large shared witness are development-only; no new inference |
| [Industrial capability gallery](evidence/industrial_capability_v2_gallery/README.md) | Current v2 run: 3 accepted from 4 attempts, 23 components each, 2 typed topology classes | Structural generation demonstration, not new model measurements |
| [CAD appearance controls](evidence/final_evaluation_v1/cad_style_controls_frozen/README.md) | 11 matched pairs | Same underlying graph/question across appearance conditions; no new model measurements |

## Frozen primary model experiment

| Model | Strict correct | Semantic correct | Exact response format |
| --- | ---: | ---: | ---: |
| Qwen3-VL-2B-Instruct | 40/64 | 40/64 | 58/64 |
| InternVL3.5-8B-Instruct | 43/64 | 47/64 | 53/64 |
| SmolVLM2-2.2B-Instruct | 20/64 | 27/64 | 51/64 |
| Gemma 4 E2B-it | 32/64 | 32/64 | 64/64 |
| Gemma 4 E4B-it | 47/64 | 47/64 | 64/64 |

All five configurations completed 64 requests with zero infrastructure failures according to the archived [comparison](evidence/final_evaluation_v1/multi_model_primary64_comparison.md). Strict and semantic parsing measure different response contracts. There are eight questions per capability; the 16-request inherited holdout overlaps development in typed topology. These are descriptive results, not stable rankings. Model preprocessing and execution hardware differ; latency is not directly comparable.

The [evaluation run log](evidence/FINAL_EVALUATION_RUN_LOG.md) records request hashes, pinned revisions, scoring and artifact availability. The [historical six-model comparison](evidence/model_comparison_dev_v4/README.md) used another protocol and must remain separate.

## Validation and visual evidence

- [Engineering reference](ENGINEERING_REFERENCE.md) and [rule registry](RULE_TRACEABILITY.json): implemented and candidate rules with scope and sources.
- [Automated verification history](VALIDATION_EVIDENCE.md): recorded tests and CLI checks, tied to their original checkpoints.
- [SVG reconstruction audit](evidence/research_v4_svg_reconstruction_audit_v1/README.md): exact typed-relationship reconstruction on 61/96 SVGs; not independent PNG interpretation or answer verification.
- [Compact-arrow probe](evidence/svg_compact_arrow_repair_probe_v1/README.md): 10/11 previously incomplete cases reconstruct exactly from freshly rendered SVGs after repair.
- [Blind review package](evidence/human_review_common_development_v1/README.md): 101 answer-free items prepared; independent responses have not been collected.
- [Evidence browser](RESEARCH_STUDIO.md): local inspection interface containing owner-side answers, not a model-facing export.

## Interpretation

A saved-byte pass means the implemented checks accepted the persisted artifacts. It does not establish complete visual answerability, human agreement, standards conformity or freedom from all shortcuts. The development results should guide stronger experiments, not be treated as proof of industrial readiness.

For frozen datasets use their allowlists and exact artifact hashes. Do not provide repository evidence files, this report, reference answers, or owner mappings to models under an image-only protocol.
