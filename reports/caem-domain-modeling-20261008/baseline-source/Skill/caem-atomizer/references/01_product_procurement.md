# Product & Procurement Profile

## Use when
Physical goods, purchase orders, inventory replenishment, multi-supplier procurement, shipping, receipt, inspection, replacement, returns, or order changes are involved.

## Research basis
OASIS UBL ordering/fulfilment semantics and UNCITRAL CISG sale-of-goods obligations support a model in which order, despatch, receipt, acceptance, payment, and remedies are distinct concepts. Partial and split fulfilment are normal.

## Roles
`BUYER`, `SELLER`, `PAYER`, `REFUND_BENEFICIARY`, `DELIVERY_PARTY`, `DESPATCH_PARTY`, `CARRIER`, `INSPECTOR`, `ACCEPTANCE_AUTHORITY`.

## Object fields
Product/SKU, specification, quantity, unit, batch/lot if material, delivery location, delivery window, quality/inspection rule.

## Typical obligations
- Buyer -> Seller: pay exact/bounded consideration.
- Seller -> Buyer/beneficiary: deliver quantity conforming to specification.
- Carrier -> designated party: transport/deliver.
- Seller -> Buyer: replace/refund/repair when an authorized remedy is triggered.

## Partial-performance rule
Never assume:

```text
ordered == despatched == received == accepted
```

Preserve each quantity when the source distinguishes them. A single order may materialize multiple delivery commitments.

## Finality guidance
Split delivery/payment/recovery when one portion can complete or fail independently. Do not use one global order outcome if separate lines or shipments have independent commercial meaning.

## Material changes
Presumptively material: product/specification, quantity, price, counterparty, delivery deadline, economically material destination, settlement asset, refund beneficiary.

## Evidence
Delivery receipt, inspection report, carrier event, warehouse receipt, signed acceptance. Evidence provenance must be retained; evidence is not direct commercial authority by default.

## External boundaries
Do not infer legal title, customs clearance, statutory product compliance, physical delivery truth, product safety, tax treatment, or legal risk-of-loss allocation.

## Common patterns
### Simple sale
`PAYMENT` reciprocal with `DELIVERY`.

### Partial shipment
Parent order/policy -> Shipment A + Shipment B; each may have local receipt/acceptance.

### Recurring restock
Standing procurement policy -> inventory trigger -> exact purchase atom(s).

### Multi-supplier split
One demand objective may generate separate supplier commitments; do not fabricate joint seller liability.

## Blockers
Unknown material specification; unresolved quantity; unresolved beneficiary/destination when required; no acceptance authority where settlement explicitly depends on acceptance.
