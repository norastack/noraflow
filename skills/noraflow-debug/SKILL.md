---
name: noraflow-debug
description: >-
  Mode B entry & systematic root-cause debugging skill for noraflow. Enforces evidence-first
  investigation (reproduce -> falsifiable hypothesis -> failing regression test -> minimal fix),
  integrates invar_rules_explain for architecture/rule violations, and enforces a 3-strike circuit
  breaker. Use independently whenever investigating a bug, crash, failing test, or unexpected error.
  Triggers: noraflow-debug, 查 bug, 排查报错, 定位根因, 测试失败, 系统化调试, debug.
---

# noraflow-debug — Systematic Root-Cause Debugging

**Entry gate, including direct calls and resume.** Read [acceptance.md](../noraflow/references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Recheck before writing, on scope change and before turning review into repair. Stop at read-only advice, an authorized isolated demo, PRD-only or plan-only as requested. For non-mechanical work, confirm acceptance → save or cite the matching PRD → T0.5 → design. Check implementation and external permissions separately.

Find the verified root cause before touching production code, lock it down with a failing regression test, and prevent blind trial-and-error edits.

## Mandatory evidence and recurrence checks

Follow [EV and EP](../noraflow/references/evidence.md). Define evidence by accepted ID before tests. Record independent incidents immediately and run `gate.py incidents` for each root cause. Verify and ship must review original outputs and run `gate.py proof` for this snapshot. Never close an unresolved prevention item or deliver an unresolved severe incident.

## Iron Rules

1. **NO CODE EDITS BEFORE ROOT CAUSE.** Do not patch symptoms or "try something to see if it works" until you can state *why* the failure happens with observed evidence.
2. **Always Write a Failing Regression Test First.** Once the root cause is proven and the shared gate returns `build`, capture it in an automated failing test before applying the fix.
3. **3-Strike Circuit Breaker:** If **3** hypotheses/fix attempts fail, **STOP editing immediately**. Present what was tested, why each hypothesis failed, and question whether the underlying assumption or architecture is wrong before continuing.
4. **Spec Escalation Check:** If the bug stems from an ambiguous/broken specification, a cross-module contract change, or an `.invar/` architecture boundary issue, escalate to **`noraflow-start`** (L2/L3) instead of sneaking in a local hack.

---

## Step 1: Observe & Reproduce (No Guessing)

1. Capture the **exact** error message, full stack trace, failing test output, or reproduction command — read the raw output, never summarize from memory.
2. Check recent context (`git status -sb`, `git log -n 5 --oneline`) to see if a recent change introduced the regression.
3. **Invar Rule Failure Check (when `.invar/` exists):**
   - If the failure is an Invar diagnostic ID (e.g., `INV-ARCH-ORPHAN`, `INV-ARCH-PURE`, `INV-ARCH-HEX`, `GO-ERR-001`), immediately call MCP `invar_rules_explain(workdir="<target-repo-or-worktree-abs-path>", ruleId="<ID>")` (fallback CLI: `invar -C <path> rules explain <ID>`, or run inside the target directory) to read the authoritative rationale and compliant fix pattern. Always pass `workdir="<target-repo-or-worktree-abs-path>"` on global `invar_*` MCP calls in multi-workspace or Worktree sessions. Never bypass with `//nolint`.
4. Only after approval for reproduction within the agreed environment and data limits, build the smallest reliable local reproduction command and run it to confirm the failure is reproducible. For Go tests, use `go-test-guarded` (fallback `~/.local/bin/go-test-guarded`) targeted at the failing package/test without `-race` unless reproducing a data race (in which case still use `go-test-guarded -race ...`, never raw `go test -race ./...`).

---

## Step 2: Form a Falsifiable Hypothesis & Verify

1. Trace data flow backward from the failure site to its origin (inspect exact files and line numbers).
2. State **one** concrete, falsifiable root-cause hypothesis:
   - *"X fails because `<component/line>` does `<behavior>` when `<condition>`, which violates `<expectation>`."*
3. Validate the hypothesis with the smallest read-only check or diagnostic run (inspecting inputs/state/logs). If disproved, discard it and form the next hypothesis (tracking attempt count against the 3-strike breaker).

---

## Step 3: Classify Fix Scope (L1 vs. Escalate to L2/L3)

Once the root cause is proven, classify before editing:
- **L1 Fast Bug Fix:** Single localized module, behavior clearly contradicts existing spec/intent, no schema/auth/public-API/Invar-contract changes → match the acceptance, PRD, research and `build` authorization before Step 4 (on a `fix/<slug>` branch, never `main`).
- **Escalate to L2 / L3:** Root cause requires changing documented behavior/specs, touching 3+ modules, changing permissions/schema/contracts, or editing `.invar/` → report the verified root cause and route to **`noraflow-start`** to record a proper OpenSpec change first.

---

## Step 4: Regression Test → Minimal Fix → Verify

1. Ensure you are on a clean `fix/<slug>` branch (or active change branch/Worktree).
2. **RED:** Write the minimal automated test reproducing the exact bug; run it and observe it **fail** with the same root cause.
3. **GREEN:** Apply the smallest clean fix at the root cause (not a band-aid at the caller). Re-run the regression test and observe it **pass**.
4. **T2 Check (when `.invar/` exists):** Run MCP `invar_check(workdir="<target-repo-or-worktree-abs-path>", profile="edit", file="<path>")` (fallback CLI: `invar -C <path> check --profile edit --file <path>`).
5. Hand off to **`noraflow-verify`** for applicable local verification, review, and PR evidence pack generation.
