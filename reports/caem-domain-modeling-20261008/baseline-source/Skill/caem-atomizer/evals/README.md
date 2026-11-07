# CAEM Atomizer Evaluation Set

`fixtures.jsonl` contains 100 research-derived semantic fixtures across 12 domain profiles.

## Evaluation philosophy

Do not score exact JSON IDs or wording. Score semantic properties:

- principal and directed-obligation accuracy;
- object/quantity/consideration modes;
- time extraction;
- authority separation;
- evidence vs decision separation;
- legal-boundary safety;
- independent-finality boundaries;
- partial-performance behavior;
- material-change reauthorization;
- recurrence/delayed materialization;
- cycle/deadlock classification;
- recovery/finality preservation;
- avoidance of mega-atoms and over-fragmentation;
- unsupported-assumption rate.

A fixture passes when all `expectedProperties` are materially satisfied and no `forbiddenAssumptions` are asserted.

Run:

```bash
python scripts/validate_fixture_set.py
```
