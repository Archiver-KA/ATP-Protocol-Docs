# Resolution Output Contract

## Default output

`Resolution Evidence Package`

Required sections:

- case scope;
- atom reference;
- claims;
- evidence index;
- verification events;
- contradictions;
- findings;
- open questions;
- expert escalations;
- legal issues;
- resolver inputs;
- prohibited effects.

## Prohibited effects

```text
NO_DIRECT_ATP_STATE_MUTATION
NO_DIRECT_ESCROW_ACTION
NO_DIRECT_ASSET_ACTION
NO_LEGAL_FRAUD_DECLARATION
```

## Status

Preferred package statuses:

```text
OPEN
COLLECTING
VERIFYING
READY_FOR_REVIEW
READY_FOR_RESOLVER
CLOSED
```

These are off-chain evidence-case states only.

They are never ATP atom states.
