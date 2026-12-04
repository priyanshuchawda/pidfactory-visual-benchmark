# PIDFactory research positioning

[Documentation home](README.md) · [Research evidence](RESULTS.md)

This document separates established methods from current implementation and proposed work. It does not claim novelty, model performance or industrial certification.

## Established methods relevant to this project

- **Design objective:** reusable generation of graph-grounded synthetic diagrams, questions and independently verified answers, with meaningful controlled variation and sufficient visible evidence.

- **Executable question programs and diagnostic labels:** CLEVR represents natural-language questions with functional programs, enabling precise operation labels and bias analysis. PIDFactory already stores executable oracle program/arguments; capability labels should describe intended probes without pretending one item isolates one capability. [CLEVR](https://cs.stanford.edu/people/jcjohns/clevr/)
- **Structured scene/graph semantics, balance and diagnosis:** GQA provides scene graphs, structured question semantics, reduced answer priors, and diagnosis by question type, answer type, reasoning steps and difficulty. Family quotas in PIDFactory do not yet guarantee Boolean answer balance. [GQA](https://cs.stanford.edu/people/dorarad/gqa/)
- **Complementary examples:** VQA v2 collected similar images for the same question with different answers to reduce language-prior shortcuts. PIDFactory’s topology-changing pairs use a related experimental pattern, but the pair intervention still needs independent graph and image validation; this technique is established. [VQA v2 paper](https://openaccess.thecvf.com/content_cvpr_2017/html/Goyal_Making_the_v_CVPR_2017_paper.html)
- **Graph perception and graph reasoning are separable failure sources:** VisionGraph evaluates graph connectivity and shortest-path problems and reports that graph perception errors affect downstream reasoning. Its text graph diagnostic is relevant to PIDFactory’s existing `GRAPH_QUESTION` condition, which must remain a separate diagnostic condition. [VisionGraph](https://proceedings.mlr.press/v235/li24ab.html)
- **Paired visual edits and process-sensitive measurement:** GraphVerse evaluates visual graph perception/reasoning/text graph reasoning across single and paired images and proposes process-sensitive metrics. PIDFactory’s layout/counterfactual pairs are an existing base, not a novel technique by themselves. [GraphVerse](https://aclanthology.org/2026.emnlp-main.1989/)
- **Visual evidence localization:** DRAGON predicts evidence boxes for supporting diagram elements and stresses that answer accuracy alone does not prove visual grounding. PIDFactory stores selected graph IDs and node-region boxes today; route, arrow, line and negative-evidence regions are not yet fully annotated. [DRAGON](https://arxiv.org/abs/2604.25231)
- **P&ID graph extraction and QA already exist in prior work:** PID2Graph provides P&IDs paired with graph structures; PIDQA builds graph-backed P&ID question answering. Therefore, “P&ID graphs + questions” is not by itself a novelty claim. PID2Graph’s released data is 9.3 GB and lists CC BY-SA 4.0; this project does not download or incorporate it in this phase. [PID2Graph](https://zenodo.org/records/14803338), [PIDQA](https://www.mdpi.com/2504-4990/7/2/39)

## Historical implementation checkpoint (2026-12-01)

The repository has typed graph generation, bounded rewrites, executable questions, graph diversity metrics, independent oracle recomputation, rendering and saved-byte checks, layout/counterfactual pairs, blind export and local model-evaluation interfaces. M19.3 was prepared but not executed because its original source run is unavailable. This continuation adds a 15-capability taxonomy, pattern and oracle-program allowlists, requested capability as the primary task label, and explicit rejection of `distractor_resistance` until an operation exists. It retains the motif-first generator and legacy profiles; it is not yet constructive capability-first synthesis.

## Research contribution and limits

The proposed contribution is an engineering-diagram diagnostic factory that binds a requested capability to feasible graph structures, executable operations, answer classes, visual controls, paired experiments, and saved evidence. This is a proposed combination and engineering contribution, not a claim that its ingredients are new.

The current `diagnostic_v3` implementation remains a first step: it selects among existing motifs and question families, enforces allowlisted oracle program IDs, schedules Boolean answer targets for supported operations, and records bounded candidate failures. The 12-task pilot has 12 unique graph identities but 10 typed topology classes; 6 pairs comprise 5 layout-preserving and 1 topology-changing pair. Crossing and branch Boolean cases are balanced in this pilot, while bypass and path subsets are not. The pilot does not guarantee human readability, isolate a single causal capability, calibrate three difficulty axes, annotate all route evidence, or cover the 15 capabilities. See the dated [capability coverage matrix](evidence/diagnostic_v3_2026-12-01/CAPABILITY_COVERAGE.md), [P0 audit](evidence/diagnostic_v3_2026-12-01/P0_FOLLOWUP_AUDIT.md), and [operation-targeted pilot report](evidence/diagnostic_v3_2026-12-01/OPERATION_TARGETED_PILOT.md).
