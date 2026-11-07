# Entity Resolution

## Objective
Map a discovered name/domain/contact to a bounded commercial entity identity without merging ambiguous entities.

## Core rules

```text
DISCOVERED_NAME != VERIFIED_ENTITY
SAME_NAME != SAME_ENTITY
DOMAIN_CONTROL != LEGAL_ENTITY_CONTROL
```

Prefer stable identifiers: official registration ID, jurisdiction, legal name, registered address and independently resolved official records. A domain, marketplace profile, email address or search result is supporting context only.

States: `VERIFIED`, `PARTIAL`, `UNRESOLVED`.

`VERIFIED` means only the scoped identity mapping is supported; it does not verify capability, authority, compliance or solvency.
