# Contributing

1. Read `AGENTS.md` and the docs relevant to your change.
2. Open or select an issue with observable acceptance criteria. Discuss major design/data/security changes first.
3. Work on a dedicated short-lived branch; never push straight to `main`.
4. Write focused tests and code. Use small meaningful Conventional Commits and avoid unrelated changes.
5. Run all relevant local gates and review the diff. Keep secrets and generated artifacts out of Git.
6. Open a PR using the template, link the real issue, explain test evidence and risk. Address CI and review feedback.
7. Merge only after required checks, review and owner authorization. Verify after merge and close/link follow-ups.

Local commands:

```bash
uv lock
uv sync --locked --dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
uv build
```

For an existing project, prefer its established quality checks rather than installing duplicate tools. Security vulnerabilities should be reported privately to maintainers, not disclosed in public issues with exploit details.
