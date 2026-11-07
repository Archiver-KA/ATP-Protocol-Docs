# Subscription & SaaS Profile

## Use when
Recurring access, periodic fees, renewals, cancellation, usage allowances, overage, plan changes, trials, credits, or service-level remedies are involved.

## Structure
A subscription is normally a standing arrangement plus period-level materialization, not one perpetual atom.

```text
standing subscription terms
-> period N entitlement/service
-> period N fee/usage
-> settlement
-> next period
```

## Roles
`SUBSCRIBER`, `PROVIDER`, `PAYER`, `SERVICE_BENEFICIARY`, `DELEGATE`, `METER_SOURCE`.

## Object fields
Plan, entitlement, service period, included quantity, meter, renewal cadence, fee, overage formula, cancellation/notice rule, SLA.

## Renewal
Auto-renewal is a future materialization rule. Do not pre-create unbounded future atoms. Material price/plan changes may require new authority depending on source policy.

## Cancellation
Cancellation may stop future materialization without rewriting already completed periods.

## Usage-based subscriptions
Use meter aggregation per period; exact settlement only after usage is known or within a pre-funded bounded mechanism.

## Plan changes
Upgrade/downgrade can affect future periods; mid-period proration is formula-based until exact inputs are known.

## Credits/remedies
Service credit is a recovery commitment after the required evidence/decision path.

## External boundaries
Do not infer consumer-law compliance, refund-law obligations, tax, data-protection compliance, or enforceability of auto-renewal terms.

## Blockers
Undefined billing cadence; unbounded overage; unknown meter; ambiguous effective date for material plan change.
