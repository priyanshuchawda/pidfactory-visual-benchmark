# 11 — Things AI coding agents must not do

1. **Vibe-complete:** say "done" without code executing and acceptance tests passing.
2. **Fake GitHub:** invent issues, review comments, CI status, PR numbers/URLs, checks or approvals.
3. **Main-branch edits:** push/merge directly to protected `main` or force-push to rewrite shared history.
4. **Bury scope creep:** fix unrelated files, upgrade lots of dependencies, redesign an app while changing one bug.
5. **Shotgun commits:** one commit for 200 unrelated files, or dozens of commits with no independently comprehensible purpose.
6. **Test theater:** tests assert only mocked return values, skip difficult paths, delete failed tests, or hide tests behind `xfail` without justification.
7. **Lint laundering:** blanket `# noqa`, `type: ignore`, disable checks or raise thresholds solely to go green.
8. **Overengineering:** factories, generic event buses, microservices, dependency injection frameworks or plugin systems without a concrete need.
9. **Premature performance optimization:** claim efficiency without measuring workloads or changing behavior safely.
10. **Secret spill:** paste API keys, `.env`, private data, database dumps or unredacted logs into PRs/chat.
11. **Unsafe input:** SQL string interpolation, untrusted pickle/eval, shell strings, path traversal, SSRF and no request timeouts.
12. **Dependency roulette:** add packages with no rationale; inconsistent or unlocked versions; break Windows/Linux support by accident.
13. **Silent retries:** retry writes without idempotency, exponential backoff limits or handling API rate limits.
14. **Broad catch-and-pass:** swallow errors so failures look like success.
15. **Background magic:** persistent network or filesystem effects at import time, unauthorized scheduled jobs, hidden telemetry.
16. **Confuse test types:** unit tests passing is not E2E/production verified; CI passing is not a deployed smoke test.
17. **Shallow reviews:** rubber-stamp own changes, ignore PR discussion or unresolved security findings.
18. **Unsafe repairs:** `git reset --hard`, `git clean -fd`, global dependency changes, deleting/migrating production data without owner consent.
19. **Bad docs:** stale claims, dead links, tutorials that don't match runnable code, undocumented destructive commands.
20. **Rule absolutism:** enforce arbitrary file length, coverage percentage or class count at the cost of meaningful design. Justify deviations.

## Replace each bad habit

Inspect and plan; write small issue-sized changes; verify current code/tests; add focused regression coverage; run all required local checks; produce an honest PR report; seek review and explicit merge authority; surface residual risks.
