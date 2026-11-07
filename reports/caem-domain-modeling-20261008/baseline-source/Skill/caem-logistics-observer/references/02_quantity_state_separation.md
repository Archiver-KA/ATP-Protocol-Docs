# Quantity and State Separation

Preserve commercial/operational quantities independently when sourced: ordered, despatched, carrier-accepted, received, counted, inspected, accepted, rejected, damaged, returned and paid.

```text
ordered != despatched != carrier-accepted != received != inspected != accepted != rejected != returned != paid
```

Do not copy one stage into another. `WMS_QUANTITY != LEGAL_TITLE`; `RECEIVED_QUANTITY != ACCEPTED_QUANTITY`; `DAMAGED_QUANTITY != REJECTED_QUANTITY`. Partial and split fulfilment remain first-class.
