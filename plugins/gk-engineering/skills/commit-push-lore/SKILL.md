---
name: commit-push-lore
description: Use when the user explicitly invokes commit-push-lore, requests a Lore-format commit, asks to commit and push the current branch, or a commit hook requires decision-record trailers. Do not use it to merge into the primary branch; use merge-push-primary for that workflow.
---

# Commit Push Lore

Commit only the intended work and push the current branch by default. Preserve unrelated dirty files and remain on the current branch. Keep one commit per coherent theme so each commit has one reviewable intent and a practical independent revert boundary.

## Workflow

1. Inspect `git rev-parse --show-toplevel`, `git status --short`, `git branch --show-current`, the upstream, and `git remote -v`.
2. Identify the requested file scope. Inventory every new, modified, deleted, and untracked path before staging. Never delete, revert, reset, or check out over new or uncommitted code. If ownership or scope is unclear, leave it unstaged and report it.
3. Partition the intended changes into coherent themes before staging. Different features, fixes, refactors, documentation, infrastructure, or generated updates are separate themes when they can be reviewed and reverted independently. Create an ordered commit plan when more than one theme exists. Do not combine independent themes into one commit merely because every change is intended, the request says to commit everything, or time pressure favors fewer commands.
4. For each theme, reuse verification already run for those exact changes or run the smallest meaningful check when none exists.
5. Stage only the current theme with explicit paths. When one path contains changes for multiple themes, use `git add -p -- <path>` and inspect both the cached and remaining diff. If a safe hunk split is not possible, stop and report the coupling instead of collapsing the themes. Never use `git add .` or `git add -A` in a dirty tree.
6. Review `git diff --cached --stat`, `git diff --cached --check`, `git diff --cached`, and `git status --short`. Commit only when the staged diff contains one theme and its required tests or supporting updates.
7. Follow the repository's commit-message policy. If it has no Lore policy, use:

```text
<intent line explaining why>

<brief rationale>

Tested: <verification actually run>
Not-tested: <known gap, when applicable>
```

Add `Constraint:`, `Rejected:`, `Confidence:`, `Scope-risk:`, `Reversibility:`, or `Directive:` only when they preserve useful decisions. If a hook rejects the message, treat its output as authoritative and retry only the message.

8. Repeat verification, explicit staging, cached-diff review, and commit-message creation for every planned theme. Do not ask for permission to split when the theme boundaries are already clear.
9. Treat explicit invocation of `commit-push-lore` as authorization to push, even when the user adds no wording about push. Push once after all planned commits are created: use `git push` when the current branch has an upstream, otherwise use `git push -u origin HEAD`. Skip push only when the user explicitly requests commit-only or no-push; do not infer commit-only from silence.
10. Confirm each new commit with its short hash and confirm final state with `git status --branch --short`. Report the ordered commit hashes and themes, pushed branch and remote, per-theme verification, and remaining unrelated changes.

## Boundaries

- Do not switch branches, merge branches, force-push, stash, discard, or stage unrelated work. A commit request never authorizes removing code that is outside the intended commit.
- Deadlines, a large dirty tree, or a request to push all intended work do not waive theme separation.
- Do not claim a clean tree when unrelated changes remain.
- If the user asks to merge into the primary branch, hand off to `merge-push-primary`; that workflow integrates intended changes into local main before committing and pushing.
