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

## ADR-004 — Offline mock evaluation only in this build

- **Date:** 2026-11-23
- **Status:** Accepted
- **Context:** The evaluation spec allows optional paid provider adapters, but no provider SDK has been audited in this workspace and no user consent for network/spend was given.
- **Decision:** Bundle a deterministic mock adapter that exercises every scoring branch. Keep live evaluation behind `--allow-network`, `--allow-spend` and a positive `--max-usd`; with those flags, the current adapter must still refuse before sending any request. Label every mock artifact `MOCK` and state that zero real models were evaluated.
- **Consequence:** No fabricated model scores, API costs, or provider results can enter reports. Paid evaluation remains explicitly unimplemented.

## ADR-005 — Human visual sign-off remains external

- **Date:** 2026-11-23
- **Status:** Open
- **Context:** Automated SVG/raster checks and a per-pattern contact sheet were produced, but the coding agent's image-reading tool reported no image-input support.
- **Decision:** Do not claim visual legibility certification from OCR or geometry checks alone. Publish the contact sheet and record human visual audit as an outstanding acceptance item.
- **Consequence:** The factory is useful and internally validated, but image readability and domain plausibility require a human reviewer before any external benchmark claim.
