# Employment-Like Work & Confidentiality Boundary Profile

## Use when
Work arrangements resemble employment/contracting, or when contracts contain confidentiality/NDA obligations that test the boundary between commercially meaningful and directly machine-executable duties.

## Employment-like work
### Research basis
ILO employment-relationship guidance emphasizes that legal worker status depends on facts and applicable law, not merely the label chosen in a contract.

### Representable commercial facts
Declared role, duties, schedule/hours if stated, remuneration, service period, deliverables, expense rules, notice terms, declared benefits, approval authority.

### Mandatory guardrail

```text
contract says "independent contractor"
!= legal determination of non-employee status
```

Classify worker-status determination, statutory benefits, payroll/tax duties, minimum wage, dismissal rights, and labor-law compliance as `EXTERNAL_LEGAL_RULE` unless an authoritative external determination is supplied.

### AI-operated business
An AI may plan staffing or propose bounded service commitments under authority. It does not become the legal employer and cannot eliminate labor obligations by classification.

## Confidentiality / NDA
A non-disclosure obligation may be commercially binding but not directly observable or deterministically executable.

Recommended classification:

```text
standing confidentiality duty
= policy/legal obligation
= usually NON_ATOM until a concrete authorized remedy is materialized
```

A suspected disclosure is evidence, not an automatic breach decision. A designated authority/court/resolver may later create an accepted remedy basis.

## Common NDA fields
Confidential information definition, permitted use, exclusions, term, disclosure exceptions, return/destruction, remedy language.

## External boundaries
Legal worker classification; statutory employment obligations; trade-secret status; confidentiality breach; damages; injunctive relief; enforceability.

## Blockers
Attempt to encode legal status from label; attempt to auto-finalize NDA breach from raw monitoring; unbounded damages with no authorized determination.
