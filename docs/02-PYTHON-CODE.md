# 02 — Python engineering standards

## General guidance

Favor **clear > clever**, **explicit > implicit**, **simple > abstract**, **tested behavior > metrics**. Follow PEP 8, common Python idioms, readability, and repository conventions. Treat each guideline as a default, not an excuse to break backward compatibility or create unnecessary churn.

| Area | Default requirement | Common failure to avoid |
|---|---|---|
| Naming | `snake_case` for variables/functions/modules, `PascalCase` classes, `UPPER_CASE` constants | vague `data2`, `helper`, unclear abbreviations |
| Types | Annotate public functions, module interfaces and nontrivial return values; prefer modern builtin generics; use `Protocol`/`TypedDict`/dataclasses where apt | `Any` spread everywhere, casts masking errors |
| Functions | One clear responsibility; few arguments; explicit return type at boundaries | giant God functions, boolean-flag jungles |
| Docs | Explain public behavior, invariants, units, exceptions, side effects; focus comments on **why** | restating code in comments, obsolete docstrings |
| Errors | Use specific exceptions; add meaningful context; preserve cause with `raise ... from exc` | bare except, swallowing exceptions, broad retry |
| Resources | `with` context managers, close connections/handles, bounded work | leaked file descriptors, unbounded queues |
| Files | `pathlib.Path`, encoding=`utf-8`, safe paths, atomic writes when needed | ad-hoc string path concatenation |
| Data | explicit schemas at boundaries, validate external data, distinguish absent/null/empty | assuming API keys always present |
| Time | timezone-aware datetimes in UTC internally; documented conversions at edges | naive UTC/local mixing |
| Numbers | `Decimal` for exact financial decimals, suitable precision and units elsewhere | floats for money without clear policy |
| Logging | module logger, safe structured context, levels and correlation IDs | `print` debugging in core logic, tokens in logs |
| Imports | standard library / third-party / local; no star imports, no hidden import side effects | circular dependencies, costly work on import |
| Security | parameterized SQL, safe subprocess calls, dependency discipline | `eval` on input, `shell=True` with unsafe data |

## APIs and control flow

- Define contracts with type hints and precise docs. Choose return values vs. exceptions consistently; don't return `None` secretly on failures.
- Avoid shared mutable default arguments (`def f(items=[]): ...`); use `None` or immutable defaults. Avoid mutable global singletons when testability matters.
- Keep simple transforms pure. Separate side effects into adapters. Make functions deterministic where feasible.
- Use dataclasses for simple records and richer validation at trust boundaries only when justified. Do not invent base classes/interfaces for hypothetical future use.
- Preserve backwards compatibility of public functions and serialized formats, or document a breaking change and migration.
- Avoid premature async; when async is used, apply per-call timeouts, cancellation and concurrency limits; don't block event loops with sync I/O.
- Prefer explicit result ordering where stable output is important. Never depend on filesystem/dict/set iteration accident when semantic ordering matters.

## Dependency hygiene

- `pyproject.toml` is the canonical project metadata/config. Keep runtime and dev dependency groups separate. Use `src/` layout for distributable libraries/apps where appropriate.
- Use exactly one primary package manager/lockfile per repository. This starter uses `uv` and commits `uv.lock`; don't simultaneously maintain contradictory Poetry/Pipenv/uv lockfiles.
- Prefer stdlib when sufficient. New runtime deps need justification: purpose, license, security posture, maturity, ongoing maintenance, package size/cost, alternatives and tests.
- Pin and reproduce **resolved** dependency graph in applications with a lockfile; libraries may use compatible ranges in package metadata and a lockfile for development. Avoid universal exact pins for library consumers.
- Don't introduce platform-specific code in cross-platform projects without checking Windows/Linux behavior.

## Configuration and secrets

- Nonsecret config via documented env vars and validated defaults; secrets via environment/secret manager; never hardcode or commit credentials.
- Provide `.env.example` with placeholder names only. Do not log full config or exception messages containing secrets.
- Defaults must be safe (no debug in production, no wildcard CORS, explicit network timeouts). Production configs should fail closed when required inputs are absent.

## Style and review

- Run Ruff formatter/linter as configured; avoid competing formatters. Type-check meaningful code. Don't blanket-ignore typing/lint; scope every exception and explain.
- Don't create a `utils.py` dumping ground or a single `core.py` with dozens of unrelated responsibilities. Favor modules named by capability.
- Use clear contracts before refactoring. Change behavior and refactor separately when possible. Keep diffs minimal and reviewable.
