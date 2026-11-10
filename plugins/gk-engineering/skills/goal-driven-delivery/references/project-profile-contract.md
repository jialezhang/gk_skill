# Project Facts and Legacy Governance Compatibility

## Use project facts without creating a prerequisite

Read relevant repository configuration, environment instructions, and any existing Project Profile to identify:

- target components, entry points, flags, and runtime identity;
- protected files/data and applicable recovery actions;
- external effects, existing permission, limits, and stop conditions;
- acceptance journeys and available verification commands.

Record missing facts only where the implementation needs them. A separate `project-profile.json`, schema validation, or profile hash is not required for ordinary execution. A declaration never grants permission to mutate external systems or proves what runtime actually ran.

## Existing governed callers

Older `product-to-delivery`, integration, and completion workflows still consume the structured JSON/YAML templates and validators stored in this skill. Those helpers preserve their legacy schemas for compatibility. They are not the default implementation workflow.

Use them only when the caller explicitly needs the old governed artifacts. Their approval fields, routing checks, agent budgets, receipts, and telemetry must not be imported into a standalone `goal-driven-delivery` invocation. Do not run these helpers just to start or finish ordinary implementation:

- `assets/delivery-state-template.yaml` and `scripts/validate_delivery_state.py`;
- `assets/project-profile-template.json` and plugin-root `scripts/validate_project_profile.py`;
- legacy candidate/baseline/impact/evidence-index JSON templates and `scripts/validate_candidate_evidence.py`;
- plugin-root routing, telemetry, and completion-receipt validators.

If an outer workflow still requires additional administration, distinguish that caller's requirements from the implementation result. Report actual verified outcomes without falsely claiming that its governed Program or publication step is complete. Do not automatically invoke another governance skill to supply missing metadata.

For ordinary evidence tracking, use [candidate-evidence-contract.md](candidate-evidence-contract.md).
