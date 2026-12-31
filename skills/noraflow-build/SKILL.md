---
name: noraflow-build
description: >-
  Stage 3 of noraflow: isolated branch/Worktree setup, baseline verification,
  policy-controlled execution of tasks.md, pragmatic tiered TDD, and Invar T1/T2 governance
  (PatternPack scaffolding, pre-write guard, edit-time check). Use after pre-coding approval
  in noraflow-spec, or directly for L1 Fast low-risk changes.
  Triggers: noraflow-build, 开始开发, 执行任务, 按计划实现, worktree 开发, TDD 实现.
---

# noraflow-build — Isolated Execution, Tiered TDD & Invar T1/T2

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。按获准的任务清单或 L1 范围，在隔离分支或工作树中实施。

For Go projects with Invar, follow the [worktree Code Map](../noraflow/references/code-map.md). Read the saved snapshot in the selected worktree and inspect the current diff. Never regenerate during edits. Check incoming references and outgoing calls before adding a helper. Record the reuse decision. Check existing symbols and incoming flow before adding any new reusable API. When onboarding, complete the active-session semantic handoff automatically. Leave later edits read-only.

## Iron Rules

1. **Before editing:** Only build or eligible L1 mechanical permits implementation. For L2/L3 verify tasks and the current human decision or L2 delegation with workflow.py --repo. Revalidate design edits before continuing.
2. **Never Edit Directly on `main` / `develop`:** Always create a feature/fix branch or isolated Git Worktree first.
3. **Execution:** Use the shared execution policy. In hybrid mode the parent owns every edit. One owner per mutable target. Preserve Go resource controls.
4. **Zero Scope Creep & Auto-Escalation:** Implement only what is in `tasks.md` (or the agreed L1 scope). If an L1 change expands to 3+ modules, touches DB/auth/public contracts, requires `.invar/` contract edits or new dependencies, or fails twice to fix cleanly — **STOP and recommend upgrading to L2/L3**.
5. **No Escape Hatches:** When `.invar/` exists, NEVER add inline `//nolint`, `@ts-ignore`, `# type: ignore`, or unapproved waivers to silence checks.
6. **Fresh Failure → Switch to `noraflow-debug`:** If a test or build fails unexpectedly and the cause is not immediately obvious, switch to **`noraflow-debug`** instead of guessing edits.

---

## Step 1: Prepare Isolation & Verify Baseline

Consult [tdd-worktree-and-invar.md](./references/tdd-worktree-and-invar.md) for exact commands.

1. **Branch / Worktree Selection (Reuse if Already Created in `noraflow-start`):**
   - **L1 Fast:** Create a normal feature/fix branch (`fix/<slug>` or `feat/<slug>`).
   - **L2 Standard:** **Recommend** an isolated Git Worktree (`git worktree add ../<repo>-<slug> -b feat/<slug> origin/main`) if the main working tree has other work or the change is multi-file; otherwise a clean feature branch. (Prefer creating the branch/Worktree BEFORE authoring `openspec/` artifacts; if already created in `noraflow-start`, work directly inside it.)
   - **L3 High-Risk:** **Mandatory** isolated Git Worktree from the latest base branch.
2. **Recover drafts safely.** Copy only the approved change if necessary. Compare the copy and check OpenSpec in the target worktree. Never remove existing drafts or other work from the original checkout.
3. **Record State & Feishu PRD Intermediate Sync:**
   - **L2/L3 `meta.yaml`:** Set `stage: implementing`, `branch`, and `worktree_path`.
   - **L1 Fast Feishu Linkage:** Because L1 skips OpenSpec (no `meta.yaml`), if the task was claimed via `noraflow-prd`, carry forward the canonical linkage line `Feishu-PRD: <project>:<table_id>:<record_id>` (optionally append it as a commit message trailer and MUST pass it into the PR Description / Evidence Pack for `noraflow-ship`).
   - After branch creation, use [Feishu Mode 3](../noraflow-prd/references/feishu.md) only for a linked record with verified ownership and sync authority.
4. **Baseline Check:** Run the repository's existing relevant test suite (and `openspec status --change <change-id>` inside the active branch/Worktree on L2/L3) so you know the starting baseline is clean. If baseline tests already fail, report them explicitly before making changes. For Go repos, invoke `go-test-guarded` (or `~/.local/bin/go-test-guarded`) / `make test` and keep baseline checks scoped to affected packages without `-race` unless verifying a race bug.

---

## Step 2: Execute tasks in dependency order

Default to one task at a time. Only an authorized C dispatch may split disjoint work. Integrate and verify each result before its dependants start.

### A. Invar T1 — Deterministic Scaffolding & Pre-Write Guard (when `.invar/` exists)
- Whenever a task calls for creating a component, adapter, service resource, worker, CLI command, CRD, or controller covered by a `PatternPack`, **generate it via MCP `invar_new(workdir="<target-repo-or-worktree-abs-path>", ...)` / `invar_blueprint_apply(workdir="<target-repo-or-worktree-abs-path>", ...)`** (fallback CLI: `invar -C <path> new ...` / `invar -C <path> blueprint apply`) instead of hand-coding boilerplate.
  - Edit ONLY `fillSlots`; keep `protectedPlumbing` untouched.
- Before creating any new package or cross-layer file under governed directories (`cmd/`, `internal/`, `pkg/`, etc.), run:
  ```bash
  invar -C "<target-repo-or-worktree-abs-path>" guard --pre-write <relative-file-path>
  ```
  Resolve any boundary violation before writing the file.

### B. Pragmatic Tiered TDD Discipline
- For [Go changes](../noraflow/references/go-development.md), follow the approved caller path. Where relevant, exercise error mapping, cancellation and cleanup, regenerate from inputs, and run the changed usage example. Hand off commands, revision and gaps by acceptance ID. Keep L1 records lightweight.
- **`[TDD]` tasks (mandatory for core business logic, algorithms, parsers, permissions, and ALL bug fixes):**
  1. **RED:** Write the minimal failing test first; run it and **observe it fail for the expected reason**.
  2. **GREEN:** Write the minimal production code to make the test pass; re-run and observe it pass.
  3. **REFACTOR:** Clean up duplication/clarity while keeping tests green.
- **Go Test Resource Discipline (Multi-Session Protection):**
  - During `noraflow-build` TDD loops, **omit `-race` by default** and target only the affected package(s) or `-run <TestName>` via `go-test-guarded` (fallback `~/.local/bin/go-test-guarded`), e.g. `go-test-guarded ./internal/foo/... -run TestBar`.
  - Defer repo-wide race and full suites to main unless separately required locally (or concurrency-specific tests via `go-test-guarded -race ...`). Never launch raw `go test -race ./...` in parallel across sessions; if `[go-test-guard] waiting ...` appears, wait for the host slot instead of aborting and retrying.
- **`[Evidence]` tasks (UI layout, copy, styling, wiring, config tweaks):**
  - Implement cleanly and run a concrete build/typecheck/render/runtime verification step, capturing the output or screenshot for the PR evidence pack.

### C. Invar T2 — Fast Edit-Time Check (when `.invar/` exists)
- After each meaningful code edit (especially cross-package or domain edits), run MCP `invar_check(workdir="<target-repo-or-worktree-abs-path>", profile="edit", file="<path>")` (fallback CLI: `invar -C <path> check --profile edit --file <path>`).
- Fix hexagonal ring, core purity, error wrapping, `no-panic`, or semantic diagnostics immediately — never defer them or add `//nolint`.

### D. Progress Sync & Mid-Flight Decision Changes
- Keep `openspec/changes/<change-id>/` tracked in Git on the feature branch alongside code (never `.gitignore` it).
- After verifying a task's command passes, mark `- [x]` in `openspec/changes/<change-id>/tasks.md`.
- **When decisions change mid-implementation (L2/L3):**
  - **Tactical adjustments** (implementation details with unchanged behavior, acceptance and permissions): record non-obvious trade-offs in `design.md` and adjust `tasks.md` on the feature branch. Keep behavior specs stable. Re-enter Spec and revalidate a changed delegated design before more implementation. Do not edit `openspec/specs/` directly before archive.
  - **Changed commitments** (including permissions, compatibility, thresholds or behavior): pause affected coding and return to **`noraflow-start`** for a new acceptance revision, matching PRD and rechecked research, then **`noraflow-spec`** to re-align `proposal.md` + Delta `specs/` + `tasks.md` for user approval before continuing.
- Reassess risk and technical approval for an architecture change even if user-facing commitments remain unchanged.
- Every 4–5 steps (or upon hitting any blocker/direction change), send a brief 1–2 sentence progress update to the user.

---

## Step 3: Hand Off to Verification

When all tasks in `tasks.md` are checked off (or L1 implementation + local test pass):
1. Run `git status -sb` and (for L2/L3) `openspec status --change <change-id>` to confirm nothing was left half-done.
2. Do NOT claim the change is ready to ship yet — hand off immediately to **`noraflow-verify`** to run full verification, three-stage review, and PR evidence pack generation.
