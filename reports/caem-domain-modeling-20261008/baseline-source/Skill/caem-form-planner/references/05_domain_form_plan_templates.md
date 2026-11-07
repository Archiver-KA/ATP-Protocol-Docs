# Domain form-plan templates

Use these templates to create a first FormPlanPackage. They are field blueprints, not a mandate to collect every field. Remove fields that do not serve the stated process, and add unknowns/escalations where the local policy or authority source is missing.

## Common shell

Every domain form should begin with:

| Order | Field/group | Purpose | Default |
|---:|---|---|---|
| 1 | form identity | stable formId, revision, sourceFormRefs | no business default |
| 2 | actor and scope | actor role, business unit, market/jurisdiction, process boundary | unknown until supplied |
| 3 | domain fields | fields from one selected profile | domain-specific |
| 4 | evidence | attachments/references, provenance, verification state | NOT_SUBMITTED |
| 5 | policy flags | requests for review or evaluation, not approvals | safe UI default only |
| 6 | lifecycle | draft, review, candidate next step | DRAFT |
| 7 | action intents | save draft, submit for review, request correction | no side effect |

Common action rules:

```text
SAVE_DRAFT           -> may preserve an incomplete candidate record
SUBMIT_FOR_REVIEW    -> requires completeness and scope checks
APPROVE_*            -> named reviewer decision; not performed by this Skill
ACTIVATE / PUBLISH   -> only a separately authorized workflow may execute it
```

## Service form blueprint

### Intended purpose

Create a candidate service offer for internal review, capacity analysis, pricing review, and possible future listing or booking.

### Fields

| Group | Field key | Component | Requiredness | Policy refs |
|---|---|---|---|---|
| identity | identity.serviceKey | input | REQUIRED | POL-SVC-SCOPE |
| identity | identity.name | input | REQUIRED | POL-SVC-SCOPE |
| identity | identity.version | input | REQUIRED | lifecycle/version policy |
| identity | identity.ownerRef | reference_picker | REQUIRED | POL-SVC-PRIVACY |
| classification | classification.serviceType | select | REQUIRED | domain taxonomy policy |
| classification | classification.deliveryMode | radio_group | REQUIRED | POL-SVC-CAPACITY |
| scope | scope.description | textarea | REQUIRED | POL-SVC-SCOPE |
| scope | scope.inclusions | textarea | REQUIRED | POL-SVC-SCOPE |
| scope | scope.exclusions | textarea | CONDITIONAL | POL-SVC-SCOPE |
| scope | scope.deliverables | textarea | REQUIRED | POL-SVC-SCOPE |
| operations | operations.location | reference_picker | CONDITIONAL | POL-SVC-CAPACITY |
| operations | operations.hours | object | CONDITIONAL | POL-SVC-CAPACITY |
| operations | operations.leadTime | quantity_input | CONDITIONAL | POL-SVC-SLA |
| capacity | capacity.providerRef | reference_picker | CONDITIONAL | POL-SVC-CAPACITY |
| capacity | capacity.basis | select | CONDITIONAL | POL-SVC-CAPACITY |
| commercial | commercial.pricingModel | select | REQUIRED | POL-SVC-PRICE |
| commercial | commercial.currency | select | CONDITIONAL | POL-SVC-PRICE |
| commercial | commercial.unit | select | CONDITIONAL | POL-SVC-PRICE |
| commercial | commercial.taxRequest | switch | OPTIONAL | tax evaluation policy |
| evidence | evidence.certifications | file_list | CONDITIONAL | evidence verification policy |
| evidence | evidence.termsRef | file | CONDITIONAL | POL-SVC-SCOPE |
| lifecycle | lifecycle.status | select | REQUIRED | lifecycle policy |
| action | action.submitForReview | hidden/action | OPTIONAL | execution boundary |

Service transition minimum:

```text
DRAFT -> PENDING_REVIEW
  Requires identity, scope, pricing basis when applicable, and actor scope.
  Unknown capacity remains an escalation.
  Prohibits booking, capacity reservation, SLA commitment, and publication.
```

## Supply request form blueprint

### Intended purpose

Capture a complete demand/request for goods or services so an authorized procurement workflow can review sourcing options.

### Fields

| Group | Field key | Component | Requiredness | Policy refs |
|---|---|---|---|---|
| identity | identity.requestKey | input | REQUIRED | POL-SUP-REQUEST-COMPLETENESS |
| identity | identity.requesterRef | reference_picker | REQUIRED | POL-SUP-SEPARATION-OF-DUTIES |
| identity | identity.businessUnit | reference_picker | REQUIRED | POL-SUP-REQUEST-COMPLETENESS |
| identity | identity.costCenter | input | CONDITIONAL | commercial policy |
| scope | scope.itemOrService | textarea | REQUIRED | POL-SUP-REQUEST-COMPLETENESS |
| scope | scope.specificationRef | file_list | CONDITIONAL | evidence policy |
| scope | scope.category | select | REQUIRED | taxonomy policy |
| quantity | quantity.amount | quantity_input | REQUIRED | POL-SUP-REQUEST-COMPLETENESS |
| quantity | quantity.unit | select | REQUIRED | POL-SUP-REQUEST-COMPLETENESS |
| quantity | quantity.packMultiple | quantity_input | CONDITIONAL | quantity policy |
| timing | timing.needBy | date_picker | REQUIRED | timing policy |
| timing | timing.urgencyReason | textarea | CONDITIONAL | review policy |
| destination | destination.locationRef | reference_picker | REQUIRED | logistics policy |
| destination | destination.incoterm | select | CONDITIONAL | comparability policy |
| commercial | commercial.budgetBasis | currency_input | CONDITIONAL | POL-SUP-PRICE-COMPARABILITY |
| commercial | commercial.currency | select | CONDITIONAL | POL-SUP-PRICE-COMPARABILITY |
| supplier | supplier.candidateRefs | combobox | OPTIONAL | POL-SUP-SUPPLIER-STATUS |
| supplier | supplier.soleSourceRationale | textarea | CONDITIONAL | POL-SUP-SEPARATION-OF-DUTIES |
| evidence | evidence.quoteRefs | reference_picker | CONDITIONAL | POL-SUP-PRICE-COMPARABILITY |
| approval | approval.reviewRole | read_only | SYSTEM_DERIVED | POL-SUP-SEPARATION-OF-DUTIES |
| lifecycle | lifecycle.status | select | REQUIRED | lifecycle policy |
| action | action.submitForSourcing | hidden/action | OPTIONAL | POL-SUP-NO-EXECUTION |

Supply transition minimum:

```text
DRAFT -> SUBMITTED
  Requires item/service, specification, quantity, unit, need-by basis, destination,
  requester, and configured approval scope.
  Candidate suppliers and quotes remain references only.
  Prohibits supplier award, PO/order submission, reservation, payment, and send.
```

## OTC product form blueprint

### Intended purpose

Create a candidate OTC product record for quality/regulatory/catalog review under a specified market or jurisdiction. This is not medical advice or regulatory clearance.

### Fields

| Group | Field key | Component | Requiredness | Policy refs |
|---|---|---|---|---|
| identity | identity.productKey | input | REQUIRED | POL-OTC-IDENTITY |
| identity | identity.brandName | input | REQUIRED | POL-OTC-IDENTITY |
| identity | identity.labelVersion | input | REQUIRED | POL-OTC-EVIDENCE |
| scope | scope.market | select | REQUIRED | POL-OTC-JURISDICTION |
| scope | scope.jurisdiction | select | REQUIRED | POL-OTC-JURISDICTION |
| classification | classification.productClass | select | REQUIRED | POL-OTC-JURISDICTION |
| composition | composition.activeIngredients | object | REQUIRED | POL-OTC-IDENTITY |
| composition | composition.strength | quantity_input | REQUIRED | POL-OTC-IDENTITY |
| composition | composition.dosageForm | select | REQUIRED | POL-OTC-IDENTITY |
| composition | composition.packSize | quantity_input | REQUIRED | POL-OTC-IDENTITY |
| use | use.approvedClaimText | textarea | CONDITIONAL | POL-OTC-CLAIMS |
| use | use.warningsRef | file/reference | REQUIRED | POL-OTC-CLAIMS |
| quality | quality.batchOrLot | input | CONDITIONAL | POL-OTC-QUALITY-STATE |
| quality | quality.expiry | date_picker | CONDITIONAL | POL-OTC-QUALITY-STATE |
| quality | quality.storage | textarea | CONDITIONAL | POL-OTC-QUALITY-STATE |
| regulatory | regulatory.registrationRef | reference_picker | CONDITIONAL | POL-OTC-EVIDENCE |
| regulatory | regulatory.authorityRef | reference_picker | CONDITIONAL | POL-OTC-EVIDENCE |
| evidence | evidence.label | file | REQUIRED | POL-OTC-EVIDENCE |
| evidence | evidence.qualityRelease | file | CONDITIONAL | POL-OTC-EVIDENCE |
| evidence | evidence.safetyNotice | file | CONDITIONAL | POL-OTC-EVIDENCE |
| commercial | commercial.price | currency_input | OPTIONAL | price authority policy |
| lifecycle | lifecycle.status | select | REQUIRED | quality/regulatory lifecycle policy |
| action | action.submitForReview | hidden/action | OPTIONAL | execution boundary |

OTC transition minimum:

```text
DRAFT -> QUALITY_REVIEW or REGULATORY_REVIEW
  Requires market/jurisdiction and identity/composition fields.
  Missing or expired evidence remains a gate or escalation.
  No generated claim, dosage, contraindication, release, recall, or publication.
```

## Order-to-cash form blueprint

Use only when the process is explicitly order-to-cash, not when the product itself is OTC.

| Group | Field key | Component | Requiredness | Policy refs |
|---|---|---|---|---|
| customer | customer.counterpartyRef | reference_picker | REQUIRED | POL-O2C-COUNTERPARTY |
| customer | customer.billToRef | reference_picker | CONDITIONAL | POL-O2C-COUNTERPARTY |
| order | order.lines | object | REQUIRED | POL-O2C-COMMERCIAL-AUTHORITY |
| order | order.requestedDate | date_picker | CONDITIONAL | POL-O2C-SUPPLY-BOUNDARY |
| commercial | commercial.priceBasis | reference_picker | REQUIRED | POL-O2C-COMMERCIAL-AUTHORITY |
| commercial | commercial.discountRequest | currency_input | OPTIONAL | POL-O2C-COMMERCIAL-AUTHORITY |
| credit | credit.reviewStatus | read_only | SYSTEM_DERIVED | POL-O2C-COMMERCIAL-AUTHORITY |
| fulfillment | fulfillment.supplyBasis | reference_picker | CONDITIONAL | POL-O2C-SUPPLY-BOUNDARY |
| billing | billing.termsRequest | select | CONDITIONAL | POL-O2C-COMMERCIAL-AUTHORITY |
| lifecycle | lifecycle.status | select | REQUIRED | POL-O2C-EXECUTION |

The safe candidate endpoint is order-candidate or ready-for-authorized-submit. It is not accepted order, ATP promise, posted invoice, revenue truth, or payment.

## Policy bundle selection

Choose the smallest bundle that covers the form:

| Form type | Required baseline policies | Add when applicable |
|---|---|---|
| service | scope, capacity, SLA, price, privacy | evidence, booking, subscription, customer data |
| supply | completeness, separation of duties, supplier status, price comparability, no execution | quality, logistics, import/export, risk |
| OTC product | jurisdiction, identity, evidence, claims, quality state, access | batch, recall, cold chain, channel |
| order-to-cash | counterparty, commercial authority, supply boundary, execution | credit, tax, invoice, collection |

Every bundle must carry source/basis references and explicit unknown behavior. Local thresholds, approval limits, and jurisdictional requirements must be injected as configuration; these templates do not invent them.

## Implementation handoff

A completed plan should hand an implementation team:

```text
fieldGroups[] with stable fieldKey values
optionCatalogs[] with machine values and labels
policies[] bound to fields and transitions
validationRules[] separated by UI/API/workflow/review layer
evidenceRequirements[] with verification state
reviewGates[] with owner and missing behavior
lifecycle.transitions[] with action intents
prohibitedEffects[] and authorityEffect = NONE
```

