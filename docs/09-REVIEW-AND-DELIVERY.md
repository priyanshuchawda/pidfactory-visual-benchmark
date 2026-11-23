# 09 — Reviews, PR quality and final delivery evidence

## Code review rubric

Reviewer/agent examines **correctness**, edge cases, testing, security, data handling, backwards compatibility, architecture, dependencies, performance, docs and operability. Prioritize correctness over personal style. Ask whether a simpler implementation could satisfy the same issue. Check unexpected generated changes and diff size.

**Severities:**

- `BLOCKER`: auth/data loss, security exposure, provable wrong behavior or failing required checks. Must fix.
- `MAJOR`: important reliability, correctness or major maintainability risk. Usually fix before merge.
- `MINOR`: localized readability/documentation/test gap. Can resolve now or track.
- `NIT`: optional style preference already handled by linters. Don't block over nits.

Agent reviews are useful as a second check, **not a substitute for independent approval** when required by repo policy.

## Final report template

```markdown
### Outcome
- Implemented: <observable behavior and files>
- Scope not included: <out of scope>

### Git/GitHub
- Issue: <real URL/number or 'not created—no remote permission'>
- Branch: <actual branch or local-only>
- Commits: <real hashes, if any>
- PR: <real URL/status or 'not opened'>
- Merge: <not attempted / approved and completed / blocked>

### Verification (executed commands only)
| Command | Result | Notes |
|---|---|---|
| `uv run pytest` | PASS/FAIL/NOT RUN | count and reason |
| `uv run ruff check .` | PASS/FAIL/NOT RUN | |
| `uv run mypy src` | PASS/FAIL/NOT RUN | |
| `uv build` | PASS/FAIL/NOT RUN | |

### Risks/limitations
- <known concerns, skipped tests, migration/deployment impact>

### Next action
- <review/approval, follow-up issue, deployment smoke test>
```

Never use "all tests passed" when only a subset ran. Never report a PR merged when it is simply open; never report GitHub CI passing because local commands passed. Distinguish proposal, implemented locally, committed, pushed, PR opened, reviewed, merged, deployed and verified in production as separate states.
