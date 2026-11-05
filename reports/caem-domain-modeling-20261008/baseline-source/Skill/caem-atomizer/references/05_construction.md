# Construction Profile

## Use when
Projects contain work packages, milestones, measured work, engineer/administrator certification, variations, extensions of time, taking-over, retention, defects, claims, termination, or replacement contractors.

## Research basis
FIDIC-style construction structures distinguish commencement, time for completion, testing, taking-over, defects, measurement/evaluation, variations, interim certificates, retention, final payment, claims, termination, and disputes. Construction is therefore a long-running arrangement, not one atomic workflow.

## Roles
`EMPLOYER`, `CONTRACTOR`, `ENGINEER_OR_ADMIN`, `SUBCONTRACTOR`, `SUPPLIER`, `INSPECTOR`, `DISPUTE_AUTHORITY`, `INSURER_OR_SURETY`.

## Objects
Project, section, work package, measured quantity, milestone, variation, material/equipment, test, certificate, defect, claim.

## Composition pattern

```text
work package
-> measurement/test
-> certification/acceptance decision
-> interim payment
```

Different project sections may simultaneously be terminal, active, disputed, or in remedy.

## Variations
Treat variation as explicit commercial change. Extract changed scope, quantity, rate/price, time, sequence, and authority basis. Do not rewrite finalized prior work.

## Extension of time
A later extension changes future deadline semantics; preserve original history and authorized revised terms. Do not infer entitlement to extension from delay evidence alone.

## Taking-over / partial completion
A section may be independently taken over. Prefer section/work-package finality boundaries when commercially separable.

## Defects
Defect evidence -> designated decision -> remedy/recovery commitment. Defect remedy may remain open after other sections finalize.

## Evidence/authority
Engineer certificate, inspection, measurement, test, taking-over certificate. The contract may designate decision authority; the Skill must represent that authority rather than independently certify legal completion.

## External boundaries
Do not decide negligence, causation, code compliance, legal liquidated-damages enforceability, statutory permits, or professional liability.

## Blockers
Milestone too broad for independent finality; variation authority unknown; certification authority missing; global project mutation required to represent local section outcome.
