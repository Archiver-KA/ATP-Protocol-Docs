# CAEM Dispute Assurance

Version: `0.1.1`  
Status: research-derived  
Architecture: CAEM-native / ATP-compatible

## Purpose

Evidence-analysis Skill for commercial disputes involving goods, procurement, shipment, warehouse records, invoices, payments, inspection and returns.

The Skill produces a non-authoritative `Resolution Evidence Package`.

It does not mutate ATP state, move escrow, alter asset entitlement or become the dispute-resolution authority.

## Source-of-truth boundary

```text
CAEM -> commercial semantics
ATP -> execution truth
ResolutionManager -> authorized decision truth
Dispute Assurance -> evidence analysis
```

## Package

- `SKILL.md` — normative Skill behavior.
- `references/` — ATP/CAEM, domain and legal/evidence reference notes.
- `assets/schemas/` — deterministic structured-output schemas.
- `evals/fixtures.jsonl` — adversarial and normal-case fixtures.
- `scripts/validate_assurance_ir.py` — JSON Schema validator.
- `scripts/validate_fixture_set.py` — fixture invariant checks.
- `COMMERCIAL_ASSURANCE_RESEARCH_DISTILLATION_v0.1.md` — research distillation used for v0.1.
- `manifest.json` — package metadata.
- `SHA256SUMS.txt` — package file hashes.

## Integration invariant

```text
evidence
-> analysis
-> resolver package
-> authorized resolver
-> ResolutionManager
-> AtomCore
-> SettlementEngine
```

Never:

```text
evidence -> AI finding -> direct settlement
```

## v0.1.1 gap modules

- `counterparty_authorization_verification` — forwarded authority must be independently confirmed at the purported authorizer when material.
- `commodity_sampling_assay` — high-value/substitution-prone commodity composition requires proportionate independent sampling/assay when documents cannot establish composition.
- `documentary_credit_boundary` — factual document discrepancies remain separate from bank-payment and legal/fraud-exception consequences.

Regression coverage: `evals/fixtures.jsonl` includes six v0.1.1 gap fixtures; `evals/real_cases_v0.1.jsonl` remains the historical real-case regression set that motivated these controls.
