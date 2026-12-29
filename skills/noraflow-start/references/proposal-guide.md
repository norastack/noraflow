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

Use [the shared metadata template](../../../templates/meta.yaml.tmpl). Match the project and task to the confirmed acceptance, PRD reference and research. Include the version, scope, stable IDs, selections, parameters and units, actual confirmation reference, authorization, prior answers and unknowns. Preserve rejected and deferred options. Leave design approval empty until granted.

## Checklist Before Leaving `noraflow-start`
- [ ] All vague adjectives are quantified or bound to explicit rules.
- [ ] `Non-Goals` section is populated.
- [ ] Every modified capability path matches `openspec list --specs` exactly.
- [ ] No unresolved blocking questions remain.
- [ ] `meta.yaml` accurately reflects `risk_level` and `invar_enabled`.
