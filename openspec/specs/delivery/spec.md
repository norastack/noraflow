# delivery Specification

## Purpose

Bind acceptance criteria, approvals and verification evidence to the exact candidate being shipped so reviewers can detect stale or incomplete proof.

## Requirements

### Requirement: Verify the delivery candidate
The project SHALL validate the acceptance IDs, recorded decisions and candidate revision before delivery.

#### Scenario: Invalid candidate
- **WHEN** approval evidence is missing or bound to another revision
- **THEN** delivery is blocked without writing to the repository

#### Scenario: Local candidate
- **WHEN** local evidence matches the candidate
- **THEN** hosted review and external release remain separately authorized
