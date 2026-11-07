# Evidence Integrity & Provenance

## Principle

```text
provenance != substantive truth
```

Preserve:

- original bytes where available;
- evidence ID;
- receipt time;
- submitter;
- source identity;
- hash;
- transformations;
- custody events;
- correction/withdrawal events.

## Source verification

Verify source identity independently where material.

Examples:

```text
tracking screenshot -> carrier-side record
bank PDF -> settlement-side confirmation
warehouse receipt -> direct warehouse confirmation
```

## Derivatives

Analysis copies may be:

- redacted;
- translated;
- normalized;
- annotated;
- extracted.

Every derivative must reference the original and record the transformation.

## AI/media analysis

AI authenticity classifiers are signals only. They do not create authenticity truth.
