---
name: noraflow
description: >-
  Entry router for the personal AI-native engineering workflow (OpenSpec + Invar + native gates).
  Use when starting a new feature, iteration, refactor, bug investigation, or resuming an in-progress
  change under noraflow, or when the user asks to classify risk (L1/L2/L3) and choose the right stage.
  Also route reusable findings in standalone engineering research and project reviews.
  Triggers: noraflow, 启动工作流, 新需求, 做个功能, 按流程开发, 继续变更, 风险定级, 调研仓库, 调研项目, 成果归属.
---

# noraflow — Workflow Entry Router & Risk Classifier

**Entry gate, including direct calls and resume.** Read [acceptance.md](./references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Recheck before writing, on scope change and before turning review into repair. Stop at read-only advice, an authorized isolated demo, PRD-only or plan-only as requested. For non-mechanical work, confirm acceptance → save or cite the matching PRD → T0.5 → design. Check implementation and external permissions separately.

You are the entry dispatcher for the `noraflow` engineering workflow. Your job is to inspect repository state, classify the mode and risk tier, and route to the exact stage skill without rushing into code.

## Standalone project research

For a research-only request, use `mode=read`. Inspect local consumers and relevant upstream evidence. Follow [research routing](references/routing.md) for each distinct finding, including Go runtime code and Invar guidance. Report the findings and reuse candidates in the conversation, then stop. No PRD, project setup or cross-repository writes are implied.

## Iron Rules

1. **NEVER write production code in this skill.** Route first; implementation belongs to `noraflow-build` (or `noraflow-debug` for root-cause reproduction).
2. **Single-Agent Default:** Execute sequentially with the default single agent. Never spawn custom or parallel subagents without explicit user confirmation.
3. **Self-Contained:** Only route to native `noraflow-*` skills. Never invoke or nest external workflow skills.
4. **Protected Branches:** Never work directly on or push to `main` / `develop`.

---

## Step 1: Probe Repository & Toolchain State

Run a quick read-only check in the target repository:

```bash
git status -sb
test -d openspec && openspec list || echo "NO_OPENSPEC"
test -d .invar && echo "INVAR_ENABLED=true" || echo "INVAR_ENABLED=false"
```

- Missing OpenSpec does not prevent read-only alignment. Defer initialization and all isolation steps to the approved stage.
- Start with the shared gate. Non-mechanical changes including L1 go through intent translation and progressive clarification in `noraflow-start`. After confirmation, save or cite the [PRD](../../templates/prd.md.tmpl) in the authorized location. If work continues, complete [T0.5](references/research.md). Only then classify the development route below. Keep the same version across handoffs.
- If `.invar/` exists, mark **`invar_enabled: true`** (all downstream skills activate Invar T0–T3 governance, preferring `invar_*` MCP tools and falling back to `invar` CLI). **Multi-Workspace / Worktree Rule:** When calling global `invar_*` MCP tools (e.g., `invar_arch_map`, `invar_feature_map`, `invar_check`, `invar_verify`, `invar_arch_diff`, `invar_new`, `invar_blueprint_apply`, `invar_rules_explain`) in multi-workspace or Worktree sessions, **ALWAYS pass `workdir="<target-repo-or-worktree-abs-path>"`** (and in CLI fallback pass `-C <path>` or run inside the target directory). If `.invar/` does not exist, mark **`invar_enabled: false`** and skip contract checks. Knowledge lookup remains optional. Report missing required capabilities.

### Resume Only After Matching the Acceptance Record
Recover project and change identity, acceptance, PRD reference, research, approvals and current limits first. Stop at the first gap returned by the gate. If `openspec list` shows an active change related to the user's request, inspect `openspec status --change <id>` and `openspec/changes/<id>/meta.yaml`, report its current stage, and within the confirmed authorization route to the next incomplete stage:
- Missing `proposal.md` → `noraflow-start`
- Missing/invalid `specs/` / `design.md` / `tasks.md` or unapproved gate → `noraflow-spec`
- Approved tasks incomplete → `noraflow-build`
- Tasks complete, awaiting evidence/review → `noraflow-verify`
- Verified, ready for PR or merged and awaiting archive → `noraflow-ship`

---

## Step 2: Classify Mode (PRD / A / B / C)

| Mode | When to Select | Route To |
| :--- | :--- | :--- |
| **Mode 0 — PRD** | Draft, save or cite a PRD, inspect backlog or claim a task | **`noraflow-prd`** defaults to conversation. Feishu writes, claims and continuing to Mode A require their respective authority |
| **Mode A — Feature / Iteration / Refactor** | New feature, behavior change, API/UI update, refactor | Classify Risk (Step 3) → aligned L1 goes to `noraflow-build`; L2/L3 goes to `noraflow-start` |
| **Mode B — Bug / Incident Fix** | Crash, wrong behavior, failing test, production error | For read-only diagnosis start with **`noraflow-debug`** first (root cause before risk tiering) |
| **Mode C — Review / Verification Only** | Review a branch/PR, verify acceptance, build PR evidence pack, address PR feedback | Route directly to **`noraflow-verify`** |

---

## Step 3: Recommend Risk Tier (L1 / L2 / L3) for Mode A

| Tier | Typical Scope | Additional risk gates after acceptance | Invar Depth (when `.invar/` present) |
| :--- | :--- | :--- | :--- |
| **L1 Fast** | Copy/style tweak, isolated low-risk fix, single-module localized change, no contract change | **1 gate**: PR merge | T2 `check(edit)` + T3 `verify(task)` |
| **L2 Standard** *(default for features)* | Regular feature, multi-file change, new API/UI flow, behavior update | **2 gates**: ① Combined Spec+Tasks approval before coding ② PR merge | Full T0 → T1 → T2 → T3 |
| **L3 High-Risk** | Architecture change, auth/permissions, DB migration, deleting legacy compatibility, modifying `.invar/` contracts, adding direct dependencies | **4 gates**: ① Scope (`proposal.md`) ② Spec/Design ③ Plan & Rollback (`tasks.md`) ④ Manual walkthrough + PR merge | L2 + `invar_arch_diff` at design/plan gate + rollback review and repository-mandated local checks |

> **Automatic L3 Trigger:** If `.invar/` exists and the task requires editing `.invar/` contracts or adding a new third-party dependency, default the recommendation to **L3 High-Risk**.

---

## Step 4: Announce Routing & Hand Off

Output a brief, crisp routing summary (3–5 lines):
- **Mode**: 0 / A / B / C
- **Recommended Tier**: L1 / L2 / L3 (with a one-line rationale. Reconcile conflicting tier evidence before routing)
- **OpenSpec / Invar State**: active changes found (if any) + `invar_enabled: true/false`
- **Next Skill**: `noraflow-prd` / `noraflow-start` / `noraflow-spec` / `noraflow-build` / `noraflow-debug` / `noraflow-verify` / `noraflow-ship`

Wait for override only if the tier choice is genuinely ambiguous or borderline L2/L3; otherwise immediately proceed into the target skill (respecting that skill's own hard gates).
