---
name: caem-form-planner
description: Design source-bound, policy-aware form plans for product, service, freelance, supply, OTC product, and order-to-cash domains from a UI form prototype. Produce field schemas, option catalogs, validation, evidence, lifecycle, and authority mappings without creating commitments or mutating CAEM/ATP/commercial state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  status: "research-derived"
---

# CAEM Form Planner

## Purpose

Transform an existing UI form pattern, such as ProductCreateForm, into a bounded FormPlanPackage that can be implemented consistently across business domains.

```text
UI form source
  + domain intent
  + actor / jurisdiction / process scope
  + policy and authority context
        |
        v
field inventory + option catalog extraction
        |
        v
domain profile selection
        |
        v
field semantics + validation + evidence mapping
        |
        v
policy binding + lifecycle / review gates
        |
        v
FormPlanPackage (candidate, non-authoritative)
```

The Skill plans a form and its control contract. It does not publish a listing, accept an order, award a supplier, reserve capacity or inventory, issue a medical claim, send a message, create a purchase order, collect payment, or mutate CAEM/ATP state.

## When to use

Use this Skill when the request asks to:

- derive a reusable form plan from React/TypeScript form code or a visual form;
- add a new domain form such as service, supply/procurement, OTC product, or order-to-cash;
- define fields, option catalogs, defaults, validation, uploads, approval gates, or lifecycle policies for a form;
- explain which policies attach to a field or action before implementation.

Do not use it as a substitute for a domain execution skill. If the request is only to implement already-approved UI details, preserve the approved form contract and use the relevant implementation skill.

## Progressive routing

Read only the references relevant to the request:

1. Always read 01_form_contract_and_ui_mapping.md when a UI form is supplied.
2. Read 02_domain_profiles_service_supply_otc.md for the selected domain. It covers SERVICE_OFFER, SUPPLY_REQUEST, OTC_PRODUCT, and ORDER_TO_CASH.
3. Read 03_policy_binding_and_approval_matrix.md when the request mentions policy, approval, regulated data, pricing, tax, capacity, supplier selection, or publishing.
4. Read 04_lifecycle_validation_and_evidence.md when the form has draft/submit/approve/active states, file uploads, external references, or review gates.
5. Read 05_domain_form_plan_templates.md when the user wants an implementation-ready field blueprint for Service, Supply, OTC Product, or Order-to-Cash.
6. Read 06_freelance_form_and_policy.md when the requested form is for an individual freelancer, contractor profile, or freelance engagement proposal.

## Domain routing

| Domain | Use for | Primary truth boundary |
|---|---|---|
| PRODUCT_CATALOG | generic physical, digital, or service catalog records | catalog data is not inventory, price authority, or fulfillment truth |
| SERVICE_OFFER | services, bookable work, managed delivery, subscriptions | service description is not capacity, SLA, booking, or delivery commitment |
| FREELANCE_OFFER | individual freelancer profile and scoped engagement proposal | profile, availability, portfolio, and rate are not verified identity, reserved capacity, contract, or payment authority |
| SUPPLY_REQUEST | internal or customer demand for goods/services to be sourced | request is not supplier award, purchase order, or reserved supply |
| OTC_PRODUCT | over-the-counter consumer/health products | catalog data is not regulatory clearance, medical advice, or release authorization |
| ORDER_TO_CASH | quote/order, fulfillment, invoicing, and collection workflow planning | a form submission is not an accepted order, invoice, payment, or revenue truth |
| CUSTOM | a domain not covered by the profiles | missing policy scope must remain an escalation, not a guessed default |

If "OTC" is ambiguous, default to OTC_PRODUCT only when the form contains product, ingredient, dosage, package, warning, or registration concepts. Otherwise use ORDER_TO_CASH only when the request explicitly describes order-to-cash stages. Do not combine both profiles in one form without an explicit boundary.

## Canonical form model

Represent the form as these layers:

```text
FormPlan
  identity / scope
  classification
  commercial or operational terms
  evidence and attachments
  policy bindings
  lifecycle and review gates
  action intents
  integration handoffs
```

Each field must have a stable fieldKey, human label, data type, UI component, group, sensitivity, value source, requiredness semantics, validation, and policy references. A label or placeholder is not a policy. A selected option is not an approval.

The supplied product form maps as follows:

```text
ProductSelectOption<T>   -> typed option catalog
ProductStatusValue       -> lifecycle/status value set
DEFAULT_PRODUCT_VALUES   -> example or UI defaults, never authoritative truth
FileMetadata[]            -> attachment/evidence metadata with provenance
FieldSet / ProductRow     -> semantic field groups and layout hints
Switches                  -> explicit policy flags requiring server-side rules
Save Draft                -> draft action intent
Create Product            -> candidate submit intent, not publication
setTimeout/toast          -> UI simulation; not persistence or workflow evidence
```

## Workflow

### 1. Inspect and scope-lock the source form

Extract fields, option catalogs, default values, conditional visibility, upload behavior, status values, and actions. Record what is observed in the source versus what must be added for the target domain. Lock:

```text
domain
process purpose
actor roles
jurisdiction / market
currency and units
time basis
sensitivity class
allowed lifecycle transitions
authority boundary
```

Do not infer a business rule merely because a UI control exists. If a required scope item is absent, add an unknown and an escalation.

### 2. Build the field inventory

Group fields under stable semantic groups such as identity, classification, commercial, operations, evidence, policy, and lifecycle. For each field, specify:

```text
fieldKey
label / description
dataType / component
requiredness: REQUIRED | OPTIONAL | CONDITIONAL | UNKNOWN
valueSource: USER_INPUT | SYSTEM_DERIVED | AUTHORIZED_REFERENCE | CALCULATED | OBSERVED | UNKNOWN
defaultSemantics: NO_DEFAULT | EXAMPLE_ONLY | SAFE_UI_DEFAULT | AUTHORIZED_DEFAULT
sensitivity
validation rules
optionCatalogRef when applicable
policyRefs
```

Stable machine values must be separate from display labels. A changed label must not change the stored value or policy binding.

### 3. Apply the domain profile

Start with the smallest domain profile that covers the request. Add fields only when they serve a declared policy, lifecycle gate, evidence requirement, or downstream handoff. Use the domain reference to preserve the boundary between:

```text
description vs commitment
candidate vs authorized value
observation vs verification
draft vs active
form submission vs execution
```

### 4. Bind policies to fields and actions

Every material rule becomes a policy record with a stable policyId, scope, rule text, enforcement layer, severity, unknown behavior, source/basis reference, and affected fields or transitions. Prefer:

```text
BLOCK       cannot pass the stated validation or transition
ESCALATE    requires named human or specialist review
WARN        visible risk; draft may continue if policy allows
INFO        guidance only
```

UI validation improves user feedback but never replaces API, workflow, or human-review enforcement. Do not hide policy in a tooltip or default value.

### 5. Define evidence and review gates

For every regulated, financial, safety, capacity, supplier, tax, or identity assertion, specify the evidence type, source, freshness, status, reviewer role, and expiry behavior. An uploaded file is SUBMITTED_EVIDENCE until independently verified.

### 6. Define lifecycle and action intents

Separate SAVE_DRAFT, SUBMIT_FOR_REVIEW, REQUEST_CORRECTION, APPROVE_FOR_LISTING, SCHEDULE, ACTIVATE, SUSPEND, and RETIRE as distinct intents. A plan may describe a transition but must not perform it. Each transition must list preconditions, policy checks, reviewer role, and prohibited effects.

### 7. Emit the package and preserve uncertainty

Return a FormPlanPackage with fields, option catalogs, policies, validation rules, evidence requirements, review gates, lifecycle, handoffs, contradictions, unknowns, assumptions, escalations, and prohibited effects. Keep missing units, scope, jurisdiction, authority, capacity, regulatory evidence, price basis, or tax basis unknown.

## Non-negotiable invariants

1. FORM_DEFAULT != AUTHORIZED_VALUE.
2. DISPLAY_LABEL != POLICY_DECISION.
3. OPTION_SELECTED != APPROVAL.
4. SAVE_DRAFT != SUBMIT.
5. SUBMIT != EXECUTION.
6. UI_VALIDATION != SERVER_POLICY_ENFORCEMENT.
7. UPLOAD_METADATA != VERIFIED_EVIDENCE.
8. SERVICE_DESCRIPTION != CAPACITY_RESERVATION.
9. SERVICE_SLA_TEXT != DELIVERY_COMMITMENT.
10. SUPPLY_REQUEST != SUPPLIER_AWARD.
11. SUPPLY_REQUEST != PURCHASE_ORDER.
12. CANDIDATE_SUPPLIER != APPROVED_SUPPLIER.
13. OTC_CATALOG_RECORD != REGULATORY_CLEARANCE.
14. OTC_CLAIM != MEDICAL_ADVICE.
15. INTERNAL_REVIEW_STATUS != EXTERNAL_REGULATORY_APPROVAL.
16. ORDER_FORM != ACCEPTED_ORDER.
17. INVOICE_DRAFT != REVENUE_TRUTH.
18. MISSING_INPUT != ZERO | INFINITY | UNIVERSAL_DEFAULT.
19. AI_RECOMMENDATION != POLICY_EXCEPTION.
20. FREELANCE_AVAILABILITY != RESERVED_CAPACITY.
21. FREELANCE_RATE != AUTHORIZED_PRICE.
22. FREELANCE_PROFILE != VERIFIED_PERSON.
23. PORTFOLIO != VERIFIED_SKILL_OR_OWNERSHIP.
24. FREELANCE_OFFER != CONTRACT.
25. AUTHORITY_EFFECT = NONE for every package produced by this Skill.

## Authority and prohibited effects

All outputs from this Skill must use:

```text
planState = CANDIDATE
approvalState = UNAPPROVED
commitmentAuthority = NONE
pricingAuthority = NONE
inventoryAuthority = NONE
supplierAwardAuthority = NONE
orderAuthority = NONE
publicationAuthority = NONE
medicalClaimAuthority = NONE
paymentAuthority = NONE
stateMutationAuthority = NONE
authorityEffect = NONE
```

The package must prohibit at least:

```text
NO_AUTOMATIC_PUBLICATION
NO_SERVICE_BOOKING
NO_FREELANCE_MATCH_ACCEPTANCE
NO_FREELANCE_ASSIGNMENT
NO_IDENTITY_VERIFICATION
NO_WORKER_CLASSIFICATION
NO_PORTFOLIO_OWNERSHIP_DETERMINATION
NO_CAPACITY_RESERVATION
NO_RATE_AUTHORIZATION
NO_SLA_COMMITMENT
NO_SUPPLIER_AWARD
NO_PURCHASE_ORDER
NO_INVENTORY_RESERVATION
NO_PRICE_AUTHORIZATION
NO_TAX_DETERMINATION
NO_OTC_REGULATORY_CLEARANCE
NO_MEDICAL_ADVICE
NO_ORDER_ACCEPTANCE
NO_INVOICE_POSTING
NO_PAYMENT_INITIATION
NO_ESCROW_ACTION
NO_CLIENT_PROMISE
NO_CONTRACT_EXECUTION
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
```

Add domain-specific prohibitions from the selected profile. A downstream authorized application may independently execute an approved action; this Skill must not imply that authorization.

## Output contract

The default output is FormPlanPackage as defined by form-plan-package.schema.json. At minimum it contains:

```text
packageId
requestId
domain
form metadata
fieldGroups[]
optionCatalogs[]
policies[]
validationRules[]
evidenceRequirements[]
reviewGates[]
lifecycle
actionIntents[]
integrationHandoffs[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
planState = CANDIDATE
approvalState = UNAPPROVED
authorityEffect = NONE
prohibitedEffects[]
```

## Acceptance criteria

A valid package must:

1. identify the source form and the target domain;
2. keep stable machine keys separate from display labels;
3. classify every material field by source, sensitivity, requiredness, and policy references;
4. mark defaults as examples unless an authorized default source is explicitly supplied;
5. model upload evidence without treating it as verified;
6. bind service, supply, OTC, or order-to-cash policies to fields and transitions;
7. define server/workflow/human enforcement for material rules;
8. preserve jurisdiction, unit, currency, freshness, authority, contradictions, and unknowns;
9. separate draft, review, approval, activation, and execution intents;
10. keep all authority and prohibited effects explicit with authorityEffect = NONE.
