# Contributing to PIDFactory

[Documentation home](docs/README.md) · [Product vision](docs/VISION.md)

Read [AGENTS.md](AGENTS.md) and the [current handoff](docs/handoff/README.md). This repository is currently proprietary in package metadata; contribution or publication does not grant a new license. Obtain maintainer authorization before public release, redistribution or large external data/model uploads.

## Start and coordinate

1. Read the current [work plan](docs/handoff/WORK_PLAN.md), actual source and test files. Verify Git status, current SHA and intended base; resolve the current main and feature-branch state rather than assuming a historical checkpoint is current.
2. Agree on a real issue/task and observable acceptance criteria, explicit non-goals, compute budget and permissions. Discuss major design, data, security, licensing or shared platform changes first.
3. Use a dedicated short-lived branch or worktree for each contributor/agent. Preserve uncommitted changes. Never push straight to main, force-push, reset, delete, merge or publish without explicit authorization.
4. Keep changes focused. Python 3.13, uv lock, typed interfaces, deterministic graphs, independent truth, fail-closed validation and original scoped symbols are core contracts. Use small meaningful Conventional Commits.
5. Run risk-based checks, inspect diff, record actual command/exit/duration/evidence. Open a PR using the template if authorized; link the real issue, explain limitations and request review. Merge only after required checks, review and explicit owner approval.
6. End with a durable [handoff record](docs/handoff/EVIDENCE.md) including next task, blockers and deferred tests.

## Adding support for a different operating system or GPU

Read [cross-platform guide](docs/handoff/PLATFORMS.md). Fedora, Arch, other Linux, macOS and new accelerator support must be additive: new platform-specific launcher/config/docs/evidence, not replacement of the existing Windows runner, baseline configs or historical output. Keep shared domain/oracle/validation logic common. Any necessary shared portability modification needs a separately justified small patch with compatibility tests. Do not globally install dependencies, change system drivers/TDR, use hard-coded paths or assume Linux/Windows GPU counters are equivalent. Report only platforms actually tested.

## Local checks

```sh
uv sync --locked --dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -q -m "not integration and not slow and not research"
```

Start with targeted tests for changed contracts. Use the [risk-based test strategy](docs/TESTING_STRATEGY.md) and [release matrix](docs/handoff/TEST_RELEASE.md). Full pytest and build/release acceptance are deliberate checkpoints; never weaken tests or hide failures to save time. Docs-only changes need documentation integrity checks, not model runs. Do not regenerate historical evidence or run costly research without an approved budget.

## Models, data, and security

Follow the [evaluation runbook](docs/handoff/EVALUATION_RUNBOOK.md). Model weights/vision projectors, local caches, credentials, raw private mapping and bulk runs stay out of Git. Pin model revision and checksums, preserve failures and exact frozen inputs, use loopback/offline inference, and distinguish GPU probe from actual GPU execution. No paid cloud calls are authorized; the cloud adapter remains a placeholder. Report security issues privately to maintainers, not publicly with exploit details. Verify licensing of third-party assets and never copy proprietary standards figures. Diagrams are synthetic evaluation fixtures, not industrial design/safety documents.

See [repository map](docs/handoff/REPOSITORY_MAP.md) for all major files, [handoff index](docs/handoff/README.md) for documentation precedence, and [evidence protocol](docs/handoff/EVIDENCE.md) for reproducibility and independent reviewer isolation.
