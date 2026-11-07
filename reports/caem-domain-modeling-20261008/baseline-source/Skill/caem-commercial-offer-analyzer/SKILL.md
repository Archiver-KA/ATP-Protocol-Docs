---
name: caem-commercial-offer-analyzer
description: Normalize and compare commercial quotations, proposals, proforma invoices, counter-offers, and revised offers against Sinera sourcing and negotiation context. Produce term-level provenance, deviations, comparability analysis, and bounded TCO estimates without accepting/rejecting offers, approving terms, creating commitments, or mutating CAEM/ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  sourcing-strategy: "caem-sourcing-strategy@0.1.0"
  negotiation-planner: "caem-negotiation-planner@0.1.0"
  status: "research-derived"
---

# CAEM Commercial Offer Analyzer

## Purpose

Transform commercial offer artifacts into source-bound candidate semantics and term-level comparisons without creating commercial authority.

```text
quotation / proposal / PI / counter-offer / revised offer
        +
SourcingStrategyPackage / NegotiationPlannerPackage
        ↓
source preservation + artifact classification
        ↓
term extraction and normalization
        ↓
material-term matrix
        ↓
comparability / deviation / arithmetic checks
        ↓
bounded TCO / scenario analysis
        ↓
CommercialOfferAnalysisPackage
        ↓
authorized commercial principal/application
```

This Skill analyzes. It does not accept, reject, approve, send, countersign, order, pay, bind, amend, award, or mutate protocol state.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-sourcing-strategy@0.1.0
caem-negotiation-planner@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared records used: `CandidateOffer`, `NegotiationPlan`, `SourcingScenario`, `SupplierEvaluation`, `MarketObservation`, `SourceRef`.

## Non-negotiable invariants

1. `OFFER_ARTIFACT != VERIFIED_COUNTERPARTY_AUTHORITY`.
2. `PARSED_OFFER != APPROVED_OFFER`.
3. `PARSED_TERM != APPROVED_TERM`.
4. `COMMERCIAL_OFFER_ANALYSIS != OFFER_ACCEPTANCE`.
5. `COMMERCIAL_OFFER_ANALYSIS != OFFER_REJECTION`.
6. `QUOTE != CONTRACT`.
7. `PROFORMA_INVOICE != ACCEPTED_CONTRACT`.
8. `PROFORMA_INVOICE != PAYMENT_AUTHORITY`.
9. `QUOTE != COMMERCIAL_INVOICE`.
10. `DOCUMENT_TOTAL != VERIFIED_CALCULATION` until arithmetic is checked.
11. `UNIT_PRICE != COMPARABLE_PRICE` until currency, unit, quantity basis, included costs, and commercial scope are aligned.
12. `LOWEST_UNIT_PRICE != LOWEST_TCO`.
13. `QUOTED_PRICE != TOTAL_LANDED_COST`.
14. `TCO_ESTIMATE != ACTUAL_REALIZED_COST`.
15. `SAVINGS_ESTIMATE != REALIZED_SAVINGS`.
16. `FX_CONVERTED_VALUE != ORIGINAL_QUOTED_VALUE`.
17. FX rate, source, timestamp, and conversion direction MUST be preserved when conversion is used.
18. `MARKET_BENCHMARK != VERIFIED_COMPARABLE`.
19. `INCOTERM_LABEL != COMPLETE_DELIVERY_OBLIGATION`.
20. Incoterm code, named place, version/rule source, and any explicit override MUST remain separate when available.
21. `DELIVERY_DATE_TEXT != GUARANTEED_DELIVERY` unless the source explicitly establishes that meaning.
22. `LEAD_TIME != TRANSIT_TIME` unless the source explicitly equates them.
23. `MOQ != ORDER_QUANTITY`.
24. `ORDER_QUANTITY != DELIVERED_QUANTITY`.
25. Preserve `ordered != despatched != received != accepted` when these concepts appear.
26. `PAYMENT_TERM_LABEL != VERIFIED_PAYMENT_EVENT`.
27. `BANK_DETAILS != VERIFIED_BENEFICIARY_AUTHORITY`.
28. `WARRANTY_TEXT != VERIFIED_REMEDY_ENTITLEMENT` without scoped governing terms/authority.
29. `QUALITY_CLAIM != ACCEPTANCE_CRITERIA` unless expressly incorporated.
30. `CERTIFICATION_CLAIM != VERIFIED_CERTIFICATION`.
31. `MISSING_TERM != ZERO_VALUE`.
32. `OMITTED_TERM != WAIVED_TERM`.
33. `AMBIGUOUS_TERM != FAVORABLE_TERM`.
34. A material source conflict MUST remain visible; do not average or choose silently.
35. One favorable term MUST NOT hide an adverse material deviation elsewhere.
36. Discount, rebate, free freight, credit, tooling, sample, and bonus terms MUST preserve conditions and eligibility.
37. Any derived arithmetic MUST identify operands, formula, currency/unit basis, and source refs.
38. Any TCO model MUST identify included/excluded cost components and unknowns.
39. Taxes, duties, customs, legal title, statutory compliance, product safety, and legal risk-of-loss MUST remain external unless supplied by an authorized source and scoped for analysis.
40. A legal or compliance conclusion MUST NOT be inferred from an offer document alone.
41. Vendor identity and signer/action authority are external verification questions unless already established by source-bound context.
42. Shared `CandidateOffer.recordClass` MUST remain `CANDIDATE`.
43. Shared `CandidateOffer.approvalState` MUST remain `UNAPPROVED`.
44. Every analytical output MUST preserve `authorityEffect = NONE`.
45. No analysis result may directly cause offer acceptance/rejection, RFx award, PO creation, contract execution/amendment, CAEM mutation, ATP mutation, escrow action, asset action, settlement action, or dispute decision.

## Input

Use `CommercialOfferAnalysisRequest`:

```text
requestId
counterpartyRef
offerArtifactRefs[]
sourcingPackageRef?
negotiationPackageRef?
baselineOfferRefs[]
comparisonObjectives[]
materialTermRequirements[]
normalizationContext
marketContextRefs[]
fxContextRefs[]
allowedDerivations[]
```

Unknown currency basis, unit basis, quantity break, named place, validity, tax/duty scope, delivery semantics, warranty scope, payment trigger, or authority remains unknown.

## Workflow

### 1. Preserve and classify source artifacts

For each artifact preserve source ref, file/message identity, issuer as stated, recipient as stated, artifact date, stated validity, revision/reference number, and artifact type.

Allowed analytical artifact types:

```text
QUOTATION
PROPOSAL
PROFORMA_INVOICE
COUNTER_OFFER
REVISED_OFFER
PRICE_LIST
COMMERCIAL_TERM_SHEET
OTHER_COMMERCIAL_ARTIFACT
UNKNOWN
```

Classification is analytical only and does not determine legal effect.

### 2. Extract material terms independently

Use `OfferTerm` dimensions such as:

```text
PARTY_IDENTITY
PRODUCT_OR_SERVICE
SPECIFICATION
QUANTITY
UNIT
UNIT_PRICE
CURRENCY
DISCOUNT
SURCHARGE
TOTAL_PRICE
MOQ
PRICE_BREAK
PAYMENT_TERMS
PAYMENT_TRIGGER
DELIVERY_TERM
INCOTERM_CODE
NAMED_PLACE
LEAD_TIME
DELIVERY_DATE
TRANSIT_TIME
PACKAGING
FREIGHT
INSURANCE
DUTY_TAX_SCOPE
QUALITY
INSPECTION
ACCEPTANCE
WARRANTY
REMEDY
VALIDITY
RENEWAL
EXCLUSIVITY
MINIMUM_COMMITMENT
SERVICE_LEVEL
IP
CONFIDENTIALITY
DATA_RIGHTS
LIABILITY
INDEMNITY
TERMINATION
DISPUTE
GOVERNING_LAW
OTHER
```

Do not collapse multiple material terms into a single prose score.

### 3. Normalize only when basis is explicit

Allowed normalization examples:

```text
currency conversion with source/time
unit conversion with exact factor
per-unit arithmetic from stated quantity/total
price-break table normalization
date/time normalization without changing semantics
```

Every normalized value must preserve raw value and transformation basis.

### 4. Validate arithmetic

Recompute where inputs are present:

```text
line quantity × unit price
line subtotal
stated discount/surcharge
subtotal + adjustments
stated grand total
```

Mismatch is `ARITHMETIC_CONTRADICTION`, not fraud.

### 5. Build comparison matrix

Compare against authorized/bounded sourcing requirements, negotiation constraints, baseline offers, or user-provided comparison objectives.

Allowed statuses:

```text
ALIGNED
BETTER_ON_STATED_DIMENSION
WORSE_ON_STATED_DIMENSION
MATERIAL_DEVIATION
MISSING
AMBIGUOUS
CONTRADICTED
NOT_COMPARABLE
NOT_APPLICABLE
```

A status is term-level analysis, not acceptance/rejection.

### 6. Comparability gate

Before price/TCO ranking, verify comparability on material dimensions including currency, unit, quantity break, product/spec, delivery scope, freight/insurance, named place, payment timing, quality/inspection, warranty/remedy, validity, and other material terms.

If not aligned, emit `NOT_COMPARABLE` or a scenario-bounded comparison rather than a definitive ranking.

### 7. TCO / scenario analysis

TCO is optional and candidate-only. Each model must state:

```text
base quoted amount
included cost components
excluded cost components
assumed components
unknown components
currency and FX basis
quantity/time horizon
formula
sensitivity or scenario bounds where material
```

Do not invent customs, taxes, defect rates, financing rates, logistics costs, or FX rates.

### 8. Identify material deviations

Material deviations include changes to product/specification, quantity, price, counterparty, delivery deadline/location, payment terms, settlement asset, refund beneficiary, acceptance/inspection, warranty/remedies, exclusivity/minimum commitment, liability, dispute, and other scoped material terms.

A deviation is not automatically adverse, breach, rejection, or contract amendment.

### 9. Offer lineage

When revisions exist, preserve lineage:

```text
source offer
revised offer
term-by-term changed/unchanged/removed/added
revision timestamp/ref
```

Removed terms remain `REMOVED_FROM_REVISION`, not silently forgotten or treated as waived.

### 10. Authority and communication boundary

The analyzer may flag `REQUIRES_AUTHORITY_VERIFICATION` if issuer/signer authority is material and unverified.

It MUST NOT send, accept, reject, approve, sign, countersign, issue PO, initiate payment, or invoke protocol state.

### 11. Escalation

Use explicit escalation labels as needed:

```text
REQUIRES_COMMERCIAL_APPROVAL
REQUIRES_AUTHORITY_VERIFICATION
REQUIRES_FINANCIAL_REVIEW
REQUIRES_TECHNICAL_REVIEW
REQUIRES_LEGAL_REVIEW
REQUIRES_COMPLIANCE_REVIEW
REQUIRES_CURRENT_MARKET_REFRESH
REQUIRES_FX_REFRESH
REQUIRES_SOURCE_CLARIFICATION
OUTSIDE_CURRENT_MANDATE
```

## Output

Default output is `CommercialOfferAnalysisPackage`:

```text
packageId
requestId
counterpartyRef
offerArtifacts[]
candidateOffers[]
offerTerms[]
termComparisons[]
arithmeticChecks[]
comparabilityFindings[]
tcoScenarios[]
offerLineage[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
downstreamQuestions[]
acceptanceAuthority = NONE
rejectionAuthority = NONE
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_OFFER_ACCEPTANCE
NO_OFFER_REJECTION
NO_OFFER_SEND
NO_COUNTERSIGN
NO_SUPPLIER_AWARD
NO_PURCHASE_ORDER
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
caem-sourcing-strategy + caem-negotiation-planner
        ↓
caem-commercial-offer-analyzer
        ↓ normalized candidate terms / deviations
caem-atomizer
        ↓ candidate semantics only
Authorized principal/application
        ↓
ATP
```

A real accepted/rejected offer decision must come from an authorized principal/application outside this Skill.

## Acceptance criteria

A valid v0.1 output MUST preserve source lineage; extract material terms independently; preserve raw and normalized values; mark missing/ambiguous terms explicitly; gate comparisons on comparability; verify arithmetic without inventing inputs; keep TCO assumptions explicit; preserve revised-offer lineage; keep all shared CandidateOffers unapproved; never infer legal/compliance status; never accept/reject/send/award/order/pay/execute/amend/mutate; and preserve `authorityEffect = NONE`.
