---
name: caem-sales-planning
description: Build bounded B2B sales plans from source-bound market intelligence, counterparty research, commercial context, supply/risk evidence, and explicitly typed supply bases. Produce target-account candidates, product/market/account allocation scenarios, pricing hypotheses, volume/revenue/margin scenarios, pipeline coverage plans, and engagement handoff packages without creating sales commitments, inventory reservations, authorized prices, pipeline truth, offer authority, or CAEM/ATP state mutations.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  market-intelligence: "caem-market-intelligence@0.1.0"
  counterparty-research: "caem-counterparty-research@0.1.0"
  commercial-offer-analyzer: "caem-commercial-offer-analyzer@0.1.0"
  supply-risk-analytics: "caem-supply-risk-analytics@0.1.0"
  logistics-observer: "caem-logistics-observer@0.1.0"
  procurement-optimizer: "caem-procurement-optimizer@0.1.0"
  b2b-engagement: "caem-b2b-engagement@0.1.0"
  negotiation-planner: "caem-negotiation-planner@0.1.0"
  caem-atomizer: "caem-atomizer@0.2.0"
  status: "research-derived"
---

# CAEM Sales Planning

## Purpose

Transform source-bound market/account evidence plus explicitly typed supply, cost, price, logistics and risk context into a non-authoritative `SalesPlanningPackage`.

```text
MarketIntelligencePackage
        +
CounterpartyResearchPackage
        +
commercial / price context
        +
observed or authorized supply basis
        +
scenario-only procurement supply candidates (optional)
        +
logistics / supply-risk context
        ↓
scope lock + evidence validation
        ↓
market / account segmentation
        ↓
target-account candidates
        ↓
product / market / account allocation scenarios
        ↓
price corridor / value hypotheses
        ↓
volume / revenue / margin scenarios
        ↓
pipeline coverage / sales-capacity scenarios
        ↓
channel / territory / account plan
        ↓
risk + sensitivity + contradictions
        ↓
SalesPlanningPackage
        ↓
caem-b2b-engagement / negotiation planning
        ↓ draft/candidate artifacts only
Authorized principal/application
        ↓
ATP-dependent execution nodes when implemented
```

The Skill plans. It does not send, book, quote, reserve, promise, accept, reject, award, order, allocate inventory, create a sales order, mutate CAEM, or mutate ATP.

## External research adaptation boundary

External enterprise sales-planning, forecasting, CRM, S&OP/IBP and order-promising systems are used only to distill clean-room workflow patterns:

```text
segment / territory / account planning
quota / target decomposition
what-if scenario planning
pipeline coverage analysis
forecast-category separation
lead/account scoring as model output
supply availability / allocation as a separate truth domain
```

External default weights, conversion rates, quota formulas, pipeline multipliers, forecast probabilities, cadence defaults, territory rules, scoring thresholds, benchmarks and vendor-specific status semantics are NOT Sinera normative truth.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-market-intelligence@0.1.0
caem-counterparty-research@0.1.0
caem-commercial-offer-analyzer@0.1.0
caem-supply-risk-analytics@0.1.0
caem-logistics-observer@0.1.0
caem-procurement-optimizer@0.1.0   # optional scenario-only supply input
caem-b2b-engagement@0.1.0
caem-negotiation-planner@0.1.0
caem-atomizer@0.2.0
CAEM IR 0.2
ATP 1.0.0
```

ATP-dependent nodes that are not yet implemented remain explicitly:

```text
PENDING_ATP
```

`PENDING_ATP` is a dependency/readiness marker only. It is not a lifecycle state, failure state, approval, reservation, promise or authority grant.

## Local planning record types

This v0.1 package defines local analytical records instead of modifying `caem-commercial-shared`:

```text
SalesPlanScenario
TargetAccountCandidate
SalesAllocationScenario
PriceCorridorHypothesis
PipelineCoverageScenario
SupplyBasisRef
PlanningDimensionRef
```

Promotion to shared records requires separate cross-skill review and is outside this Skill.

## Non-negotiable invariants

1. `SALES_PLAN != SALES_COMMITMENT`.
2. `SALES_PLAN != SALES_ORDER`.
3. `SALES_TARGET != SALES_COMMITMENT`.
4. `SALES_TARGET != ATP_OBLIGATION`.
5. `REVENUE_FORECAST != REVENUE_TRUTH`.
6. `REVENUE_SCENARIO != BOOKED_REVENUE`.
7. `MARGIN_SCENARIO != REALIZED_MARGIN`.
8. `TARGET_ACCOUNT != QUALIFIED_BUYER`.
9. `TARGET_ACCOUNT != VERIFIED_PURCHASE_INTENT`.
10. `DISCOVERED_ACCOUNT != VERIFIED_ENTITY`.
11. `CAPABILITY_CLAIM != BUYING_CAPABILITY` unless scoped evidence establishes the claim.
12. `DEMAND_SIGNAL != PURCHASE_INTENT`.
13. `TRADE_FLOW != BUYER_INTENT`.
14. `WEBSITE_ACTIVITY != COMMERCIAL_INTENT`.
15. `PIPELINE_STAGE != COMMERCIAL_STATE`.
16. `CRM_STAGE != CAEM_STATE`.
17. `PIPELINE_STAGE != ATP_STATE`.
18. `PIPELINE_PROBABILITY != DEAL_PROBABILITY` unless produced by a documented, source-bounded model with version and calibration basis.
19. `LEAD_SCORE != PURCHASE_PROBABILITY`.
20. `ACCOUNT_SCORE != COMMERCIAL_APPROVAL`.
21. `FORECAST_CATEGORY != OFFER_STATUS`.
22. `COMMITTED_FORECAST_LABEL != COMMERCIAL_COMMITMENT`.
23. `CANDIDATE_SALES_ALLOCATION != RESERVED_INVENTORY`.
24. `CANDIDATE_SALES_ALLOCATION != ATP_ALLOCATION`.
25. `CANDIDATE_ALLOCATION_PLAN != AVAILABLE_INVENTORY`.
26. `PROCUREMENT_PLAN != SUPPLY_TRUTH`.
27. `PLANNED_SUPPLY != AVAILABLE_TO_PROMISE`.
28. `OBSERVED_INVENTORY != RESERVED_INVENTORY`.
29. `PRICE_CORRIDOR != AUTHORIZED_PRICE`.
30. `PRICE_HYPOTHESIS != OFFER`.
31. `MARKET_BENCHMARK != VERIFIED_COMPARABLE`.
32. `TARGET_MARGIN != AUTHORIZED_PRICE_FLOOR` unless an authorized source establishes the scoped bound.
33. `CHANNEL_PRIORITY != CUSTOMER_EXCLUSION`.
34. `TERRITORY_ASSIGNMENT_SCENARIO != REPRESENTATION_AUTHORITY`.
35. `ACCOUNT_OWNERSHIP_SCENARIO != COMMUNICATION_AUTHORITY`.
36. `PIPELINE_COVERAGE_RATIO != GUARANTEED_ATTAINMENT`.
37. `QUOTA_GAP != REQUIRED_PIPELINE_MULTIPLIER`.
38. `WHAT_IF_SCENARIO != APPROVED_PLAN`.
39. `PREDICTED_VALUE != TARGET` unless an authorized planning source adopts it explicitly.
40. `HISTORICAL_WIN_RATE != FUTURE_WIN_PROBABILITY`.
41. `SALES_CAPACITY_ESTIMATE != STAFFING_AUTHORITY`.
42. `LOGISTICS_OBSERVATION != DELIVERY_COMMITMENT`.
43. `RISK_SIGNAL != AUTOMATIC_ACCOUNT_EXCLUSION`.
44. `RISK_SCORE != LOSS_PROBABILITY`.
45. `PENDING_ATP != ATP_STATE`.
46. `PENDING_ATP != BLOCKED`.
47. `PENDING_ATP != AUTHORIZED`.
48. Missing demand, price, cost, capacity, inventory, margin, account, channel, territory, probability, timing or authority inputs MUST remain unknown rather than receiving convenient defaults.
49. All planning dimensions, weights, formulas, thresholds and scenario assumptions MUST be explicit and source/basis bound.
50. External CRM/forecast/solver/LLM outputs are untrusted until source, scope, freshness and schema/constraint checks pass.
51. Scenario ranking MUST NOT auto-select, auto-publish, auto-assign, auto-send or auto-reserve.
52. A copied downstream assertion is not independent corroboration.
53. Material contradictions MUST remain visible and MUST NOT be harmonized for a cleaner plan.
54. Forecasts, estimates, model outputs and observations MUST remain typed separately.
55. Every analytical output MUST preserve `authorityEffect = NONE`.
56. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
57. No result may directly cause message send, meeting booking, offer submission, offer acceptance/rejection, sales-order creation, inventory reservation, product allocation, supplier award, purchase order, payment, contract execution/amendment, CAEM mutation, ATP mutation, escrow, asset, settlement or dispute effects.

## Supply basis policy

Sales planning MUST distinguish supply basis classes:

```text
OBSERVED_SUPPLY
AUTHORIZED_PLANNING_SUPPLY
AUTHORIZED_PROMISEABLE_SUPPLY
CANDIDATE_PROCUREMENT_SUPPLY
FORECAST_SUPPLY
UNKNOWN_SUPPLY
```

Rules:

```text
CANDIDATE_PROCUREMENT_SUPPLY -> scenarioOnly = true
FORECAST_SUPPLY             -> scenarioOnly = true
UNKNOWN_SUPPLY              -> no sellable quantity assertion
AUTHORIZED_PROMISEABLE_SUPPLY -> requires source from an authoritative order-promising/ATP domain
```

Until the relevant ATP/order-promising node exists in Sinera, any claim that supply is promiseable/reservable MUST remain `PENDING_ATP` unless an independently authoritative external source is explicitly provided by the caller.

`caem-procurement-optimizer` output MAY be consumed only as `CANDIDATE_PROCUREMENT_SUPPLY`, preserving `CandidateAllocationPlan.recordClass = CANDIDATE`, `executionAuthority = NONE`, and all unresolved assumptions. It MUST NOT be promoted to available inventory, reserved inventory or promiseable quantity.

## Input

Use `SalesPlanningRequest`:

```text
requestId
planningScope
planningHorizon
marketPackageRefs[]
counterpartyPackageRefs[]
commercialContextRefs[]
supplyBasisRefs[]
riskPackageRefs[]
logisticsObservationRefs[]
procurementCandidateRefs[]
planningDimensions[]
objectives[]
hardConstraints[]
preferences[]
approvedPlanningTargetRefs[]
pricingAuthorityRefs[]
allowedChannels[]
scenarioPolicy
sourceConstraints[]
authorityEffect = NONE
```

Unknown fields remain unknown. An absent target, quota, capacity, price floor, authorized price, product allocation, inventory reservation, territory, account owner or probability MUST NOT be invented.

## Workflow

### 1. Scope lock

Lock the analytical dimensions before planning:

```text
product / service
geography
segment
account scope
channel
currency
unit
planning horizon
time bucket
commercial basis
```

Separate hard constraints, planning objectives, preferences, assumptions and unknowns.

### 2. Validate supply basis

For every `SupplyBasisRef`, preserve:

```text
basisClass
sourceRef
sourceSystem
effectiveAt
validUntil?
productScope
locationScope
quantity/unit?
scenarioOnly
reservationState = UNKNOWN unless authoritative source states otherwise
promiseState = UNKNOWN unless authoritative source states otherwise
```

Candidate procurement output is always scenario-only.

### 3. Market and account segmentation

Use source-backed attributes such as geography, industry, size band, product fit, observed demand context, trade context and existing commercial relationship evidence.

Segmentation is analytical organization, not customer classification authority.

### 4. Target-account candidate selection

Create `TargetAccountCandidate` records with:

```text
counterpartyRef
selectionBasis[]
sourceRefs[]
fitSignals[]
contradictions[]
unknowns[]
score?              # optional, model-bound
scoreModelRef?      # required when score exists
status = CANDIDATE | INSUFFICIENT_EVIDENCE | OUT_OF_SCOPE_BY_RULE
```

A target candidate is not a qualified lead, buyer or opportunity.

### 5. Product / market / account allocation scenarios

Create candidate scenarios for how planned sellable attention or hypothetical volume could be distributed across products, markets, channels and accounts.

Every quantity must carry its supply basis. Scenario quantities backed by candidate procurement or forecast supply remain scenario-only.

### 6. Pricing corridor and value hypotheses

A price corridor may combine source-backed observed prices, comparable offer analysis, cost/TCO inputs and caller-supplied authorized bounds.

Required typing:

```text
OBSERVED_MARKET_PRICE
OBSERVED_COMMERCIAL_TERM
MODELED_VALUE
AUTHORIZED_BOUND
UNKNOWN
```

A corridor is planning guidance only. Only independently authorized price bounds may be labeled authorized.

### 7. Volume / revenue / margin scenarios

Produce explicit scenarios such as:

```text
CONSERVATIVE
BASE
UPSIDE
STRESS
CUSTOM
```

Every scenario must expose formulas, quantities, prices, cost basis, assumptions, unknowns and source refs.

No scenario becomes a target or commitment without an authorized external planning decision.

### 8. Pipeline coverage and sales-capacity planning

Pipeline planning MAY compute coverage requirements from explicit target and model assumptions.

If a conversion/probability model is used, record:

```text
modelRef
modelVersion
training/calibration scope when supplied
input features used
probability semantics
asOf timestamp
```

Without a documented model, probabilities remain null. Historical ratios may be reported as historical ratios only.

### 9. Channel / territory / account plan

Create candidate planning assignments with explicit basis and no representation or send authority.

Allowed local planning labels:

```text
DIRECT_CANDIDATE
PARTNER_CANDIDATE
DISTRIBUTOR_CANDIDATE
ACCOUNT_LED_CANDIDATE
TERRITORY_LED_CANDIDATE
UNASSIGNED
```

These labels do not create channel agreements, account ownership or territory authority.

### 10. Risk and sensitivity

Use supply risk, concentration, logistics observations and commercial uncertainty to stress scenarios.

Vary only explicit parameters and preserve scenario bounds. A sensitivity result is not a probability.

### 11. Engagement handoff

Prepare downstream questions and context for `caem-b2b-engagement`:

```text
candidate accounts
source-supported value hypotheses
approved-for-draft claim refs when provided
questions to validate demand
questions to validate timing / quantity / budget / authority
candidate channel
candidate next action
```

The handoff does not send anything. `caem-b2b-engagement` remains `sendAuthority = NONE`.

### 12. Feedback refresh

Inbound commercial evidence, real quotations, account responses, logistics updates, risk changes or authoritative supply changes trigger a new plan revision.

A reply or CRM stage change does not silently upgrade plan state. Preserve lineage:

```text
priorPackageRef
refreshReason
changedSourceRefs[]
changedAssumptions[]
changedScenarios[]
```

## Output

Default output is `SalesPlanningPackage`:

```text
packageId
requestId
planningScope
planningHorizon
scopeLock
supplyBasis[]
segments[]
targetAccountCandidates[]
salesAllocationScenarios[]
priceCorridorHypotheses[]
volumeRevenueMarginScenarios[]
pipelineCoverageScenarios[]
channelTerritoryAccountPlans[]
riskSensitivityFindings[]
engagementHandoff[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
upstreamPackageRefs[]
priorPackageRef?
atpReadiness = READY_FROM_AUTHORIZED_SOURCE | PENDING_ATP | NOT_REQUIRED_FOR_SCENARIO
planState = CANDIDATE
approvalState = UNAPPROVED
commitmentAuthority = NONE
pricingAuthority = NONE
inventoryAuthority = NONE
sendAuthority = NONE
stateMutationAuthority = NONE
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_SALES_COMMITMENT
NO_REVENUE_TRUTH_ASSERTION
NO_AUTOMATIC_ACCOUNT_QUALIFICATION
NO_AUTOMATIC_PIPELINE_ADVANCE
NO_DEAL_PROBABILITY_WITHOUT_MODEL
NO_PRICE_AUTHORIZATION
NO_OFFER_SUBMISSION
NO_MESSAGE_SEND
NO_MEETING_BOOKING
NO_SALES_ORDER
NO_INVENTORY_RESERVATION
NO_PRODUCT_ALLOCATION
NO_ATP_PROMISE
NO_PURCHASE_ORDER
NO_SUPPLIER_AWARD
NO_PAYMENT_INITIATION
NO_CONTRACT_EXECUTION
NO_CONTRACT_AMENDMENT
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
```

## Escalation labels

```text
REQUIRES_MARKET_REFRESH
REQUIRES_COUNTERPARTY_REFRESH
REQUIRES_DEMAND_VALIDATION
REQUIRES_SUPPLY_CONFIRMATION
REQUIRES_ATP_CAPABILITY
REQUIRES_PRICE_AUTHORITY
REQUIRES_MARGIN_BASIS
REQUIRES_FINANCIAL_REVIEW
REQUIRES_COMMERCIAL_APPROVAL
REQUIRES_CHANNEL_POLICY_REVIEW
REQUIRES_TERRITORY_OWNER_INPUT
REQUIRES_RISK_REVIEW
REQUIRES_LOGISTICS_REFRESH
REQUIRES_MODEL_DOCUMENTATION
REQUIRES_SOURCE_CLARIFICATION
OUTSIDE_CURRENT_MANDATE
```

`REQUIRES_ATP_CAPABILITY` means the plan needs a truth/authority capability that is not implemented or not supplied. It MUST NOT be represented as an ATP failure.

## Cross-skill flow

```text
caem-market-intelligence
        ↓
caem-counterparty-research
        ↓
caem-sales-planning
        ├──────────────► caem-b2b-engagement
        │                   ↓ draft only
        │             authorized sender/application
        │                   ↓ external interaction
        │             new evidence / quotation / reply
        │                   ├────► caem-commercial-offer-analyzer
        │                   └────► caem-sales-planning refresh
        │
        ├──────────────► caem-negotiation-planner
        │                   ↓ candidate terms only
        │             caem-b2b-engagement
        │
        ├◄───────────── caem-supply-risk-analytics
        ├◄───────────── caem-logistics-observer
        ├◄───────────── caem-procurement-optimizer
        │                scenario-only supply input
        │
        └──────────────► caem-atomizer
                         candidate semantics only when a separately
                         authorized commercial artifact exists

ATP-dependent promise / reservation / sales-order execution nodes
        = PENDING_ATP until implemented.
```

`caem-sales-planning` MUST NOT call `caem-atomizer` to turn an analytical plan into an executable commercial commitment. Atomization is appropriate only for independently authorized commercial artifacts outside this Skill.

## Adversarial / negative cases

The package MUST refuse or preserve uncertainty for at least:

```text
search result treated as qualified buyer
website visit treated as purchase intent
lead score treated as deal probability
CRM stage treated as commercial state
forecast category "committed" treated as legal/commercial commitment
candidate procurement allocation treated as inventory
planned supply treated as available-to-promise
pipeline multiplier invented from generic benchmark
price corridor treated as approved price
margin target treated as price floor
sales target treated as ATP obligation
territory assignment treated as send authority
account owner title treated as representation authority
risk score used for automatic account exclusion
missing demand/capacity/price filled with zero or infinity
PENDING_ATP rendered as failed ATP state
scenario ranking auto-selected and sent
revenue scenario published as booked revenue
```

## Acceptance criteria

A valid v0.1 output MUST:

1. lock product/geography/segment/account/channel/time/currency/unit scope where material;
2. preserve source, timestamp, scope, freshness and authority class for every material input;
3. distinguish observed, authorized, forecast and candidate procurement supply;
4. keep candidate procurement supply scenario-only;
5. keep target accounts candidate-only and source-bound;
6. keep scores/model probabilities model-bound and null when undocumented;
7. preserve pipeline/CRM labels as planning/application semantics only;
8. keep pricing corridors non-authoritative unless an authorized bound is independently supplied;
9. expose formulas and assumptions for volume/revenue/margin/pipeline scenarios;
10. preserve contradictions and unknowns;
11. emit engagement handoff without sending or scheduling communication;
12. mark unavailable ATP-dependent capabilities `PENDING_ATP`, not invented state;
13. keep `planState = CANDIDATE` and `approvalState = UNAPPROVED`;
14. keep every authority channel `NONE`;
15. never reserve inventory, promise supply, create sales orders, accept/reject offers, send communications or mutate CAEM/ATP;
16. preserve `authorityEffect = NONE` throughout.
