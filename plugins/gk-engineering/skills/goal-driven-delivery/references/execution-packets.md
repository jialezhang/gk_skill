# Execution Packets

Give an executor the context needed for its outcome:

- objective, acceptance, and relevant plan section;
- repository/worktree and file or responsibility ownership;
- dependencies, consumed contracts, and shared-file coordination;
- relevant implementation evidence, constraints, and verification commands;
- decisions it may make locally and actions requiring escalation.

Tell it that other agents or the user may be editing the same repository. It must preserve others' changes and accommodate them rather than revert them. Include runtime identity or external-effect limits only when the task uses those resources.

Do not require PRD versions, approval fields, model-routing evidence, window IDs, or agent-budget allocation. Do not copy unrelated future tasks or the full conversation into every assignment.

The handoff states the outcome, changed files, checks actually run and their results, plan deviations, remaining risks, and next action. [handoff-template.yaml](../assets/handoff-template.yaml) is an optional example; prose is sufficient. A missing field is worth a follow-up only when it hides information needed to integrate or verify the result.

Verify claims against code and actual output. A bare “done,” a substituted target, omitted failure, or silently changed contract cannot establish completion.
