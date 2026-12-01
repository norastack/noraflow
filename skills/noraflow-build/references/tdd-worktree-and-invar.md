# TDD, Git Worktree & Invar T1/T2 Reference (`noraflow-build`)

## 1. Git Branch & Worktree Commands

### Normal Feature / Fix Branch (L1, or simple L2)
```bash
git checkout -b feat/<change-id>   # or fix/<slug>
```

### Isolated Git Worktree (Recommended for L2, Mandatory for L3)
```bash
# Create worktree outside the main repo to avoid untracked clutter
REPO_NAME=$(basename "$(git rev-parse --show-toplevel)")
BASE_REF=${BASE_REF:-origin/main}
git fetch origin main --quiet || true
git worktree add "../${REPO_NAME}-<change-id>" -b "feat/<change-id>" "${BASE_REF}"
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

---

## 3. Invar T1 / T2 Quick Command Reference

Use MCP tools first; fall back to CLI when MCP is not mounted in the active client:

| Purpose | MCP Tool | Equivalent CLI |
| :--- | :--- | :--- |
| Scaffold PatternPack | `invar_new(pack=..., variant=..., action=..., params=...)` | `invar new <pack> --variant <v> --action <a> -p k=v` |
| Multi-service blueprint | `invar_blueprint_apply(config=".invar/blueprint.yaml")` | `invar blueprint apply` |
| Pre-write package guard | *(CLI only)* | `invar guard --pre-write <relative-path>` |
| Per-file edit check (T2) | `invar_check(profile="edit", file="<path>")` | `invar check --profile edit --file <path>` |
| Full-graph fast check | `invar_check(profile="fast", scope="diff")` | `invar check --profile fast --scope diff` |
| Explain a failing rule | `invar_rules_explain(ruleId="<ID>")` | `invar rules explain <ID>` |

### Anti-Drift Escalation Checklist (Stop & Ask User Immediately)
- [ ] Did an L1 fix touch 3+ unrelated modules/packages?
- [ ] Did it require modifying database schema, auth/RBAC, or public API contracts?
- [ ] Did it require modifying `.invar/` architecture contracts or adding a new third-party dependency?
- [ ] Did 2 consecutive fix attempts fail to resolve the root cause?
If ANY box is checked → STOP editing, summarize findings, and propose escalating the risk tier.
