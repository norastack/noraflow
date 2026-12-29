# TDD, Git Worktree & Invar T1/T2 Reference (`noraflow-build`)

## 1. Git Branch & Worktree Commands

### Normal Feature / Fix Branch (L1, or simple L2)
```bash
git checkout -b feat/<change-id>   # or fix/<slug>
```

### Isolated Git Worktree (Recommended for L2, Mandatory for L3)

> **Worktree-First Rule:** For L2/L3 changes that will use a Git Worktree, **prefer creating the Worktree BEFORE running `openspec init` or authoring `openspec/changes/<change-id>/`** so `main` stays clean and no drafts get stranded.

```bash
# Create worktree outside the main repo to avoid untracked clutter
REPO_NAME=$(basename "$(git rev-parse --show-toplevel)")
BASE_REF=${BASE_REF:-origin/main}
WT_DIR="../${REPO_NAME}-<change-id>"
git fetch origin main --quiet || true
git worktree add "${WT_DIR}" -b "feat/<change-id>" "${BASE_REF}"
```

### Copy an existing draft without changing the original checkout

After approval, identify the exact change and the new worktree. Initialize OpenSpec there if needed. Never replace an existing change. Compare conflicting versions with the owner. Keep source drafts in place, including untracked and unrelated work.

From the source checkout, set NORAFLOW_BUILD to this Skill directory. Run the [copy helper](../copy_draft.py) only after the entry gate authorizes the operation. It checks Git worktree identity and rejects links or a destination conflict. It preserves the source even if verification fails.

```bash
python3 -B "$NORAFLOW_BUILD/copy_draft.py" "$WT_DIR" "$CHANGE_ID" &&
  (cd "$WT_DIR" && openspec status --change "$CHANGE_ID")
```

- Verify the worktree has dependencies ready (e.g., `go mod download`, `npm ci`, etc.) and run the baseline test command inside the worktree before making edits.
- Remember: `noraflow-ship` cleans up the worktree with `git worktree remove <path>` **only after** the PR is merged (or explicitly discarded).

---

## 2. Pragmatic Tiered TDD Matrix

| Change Category | Required Approach | What Counts as Proof |
| :--- | :--- | :--- |
| Core business rules, state machines, parsers, validators, auth/permissions | **Strict RED-GREEN-REFACTOR** | Observed initial test failure + final pass output |
| Any Bug fix (L1 / L2 / L3) | **Strict Regression TDD** | Failing test reproducing the exact bug before the fix + pass after |
| UI layout, CSS, copy, static config, docs | **Evidence-First Verification** | Build/lint output + rendered visual/screenshot or runtime check |
| Boilerplate covered by an Invar `PatternPack` | **Invar Scaffold + Slot TDD** | `invar new` output + TDD on business logic inside `fillSlots` |

### Go Test Concurrency & Resource Guard (Multi-Session Hosts)
- In Go repos, run iterative TDD tests **without `-race`** through `go-test-guarded` (or `~/.local/bin/go-test-guarded` in non-login shells):
  ```bash
  go-test-guarded ./internal/<pkg>/... -run TestTarget -v
  ```
- Reserve `-race` / full-suite runs for `noraflow-verify` (or explicit concurrency tests), always via `go-test-guarded -race ...`, `make test`, or `invar verify` so concurrent sessions share the host `flock` (`/tmp/noraflow-go-test-<uid>.lock`) and wait cleanly when memory/PSI/load is elevated.

---

## 3. Invar T1 / T2 Quick Command Reference

Use MCP tools first; fall back to CLI when MCP is not mounted in the active client.

> **Multi-Workspace / Worktree Rule:** When calling global `invar_*` MCP tools in multi-workspace or Worktree sessions, **ALWAYS pass `workdir="<target-repo-or-worktree-abs-path>"`** so Invar inspects the intended repository/worktree rather than the MCP process's default directory. In CLI fallback, pass `-C "<target-repo-or-worktree-abs-path>"` (or run inside the target directory).

| Purpose | MCP Tool | Equivalent CLI |
| :--- | :--- | :--- |
| Scaffold PatternPack | `invar_new(workdir="<abs-path>", pack=..., variant=..., action=..., params=...)` | `invar -C <abs-path> new <pack> --variant <v> --action <a> -p k=v` |
| Multi-service blueprint | `invar_blueprint_apply(workdir="<abs-path>", config=".invar/blueprint.yaml")` | `invar -C <abs-path> blueprint apply` |
| Pre-write package guard | *(CLI only)* | `invar -C <abs-path> guard --pre-write <relative-path>` |
| Per-file edit check (T2) | `invar_check(workdir="<abs-path>", profile="edit", file="<path>")` | `invar -C <abs-path> check --profile edit --file <path>` |
| Full-graph fast check | `invar_check(workdir="<abs-path>", profile="fast", scope="diff")` | `invar -C <abs-path> check --profile fast --scope diff` |
| Explain a failing rule | `invar_rules_explain(workdir="<abs-path>", ruleId="<ID>")` | `invar -C <abs-path> rules explain <ID>` |

### Anti-Drift Escalation Checklist (Stop & Ask User Immediately)
- [ ] Did an L1 fix touch 3+ unrelated modules/packages?
- [ ] Did it require modifying database schema, auth/RBAC, or public API contracts?
- [ ] Did it require modifying `.invar/` architecture contracts or adding a new third-party dependency?
- [ ] Did 2 consecutive fix attempts fail to resolve the root cause?
If ANY box is checked → STOP editing, summarize findings, and propose escalating the risk tier.

## Verification by accepted ID
Use [EV and EP](../../noraflow/references/evidence.md) and the shared PR template. Capture the same assertion on a faulty snapshot and after restoration. Check actual side effects. Reject unrelated failures, previews and stale results as runtime proof. Identify remaining gaps and record independent incidents.
