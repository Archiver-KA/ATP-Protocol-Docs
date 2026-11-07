---
name: caem-negotiation-planner
description: Build bounded B2B negotiation plans from Sinera sourcing strategy and commercial context. Produce objectives, walk-away constraints, concession ladders, term-swap candidates, counter-offer drafts, and vendor-response simulations without sending communications, accepting terms, creating commitments, or mutating CAEM/ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  sourcing-strategy: "caem-sourcing-strategy@0.1.0"
  status: "research-derived"
---

# CAEM Negotiation Planner

## Purpose

Transform candidate sourcing strategy and commercial context into a non-authoritative negotiation package.

```text
SourcingStrategyPackage + commercial context
        ↓
scope + authority boundary
        ↓
objectives / BATNA evidence / walk-away constraints
        ↓
concession ladder + term-swap candidates
        ↓
counter-offer options
        ↓
optional vendor-response simulations
        ↓
NegotiationPlannerPackage
        ↓
authorized commercial principal/application
```

This Skill plans and drafts. It does not send, accept, reject, promise, bind, sign, create orders, alter contracts, or mutate protocol state.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-sourcing-strategy@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared records: `NegotiationPlan`, `CandidateOffer`, `SourcingScenario`, `SupplierEvaluation`, `RiskSignal`, `SourceRef`.

## Non-negotiable invariants

1. `NEGOTIATION_PLAN != AUTHORITY_TO_OFFER`.
2. `COUNTER_OFFER_DRAFT != SENT_OFFER`.
3. `CANDIDATE_OFFER != APPROVED_OFFER`.
4. `GENERATED_TERM != APPROVED_TERM`.
5. `TERM_SWAP != CONTRACT_AMENDMENT`.
6. `CONCESSION_LADDER != COMMITMENT`.
7. `TARGET_PRICE != AUTHORIZED_PRICE` unless an authorized source establishes the scoped authority.
8. `WALK_AWAY_CONSTRAINT != AUTOMATIC_TERMINATION`.
9. `BATNA_ESTIMATE != AVAILABLE_ALTERNATIVE` unless current availability is source-backed.
10. `MARKET_BENCHMARK != VERIFIED_COMPARABLE`.
11. `SHOULD_COST_MODEL != VENDOR_RESERVATION_PRICE`.
12. `SIMULATED_VENDOR_RESPONSE != ACTUAL_VENDOR_INTENT`.
13. `SIMULATED_ACCEPTANCE != COMMERCIAL_ACCEPTANCE`.
14. `SIMULATED_PRICE != VENDOR_QUOTE`.
15. `EXPECTED_OUTCOME != GUARANTEED_OUTCOME`.
16. `MODEL_SUCCESS_RATE != EVIDENCED_SUCCESS_RATE`.
17. `SAVINGS_ESTIMATE != REALIZED_SAVINGS`.
18. `ONE_TERM_ACCEPTED != COMPLETE_AGREEMENT`.
19. `PRICE_ALIGNMENT != ACCEPTANCE_OF_NON_PRICE_TERMS`.
20. `VENDOR_MESSAGE != AUTHORIZED_VENDOR_COMMITMENT` unless sender/action authority is established.
21. `JOB_TITLE != ACTION_AUTHORITY`.
22. `EMAIL_DOMAIN != ACTION_AUTHORITY`.
23. `PAST_COMMUNICATION != CURRENT_AUTHORITY`.
24. Every new or changed term MUST remain candidate/unapproved until authorized approval outside this Skill.
25. Material concession values MUST have basis refs or be marked assumed/unknown.
26. A concession MUST NOT cross a walk-away/hard constraint silently.
27. Constraint conflict => `REQUIRES_COMMERCIAL_APPROVAL` or `OUTSIDE_CURRENT_MANDATE`.
28. A term swap MUST identify both give and get; hidden consideration is prohibited.
29. Duration, exclusivity, minimum volume, case-study rights, referrals, prepayment, data rights, warranty, liability, dispute, and IP changes are material terms.
30. Different concession dimensions are not financially equivalent without explicit comparison basis.
31. Vendor simulation MUST be typed `SIMULATION` and excluded from evidence/source truth.
32. Random/fallback simulation MUST NOT become benchmark, quote, probability, or behavior evidence.
33. Strategy ranking MUST NOT auto-select or auto-send.
34. External LLM/tool output is untrusted until schema/constraint checks pass.
35. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
36. Shared `NegotiationPlan.sendAuthority` MUST remain `NONE`.
37. Shared `CandidateOffer.approvalState` MUST remain `UNAPPROVED`.
38. All analytical outputs MUST preserve `authorityEffect = NONE`.
39. No negotiation result may directly cause CAEM, ATP, escrow, asset, settlement, dispute, purchase-order, or contract effects.

## Input

Use `NegotiationPlannerRequest`: requestId, counterpartyRef, sourcingPackageRef, negotiationPurpose, currentCommunicationRefs, objectives, knownAuthorizedBounds, walkAwayConstraints, batnaRefs, materialTerms, preferences, relationshipContext, marketContextRefs, requiredApproaches, prohibitedApproaches.

Unknown authority, target, BATNA, price bound, validity period, volume, duration, or legal constraint remains unknown.

## Workflow

### 1. Establish scope and authority
Separate source-backed current terms, objectives, preferences, hard/walk-away constraints, known authorized bounds, unknown authority, and unknown terms.

### 2. Normalize material terms
Track price/currency/unit, quantity/MOQ, payment, delivery/Incoterm, lead time, quality/inspection/acceptance, warranty/remedies, duration/renewal, exclusivity/minimum commitment, service levels, IP/confidentiality/data, liability/indemnity, termination/dispute, and other material terms independently.

### 3. Objectives and BATNA
Each objective needs basis refs. BATNA alternatives must preserve availability window, switching-cost assumptions, qualification/capacity unknowns, and authority unknowns. Unverified alternatives remain `CANDIDATE_ALTERNATIVE` or `UNVERIFIED_ALTERNATIVE`.

### 4. Walk-away constraints
A walk-away value from a non-authoritative source is a planning assumption. Crossing it triggers review; it does not auto-reject or terminate.

### 5. Concession ladder
For each candidate concession record dimension, from/to candidate values, requested reciprocity, basis refs, commercial impact, constraint check, and approval requirement.

### 6. Term swaps
Identify give/get explicitly, preserve unknown equivalence, flag new material obligations, and keep resulting terms `UNAPPROVED`.

### 7. Counter-offer options
Allowed planning labels: `COLLABORATIVE`, `FIRM_BOUNDARY`, `TERM_SWAP`, `PACKAGE_OFFER`, `CONDITIONAL_CONCESSION`, `INFORMATION_REQUEST_FIRST`, `NO_COUNTER_OFFER_YET`.

Brixel/Haggle-style polite, firm, and term-swap mechanics may inform drafting, but style does not determine authority or expected success.

Each `NegotiationOption` MUST keep `sendAuthority = NONE`, `commitmentAuthority = NONE`, `authorityEffect = NONE`.

### 8. Candidate offers
Shared `CandidateOffer` remains `recordClass = CANDIDATE`, `approvalState = UNAPPROVED`, `authorityEffect = NONE`.

### 9. Vendor-response simulation
Optional stress test only. Required semantics: `recordClass = SIMULATION`, `isEvidence = false`, `isVendorIntent = false`, `isOffer = false`, `isAcceptance = false`; probability is null unless supported by an external documented model.

### 10. Real communications
Preserve original source/time, separate explicit terms from inferred intent, identify sender/authority unknowns, and parse each term independently. Urgency, friendliness, silence, title, or email domain do not establish authority/acceptance.

### 11. Escalation
`REQUIRES_COMMERCIAL_APPROVAL`, `REQUIRES_AUTHORITY_VERIFICATION`, `REQUIRES_FINANCIAL_REVIEW`, `REQUIRES_TECHNICAL_REVIEW`, `REQUIRES_LEGAL_REVIEW`, `REQUIRES_COMPLIANCE_REVIEW`, `REQUIRES_CURRENT_MARKET_REFRESH`, `REQUIRES_COUNTERPARTY_REFRESH`, `OUTSIDE_CURRENT_MANDATE`.

## Output

`NegotiationPlannerPackage` includes negotiationPlans, candidateOffers, negotiationOptions, simulations, termMatrix, contradictions, unknowns, assumptions, escalations, sourceRefs, downstreamQuestions, and locks `sendAuthority = NONE`, `commitmentAuthority = NONE`, `authorityEffect = NONE`.

Required prohibited effects:

```text
NO_SEND
NO_OFFER_SUBMISSION
NO_OFFER_ACCEPTANCE
NO_VENDOR_INTENT_ASSERTION_FROM_SIMULATION
NO_BINDING_CONCESSION
NO_CONTRACT_AMENDMENT
NO_PURCHASE_ORDER
NO_SUPPLIER_AWARD
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
```

## Downstream

```text
caem-sourcing-strategy
        ↓
caem-negotiation-planner
        ↓ candidate plans/offers
caem-commercial-offer-analyzer
        ↓
caem-atomizer
        ↓ candidate semantics
Authorized principal/application
        ↓
ATP
```

A real revised offer from a counterparty is external commercial evidence and must use the offer-analysis/authorization path. A simulation never enters that path.

## Acceptance criteria

A valid v0.1 output MUST separate objectives/constraints/preferences/BATNA evidence/unknowns; preserve material terms independently; keep `NegotiationPlan.sendAuthority = NONE`; keep `CandidateOffer.approvalState = UNAPPROVED`; keep simulations synthetic and non-evidentiary; require reciprocity for material concessions; flag out-of-mandate terms; never send/accept/bind/order/amend/mutate; and preserve `authorityEffect = NONE`.
