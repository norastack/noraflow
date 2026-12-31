---
name: noraflow-start
description: >-
  Stage 1 of noraflow: Socratic requirement clarification, scope alignment, OpenSpec change
  scaffolding, and proposal authoring (proposal.md + meta.yaml). Use after noraflow classifies
  a task as L2/L3, when a bug escalates to a spec change, or when the user wants to clarify
  and propose a new change before design or coding.
  Triggers: noraflow-start, 澄清需求, 写提案, 新建变更, proposal, 范围对齐.
---

# noraflow-start — Intent Clarification & OpenSpec Proposal

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。先澄清可观察行为，获准后才建立 OpenSpec 提案。

For Go projects with Invar, follow the [worktree Code Map](../noraflow/references/code-map.md). Locate existing entry points and consumers before scoping the change. Bind scope to a registered entry ID and verify its source location. After authorized initialization, finish all pending invar_code_semantics batches in this session.

## Iron Rules

1. **NEVER write production code in this skill.**
2. Use observable behavior or agreed measurements. Never invent missing targets.
3. Keep scope, explicit non-goals, authorization and the approval version together.
4. L3 needs separate scope approval before design. For L2 include ordinary technical delegation in the acceptance discussion. Without a grant obtain spec and task approval.

## Step 1: Discover Existing Context (read-only)

1. Check actual code, history, tests, prior answers and limits. Do not initialize a missing project.
2. List existing specs and active changes so the proposal stays aligned with current behavior:
   ```bash
   openspec list --specs
   openspec list
   ```
3. If the task touches legacy rules or compatibility (e.g., removing an old rule), check archived change history (`openspec list --archived` and relevant `openspec/changes/archive/*/proposal.md` or `design.md`) to understand *why* the old rule existed.
4. **Invar Integration (only if `.invar/` exists):**
   - Query the feature ownership map via MCP `invar_feature_map(workdir="<target-repo-or-worktree-abs-path>")` (fallback CLI: `invar -C <path> feature list` / `invar -C <path> feature affected`, or run inside the target directory) to identify which existing features/domains are impacted. Always pass `workdir="<target-repo-or-worktree-abs-path>"` on global `invar_*` MCP calls in multi-workspace or Worktree sessions.
   - Note impacted features and whether `.invar/` contracts or new dependencies might change (if yes, confirm tier is **L3**).
5. **PRD Draft Intake (when the user supplies a PRD / Feishu doc / local draft):**
   - Check whether the existing PRD, Issue or spec already covers the current scope. Reuse matching records and fill only gaps. Keep drafts in conversation until confirmed. Reference the original when writing approved change artifacts.
   - **External PRD (Feishu / Notion / Issue):** Extract ambiguities and edge cases first. At Step 4 link the source URL in `meta.yaml` (`ticket.url`) and `proposal.md` (`Why`), and distill observable behavior into Delta `specs/`.
   - **Local Markdown / wireframe draft:** Keep speculative unapproved brainstorming outside `openspec/changes/`; once committed to build, optionally store small reference drafts under `openspec/changes/<change-id>/attachments/` (passes `openspec validate --strict` and moves automatically with `openspec archive`).
   - **Epic / multi-feature PRD:** Split into independently shippable `L2` changes referencing the same parent PRD URL instead of one giant change.

---

## Step 2: IT, CQ and explicit acceptance

For [Go changes](../noraflow/references/go-development.md), identify the caller, a successful outcome, a failure the caller can observe, and the existing behavior to preserve. Resolve material ambiguities before choosing a framework or package.

Use [plain-language explanations and isolated demos](../noraflow/references/dialogue.md) as needed. Preserve earlier answers and rejections across follow-ups. Ask one decision-changing question at a time by default. Present the complete versioned acceptance draft. Reuse a matching explicit decision or wait for one. Save or cite the [matching PRD](../../templates/prd.md.tmpl) within current authority. For PRD-only, deliver and stop. Otherwise run [T0.5](../noraflow/references/research.md). Return to alignment if its conclusions change acceptance.

For L3, resolve `approve-scope` before design or technical planning, even for plan-only requests. Use a scope summary in conversation when only a plan is authorized. Preserve history, clear invalid fields listed in `clear` from the active handoff and bind `scope_approval` to `scope_approval_project`, `scope_approval_change_id` and `scope_approval_version`. Recover matching decisions from original evidence. Never renew design or rollback approval when updating scope. If the request stops at a plan, return that plan in the authorized format and stop. L1 can continue with a lightweight record and existing tools. L2/L3 proceed only within the confirmed scope.

## Step 3: Scaffold Change via OpenSpec CLI

Prepare a feature branch first. Use an isolated worktree for L3, recommended for L2. Run `openspec init --tools none --no-animation` only if needed in this approved working directory. Resolve missing tools before writing specs.

1. Reuse the confirmed task identifier as a short kebab-case `<change-id>` (e.g., `add-user-profile`, `refactor-rbac-policy`).
2. Create the change directory using OpenSpec CLI:
   ```bash
   openspec new change <change-id> --goal "<one-sentence goal>"
   ```
3. Inspect the schema guidance if needed:
   ```bash
   openspec instructions proposal --change <change-id>
   ```

---

## Step 4: Write `proposal.md` and `meta.yaml`

Follow [proposal-guide.md](./references/proposal-guide.md) to write:
1. `openspec/changes/<change-id>/proposal.md` — covering **Why**, **What Changes**, **Capabilities** (`New Capabilities` / `Modified Capabilities`, using exact paths from `openspec list --specs` for modified ones), **Non-Goals**, **Impact** (including Invar `FeatureMap` blast radius when applicable), and **Open Questions** (must be empty before approval).
2. `openspec/changes/<change-id>/meta.yaml` — recording project, confirmed acceptance, PRD reference and research fields from the shared template, `change_id`, `risk_level` (`L2` or `L3`), `stage: proposed`, `invar_enabled`, `created_at`, and empty placeholders for `branch`, `pr_url`, `evidence_digest`, `ticket`, and `metrics`.
3. Track only this change on its branch. Preserve existing drafts and unrelated work in the original checkout. If needed, follow the [non-destructive copy procedure](../noraflow-build/references/tdd-worktree-and-invar.md). Do not ignore `openspec/changes/` or commit to a protected branch.

---

## Step 5: Gate Decision & Hand Off

- **L3 High-Risk (Gate 1 — Hard Stop):** Present a concise summary of `proposal.md` (Goal, Capabilities, Non-Goals, Legacy Impact, Open Questions = 0) and obtain **scope approval** if a matching decision does not already exist. Do NOT start `noraflow-spec` until approved.
- **L2 Standard:** Confirm `proposal.md` and `meta.yaml` are written, summarize the agreed scope in 3–5 bullets, and proceed to **`noraflow-spec`** (strict validation and technical decision).
