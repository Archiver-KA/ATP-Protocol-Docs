---
name: caem-logistics-observer
description: Ingest and normalize carrier, TMS, WMS, warehouse, shipment, tracking, telematics and related operational events into source-bound OperationalObservation records. Preserve event provenance, quantity/state separation, contradictions, staleness and uncertainty without creating physical truth, legal title, commercial acceptance, supplier performance truth, or CAEM/ATP state mutations.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  caem-atomizer: "caem-atomizer@0.2.0"
  procurement-optimizer: "caem-procurement-optimizer@0.1.0"
  status: "research-derived"
---

# CAEM Logistics Observer

## Purpose

Transform external logistics and warehouse feeds into non-authoritative operational observations that can inform applications, analytics and dispute evidence workflows without directly changing commercial truth.

```text
carrier / TMS / WMS / warehouse / telematics / shipment feed
        ↓
source authentication metadata + raw event preservation
        ↓
event normalization without lifecycle mutation
        ↓
identity / shipment / line / quantity correlation
        ↓
deduplication + ordering + staleness checks
        ↓
contradiction and exception surfacing
        ↓
OperationalObservation[]
        ↓
LogisticsObserverPackage
        ↓
authorized application / analytics / dispute evidence workflow
```

This Skill observes. It does not create delivery truth, acceptance truth, legal title, custody truth, supplier performance truth, dispute decisions, settlement effects, or ATP lifecycle transitions.

## Dependencies

```text
caem-commercial-shared@0.1.0
caem-atomizer@0.2.0
caem-procurement-optimizer@0.1.0
CAEM IR 0.2
ATP 1.0.0
```

Shared record used: `OperationalObservation`.

## Non-negotiable invariants

1. `LOGISTICS_EVENT != ATP_STATE`.
2. `OPERATIONAL_OBSERVATION != PHYSICAL_TRUTH`.
3. `EXTERNAL_STATUS != COMMERCIAL_STATE`.
4. `WMS_QUANTITY != LEGAL_TITLE`.
5. `WAREHOUSE_RECEIPT != LEGAL_TITLE`.
6. `INVENTORY_ON_HAND != ASSET_ENTITLEMENT`.
7. `TRACKING_STATUS != COMMERCIAL_ACCEPTANCE`.
8. `DELIVERED_SCAN != ACCEPTED_GOODS`.
9. `DELIVERY_REPORTED != VERIFIED_DELIVERY`.
10. `POD_ARTIFACT != ACCEPTANCE_AUTHORITY`.
11. `CARRIER_HANDOFF != BUYER_RECEIPT`.
12. `PICKED_UP != DESPATCHED` unless the source semantics explicitly establish the same event for the scoped record.
13. `DESPATCHED != RECEIVED`.
14. `RECEIVED != INSPECTED`.
15. `INSPECTED != ACCEPTED`.
16. `ACCEPTANCE_REPORTED != AUTHORIZED_ACCEPTANCE`.
17. `REJECTION_REPORTED != AUTHORIZED_REJECTION`.
18. Preserve `ordered != despatched != carrier-accepted != received != inspected != accepted != rejected != returned != paid` when source material distinguishes them.
19. `COUNTED_QUANTITY != RECEIVED_QUANTITY` unless the source explicitly defines it that way.
20. `RECEIVED_QUANTITY != ACCEPTED_QUANTITY`.
21. `DAMAGED_QUANTITY != REJECTED_QUANTITY`.
22. `RETURNED_QUANTITY != REFUNDED_QUANTITY`.
23. `GPS_POSITION != CUSTODY`.
24. `GEOFENCE_ENTRY != DELIVERY`.
25. `LOCATION_UPDATE != DELIVERY_COMPLETION`.
26. `ETA != DELIVERY_COMMITMENT`.
27. `ETA_UPDATE != CONTRACT_AMENDMENT`.
28. `DELAY_REPORTED != BREACH`.
29. `DAMAGE_REPORTED != BREACH`.
30. `LOSS_REPORTED != LEGAL_LOSS`.
31. `EXCEPTION_REPORTED != DISPUTE`.
32. `CUSTOMS_STATUS != LEGAL_TITLE`.
33. `CUSTOMS_RELEASE_REPORTED != ATP_FINALITY`.
34. `SOURCE_EVENT_TIME != INGEST_TIME`; preserve both when available.
35. Missing event time MUST NOT be silently replaced by ingest time as if it were occurrence time.
36. `LATE_EVENT != CURRENT_STATE`.
37. `OUT_OF_ORDER_EVENT != STATE_ROLLBACK`.
38. An older event arriving later MUST remain older unless the source issues an explicit correction/supersession.
39. Duplicate detection MUST be scoped by source-system namespace and stable event identity or deterministic fingerprint.
40. Deduplication MUST NOT erase materially different payloads that share a loose identifier.
41. `CORRELATED_EVENT != SAME_PHYSICAL_OBJECT` unless correlation evidence supports that mapping.
42. Shipment/order/line/container/pallet/lot identifiers MUST remain distinct.
43. Quantity unit conversions MUST preserve original value, original unit and conversion basis.
44. Unknown or incompatible units MUST NOT be summed.
45. Partial shipment and split shipment events MUST remain independently traceable.
46. A status-mapping table is analytical configuration, not evidence that the source-native status has the mapped commercial meaning.
47. External webhook/API/socket authenticity metadata MAY improve provenance but MUST NOT create substantive commercial truth.
48. A trusted integration endpoint MAY still emit stale, incorrect, duplicated or incomplete data.
49. Source-system edits/corrections MUST preserve lineage to the superseded observation when detectable.
50. Material contradictions across carrier, warehouse, seller, buyer or sensor sources MUST remain visible.
51. Conflicting quantities MUST NOT be silently averaged.
52. Conflicting timestamps MUST NOT be silently reconciled into one time.
53. A source-controlled party assertion MUST retain its party-controlled characteristic.
54. `AI_CLASSIFICATION != SOURCE_EVENT`.
55. `ANOMALY_SCORE != FRAUD`.
56. `RISK_SIGNAL != DISPUTE_DECISION`.
57. Operational observations MAY inform `caem-supply-risk-analytics` or `caem-dispute-assurance`; they MUST NOT decide either workflow.
58. Shared `OperationalObservation.recordClass` MUST remain `OBSERVATION`.
59. Shared `OperationalObservation.atomEffect` MUST remain `NONE`.
60. Every output MUST preserve `authorityEffect = NONE`.
61. No observation may directly trigger offer acceptance/rejection, supplier award/exclusion, order creation, payment, escrow, asset allocation, settlement, resolution decision, CAEM mutation or ATP mutation.
62. Legal title, risk-of-loss, statutory customs status, product compliance, product safety and legal delivery conclusions remain outside this Skill.

## Input

Use `LogisticsObserverRequest`:

```text
requestId
sourceSystemRefs[]
rawEventRefs[]
caemContextRefs[]
atpAtomRefs[]
procurementPlanRefs[]
correlationHints[]
statusMappingProfileRef?
allowedEventClasses[]
observationWindow?
```

Unknown source identity, event identity, event time, object mapping, quantity, unit, location semantics, status semantics or authority remains unknown.

## Workflow

### 1. Preserve source event before normalization

For each source event preserve, when available:

```text
source system / connector
source account or tenant scope
external event ID
source-native event type/status
source-native object IDs
event occurrence time
provider update time
ingest/received time
raw payload or immutable payload reference
payload hash/fingerprint
source refs
source-control characteristic
authentication / signature verification metadata
```

A hash proves payload equality relative to the hashed bytes; it does not prove the event happened in the physical world.

### 2. Build `OperationalEventEnvelope`

Normalize transport mechanics, not commercial truth. Allowed normalized event classes include:

```text
PICKUP_SCHEDULED
PICKUP_REPORTED
DESPATCH_REPORTED
CARRIER_ACCEPTED_REPORTED
IN_TRANSIT_REPORTED
ARRIVED_AT_FACILITY
DEPARTED_FACILITY
OUT_FOR_DELIVERY
DELIVERY_ATTEMPTED
DELIVERY_REPORTED
RECEIPT_REPORTED
WAREHOUSE_RECEIPT_REPORTED
WAREHOUSE_COUNT_REPORTED
INSPECTION_REPORTED
ACCEPTANCE_REPORTED
REJECTION_REPORTED
RETURN_INITIATED_REPORTED
RETURNED_REPORTED
DAMAGE_REPORTED
LOSS_REPORTED
DELAY_REPORTED
ETA_UPDATED
LOCATION_UPDATED
CUSTOMS_STATUS_REPORTED
EXCEPTION_REPORTED
OTHER
UNKNOWN
```

The suffix `REPORTED` is intentional where the external source is reporting a potentially material event.

### 3. Correlate identities conservatively

Correlate events to CAEM/ATP context only with explicit identifiers or documented mapping evidence. Preserve distinct identifiers for:

```text
commercial order / atom
supplier order reference
shipment
consignment
tracking number
container
package / pallet
line item
SKU / product
lot / batch
warehouse receipt
inspection record
return
```

Fuzzy or inferred correlation must be labeled and must not create a definitive object link.

### 4. Preserve quantity dimensions independently

Maintain source-specific quantities such as:

```text
orderedQuantity
despatchedQuantity
carrierAcceptedQuantity
receivedQuantity
countedQuantity
inspectedQuantity
acceptedQuantity
rejectedQuantity
damagedQuantity
returnedQuantity
```

Only populate a dimension if the source actually supports that semantic meaning. Do not copy one quantity into adjacent stages merely to complete a record.

### 5. Event-time discipline

Keep occurrence time, provider-updated time and observer-ingest time separate. Detect late and out-of-order arrivals. Currentness is a query-time analytical property, not a reason to delete older evidence.

### 6. Deduplication and correction lineage

Use source-system namespace + external event ID when stable. Otherwise use a documented deterministic fingerprint over selected immutable fields. If two events share an ID but differ materially, emit a contradiction/correction candidate rather than silently dropping one.

### 7. Status mapping

Map source-native statuses only to normalized observation classes. Never map directly to ATP lifecycle states. Preserve raw status, mapping profile/version and mapping confidence/basis.

### 8. Contradiction detection

Surface material contradictions such as:

```text
carrier delivery reported but warehouse receipt absent
seller despatch quantity > carrier accepted quantity
warehouse count conflicts with receipt quantity
different delivery timestamps across independent sources
same tracking ID linked to incompatible shipments
accepted quantity exceeds received quantity
returned quantity exceeds accepted/received scoped quantity
```

A contradiction is not fraud, breach, dispute or settlement authority.

### 9. Produce shared `OperationalObservation`

Each shared record MUST preserve:

```text
recordClass = OBSERVATION
authorityEffect = NONE
atomEffect = NONE
externalSystem
externalEventId? 
eventType
sourceRefs[]
unknowns[]
assumptions[]
```

### 10. Escalation

Use explicit escalation labels when needed:

```text
REQUIRES_SOURCE_AUTHENTICATION
REQUIRES_OBJECT_CORRELATION
REQUIRES_QUANTITY_RECONCILIATION
REQUIRES_UNIT_CLARIFICATION
REQUIRES_EVENT_TIME_CLARIFICATION
REQUIRES_CURRENT_STATUS_REFRESH
REQUIRES_CARRIER_CONFIRMATION
REQUIRES_WAREHOUSE_CONFIRMATION
REQUIRES_INSPECTION_CONFIRMATION
REQUIRES_ACCEPTANCE_AUTHORITY_VERIFICATION
REQUIRES_CUSTOMS_OR_LEGAL_REVIEW
ESCALATE_TO_SUPPLY_RISK_ANALYTICS
ESCALATE_TO_DISPUTE_ASSURANCE
OUTSIDE_CURRENT_MANDATE
```

## Output

Default output is `LogisticsObserverPackage`:

```text
packageId
requestId
eventEnvelopes[]
operationalObservations[]
correlationFindings[]
quantityFindings[]
statusMappingFindings[]
deduplicationFindings[]
stalenessFindings[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
downstreamQuestions[]
stateMutationAuthority = NONE
acceptanceAuthority = NONE
titleAuthority = NONE
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_PHYSICAL_TRUTH_ASSERTION
NO_LEGAL_TITLE_ASSERTION
NO_COMMERCIAL_ACCEPTANCE
NO_COMMERCIAL_REJECTION
NO_SUPPLIER_AWARD
NO_AUTOMATIC_EXCLUSION
NO_PURCHASE_ORDER
NO_ORDER_SUBMISSION
NO_PAYMENT_INITIATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_SETTLEMENT_ACTION
NO_DISPUTE_DECISION
NO_RESOLUTION_DECISION
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_LIFECYCLE_TRANSITION
NO_CUSTOMS_OR_COMPLIANCE_CLEARANCE
NO_RISK_OF_LOSS_CONCLUSION
```

## Downstream

```text
ATP / authorized commercial context
        ↓
caem-logistics-observer
        ├──► caem-supply-risk-analytics
        └──► caem-dispute-assurance
```

Downstream consumers must treat these records as evidence/observations, not authoritative lifecycle state.

## Acceptance criteria

A valid v0.1 output MUST preserve source-native status and event IDs; preserve event time separately from ingest time; distinguish object identifiers; preserve quantity stages independently; keep late/out-of-order events; deduplicate conservatively; surface contradictions; keep source-controlled assertions marked; preserve shared `OperationalObservation` as observation-only; never infer legal title/physical truth/acceptance from WMS/carrier data; never mutate CAEM/ATP or cause payment/settlement/dispute effects; and preserve `authorityEffect = NONE` and `atomEffect = NONE`.
