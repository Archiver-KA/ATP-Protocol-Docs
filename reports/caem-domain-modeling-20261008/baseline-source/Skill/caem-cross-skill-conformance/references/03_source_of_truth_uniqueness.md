# Source-of-Truth and Package Identity

A package MUST NOT be resolved by display name alone. The minimum identity tuple for this baseline is:

```text
(rootFolderId, manifest.name, manifest.version)
```

A checksum verifies bytes within one package root; it does not choose between two roots that both claim the same name/version. Canonical selection is an external governance/maintainer action and MUST NOT be inferred from creation time, modification time, file count, checksum presence, or apparent completeness.

## Current blocker

SINERA root contains two `caem-supply-risk-analytics@0.1.0` roots:

- `1EBonYBu0kqq8m_oawIi8NtmZukaMSNiX` — manifest `1SfrtWpjmxiVhAXnjQWTLUbi26bp2ibve`, 888 bytes.
- `1rHke3CBtYCPsw-v1d5EocQGCZ572uscU` — manifest `1hdndNwOmLxIagdxIE6JozujOgxiousfh`, 833 bytes.

The suite intentionally leaves `canonicalRootId = null` and marks baseline `BLOCKED`.

## Version-pin warning

`caem-atomizer@0.2.0` pins `caemIrVersion = 0.2` in its manifest but the current manifest does not contain an `atpVersion` field. This is a conformance warning, not authority to infer a version.
