# Generalized series/parallel dependency-family showcase

Seed: `23`. This gallery contains 4 distinct monotone series/parallel dependency structures and 24 validated truth-table variants. Every answer is computed from the compiled typed graph and checked against the declared dependency expression. The manifest records graph/image hashes and validation outputs.

`behavioral_baselines.json` contains exact state-only heuristic scores, including majority, single-variable, and forward-count rules. It also contains two explicitly synthetic prediction vectors with equal 87.5% item accuracy but different answer-preserving consistency. These are calculations over oracle vectors, not model predictions. The family scorer separately reports item accuracy, complete-family success, pivotal intervention accuracy, answer-preserving strict correctness, raw consistency, and closest heuristic response patterns.

These development examples do not establish independent answerability, model performance, or research novelty. Intervention types are currently limited to direction changes on junction-to-junction process edges.
