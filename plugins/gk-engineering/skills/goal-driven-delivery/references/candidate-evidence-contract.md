# Candidate and Verification Evidence

Keep evidence proportional to the claim. Existing test output, a task note, or a report can be enough. No manifest, evidence lifecycle enum, model field, or fixed set of JSON files is required by the default implementation workflow.

For each important result, retain what is needed to assess and reproduce it:

- outcome or acceptance claim;
- code/build or diff identity and actual target;
- executed command or journey and relevant inputs;
- observed result, failures, and raw output or evidence path;
- unresolved limitations and conditions that would invalidate the result.

Use [verification-loop.md](verification-loop.md) to decide what to run and when to reuse results. A new reviewer or resumed context alone does not invalidate evidence. Relevant implementation, contract, build, data, or environment changes require reassessing only the affected claims.

For a running target, verify that the actual executor/process and build belong to the requested version when stale or parallel runtimes could be confused. Read authoritative persisted state when the outcome depends on it. A launch command, configuration value, click, or stored declaration alone is insufficient proof.

For release work, bind final evidence to the requested release candidate. For local implementation, identify the working-tree changes without requiring a commit or push. Do not substitute another version or route when the requested target is unavailable.

For UI evidence, follow [browser-acceptance-contract.md](browser-acceptance-contract.md). Independent review is useful when risk warrants it; it has no prescribed model.

The existing JSON templates and candidate validator implement a separate legacy governed schema. See [project-profile-contract.md](project-profile-contract.md) before using them; do not initialize or validate them as a prerequisite for ordinary execution.
