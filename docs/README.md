# PIDFactory documentation

[Project overview](../README.md) · [Product vision](VISION.md) · [Research evidence](RESULTS.md)

The documentation is organized by purpose. Read the overview and the guides relevant to your role; dated experimental and engineering records remain available for reproducibility.

## Understand the product

| Document | Purpose |
| --- | --- |
| [Vision](VISION.md) | Motivation, users, design principles and research direction |
| [Architecture](../ARCHITECTURE.md) | System boundaries and technical contracts |
| [Development direction](../ROADMAP.md) | Product and research priorities |
| [Research positioning](RESEARCH_POSITIONING.md) | Related work and contribution boundaries |
| [Research references](../RESEARCH.md) | Domain and benchmark literature |

## Use the factory

| Document | Purpose |
| --- | --- |
| [User guide](USAGE.md) | Setup, CLI, artifacts and local evaluation |
| [Tasks and data](../TASKS_AND_DATA.md) | Question taxonomy and schemas |
| [CLI acceptance](../CLI_AND_ACCEPTANCE.md) | Command and verification contracts |
| [Platform guide](handoff/PLATFORMS.md) | Environment and hardware isolation |
| [Research studio](RESEARCH_STUDIO.md) | Local exploration of archived evidence |

## Understand correctness and evaluation

| Document | Purpose |
| --- | --- |
| [Validation](../VALIDATION.md) | Independent checks and quality gates |
| [Evaluation](../EVALUATION.md) | Scoring, inputs, controls and comparability |
| [Rulebook](../RULEBOOK.md) | Scoped rule definitions |
| [Engineering reference](ENGINEERING_REFERENCE.md) | Standards context and limitations |
| [Grammar expansion](GRAMMAR_EXPANSION.md) | Generation and variation design |
| [Research evidence](RESULTS.md) | Curated datasets, model results and visual examples |
| [Evidence directory](evidence/) | Versioned experiment artifacts and reports |

## Develop and maintain

- [Contribution workflow](../CONTRIBUTING.md), [agent contract](../AGENTS.md), [repository map](handoff/REPOSITORY_MAP.md), [handoff index](handoff/README.md)
- [Test strategy](TESTING_STRATEGY.md), [release verification](handoff/TEST_RELEASE.md), [evaluation runbook](handoff/EVALUATION_RUNBOOK.md), [evidence protocol](handoff/EVIDENCE.md)
- [Architecture decisions](DECISIONS.md), [dependency notices](LIBRARY_NOTICES.md), [dependency strategy](../LIBRARIES.md)
- [Engineering playbook](#engineering-playbook) and [templates](#templates)

The [implementation tracker](handoff/FINAL_IMPLEMENTATION_TRACKER.md) and [work plan](handoff/WORK_PLAN.md) are internal engineering records, not the product narrative. Historical policies and review bundles are indexed in the [archive](archive/README.md); the original visual review and continuation records are preserved in the [evidence archive](evidence/visual_repair_bundle/source_review/).

### Engineering playbook

- [issue to merge](01-ISSUE-TO-MERGE.md)
- [python code](02-PYTHON-CODE.md)
- [architecture](03-ARCHITECTURE.md)
- [testing](04-TESTING.md)
- [security](05-SECURITY.md)
- [github automation](06-GITHUB-AUTOMATION.md)
- [ci cd and releases](07-CI-CD-AND-RELEASES.md)
- [operations](08-OPERATIONS.md)
- [review and delivery](09-REVIEW-AND-DELIVERY.md)
- [decisions and exceptions](10-DECISIONS-AND-EXCEPTIONS.md)
- [anti patterns](11-ANTI-PATTERNS.md)
- [sources](12-SOURCES.md)
- [api and data contracts](13-API-AND-DATA-CONTRACTS.md)
- [agent session handoff](14-AGENT-SESSION-HANDOFF.md)

### Templates

- [Architecture decision](ADR.template.md)
- [Project brief](PROJECT_BRIEF.template.md)
- [Task plan](TASK_PLAN.template.md)

## Documentation conventions

Use present tense for demonstrated features, explicit research language for proposals, and immutable dated records for experiments. Link claims to evidence rather than copying historical status into the overview. Keep reference keys and audit-only artifacts out of model-facing exports. A future result should update the relevant evidence guide, not rewrite past experiments.
