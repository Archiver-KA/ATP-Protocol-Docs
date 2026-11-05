# Insurance Profile

## Use when
Policies, premiums, coverage, renewals, reinstatement, claims, deductibles, limits, loss evidence, adjustment, indemnity, rejection, supplemental claims, or claim settlement are involved.

## Research basis
ACORD standards distinguish policy lifecycle and claims workflows. Insurance regulation and claim handling are jurisdiction-sensitive. Therefore policy semantics, evidence, coverage determination, and payout execution must remain separate.

## Required separation

```text
policy/coverage terms
!= loss evidence
!= coverage decision
!= exact payout
```

## Roles
`POLICYHOLDER`, `INSURED`, `BENEFICIARY`, `INSURER`, `BROKER`, `CLAIMS_ADJUSTER`, `EXTERNAL_EXPERT`, `REPAIR_PROVIDER`, `RESOLVER_OR_REGULATOR`.

## Objects
Policy, coverage, insured risk, insured asset/person, premium, coverage limit, deductible, claim, loss event, claimed amount, approved indemnity.

## Standing policy
The policy is normally a standing arrangement. Do not create all possible future claims at inception.

## Claim lifecycle for CAEM

```text
loss event/evidence
-> claim
-> adjustment / authorized coverage decision
-> exact approved amount or rejection
-> payout/recovery candidate
```

## Premiums
Recurring premium periods should generally materialize separately. Lapse/reinstatement affects policy state/eligibility above atom execution; do not silently rewrite prior premiums.

## Supplemental outcomes
A later authorized supplemental payment should be a new payout/recovery commitment, not a rewrite of a finalized prior payout.

## Evidence
Claim documents, photos, sensor data, adjuster report, repair estimate, medical/technical report. Evidence never automatically proves coverage or causation.

## External/legal boundaries
Coverage interpretation, causation, fraud, insurable interest, policy-form legality, statutory deadlines, regulatory eligibility, bad-faith claims handling.

## Blockers
No authorized coverage decision; amount unresolved; deductible/limit cannot be evaluated; raw sensor fact being used as automatic legal entitlement.
