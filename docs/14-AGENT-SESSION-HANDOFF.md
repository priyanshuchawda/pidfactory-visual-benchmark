# 14 — Reliable multi-session and multi-agent work

AI coding assistance can stop mid-task, lose context, duplicate work or collide with another contributor. The solution is **durable state in GitHub issues/PRs and the repository**, not pretending the agent permanently remembers every instruction.

## At session start

1. Re-read `AGENTS.md` and relevant docs, the actual current issue/PR, target branch and `git status`.
2. Inspect the working tree for changes made by humans or other agents. **Never erase or overwrite unidentified local changes.**
3. Inspect `git log -5 --oneline`, CI status and open review comments when connected/authorized.
4. Summarize the next action and verify that the previous session's claims match the repository.

## During work

- Maintain the issue or task-plan checklist, linking actual commits and real test evidence where authorized.
- Keep a single owner per branch or separate worktrees/branches per agent. Multiple agents must not simultaneously mutate the same worktree without coordination.
- Parallelize only independent issues with clear file/module ownership; reconcile through reviewed PRs. Never push competing generated rewrites to a shared branch.
- After each meaningful slice, commit a coherent, test-backed change (with permission). For unfinished exploratory work, keep a visible WIP note; don't present partial code as deployable.
- Re-read tests and source on every resumption; context summaries are not a substitute for current code.

## Handoff note (copy into issue/PR or a task-plan file)

```markdown
### Current state
- Issue: [real link or not created]
- Branch/commit: [real values]
- Stage: planned / active / verified / PR / reviewed / merged

### Done and evidence
- [files/functions changed]
- [exact command and outcome]

### Remaining
- [small ordered steps]

### Known blockers / risks
- [including local vs CI vs production verification distinctions]

### Permissions
- [remote operations explicitly authorized; all others still require approval]
```

## At session end

Provide an evidence-based summary with next action and outstanding review/deployment gates. Don't mark a GitHub issue complete merely because the chat turn ended. Don't claim remote changes that only exist in the local worktree.
