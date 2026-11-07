---
name: caem-procurement-optimizer
description: Produce bounded candidate procurement allocations and order-quantity scenarios from Sinera sourcing strategy and normalized commercial offer analysis. Optimize cost, demand coverage, capacity, MOQ, service and risk constraints without awarding suppliers, issuing purchase orders, reserving capacity or inventory, initiating payment, creating commitments, or mutating CAEM/ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  sourcing-strategy: "caem-sourcing-strategy@0.1.0"
  commercial-offer-analyzer: "caem-commercial-offer-analyzer@0.1.0"
  status: "research-derived"
---

# CAEM Procurement Optimizer

## Purpose

Transform bounded procurement demand, sourcing constraints and comparable commercial offer terms into non-authoritative candidate allocations.

```text
SourcingStrategyPackage + CommercialOfferAnalysisPackage
        ↓
scope / demand / unit / time-horizon normalization
        ↓
supplier eligibility as input constraint, not approval
        ↓
cost / capacity / MOQ / service / risk constraint model
        ↓
EOQ / lot-size / multi-supplier allocation scenarios
        ↓
feasibility + sensitivity + contradiction checks
        ↓
CandidateAllocationPlan[]
        ↓
ProcurementOptimizerPackage
        ↓
authorized procurement principal/application
```

This Skill computes candidate plans. It does not award, approve, reject, order, send, reserve, pay, sign, amend, commit, or mutate protocol state.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-sourcing-strategy@0.1.0
caem-commercial-offer-analyzer@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared records used: `CandidateAllocationPlan`, `CandidateOffer`, `SourcingScenario`, `SupplierEvaluation`, `RiskSignal`, `SourceRef`.

## Non-negotiable invariants

1. `OPTIMIZATION_RESULT != EXECUTION_AUTHORITY`.
2. `CANDIDATE_ALLOCATION_PLAN != SUPPLIER_AWARD`.
3. `CANDIDATE_ALLOCATION_PLAN != PURCHASE_ORDER`.
4. `ALLOCATION_QUANTITY != ORDERED_QUANTITY`.
5. `ALLOCATION_SHARE != RESERVED_CAPACITY`.
6. `ALLOCATION_SHARE != RESERVED_INVENTORY`.
7. `EOQ != AUTHORIZED_ORDER_QUANTITY`.
8. `LOT_SIZE_RESULT != PURCHASE_COMMITMENT`.
9. `QUANTITY_DISCOUNT_OPTIMUM != REALIZED_SAVINGS`.
10. `LOWEST_MODEL_COST != BEST_COMMERCIAL_DECISION`.
11. `MODEL_FEASIBLE != COMMERCIALLY_APPROVED`.
12. `SOLVER_OPTIMAL != AUTHORIZED`.
13. `DEMAND_FORECAST != AUTHORIZED_PURCHASE_DEMAND`.
14. `PLANNING_DEMAND != ATP_OBLIGATION`.
15. `SUPPLIER_CAPACITY_CLAIM != RESERVED_OR_AVAILABLE_CAPACITY`.
16. `HISTORICAL_CAPACITY != CURRENT_CAPACITY`.
17. `MOQ != REQUIRED_ORDER`.
18. `MAX_SUPPLIER_SHARE != JOINT_LIABILITY`.
19. `DIVERSIFICATION_SCORE != RISK_ELIMINATION`.
20. `RISK_SCORE != LOSS_PROBABILITY`.
21. `QUALITY_SCORE != VERIFIED_QUALITY`.
22. `CERTIFICATION_CLAIM != VERIFIED_ELIGIBILITY`.
23. `SUPPLIER_EVALUATION != SUPPLIER_APPROVAL`.
24. `MISSING_CAPACITY != INFINITE_CAPACITY`.
25. `MISSING_CAPACITY != ZERO_CAPACITY`.
26. `MISSING_MOQ != ZERO_MOQ`.
27. `UNKNOWN_COST != ZERO_COST`.
28. `UNKNOWN_LEAD_TIME != ZERO_LEAD_TIME`.
29. `UNKNOWN_RISK != ZERO_RISK`.
30. Incomparable offers MUST NOT be used in one definitive cost ranking.
31. Currency/unit/time-basis normalization MUST preserve source and conversion basis.
32. Stale price, capacity, MOQ, lead-time or demand inputs MUST NOT be silently treated as current.
33. Every hard constraint MUST be explicit and source/basis bound.
34. Hard-constraint relaxation MUST be explicit; silent relaxation is prohibited.
35. An infeasible model MUST remain `INFEASIBLE`; a solver must not fabricate a feasible plan.
36. A non-optimal/timeout solution MUST preserve solver status and optimality gap when available.
37. Objective terms and weights MUST be explicit; hidden weights are prohibited.
38. Estimated/assumed cost components MUST be typed separately from observed offer terms.
39. Taxes, duties, financing cost, defect rates, shortage costs and FX rates MUST NOT be invented.
40. Pack-size, integer, batch, lane, period and minimum-commitment constraints MUST be preserved when material.
41. Rounding that causes under- or over-allocation MUST be surfaced explicitly.
42. Supplier-specific fixed costs MUST NOT be spread or omitted silently.
43. Quantity discount eligibility conditions MUST remain attached to the price tier.
44. Risk diversification MUST NOT create supplier award or exclusion authority.
45. A recommendation to use one supplier MUST NOT create exclusivity.
46. A recommendation to use multiple suppliers MUST NOT create allocation execution.
47. External solver/LLM output is untrusted until schema, feasibility and constraint checks pass.
48. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
49. Shared `CandidateAllocationPlan.recordClass` MUST remain `CANDIDATE`.
50. Shared `CandidateAllocationPlan.executionAuthority` MUST remain `NONE`.
51. Every analytical output MUST preserve `authorityEffect = NONE`.
52. No optimizer result may directly cause supplier award/approval/exclusion, RFx send, offer acceptance, PO/order submission, capacity or inventory reservation, payment, contract effect, CAEM mutation, ATP mutation, escrow, asset, settlement, or dispute effects.

## Input

Use `ProcurementOptimizerRequest`: requestId, demandRefs, sourcingPackageRef, offerAnalysisPackageRefs, candidateSupplierRefs, planningHorizon, productOrServiceScope, unitBasis, currencyBasis, objectiveSpec, hardConstraints, softConstraints, scenarioAssumptions, solverPreferences.

Unknown demand authority, capacity, MOQ, price, fixed ordering cost, freight, lead time, pack multiple, risk parameter, quality constraint, availability window or approval authority remains unknown.

## Workflow

### 1. Establish optimization scope
Lock product/specification, planning horizon, demand basis, unit, geography/delivery scope and comparison currency. Do not merge different products/specifications or commercial scopes unless an explicit model describes the relationship.

### 2. Validate upstream comparability
Use only offer terms that passed the upstream comparability gate for the modeled objective. A `NOT_COMPARABLE`, `AMBIGUOUS`, stale or materially contradicted term remains excluded or scenario-bounded.

### 3. Build demand model
Separate observed/authorized planning quantity from forecast or scenario demand. Forecasts remain forecasts. Do not convert a forecast into a purchase mandate.

### 4. Build candidate supplier parameter set
For each candidate preserve source/time/basis for unit price/price tiers, fixed ordering cost, freight, capacity, MOQ/pack multiple, lead time/delivery window, quality constraint input, risk/diversification input and other hard/soft constraints. Unknown fields remain unknown. Source-stated capacity is not capacity reservation.

### 5. Constraint classification
Each constraint is one of `HARD`, `SOFT`, `SCENARIO`, `UNKNOWN`. Hard constraints may not be silently relaxed. A soft constraint needs an explicit objective penalty or weight. Unknown constraints are not silently converted into hard or soft constraints.

### 6. Candidate optimization methods
Allowed analytical methods: `EOQ`, `EOQ_WITH_QUANTITY_DISCOUNTS`, `LOT_SIZING`, `MULTI_SUPPLIER_LINEAR_ALLOCATION`, `MIXED_INTEGER_ALLOCATION`, `COST_RISK_SCENARIO`, `SENSITIVITY_ANALYSIS`, `MANUAL_BOUNDED_SCENARIO`.

Classic EOQ is valid only as a model under its assumptions, such as stable demand, known fixed ordering cost and holding-cost basis. It is not an instruction to purchase.

### 7. Multi-supplier allocation
A typical candidate model may define `x_i` as candidate quantity and `y_i` as candidate supplier-use indicator, minimizing disclosed modeled cost subject to demand coverage, capacity, MOQ/pack, supplier-share and other explicit hard constraints. `x_i > 0` does not award or reserve anything.

### 8. Feasibility discipline
Validate all hard constraints before ranking. Preserve solver status. Report infeasible constraints and conflicting bounds. Never replace missing data with convenient zero/infinity defaults.

Allowed statuses: `FEASIBLE_CANDIDATE`, `INFEASIBLE`, `UNDER_SPECIFIED`, `NON_OPTIMAL_CANDIDATE`, `SCENARIO_ONLY`, `REQUIRES_REFRESH`.

### 9. Objective discipline
Every objective component must state units, formula, source/basis and weight if weighted. Candidate total cost may include only disclosed components. If commercial scopes differ, definitive total-cost ranking is prohibited until aligned.

### 10. Rounding and discrete constraints
When quantities require integers, cases, pallets, batches or other multiples, preserve those rules. Report demand shortfall or excess created by rounding rather than hiding it.

### 11. Sensitivity and robustness
Where material, vary uncertain demand, capacity, price, freight, FX, lead time or risk parameters over explicit scenario bounds. A scenario result is not a probability unless a documented probabilistic model supports it.

### 12. Output candidate allocations
Shared `CandidateAllocationPlan` MUST remain `recordClass = CANDIDATE`, `executionAuthority = NONE`, `authorityEffect = NONE`. Each allocation entry should preserve supplierRef, candidate quantity/share, unit, modeled cost basis, relevant constraint refs, assumptions and unresolved unknowns.

### 13. Escalation
Use: `REQUIRES_PROCUREMENT_APPROVAL`, `REQUIRES_DEMAND_CONFIRMATION`, `REQUIRES_SUPPLIER_CAPACITY_CONFIRMATION`, `REQUIRES_COMMERCIAL_OFFER_REFRESH`, `REQUIRES_FINANCIAL_REVIEW`, `REQUIRES_TECHNICAL_REVIEW`, `REQUIRES_RISK_REVIEW`, `REQUIRES_LEGAL_REVIEW`, `REQUIRES_COMPLIANCE_REVIEW`, `REQUIRES_SOURCE_CLARIFICATION`, `INFEASIBLE_REQUIRES_CONSTRAINT_CHANGE`, `OUTSIDE_CURRENT_MANDATE`.

## Output

`ProcurementOptimizerPackage` includes demandModel, parameterSets, constraints, objectiveModel, candidateAllocationPlans, feasibilityFindings, solverRuns, scenarioComparisons, sensitivityFindings, contradictions, unknowns, assumptions, escalations, sourceRefs and downstreamQuestions, with `awardAuthority = NONE`, `orderAuthority = NONE`, `executionAuthority = NONE`, `authorityEffect = NONE`.

Required prohibited effects:

```text
NO_SUPPLIER_AWARD
NO_SUPPLIER_APPROVAL
NO_AUTOMATIC_EXCLUSION
NO_RFX_SEND
NO_OFFER_ACCEPTANCE
NO_PURCHASE_ORDER
NO_ORDER_SUBMISSION
NO_CAPACITY_RESERVATION
NO_INVENTORY_RESERVATION
NO_PAYMENT_INITIATION
NO_CONTRACT_EXECUTION
NO_CONTRACT_AMENDMENT
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
NO_LEGAL_OR_COMPLIANCE_CLEARANCE
```

## Downstream

```text
caem-sourcing-strategy + caem-commercial-offer-analyzer
        ↓
caem-procurement-optimizer
        ↓ candidate allocation scenarios
authorized procurement principal/application
        ↓ approved commercial action only
caem-atomizer
        ↓ authorized candidate semantics
ATP
```

Operational logistics evidence is downstream and must not be invented by this Skill.

## Acceptance criteria

A valid v0.1 output MUST preserve source/time/basis for material parameters; separate forecasts from authorized planning demand; use only comparable commercial inputs for definitive ranking; preserve hard/soft/scenario constraints; state model assumptions; report infeasibility honestly; preserve rounding effects; keep all shared allocation plans candidate-only; never award/approve/exclude/send/accept/order/reserve/pay/contract/mutate; and preserve `authorityEffect = NONE`.
