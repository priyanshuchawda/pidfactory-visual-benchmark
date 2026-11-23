# 01 — Issue → branch → PR → review → merge

## State machine (normal change)

`BACKLOG → ISSUE_READY → BRANCH_ACTIVE → LOCAL_VERIFIED → PR_DRAFT → PR_READY → REVIEWED_AND_GREEN → MERGED → FOLLOW_UP_VERIFIED`

Transitions require evidence; never skip states merely because the user wants speed. A small change can pass through all states quickly. An issue can have multiple PRs when each PR is independently safe; prefer one issue/one PR when practicable. Emergency exceptions need an incident note and subsequent remediation.

## 0. Before beginning

- Inspect current branch, clean/dirty worktree, Git remote, recent commits and file ownership. Never overwrite another contributor's local work.
- Read project purpose, constraints, architecture, relevant tests and existing open issues/PRs to prevent duplicates.
- Get permission before changing GitHub remotely. If no access, prepare a suggested issue body and local branch; state the absence of access.

## 1. Write a useful issue

Every issue includes: **problem**, desired outcome/user impact, concrete **acceptance criteria**, non-goals, constraints, dependencies, risk level, affected module, validation method, and estimated scope. Distinguish bug reproduction vs. feature design. Use `.github/ISSUE_TEMPLATE/`.

- Good: "Reject an empty API key configuration with a useful exception before HTTP requests; unit and CLI tests validate error message."
- Bad: "Fix config stuff" or a 20-feature mega-issue.
- For long projects: epic/parent issue → small child issues, ordered by value and dependencies. A plan is not a substitute for running code.

## 2. Plan just enough

For nontrivial tasks, produce: current behavior/evidence, target behavior, files touched, proposed interface, small implementation slices, tests, main risks, rollback. Mark assumptions. If work exceeds a focused PR, split it. Document alternative approaches when architecture/data/security is affected.

## 3. Branch and code

```bash
git status --short
git fetch origin
git switch main
git pull --ff-only
git switch -c feat/123-validate-api-key
```

**Safety:** run the switch/pull only when the worktree is clean and user intent permits modifying your local branch. Never use `git reset --hard`, `git clean -fd`, rebases of shared branches or force push without informed authorization.

Implement one vertical slice at a time; pair behavior with tests. Run scoped tests early and full checks before PR. Small coherent commits (not one per line and not dozens of pointless commits):

```bash
git diff --check
git diff -- src tests
git add src/sample_project/config.py tests/test_config.py
git commit -m "fix: reject empty API key before request"
```

## 4. Pull request

If authorized, push branch and open PR (prefer `gh`):

```bash
git push -u origin feat/123-validate-api-key
gh pr create --draft --fill
# After local checks, mark ready when truly ready:
gh pr ready
```

Complete PR template, link issue (`Closes #123` only when true), enumerate tests with outcomes, cover risks and evidence. Never make a PR with unrelated changes, leaked secrets, failing known checks disguised as green, or "tests passed" without actual execution.

## 5. Review and merge

- Check automated gates, PR diff, dependency changes, migrations, security impact, comments and tests. Human review is the default for nontrivial changes. No rubber-stamp agent self-review.
- Fix findings in new commits; rerun affected/full checks; wait for fresh CI on the new head SHA. Resolve comments through responses and code changes, not cosmetic dismissal.
- **Only when the owner explicitly authorizes merge and repository policies allow it:** use GitHub's merge method (squash is a common default). Do not bypass rules. For higher-risk changes, stage/release with a rollback and monitoring plan.
- After merge: confirm status on target branch (if accessible), close issue automatically or explicitly, tidy remote/local branch only with permission, and start next issue.

## 6. Exceptions

- A documentation typo still usually gets an issue/PR in this process, but can use a tiny one-paragraph issue. Avoid bureaucratic issue chains for steps within a single task.
- Production emergency: prefer a fast reviewed PR and minimal fix. If truly impossible, owner approves a break-glass procedure, records who/why/what/when, then completes testing, retrospective, and follow-up PR.
- Unavailable GitHub: complete local engineering and output issue/PR text for user; don't fabricate them.

## Avoid

Do not directly commit/push to main; work on unspecified issues; mix refactors with fixes; close issues before proof; use misleading `Fixes` references; auto-merge on a failing or pending pipeline; or claim code review when only the agent reviewed itself.
