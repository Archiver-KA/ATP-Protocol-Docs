# Product & Procurement Disputes

## Existing CAEM semantics

Use roles:

`BUYER`, `SELLER`, `PAYER`, `REFUND_BENEFICIARY`, `DELIVERY_PARTY`,
`DESPATCH_PARTY`, `CARRIER`, `INSPECTOR`, `ACCEPTANCE_AUTHORITY`.

Preserve:

```text
ordered != despatched != received != accepted
```

## Dispute decomposition

Common claims:

- physical possession before dispatch;
- goods identity;
- contract conformity;
- packed quantity;
- carrier physical acceptance;
- shipment weight;
- transit;
- destination arrival;
- receipt;
- inspection;
- acceptance;
- return shipment;
- return receipt.

## Evidence

- contract / PO;
- invoice;
- packing list;
- carrier primary records;
- warehouse records;
- inspection report;
- signed receipt/acceptance;
- serial/batch/lot evidence;
- challenge-generated media.

## Boundary

Do not infer legal title, customs status, statutory compliance, legal risk-of-loss allocation, or physical truth from a single party-created record.
