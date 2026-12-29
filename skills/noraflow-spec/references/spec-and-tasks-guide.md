# Spec, Design & Atomic Tasks Guide (`noraflow-spec`)

## 1. OpenSpec 2.2.0 Delta Spec Format

File path: `openspec/changes/<change-id>/specs/<capability-path>/spec.md`

```markdown
## ADDED Requirements

### Requirement: Profile Nickname Update
The system SHALL allow an authenticated user to update their nickname to a trimmed string between 2 and 32 Unicode characters and reflect the updated nickname in the navigation bar within 2 seconds.

#### Scenario: Valid nickname update succeeds
- **WHEN** an authenticated user submits nickname `"Alice_01"`
- **THEN** the system persists `"Alice_01"` and updates the navigation bar within 2 seconds

#### Scenario: Empty or oversized nickname is rejected
- **WHEN** an authenticated user submits a nickname shorter than 2 characters or longer than 32 characters
- **THEN** the system rejects the request with a validation error and preserves the existing nickname

## MODIFIED Requirements

### Requirement: <Exact Existing Requirement Title>
<Full updated requirement text — OpenSpec replaces the requirement block on archive.>

#### Scenario: <Scenario Name>
- **WHEN** ...
- **THEN** ...

## REMOVED Requirements

### Requirement: <Exact Existing Requirement Title>
**Reason**: <Why it is safe to remove now, citing historical rationale>
**Migration**: <Impact on existing callers or data>
```

> Run `openspec validate <change-id> --strict --no-interactive` immediately after writing to confirm heading structure and scenario formatting.

---

## 2. `design.md` Minimum Sections

- **L2 Standard (Concise):**
  - `## Context`
  - `## Goals / Non-Goals`
  - `## Decisions` (include trade-offs and Invar `PatternPack` / `ConventionCard` selections when `.invar/` exists)
- **L3 High-Risk (Full):**
  - All L2 sections, PLUS:
  - `## Architecture & Data Flow`
  - `## Failure Modes & Edge Cases`
  - `## Migration & Rollback Plan` (exact steps to revert safely if production/staging fails)
  - `## Invar Contract Changes` (if `.invar/` is modified — note `invar_arch_diff` will be attached for review)

---

## 3. `tasks.md` Atomic Task Format

Break implementation into **2–5 minute atomic steps** that an engineer (or fresh agent session) can execute with zero ambiguity:

```markdown
## 1. Scaffolding & Architecture Wiring
- [ ] 1.1 [Invar] Scaffold adapter via `invar new hexagonal/adapter ...` and confirm `protectedPlumbing` untouched — verify: `invar check --profile edit --file <path>`

## 2. Core Logic (TDD RED-GREEN)
- [ ] 2.1 [TDD] Add failing test for nickname length bounds in `internal/profile/validator_test.go`, implement minimal validator in `internal/profile/validator.go` — verify: `go-test-guarded ./internal/profile/... -v`
- [ ] 2.2 [TDD] Add failing test for precedence rule in `...`, implement handler in `...` — verify: `<exact test command>`

## 3. UI / Integration & Verification
- [ ] 3.1 [Evidence] Wire profile form in `web/src/ProfileForm.tsx` and confirm nav sync within 2s — verify: `<build + test or browser check command>`
- [ ] 3.2 [Verify] Run full suite + `invar verify --profile task --base origin/main` (if `.invar/` present) and capture PR evidence pack
```

### Task Quality Checklist
- [ ] Every task names exact file paths verified against the repo (no guessed paths).
- [ ] Every task tags `[Invar]`, `[TDD]`, `[Evidence]`, or `[Verify]`.
- [ ] Every task ends with a concrete, runnable verification command.
- [ ] No single task spans more than one tightly-coupled responsibility.

## Acceptance trace
Trace each ID from the confirmed PRD through its scenario, design decision, task, failure signal and positive and negative evidence. Link the selected mechanism, T0.5 sources and actual test environment. Keep implementation choices in design. Require [EV](../../noraflow/references/evidence.md) for critical behavior.
