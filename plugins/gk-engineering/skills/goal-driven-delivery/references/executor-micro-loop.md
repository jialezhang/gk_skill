# Executor Micro-loop

## Choose the next outcome

Use the dependency-ready queue in the plan or current task list. Prefer work that unlocks the critical path or proves a runnable vertical slice. Select a practical amount of work without a fixed task count; parallel assignments need non-overlapping write scopes or explicit shared-file coordination.

## Implement and check

1. Inspect actual code, interfaces, and current changes.
2. Implement the smallest complete outcome while preserving the requested contracts.
3. Run focused checks and inspect actual output and the owned diff.
4. Return changed files, results, deviations, unresolved defects, and the next useful action.
5. Integrate with dependent work and verify the shared boundary.

Routine local repair stays with the current executor when that preserves useful context. Retry only after a changed hypothesis, input, implementation, or environment. A product-level conflict or missing authority pauses the affected action; unrelated safe work continues.

## Report and continue

Report meaningful outcomes, failures that change the approach, and material blockers. Do not wait for routine human feedback when safe work remains. Recompute dependencies after integration, a plan adjustment, or a failed assumption, then continue.

An execution window is simply a useful chunk of work. It needs no registered window ID, state transition ceremony, or fixed handoff format. Keep enough notes to recover a long task without duplicating implementation or verification.
