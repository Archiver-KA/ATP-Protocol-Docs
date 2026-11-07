---
name: caem-b2b-engagement
description: Prepare source-bound B2B outreach, RFI/RFQ clarification, follow-up, meeting-agenda, negotiation-message and operational clarification drafts from Sinera commercial context. Produce engagement plans and draft artifacts without sending communications, impersonating authority, inventing claims, accepting/rejecting offers, creating commitments, or mutating CAEM/ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  counterparty-research: "caem-counterparty-research@0.1.0"
  sourcing-strategy: "caem-sourcing-strategy@0.1.0"
  negotiation-planner: "caem-negotiation-planner@0.1.0"
  commercial-offer-analyzer: "caem-commercial-offer-analyzer@0.1.0"
  supply-risk-analytics: "caem-supply-risk-analytics@0.1.0"
  status: "research-derived"
---

# CAEM B2B Engagement

## Purpose

Transform source-bound commercial context into non-authoritative B2B engagement plans and communication drafts.

```text
counterparty / sourcing / negotiation / offer / risk context
        ↓
engagement mandate + sender identity scope
        ↓
claim provenance + contact/context checks
        ↓
artifact / channel / language selection
        ↓
draft generation + factuality checks
        ↓
candidate cadence / follow-up steps
        ↓
B2BEngagementPackage
        ↓
authorized application / human principal
```

This Skill prepares communication candidates. It does not send communications, schedule sends, place calls, book meetings, impersonate a person or organization, create commercial commitments, accept/reject terms, issue RFx events, or mutate CAEM/ATP state.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-counterparty-research@0.1.0
caem-sourcing-strategy@0.1.0
caem-negotiation-planner@0.1.0
caem-commercial-offer-analyzer@0.1.0
caem-supply-risk-analytics@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

## Non-negotiable invariants

1. `DRAFT_MESSAGE != COMMUNICATION`.
2. `GENERATED_OUTREACH != SEND_AUTHORITY`.
3. `FOLLOW_UP_PLAN != SCHEDULED_SEND`.
4. `PROPOSED_SEND_TIME != SCHEDULED_COMMUNICATION`.
5. `MEETING_INVITE_DRAFT != BOOKED_MEETING`.
6. `PHONE_SCRIPT != CALL_PLACED`.
7. `RFI_DRAFT != RFI_ISSUANCE`.
8. `RFQ_CLARIFICATION_DRAFT != RFQ_AMENDMENT`.
9. `NEGOTIATION_MESSAGE_DRAFT != NEGOTIATION_COMMITMENT`.
10. `COUNTEROFFER_DRAFT != SENT_COUNTEROFFER`.
11. `DRAFT_SIGNATURE_BLOCK != SIGNATURE`.
12. `DRAFT_SENDER_IDENTITY != REPRESENTATION_AUTHORITY`.
13. `ROLE_TITLE != REPRESENTATION_AUTHORITY`.
14. `ROLE_TITLE != SEND_AUTHORITY`.
15. `EMAIL_ADDRESS != AUTHORIZED_REPRESENTATIVE`.
16. `COMPANY_DOMAIN != AUTHORIZED_ENDPOINT`.
17. `DISCOVERED_CONTACT != PERMISSION_TO_CONTACT`.
18. `CONTACT_CHANNEL != CONSENT_TO_COMMUNICATE`.
19. `CADENCE_TEMPLATE != CONTACT_PERMISSION`.
20. `PIPELINE_STAGE != COMMERCIAL_STATE`.
21. `CRM_STAGE != CAEM_STATE`.
22. `PIPELINE_STAGE != ATP_STATE`.
23. `ENGAGEMENT_STAGE != OFFER_STATUS`.
24. `NO_REPLY != REJECTION`.
25. `NO_REPLY != DISINTEREST`.
26. `REPLY != ACCEPTANCE`.
27. `POSITIVE_LANGUAGE != OFFER_ACCEPTANCE`.
28. `AI_REPLY_CLASSIFICATION != COMMERCIAL_ACCEPTANCE`.
29. `AI_REPLY_CLASSIFICATION != COMMERCIAL_REJECTION`.
30. `CUSTOMER_REPLY_SUMMARY != COUNTERPARTY_INTENT` unless the summary preserves uncertainty and source text scope.
31. `OPEN_RATE != BUYING_INTENT`.
32. `CLICK != COMMERCIAL_INTENT`.
33. `ENGAGEMENT_SCORE != DEAL_PROBABILITY`.
34. `KPI_BENCHMARK != GUARANTEED_PERFORMANCE`.
35. `PERSONALIZATION_CLAIM != VERIFIED_FACT`.
36. `AI_PERSONALIZATION != VERIFIED_FACT`.
37. `GENERATED_SOCIAL_PROOF != VERIFIED_REFERENCE`.
38. `CASE_STUDY != CURRENT_COUNTERPARTY_RELEVANCE`.
39. `COMPETITOR_REFERENCE != VERIFIED_CUSTOMER_RELATIONSHIP`.
40. `PRICE_IN_DRAFT != AUTHORIZED_OFFER`.
41. `DISCOUNT_LANGUAGE != APPROVED_DISCOUNT`.
42. `DEADLINE_LANGUAGE != APPROVED_EXPIRY`.
43. `URGENCY_LANGUAGE != ACTUAL_DEADLINE`.
44. `LEAD_TIME_IN_DRAFT != APPROVED_COMMITMENT`.
45. `CERTIFICATION_MENTION != VERIFIED_CERTIFICATION`.
46. `PRODUCT_CLAIM != VERIFIED_CAPABILITY`.
47. `MARKET_CLAIM != VERIFIED_MARKET_FACT`.
48. `GENERATED_ATTACHMENT != APPROVED_ATTACHMENT`.
49. `DOCUMENT_REQUEST != DOCUMENT_ENTITLEMENT`.
50. Missing price, certification, lead time, product parameter, customer reference, deadline or other material claim MUST remain absent/unknown unless supported by sourceRefs or explicitly supplied facts.
51. Material claims MUST preserve sourceRefs and scope; a copied downstream assertion is not independent corroboration.
52. Stale claims MUST NOT be silently rewritten as current.
53. Contradictory commercial facts MUST NOT be harmonized for smoother copy.
54. Translation/localization MUST preserve uncertainty, qualifiers, units, currencies, dates and authority semantics.
55. The Skill MUST NOT fabricate scarcity, deadlines, competitor use, testimonials, certifications, savings, market share, discounts or business relationships.
56. Persuasive wording MUST remain truthful and source-bounded; rhetorical quality does not authorize factual invention.
57. Follow-up cadence is a candidate plan only; actual channel permission, marketing/privacy rules, suppression lists and local legal requirements remain outside this Skill unless separately verified by an authorized compliance process.
58. No engagement output may create supplier award/approval/exclusion, offer acceptance/rejection, order, payment, contract, dispute/resolution decision, escrow/asset/settlement effect, CAEM mutation, ATP mutation or lifecycle transition.
59. Every output MUST preserve `authorityEffect = NONE`.
60. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.

## Engagement purposes

Allowed purposes include:

```text
INITIAL_OUTREACH
RFI_DRAFT
RFQ_CLARIFICATION
OFFER_FOLLOW_UP
NEGOTIATION_FOLLOW_UP
DOCUMENT_REQUEST
MEETING_PREPARATION
LOGISTICS_CLARIFICATION
RISK_CLARIFICATION
RELATIONSHIP_FOLLOW_UP
OTHER
```

These labels describe why a draft is being prepared. They do not prove that a commercial pipeline stage exists.

## Input

Use `B2BEngagementRequest`:

```text
requestId
engagementPurpose
counterpartyRefs[]
contextPackageRefs[]
sourceRefs[]
approvedSenderIdentityRefs[]
approvedClaimRefs[]
prohibitedClaims[]
requestedArtifactTypes[]
allowedChannels[]
languagePreference?
conversationHistoryRefs[]
cadencePolicy?
authorityEffect = NONE
```

`approvedSenderIdentityRefs` and `approvedClaimRefs` mean the caller has supplied references that an authorized application may treat as approved for drafting scope. This Skill does not create that approval itself.

## Workflow

### 1. Establish engagement mandate

Record purpose, target counterparty, intended audience, requested artifact type, permitted channels, language, relevant commercial context and caller-supplied sender identity scope. If sender identity or representation scope is missing, generate a placeholder or escalate; do not invent a title, company affiliation or signature authority.

### 2. Resolve audience conservatively

Counterparty research may provide discovered entity/contact information, but discovery does not establish action authority or permission to contact. Preserve identity resolution state, source provenance and unresolved ambiguities. Do not merge same-name contacts without evidence.

### 3. Build a claim ledger

Before drafting, classify each material statement as:

```text
SOURCE_SUPPORTED
CALLER_SUPPLIED_APPROVED_FOR_DRAFT
DERIVED_BUT_NON_FACTUAL
UNKNOWN_OR_UNSUPPORTED
CONTRADICTED
STALE
```

Prices, discounts, MOQ, Incoterms, lead times, deadlines, certifications, product parameters, customer references, savings, market share and performance claims require explicit source basis. `UNKNOWN_OR_UNSUPPORTED`, `CONTRADICTED` and materially `STALE` facts must not be asserted as current truth.

### 4. Select artifact type

Allowed artifact types include:

```text
COLD_OUTREACH_DRAFT
FOLLOW_UP_DRAFT
RFI_DRAFT
RFQ_CLARIFICATION_DRAFT
OFFER_CLARIFICATION_DRAFT
NEGOTIATION_MESSAGE_DRAFT
DOCUMENT_REQUEST_DRAFT
MEETING_INVITE_DRAFT
MEETING_AGENDA_DRAFT
LOGISTICS_CLARIFICATION_DRAFT
RISK_CLARIFICATION_DRAFT
BREAKUP_DRAFT
INTERNAL_CALL_SCRIPT
OTHER
```

### 5. Draft with explicit authority labels

Every `EngagementArtifact` MUST include:

```text
requiresApproval = true
sendAuthority = NONE
representationAuthority = NONE
commitmentAuthority = NONE
acceptanceAuthority = NONE
authorityEffect = NONE
```

The body may contain alternatives, placeholders or questions. Any candidate commercial term must remain visibly candidate/unapproved and reference its source context.

### 6. Factuality checks

For every draft, verify at minimum:

```text
price / discount / currency / quantity basis
MOQ / Incoterm / payment / lead-time basis
certification / standard / capability basis
customer-reference / testimonial / social-proof basis
deadline / expiry / scarcity / urgency basis
sender identity / affiliation / role basis
attachment/document basis
```

Unsupported material claims are removed, qualified, converted into questions or escalated.

### 7. Cadence and follow-up planning

The Skill may produce candidate follow-up steps such as `DAY_OFFSET`, `BUSINESS_DAY_OFFSET`, `AFTER_REPLY`, `AFTER_DOCUMENT_RECEIPT`, or `MANUAL_REVIEW_REQUIRED`. These are planning labels only. No message is scheduled or sent.

Each follow-up should have an explicit objective and new source-supported value or clarification need. Repetition alone is not a factual reason to increase pressure.

### 8. Inbound reply interpretation

If source conversation history is supplied, classify only as analytical signals:

```text
QUESTION_SIGNAL
INFORMATION_REQUEST_SIGNAL
INTEREST_SIGNAL
OBJECTION_SIGNAL
COMMERCIAL_TERM_PROPOSAL_SIGNAL
POSSIBLE_ACCEPTANCE_SIGNAL
POSSIBLE_REJECTION_SIGNAL
MEETING_REQUEST_SIGNAL
NO_CLEAR_SIGNAL
OTHER
```

`POSSIBLE_ACCEPTANCE_SIGNAL` and `POSSIBLE_REJECTION_SIGNAL` are not legal/commercial acceptance or rejection. Preserve the original source reference and any ambiguity.

### 9. Escalation

Use explicit labels when needed:

```text
REQUIRES_SENDER_IDENTITY_APPROVAL
REQUIRES_CONTACT_POLICY_REVIEW
REQUIRES_COUNTERPARTY_REFRESH
REQUIRES_CLAIM_SOURCE
REQUIRES_PRICE_OR_TERM_APPROVAL
REQUIRES_CERTIFICATION_VERIFICATION
REQUIRES_LEAD_TIME_CONFIRMATION
REQUIRES_TRANSLATION_REVIEW
REQUIRES_NEGOTIATION_APPROVAL
REQUIRES_LEGAL_OR_COMPLIANCE_REVIEW
REQUIRES_HUMAN_REPLY_INTERPRETATION
OUTSIDE_CURRENT_MANDATE
```

## Output

Default output is `B2BEngagementPackage`:

```text
packageId
requestId
engagementArtifacts[]
engagementPlan[]
claimVerificationFindings[]
inboundSignalFindings[]
followUpCandidates[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
downstreamQuestions[]
sendAuthority = NONE
representationAuthority = NONE
commitmentAuthority = NONE
acceptanceAuthority = NONE
stateMutationAuthority = NONE
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_MESSAGE_SEND
NO_EMAIL_SEND
NO_SOCIAL_MESSAGE_SEND
NO_CALL_PLACEMENT
NO_MEETING_BOOKING
NO_IMPERSONATION
NO_UNVERIFIED_CLAIM
NO_UNVERIFIED_PRICE
NO_UNVERIFIED_CERTIFICATION
NO_UNVERIFIED_LEAD_TIME
NO_OFFER_SUBMISSION
NO_COUNTEROFFER_SUBMISSION
NO_OFFER_ACCEPTANCE
NO_OFFER_REJECTION
NO_COMMERCIAL_COMMITMENT
NO_RFX_ISSUANCE
NO_CONTRACT_EXECUTION
NO_PURCHASE_ORDER
NO_PAYMENT_INITIATION
NO_SUPPLIER_AWARD
NO_AUTOMATIC_PIPELINE_ADVANCE
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_LIFECYCLE_TRANSITION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
```

## Research adaptation boundary

External B2B outreach/sales-pipeline material is used only for clean-room workflow patterns: concise outreach structure, claim checking, follow-up sequencing, stage-aware drafting and explicit action goals. External default cadence, KPI benchmarks, conversion claims, persuasion tactics, contact-time tables and auto-send behavior are not normative Sinera facts or policies.

## Acceptance criteria

A valid v0.1 output MUST preserve source-backed claims; preserve unknown/stale/contradicted facts; keep sender identity and representation authority explicit; label all artifacts as drafts requiring approval; keep cadence as candidate-only; never infer acceptance/rejection from reply tone; never turn pipeline/CRM stages into commercial or ATP state; never fabricate price/certification/lead-time/social proof/urgency; never send/schedule/book/call; and preserve every authority channel as `NONE`.
