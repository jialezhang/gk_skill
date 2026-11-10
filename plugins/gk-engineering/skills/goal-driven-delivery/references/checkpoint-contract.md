# Checkpoints and Delivery

A checkpoint is a coherent implemented outcome with relevant verification and a clear next step. Use checkpoints when a vertical slice or milestone is useful to report or resume; do not manufacture them for every edit.

Run the checks needed for that outcome, review the diff and resource boundaries, then report:

- what now works and on which target;
- changed files or commit identity when applicable;
- checks actually run, results, and unverified claims;
- material deviations, remaining risks, blockers, and next work.

Continue safe in-scope work after reporting. Routine feedback is not an approval gate.

Commit, push, merge, deploy, and retrospective actions follow the user's request and repository rules. Do not require a clean committed tree, remote push, receipt, fixed counters, or usage snapshot just to complete a local implementation task. When the requested deliverable is a committed or released version, verify that exact version and report its actual publication state. Stage only owned changes.

Reuse valid evidence. A new checkpoint, reviewer, or resumed context alone does not justify repeating a full suite or build. Rerun when relevant code, contracts, target, or environment changes make the earlier proof insufficient.
