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

Turn a rough requirement into an unambiguous, bounded OpenSpec change proposal before any design or code is written.

## Iron Rules

1. **NEVER write production code in this skill.**
2. **Quantify vague words.** Turn words like "fast", "real-time", "safe", "compatible", or "reasonable" into concrete numbers, precedence rules, or explicit bounds (e.g., "max delay 3 seconds", "new rule overrides legacy rule").
3. **Explicit Non-Goals are mandatory.** Every proposal must state what is intentionally out of scope.
4. **Respect Gate 1 on L3:** On **L3 High-Risk**, STOP after writing `proposal.md` and wait for explicit user approval of scope before entering `noraflow-spec`. On **L2 Standard**, you may flow directly into `noraflow-spec` once clarification questions are answered (combining Gate 1 + Gate 2 into a single pre-coding review).

---

## Step 1: Discover Existing Context

1. **Worktree-First & OpenSpec Initialization:**
   - When starting an **L2/L3** change that will use an isolated Git Worktree (**mandatory on L3**, **recommended on L2**), **prefer creating the feature branch / Git Worktree BEFORE running `openspec init` or authoring `openspec/changes/<change-id>/`** (`git worktree add ../<repo>-<change-id> -b feat/<change-id> origin/main`) so `openspec/` drafts live directly inside the Worktree and `main` remains clean. (If drafts are written in the main checkout first during early exploration, `noraflow-build` Step 1 will explicitly migrate them into the new Worktree and clean up the main checkout.)
   - Ensure OpenSpec is initialized in the active working directory/worktree: if `openspec/` does **not** exist yet, automatically initialize it with `openspec init --tools none --no-animation` and continue seamlessly; if it already exists, proceed normally.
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
   - Treat a PRD draft as **raw input**, never copy it verbatim into `openspec/specs/` or maintain both in parallel after coding starts.
   - **External PRD (Feishu / Notion / Issue):** Extract ambiguities and edge cases first, link the source URL in `meta.yaml` (`ticket.url`) and `proposal.md` (`Why`), and distill observable behavior into Delta `specs/`.
   - **Local Markdown / wireframe draft:** Keep speculative unapproved brainstorming outside `openspec/changes/`; once committed to build, optionally store small reference drafts under `openspec/changes/<change-id>/attachments/` (passes `openspec validate --strict` and moves automatically with `openspec archive`).
   - **Epic / multi-feature PRD:** Split into independently shippable `L2` changes referencing the same parent PRD URL instead of one giant change.

---

## Step 2: Socratic Clarification (Bounded, High-Leverage)

Ask focused clarifying questions — **at most 2–4 high-leverage questions per round** — targeting only genuine ambiguities that change scope, UX, permissions, edge cases, or rule precedence:
- Target users / roles & permission boundaries
- Quantified thresholds (latency, limits, retry counts, timeouts)
- Conflict precedence (when two rules collide, which wins?)
- Failure / fallback behavior and explicit Non-Goals

Skip questions already answered by the codebase or existing `openspec/specs/`.

---

## Step 3: Scaffold Change via OpenSpec CLI

1. Choose a short kebab-case `<change-id>` (e.g., `add-user-profile`, `refactor-rbac-policy`).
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
2. `openspec/changes/<change-id>/meta.yaml` — recording `change_id`, `risk_level` (`L2` or `L3`), `stage: proposed`, `invar_enabled`, `created_at`, and empty placeholders for `branch`, `pr_url`, `evidence_digest`, `ticket`, and `metrics`.
3. **Git Tracking Rule:** Do **NOT** add `openspec/changes/` to `.gitignore`. Prefer drafting directly inside the feature branch / Git Worktree so `main` stays untouched; if exploratory drafts were temporarily written on the main checkout, migrate them cleanly into the new Worktree in `noraflow-build` Step 1 and remove the leftover untracked drafts from `main`. Once implementation begins on the feature/fix branch, commit `openspec/changes/<change-id>/` alongside code on that branch (never directly on `main`).

---

## Step 5: Gate Decision & Hand Off

- **L3 High-Risk (Gate 1 — Hard Stop):** Present a concise summary of `proposal.md` (Goal, Capabilities, Non-Goals, Legacy Impact, Open Questions = 0) and ask the user to **approve the scope**. Do NOT start `noraflow-spec` until approved.
- **L2 Standard:** Confirm `proposal.md` and `meta.yaml` are written, summarize the agreed scope in 3–5 bullets, and proceed to **`noraflow-spec`** (where Gate 1 + Gate 2 are approved together before coding).
