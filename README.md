# GK Engineering — Sol–Terra Spec-Driven Delivery Toolkit

An installable Codex plugin with standalone plan execution and an optional Spec Kit governed lifecycle.

已有实施计划时可直接调用 `$goal-driven-delivery`：读取计划和代码，按依赖实施、集成与验证，持续完成当前范围。它不要求前置文档的审批状态、指定模型、Agent 数量上限或 Program 状态文件。状态记录和参考材料按需使用；提交、推送和部署按实际请求执行。

The optional governed lifecycle remains available through `$product-to-delivery`:

```text
request with no approved PRD
→ ask whether a PRD is needed
├─ PRD_NOT_REQUIRED → lightweight technical-change lane → implement, test, verify
└─ PRD_REQUIRED
   → $grill-me
   → $create-product-prd
   → user approves PRD
   → $assess-goal-scope
   → user chooses split or single Goal (240s silence defaults to single)
   → $create-implementation-plan
   → user approves plan
   → verified Sol/Terra/Luna routing Canary (audited current-model fallback when a role model is unavailable)
   → one or more $goal-driven-delivery sessions/worktrees
   → checkpoint commit + push + progress report
   → $integrate-goals when delivery was split
   → verified final acceptance
   → runtime Goal completion receipt
   → $goal-retrospective auditable post-completion review
```

The toolkit keeps the two control planes separate:

- Spec Kit owns durable artifacts: `spec.md`, `plan.md`, `tasks.md`, approvals, and traceability.
- Codex owns live execution: dependency scheduling, scoped ownership, runtime isolation when needed, retries, integration, and verification. The optional governed controller maintains its own Program administration.

It does not replace the existing `grill-me` skill. The PRD skill consumes the completed conversation or a discovery artifact. The implementation-plan skill is a new, standalone toolkit skill whose planning method is based on the custom planning work in [`jialezhang/skill`](https://github.com/jialezhang/skill/tree/main).

## Install the Codex plugin

From this repository root:

```bash
codex plugin marketplace add .
codex plugin add gk-engineering@gk-skill
```

Restart Codex after installation so the sixteen skills are discovered.

## Install the Spec Kit layer into a project

Install Spec Kit first if `specify` is unavailable:

```bash
uv tool install specify-cli
```

Then run:

```bash
python3 plugins/gk-engineering/scripts/install.py \
  --project /absolute/path/to/project \
  --init-spec-kit
```

The installer adds the local preset, governance extension, and pre-delivery workflow. It does not start delivery or approve either gate.

## Use it

使用 `$grok-collaboration` 监督 Grok CLI 或其他独立 coding agent：按完整成果派工，保留执行者的实现与自检能力，核对模型与会话后低干预跟进，交审后集中验收和反馈。该技能可独立使用，不自动启动下面的 Spec Kit 交付流程；Grok CLI、权限及续接细节按需读取技能内参考。

Video2 直接发布使用 `$local-test-deploy`（本地测试部署）：固定 main 的 SHA，在本地完成完整门禁并生成同版制品，通过 Workbench 上线并核对实际 PID/cwd/current 与公网健康。默认 7 个独立测试分片同时运行、每片 2 worker（总计 14），核对实际进程采样和完整覆盖；禁止静默降并发，入口未支持时先报告阻塞。不重复触发云效或 Actions。用户明确需要云效通道时仍可选择 `$yunzhuan-deploy-aliyun`。

The initial recommended surface is explicit stage commands:

```text
$grill-me

$create-product-prd
Use the completed discovery above. Write the PRD into the current Spec Kit feature.

# After reviewing and explicitly approving the PRD:
$assess-goal-scope

$create-implementation-plan

# Execute an available implementation plan directly:
$goal-driven-delivery
Use /absolute/path/to/plan.md. Implement and verify the requested scope.

# After the governed Program Goal completes, the controller invokes this automatically:
$goal-retrospective
```

`$product-to-delivery` is the convenience controller. When no approved PRD exists and the request can remain a technical change, it first asks whether a PRD is needed and gives a recommendation. An explicit `PRD_NOT_REQUIRED` choice enters a lightweight technical-change lane without Spec Kit governance artifacts. The governed lane still pauses at both human approval gates. Silence never chooses the PRD lane, skips a PRD, or approves a PRD/plan. The only timed default is Goal packaging: after a 240-second unanswered split prompt, delivery remains one Goal and records `timeout_default_single`.

## Delivery policy

Standalone `$goal-driven-delivery` accepts file-based or conversational implementation plans. It uses available models, delegates when useful without skill-imposed numerical limits, prioritizes an early runnable vertical path, and reuses valid evidence. It does not require routing handshakes, fixed state schemas, completion receipts, or checkpoint pushes. Only relevant references are loaded.

The following policies belong to the existing optional governed `$product-to-delivery` workflow and its compatibility validators; they are not prerequisites imposed by standalone `$goal-driven-delivery`:

- Technical changes may bypass PRD creation only after the user explicitly chooses `PRD_NOT_REQUIRED`; if product or governed risk boundaries emerge, the controller reclassifies before continuing.
- Scope is inspected before planning. P80 above 8 hours recommends splitting; above 10 hours strongly recommends it. Users may still choose one Goal.
- Sol is preferred for PRD, scope, planning, and genuine product/plan/architecture/high-risk security conflicts. If Sol is unavailable, the current main model continues under audited `sol_route_fallback`; Goal work does not block on Sol availability.
- Terra is preferred for delivery control, implementation, debugging, rework, integration, and
  acceptance. After three failed raw Terra route attempts, the current model continues under
  `terra_route_fallback`; final acceptance still uses a fresh independent read-only reviewer.
- Luna is preferred for routine checks and build/checklist review. If the active routing surface
  does not expose Luna, the current model continues under `luna_route_fallback`.
- A runtime without per-turn model switching runs the transition Canary as four consecutive turns
  in one persistent current-model context; unavailable role slots use audited fallbacks. Missing
  Luna, transition switching, routing evidence, or a completion receipt keeps a verified Goal
  active for recovery and never terminally marks it `blocked`.
- Any failed model call is quarantined locally and the same work continues on another available or
  current model under audited fallback. A routing failure by itself never stops the Goal.
- Every browser interaction and browser evidence is produced exclusively through Ego Lite
  `ego-browser`, including fallback acceptance.
- Raw native spawn arguments and runtime `turn_context.payload.model` prove routing. The optional
  route-guard nonce is supplemental evidence; its absence alone does not block the Gate. A model
  mismatch still fails closed.
- A historical missing/empty routing log may be recovered only by atomically revalidating durable
  routing records against raw rollouts with `scripts/recover_model_routing.py`. Recovery supersedes
  the old receipt and requires a newly issued completion receipt; it never grandfathers missing
  evidence.
- The normal Agent target is 8, soft limit 12, cumulative hard limit 20, maximum nesting depth 1, and at most 3 parallel Goal sessions.
- Legacy governed state validators retain their execution-window schema; standalone execution selects useful dependency-ready work without a fixed batch size and continues after routine progress reports.
- Each runnable stage ends with focused checks, an owned-file commit, verified push, and a fixed-denominator progress report.
- Multi-Goal delivery is accepted only after a clean integration commit passes the complete approved verification path.
- After the runtime Program Goal completes, `$goal-retrospective` reconciles the completion receipt, approved plan, delivery evidence, invalid runs, Git/runtime identity, time/Token口径, and next-cycle actions. It is a post-completion audit, not an acceptance gate.

## Skill depth

The entry `SKILL.md` files describe the workflow and route to relevant detail. Load `references/`, templates, and scripts only where the task needs them. `$goal-driven-delivery` keeps ordinary implementation independent of the legacy governed schemas retained for existing callers.

| Skill | Full procedure behind the entry point |
| --- | --- |
| `$commit-push-lore` | Scoped staging, repository-compliant Lore commit messages, optional current-branch push, and post-commit verification without disturbing unrelated work |
| `$merge-push-primary` | Merge current-branch changes into local main before committing and pushing, verify the result, remain on main, and safely delete the local source branch |
| `$sync-worktrees-primary` | Active-worktree inventory, clean-source consolidation into remote primary, commit-ancestry proof, documented service restart, and runtime-revision health evidence |
| `$unify-brach` | Reconcile local and remote branches, detached and dirty worktrees, and stashes into main; commit by theme, verify the push, then delete accounted sources |
| `$local-test-deploy`（本地测试部署） | Video2 本地全量测试、类型检查、构建与审计绑定固定 SHA；校验完整源码及前端制品后通过 Workbench 直接上线，核对实际 PID/cwd/current 与内外网健康，不重复云效测试 |
| `$yunzhuan-deploy-aliyun` | PAT API 与 Workbench CLI 优先；按可信基线与改动影响选择局部测试或全量十三路（含十个普通测试分片），保留必要质量门禁、可信制品和运行身份核验；同版本只补失败 Job，同一可信制品重部署不重复测试 |
| `$product-to-delivery` | Lifecycle state detection, approval protocol, stage routing, recovery, and Sol/Terra authority boundaries |
| `$create-product-prd` | Discovery normalization, repository and user evidence, product-state modeling, requirement metadata, independent review, and deterministic PRD validation |
| `$assess-goal-scope` | Repository-based work packages, P50/P80/P90 sizing, split recommendation, timeout decision, dependency/conflict graph, and Goal boundary handoff |
| `$create-implementation-plan` | Direction readiness, architecture and ownership contracts, complete milestone/task baseline, dependency graph, delegation map, exact-target verification, independent plan review, and cross-artifact validation |
| `$goal-driven-delivery` | Plan-to-implementation execution, dependency scheduling, optional delegation without prescribed models or numerical caps, focused verification, evidence reuse, proportional recovery notes, and continuous progress |
| `$integrate-goals` | Clean integration worktree, ordered Goal merge, conflict routing, full verification, Luna acceptance, and cross-session evidence/telemetry aggregation |
| `$review-delivery-gate` | Luna routine evidence review, Terra code-quality review, Sol escalation classification, exact-target acceptance, and final PRD-to-runtime reconciliation |
| `$goal-retrospective` | Post-completion Goal identity and cost reconciliation, actual-stage reconstruction, invalid-run accounting, plan/acceptance audit, and executable next-cycle rules |
| `$project-code-stats` | Read-only counts for source, tests, and optional `docs/` text; reports physical, nonblank, and net code lines with like-for-like baseline comparison |
| `$grok-collaboration` | 完整交付派工、执行者自主实现与自检、低干预监督和集中验收；附 Grok headless、明确会话续接、权限、ACP 与用量边界参考 |

The planning skill is therefore not a reduced replacement for the earlier planning work. It preserves the high-value readiness, responsibility-replacement, verification, rollback, and Legacy-exit methods, while removing repeated prose and treating unsupported implementation guesses as `VERIFY_FIRST` rather than facts.

The optional Spec Kit workflow prepares PRD, scope, plan, tasks, and verification artifacts only:

```bash
specify workflow run sol-terra-pre-delivery \
  --input feature="Describe the feature"
```

The workflow uses the integration's current model. The stage skills prefer Sol when it is live and otherwise record `sol_route_fallback`, so an unavailable Sol route cannot prevent Goal delivery.

Do not use that external workflow and `$goal-driven-delivery` as concurrent implementation controllers. Delivery is owned by the Codex skill.

## Validate the package

```bash
python3 plugins/gk-engineering/scripts/validate_toolkit.py
```

The validator checks the plugin, all skills, Spec Kit manifests, templates, and cross-file IDs. A full smoke test additionally installs the Spec Kit components into a disposable initialized project.
