# 06 — GitHub CLI and REST API rules

## Tool preference

Use `gh` CLI for ordinary Issue/PR workflows if available and already authenticated. Use GitHub REST API for applications/scripts where `gh` is not appropriate. First check access and scopes. Never echo `GH_TOKEN` or embed it in URLs. The user must explicitly authorize remote writes.

## Authentication and versioning

GitHub's REST API is versioned. As of this standard (November 2026), an example accepted version is `2026-03-10`. Validate support when integrating and monitor deprecation notices. For *every* request provide `Accept: application/vnd.github+json`, the appropriate `Authorization: Bearer ...`, `X-GitHub-Api-Version`, and a descriptive User-Agent for custom clients. Use a GitHub App where practical, otherwise a narrowly scoped fine-grained token. Use the endpoint docs to determine permissions; do not request blanket repository access.

## Typical `gh` flow (requires user-approved write access)

```bash
gh auth status
gh repo view --json nameWithOwner,defaultBranchRef
gh issue list --state open
# Only if authorized:
gh issue create --title "fix: validate empty input" --body-file issue.md
git switch -c fix/123-validate-input
# ... code, tests and commits ...
git push -u origin fix/123-validate-input
gh pr create --draft --title "fix: validate empty input" --body-file pr.md
gh pr checks
gh pr view --json number,url,state,reviewDecision,statusCheckRollup
# No gh pr merge until approval and verified CI.
```

## REST endpoint reference

| Action | Verb and path | Notes |
|---|---|---|
| List issues | `GET /repos/{owner}/{repo}/issues` | Filter `pull_request` members if you only want issues; GitHub models PRs as issues too |
| Create issue | `POST /repos/{owner}/{repo}/issues` | Needs Issues write permission, idempotency: search for duplicates first |
| Read PR | `GET /repos/{owner}/{repo}/pulls/{number}` | PR metadata, head/base |
| Create PR | `POST /repos/{owner}/{repo}/pulls` | Branch must exist remotely; needs Pull requests write |
| List PR files | `GET /repos/{owner}/{repo}/pulls/{number}/files` | Follow pagination |
| List PR commits | `GET /repos/{owner}/{repo}/pulls/{number}/commits` | Review actual changes |
| List reviews | `GET /repos/{owner}/{repo}/pulls/{number}/reviews` | Approval state may change; check freshness |
| Create review | `POST /repos/{owner}/{repo}/pulls/{number}/reviews` | Review permission and no fake approval |
| Read issue comments | `GET /repos/{owner}/{repo}/issues/{number}/comments` | Applies to PR conversation comments too |
| Merge PR | `PUT /repos/{owner}/{repo}/pulls/{number}/merge` | High-impact: explicit permission, checks, review, current SHA |

**Important:** For issue-style operations on PRs (labels, assignees, issue comments), use the Issues endpoints, not Pulls endpoints. APIs change; follow links in `docs/12-SOURCES.md` for details.

## Safe REST examples

PowerShell and shell environments differ; Python below is intentionally cross-platform. **Do not paste real tokens into source code.** This is only a read-only example:

```python
import os
from urllib.request import Request, urlopen

owner = "OWNER"  # replace with permitted repository
repo = "REPO"
token = os.environ["GH_TOKEN"]  # never print it
request = Request(
    f"https://api.github.com/repos/{owner}/{repo}/issues?state=open&per_page=20",
    headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "python-project-agent/1.0",
    },
)
with urlopen(request, timeout=15) as response:
    print(response.status)  # inspect response JSON if needed
```

An actual API client must handle **403 vs 401**, **404** permission ambiguity, **409/422** conflicts, rate limits including secondary limits, retries with backoff and `Retry-After`, pagination via `Link`, HTTPS errors, timeouts, and idempotency. Never unconditionally retry POST creates; search by issue/PR identity first to prevent duplicates. Use conditional requests/ETags for efficient reads when relevant.

## Pre-merge safeguards

Before requesting merge: retrieve latest PR head SHA, current reviews/checks on that SHA, file diff and branch/ruleset status. Merge only with explicit approval and use the optional SHA guard when supported so you cannot accidentally merge a newer unreviewed head. Do not assume HTTP 200 means operational success unless endpoint response confirms the expected state.

## Forbidden automation

No mass issue spam, bulk branch operations, self-approval, check spoofing, unauthorized merge/deploy, force-push to shared branches, token printing, API rate-limit evasion, or false claims about issue/PR state. A workflow should fail safely and surface errors to a human.
