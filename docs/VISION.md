# Product vision

[Documentation home](README.md) · [Architecture](../ARCHITECTURE.md) · [Research evidence](RESULTS.md)

## The problem

A vision-language model can recognize a pump, read a tag and still fail to determine which equipment is reachable along a particular process route. Engineering schematics combine symbols, geometry, text, direction and topology in a way that exposes the difference between visual recognition and relational reasoning.

A static collection of manually labeled questions makes it difficult to isolate these failures or produce systematically controlled new examples. PIDFactory is designed as a reusable benchmark factory rather than a one-time dataset.

## Product objective

Given a target reasoning operation and a generation configuration, create a synthetic diagram with sufficient visible evidence, a precise question, an executable reference answer and a traceable record of validation. The larger vision is to make the factory capability-driven: specify what to test, construct meaningful graph variations, and measure what changes in model behavior.

## Intended users

| User | Intended value |
| --- | --- |
| Multimodal model researchers | Controlled visual reasoning experiments and failure analysis |
| Evaluation engineers | Reproducible task generation, validation and scoring |
| Dataset teams | Structured variation and traceable answer provenance |
| Technical AI developers | Stress tests for diagram perception and relational reasoning |

## Design choices

- **Generate semantics before pixels.** Equipment, ports and typed connections form the canonical representation; visual variation is explicit rather than guessed from images.
- **Ground answers in programs.** The target model is never responsible for authoring its own reference answer.
- **Validate artifacts, not intentions.** Check saved graph and visual data, reject invalid candidates, retain the reason and distinguish automated validation from human review.
- **Measure behavior through contrasts.** Use layout-invariant pairs, topology changes and matched interventions to investigate whether predictions track evidence.
- **Keep evaluation reproducible.** Freeze requests and model settings; separate owner-side keys, inference requests and scoring artifacts.

## Research direction

The current implementation supports offline generation, several graph and rendering profiles, executable question families, archived pilot inference, and separately prepared advanced diagnostics. The long-term direction is broader compositional graph coverage, stronger image-level evidence verification, independent review, topology-disjoint evaluation, and a richer research interface. See the [development direction](../ROADMAP.md).

## Boundaries

PIDFactory evaluates synthetic visual reasoning. It is not a plant-design application, a certification mechanism, or a replacement for engineering review. No claim of research novelty, calibrated difficulty, model superiority or real-world generalization follows from the existence of the generator alone.
