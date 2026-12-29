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

**Entry gate, including direct calls and resume.** Read [acceptance.md](../noraflow/references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Recheck before writing, on scope change and before turning review into repair. Stop at read-only advice, an authorized isolated demo, PRD-only or plan-only as requested. For non-mechanical work, confirm acceptance → save or cite the matching PRD → T0.5 → design. Check implementation and external permissions separately.

Translate an approved `proposal.md` into verifiable OpenSpec Delta specs, concise technical design, and a 2–5 minute atomic task plan — validated by `openspec validate --strict` and approved by the human **before any implementation begins**.

## Mandatory evidence and recurrence checks

Follow [EV and EP](../noraflow/references/evidence.md). Define evidence by accepted ID before tests. Record independent incidents immediately and run `gate.py incidents` for each root cause. Verify and ship must review original outputs and run `gate.py proof` for this snapshot. Never close an unresolved prevention item or deliver an unresolved severe incident.

## Iron Rules

1. **NEVER write production code in this skill.** Only edit OpenSpec change artifacts (`specs/`, `design.md`, `tasks.md`, `meta.yaml`).
2. **Invar T0 Before Designing (when `.invar/` exists):** Always read architecture boundaries, conventions, and PatternPacks *before* writing `design.md` or `tasks.md`.
3. **Specs Define Behavior, Not Code:** Delta `specs/` capture observable behavior, edge cases, rule precedence, and testable Given/When/Then scenarios — never internal function names or step-by-step code plans.
4. **Hard Validation Gate:** `openspec validate <change-id> --strict --no-interactive` MUST pass before presenting artifacts for human approval.
5. **Hard Pre-Coding Approval Gate:** Never proceed to `noraflow-build` without explicit user sign-off.

---

## Step 1: Ground in Specs, Repo Rules & Invar T0

1. Re-read `openspec/changes/<change-id>/proposal.md`, `meta.yaml`, and any existing `openspec/specs/<capability>/spec.md` being modified.
2. Read the repository's `AGENTS.md` (or `CLAUDE.md`) to capture exact test/build/lint commands and local conventions.
3. **Invar T0 Architectural Grounding (when `.invar/` exists):**
   - **Multi-Workspace / Worktree Rule:** When calling global `invar_*` MCP tools in multi-workspace or Worktree sessions, **ALWAYS pass `workdir="<target-repo-or-worktree-abs-path>"`** (in CLI fallback, pass `-C <path>` or run inside the target directory).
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

## Step 5: Human Approval Gate (Pre-Coding Hard Stop)

Present a crisp decision brief for user sign-off:
- **Change ID & Risk Tier** (`L2` or `L3`) + `invar_enabled` status
- **Key Behavior Contracts** (summary of Delta `specs/` + edge cases / precedence)
- **Implementation & Verification Plan** (files touched, Invar PatternPacks used, TDD vs. evidence tasks, rollback note on L3)
- **Validation Output**: `openspec validate <change-id> --strict` PASSED

If the user requested the plan only, present it and stop. Otherwise reuse a verified decision for this revision or ask for approval of the specification and implementation plan. Record any change of permission from plan to implementation only on explicit instruction.
Once approved and authorized to implement:
1. Record the decision in `meta.yaml`. Set `spec_approved: true`, `approval_project`, `approval_change_id` and `approval_version` to the accepted identity and revision, and `design_approval` to the actual decision reference. L3 also records `rollback_approval` and rechecks the independent `scope_approval` against `scope_approval_project`, `scope_approval_change_id` and `scope_approval_version`. Set the lifecycle stage to `spec_approved` and increment `handoff_gates_hit`. Clear all these approval fields when the accepted scope changes. Never transfer approvals by version number alone.
2. **Feishu PRD Sync (only with sync permission, verified ownership and linkage via `meta.yaml` `ticket.system == "feishu"` or `Feishu-PRD: <project>:<table_id>:<record_id>`):** Explicitly invoke **`noraflow-prd` Mode 3** to update the Feishu Base record with `PRD 状态: ["已定稿"]`, `OpenSpec Change ID: "<change-id>"`, and (if the feature branch/Worktree already exists) `进度备注: "分支 <branch> 开发中"`.
3. Hand off to **`noraflow-build`** (optionally noting that for large L3 tasks, the user may start a fresh session for `noraflow-build` using these saved files as clean handoff).
