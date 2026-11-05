---
name: caem-supply-risk-analytics
description: Analyze source-bound supply, supplier, concentration, operational and logistics risk signals into bounded indicators, exposure findings and scenarios without converting risk scores into probabilities, fraud/compliance findings, supplier exclusion, commercial decisions, or CAEM/ATP state changes.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  counterparty-research: "caem-counterparty-research@0.1.0"
  sourcing-strategy: "caem-sourcing-strategy@0.1.0"
  procurement-optimizer: "caem-procurement-optimizer@0.1.0"
  logistics-observer: "caem-logistics-observer@0.1.0"
  status: "research-derived"
---

# CAEM Supply Risk Analytics

## Purpose

Transform source-bound commercial and operational signals into non-authoritative risk analytics.

```text
RiskSignal[] + OperationalObservation[]
        +
counterparty / sourcing / procurement context
        ↓
scope + subject + time-horizon normalization
        ↓
signal provenance / staleness / contradiction checks
        ↓
risk taxonomy + indicator calculation
        ↓
concentration / dependency / exposure analysis
        ↓
scenario + sensitivity analysis
        ↓
RiskSignal[] + RiskIndicator[]
        ↓
SupplyRiskAnalyticsPackage
        ↓
authorized application / procurement principal / dispute-evidence workflow
```

This Skill analyzes risk. It does not prove future loss, fraud, insolvency, sanctions status, breach, legal non-compliance, supplier unfitness, commercial rejection, dispute outcome, or protocol state.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-counterparty-research@0.1.0
caem-sourcing-strategy@0.1.0
caem-procurement-optimizer@0.1.0
caem-logistics-observer@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared records used: `RiskSignal`, `OperationalObservation`, `CounterpartyProfile`, `SupplierEvaluation`, `CandidateAllocationPlan`, `SourceRef`.

## Non-negotiable invariants

1. `RISK_SIGNAL != FRAUD`.
2. `RISK_SIGNAL != DISPUTE_DECISION`.
3. `RISK_SIGNAL != LEGAL_OR_COMPLIANCE_FINDING`.
4. `RISK_SCORE != LOSS_PROBABILITY`.
5. `RISK_SCORE != DEFAULT_PROBABILITY`.
6. `RISK_SCORE != FAILURE_PROBABILITY`.
7. `SEVERITY != PROBABILITY`.
8. `HIGH_RISK != AUTOMATIC_EXCLUSION`.
9. `CRITICAL_RISK != AUTOMATIC_TERMINATION`.
10. `RISK_RANKING != SUPPLIER_AWARD`.
11. `RISK_RANKING != SUPPLIER_REJECTION`.
12. `NEGATIVE_MEDIA_SIGNAL != MISCONDUCT`.
13. `SANCTIONS_SIGNAL != SANCTIONS_HIT`.
14. `COMPLIANCE_SIGNAL != COMPLIANCE_VIOLATION`.
15. `CREDIT_SIGNAL != INSOLVENCY`.
16. `FINANCIAL_RATIO != SOLVENCY_CONCLUSION`.
17. `COUNTRY_RISK != ENTITY_RISK`.
18. `GEOPOLITICAL_SIGNAL != TRADE_PROHIBITION`.
19. `CYBER_SIGNAL != SECURITY_BREACH`.
20. `QUALITY_SIGNAL != PRODUCT_NONCONFORMITY`.
21. `DELAY_SIGNAL != BREACH`.
22. `DAMAGE_REPORTED != LIABILITY`.
23. `LOGISTICS_EXCEPTION != DISPUTE`.
24. `OPERATIONAL_OBSERVATION != VERIFIED_SUPPLIER_PERFORMANCE`.
25. `DELIVERY_HISTORY != FUTURE_DELIVERY`.
26. `HISTORICAL_DISRUPTION != FUTURE_DISRUPTION`.
27. `SINGLE_SOURCE != SUPPLIER_FAILURE`.
28. `CONCENTRATION != DISRUPTION`.
29. `CONCENTRATION_SCORE != LOSS_MAGNITUDE`.
30. `EXPOSURE_VALUE != EXPECTED_LOSS`.
31. `SCENARIO_LOSS != EXPECTED_LOSS`.
32. `STRESS_SCENARIO != FORECAST`.
33. `SENSITIVITY_RESULT != PROBABILITY`.
34. `CORRELATION != CAUSATION`.
35. `ANOMALY_SCORE != FRAUD`.
36. `MODEL_OUTPUT != VERIFIED_FACT`.
37. Any probability value MUST identify an explicit probabilistic model or source-stated probability basis.
38. Missing probability MUST NOT be filled from a risk score.
39. Unknown inputs MUST remain unknown; they MUST NOT default to benign, adverse, zero, median or historical values without an explicit scenario assumption.
40. Hidden weights are prohibited.
41. Hidden thresholds are prohibited.
42. Weight or threshold changes MUST be versioned or explicitly recorded.
43. Aggregation MUST preserve category-level basis and missing-data treatment.
44. A composite score MUST NOT hide a material contradiction in an underlying signal.
45. Stale risk inputs MUST NOT be silently treated as current.
46. Duplicate source-controlled claims MUST NOT be treated as independent corroboration.
47. Multiple observations from one upstream system MUST retain source dependence when relevant.
48. Concentration analysis MUST state denominator, scope, time basis and entity/grouping logic.
49. Geographic concentration MUST preserve the geography granularity actually supported by source data.
50. N-tier dependency MUST remain unknown unless supported by supplier-of-supplier evidence.
51. Scenario parameters MUST be explicit and separated from observations.
52. Scenario severity labels MUST NOT imply calibrated probability.
53. Mitigation ideas are candidates only; they MUST NOT create orders, supplier awards, cancellations, reservations, payments or contract changes.
54. Shared `RiskSignal.recordClass` MUST remain `OBSERVATION` or `SCORE`.
55. Shared `RiskSignal.authorityEffect` MUST remain `NONE`.
56. Shared `OperationalObservation.recordClass` MUST remain `OBSERVATION`.
57. Shared `OperationalObservation.atomEffect` MUST remain `NONE`.
58. Every output MUST preserve `authorityEffect = NONE`.
59. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
60. No risk output may directly cause supplier award/approval/exclusion/blacklist, offer acceptance/rejection, PO/order action, contract termination/amendment, payment, escrow, asset, settlement, dispute/resolution decision, CAEM mutation, ATP mutation or lifecycle transition.

## Risk taxonomy

Allowed analytical categories include:

```text
FINANCIAL
OPERATIONAL
LOGISTICS
QUALITY
CONCENTRATION
GEOGRAPHIC
GEOPOLITICAL
MARKET
CYBER
COMPLIANCE_SIGNAL
REPUTATIONAL_SIGNAL
N_TIER_DEPENDENCY
OTHER
UNKNOWN
```

`COMPLIANCE_SIGNAL` and `REPUTATIONAL_SIGNAL` are intentionally named as signals. This Skill does not perform legal, regulatory, sanctions, KYC/AML, fraud, product-safety or statutory compliance determinations.

## Input

Use `SupplyRiskAnalyticsRequest`:

```text
requestId
assessmentScope
subjectRefs[]
riskSignalRefs[]
operationalObservationRefs[]
contextPackageRefs[]
timeHorizon
riskDimensions[]
scoringProfile?
concentrationProfile?
scenarioDefinitions[]
sourceRefs[]
authorityEffect = NONE
```

Unknown subject identity, exposure, allocation, capacity, ownership, location, probability, financial condition, legal/compliance status, supplier-of-supplier relationship or current operational state remains unknown.

## Workflow

### 1. Establish assessment scope
Lock subject, category/product/service scope, geography, time horizon, commercial exposure basis and intended use. Do not merge unrelated suppliers, products, facilities, legal entities, lanes or time horizons without an explicit aggregation model.

### 2. Validate source lineage
Preserve sourceRefs, source control, observation time, validity time, confidence, unknowns and assumptions. Treat downstream copies of one source as dependent evidence unless independent provenance exists.

### 3. Normalize risk signals
Use shared `RiskSignal` without changing authority semantics:
`recordClass = OBSERVATION | SCORE`; `severity = LOW | MEDIUM | HIGH | CRITICAL | UNKNOWN`; `authorityEffect = NONE`.
Severity is an analytical classification, not a probability or execution instruction.

### 4. Incorporate operational observations
`OperationalObservation` records may support delay, exception, quantity-conflict, damage-report or other operational indicators. They remain `recordClass = OBSERVATION`, `atomEffect = NONE`, `authorityEffect = NONE`. A carrier/WMS report is not supplier performance truth by itself.

### 5. Risk scoring discipline
A scoring profile MUST explicitly define indicator/category, inputs, transformation formula, scale, direction, weight, missing-data rule, thresholds and version. Do not import default weights from research material as normative Sinera weights. Preserve all component scores and basis. Do not convert score to probability.

### 6. Concentration and dependency analysis
Allowed analyses include supplier share, facility share, country/region share, lane share, single-source share, critical-component dependency and candidate N-tier dependency. Every metric MUST state numerator, denominator, unit, scope, time basis, grouping/entity logic, sourceRefs and unknowns. High concentration is exposure, not proof of disruption.

### 7. Exposure analysis
Exposure may include bounded purchase volume, candidate allocation share, modeled spend, operational quantity or other explicitly sourced measures. `CandidateAllocationPlan` remains candidate-only; candidate allocation is not actual commercial exposure without a separate actual/authorized source.

### 8. Trend and anomaly analysis
Historical trend/count/rate/anomaly calculations must state observation window and source completeness assumptions. Missing periods MUST NOT be interpreted as zero events.

### 9. Probability discipline
A numeric probability is allowed only if `probabilityInterpretation = MODEL_DERIVED_ESTIMATE | SOURCE_STATED_ESTIMATE`, `probabilityBasisRefs[]` is non-empty, model/source scope and time horizon are documented, and calibration status is explicit or unknown. Otherwise use `NOT_A_PROBABILITY`.

### 10. Scenario analysis
Allowed scenario types:
`SUPPLIER_OUTAGE_SCENARIO`, `CAPACITY_REDUCTION_SCENARIO`, `LEAD_TIME_SHOCK_SCENARIO`, `LANE_DISRUPTION_SCENARIO`, `PRICE_SHOCK_SCENARIO`, `DEMAND_SHOCK_SCENARIO`, `QUALITY_HOLD_SCENARIO`, `REGIONAL_DISRUPTION_SCENARIO`, `MANUAL_BOUNDED_SCENARIO`.
Scenario parameters are assumptions. Scenario losses, delays, shortfalls or coverage gaps are conditional model outputs, not forecasts or expected values unless separately probability-weighted with an explicit model.

### 11. Contradiction handling
Surface conflicts; do not average away material contradictions.

### 12. Candidate mitigation analysis
Allowed outputs are non-binding questions/options such as alternate-source investigation, inventory-policy review, capacity confirmation, data refresh, inspection review, lane alternatives or specialist escalation. These are candidates only.

### 13. Escalation
Use explicit labels:
`REQUIRES_SOURCE_REFRESH`, `REQUIRES_COUNTERPARTY_RESEARCH`, `REQUIRES_SUPPLIER_CAPACITY_CONFIRMATION`, `REQUIRES_LOGISTICS_RECONCILIATION`, `REQUIRES_FINANCIAL_REVIEW`, `REQUIRES_TECHNICAL_REVIEW`, `REQUIRES_CYBER_REVIEW`, `REQUIRES_LEGAL_REVIEW`, `REQUIRES_COMPLIANCE_REVIEW`, `REQUIRES_SANCTIONS_SPECIALIST`, `REQUIRES_RISK_MODEL_REVIEW`, `REQUIRES_PROCUREMENT_APPROVAL`, `ESCALATE_TO_DISPUTE_ASSURANCE`, `OUTSIDE_CURRENT_MANDATE`.

## Output

Default output is `SupplyRiskAnalyticsPackage` with:
`riskSignals[]`, `riskIndicators[]`, `concentrationFindings[]`, `exposureFindings[]`, `trendFindings[]`, `scenarioFindings[]`, `mitigationCandidates[]`, contradictions/unknowns/assumptions/escalations/sourceRefs/downstreamQuestions, and:

```text
exclusionAuthority = NONE
complianceAuthority = NONE
disputeAuthority = NONE
stateMutationAuthority = NONE
authorityEffect = NONE
```

Required prohibited effects:

```text
NO_SUPPLIER_AWARD
NO_SUPPLIER_APPROVAL
NO_AUTOMATIC_EXCLUSION
NO_BLACKLIST
NO_FRAUD_DETERMINATION
NO_SANCTIONS_DETERMINATION
NO_LEGAL_OR_COMPLIANCE_CLEARANCE
NO_OFFER_ACCEPTANCE
NO_OFFER_REJECTION
NO_CONTRACT_TERMINATION
NO_CONTRACT_AMENDMENT
NO_PURCHASE_ORDER
NO_ORDER_SUBMISSION
NO_ORDER_CANCELLATION
NO_PAYMENT_INITIATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
NO_RESOLUTION_DECISION
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_LIFECYCLE_TRANSITION
NO_RISK_OF_LOSS_CONCLUSION
NO_PROBABILITY_ASSERTION_WITHOUT_MODEL
```

## Downstream

```text
counterparty / sourcing / procurement / logistics evidence
        ↓
caem-supply-risk-analytics
        ├──► authorized procurement / risk application
        └──► caem-dispute-assurance (evidence only when relevant)
```

Risk analytics remains advisory/analytical. A downstream principal must independently hold authority for any commercial action, and ATP must validate any resulting protocol action in its own truth domain.

## Acceptance criteria

A valid v0.1 output MUST preserve provenance/time basis; distinguish observation, score, scenario and probability semantics; make weights/thresholds explicit; preserve unknowns/contradictions; state concentration denominators and scenario assumptions; keep risk score separate from loss/default/failure probability; preserve shared RiskSignal and OperationalObservation authority guards; never auto-exclude/blacklist/award/terminate/order/pay/settle/decide disputes; and preserve `authorityEffect = NONE`.
