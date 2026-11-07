# RWA & Tokenized Asset Profile

## Use when
Real-world or financial assets, tokenized claims, asset entitlements, custody, registries, transfer agents, eligibility restrictions, DvP, fractional interests, or corporate/asset rights are involved.

## Research basis
BIS/FSB/IOSCO tokenisation work distinguishes programmable representations/claims from underlying legal and financial assets and identifies legal, operational, custody, settlement, and regulatory constraints.

## Required truth separation

```text
commercial execution truth
!= asset-registry/custody truth
!= legal title/claim truth
```

## Roles
`BUYER`, `SELLER`, `ISSUER`, `ASSET_OWNER`, `CUSTODIAN`, `REGISTRY`, `TRANSFER_AGENT`, `BROKER`, `SETTLEMENT_AGENT`, `COMPLIANCE_AUTHORITY`, `BENEFICIAL_OWNER`.

## Object fields
Underlying asset, claim type, registry reference, token/representation, quantity/fraction, custody location, transfer restrictions, jurisdiction, rights/entitlements.

## Safe pattern
Commercial agreement -> payment commitment + authorized asset transfer instruction -> registry/custody action -> evidence/attestation -> commercial outcome.

## DvP
Payment and asset-transfer obligations may be reciprocal and placed in a proposed settlement group. This does not imply legal title is an AtomCore field.

## Transfer restrictions
Eligibility, whitelist, jurisdiction, investor status, holding period, transfer-agent approval, custody rules should be explicit constraints/authority checks. Their legal truth remains external unless a higher system defines authority.

## Prohibition
Never infer `token transferred => legal title transferred` without an explicit authoritative legal/registry basis.

## Corporate/asset cashflows
Dividends, coupons, rents, redemptions, or distributions may materialize as separate commitments when exact/bounded.

## Evidence
Registry attestation, custody statement, transfer-agent decision, corporate-action record.

## Blockers
Title/registry authority unresolved; transfer restriction unresolved; legal claim represented only by unauthoritative token metadata; unbounded or conflicting asset quantity.
