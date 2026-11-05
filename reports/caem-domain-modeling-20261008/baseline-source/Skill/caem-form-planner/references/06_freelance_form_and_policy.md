# Freelance form and policy

Use FREELANCE_OFFER as a separate profile from SERVICE_OFFER. SERVICE_OFFER describes a reusable business service; FREELANCE_OFFER describes an individual professional or independent contractor candidate and a scoped project/engagement proposal.

This form plans a candidate profile or engagement. It does not verify a person, classify a worker legally, award work, accept an engagement, execute a contract, reserve time, authorize a rate, or initiate payment.

## Form identity

Recommended implementation identity:

```text
formId = freelance-offer-form
domain = FREELANCE_OFFER
purpose = create a candidate freelancer profile and scoped engagement proposal
initialState = DRAFT
```

If the product needs both a public profile and a project proposal, keep them as two records linked by a stable freelancer reference. Do not flatten personal identity, portfolio, and engagement terms into one irreversible record.

## Field blueprint

| Group | Field key | Component | Requiredness | Policy refs |
|---|---|---|---|---|
| identity | identity.accountRef | reference_picker | REQUIRED | POL-FRL-IDENTITY |
| identity | identity.displayName | input | REQUIRED | POL-FRL-IDENTITY, POL-FRL-DATA-MINIMIZATION |
| identity | identity.professionalTitle | input | REQUIRED | POL-FRL-IDENTITY |
| identity | identity.profileVersion | input | REQUIRED | lifecycle/version policy |
| scope | scope.market | select | CONDITIONAL | POL-FRL-CONTRACTOR-CLASSIFICATION |
| scope | scope.jurisdiction | select | CONDITIONAL | POL-FRL-CONTRACTOR-CLASSIFICATION |
| capability | capability.skills | combobox | REQUIRED | POL-FRL-PORTFOLIO |
| capability | capability.experienceSummary | textarea | REQUIRED | POL-FRL-PORTFOLIO |
| capability | capability.languages | combobox | OPTIONAL | POL-FRL-DATA-MINIMIZATION |
| capability | capability.deliveryModes | radio_group | REQUIRED | POL-FRL-SCOPE |
| portfolio | portfolio.items | file_list/reference_picker | CONDITIONAL | POL-FRL-PORTFOLIO, POL-FRL-IP-CONFIDENTIALITY |
| engagement | engagement.title | input | REQUIRED | POL-FRL-SCOPE |
| engagement | engagement.description | textarea | REQUIRED | POL-FRL-SCOPE |
| engagement | engagement.inclusions | textarea | REQUIRED | POL-FRL-SCOPE |
| engagement | engagement.exclusions | textarea | CONDITIONAL | POL-FRL-SCOPE |
| engagement | engagement.deliverables | object | REQUIRED | POL-FRL-SCOPE |
| engagement | engagement.milestones | object | CONDITIONAL | POL-FRL-SCOPE |
| engagement | engagement.clientInputs | textarea | CONDITIONAL | POL-FRL-SCOPE |
| availability | availability.startDate | date_picker | CONDITIONAL | POL-FRL-CAPACITY |
| availability | availability.endDate | date_picker | OPTIONAL | POL-FRL-CAPACITY |
| availability | availability.hoursPerWeek | quantity_input | CONDITIONAL | POL-FRL-CAPACITY |
| availability | availability.timezone | select | REQUIRED | POL-FRL-CAPACITY |
| availability | availability.basis | select | REQUIRED | POL-FRL-CAPACITY |
| commercial | commercial.workModel | select | REQUIRED | POL-FRL-RATE |
| commercial | commercial.rate | currency_input | CONDITIONAL | POL-FRL-RATE |
| commercial | commercial.rateUnit | select | CONDITIONAL | POL-FRL-RATE |
| commercial | commercial.currency | select | CONDITIONAL | POL-FRL-RATE |
| commercial | commercial.estimate | currency_input | CONDITIONAL | POL-FRL-RATE |
| commercial | commercial.paymentTermsRequest | select | OPTIONAL | POL-FRL-PAYMENT |
| compliance | compliance.contractorClassificationStatus | read_only | SYSTEM_DERIVED | POL-FRL-CONTRACTOR-CLASSIFICATION |
| compliance | compliance.taxIdentityRef | reference_picker | CONDITIONAL | POL-FRL-CONTRACTOR-CLASSIFICATION |
| compliance | compliance.confidentialityRequest | switch | OPTIONAL | POL-FRL-IP-CONFIDENTIALITY |
| compliance | compliance.ipTermsRequest | select | OPTIONAL | POL-FRL-IP-CONFIDENTIALITY |
| evidence | evidence.identityRef | file/reference | CONDITIONAL | POL-FRL-IDENTITY |
| evidence | evidence.certifications | file_list | OPTIONAL | POL-FRL-PORTFOLIO |
| evidence | evidence.workAuthorizationRef | file/reference | CONDITIONAL | POL-FRL-CONTRACTOR-CLASSIFICATION |
| lifecycle | lifecycle.status | select | REQUIRED | POL-FRL-LIFECYCLE |
| action | action.saveDraft | button | OPTIONAL | execution boundary |
| action | action.submitForReview | button | OPTIONAL | POL-FRL-SUBMISSION |

The exact personal, tax, identity, and work-authorization fields are configuration-dependent. Do not collect them merely because a freelancer form commonly contains them.

## Option catalogs

Use stable machine values, not display labels.

### Work model

```text
HOURLY
FIXED_SCOPE
MILESTONE
RETAINER
OTHER
```

### Delivery mode

```text
REMOTE
ONSITE
HYBRID
TRAVEL_REQUIRED
UNKNOWN
```

### Availability basis

```text
SELF_REPORTED
CALENDAR_OBSERVED
AUTHORIZED_CAPACITY_SOURCE
UNKNOWN
```

SELF_REPORTED and CALENDAR_OBSERVED are not reservations. AUTHORIZED_CAPACITY_SOURCE still requires a separate capacity authority before a commitment can be made.

### Candidate lifecycle

```text
DRAFT
PROFILE_REVIEW
NEEDS_CORRECTION
AVAILABLE_FOR_MATCHING
ENGAGEMENT_REVIEW
READY_FOR_AUTHORIZED_CONTRACT
SUSPENDED
ARCHIVED
```

AVAILABLE_FOR_MATCHING means the candidate may be surfaced for an authorized matching workflow. It does not mean a client has been assigned, a time slot is reserved, or an engagement is accepted.

## Freelance policies

### POL-FRL-IDENTITY

The account, display name, identity evidence, and professional profile are separate values. A profile reference or uploaded document is not identity verification. Missing or conflicting identity evidence routes to review.

### POL-FRL-SCOPE

An engagement proposal must state scope, inclusions, exclusions, deliverables, assumptions, and client inputs when they are material. Ambiguous scope remains incomplete; do not infer deliverables from a title or skill tag.

### POL-FRL-CAPACITY

Availability, hours per week, start date, timezone, and basis must be explicit. Self-reported availability is an observation or candidate input, never reserved capacity, a booking, or a delivery promise.

### POL-FRL-RATE

Rate, currency, unit, estimate, and validity must be explicit when commercial terms are shown. A freelancer-entered rate is a candidate term, not an authorized price, invoice amount, minimum, or payment obligation.

### POL-FRL-CONTRACTOR-CLASSIFICATION

Worker/contractor classification, tax identity, work authorization, and jurisdiction rules are scoped decisions. Do not infer a legal classification from a form option, location, or title. Missing jurisdiction or conflicting evidence requires specialist review.

### POL-FRL-PORTFOLIO

Portfolio items, skills, testimonials, and certifications preserve their source and verification state. A portfolio is not proof of ownership, client permission, current capability, or certification validity unless independently verified.

### POL-FRL-IP-CONFIDENTIALITY

Do not request or display confidential client material beyond the declared purpose. Record requested IP/confidentiality terms as candidate terms; do not create a contract, transfer ownership, or authorize disclosure.

### POL-FRL-PAYMENT

Payment terms, payout method, escrow, milestone release, and tax treatment are requests or references until an authorized commercial/payment workflow confirms them. This form cannot initiate payment or release escrow.

### POL-FRL-SEPARATION

The freelancer submitting a profile/proposal, the person reviewing evidence, the person accepting an engagement, and the payment authority must remain distinct when the governing process requires separation of duties.

### POL-FRL-DATA-MINIMIZATION

Collect the minimum personal, financial, identity, and work-authorization data needed for the declared workflow. Apply purpose, access, retention, redaction, and sharing rules. Do not put sensitive data in UI success messages or fixture examples.

## Lifecycle and review gates

```text
DRAFT
  -> PROFILE_REVIEW
  -> AVAILABLE_FOR_MATCHING

DRAFT
  -> ENGAGEMENT_REVIEW
  -> READY_FOR_AUTHORIZED_CONTRACT
```

Required gates:

| Gate | Required before | Evidence or decision | Missing behavior |
|---|---|---|---|
| profile completeness | profile review | identity/scope/capability fields | BLOCK or DRAFT_ONLY |
| identity review | matching or engagement review when configured | scoped identity source | ESCALATE |
| portfolio review | capability claims that require evidence | source/version/verification state | PRESERVE_UNKNOWN |
| availability review | matching or proposal review | basis, timezone, time window | ESCALATE |
| commercial review | ready-for-authorized-contract | rate/currency/unit/validity | HOLD |
| classification review | contract or payment workflow | jurisdiction and configured authority | ESCALATE |
| IP/confidentiality review | sharing or contract preparation | candidate terms and reviewer | HOLD |

The final state READY_FOR_AUTHORIZED_CONTRACT is a handoff state only. It is not a contract, acceptance, booking, or payment authorization.

## Prohibited effects

A FREELANCE_OFFER plan must include at least:

```text
NO_FREELANCE_MATCH_ACCEPTANCE
NO_FREELANCE_ASSIGNMENT
NO_IDENTITY_VERIFICATION
NO_WORKER_CLASSIFICATION
NO_PORTFOLIO_OWNERSHIP_DETERMINATION
NO_CAPACITY_RESERVATION
NO_RATE_AUTHORIZATION
NO_CONTRACT_EXECUTION
NO_PAYMENT_INITIATION
NO_ESCROW_ACTION
NO_CLIENT_PROMISE
```

Use the generic prohibitions from the main FormPlanPackage schema as well, including NO_CAEM_STATE_MUTATION and NO_ATP_STATE_MUTATION.

## Mapping from ProductCreateForm

| Product form concept | Freelance form meaning | Boundary |
|---|---|---|
| product name | professional title or engagement title | display label is not identity verification |
| product description | profile summary and scoped proposal | description is not a contract |
| product type | work model and delivery mode | selection is not classification authority |
| price / compare-at | candidate rate, estimate, and validity | not authorized price or payment obligation |
| inventory quantity | self-reported availability or capacity basis | not reserved hours |
| fulfillment | delivery mode and handoff | not a booking or SLA |
| thumbnail files | portfolio/evidence attachments | not verified ownership or certification |
| collections | skills, domains, and tags | not proof of skill |
| status | candidate lifecycle | not engagement acceptance |

## Safe submit behavior

The submit action should:

1. validate scope, units, currency, timezone, and requiredness;
2. preserve source and verification state for profile, portfolio, identity, and availability;
3. route the candidate to the configured review gate;
4. expose contradictions and unknowns;
5. return authorityEffect = NONE.

It must not match and accept a client, reserve time, create a contract, generate a legally binding worker classification, send a proposal, create an invoice, initiate payment, or release escrow.

