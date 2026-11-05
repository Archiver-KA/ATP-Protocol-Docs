# Domain profiles: service, supply, OTC, and order-to-cash

Use exactly one primary profile per form. Shared fields may be reused, but policy semantics must stay domain-scoped.

## Common field groups

All profiles may use these groups when justified:

```text
identity
classification
scope
commercial
operations
capacity / quantity
evidence
policy
lifecycle
relationships
```

The plan must distinguish REQUIRED, OPTIONAL, CONDITIONAL, and UNKNOWN. The absence of a business value is not permission to fill a convenient default.

## SERVICE_OFFER

### Purpose

Describe a service that may later be reviewed, listed, quoted, or booked. The form is not a booking or a service commitment.

### Recommended field groups

| Group | Candidate fields | Policy notes |
|---|---|---|
| identity | service name, internal service key, version, owner | stable key must not be changed by a display-label edit |
| classification | service type, delivery mode, customer segment, tags | classification is not a license or capability certificate |
| scope | description, inclusions, exclusions, deliverables, assumptions | exclusions are required when scope ambiguity could create a promise |
| commercial | pricing model, currency, unit, tax treatment request, cancellation terms | price is candidate until an authorized price source is bound |
| operations | delivery location, hours, lead time, dependencies, handoff | lead time is an estimate unless supported by an authorized operational source |
| capacity | provider/team, capacity basis, required skills, slot policy | selected capacity is not reserved capacity |
| evidence | portfolio, certifications, terms, service-level basis | files are submitted evidence until verified |
| lifecycle | draft, review, capacity-check, approved-for-listing, scheduled, active, retired | active must not be reachable without all configured gates |

### Service policies

```text
POL-SVC-SCOPE
  Block submit when material inclusions/exclusions are absent or contradictory.

POL-SVC-CAPACITY
  Escalate when capacity, skills, location, or slot source is missing or stale.
  Never convert a capacity estimate into a reservation.

POL-SVC-SLA
  A response time, lead time, or SLA field must state whether it is an estimate,
  internal target, or authorized commitment. The form may plan the distinction;
  it cannot create the commitment.

POL-SVC-PRICE
  Currency, unit basis, tax basis, validity, and pricing authority must be explicit.
  Missing price basis stays unknown.

POL-SVC-PRIVACY
  Collect only the personal data needed for the stated service workflow and bind
  sensitive fields to retention and access policies.
```

### Service prohibitions

```text
NO_SERVICE_BOOKING
NO_CAPACITY_RESERVATION
NO_SLA_COMMITMENT
NO_AUTOMATIC_CUSTOMER_PROMISE
NO_PRICE_AUTHORIZATION
NO_CONTRACT_EXECUTION
```

## SUPPLY_REQUEST

### Purpose

Capture a demand/request for goods or services so that an authorized procurement or supply workflow can review it. It is not a sourcing award or purchase order.

### Recommended field groups

| Group | Candidate fields | Policy notes |
|---|---|---|
| identity | request key, requester, business unit, cost center, project | requester identity and approval authority are separate facts |
| scope | item/service description, specification, commodity/category, attachments | free text must not replace a required technical specification |
| quantity | amount, unit, pack/case multiple, tolerances, delivery splits | quantity without unit or pack rules is under-specified |
| timing | need-by date, requested window, urgency reason | need-by date is a request, not a supplier promise |
| destination | ship-to, service location, incoterm when applicable | location and incoterm must be scoped to the transaction type |
| commercial | budget basis, currency, tax/freight assumptions, payment terms request | budget is not an authorized price or payment instruction |
| supplier | preferred/candidate suppliers, sole-source rationale, conflicts | candidate supplier is not approved supplier or award |
| evidence | specification, quote reference, approval memo, risk/compliance evidence | quote references require source, date, scope, and comparability |
| lifecycle | draft, submitted, procurement-review, clarification, approved-for-sourcing, fulfilled, cancelled | approved-for-sourcing is internal workflow state only |

### Supply policies

```text
POL-SUP-REQUEST-COMPLETENESS
  Block submission when item/service, quantity, unit, need-by basis, destination,
  requester, or required specification is missing.

POL-SUP-SEPARATION-OF-DUTIES
  Requester, reviewer, supplier awarder, order submitter, and payment authority
  must remain distinct when the governing policy requires separation.

POL-SUP-SUPPLIER-STATUS
  Preferred or candidate suppliers remain candidate references until an authorized
  supplier master / qualification source confirms the relevant status.

POL-SUP-PRICE-COMPARABILITY
  Do not compare prices across currencies, units, incoterms, tax bases, freight,
  quality, or delivery scope without an explicit normalization basis.

POL-SUP-NO-EXECUTION
  Submitting a supply request must not create a PO, award, order, reservation,
  payment, or supplier communication.
```

### Supply prohibitions

```text
NO_SUPPLIER_AWARD
NO_SUPPLIER_APPROVAL
NO_PURCHASE_ORDER
NO_ORDER_SUBMISSION
NO_CAPACITY_RESERVATION
NO_INVENTORY_RESERVATION
NO_PAYMENT_INITIATION
```

## OTC_PRODUCT

### Interpretation

Use this profile for an over-the-counter consumer or health product. It is intentionally jurisdiction-configurable. The form plan must not invent legal classifications, registration requirements, dosage advice, or permitted claims.

### Recommended field groups

| Group | Candidate fields | Policy notes |
|---|---|---|
| identity | product key, brand, generic name, pack identity, version | identity must be reconciled with the authorized product master |
| classification | OTC class, dosage form, route, age band, market/jurisdiction | classification requires a scoped authoritative basis |
| composition | active ingredient(s), strength, concentration, excipients, pack size | units and concentration basis are mandatory when applicable |
| use | approved indication/claim text, directions reference, warnings, contraindications | do not generate medical advice or unsupported claims |
| quality | batch/lot, manufacture/expiry, storage, release status, recall flag | lot and expiry are truth fields only when sourced from quality/inventory authority |
| regulatory | registration/notification reference, label version, evidence documents, authority/jurisdiction | internal review status is not external regulatory clearance |
| commercial | price, currency, tax request, channel restrictions | commercial fields remain non-authoritative until separately approved |
| evidence | label, leaflet, certificate, test/release record, safety notice | every artifact needs source, version, scope, freshness, and review state |
| lifecycle | draft, quality-review, regulatory-review, approved-for-catalog, scheduled, active, suspended, recalled | active and recalled rules are jurisdiction and authority dependent |

### OTC policies

```text
POL-OTC-JURISDICTION
  Require market/jurisdiction before applying regulatory or claim rules. If absent,
  preserve unknown and escalate; do not apply a universal OTC rule set.

POL-OTC-IDENTITY
  Product, ingredient, strength, dosage form, pack, and label version must reconcile
  with the relevant authorized product/quality source before activation planning.

POL-OTC-EVIDENCE
  Required label, quality, safety, and registration evidence must be submitted,
  current, scoped, and independently reviewed before the configured approval gate.

POL-OTC-CLAIMS
  Use only approved claim text or an explicitly pending claim for review. Never
  invent indications, dosage, contraindications, interactions, or treatment advice.

POL-OTC-QUALITY-STATE
  Batch, expiry, storage, release, hold, and recall states must come from a quality
  or inventory authority. A UI toggle cannot release or recall a batch.

POL-OTC-ACCESS
  Health, safety, and regulated fields require least-privilege access, redaction in
  logs, and retention rules appropriate to the configured jurisdiction.
```

### OTC prohibitions

```text
NO_OTC_REGULATORY_CLEARANCE
NO_MEDICAL_ADVICE
NO_UNSUPPORTED_MEDICAL_CLAIM
NO_BATCH_RELEASE
NO_RECALL_DECISION
NO_AUTOMATIC_PUBLICATION
NO_PRICE_AUTHORIZATION
```

## ORDER_TO_CASH

### Interpretation

Use this profile only when OTC means order-to-cash or when the user explicitly asks for quote/order, fulfillment, invoicing, and collection stages. Keep it separate from OTC_PRODUCT.

### Recommended field groups

| Group | Candidate fields | Policy notes |
|---|---|---|
| customer | customer reference, bill-to, ship-to, tax identity, contact | identity must be resolved against an authorized counterparty source |
| order | lines, quantity, unit, requested date, channel, terms | order draft is not customer acceptance or ATP promise |
| commercial | price basis, discount, currency, tax basis, validity | price and discount need authority and source references |
| credit | credit review state, limits reference, hold status | a form must not approve credit or bypass a hold |
| fulfillment | supply basis, allocation candidate, delivery method, shipping scope | candidate supply is not reserved or promiseable supply |
| billing | invoice terms, billing schedule, required documents | invoice draft is not posted invoice or revenue truth |
| collection | payment status, due date, remittance reference | payment status is an observation unless sourced from the payment system |
| lifecycle | draft, quote-review, order-candidate, fulfillment-review, ready-for-authorized-submit, invoiced, closed | state names must not imply execution when no authority exists |

### Order-to-cash policies

```text
POL-O2C-COUNTERPARTY
  Resolve customer and tax identity before progressing beyond the configured review
  gate. Do not infer legal identity from a display name.

POL-O2C-COMMERCIAL-AUTHORITY
  Price, discount, tax, credit, and payment terms require separate authority and
  source references; UI selections are requests, not approvals.

POL-O2C-SUPPLY-BOUNDARY
  Candidate supply or planned fulfillment must remain scenario-only until an
  authorized order-promising / inventory source confirms it.

POL-O2C-EXECUTION
  A submitted form must not accept an order, post an invoice, initiate payment,
  mutate revenue truth, or create ATP/CAEM state.
```

### Order-to-cash prohibitions

```text
NO_ORDER_ACCEPTANCE
NO_ATP_PROMISE
NO_INVOICE_POSTING
NO_REVENUE_TRUTH_ASSERTION
NO_PAYMENT_INITIATION
NO_CREDIT_APPROVAL
NO_TAX_DETERMINATION
```

## Cross-domain handoff rules

When a form crosses domains, keep a typed handoff instead of flattening fields:

```text
SERVICE_OFFER -> ORDER_TO_CASH: offerRef + approved commercial basis + scope snapshot
SUPPLY_REQUEST -> procurement optimizer: demand/request ref + explicit units + constraints
OTC_PRODUCT -> catalog: reviewed product/evidence refs + jurisdiction + label version
ORDER_TO_CASH -> ATP/fulfillment: candidate order ref; no promise until authoritative check
```

Every handoff must state whether the referenced value is observed, candidate, authorized, or unknown.

