# Form contract and UI mapping

This reference turns the supplied ProductCreateForm pattern into a reusable implementation contract. It describes what can be extracted from UI code and what must be supplied by domain policy.

## Observed source pattern

The source form contains these meaningful UI patterns:

| Source pattern | Extracted planning meaning | Required boundary |
|---|---|---|
| ProductSelectOption<TValue> | typed option catalog with stable value, label, description, optional visual color | color and label are presentation; only value is a candidate machine key |
| union types such as ProductStatusValue | constrained value set | a value set does not authorize a transition |
| DEFAULT_PRODUCT_VALUES | sample values used to render a usable form | defaults are not approved price, stock, SKU, or product truth |
| FileMetadata[] | initial attachment metadata and preview | upload metadata is not evidence verification or copyright clearance |
| FieldSet, FieldGroup, ProductRow | semantic and layout grouping | visual grouping must not silently change policy scope |
| OptionSelect, radio group, combobox | single/multiple selection controls | user selection is not approval or entitlement |
| Switch for inventory/tax | explicit boolean flags | tax/inventory semantics need server-side policy and an authority source |
| Save Draft | draft action intent | no publication, reservation, order, or external send |
| Create Product | candidate submit intent | must map to a review/validation boundary, not automatic activation |
| setTimeout and toast | demo feedback | not persistence, audit evidence, or workflow completion |

## Canonical field record

Use a record like this in the plan. Values are illustrative only.

```json
{
  "fieldKey": "commercial.unitPrice",
  "label": "Unit price",
  "description": "Candidate price entered for review.",
  "dataType": "currency",
  "component": "currency_input",
  "group": "commercial",
  "requiredness": "CONDITIONAL",
  "valueSource": "USER_INPUT",
  "defaultSemantics": "NO_DEFAULT",
  "sensitivity": "FINANCIAL",
  "optionCatalogRef": null,
  "validation": {
    "currencyRequired": true,
    "min": 0,
    "requiresBasisRef": true,
    "unknownBehavior": "ESCALATE"
  },
  "policyRefs": ["POL-COM-PRICE-BASIS", "POL-COM-PRICE-AUTHORITY"]
}
```

The schema for this record is form-field.schema.json.

## What to extract from a TypeScript form

### Types and option catalogs

Extract union types and option arrays into a catalog with:

```text
catalogId
value
label
description
color? / presentation metadata
deprecated? / effective dates when supplied
policyRefs
```

Do not use a translated label as an identifier. Do not silently reuse a product category as a service category or a regulated product class. If an option has domain consequences, attach a policy reference and a transition check.

### Defaults

Classify every default as one of:

```text
NO_DEFAULT
EXAMPLE_ONLY
SAFE_UI_DEFAULT
AUTHORIZED_DEFAULT
```

The values in DEFAULT_PRODUCT_VALUES are EXAMPLE_ONLY unless an authorized catalog or policy source explicitly says otherwise. A demo inventory quantity must never become available inventory. A demo price must never become an authorized price. A demo status must never become an active lifecycle state.

### Uploads

Convert FileMetadata into an evidence requirement or media attachment spec:

```text
attachmentKey
purpose
acceptedMimeTypes
maxFiles / maxSize
provenance
retentionClass
verificationState
requiredForTransitions[]
redactionRequired?
```

Recommended verification states:

```text
NOT_SUBMITTED
SUBMITTED_EVIDENCE
PENDING_REVIEW
VERIFIED
REJECTED
EXPIRED
CONFLICTED
```

An image preview proves only that a file can be rendered. It does not prove product identity, ownership, safety, regulatory status, or truth of a claim.

### Field groups and rows

Use the visual groups from the source as a starting point, then normalize them to semantic groups:

```text
identity
classification
description
commercial
quantity / capacity
operations / fulfillment
evidence
policy flags
collections / relationships
lifecycle
```

Layout hints such as align="start" are not policy. A hint or helper sentence may explain a rule but must link to the rule instead of becoming the only enforcement mechanism.

### Switches and booleans

For each switch ask:

```text
Is it a user preference or a business assertion?
What source authorizes the value?
What fields become required when true?
What transition is blocked when false or unknown?
Which server/workflow layer enforces it?
```

Examples:

- trackInventory = true may require a stock source and unit; it does not create a reservation.
- chargeTax = true may request tax evaluation; it does not determine a rate or legal tax obligation.
- requiresCapacityCheck = true may add a review gate; it does not reserve capacity.

### Actions and side effects

Model each button as an action intent with:

```text
actionId
label
sourceControl
targetState?
preconditions[]
policyRefs[]
requiredReviewRole?
authorityEffect = NONE
prohibitedEffects[]
```

Typical mapping:

| UI action | Form-plan intent | Safe target |
|---|---|---|
| Save Draft | SAVE_DRAFT | DRAFT |
| Submit / Create | SUBMIT_FOR_REVIEW | SUBMITTED or PENDING_REVIEW |
| Approve | APPROVE_FOR_LISTING | configured approved state, never implicit activation |
| Publish / Activate | ACTIVATE | only if an independent authority and all gates exist; this Skill plans the gate only |

If the source code calls a local timeout, shows a toast, or uses a hard-coded success message, classify it as a UI simulation. It is not a reliable signal that the record was persisted or approved.

## Form-plan naming rules

Use stable names:

```text
domain.formPurpose.fieldGroup.fieldName
```

Examples:

```text
service.offer.identity.name
supply.request.quantity.amount
otc.product.regulatory.registrationRef
orderToCash.order.credit.creditStatus
```

Avoid names that encode implementation details (form-12-*) as the domain contract. The UI may derive element IDs from stable field keys, but the policy and API contract must not depend on CSS or DOM IDs.

## Boundary checklist

Before finalizing a form plan, confirm:

- every default is classified;
- every option has a stable machine value;
- every financial/regulated/capacity/supplier assertion has a basis or remains unknown;
- every upload has a verification state;
- every button has an action intent and authority boundary;
- conditional fields and transitions are explicit;
- domain-specific policies are not represented only by labels, colors, or client-side checks.

