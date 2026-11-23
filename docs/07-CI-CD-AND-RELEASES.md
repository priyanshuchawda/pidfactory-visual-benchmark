# 07 — CI/CD, repository rules and releases

## Repository settings (set once in GitHub UI)

- Default branch `main`. Enable Issues. Configure repository **ruleset** or branch protection for `main`: require a PR, require status check `quality`, block force pushes and deletions, and prevent bypass where your plan/permissions allow.
- Human review is strongly recommended for all high-impact PRs; if solo and GitHub doesn't permit self-approval, at minimum keep protected CI and require explicit owner merge decision. Do not claim you have a reviewer when none exists.
- Enable automated dependency update PRs; review lockfile changes, changelogs and tests. Use security advisories/secret scanning if available for your plan.
- Require CODEOWNERS review for security and CI/workflow changes where supported. This repository ships an example file; adjust GitHub usernames/teams before enabling.

## CI contract

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`, using least-privileged token and SHA-pinned actions. It installs a declared Python version, restores from the committed lockfile and checks formatting, linting, types, unit tests and package build. **CI will fail until `uv.lock` exists and is current**; generate it with `uv lock` during setup. It intentionally does not execute privileged deployment on untrusted PRs.

Mandatory project checks (adjust when project requirements change):

```bash
uv sync --locked --dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
uv build
```

For production services, add integration/e2e, security scanning, schema migrations, smoke tests, load tests and supply-chain checks **as applicable**; don't pretend this minimal CI covers everything. For multiple Python versions/OSes, use a test matrix aligned with the support policy. Protect deployment jobs with environments and manual approvals.

## Action pins and updates

GitHub recommends pinning actions to exact commit SHAs. A SHA can become stale; periodically update after reviewing upstream release notes, permissions and changelog. Keep an explanatory release version comment next to each SHA. Update checkout and uv setup actions together when runner/runtime requirements change. Untrusted PR code must not receive deployment secrets or write tokens.

## Versioning and releases

- Choose semantic versioning for libraries with public compatibility contracts; applications may use date/build versions if documented. Communicate breaking changes.
- Before release: changelog, release notes, tests across supported environments, dependency/credential review, migration and rollback plan, license, provenance, artifact smoke test.
- Tag from an approved commit, build once, publish through a protected release workflow only with authorization. Prefer short-lived/OIDC trusted publishing to static long-lived publication tokens when supported.
- After release: smoke test, monitor errors/performance, be ready to rollback code, flag, or data changes according to the migration strategy.

## Merge queue caveat

If enabling a GitHub merge queue, extend CI triggers to include `merge_group` and verify required check names. Without it, GitHub may wait indefinitely for checks that never run. Branch protection support differs by repository/plan; verify settings rather than claiming enforcement.
