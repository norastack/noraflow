---
name: noraflow-verify
description: >-
  Stage 4 of noraflow: verification-before-completion, three lines of defense,
  Invar T3 verification (evidenceDigest + invar_arch_diff), three-stage code review
  (OpenSpec conformance → Invar hard gate → code quality with Critical/Major/Minor),
  PR evidence pack generation, and handling incoming review feedback. Use after noraflow-build
  or noraflow-debug, or independently to audit any branch/PR.
  Triggers: noraflow-verify, 验收, 代码审查, code review, PR 证据包, 核对规格, 处理评审意见.
---

# noraflow-verify — Evidence-First Verification, Three-Stage Review & PR Evidence Pack

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。只审查时报告后停止。获准验收时核实实际候选并生成证据包。

For Go projects with Invar, follow the [worktree Code Map](../noraflow/references/code-map.md). After all required tests pass, the authorized completion step runs `invar codemap update` once per final candidate and maintains affected business notes. Then run `invar codemap check` and bind fresh evidence to the resulting revision. Read-only review and CI only check. Never regenerate on failure. Validate graph export, the intended entry and the failure path before handoff. Resolve every pending invar_code_semantics item in this session after successful tests. The Code Map handoff may return 3. Resume after applying evidence.

For enrolled repositories use the [delivery receipt](../../docs/DELIVERY.md). Verify the candidate Git index digest, bind every acceptance ID to actual evidence, and rerun the gate after any source, policy or approval change. Never manufacture a missing approval or infer it from passing CI.

## Iron Rules

1. **Verification Before Completion:** NEVER claim tests pass, builds succeed, or specs are satisfied without executing the command **in this turn after the final edit** and observing its real exit code and output.
2. **Invar T3 Hard Gate (when `.invar/` exists):** `invar_verify` MUST return `PASS` (`errors=0`). Any Invar failure is automatically a **🔴 Critical** blocker.
3. **Severity Blocking Contract:**
   - **🔴 Critical** (spec mismatch, failing test, Invar failure, security/data-loss risk, missing wiring): **BLOCKS** `noraflow-ship` until fixed and reverified.
   - **🟡 Major:** Resolve or explicitly escalate before delivery. See Handling Findings.
   - **🟢 Minor** (naming polish, small doc/style note): **LOG** as optional suggestion; does not block.
4. **Review:** Under B, independently re-read requirements and diff in this session. Under C follow the shared execution policy. In [hybrid mode](../noraflow/strategies/hybrid.md) obtain one independent read-only report on this revision and recheck each finding. Check the evidence yourself.

---

## Step 1: Run Three Lines of Defense (Fresh Evidence)

For read-only reviews inspect existing output, report findings and unrun checks without editing metadata or repairing. For authorized verification, inspect the base diff (`git diff --stat <base>...HEAD`), index, unstaged changes and untracked files (`git status -sb`). Bind results to the actual candidate.

For cross-repository changes, use the [review guide](../../docs/CROSS_REPO_REVIEW.md) to match each required scenario to the **actual consumer build** and original report. Attribute upstream results to their owners. Never count a simulation, a preview or an earlier revision as a run on the candidate. Return missing or mismatched evidence to the owner before Step 4. Keep independent results and recheck affected rows after a revision.

1. **Defense 1 — Local Automated Verification & Live E2E Acceptance:**
   - Run the applicable development build, lint, and test commands from `AGENTS.md` (and every command listed in `tasks.md` for L2/L3).
   - **Go Test Resource Gate:** Run Go test suites (especially `-race` or `./...`) via `go-test-guarded` (fallback `~/.local/bin/go-test-guarded`), `make test`, or `invar verify` — never raw `go test -race ./...` — so concurrent sessions coordinate on the shared host lock and resource headroom check. If `[go-test-guard] waiting ...` or `host busy, deferring go test ...` is printed, wait patiently for the slot rather than aborting or spawning duplicate runs.
   - **Repo-Declared Live / Full-Stack E2E Runbook:** Check `AGENTS.md` for any repository-specific E2E / live acceptance runbook (e.g., `docs/e2e-runtime.md`, `docs/e2e-fullstack-acceptance.md`). For **L3 High-Risk** or cross-service / runtime **L2** changes, you MUST follow that runbook (respecting port/cluster isolation and lossless cleanup rules) and record concrete runtime proof (e.g., session/message IDs, real API/CLI outputs, cleanup status) in the PR evidence pack — never silently substitute unit tests for required live E2E.
   - For UI/web changes, verify rendered output or capture fresh screenshots/runtime logs.
   - For L2/L3 changes, run:
     ```bash
     openspec status --change <change-id>
     openspec validate <change-id> --strict --no-interactive
     ```
2. **Defense 2 — Invar T3 & CI Parity (when `.invar/` exists):**
   - Only a repository without a contract gets `N/A (not enabled)`. If enabled but neither MCP nor CLI can run, keep `invar_enabled: true`, record `NOT RUN`, reason, owner, working directory and retry command. A completed non-PASS check is `FAIL` with its original diagnostics. Both block verification and shipping. Never invent a digest.
   - Run MCP `invar_verify(workdir="<target-repo-or-worktree-abs-path>", profile="task", baseRef="<base>")` (fallback CLI: `invar -C <path> verify --profile task --base <base>`). Capture `status` and cryptographic `evidenceDigest`.
   - If any file under `.invar/` changed (or on L3 architecture changes), also run MCP `invar_arch_diff(workdir="<target-repo-or-worktree-abs-path>", baseRef="<base>")` (fallback CLI: `invar -C <path> arch diff <base>`) to generate the contract diff summary for human approval.
   - Keep explicit local L3 requirements, rollback review and manual walkthrough. Deduplicate commands already run for this snapshot. PR uses trusted impact selection within 300 seconds. Full CI belongs to each main SHA.
3. **Defense 3 — Manual Walkthrough Checklist (Required on L3, Recommended on L2 UI/Flows):**
   - Generate a concrete 3–6 bullet step-by-step walkthrough checklist tied directly to the Given/When/Then scenarios in Delta `specs/` so the human can click/verify without guessing.

---

## Step 2: Execute Three-Stage Review

Follow the detailed rubric in [review-and-evidence-pack.md](./references/review-and-evidence-pack.md):

1. **Stage 1 — OpenSpec Conformance (What):**
   - Check every `ADDED`/`MODIFIED`/`REMOVED` requirement and every `#### Scenario:` in `openspec/changes/<change-id>/specs/` against the real diff.
   - Flag both **missing requirements** and **unrequested scope creep** (out-of-spec edits).
2. **Stage 2 — Invar Architectural Invariants (when `.invar/` exists):**
   - Confirm `invar_verify` passed with `errors=0`, no orphan packages (`INV-ARCH-ORPHAN`), no unclaimed packages, no `//nolint` escape hatches, and `protectedPlumbing` intact.
3. **Stage 3 — Code Quality, Safety & Maintainability (How):**
   - For [Go changes](../noraflow/references/go-development.md), trace a consumer through the changed path. Check the selected failure and recovery evidence and reproduce relevant usage examples. Record findings, owners and retests in the PR pack. Distinguish simulated dependency failures from live recovery.
   - Check error handling, nil/boundary safety, concurrency/resource cleanup, security hygiene (no leaked secrets, safe defaults), test meaningfulness (no tautological mocks), and rollback readiness (L3).
   - Classify every finding into **🔴 Critical / 🟡 Major / 🟢 Minor** with exact `file:line` references.

### Handling Findings

Re-enter the main playbook on actual review feedback with the same change and version. Convey repair_needed and repair_in_scope only from verified findings and authority. Preserve the failed attempt before retrying. Never count a missing environment as a product failure.

Bind review.findings and the independent review.checks to this revision. Include an empty list for a completed clean review. Retain unverified risks and explain exclusions. Interrogate reports are candidates until independently checked. Collect fresh review and regression/benchmark signals on any revised artifact.
- If any **🔴 Critical** exists → **STOP**, list them clearly, recheck repair scope and authority, return to `noraflow-build` / `noraflow-debug` for authorized fixes, and re-run Step 1 + Step 2 from scratch after fixing.
- **🟡 Major:** In read-only reviews report and stop. For authorized work, repair in-scope defects and reverify. Escalate scope or risk changes and document unresolved decisions.

---

## Step 3: Handling Incoming External PR Review Feedback (PR maintenance)

When the user brings external PR comments to address:
1. Verify each comment technically against the codebase and `openspec/specs/` before agreeing blindly.
2. Group feedback into: **Valid Fix**, **Spec Conflict / Needs Clarification** (escalate to user before altering spec), or **Invalid / Out-of-Scope** (prepare concise factual pushback with code/spec citations).
3. Return to the entry gate for each change of scope or new fix. Apply authorized fixes via TDD/verified edits, then re-run Step 1 (fresh evidence!) before replying or pushing.

---

## Step 4: Assemble PR Evidence Pack & Hand Off

When 0 🔴 Critical findings remain (and any 🟡 Major items are resolved):
1. Assemble the structured **PR Evidence Pack** using [review-and-evidence-pack.md](./references/review-and-evidence-pack.md) (Summary, `Feishu-PRD: <project>:<table_id>:<record_id>` line if claimed via `noraflow-prd`, Spec Acceptance Checklist, Command Outputs, Invar `evidenceDigest` + `arch_diff` if applicable, Screenshots/Walkthrough, Rollback Plan for L3).
2. On L2/L3, update `openspec/changes/<change-id>/meta.yaml`: set `stage: verified`, record `evidence_digest` (if Invar enabled), and increment `rework_rounds` if fixes were needed during review.
3. Revisit each [research finding](../noraflow/references/routing.md) using [candidate review](../noraflow/references/evidence.md). Link the original list, current evidence and intended owners. Separate user-selected parameters from general mechanisms. Hand off to **`noraflow-ship`** only within delivery authority. Local verification can end with the evidence pack.
