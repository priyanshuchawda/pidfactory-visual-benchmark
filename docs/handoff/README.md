# PIDFactory contributor handoff — M19.3 checkpoint

The current release-phase status is tracked in
[FINAL_IMPLEMENTATION_TRACKER.md](FINAL_IMPLEMENTATION_TRACKER.md). This tracker
does not replace this historical checkpoint or its evidence rules.

Snapshot: 2026-11-30; implementation baseline `f66edd601aa9956780ed23d1a6c7d3616e449832`, branch `feature/m18-compositional-grammar`. This is a documentation checkpoint, not a release or a claim that pending tests have passed. Resolve the current branch HEAD and read subsequent commits before working. The owner has paused implementation; follow the next task explicitly authorized by the owner.

## Read in this order

1. [Repository-wide agent contract](../../AGENTS.md) and [README](../../README.md).
2. [Contribution workflow](../../CONTRIBUTING.md) and this index.
3. [Current state and remaining work](WORK_PLAN.md) — start here for decisions and priorities.
4. [Repository and data-flow map](REPOSITORY_MAP.md) — find the correct module before changing code.
5. [Cross-platform setup and isolation](PLATFORMS.md) — particularly important on Fedora, Arch, Ubuntu, macOS or unfamiliar hardware.
6. [Local model and research runbook](EVALUATION_RUNBOOK.md) — model assets, frozen experiments, memory and GPU evidence.
7. [Testing and release acceptance](TEST_RELEASE.md) — economical development checks and extensive final acceptance.
8. [Evidence and session handoff](EVIDENCE.md) — immutable artifacts, reviewer separation, reporting, and restart procedure.

The project-specific specifications at repository root remain the technical contract: [architecture](../../ARCHITECTURE.md), [task data](../../TASKS_AND_DATA.md), [validation](../../VALIDATION.md), [evaluation](../../EVALUATION.md), [rules](../../RULEBOOK.md), [research](../../RESEARCH.md), [libraries](../../LIBRARIES.md), [CLI acceptance](../../CLI_AND_ACCEPTANCE.md). Some were written before local VLM support. Use this handoff and the current code to distinguish historical plans from actual implementation. Do not silently resolve conflicting specs by weakening validation. Record a decision and obtain owner approval for a breaking change.

## Project in one paragraph

PIDFactory creates deterministic synthetic piping and instrumentation diagrams (P&IDs) and visually grounded questions. A typed directed semantic graph is the source of truth, a layout engine renders it to SVG/PNG, executable independent oracle checks derive the answer, validators check graph and actual saved visual bytes, and scoring compares a model response against the reference. Layout-invariant and topology-counterfactual pairs probe robustness. It is a research benchmark, not a plant design or safety certification system. No cloud inference is authorized; real local model inference is already demonstrated.

## Non-negotiable rules

- Protect Windows workflows and historical evidence. An additional OS or GPU backend gets its own launcher, environment/profile, telemetry and test evidence; do not replace Windows files or make platform-specific defaults global.
- Do not reset, force-push, overwrite uncommitted work, delete historical branches, merge to main, publish artifacts or grant access without authorization. Use an isolated branch/worktree.
- Do not change reference answers after seeing predictions. Do not bypass validators to increase acceptance. Do not call mock responses model results.
- Do not start heavy model downloads, experiments, full tests, or cloud requests just because the project is available. Use the approved scope and resource budget.
- The repo metadata currently declares a proprietary license. Do not call this an open-source release or publish it until licensing, third-party notices and owner authorization are resolved.
- `runs/` is ignored. A fresh clone will NOT necessarily have the owner's M14 source run or verbose M19 logs. A committed evidence excerpt is not a substitute for complete saved-run artifacts. Request the hash-verified source archive if missing; do not recreate an allegedly identical historical dataset from today's generator.

## First-session procedure

Check `git status --short --branch`, `git log -5 --oneline`, the active branch and origin. Record OS, CPU, GPU, Python, uv, graphics dependencies, free RAM and disk. Read the relevant docs and source. Check local/remote divergence without resetting anything. If the task is an evaluation-only handoff, do not edit code at all unless an actual blocker requires a separately approved fix. Return a short handoff note with evidence, blockers and the next smallest task.
