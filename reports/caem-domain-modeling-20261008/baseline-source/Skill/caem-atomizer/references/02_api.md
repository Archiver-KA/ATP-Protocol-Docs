# API Commercial Profile

## Use when
API access, endpoint subscriptions, credits, request quotas, metered billing, overage, service levels, versioned interfaces, or agent-purchased API capacity are involved.

## Research basis
OpenAPI defines machine-readable interface semantics; cloud/API providers separately define keys, quotas, throttling, metering, billing, and SLAs. Interface description is not a commercial entitlement.

## Required separation

```text
API interface semantics
!= access/security policy
!= commercial pricing/entitlement
!= usage evidence
```

## Roles
`API_PROVIDER`, `CONSUMER`, `PAYER`, `BENEFICIARY`, `METER_SOURCE`, `SLA_MONITOR`, `DELEGATE`.

## Object fields
API product, endpoint set, version, environment, region, entitlement period, quota, meter definition, pricing rule, SLA rule.

## Pricing modes
Fixed subscription; prepaid credits; metered pay-as-you-go; tiered metering; minimum commitment + overage; bounded quota plan.

## Unknown usage
Future usage is not exact at authorization time. Model:

```text
standing pricing/access policy
+ usage meter
-> billing-period exact quantity/value
-> settlement candidate
```

## Critical guardrail
Technical rate/quota controls may be best-effort. Do not treat a technical throttle as a deterministic financial exposure bound unless the commercial source explicitly makes it one.

## Evidence
Authenticated request logs, meter events, provider ledger, response records, third-party uptime monitoring. Preserve aggregation period and provenance.

## SLA remedy
Measurement -> eligibility/authorized decision -> service-credit/recovery commitment. Raw downtime telemetry does not itself prove contractual remedy eligibility.

## Changes
Version, endpoints, price formula, included quota, billing period, region, or SLA can be material. Require reauthorization when the economic commitment changes materially.

## External boundaries
Do not infer data-protection compliance, software licensing legality, security certification, regulatory permissions, or correctness of provider telemetry.

## Blockers
Undefined meter; unevaluable pricing formula; ambiguous billing period; unbounded spend; unresolved API product/version where material.
