# General Services Profile

## Use when
Freelance work, consulting, design, maintenance, professional services, managed services, outcome-based work, retainers, or milestone engagements are involved.

## Object model
Service scope, deliverable/result, service period, milestone, revision/remediation allowance, client dependency, acceptance criterion.

## Roles
`CLIENT`, `SERVICE_PROVIDER`, `PAYER`, `BENEFICIARY`, `ACCEPTANCE_AUTHORITY`, `SUBCONTRACTOR`, `EXTERNAL_EXPERT`.

## Common commercial models
Fixed-price deliverable; time-and-materials; milestone-based; retainer; recurring managed service; outcome-based; hybrid.

## Atom candidate test
A service milestone is a strong candidate when it has:
1. clear obligor/obligee;
2. identifiable result;
3. bounded time;
4. independent success/failure;
5. independent settlement or recovery consequence.

## Client dependencies
Client-provided data, access, approvals, assets, or decisions may be prerequisites. Missing client input should create a dependency/time issue, not automatically provider default.

## Acceptance
May be explicit human approval, objective test, timeout/deemed acceptance, third-party certification, or mixed. Keep `completion evidence` distinct from `acceptance decision`.

## Partial performance
Support accepted/rejected deliverable portions, milestone-level outcomes, reduced fees, remediation, replacement provider, or supplemental work without rewriting completed history.

## Changes
Scope, deliverables, price, milestones, revision count, deadline, counterparty, and acceptance criteria are presumptively material when economically significant.

## Evidence
Deliverable artifact, submission record, test result, time log, client acknowledgement, certificate.

## External boundaries
Do not infer professional licensing, IP ownership beyond explicit terms, employment classification, negligence, statutory warranties, or legal sufficiency of acceptance.

## Blockers
Vague result with no observable boundary; missing acceptance authority when required; unresolved client dependency; unbounded time-and-materials spend.
