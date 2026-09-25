# Full non-main reconciliation

Use this procedure when the user asks to clear *all* non-main development state. It supplements the entry skill with commands and failure cases that were easy to miss in real cleanup work.

## Freeze the source set

Confirm `git rev-parse --show-toplevel`, `git remote -v`, `git status --short`, `git rev-parse main`, and `git rev-parse origin/main`. If the repository has no `main` or the target remote is ambiguous, resolve that before mutation. Fetch without deleting refs, then record:

- `git worktree list --porcelain`: paths, HEADs, `branch`, `detached`, and `prunable` markers. A prunable entry can still name a commit that main lacks; inspect that SHA before pruning metadata. A missing physical directory cannot supply its former uncommitted files; report that evidence gap.
- `git for-each-ref refs/heads refs/remotes/origin` and `git ls-remote --heads origin`: local and live remote branches, including branches with no worktree. Exclude `origin/HEAD` and the target `main` from cleanup.
- In every existing worktree: `git -C <path> status --porcelain=v1 -uall`, staged and unstaged name/status and diffs, untracked file inventory, and relevant ignored files. A detached worktree's `HEAD` may be an ancestor of main while its index and filesystem are not.
- `git stash list --format='%gd|%H|%ci|%s'`: inspect each stash against its first parent and its untracked third parent when present. A stash is not a branch, but it can hold unique work and protected data. Do not classify it by date alone.
- Main's own staged, unstaged, and untracked state. Preserve unrelated output, application data, and concurrent edits throughout integration.

Record a compact ledger before mutation:

| Source | Immutable tip/ID | Staged, unstaged, untracked, protected | Unique behavior or data | Main evidence | Disposition | Deletion gate |
| --- | --- | --- | --- | --- | --- | --- |
| worktree, branch, remote ref, or stash | SHA | exact paths and sizes where relevant | tests, contracts, docs, data | commit, diff, focused check | integrated / present / superseded / blocked | pending / verified |

Keep the source intact as recovery until its row passes the deletion gate. When transferring dirty work, capture both index and working-tree changes plus untracked files; `git diff` alone misses staged and untracked content. Use path-scoped staging or a reviewed patch/temporary checkout when necessary. Never stash or reset unrelated main edits just to make a merge easy.

## Decide what main lacks

`git merge-base --is-ancestor <tip> main` proves committed ancestry. For a non-ancestor tip, inspect `git log main..<tip>`, `git diff $(git merge-base main <tip>) <tip>`, and the reverse main-side diff. `git cherry` or `git range-diff` can help with rebased commits, but neither replaces behavior-level review. For dirty trees inspect staged, unstaged, and untracked content separately. Stash first-parent diffs and untracked parent require the same treatment.

For each change, identify the product or system contract it affects. A changed path can be stale, already implemented differently, or genuinely new. Compare call sites, tests, schema/API contracts, and documentation. When current main and a source disagree, retain both valid behaviors or use an existing explicit product decision; stop for an unresolved choice. Do not “resolve” by taking an entire file from one side or by deleting a failing test. A source may be intentionally excluded only with a recorded user instruction or repository requirement naming the capability.

Prefer merging committed source tips by SHA so ancestry remains provable. Commit dirty work on main in coherent themes after review; when mixed source files contain several themes, stage hunks with `git add -p -- <path>` or make an equivalent reviewed split. A merge commit may preserve source history, but it does not excuse combining unrelated *new* dirty work into one opaque commit. Keep temporary integration patches or checkouts until the pushed main is verified, then inventory and remove only the task's disposable copies.

## Verify and remove

After each theme run the smallest relevant tests and contract checks, plus the repository's required typecheck/build or other gates. Before each commit inspect `git diff --cached`, its stat, `git diff --cached --check`, and `git status --short`. Verify the combined tree once after all themes. Push `main` normally, fetch or query origin, and prove the verified SHA is at `origin/main` with no unexpected divergence. For each source tip, record either `merge-base --is-ancestor` success or a reviewed semantic-equivalence/supersession ledger; do not report both as the same proof.

Then remove only ledger rows marked verified:

- Worktrees: check their current HEAD/status and protected files again. `git worktree remove <path>` for clean trees; `--force` only for an explicitly inventoried, reconciled dirty tree with deletion authorization. Never delete the repository root.
- Local branches: `git branch -d -- <name>` after ancestry proof. `-D` only when semantic integration/supersession is documented and the user's cleanup authorization covers that exact non-ancestor ref. Never delete `main`.
- Remote branches: compare live remote refs, push main first, then delete only source refs covered by the request and ownership audit with `git push origin --delete <name>`. Do not delete protected, ambiguous, or collaborator-owned refs by inference.
- Prunable records: inspect their recorded tips first; use `git worktree prune` only after those commits are reconciled.
- Stashes: identify by immutable hash because numeric positions shift. Drop only after tracked and untracked contents are accounted for. If a stash contains `data/`, `storage/`, `.env`, or SQLite, honor the repository's exact-path inventory and confirmation rule before dropping it.

Re-run branch, worktree, stash, remote-head, and working-tree inventories after cleanup. Report unrelated dirty files instead of claiming a clean tree. If the request is for secure erasure rather than Git ref cleanup, clarify its scope; ordinary branch/worktree/stash deletion leaves Git objects and external backups outside this workflow.
