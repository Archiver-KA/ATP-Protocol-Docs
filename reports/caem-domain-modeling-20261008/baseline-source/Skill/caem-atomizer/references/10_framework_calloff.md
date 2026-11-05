# Framework Agreement & Call-Off Procurement Profile

## Use when
A buyer and one or more approved suppliers establish general terms, catalog/rate cards, spending limits, quantities, service classes, then issue purchase orders/call-offs later.

## Core distinction

```text
Framework = standing policy / eligibility / commercial bounds
Call-off = concrete executable commitment
```

## Roles
`BUYER`, `APPROVED_SUPPLIER`, `PROCUREMENT_DELEGATE`, `PAYER`, `BENEFICIARY`, `APPROVAL_AUTHORITY`.

## Framework fields
Allowed counterparties, object/service classes, rate/pricing rule, maximum value/quantity, term, geographical scope, order process, approval requirements.

## Materialization
A future call-off may materialize only when object, quantity, consideration/pricing inputs, beneficiary, counterparty, time, and required authority are sufficiently exact/bounded.

## Multi-supplier frameworks
Selection among suppliers is a planning step. Do not treat every approved supplier as jointly obligated.

## Rolling budgets
Recurring procurement authority should use bounded period budgets, not unlimited lifetime authority.

## Changes
Framework amendments affect future call-offs by default; do not rewrite finalized historical call-offs.

## Evidence
Purchase order, supplier acceptance, delivery/service evidence, receipt/certification.

## External boundaries
Public-procurement legality, tender compliance, anti-corruption law, competition law, supplier regulatory eligibility.

## Blockers
No supplier selected; pricing formula cannot be evaluated; order exceeds framework bounds; authority missing.
