# Offer term normalization

Extract each material commercial dimension separately. Preserve raw text/value before normalization. A normalization MUST record transformation basis and source refs.

Core boundary:

```text
PARSED_TERM != APPROVED_TERM
MISSING_TERM != ZERO_VALUE
OMITTED_TERM != WAIVED_TERM
```
