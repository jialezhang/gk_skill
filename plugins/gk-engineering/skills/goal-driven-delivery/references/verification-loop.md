# Verification Loop

## Discover failures early

Run a real vertical journey as soon as its necessary implementation, inputs, and safety prerequisites exist. Exercise the actual entry point, relevant providers/data, and persisted readback where applicable. Do not postpone it behind unrelated offline breadth, and do not force a runtime journey onto a change with no runtime behavior.

Offline checks supplement the real path by covering boundaries it cannot cheaply reach. When a real run contradicts a passing fixture or matrix, investigate the mismatch instead of expanding the matrix without fixing the broken boundary. Add conflict cases when multiple authorities can disagree and the change depends on which one wins.

## Choose checks by claims and risk

1. Identify the outcome to prove and the actual code/build, route, workflow, flags, user/owner, data, and providers being exercised.
2. Reuse existing relevant baseline results; run a small baseline when needed to distinguish a pre-existing failure.
3. After implementation, run focused checks that cover the changed behavior and its important failure paths.
4. Verify affected integration boundaries and the relevant end-to-end journey.
5. Run required project checks and broaden regression/build coverage when the plan or concrete risk warrants it. Do not repeat passing full checks without a relevant change or unresolved concern.
6. Inspect authoritative stored results and user-visible behavior where applicable, and review the diff for out-of-scope changes.

Record actual commands, results, and usable output or evidence paths. State what could not run and which claim remains unverified. No model identity, routing log, receipt, evidence schema, or independent agent is inherently required to establish a check result.

For UI acceptance, follow the applicable Ego Lite `ego-browser` procedure in [browser-acceptance-contract.md](browser-acceptance-contract.md). Do not replace a required UI interaction with an HTTP probe.

## Evidence validity

Evidence must identify what actually ran. Check process/executor and build identity when a runtime might be stale or belong to another branch. Configuration alone does not prove runtime identity. Unrelated external changes are not automatically invalidating: assess whether this result consumed the changed code, contract, or environment.

A fixture, legacy route, fallback, or another build cannot prove the requested real target. If the target is unavailable, preserve the diagnosis, report the verification gap, and continue independent work.

An assertion-only or evidence-path change often needs only the affected checks, but rerun broader coverage if it changes what the claim means. Reuse a prior result only when its relevant inputs and target still support the current claim.

Use independent review for complex contracts or high-risk changes when it adds confidence. Do not force a new context for routine deterministic checks. When no independent reviewer is available, perform the checks directly and disclose the limitation where material.

## Route failures

- Incorrect behavior within the existing contract → fix locally and rerun affected checks.
- Invalid/flaky test → diagnose the test and preserve any product failure evidence.
- Failed technical assumption → adjust the affected plan with evidence.
- Wrong process/build/target → correct the runtime and rerun that journey.
- Missing permission or changed user outcome → seek the necessary decision for that action.
