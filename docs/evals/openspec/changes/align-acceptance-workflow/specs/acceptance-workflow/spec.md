## ADDED Requirements

### Requirement: Preserve the user's decisions
All eight entry points SHALL retain prior answers, separate suggestions from decisions, and ask one material question by default.

#### Scenario: Follow-up during alignment
- **WHEN** the user asks what coyote time means after rejecting input buffering
- **THEN** the response explains late input with a concrete example and preserves the pending question and rejection without creating files

### Requirement: Confine demonstrations
Only an authorized, isolated demo MAY write a disposable prototype. It MUST NOT promote interactions to requirements or production evidence.

#### Scenario: Trial window
- **WHEN** the user compares 100 ms late and 120 ms early windows
- **THEN** a standalone comparison includes the equality boundary, rejects the next step and prevents both extra jumps and duplicate consumption

#### Scenario: Read-only request
- **WHEN** the current request is read-only or the temporary root is inside the project
- **THEN** demo generation writes nothing

### Requirement: Bind delivery to the current PRD
The workflow SHALL confirm scoped acceptance, record or cite its PRD, check production research and obtain applicable design approval in that order, respecting earlier stopping points.

#### Scenario: Historical approval
- **WHEN** a receipt, PRD, investigation or approval belongs to another project, change or version
- **THEN** the workflow stops at the first missing matching record

#### Scenario: Incomplete investigation
- **WHEN** any required ID lacks coverage, a critical unknown remains or investigators disagree without resolution
- **THEN** neither design nor implementation is authorized by the investigation

#### Scenario: External decision
- **WHEN** a user only approves a PRD or a plan
- **THEN** no claim, implementation, publication or knowledge write is authorized

### Requirement: Separate evidence and learning
Proof SHALL reject prototype-only results for production and keep knowledge suggestions separate from authorized writes.

#### Scenario: Repeated failures
- **WHEN** two independent failures share a cause or the first incident is severe
- **THEN** require prevention evidence without counting reruns as separate incidents
