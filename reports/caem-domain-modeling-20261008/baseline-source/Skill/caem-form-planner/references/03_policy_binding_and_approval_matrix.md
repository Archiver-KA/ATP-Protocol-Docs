# Policy binding and approval matrix

This reference defines how a form plan attaches policies to fields, actions, evidence, and lifecycle transitions.

## Policy record

Each material rule should be represented as a FormPolicy:

```json
{
  "policyId": "POL-SVC-CAPACITY",
  "domain": "SERVICE_OFFER",
  "category": "CAPACITY",
  "title": "Capacity must be evidence-backed",
  "fieldKeys": ["capacity.providerRef", "capacity.basis", "operations.slotPolicy"],
  "transitionRefs": ["SUBMIT_FOR_REVIEW", "APPROVE_FOR_LISTING"],
  "severity": "ESCALATE",
  "enforcementLayer": "WORKFLOW_AND_HUMAN_REVIEW",
  "rule": "Do not represent an estimate as reserved or promiseable capacity.",
  "requiredEvidence": ["CAPACITY_SOURCE"],
  "approvalRole": "SERVICE_OPERATIONS_REVIEWER",
  "unknownBehavior": "ESCALATE",
  "basisRefs": ["references/02_domain_profiles_service_supply_otc.md"],
  "authorityEffect": "NONE"
}
```

The machine schema is form-policy.schema.json.

## Policy categories

Use a category that explains why the control exists:

```text
DATA_QUALITY
IDENTITY
SCOPE
COMMERCIAL
PRICE
TAX
CAPACITY
SUPPLY
QUALITY
REGULATORY
SAFETY
PRIVACY
SECURITY
EVIDENCE
LIFECYCLE
SEPARATION_OF_DUTIES
EXECUTION_BOUNDARY
```

Do not create a policy merely to restate a label. A policy should change validation, evidence, routing, visibility, or transition behavior.

## Severity and unknown behavior

| Severity | Meaning | Typical unknown behavior |
|---|---|---|
| BLOCK | the requested transition or action cannot proceed | BLOCK_TRANSITION or ALLOW_DRAFT_ONLY |
| ESCALATE | a named reviewer or specialist must decide | ESCALATE |
| WARN | risk is visible; continuation depends on the domain policy | PRESERVE_UNKNOWN or WARN_ONLY |
| INFO | guidance with no gate | PRESERVE_UNKNOWN |

If a rule is material to safety, legal/regulatory scope, financial authority, identity, tax, capacity, supplier status, or execution, it must not be INFO without a documented reason.

## Enforcement layers

Use one or more explicit layers:

```text
UI                  feedback, formatting, conditional display
API                 schema, type, range, cross-field validation
WORKFLOW            transition and role gate
HUMAN_REVIEW        named reviewer or specialist decision
EXTERNAL_AUTHORITY  independent system or authority source
```

Client-side checks are never the only enforcement layer for a material policy. The plan should say where the definitive check occurs, even when that system is not yet implemented.

## Field binding

Bind policies at the narrowest stable scope:

```text
field policy       a field is missing, invalid, stale, sensitive, or unauthorized
group policy       related fields must be complete or mutually consistent
action policy      a button/action requires a gate or prohibits an effect
transition policy  state change needs evidence, role, freshness, or authority
domain policy      a rule applies to all forms in one domain
```

Prefer field keys over UI IDs. A policy bound to form-12-product-name will break when the component is reused; a policy bound to identity.name remains stable.

## Required policy dimensions

For every policy, preserve:

```text
policyId
domain
version / effective date when supplied
jurisdiction / market scope when material
fieldKeys and transitionRefs
rule text
severity
enforcementLayer
requiredEvidence
reviewer / approval role when needed
unknownBehavior
basisRefs / sourceRefs
authorityEffect = NONE
```

If scope or effective date is missing, do not pretend the rule is universal or current; add an escalation.

## Generic approval matrix

Numeric thresholds, approval limits, and role names are configuration inputs, not universal defaults. Use a matrix with explicit placeholders:

| Gate | Required before | Evidence | Decision owner | Missing behavior |
|---|---|---|---|---|
| completeness | submit | required fields and units | process owner | block draft submission |
| identity | review | authorized entity reference | master-data owner | escalate |
| commercial | quote/order/listing | price, currency, validity, tax basis | commercial authority | hold |
| capacity/supply | promise/list/fulfill | capacity or supply source | operations/ATP owner | keep candidate-only |
| quality/regulatory | OTC or regulated activation | scoped current evidence | quality/regulatory reviewer | block activation |
| privacy/security | collect/share sensitive data | purpose, access, retention | privacy/security owner | minimize or block |
| execution | external side effect | independent authorization | authorized application/principal | no-op from this Skill |

## Common bindings by domain

### Service

```text
service.scope.*           -> POL-SVC-SCOPE
service.capacity.*        -> POL-SVC-CAPACITY
service.commercial.*      -> POL-SVC-PRICE
service.sla.*             -> POL-SVC-SLA
service.evidence.*        -> evidence verification policy
```

### Supply

```text
supply.quantity.*         -> POL-SUP-REQUEST-COMPLETENESS
supply.supplier.*         -> POL-SUP-SUPPLIER-STATUS
supply.commercial.*       -> POL-SUP-PRICE-COMPARABILITY
supply.approval.*         -> POL-SUP-SEPARATION-OF-DUTIES
supply.action.submit      -> POL-SUP-NO-EXECUTION
```

### OTC product

```text
otc.jurisdiction.*        -> POL-OTC-JURISDICTION
otc.composition.*         -> POL-OTC-IDENTITY
otc.claims.*              -> POL-OTC-CLAIMS
otc.regulatory.*          -> POL-OTC-EVIDENCE
otc.quality.*             -> POL-OTC-QUALITY-STATE
otc.health.*              -> POL-OTC-ACCESS
```

### Order-to-cash

```text
o2c.customer.*            -> POL-O2C-COUNTERPARTY
o2c.commercial.*          -> POL-O2C-COMMERCIAL-AUTHORITY
o2c.fulfillment.*         -> POL-O2C-SUPPLY-BOUNDARY
o2c.action.submit         -> POL-O2C-EXECUTION
```

## Conflict and change handling

When policies conflict:

1. preserve both policy refs and the conflicting conditions;
2. do not silently pick a convenient default;
3. route the conflict to the named authority or policy owner;
4. keep the affected transition blocked or candidate-only until resolved.

When a policy changes, create a new plan revision with priorPackageRef, changed policy refs, effective date, and affected field/transition keys. Do not rewrite history by changing a label or default in place.

