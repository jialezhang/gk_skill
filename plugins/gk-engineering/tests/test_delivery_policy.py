#!/usr/bin/env python3
"""Behavioral contracts for the Sol Terra Delivery routing policy."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = PLUGIN_ROOT / "skills"


def run_script(relative: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(PLUGIN_ROOT / relative), *args],
        text=True,
        capture_output=True,
        check=False,
    )


class ScopeAssessmentPolicyTests(unittest.TestCase):
    @staticmethod
    def _schema_1_1(**overrides: str) -> str:
        values = {
            "p50_hours": "3",
            "p80_hours": "4",
            "critical_path_p50_hours": "3",
            "critical_path_p80_hours": "4",
            "cumulative_workload_p50_hours": "5",
            "cumulative_workload_p80_hours": "7",
            "readiness_status": "unknown",
            "reestimate_required": "true",
            "reestimate_gate": "G-00",
            "conditional_estimates": """\
  - id: readiness-remediation
    trigger: G-00 proves readiness is incomplete
    wall_clock_delta_p50_hours: 1
    wall_clock_delta_p80_hours: 2
    workload_delta_p50_hours: 1
    workload_delta_p80_hours: 2
    risk_correlation_group: readiness""",
            "risk_correlation_groups": """\
  - id: readiness
    common_cause: residual setup state
    charged_once: true""",
            "estimate_invalidation_keys": "  - readiness_manifest_identity",
        }
        values.update(overrides)
        return f"""\
schema_version: "1.1"
assessment_id: "scope-v1-1"
estimate_basis: repository_measurements
base_scenario: "existing automation and isolated verification"
readiness_status: {values['readiness_status']}
readiness_evidence: []
measurement_evidence:
  - command: python3 -m unittest
    observed_duration_seconds: 12
p50_hours: {values['p50_hours']}
p80_hours: {values['p80_hours']}
p90_hours: 6
critical_path_p50_hours: {values['critical_path_p50_hours']}
critical_path_p80_hours: {values['critical_path_p80_hours']}
cumulative_workload_p50_hours: {values['cumulative_workload_p50_hours']}
cumulative_workload_p80_hours: {values['cumulative_workload_p80_hours']}
expected_wait_p50_hours: 0
expected_wait_p80_hours: 0.5
expected_files: 12
domains: [runtime, tests]
uncertainty: medium
parallelizable: true
suggested_goals: 2
split_recommended: false
split_strength: none
split_decision: single_goal
decision_source: not_required
decision_timeout_seconds: 240
work_packages: []
dependency_graph: []
conflict_graph: []
conditional_estimates:
{values['conditional_estimates']}
risk_correlation_groups:
{values['risk_correlation_groups']}
reestimate_required: {values['reestimate_required']}
reestimate_gate: {values['reestimate_gate']}
estimate_invalidation_keys:
{values['estimate_invalidation_keys']}
created_at: "2026-08-05T00:00:00Z"
"""

    def _validate_assessment(self, assessment: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope-assessment.yaml"
            path.write_text(assessment, encoding="utf-8")
            return run_script(
                "skills/assess-goal-scope/scripts/validate_scope_assessment.py",
                str(path),
            )

    def test_scope_assessment_skill_and_validator_exist(self) -> None:
        self.assertTrue((SKILL_ROOT / "assess-goal-scope" / "SKILL.md").is_file())
        self.assertTrue(
            (SKILL_ROOT / "assess-goal-scope" / "scripts" / "validate_scope_assessment.py").is_file()
        )

    def test_p80_over_eight_hours_requires_split_recommendation(self) -> None:
        assessment = """\
schema_version: "1.0"
assessment_id: "scope-001"
p50_hours: 6
p80_hours: 9
p90_hours: 12
expected_files: 24
domains: [frontend, api, authorization, e2e]
uncertainty: high
parallelizable: true
suggested_goals: 2
critical_path_p80_hours: 7
split_recommended: false
split_strength: recommended
split_decision: awaiting_user
decision_source: pending
decision_timeout_seconds: 240
work_packages: []
dependency_graph: []
conflict_graph: []
created_at: "2026-07-21T00:00:00Z"
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope-assessment.yaml"
            path.write_text(assessment, encoding="utf-8")
            result = run_script(
                "skills/assess-goal-scope/scripts/validate_scope_assessment.py",
                str(path),
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("p80_hours > 8", result.stderr)

    def test_timeout_resolution_is_single_goal(self) -> None:
        assessment = """\
schema_version: "1.0"
assessment_id: "scope-002"
p50_hours: 7
p80_hours: 11
p90_hours: 15
expected_files: 42
domains: [frontend, api, runtime, data, e2e]
uncertainty: high
parallelizable: true
suggested_goals: 3
critical_path_p80_hours: 8
split_recommended: true
split_strength: strong
split_decision: single_goal
decision_source: timeout_default_single
decision_timeout_seconds: 240
work_packages: []
dependency_graph: []
conflict_graph: []
created_at: "2026-07-21T00:00:00Z"
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope-assessment.yaml"
            path.write_text(assessment, encoding="utf-8")
            result = run_script(
                "skills/assess-goal-scope/scripts/validate_scope_assessment.py",
                str(path),
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_schema_1_1_separates_workload_from_critical_path(self) -> None:
        result = self._validate_assessment(self._schema_1_1())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_schema_1_1_rejects_ambiguous_program_and_critical_path_p80(self) -> None:
        result = self._validate_assessment(
            self._schema_1_1(critical_path_p80_hours="5")
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("critical_path_p80_hours == p80_hours", result.stderr)

    def test_schema_1_1_rejects_workload_below_wall_clock(self) -> None:
        result = self._validate_assessment(
            self._schema_1_1(cumulative_workload_p80_hours="3")
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot be lower than wall-clock p80_hours", result.stderr)

    def test_unknown_readiness_requires_conditional_g00_reestimate(self) -> None:
        result = self._validate_assessment(
            self._schema_1_1(
                reestimate_required="false",
                reestimate_gate="G-01",
                conditional_estimates="[]",
                risk_correlation_groups="[]",
                estimate_invalidation_keys="[]",
            )
        )
        self.assertNotEqual(result.returncode, 0)
        for expected in (
            "reestimate_required: true",
            "reestimate_gate: G-00",
            "requires conditional_estimates",
            "requires estimate_invalidation_keys",
        ):
            self.assertIn(expected, result.stderr)


class ModelRoutingPolicyTests(unittest.TestCase):
    def _validate(
        self,
        records: list[dict[str, object]],
        *extra: str,
        runtime_models: dict[tuple[str, str], str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "model-routing.jsonl"
            path.write_text(
                "".join(json.dumps(record) + "\n" for record in records),
                encoding="utf-8",
            )
            sessions = root / "sessions"
            sessions.mkdir()
            for (thread_id, turn_id), model in (runtime_models or {}).items():
                rollout = sessions / f"rollout-test-{thread_id}.jsonl"
                with rollout.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({
                        "timestamp": "2026-07-21T00:00:00Z",
                        "type": "turn_context",
                        "payload": {"turn_id": turn_id, "model": model},
                    }) + "\n")
            return run_script(
                "scripts/validate_model_routing.py",
                str(path),
                "--sessions-root",
                str(sessions),
                *extra,
            )

    @staticmethod
    def _record(
        turn_id: str,
        task_class: str,
        model: str,
        *,
        thread_id: str = "thread-1",
        phase: str = "execution",
        sequence_index: int | None = None,
    ) -> dict[str, object]:
        record: dict[str, object] = {
            "thread_id": thread_id,
            "turn_id": turn_id,
            "task_class": task_class,
            "requested_model": model,
            "request_explicit": True,
            "observed_model": model,
            "observed_source": "rollout.turn_context.payload.model",
            "phase": phase,
            "verified": True,
            "allowed_reason": "routing_canary" if task_class.startswith("routing_") else task_class,
        }
        if sequence_index is not None:
            record["sequence_index"] = sequence_index
        return record

    def test_each_turn_must_observe_the_requested_model(self) -> None:
        record = self._record("implementation-1", "implementation", "gpt-5.6-terra")
        record["observed_model"] = "gpt-5.6-sol"
        result = self._validate([record])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MODEL_ROUTE_MISMATCH", result.stderr)

    def test_canary_requires_initial_and_followup_for_each_model(self) -> None:
        records: list[dict[str, object]] = []
        runtime: dict[tuple[str, str], str] = {}
        for short, model in (
            ("sol", "gpt-5.6-sol"),
            ("terra", "gpt-5.6-terra"),
            ("luna", "gpt-5.6-luna"),
        ):
            for phase in ("initial", "followup"):
                thread_id = f"thread-{short}"
                turn_id = f"canary-{short}-{phase}"
                records.append(self._record(
                    turn_id,
                    "routing_canary",
                    model,
                    thread_id=thread_id,
                    phase=phase,
                ))
                runtime[(thread_id, turn_id)] = model
        result = self._validate(
            records,
            "--require-canary",
            "--require-runtime-evidence",
            runtime_models=runtime,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_incomplete_followup_canary_is_rejected(self) -> None:
        records = [
            self._record(
                f"canary-{short}-initial",
                "routing_canary",
                model,
                thread_id=f"thread-{short}",
                phase="initial",
            )
            for short, model in (
                ("sol", "gpt-5.6-sol"),
                ("terra", "gpt-5.6-terra"),
                ("luna", "gpt-5.6-luna"),
            )
        ]
        result = self._validate(records, "--require-canary")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MODEL_CANARY_INCOMPLETE", result.stderr)

    def test_runtime_rollout_rejects_forged_observed_model(self) -> None:
        record = self._record("implementation-1", "implementation", "gpt-5.6-terra")
        result = self._validate(
            [record],
            "--require-runtime-evidence",
            runtime_models={("thread-1", "implementation-1"): "gpt-5.6-sol"},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RUNTIME_MODEL_MISMATCH", result.stderr)

    def test_followup_without_explicit_model_is_rejected(self) -> None:
        record = self._record(
            "terra-followup",
            "routing_canary",
            "gpt-5.6-terra",
            phase="followup",
        )
        record["request_explicit"] = False
        result = self._validate([record])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MODEL_REQUEST_NOT_EXPLICIT", result.stderr)

    def test_same_thread_transition_sequence_is_verified(self) -> None:
        models = [
            "gpt-5.6-terra",
            "gpt-5.6-luna",
            "gpt-5.6-sol",
            "gpt-5.6-terra",
        ]
        records = [
            self._record(
                f"transition-{index}",
                "routing_transition",
                model,
                thread_id="thread-transition",
                phase="transition",
                sequence_index=index,
            )
            for index, model in enumerate(models, 1)
        ]
        runtime = {
            ("thread-transition", f"transition-{index}"): model
            for index, model in enumerate(models, 1)
        }
        result = self._validate(
            records,
            "--require-transition-canary",
            "--require-runtime-evidence",
            runtime_models=runtime,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_task_class_is_rejected(self) -> None:
        result = self._validate([
            self._record("unknown-1", "mystery_work", "gpt-5.6-terra")
        ])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("UNKNOWN_TASK_CLASS", result.stderr)

    def test_sol_is_rejected_for_routine_verification(self) -> None:
        result = self._validate([
            self._record("verify-1", "routine_verification", "gpt-5.6-sol")
        ])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SOL_REASON_NOT_ALLOWED", result.stderr)


class DeliveryGovernanceTextTests(unittest.TestCase):
    def test_delivery_uses_a_bounded_autonomous_executor_micro_loop(self) -> None:
        delivery = (SKILL_ROOT / "goal-driven-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        loop = (
            SKILL_ROOT
            / "goal-driven-delivery"
            / "references"
            / "executor-micro-loop.md"
        ).read_text(encoding="utf-8")
        packets = (
            SKILL_ROOT
            / "goal-driven-delivery"
            / "references"
            / "execution-packets.md"
        ).read_text(encoding="utf-8")

        self.assertIn("references/executor-micro-loop.md", delivery)
        for required in (
            "1–3",
            "ready queue",
            "non-overlapping write scopes",
            "Do not wait for routine human feedback",
            "product-level conflict",
        ):
            self.assertIn(required, loop)
        self.assertIn("execution window ID", packets)

    def test_estimation_contract_prevents_agentic_tail_double_counting(self) -> None:
        sizing = (
            SKILL_ROOT / "assess-goal-scope" / "references" / "sizing-contract.md"
        ).read_text(encoding="utf-8")
        planning = (SKILL_ROOT / "create-implementation-plan" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        plan_template = (
            SKILL_ROOT
            / "create-implementation-plan"
            / "assets"
            / "implementation-plan-template.md"
        ).read_text(encoding="utf-8")
        for required in (
            "cumulative_workload_p80_hours",
            "G-00",
            "risk_correlation_group",
            "Mutually exclusive branches",
        ):
            self.assertIn(required, sizing)
        self.assertIn("re-estimate remaining", planning)
        self.assertIn("Estimate Calibration Contract", plan_template)
        self.assertIn("Excluded duplicate buffers", plan_template)

    def test_technical_change_routes_through_explicit_prd_decision(self) -> None:
        controller = (SKILL_ROOT / "product-to-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        routing = (
            SKILL_ROOT / "product-to-delivery" / "references" / "stage-routing.md"
        ).read_text(encoding="utf-8")
        lifecycle = (
            SKILL_ROOT / "product-to-delivery" / "references" / "lifecycle-contract.md"
        ).read_text(encoding="utf-8")

        for text in (controller, routing, lifecycle):
            self.assertIn("PRD_NOT_REQUIRED", text)
            self.assertIn("technical-change lane", text)
        self.assertIn("ask whether a PRD is needed", controller)
        self.assertIn("Silence does not choose", controller)
        self.assertNotIn(
            "Discovery complete, no PRD | current main agent runs `create-product-prd`",
            routing,
        )

    def test_prd_skip_does_not_enter_prd_dependent_delivery_skills(self) -> None:
        routing = (
            SKILL_ROOT / "product-to-delivery" / "references" / "stage-routing.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Do not invoke `assess-goal-scope`", routing)
        self.assertIn("Do not invoke `create-implementation-plan`", routing)
        self.assertIn("Do not invoke `goal-driven-delivery`", routing)
        self.assertIn("reclassify the task before continuing", routing)

    def test_controller_requires_scope_decision_before_plan(self) -> None:
        text = (SKILL_ROOT / "product-to-delivery" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("$assess-goal-scope", text)
        self.assertIn("240", text)
        self.assertIn("timeout_default_single", text)

    def test_delivery_has_agent_budget_and_checkpoint_contract(self) -> None:
        text = (SKILL_ROOT / "goal-driven-delivery" / "SKILL.md").read_text(encoding="utf-8")
        for required in ("hard limit of 20", "model-routing.jsonl", "commit", "push", "progress report"):
            self.assertIn(required, text)

    def test_final_acceptance_routes_to_independent_terra(self) -> None:
        text = (SKILL_ROOT / "review-delivery-gate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("gpt-5.6-terra", text)
        self.assertIn("independent Terra", text)
        self.assertIn("gpt-5.6-luna", text)

    def test_browser_acceptance_is_exclusive_to_ego_lite(self) -> None:
        contract = (
            SKILL_ROOT
            / "goal-driven-delivery"
            / "references"
            / "browser-acceptance-contract.md"
        ).read_text(encoding="utf-8")
        for required in (
            "Ego Lite",
            "ego-browser",
            "completeTaskSpace",
            "Playwright",
            "Chrome",
            "exclusive",
        ):
            self.assertIn(required, contract)
        for relative in (
            "goal-driven-delivery/SKILL.md",
            "goal-driven-delivery/references/verification-loop.md",
            "review-delivery-gate/SKILL.md",
            "create-implementation-plan/references/test-strategy-contract.md",
        ):
            text = (SKILL_ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("ego-browser", text, relative)

    def test_sol_unavailability_falls_back_without_blocking_goal_delivery(self) -> None:
        for relative in (
            "product-to-delivery/SKILL.md",
            "create-product-prd/SKILL.md",
            "assess-goal-scope/SKILL.md",
            "create-implementation-plan/SKILL.md",
            "goal-driven-delivery/SKILL.md",
        ):
            text = (SKILL_ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("sol_route_fallback", text, relative)
            self.assertIn("current model", text, relative)

    def test_completion_evidence_gaps_never_terminally_block_verified_goal(self) -> None:
        controller = (SKILL_ROOT / "product-to-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        delivery = (SKILL_ROOT / "goal-driven-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        state_machine = (
            SKILL_ROOT / "goal-driven-delivery" / "references" / "state-machine.md"
        ).read_text(encoding="utf-8")
        routing = (
            SKILL_ROOT
            / "product-to-delivery"
            / "references"
            / "model-routing-contract.md"
        ).read_text(encoding="utf-8")

        for text in (controller, delivery, state_machine, routing):
            self.assertIn("missing completion receipt", text)
            self.assertIn("runtime Goal active", text)
        self.assertIn("per-turn model selection", routing)
        self.assertIn("actual model may remain constant", routing)

    def test_failed_model_call_routes_same_task_to_another_model(self) -> None:
        controller = (SKILL_ROOT / "product-to-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        delivery = (SKILL_ROOT / "goal-driven-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        routing = (
            SKILL_ROOT
            / "product-to-delivery"
            / "references"
            / "model-routing-contract.md"
        ).read_text(encoding="utf-8")

        for text in (controller, delivery, routing):
            self.assertIn("same task", text)
            self.assertIn("another available model", text)
            self.assertIn("continue", text)
        self.assertIn("reporting that the preferred call failed is not", routing)

    def test_plan_consumes_scope_and_defines_goal_isolation(self) -> None:
        text = (SKILL_ROOT / "create-implementation-plan" / "SKILL.md").read_text(encoding="utf-8")
        for required in (
            "scope-assessment.yaml",
            "program baseline",
            "worktree",
            "checkpoint",
            "Agent budget",
        ):
            self.assertIn(required, text)

    def test_prd_authorship_and_review_does_not_forbid_subagents(self) -> None:
        text = (SKILL_ROOT / "create-product-prd" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("gpt-5.6-sol", text)
        self.assertNotIn("sole PRD author", text)
        self.assertNotIn("Do not spawn, create, or delegate", text)
        self.assertNotIn("without opening another agent or task", text)

    def test_prd_and_plan_work_does_not_forbid_subagents(self) -> None:
        relatives = (
            "product-to-delivery/SKILL.md",
            "product-to-delivery/references/stage-routing.md",
            "product-to-delivery/references/model-routing-contract.md",
            "product-to-delivery/references/native-agent-routing.md",
            "create-product-prd/SKILL.md",
            "create-implementation-plan/SKILL.md",
            "create-implementation-plan/references/planning-contract.md",
            "create-implementation-plan/references/plan-review.md",
            "goal-driven-delivery/SKILL.md",
            "goal-driven-delivery/references/orchestration-contract.md",
            "review-delivery-gate/SKILL.md",
            "review-delivery-gate/references/plan-revision.md",
            "review-delivery-gate/references/review-contract.md",
        )
        forbidden = (
            "non-delegable",
            "Do not spawn, create, or delegate",
            "without opening another agent or task",
            "Do not delegate the revision",
            "without delegation",
            "sole implementation-plan author",
            "explicit user authorization to execute and use subagents",
            "without spawning a reviewer agent",
            "Only the current main agent may revise",
            "main-agent-only Sol stages",
        )
        for relative in relatives:
            text = (SKILL_ROOT / relative).read_text(encoding="utf-8")
            for phrase in forbidden:
                self.assertNotIn(phrase, text, relative)

    def test_multi_goal_integration_skill_exists(self) -> None:
        text = (SKILL_ROOT / "integrate-goals" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("integration worktree", text)
        self.assertIn("clean commit", text)

    def test_commit_workflow_never_discards_new_or_uncommitted_code(self) -> None:
        text = (SKILL_ROOT / "commit-push-lore" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Never delete, revert, reset, or check out over new or uncommitted code", text)
        self.assertIn("leave it unstaged and report it", text)

    def test_commit_workflow_splits_independent_themes(self) -> None:
        text = (SKILL_ROOT / "commit-push-lore" / "SKILL.md").read_text(encoding="utf-8")
        for required in (
            "one commit per coherent theme",
            "Do not combine independent themes into one commit",
            "git add -p -- <path>",
            "Push once after all planned commits",
        ):
            self.assertIn(required, text)

    def test_merge_workflows_preserve_new_behavior_from_every_parent(self) -> None:
        primary = (SKILL_ROOT / "merge-push-primary" / "SKILL.md").read_text(encoding="utf-8")
        for required in (
            "both pre-merge tips",
            "Do not resolve a whole conflicted file with `ours` or `theirs`",
            "new or changed tests",
            "Passing tests alone are not sufficient",
            "Conflict ledger",
            "explicit user instruction or approved repository requirement",
            "do not invoke `commit-push-lore` automatically",
            "git merge --no-ff --no-commit <recorded-source-head>",
            "git merge-base --is-ancestor <recorded-source-head> HEAD",
        ):
            self.assertIn(required, primary)
        self.assertNotIn("unless a line-by-line audit", primary)

        for relative in ("sync-worktrees-primary/SKILL.md", "integrate-goals/SKILL.md"):
            text = (SKILL_ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("REQUIRED SUB-SKILL", text, relative)
            self.assertIn("conflict-preservation rules from `merge-push-primary`", text, relative)


class DeliveryStatePolicyTests(unittest.TestCase):
    def _validate(self, state: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "delivery-state.yaml"
            path.write_text(state, encoding="utf-8")
            return run_script(
                "skills/goal-driven-delivery/scripts/validate_delivery_state.py",
                str(path),
                "--allow-empty",
            )

    def test_twenty_first_agent_is_rejected(self) -> None:
        state = (
            SKILL_ROOT / "goal-driven-delivery" / "assets" / "delivery-state-template.yaml"
        ).read_text(encoding="utf-8").replace("spawned_total: 0", "spawned_total: 21")
        result = self._validate(state)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("AGENT_BUDGET_EXHAUSTED", result.stderr)

    def test_schema_1_4_persists_bounded_execution_windows(self) -> None:
        state = (
            SKILL_ROOT / "goal-driven-delivery" / "assets" / "delivery-state-template.yaml"
        ).read_text(encoding="utf-8")
        self.assertIn('schema_version: "1.4"', state)
        self.assertIn("execution_policy:", state)
        self.assertIn("min_tasks_per_window: 1", state)
        self.assertIn("max_tasks_per_window: 3", state)
        self.assertIn("checkpoint_behavior: report_and_continue", state)
        self.assertIn("execution_windows: []", state)
        result = self._validate(state)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_execution_window_rejects_oversized_or_feedback_waiting_batch(self) -> None:
        state = (
            SKILL_ROOT / "goal-driven-delivery" / "assets" / "delivery-state-template.yaml"
        ).read_text(encoding="utf-8").replace(
            "execution_windows: []",
            """execution_windows:
  - window_id: EW-01
    task_ids: [T-01, T-02, T-03, T-04]
    status: completed
    started_at: "2026-08-06T01:00:00Z"
    closed_at: "2026-08-06T02:00:00Z"
    next_action: wait_for_feedback
    reason: "routine checkpoint"
""".rstrip(),
        )
        result = self._validate(state)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EXECUTION_WINDOW_TASK_LIMIT", result.stderr)
        self.assertIn("invalid next_action", result.stderr)

    def test_completed_checkpoint_requires_commit_push_and_report(self) -> None:
        state = (
            SKILL_ROOT / "goal-driven-delivery" / "assets" / "delivery-state-template.yaml"
        ).read_text(encoding="utf-8").replace(
            "checkpoints: []",
            """checkpoints:
  - checkpoint_id: CP-01
    status: completed
    commit_sha: ""
    pushed: false
    reported_at: ""
""".rstrip(),
        )
        result = self._validate(state)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("completed checkpoint CP-01", result.stderr)

    def test_terminal_state_requires_completion_telemetry(self) -> None:
        state = (
            SKILL_ROOT / "goal-driven-delivery" / "assets" / "delivery-state-template.yaml"
        ).read_text(encoding="utf-8")
        state = state.replace("status: DELIVERY_ACTIVE", "status: TARGET_VERIFIED", 1)
        state = state.replace("candidate:\n  commit: \"\"", "candidate:\n  commit: \"abc123\"")
        state = state.replace("evidence_manifest: \"\"", "evidence_manifest: \"candidate.json\"")
        state = state.replace("status: pending\nstage_user_journeys", "status: target_verified\nstage_user_journeys", 1)
        state = state.replace("model_canary_status: pending", "model_canary_status: passed")
        state = state.replace("model_handshake_status: pending", "model_handshake_status: passed")
        state = state.replace("program_state_path: \"\"", "program_state_path: \"program.yaml\"")
        state = state.replace("baseline_manifest: \"\"", "baseline_manifest: \"baseline.json\"")
        state = state.replace("impact_map: \"\"", "impact_map: \"impact.json\"")
        state = state.replace("evidence_index: \"\"", "evidence_index: \"index.json\"")
        for lane in ("implementation", "automation", "exact_target", "release"):
            state = state.replace(f"{lane}_total: 0", f"{lane}_total: 1")
            state = state.replace(f"{lane}_completed: 0", f"{lane}_completed: 1")
        result = self._validate(state)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("completion_telemetry.status", result.stderr)


class IntegrationPolicyTests(unittest.TestCase):
    def _validate(self, manifest: dict[str, object]) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "program-integration.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            return run_script(
                "skills/integrate-goals/scripts/validate_integration_manifest.py",
                str(path),
            )

    def test_integration_requires_every_goal_pushed_and_verified(self) -> None:
        result = self._validate(
            {
                "schema_version": "1.0",
                "program_id": "program-1",
                "base_commit": "base123",
                "program_state_valid": False,
                "goals": [
                    {
                        "goal_id": "goal-1",
                        "commit_sha": "abc123",
                        "pushed": False,
                        "target_verified": True,
                        "model_routing_valid": True,
                    }
                ],
                "integration_commit": "",
                "clean_worktree": False,
                "full_verification_passed": False,
                "candidate_evidence_valid": False,
                "final_acceptance_model": "gpt-5.6-terra",
                "final_acceptance_thread_id": "",
                "final_acceptance_turn_id": "",
                "model_routing_log": "",
                "implementation_thread_ids": ["implementation-1"],
                "final_acceptance_independent": False,
                "final_acceptance": "pending",
            }
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("goal-1", result.stderr)

    def test_complete_integration_manifest_passes(self) -> None:
        result = self._validate(
            {
                "schema_version": "1.0",
                "program_id": "program-1",
                "base_commit": "base123",
                "program_state_valid": True,
                "goals": [
                    {
                        "goal_id": "goal-1",
                        "commit_sha": "abc123",
                        "pushed": True,
                        "target_verified": True,
                        "model_routing_valid": True,
                        "evidence_lifecycle_valid": True,
                        "completion_telemetry_snapshot": "telemetry/goal-1.json",
                    }
                ],
                "integration_commit": "def456",
                "clean_worktree": True,
                "full_verification_passed": True,
                "candidate_evidence_valid": True,
                "evidence_lifecycle_valid": True,
                "runtime_provenance": {
                    "status": "verified",
                    "candidate_commit": "def456",
                    "evidence_path": "evidence/runtime.json",
                },
                "goal_telemetry_snapshots": [
                    {"goal_id": "goal-1", "snapshot_path": "telemetry/goal-1.json"}
                ],
                "completion_telemetry": {
                    "status": "captured",
                    "snapshot_path": "telemetry/program.json",
                    "captured_at": "2026-07-23T00:00:00Z",
                    "source": "runtime_turn_telemetry",
                    "unavailable_fields": [],
                },
                "final_acceptance_model": "gpt-5.6-terra",
                "final_acceptance_thread_id": "acceptance-1",
                "final_acceptance_turn_id": "acceptance-turn-1",
                "model_routing_log": "model-routing.jsonl",
                "implementation_thread_ids": ["implementation-1"],
                "final_acceptance_independent": True,
                "final_acceptance": "TARGET_VERIFIED",
            }
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class GoalRetrospectivePolicyTests(unittest.TestCase):
    def test_goal_retrospective_skill_and_resources_exist(self) -> None:
        retrospective = SKILL_ROOT / "goal-retrospective"
        self.assertTrue((retrospective / "SKILL.md").is_file())
        self.assertTrue((retrospective / "agents" / "openai.yaml").is_file())
        self.assertTrue((retrospective / "references" / "report-template.md").is_file())

    def test_controller_runs_retrospective_after_completion_receipt(self) -> None:
        controller = (SKILL_ROOT / "product-to-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        delivery = (SKILL_ROOT / "goal-driven-delivery" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        completion_index = controller.index("marked complete")
        retrospective_index = controller.index("Invoke `$goal-retrospective`")
        self.assertLess(completion_index, retrospective_index)
        self.assertIn("completion receipt", controller)
        self.assertIn("never as acceptance evidence", controller)
        self.assertIn("invoke `$goal-retrospective`", delivery)
        self.assertIn("post-completion audit", delivery)

    def test_lifecycle_keeps_retrospective_outside_terminal_state(self) -> None:
        lifecycle = (
            SKILL_ROOT / "product-to-delivery" / "references" / "lifecycle-contract.md"
        ).read_text(encoding="utf-8")
        self.assertIn("`COMPLETE` remains the terminal Program state", lifecycle)
        self.assertIn("GOAL_RETROSPECTIVE_RECORDED", lifecycle)
        self.assertIn("RETROSPECTIVE_PENDING", lifecycle)


if __name__ == "__main__":
    unittest.main()
