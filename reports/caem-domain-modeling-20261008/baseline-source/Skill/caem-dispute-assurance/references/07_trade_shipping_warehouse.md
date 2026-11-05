# Trade, Shipping & Warehouse Verification

## Shipping

Do not collapse:

```text
label_created
carrier_accepted
in_transit
destination_arrival
recipient_received
contract_accepted
```

Independent checks should prioritize carrier-originated primary events.

Useful fields:

- shipment reference;
- first physical acceptance;
- origin;
- destination;
- measured weight;
- package/container/seal identifiers;
- timestamps.

## Warehouse

Decompose:

```text
document authenticity
issuer identity
physical holding
goods identity
quantity
control/release status
duplicate/conflicting claim
title/security interest
```

Warehouse confirmation may support holding but does not automatically determine title.

## Live challenge

Fresh nonce + randomized sampling may support present apparent possession.

It does not prove full-lot existence or historical shipment by itself.
