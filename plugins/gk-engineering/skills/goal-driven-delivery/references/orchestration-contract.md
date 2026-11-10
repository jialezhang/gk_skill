# Orchestration Contract

## Ownership and scheduling

The main executor owns dependency scheduling, shared-contract decisions, integration, and the final result. Delegate complete outcomes with explicit file or responsibility ownership. Tell each executor it is not alone in the codebase: preserve others' edits and adapt to concurrent changes.

Choose direct work or delegation by expected benefit. Parallel work needs satisfied dependencies, stable shared contracts, compatible write scopes, and isolated runtime resources where necessary. Keep tightly coupled vertical work with one owner. Serialize changes to shared files or agree their ownership before writing.

This skill assigns no model, reasoning level, agent quota, concurrency ceiling, nesting depth, or fixed batch size. Respect actual runtime capacity and explicit user budgets. Reuse useful contexts; add workers only when their work is independent enough to justify coordination. If delegation fails, continue the same task directly or through an available executor.

## Executor autonomy

Executors may reuse existing helpers, adjust file placement, reorder local steps, and repair implementation details while preserving the requested outcome and public contracts. They inspect code, implement, self-check, review their diff, and return results without approval for routine reversible choices.

Changes to user-visible scope, authoritative data ownership, public compatibility, safety, destructive actions, or external effects require the appropriate existing authority. Report evidence and options to the main executor instead of silently changing these boundaries.

## Integration and recovery

Review actual changes and test outputs rather than accepting a summary alone. Integrate dependent results in order and verify the combined boundary. A material contract change invalidates only the work and evidence that consumed it; preserve unrelated valid results.

Before reassigning interrupted work, inspect live agents and the current diff. Avoid duplicate owners. If an executor stops responding, reconcile its changes before continuing locally or assigning a replacement.

Keep coordination proportional to the work. Do not add agents, review chains, state fields, or new rules to compensate for an unexamined failure; identify the broken invariant and repair its owner or data flow.
