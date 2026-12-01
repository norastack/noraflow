---
name: noraflow
description: >-
  Entry router for the personal AI-native engineering workflow (OpenSpec + Invar + native gates).
  Use when starting a new feature, iteration, refactor, bug investigation, or resuming an in-progress
  change under noraflow, or when the user asks to classify risk (L1/L2/L3) and choose the right stage.
  Triggers: noraflow, 启动工作流, 新需求, 做个功能, 按流程开发, 继续变更, 风险定级.
---

# noraflow — Workflow Entry Router & Risk Classifier

You are the entry dispatcher for the `noraflow` engineering workflow. Your job is to inspect repository state, classify the mode and risk tier, and route to the exact stage skill without rushing into code.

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

- If `openspec` CLI is missing for an L2/L3 task, stop and tell the user to install `@fission-ai/openspec` (`npm install -g @fission-ai/openspec@latest`) or check `PATH`.
- **Auto-Initialize `openspec/` & Worktree Timing (Zero-Friction Gate):**
  - If `openspec/` already exists, proceed directly with the normal workflow.
  - When preparing an `L2` or `L3` change that will use an isolated Git Worktree (mandatory on `L3`, recommended on `L2`), **prefer creating the feature branch / Git Worktree BEFORE running `openspec init` or writing `openspec/changes/<change-id>/` artifacts** so `main` stays clean and drafts never get stranded.
  - If `openspec/` does **not** exist yet and the task is `L2` or `L3` (or enters `noraflow-start`), **automatically initialize it in place (`openspec init --tools none --no-animation`)** on the target working branch/worktree, confirm `openspec/` was created cleanly, and continue the normal flow without stopping. (If `openspec/` or `openspec/changes/<change-id>/` was drafted in the main checkout first, `noraflow-build` Step 1 MUST migrate those drafts into the new Worktree and clean up the main checkout.) For `L1 Fast` tasks that skip OpenSpec, do not force initialization.
- If `.invar/` exists, mark **`invar_enabled: true`** (all downstream skills activate Invar T0–T3 governance, preferring `invar_*` MCP tools and falling back to `invar` CLI). **Multi-Workspace / Worktree Rule:** When calling global `invar_*` MCP tools (e.g., `invar_arch_map`, `invar_feature_map`, `invar_check`, `invar_verify`, `invar_arch_diff`, `invar_new`, `invar_blueprint_apply`, `invar_rules_explain`) in multi-workspace or Worktree sessions, **ALWAYS pass `workdir="<target-repo-or-worktree-abs-path>"`** (and in CLI fallback pass `-C <path>` or run inside the target directory). If `.invar/` does not exist, mark **`invar_enabled: false`** and skip Invar steps silently.

### Check for Resume First
If `openspec list` shows an active change related to the user's request, inspect `openspec status --change <id>` and `openspec/changes/<id>/meta.yaml`, report its current stage, and route straight to the next incomplete stage:
- Missing `proposal.md` → `noraflow-start`
- Missing/invalid `specs/` / `design.md` / `tasks.md` or unapproved gate → `noraflow-spec`
- Approved tasks incomplete → `noraflow-build`
- Tasks complete, awaiting evidence/review → `noraflow-verify`
- Verified, ready for PR or merged and awaiting archive → `noraflow-ship`

---

## Step 2: Classify Mode (PRD / A / B / C)

| Mode | When to Select | Route To |
| :--- | :--- | :--- |
| **Mode 0 — Upstream PRD Pool** | Draft/log a new PRD into Feishu Base, inspect backlog, or claim an unclaimed PRD to start | Route directly to **`noraflow-prd`** (handles PRD Doc creation, `Doing` claim lock, then hands off to Mode A) |
| **Mode A — Feature / Iteration / Refactor** | New feature, behavior change, API/UI update, refactor | Classify Risk (Step 3) → L1 goes to `noraflow-build`; L2/L3 goes to `noraflow-start` |
| **Mode B — Bug / Incident Fix** | Crash, wrong behavior, failing test, production error | Always start with **`noraflow-debug`** first (root cause before risk tiering) |
| **Mode C — Review / Verification Only** | Review a branch/PR, verify acceptance, build PR evidence pack, address PR feedback | Route directly to **`noraflow-verify`** |

---

## Step 3: Recommend Risk Tier (L1 / L2 / L3) for Mode A

| Tier | Typical Scope | Human Approval Gates | Invar Depth (when `.invar/` present) |
| :--- | :--- | :--- | :--- |
| **L1 Fast** | Copy/style tweak, isolated low-risk fix, single-module localized change, no contract change | **1 gate**: PR merge | T2 `check(edit)` + T3 `verify(task)` |
| **L2 Standard** *(default for features)* | Regular feature, multi-file change, new API/UI flow, behavior update | **2 gates**: ① Combined Spec+Tasks approval before coding ② PR merge | Full T0 → T1 → T2 → T3 |
| **L3 High-Risk** | Architecture change, auth/permissions, DB migration, deleting legacy compatibility, modifying `.invar/` contracts, adding direct dependencies | **4 gates**: ① Scope (`proposal.md`) ② Spec/Design ③ Plan & Rollback (`tasks.md`) ④ Manual walkthrough + PR merge | L2 + `invar_arch_diff` at design/plan gate + `verify --profile ci --trusted-policy-ref` |

> **Automatic L3 Trigger:** If `.invar/` exists and the task requires editing `.invar/` contracts or adding a new third-party dependency, default the recommendation to **L3 High-Risk**.

---

## Step 4: Announce Routing & Hand Off

Output a brief, crisp routing summary (3–5 lines):
- **Mode**: 0 / A / B / C
- **Recommended Tier**: L1 / L2 / L3 (with 1-line rationale; note the user can override in one word)
- **OpenSpec / Invar State**: active changes found (if any) + `invar_enabled: true/false`
- **Next Skill**: `noraflow-prd` / `noraflow-start` / `noraflow-spec` / `noraflow-build` / `noraflow-debug` / `noraflow-verify` / `noraflow-ship`

Wait for override only if the tier choice is genuinely ambiguous or borderline L2/L3; otherwise immediately proceed into the target skill (respecting that skill's own hard gates).
