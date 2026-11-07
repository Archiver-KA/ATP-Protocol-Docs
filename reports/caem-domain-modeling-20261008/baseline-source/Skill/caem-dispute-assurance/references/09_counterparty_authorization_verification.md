# Counterparty Authorization Verification

## Purpose
Prevent a disputed party or intermediary from controlling both the authorization assertion and the source used to validate that assertion.

## Invariant

```text
FORWARDED_AUTHORIZATION != AUTHORIZER_VERIFIED_AUTHORIZATION
```

## Use when
Assignments, TPA/payment directions, amendments, releases, waivers, acceptance, beneficiary changes, settlement instructions, or other material authority is forwarded rather than obtained directly from the purported authorizer.

## Procedure
Preserve the presented record; independently resolve an authorizer-side channel; verify action-specific authority and exact terms; preserve the response; compare fields; emit only a claim-level finding.

Do not use contact details found only inside the contested record as independent verification unless authenticated by another trusted source. Operational control does not itself prove commercial/legal authority.

## ATP boundary
Verification supports a resolver/application decision. It does not mutate AtomCore, EscrowVault, AssetRegistry, or ResolutionManager state.
