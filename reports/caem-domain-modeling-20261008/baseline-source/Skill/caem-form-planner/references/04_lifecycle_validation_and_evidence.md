# Lifecycle, validation, and evidence

This reference makes form state transitions testable and keeps evidence, validation, and authority separate.

## Shared lifecycle vocabulary

Use only states required by the domain. These are planning vocabulary, not CAEM or ATP states:

```text
DRAFT
SUBMITTED
PENDING_REVIEW
NEEDS_CORRECTION
APPROVED_FOR_NEXT_STEP
SCHEDULED
ACTIVE
SUSPENDED
RECALLED
RETIRED
CANCELLED
```

ACTIVE must be scoped: active in the catalog, active for a jurisdiction, active for a channel, or active for a workflow. Do not let a generic active flag imply fulfillment, regulatory approval, or commercial commitment.

## Action intent contract

Every action must declare:

```text
actionId
sourceControl
intent
fromStates[]
toState?
preconditions[]
policyRefs[]
requiredEvidenceRefs[]
requiredRole?
idempotencyKey?
authorityEffect = NONE
prohibitedEffects[]
```

Suggested intents:

```text
SAVE_DRAFT
SUBMIT_FOR_REVIEW
REQUEST_CORRECTION
APPROVE_FOR_LISTING
APPROVE_FOR_SOURCING
SCHEDULE
ACTIVATE
SUSPEND
RECALL
RETIRE
```

The plan describes these intents; it does not execute them.

## Validation layers

### Field validation

Validate type, format, range, requiredness, unit, currency, option membership, file size/MIME, and date ordering. A valid shape does not establish truth or authority.

### Cross-field validation

Use cross-field rules for:

```text
quantity + unit + pack multiple
price + currency + validity + tax basis
service scope + capacity + location
ingredient + strength + dosage form + jurisdiction
customer identity + bill-to/ship-to + tax scope
state + required evidence + reviewer role
```

### Workflow validation

Check transition preconditions, role separation, evidence status/freshness, policy version, and external source availability. Keep the transition candidate-only if the authoritative system is missing.

### Human review

Use human review for contradictions, exceptions, regulated claims, quality/release, supplier exceptions, credit/tax exceptions, and policy conflicts. A model recommendation may assist review but cannot be an override.

## Evidence contract

An evidence item should preserve:

```text
evidenceId
kind
sourceRef / sourceSystem
sourceOwner?
capturedAt
effectiveAt?
expiresAt?
scope
hash or version when available
verificationState
reviewer?
contradictions[]
redaction / access class
```

The form may collect a file, URL, reference ID, or structured observation. The plan must distinguish:

```text
SUBMITTED_EVIDENCE
OBSERVED_SOURCE
AUTHORIZED_REFERENCE
VERIFIED_EVIDENCE
EXPIRED_EVIDENCE
CONFLICTED_EVIDENCE
```

Missing evidence stays missing. An image, PDF, checkbox, or user assertion cannot be upgraded to verified without the configured verification step.

## Freshness and expiry

Every time-sensitive field or evidence requirement should specify one of:

```text
no expiry known
valid until explicit date
refresh before transition
refresh on every submission
source-defined freshness window
```

Never invent a freshness window. If a source is stale and the form still allows drafting, label the output DRAFT_ONLY or REQUIRES_REFRESH.

## Sensitive data controls

Mark fields as PERSONAL, HEALTH, FINANCIAL, or REGULATED when applicable. The plan should state:

```text
purpose limitation
minimum collection
role-based visibility
redaction in logs and previews
retention / deletion owner
sharing boundary
```

Do not place secrets, health details, full payment credentials, or regulated documents in fixture data or success toasts.

## Test matrix for a form plan

At minimum test:

```text
missing required field -> no submit transition
missing unit/currency/jurisdiction -> unknown or escalation
invalid option value -> API validation failure
stale evidence -> refresh/escalation, not silent acceptance
conflicting evidence -> contradiction preserved
candidate supplier/capacity -> candidate-only
file upload -> submitted evidence, not verified evidence
Save Draft -> no activation/publication/execution
submit -> review gate, not external side effect
policy conflict -> visible conflict and named escalation
```

