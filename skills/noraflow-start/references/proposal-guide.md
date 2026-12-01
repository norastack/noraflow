# Proposal & Meta Guide (`noraflow-start`)

## `openspec/changes/<change-id>/proposal.md` Structure

Keep `proposal.md` crisp and aligned with OpenSpec 2.2.0 (`spec-driven` schema):

```markdown
## Why
<1-3 sentences explaining the problem, trigger, or user value. If modifying/removing legacy behavior, cite the historical rationale found in openspec/changes/archive/.>

## What Changes
- <Concrete observable change 1>
- <Concrete observable change 2>

## Non-Goals
- <Explicitly excluded item 1>
- <Explicitly excluded item 2>

## Capabilities

### New Capabilities
- `<new-capability-kebab>`: <1-line description of new behavior contract>

### Modified Capabilities
- `<existing-capability-path>`: <1-line summary of requirement delta — MUST match exact path from `openspec list --specs`>

## Impact
- Code / Modules: <affected paths or packages>
- Invar FeatureMap (if `.invar/` present): <affected features / contract changes / new dependencies or "none">
- Permissions / Data / Compatibility: <risk notes or "none">
```

## `openspec/changes/<change-id>/meta.yaml` Initial Template

```yaml
change_id: <change-id>
risk_level: L2 # L2 | L3
stage: proposed # proposed | spec_approved | implementing | verified | pr_open | archived | abandoned
invar_enabled: false # true if .invar/ exists
created_at: YYYY-MM-DDTHH:MM:SS+08:00
merged_at: ""
branch: ""
worktree_path: ""
pr_url: ""
evidence_digest: "" # populated by invar verify when invar_enabled: true
ticket:
  system: "" # optional V2 hook: github | feishu | multica | linear
  id: ""
  url: ""
metrics:
  cycle_time_hours: null
  handoff_gates_hit: 0
  rework_rounds: 0
  rolled_back: false
```

## Checklist Before Leaving `noraflow-start`
- [ ] All vague adjectives are quantified or bound to explicit rules.
- [ ] `Non-Goals` section is populated.
- [ ] Every modified capability path matches `openspec list --specs` exactly.
- [ ] No unresolved blocking questions remain.
- [ ] `meta.yaml` accurately reflects `risk_level` and `invar_enabled`.
