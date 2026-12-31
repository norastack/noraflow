---
name: noraflow-ship
description: >-
  Stage 5 of noraflow: protected-branch-safe delivery, PR preparation with evidence pack,
  post-merge OpenSpec archive & spec sync, Worktree cleanup, and dual-channel knowledge
  capture (OpenSpec specs + ~/.invar/ cross-project conventions / regression tests).
  Use after noraflow-verify clears all blocking findings, or after a PR is merged
  to archive and close out the change.
  Triggers: noraflow-ship, 提 PR, 交付归档, 合并收尾, archive 变更, 清理 worktree.
---

# noraflow-ship — Safe PR Delivery, OpenSpec Archive & Knowledge Loop

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。逐项核实交付动作，归档、清理和外部同步各自需要授权。

## Iron Rules

1. **Protected branches:** Push only the authorized feature/fix/integration branch. Never bypass protection on `main` or `develop`.
2. **Show Before Pushing / Opening PR:** Require authorization for each external action. Before executing `git push` or `gh pr create`, confirm commit cleanliness (`git status`, `git log`) and present the exact branch name, target base, and PR Title & Evidence Pack.
3. **Archive only after human PR approval.** Require completed tasks and strict validation. Use Phase B before merge for a single PR, or after merge for a separate archive PR. Archive changes invalidate prior evidence.

## Phase A: Prepare & Deliver PR (Before Merge — Gate 3)

1. **Pre-Ship Sanity Check:**
   - For enrolled repositories validate the exact candidate with the trusted NoraFlow `scripts/verify-delivery.py --project <repository-name> --base <base-sha>` (add `--go-map` for Go). Record the same change ID, version, PRD, acceptance criteria, research and approval basis in the OpenSpec record and .noraflow/delivery.json. If blocked, return the gap to Verify. This evidence never substitutes for a human PR decision.
   - For projects with a [versioned Code Map](../noraflow/references/code-map.md), run `invar codemap check` and confirm the generated JSON, HTML and relevant business notes are tracked in the same candidate as the code. Return drift to Verify. Never regenerate in Ship or CI. Confirm snapshot scope and review relationship changes against the approved revision. Require invar codemap semantics check and include the generated semantics.json. Never generate semantic results in CI.
   - For [Go changes](../noraflow/references/go-development.md), reconcile the verified revision with consumer compatibility, migration notes, observed failure signals and the last known working combination. If a required check is missing or stale, return to verification. Keep release and rollback actions subject to their own authorization.
   - Confirm current branch is NOT `main` or `develop` (`git branch --show-current`).
   - Confirm working tree is clean (`git status -sb`) and `noraflow-verify` cleared all blocking findings.
   - For cross-repository changes, recheck the [evidence index](../../docs/CROSS_REPO_REVIEW.md) against the proposed revisions. Return stale or missing required evidence to `noraflow-verify`. Keep local trials separate from merge and release approvals. For any local rehearsal, stop at a draft without changing external systems, archiving or setting `pr_open`.
   - If L2/L3, check `openspec/changes/<change-id>/meta.yaml` for the current `branch`, verification stage and `evidence_digest` (if Invar enabled). Set `stage: pr_open` only once a PR exists.
   - For linked work, preserve the exact `Feishu-PRD: <project>:<table_id>:<record_id>` trailer in the PR evidence pack.
2. **Present Push & PR Plan:**
   - Show the exact `git push -u origin <branch>` command and the ready-to-paste **PR Title** + **PR Evidence Pack** (from `noraflow-verify`).
   - If `gh` CLI is installed and authenticated AND the user asks to open the PR, run `gh pr create --base <base> --title "..." --body "..."`; otherwise output the copy-ready PR Title & Description for manual creation.
   - Only after opening a PR, use [Feishu Mode 3](../noraflow-prd/references/feishu.md) for an authorized update with verified ownership.
3. **Hard Stop — Gate 3 (Human Approval):**
   - Stop and let the human review, run any L3 manual walkthrough, and approve the PR.
   - If the PR receives review comments, return to **`noraflow-verify`** (feedback flow) / **`noraflow-build`** to address them, then re-verify.

---

## Phase B: Archive, Post-Merge Cleanup & Knowledge Loop

Run this phase once the PR passes Gate 3 approval (Single-PR default) or has been merged into the base branch (Two-PR mode). Treat archived and abandoned records as read-only history. Verify delivery, cleanup and external sync authority separately for the current request. Never resume work or a demo from a terminal record.

### 1. Update Metrics & Archive OpenSpec Change (L2 / L3)
1. Fill in final fields in `openspec/changes/<change-id>/meta.yaml`:
   - `merged_at` (actual merge timestamp only, leave empty before merge), `pr_url`
   - Confirm actual merge and any observed rollback in the final workflow input (merged, rolled_back). Do not infer them from a successful push or template defaults.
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

### 2. Feishu PRD Pool Closure

After confirmed merge into main, follow [Mode 3](../noraflow-prd/references/feishu.md) only with sync authority and verified ownership.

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
3. **Feishu PRD Pool Release:** Verify current ownership and release permission before using the Abandoned row in [Mode 3](../noraflow-prd/references/feishu.md).
4. **Removing an Already-Shipped Capability:**
   - Do NOT manually delete files in `openspec/specs/` without trace — open a small normal change with `## REMOVED Requirements` in Delta `specs/` and document why in `proposal.md`.
