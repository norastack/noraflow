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

**Entry gate, including direct calls and resume.** Read [acceptance.md](../noraflow/references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Recheck before writing, on scope change and before turning review into repair. Stop at read-only advice, an authorized isolated demo, PRD-only or plan-only as requested. For non-mechanical work, confirm acceptance → save or cite the matching PRD → T0.5 → design. Check implementation and external permissions separately.

Deliver verified work cleanly through a protected-branch PR workflow, then close the knowledge loop after merge so both business specs (`openspec/specs/`) and architectural memory (`~/.invar/` / `AGENTS.md`) stay evergreen.

## Mandatory evidence and recurrence checks

Follow [EV and EP](../noraflow/references/evidence.md). Define evidence by accepted ID before tests. Record independent incidents immediately and run `gate.py incidents` for each root cause. Verify and ship must review original outputs and run `gate.py proof` for this snapshot. Never close an unresolved prevention item or deliver an unresolved severe incident.

## Iron Rules

1. **NEVER Push Directly to `main` or `develop`.** Always push only the feature/fix/integration branch (`git push -u origin <branch>`). Even if asked to "push and merge to main", default to pushing the branch + preparing/creating a PR unless the user explicitly and literally commands bypassing PR protection.
2. **Show Before Pushing / Opening PR:** Require authorization for each external action. Before executing `git push` or `gh pr create`, confirm commit cleanliness (`git status`, `git log`) and present the exact branch name, target base, and PR Title & Evidence Pack.
3. **Never Archive While PR Review Is Still Unapproved:** Do NOT run `openspec archive` while a PR is still unapproved or under review. Archive ONLY after Gate 3 human approval, choosing one of two clean strategies:
   - **Solo / Fast-Track Default (Single PR):** Once review passes and the human approves the PR (Gate 3), run `openspec archive <change-id> --yes` as the final commit on the verified feature PR right before merging so `main` gets code + synced `openspec/specs/` + `openspec/changes/archive/` in one clean merge, then run authorized cleanup and Feishu sync.
   - **Multi-Reviewer / Strict-Diff Mode (Two PRs):** Merge the feature PR first, then open a tiny follow-up archive PR (`chore/archive-<change-id>`) — never push archive commits directly to `main`.
4. **Verify Before Archiving:** Confirm all tasks in `tasks.md` are `- [x]` and `openspec validate <change-id> --strict --no-interactive` passes before archiving.

---

## Phase A: Prepare & Deliver PR (Before Merge — Gate 3)

1. **Pre-Ship Sanity Check:**
   - Confirm current branch is NOT `main` or `develop` (`git branch --show-current`).
   - Confirm working tree is clean (`git status -sb`) and `noraflow-verify` passed with `0` 🔴 Critical findings.
   - For cross-repository changes, recheck the [evidence index](../../docs/CROSS_REPO_REVIEW.md) against the proposed revisions. Return stale or missing required evidence to `noraflow-verify`. Keep local trials separate from merge and release approvals. For any local rehearsal, stop at a draft without changing external systems, archiving or setting `pr_open`.
   - If L2/L3, check `openspec/changes/<change-id>/meta.yaml` for the current `branch`, verification stage and `evidence_digest` (if Invar enabled). Set `stage: pr_open` only once a PR exists.
   - **Check Feishu PRD Linkage (Both L1 and L2/L3):** Check BOTH `openspec/changes/<change-id>/meta.yaml` (`ticket.system == "feishu"`) AND the branch commit trailers / PR Description for `Feishu-PRD: <project>:<table_id>:<record_id>`. If linked via `noraflow-prd`, ensure the PR Description includes the verbatim `Feishu-PRD: <project>:<table_id>:<record_id>` line.
2. **Present Push & PR Plan:**
   - Show the exact `git push -u origin <branch>` command and the ready-to-paste **PR Title** + **PR Evidence Pack** (from `noraflow-verify`).
   - If `gh` CLI is installed and authenticated AND the user asks to open the PR, run `gh pr create --base <base> --title "..." --body "..."`; otherwise output the copy-ready PR Title & Description for manual creation.
   - **Feishu PRD Pool Sync:** Only after opening the PR, with sync authority and verified ownership, if linked to Feishu via EITHER `meta.yaml` (`ticket.system == "feishu"`) OR PR body / commit trailer `Feishu-PRD: <project>:<table_id>:<record_id>`, follow **`noraflow-prd`** Mode 3 to update the Feishu Base record to `执行进度 = ["PR Review"]`, fill `PR / Issue 链接` (+ `OpenSpec Change ID` on L2/L3), and log brief evidence in `进度备注`.
3. **Hard Stop — Gate 3 (Human Approval):**
   - Stop and let the human review, run any L3 manual walkthrough, and approve the PR.
   - If the PR receives review comments, return to **`noraflow-verify`** (feedback flow) / **`noraflow-build`** to address them, then re-verify.

---

## Phase B: Archive, Post-Merge Cleanup & Knowledge Loop

Run this phase once the PR passes Gate 3 approval (Single-PR default) or has been merged into the base branch (Two-PR mode). Treat archived and abandoned records as read-only history. Verify delivery, cleanup and external sync authority separately for the current request. Never resume work or a demo from a terminal record.

### 1. Update Metrics & Archive OpenSpec Change (L2 / L3)
1. Fill in final fields in `openspec/changes/<change-id>/meta.yaml`:
   - `merged_at` (actual merge timestamp only, leave empty before merge), `pr_url`
   - `metrics.cycle_time_hours`, `metrics.handoff_gates_hit`, `metrics.rework_rounds`, `metrics.rolled_back`
2. Run strict validation, then archive via OpenSpec CLI (syncs Delta specs into `openspec/specs/` and moves the change folder — including `meta.yaml` — into `openspec/changes/archive/YYYY-MM-DD-<change-id>/`):
   ```bash
   openspec validate <change-id> --strict --no-interactive
   openspec archive <change-id> --yes
   ```
   *(For pure tooling/infra/doc changes with no spec deltas, use `openspec archive <change-id> --yes --skip-specs`.)*
3. After successful archiving, record `stage: archived` in the moved `meta.yaml`. Verify archived health:
   ```bash
   openspec doctor
   openspec list --specs
   ```
4. **Land the Archive Commit (Protected-Branch-Safe):**
   - **Solo / Fast-Track Default (Single PR):** Commit and push the archive update as the final commit on the Gate-3-approved feature PR right before merging, so `main` receives code + synced `openspec/specs/` + `openspec/changes/archive/` in one clean merge.
   - **Multi-Reviewer / Strict-Diff Mode (Two PRs):** After the feature PR is merged into `main`, create a tiny follow-up branch `chore/archive-<change-id>` from latest `origin/main`, commit the archive update, and open/merge a minimal archive PR (never push archive commits directly to `main`).

### 2. Feishu PRD Pool Closure (All Tiers: L1 / L2 / L3)
- Check BOTH `openspec/changes/<change-id>/meta.yaml` (or archived `meta.yaml`, `ticket.system == "feishu"`) AND the PR body / commit trailer `Feishu-PRD: <project>:<table_id>:<record_id>`.
- Once the PR is merged into `main`, with sync authority and verified ownership, follow **`noraflow-prd`** Mode 3 to update the Feishu Base record to `PRD 状态 = ["已定稿"]`, `执行进度 = ["Done"]`, and write the merge commit SHA + PR link into `进度备注` (ensuring L1 Fast PRDs without `meta.yaml` always close cleanly to `Done`).

### 3. Clean Up Worktree & Local Branch
- After merge, if a Git Worktree was used:
  ```bash
  git worktree remove <worktree-path>
  git branch -d <branch>
  ```
- Never use `git branch -D` or delete unmerged work without explicit user confirmation.

### 4. Evidence, recovery and recurrence

Recheck the accepted revision, EV rows and open EP events before delivery and after merge. Archive commits invalidate earlier PR evidence. Require the current PR result and merge authorization against the current main state. Only approved Fix or Revert with a linked failed run can enter recovery. Wait for the resulting main SHA to pass full validation. Check exact artifact eligibility separately. Never infer release permission from a PR or install global rules. Revisit [practice candidates](../noraflow/references/evidence.md) with actual results. Leave unapproved knowledge writes as proposals.

---

## Phase C: Abandoning / Canceling an Active Change (If Dropped Mid-Flight)

When the user decides NOT to ship an in-progress change (L1 branch or L2/L3 `openspec/changes/<change-id>/`):

1. **Pure Discard (no historical rationale worth keeping):**
   - Preserve the branch, worktree and drafts by default. Discard only specifically identified material when the user explicitly authorizes deletion and no unrelated work is present.
2. **Preserve Negative Lessons (L2/L3 invalidated or rejected after investigation):**
   - Stop implementation and add `> Status: Abandoned — <reason>` at the top of `proposal.md` within the authorized cancellation scope.
   - Archive **without modifying `openspec/specs/`**:
     ```bash
     openspec archive <change-id> --yes --skip-specs --no-validate
     ```
   - On success set `stage: abandoned` in the archived `meta.yaml`. On failure record cancellation in the original change and report the incomplete archive. Never resume implementation from an abandoned decision.
3. **Feishu PRD Pool Release (All Tiers: L1 / L2 / L3):**
   - Check BOTH `meta.yaml` (`ticket.system == "feishu"`) AND the PR body / commit trailer `Feishu-PRD: <project>:<table_id>:<record_id>`.
   - After verifying current ownership and authorization, release the claim via **`noraflow-prd`** Mode 3 (`PRD 状态 = ["已废弃"]`, `执行进度 = ["Todo"]`, `负责人 = null`, and record the reason in `决策变更 / 放弃原因`) so neither L1 nor L2/L3 leaves a stale `Doing` deadlock.
4. **Removing an Already-Shipped Capability:**
   - Do NOT manually delete files in `openspec/specs/` without trace — open a small normal change with `## REMOVED Requirements` in Delta `specs/` and document why in `proposal.md`.
