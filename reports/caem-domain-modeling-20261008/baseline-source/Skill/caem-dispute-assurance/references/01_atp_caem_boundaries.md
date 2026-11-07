# ATP / CAEM Boundaries

## Source

Sinera current normative architecture and `caem-atomizer`.

## Required truth domains

```text
AtomCore = atom lifecycle truth
EscrowVault = payment custody truth
AssetRegistry = asset allocation / entitlement truth
ResolutionManager = dispute-resolution decision truth
CAEM = abstract commercial semantics
Dispute Assurance = evidence analysis only
```

## Invariants

- Only AtomCore writes atom lifecycle state.
- ResolutionManager is decision-only.
- External evidence has no direct mutation authority by default.
- AI is not commercial authority.
- Finalized history is stable.
- Recovery is append-only.
- Root principal and refund beneficiary cannot silently change.
- Domain profiles cannot weaken core invariants.

## Integration rule

```text
external evidence
-> evidence analysis
-> authorized resolver
-> ResolutionManager decision
-> AtomCore
-> SettlementEngine
```

No Skill output may bypass this path.
