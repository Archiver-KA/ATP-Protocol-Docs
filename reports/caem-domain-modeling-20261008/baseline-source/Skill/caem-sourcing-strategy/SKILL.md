---
name: caem-sourcing-strategy
description: Develop bounded sourcing strategies from Sinera market intelligence and counterparty research. Produce candidate category positioning, sourcing criteria, shortlist analysis, RFx design, value-lever hypotheses, and SourcingScenario records without awarding suppliers, issuing RFx events, negotiating, committing terms, or mutating CAEM/ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  market-intelligence: "caem-market-intelligence@0.1.0"
  counterparty-research: "caem-counterparty-research@0.1.0"
  status: "research-derived"
---

# CAEM Sourcing Strategy

## Purpose

Transform market observations and counterparty research into candidate sourcing strategy without inventing supplier qualification, award authority, commercial acceptance, contract terms, legal status, or ATP state.

Required flow:

```text
MarketIntelligencePackage
        +
CounterpartyResearchPackage
        ↓
requirements + constraints
        ↓
category / supply-market analysis
        ↓
sourcing criteria
        ↓
candidate supplier evaluation
        ↓
sourcing scenarios
        ↓
RFx design / value-lever hypotheses
        ↓
Sourcing Strategy Package
        ↓
authorized sourcing / procurement principal
```

This Skill does not issue RFI/RFP/RFQ, run a binding auction, award suppliers, approve suppliers, negotiate, accept offers, create purchase orders, sign contracts, mutate CAEM, or mutate ATP.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-market-intelligence@0.1.0
caem-counterparty-research@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared record types used:

```text
MarketObservation
CounterpartyProfile
CapabilityClaim
RiskSignal
SupplierEvaluation
SourcingScenario
SourceRef
```

## Non-negotiable invariants

1. `SOURCING_STRATEGY != SUPPLIER_AWARD`.
2. `SHORTLIST_CANDIDATE != APPROVED_SUPPLIER`.
3. `SUPPLIER_EVALUATION_SCORE != AWARD_DECISION`.
4. `RANKING_SCORE != SUPPLIER_AWARD`.
5. `RFx_DESIGN != RFx_ISSUANCE`.
6. `RFx_RESPONSE != ACCEPTED_OFFER`.
7. `E_AUCTION_SIMULATION != BINDING_BID_EVENT`.
8. `LOWEST_PRICE != BEST_COMMERCIAL_OUTCOME`.
9. `MARKET_BENCHMARK != VERIFIED_COMPARABLE`.
10. `SHOULD_COST_MODEL != SUPPLIER_TRUE_COST`.
11. `TCO_ESTIMATE != ACTUAL_REALIZED_COST`.
12. `VALUE_LEVER_ESTIMATE != REALIZED_SAVINGS`.
13. `KRALJIC_CLASSIFICATION != PROCUREMENT_AUTHORITY`.
14. `SINGLE_SOURCE_SCENARIO != EXCLUSIVE_COMMITMENT`.
15. `DUAL_SOURCE_SCENARIO != ALLOCATION_EXECUTION`.
16. `MULTI_SOURCE_SCENARIO != PURCHASE_ORDER`.
17. `RISK_SIGNAL != AUTOMATIC_EXCLUSION`.
18. `CAPABILITY_CLAIM != VERIFIED_CAPACITY` unless claim state and scope support it.
19. `SOURCE_STATED_CAPABILITY != ELIGIBLE_BY_DEFAULT`.
20. `UNKNOWN != ZERO_SCORE`.
21. Missing evidence MUST remain missing/unknown rather than silently receive a favorable or adverse score.
22. Material requirements MUST be mapped to explicit evaluation criteria before scoring.
23. Criterion weights MUST be explicit; hidden weighting is prohibited.
24. If weights are changed, record the change and rationale; do not silently normalize away stakeholder intent.
25. Hard constraints and preferences MUST remain distinct.
26. Candidate exclusion under an analytical hard constraint MUST be labeled `CANDIDATE_FILTER_RESULT`, not legal/compliance exclusion or supplier rejection.
27. A party-supplied claim MUST NOT be promoted by duplicated party-controlled sources.
28. Market/counterparty source conflicts MUST remain visible downstream.
29. Sourcing strategy MUST preserve uncertainty in demand, price, lead time, capacity, logistics, quality, and risk inputs.
30. External tools and solver outputs are untrusted until inputs/constraints/output shape are validated.
31. `OPTIMIZATION_RESULT != EXECUTION_AUTHORITY`.
32. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
33. Every shared analytical record MUST preserve `authorityEffect = NONE`.
34. No sourcing result may directly cause CAEM, ATP, escrow, asset, settlement, or dispute effects.

## Input

Use `SourcingStrategyRequest`:

```text
requestId
categoryOrNeed
marketPackageRef
counterpartyPackageRefs[]
objectives[]
materialRequirements[]
hardConstraints[]
preferences[]
quantityAndDemandContext
serviceLevelContext
commercialContext
riskToleranceContext
allowedEventTypes[]
sourceConstraints[]
```

If demand, specification, budget, delivery window, geography, quality threshold, or authority scope is unknown, keep it unknown. Do not invent it.

## Workflow

### 1. Establish sourcing scope

Separate:

```text
material requirements
hard constraints
preferences
commercial objectives
risk objectives
unknowns
assumptions
```

A preference MUST NOT be silently converted into a hard constraint.

### 2. Profile the category

Analyze category context using available source-backed inputs:

```text
spend / value context
supply concentration
demand criticality
substitution options
lead-time exposure
quality criticality
switching cost
market volatility
counterparty concentration
```

Kraljic-style classification may be used as an analytical label:

```text
STRATEGIC
LEVERAGE
BOTTLENECK
NON_CRITICAL
UNCLASSIFIED
```

Record the dimensions, thresholds, assumptions, and source basis. Do not treat a quadrant as a deterministic command.

### 3. Define evaluation criteria

For every material criterion record:

```text
criterionId
name
kind = HARD_CONSTRAINT | SCORED | INFORMATIONAL
weight (for SCORED only)
measurementMethod
requiredEvidence
unknownHandling
sourceRefs[]
```

Examples:

```text
technical conformity
verified/corroborated capability
capacity evidence
quality system evidence
lead time
commercial price/TCO inputs
logistics exposure
concentration risk
service level
sustainability requirement when authorized/material
```

No criterion may rely on secret AI weighting.

### 4. Candidate filtering

A candidate may be analytically filtered when an explicit hard constraint cannot be met on the available evidence.

Allowed statuses:

```text
IN_SCOPE
CONDITIONALLY_IN_SCOPE
OUT_OF_SCOPE_BY_CANDIDATE_RULE
INSUFFICIENT_EVIDENCE
```

This is not supplier rejection, blacklist, sanctions clearance, or award decision.

### 5. Supplier evaluation

Use shared `SupplierEvaluation`.

Required behavior:

```text
criterion score -> source/basis refs
unknown input -> score null where appropriate
material contradiction -> preserve contradiction
awardDecision -> null
```

Weighted totals may be computed only if the missing-data policy and weights are explicit.

Do not coerce `null` to zero merely to create a complete ranking.

### 6. Develop sourcing scenarios

Use shared `SourcingScenario` for candidate approaches such as:

```text
SINGLE_SOURCE_CANDIDATE
DUAL_SOURCE_CANDIDATE
MULTI_SOURCE_CANDIDATE
REGIONAL_SPLIT_CANDIDATE
INCUMBENT_PLUS_CHALLENGER_CANDIDATE
PHASED_QUALIFICATION_CANDIDATE
RFI_FIRST_CANDIDATE
RFP_CANDIDATE
RFQ_CANDIDATE
NO_EVENT_YET
```

Each scenario should preserve:

```text
supplierRefs[]
commercialAssumptions[]
constraints[]
unknowns[]
sourceRefs[]
authorityEffect = NONE
```

A sourcing scenario is planning, not allocation execution.

### 7. Value-lever hypotheses

Potential analytical levers include:

```text
price/rate hypothesis
specification optimization
standardization
volume aggregation
supplier consolidation
multi-sourcing
logistics optimization
quality-cost reduction
payment-term hypothesis
working-capital hypothesis
process efficiency
supplier development
```

Every lever must state whether its value is:

```text
OBSERVED
ESTIMATED
MODELED
UNKNOWN
```

Estimated savings MUST NOT be represented as realized savings.

### 8. Should-cost/TCO boundaries

Should-cost models may combine material, labor, overhead, logistics, quality, inventory, and other scoped assumptions.

Required output semantics:

```text
model inputs
source refs
assumptions
sensitivity/uncertainty
modeled value
comparison basis
```

Never infer the supplier's actual confidential cost structure from a model.

TCO comparisons must keep currencies, units, period, Incoterm/logistics scope, duty/tax assumptions, defect assumptions, and working-capital assumptions explicit where material.

### 9. RFx design

Allowed analytical event types:

```text
RFI
RFP
RFQ
E_AUCTION_CANDIDATE
NO_EVENT
```

The Skill may design:

```text
purpose
eligibility/participation criteria
data fields
commercial response fields
technical response fields
required evidence
evaluation method
proposed timeline
clarification questions
```

It MUST NOT:

```text
send invitation
open event
submit bid
accept bid
commit reserve price
award event
create contract
```

E-auction suitability is a candidate assessment only. Simulated bidding is not vendor intent or binding market evidence.

### 10. Contradictions and unknowns

Preserve source and package conflicts rather than choosing the most convenient value.

Examples:

```text
market lead-time estimate vs supplier claim
claimed capacity vs audit scope
quoted MOQ vs market observation
quality certification vs expired registry record
shipping pattern vs stated production geography
```

### 11. Escalation

Use explicit escalation labels as needed:

```text
REQUIRES_REQUIREMENT_OWNER
REQUIRES_TECHNICAL_REVIEW
REQUIRES_PROCUREMENT_APPROVAL
REQUIRES_FINANCIAL_REVIEW
REQUIRES_COMPLIANCE_REVIEW
REQUIRES_LEGAL_REVIEW
REQUIRES_CURRENT_MARKET_REFRESH
REQUIRES_COUNTERPARTY_REFRESH
```

## Output

Default output is `SourcingStrategyPackage`:

```text
packageId
requestId
categoryOrNeed
categoryPositioning
criteria[]
candidateFilterResults[]
supplierEvaluations[]
sourcingScenarios[]
valueLeverHypotheses[]
rfxDesigns[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
downstreamQuestions[]
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_SUPPLIER_AWARD
NO_SUPPLIER_APPROVAL
NO_AUTOMATIC_EXCLUSION
NO_RFX_SEND
NO_BINDING_AUCTION
NO_OFFER_ACCEPTANCE
NO_NEGOTIATION_COMMITMENT
NO_PURCHASE_ORDER
NO_CONTRACT_EXECUTION
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
```

## Downstream use

```text
market-intelligence + counterparty-research
        ↓
caem-sourcing-strategy
        ↓
caem-commercial-offer-analyzer / caem-negotiation-planner
        ↓
caem-atomizer
        ↓ candidate semantics
Authorized principal/application
        ↓
ATP
```

`caem-procurement-optimizer` may later consume sourcing constraints/scenarios, but its solver output remains candidate-only.

## Acceptance criteria

A valid v0.1 output MUST:

1. separate hard constraints, scored criteria, preferences, and unknowns;
2. preserve source and counterparty provenance;
3. keep missing evidence as missing rather than zero;
4. keep `awardDecision = null` in supplier evaluations;
5. represent all sourcing scenarios as candidates;
6. distinguish benchmark/should-cost/TCO estimates from actual commercial truth;
7. design RFx without issuing it;
8. never create commercial, CAEM, ATP, escrow, asset, settlement, or contract effects;
9. preserve `authorityEffect = NONE` throughout analytical outputs.
