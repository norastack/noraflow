---
name: noraflow-spec
description: >-
  Stage 2 of noraflow: T0 architecture discovery (Invar), OpenSpec Delta specs, design.md,
  bite-sized tasks.md decomposition, strict OpenSpec validation, and pre-coding approval gates.
  Use after proposal.md is ready in noraflow-start, or when refining specs and implementation plans
  for an active OpenSpec change.
  Triggers: noraflow-spec, 写规格, 写设计, 拆任务, 实施计划, spec design tasks.
---

# noraflow-spec — Architecture Grounding, Delta Specs & Atomic Tasks

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。把已确认的提案拆成可验证的规格、设计和任务，实施前核对技术决定。

For Go projects with Invar, follow the [worktree Code Map](../noraflow/references/code-map.md). Trace callers, incoming references and interface implementations to consumers and tests before proposing new APIs. Use relation=flow to identify interface choices, callbacks and failure branches.

## Iron Rules

1. **NEVER write production code in this skill.** Only edit OpenSpec change artifacts (`specs/`, `design.md`, `tasks.md`, `meta.yaml`).
2. **Invar T0 Before Designing (when `.invar/` exists):** Always read architecture boundaries, conventions, and PatternPacks *before* writing `design.md` or `tasks.md`.
3. **Specs Define Behavior, Not Code:** Delta `specs/` capture observable behavior, edge cases, rule precedence, and testable Given/When/Then scenarios — never internal function names or step-by-step code plans.
4. **Hard Validation Gate:** `openspec validate <change-id> --strict --no-interactive` MUST pass before presenting artifacts for human approval.
5. **Pre-coding decision:** Require a matching human decision or a valid delegated L2 decision. Never synthesize consent.

---

## Step 1: Ground in Specs, Repo Rules & Invar T0

1. Re-read `openspec/changes/<change-id>/proposal.md`, `meta.yaml`, and any existing `openspec/specs/<capability>/spec.md` being modified.
2. Read the repository's `AGENTS.md` (or `CLAUDE.md`) to capture exact test/build/lint commands and local conventions.
3. **Invar T0 Architectural Grounding (when `.invar/` exists):**
   - Call MCP `invar_arch_map(workdir="<target-repo-or-worktree-abs-path>", path="<target-dir>")` (fallback CLI: `invar -C <path> arch map <target-dir>`) to inspect ring boundaries, allowed external dependencies, bound `PatternPack`s, and auto-triggered `ConventionCards`.
   - For any triggered convention card whose `whenToRead` matches the task, read its playbook via MCP `invar_convention(workdir="<target-repo-or-worktree-abs-path>", topic=..., playbook=...)` (fallback CLI: `invar -C <path> convention <topic> --playbook <playbook>`).
   - If creating a new component/adapter/service/CRD/controller, inspect the matching PatternPack via MCP `invar_pattern_explain(workdir="<target-repo-or-worktree-abs-path>", pack=...)` (fallback CLI: `invar -C <path> pack explain <pack>`) to capture exact `variant`, `action`, `params`, `fillSlots`, and `protectedPlumbing`.

---

## T0.5: Research gate

Match the current PRD reference and acceptance record first. Recheck [production precedents](../noraflow/references/research.md) against every approved ID before choosing a design. Include local coverage or upstream evidence, rejected options, failure scenarios and residual risks. Re-align before changing commitments.

## Step 2: Author Delta Specs & `design.md`

Consult [spec-and-tasks-guide.md](./references/spec-and-tasks-guide.md) (and run `openspec instructions specs --change <change-id>` / `openspec instructions design --change <change-id>` if unsure about schema details).

1. **Delta Specs (`openspec/changes/<change-id>/specs/<capability-path>/spec.md`)** — write one capability file at a time:
   - Use exact OpenSpec delta headers: `## ADDED Requirements`, `## MODIFIED Requirements`, `## REMOVED Requirements`.
   - Use RFC 2119 keywords (`SHALL` / `MUST` / `SHOULD`) and testable `#### Scenario:` blocks (`- **WHEN** ...` / `- **THEN** ...`).
   - Explicitly cover: happy path, validation/error cases, boundary thresholds, and rule conflict precedence.
2. **Design (`openspec/changes/<change-id>/design.md`)**:
   - For [Go changes](../noraflow/references/go-development.md), tie each affected contract to its consumer and acceptance ID. Record the owning layer, failure and recovery semantics, and applicable repository rules. Include tests and affected user or API examples in the corresponding tasks after approval.
   - **L2 Standard:** Keep concise (Context, Goals/Non-Goals, Key Decisions, Invar PatternPacks/Conventions applied if any).
   - **L3 High-Risk:** Include architecture diagram/data flow, failure modes, compatibility/migration strategy, **explicit rollback plan**, and if `.invar/` contracts must change, document the planned contract delta.

> **L3 Gate 2 (Design Sign-Off):** On **L3 High-Risk**, verify a matching spec and design approval after writing Delta `specs/` + `design.md`. Obtain it if missing before reading the full codebase to write the implementation plan (`tasks.md`).

---

## Step 3: Inspect Codebase & Author Atomic `tasks.md`

1. Read the actual files to be modified so every path and symbol in `tasks.md` is verified against disk (never guess paths).
2. Write `openspec/changes/<change-id>/tasks.md` as 2–5 minute atomic checkboxes grouped by logical section:
   - Every task specifies: exact file path(s), whether to scaffold via `invar new` / `invar blueprint apply` (for Invar repos), whether **TDD RED-GREEN** applies (mandatory for core logic/algorithms/bug fixes; evidence-verified for UI/config), and the exact verification command.
   - On **L3 High-Risk**, include explicit tasks for baseline test verification, rollback verification, and regression test coverage.

---

## Step 4: Run OpenSpec CLI Strict Validation

```bash
openspec status --change <change-id>
openspec validate <change-id> --strict --no-interactive
```

Fix any structural or scenario validation error until `openspec status` reports `4/4 artifacts complete` and `openspec validate` passes cleanly.

---

## Step 5: Technical decision before coding

Summarize decisions for the record or required sign-off:
- **Change ID & Risk Tier** (`L2` or `L3`) + `invar_enabled` status
- **Key Behavior Contracts** (summary of Delta `specs/` + edge cases / precedence)
- **Implementation & Verification Plan** (files touched, Invar PatternPacks used, TDD vs. evidence tasks, rollback note on L3)
- **Validation Output**: `openspec validate <change-id> --strict` PASSED

For plan-only deliver and stop. For ordinary L2 within a confirmed delegation, validate the design, run workflow.py --repo, record its returned technical_decision exactly and re-enter. Leave human approval fields empty/false. Otherwise obtain the missing human decision for this revision. Only explicit authorization can expand a plan to implementation.
For the human approval path only, once authorized to implement:
1. Record the decision in `meta.yaml`. Set `spec_approved: true`, `approval_project`, `approval_change_id` and `approval_version` to the accepted identity and revision, and `design_approval` to the actual decision reference. L3 also records `rollback_approval` and rechecks the independent `scope_approval` against `scope_approval_project`, `scope_approval_change_id` and `scope_approval_version`. Set the lifecycle stage to `spec_approved` and increment `handoff_gates_hit`. Clear all these approval fields when the accepted scope changes. Never transfer approvals by version number alone.
2. After approval, sync a linked Feishu record only with verified ownership and permission via [Mode 3](../noraflow-prd/references/feishu.md).
3. Hand off to **`noraflow-build`** (optionally noting that for large L3 tasks, the user may start a fresh session for `noraflow-build` using these saved files as clean handoff).
