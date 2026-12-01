---
name: noraflow-ship
description: >-
  Stage 5 of noraflow: protected-branch-safe delivery, PR preparation with evidence pack,
  post-merge OpenSpec archive & spec sync, Worktree cleanup, and dual-channel knowledge
  capture (OpenSpec specs + ~/.invar/ cross-project conventions / regression tests).
  Use after noraflow-verify passes with zero Critical findings, or after a PR is merged
  to archive and close out the change.
  Triggers: noraflow-ship, 提 PR, 交付归档, 合并收尾, archive 变更, 清理 worktree.
---

# noraflow-ship — Safe PR Delivery, OpenSpec Archive & Knowledge Loop

Deliver verified work cleanly through a protected-branch PR workflow, then close the knowledge loop after merge so both business specs (`openspec/specs/`) and architectural memory (`~/.invar/` / `AGENTS.md`) stay evergreen.

## Iron Rules

1. **NEVER Push Directly to `main` or `develop`.** Always push only the feature/fix/integration branch (`git push -u origin <branch>`). Even if asked to "push and merge to main", default to pushing the branch + preparing/creating a PR unless the user explicitly and literally commands bypassing PR protection.
2. **Show Before Pushing / Opening PR:** Before executing `git push` or `gh pr create`, confirm commit cleanliness (`git status`, `git log`) and present the exact branch name, target base, and PR Title & Evidence Pack.
3. **Never Archive Before Merge:** Do NOT run `openspec archive` while a PR is still unmerged and under review — archive only after the user confirms the PR is merged (or explicitly chooses a pre-merge archive commit on the same PR).
4. **Verify Before Archiving:** Confirm all tasks in `tasks.md` are `- [x]` and `openspec validate <change-id> --strict --no-interactive` passes before archiving.

---

## Phase A: Prepare & Deliver PR (Before Merge — Gate 3)

1. **Pre-Ship Sanity Check:**
   - Confirm current branch is NOT `main` or `develop` (`git branch --show-current`).
   - Confirm working tree is clean (`git status -sb`) and `noraflow-verify` passed with `0` 🔴 Critical findings.
   - If L2/L3, ensure `openspec/changes/<change-id>/meta.yaml` reflects `stage: pr_open`, current `branch`, and `evidence_digest` (if Invar enabled).
2. **Present Push & PR Plan:**
   - Show the exact `git push -u origin <branch>` command and the ready-to-paste **PR Title** + **PR Evidence Pack** (from `noraflow-verify`).
   - If `gh` CLI is installed and authenticated AND the user asks to open the PR, run `gh pr create --base <base> --title "..." --body "..."`; otherwise output the copy-ready PR Title & Description for manual creation.
   - **Feishu PRD Pool Sync (when `meta.yaml` `ticket.system == "feishu"`):** Follow **`noraflow-prd`** Mode 3 to update the Feishu Base record to `执行进度 = ["PR Review"]`, fill `PR / Issue 链接` + `OpenSpec Change ID`, and log brief evidence in `进度备注`.
3. **Hard Stop — Gate 3 (Human Merge Approval):**
   - Stop and let the human review, run any L3 manual walkthrough, and approve/merge the PR.
   - If the PR receives review comments, return to **`noraflow-verify`** (feedback flow) / **`noraflow-build`** to address them, then re-verify.

---

## Phase B: Post-Merge Archive, Cleanup & Knowledge Loop

Run this phase once the user confirms the PR has been merged into the base branch:

### 1. Update Metrics & Archive OpenSpec Change (L2 / L3)
1. Fill in final fields in `openspec/changes/<change-id>/meta.yaml`:
   - `stage: archived`, `merged_at`, `pr_url`
   - `metrics.cycle_time_hours`, `metrics.handoff_gates_hit`, `metrics.rework_rounds`, `metrics.rolled_back`
2. Run strict validation, then archive via OpenSpec CLI (syncs Delta specs into `openspec/specs/` and moves the change folder — including `meta.yaml` — into `openspec/changes/archive/YYYY-MM-DD-<change-id>/`):
   ```bash
   openspec validate <change-id> --strict --no-interactive
   openspec archive <change-id> --yes
   ```
   *(For pure tooling/infra/doc changes with no spec deltas, use `openspec archive <change-id> --yes --skip-specs`.)*
3. Verify archived health:
   ```bash
   openspec doctor
   openspec list --specs
   ```
4. Commit the archive update on a clean follow-up branch + PR (respecting protected branch rules — never push archive commits straight to `main`!).
   *(Solo-dev shortcut: if the user explicitly prefers a single PR, run `openspec archive <change-id> --yes` as the final commit on the already-verified feature PR right before merging so `main` receives the final `openspec/specs/` + `changes/archive/` cleanly in one merge.)*
5. **Feishu PRD Pool Closure (when `meta.yaml` `ticket.system == "feishu"`):** Follow **`noraflow-prd`** Mode 3 to update the Feishu Base record to `PRD 状态 = ["已定稿"]`, `执行进度 = ["Done"]`, and write the merge commit SHA + PR link into `进度备注`.

### 2. Clean Up Worktree & Local Branch
- If a Git Worktree was used:
  ```bash
  git worktree remove <worktree-path>
  git branch -d <branch>
  ```
- Never use `git branch -D` or delete unmerged work without explicit user confirmation.

### 3. Dual-Channel Knowledge Loop (Prevent Repeat Mistakes)
Ask a brief closing check (only suggest when genuine lessons emerged):
- **Business Rules:** Already synced into `openspec/specs/` + archived rationale in `openspec/changes/archive/`.
- **Cross-Project Architecture / Coding Patterns (when Invar is used):** If this task uncovered a reusable architectural pattern or recurring pitfall, suggest distilling it into personal global Invar memory (`invar convention init <topic> --global` under `~/.invar/`) instead of bloating per-repo `AGENTS.md`.
- **Repo-Specific Gotchas / Evals:** If a project-specific gotcha or tricky bug occurred, note the 1-line addition for `AGENTS.md` and consider tagging this archived change as a historical Agent Eval regression case.
- **V2 Hooks (Optional):** If production deployment or incident tracking is active for this repo, point to `templates/v2-hooks/release-record.md.tmpl` / `incident-record.md.tmpl`.

---

## Phase C: Abandoning / Canceling an Active Change (If Dropped Mid-Flight)

When the user decides NOT to ship an in-progress `openspec/changes/<change-id>/`:

1. **Pure Discard (no historical rationale worth keeping):**
   - Delete `openspec/changes/<change-id>/` and remove the unmerged feature branch / worktree (`main` and `openspec/specs/` remain completely untouched).
2. **Preserve Negative Lessons (invalidated or rejected after investigation):**
   - Add `> Status: Abandoned — <reason>` at the top of `proposal.md` and set `stage: abandoned` in `meta.yaml`.
   - Archive **without modifying `openspec/specs/`**:
     ```bash
     openspec archive <change-id> --yes --skip-specs --no-validate
     ```
   - This keeps the decision lesson inside `openspec/changes/archive/` while leaving main specs untouched.
   - **Feishu PRD Pool Release (when `meta.yaml` `ticket.system == "feishu"`):** Update the Feishu Base record to `PRD 状态 = ["已废弃"]`, `执行进度 = ["Todo"]`, `负责人 = null`, and record the reason in `决策变更 / 放弃原因`.
3. **Removing an Already-Shipped Capability:**
   - Do NOT manually delete files in `openspec/specs/` without trace — open a small normal change with `## REMOVED Requirements` in Delta `specs/` and document why in `proposal.md`.
