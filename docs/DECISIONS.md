# Engineering decision record

## ADR-001 — User override on pyDEXPI licensing

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** `PROMPT.md`, `LIBRARIES.md`, `RESEARCH.md`, and `ROADMAP.md` avoid or defer pyDEXPI because upstream code is AGPL-3.0. The user explicitly instructed that licensing need not block the build and that pyDEXPI may be used if needed.
- **Decision:** pyDEXPI is permitted. It will be evaluated against the actual requirement rather than banned by default. If adopted, the exact version, obligations, and integration boundary must still be recorded in `docs/LICENSING.md` and `uv.lock`. If it does not improve determinism, validation independence, or DEXPI interop, the core implementation stays independent.
- **Consequence:** Earlier license-avoidance language is superseded by this explicit user decision. Safety, credential protection, truthful reporting, and offline determinism remain non-negotiable.

## ADR-002 — Repository visibility and remote workflow

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The user requested a GitHub repository for company-oriented work and asked for pushes after each verified milestone.
- **Decision:** Create a private GitHub repository by default. Use `gh` for remote creation and `git` for commits/pushes. Each verified milestone gets a conventional commit and a push. No credentials, `.env` files, generated secrets, or proprietary customer data may be committed. Direct pushes to `main` are explicitly authorized by the owner, overriding the repository template's branch-only default.
- **Consequence:** The remote can be made public later by an explicit owner decision. The local `pyDEXPI_docs/` checkout is reference material and stays untracked/ignored.

## ADR-003 — Company-grade baseline

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The source specs were written for a hackathon, but the user clarified this is a company project.
- **Decision:** Preserve the specs' P0/P1 technical gates because they protect validity and reproducibility. Raise engineering baseline with lockfile, CI, static checks, typed boundaries, security scanning, negative tests, documented evidence, and honest scope. Do not claim industrial certification or model results that were not actually produced.
- **Consequence:** Extra polish is acceptable only after the offline factory, validators, negative fixtures, and paired tests are green.
