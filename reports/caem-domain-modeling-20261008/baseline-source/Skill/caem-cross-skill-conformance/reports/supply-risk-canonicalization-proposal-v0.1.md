# Supply Risk Analytics Canonicalization Proposal v0.1

Status: **DECISION REQUIRED**  
Package: `caem-supply-risk-analytics@0.1.0`  
Canonical root: `null`  
Authority effect: `NONE`

## Purpose

This is a non-authoritative governance proposal produced by the cross-skill conformance suite. It does not select, rename, move, mutate, archive, or delete either candidate package root.

The current blocker is not a duplicate upload of identical bytes. Two roots claim the same package name/version while exposing different normative, schema, fixture, and validator contracts.

## Candidate identities

| Candidate | Root ID | Manifest ID | Created | Manifest bytes |
|---|---|---|---|---:|
| A | `1EBonYBu0kqq8m_oawIi8NtmZukaMSNiX` | `1SfrtWpjmxiVhAXnjQWTLUbi26bp2ibve` | 2026-08-14T09:43:11.120Z | 888 |
| B | `1rHke3CBtYCPsw-v1d5EocQGCZ572uscU` | `1hdndNwOmLxIagdxIE6JozujOgxiousfh` | 2026-08-14T09:59:28.593Z | 833 |

Both manifests claim the same `name`, `version = 0.1.0`, `caemIrVersion = 0.2`, `atpVersion = 1.0.0`, five core package dependencies, `references = 5`, `schemas = 3`, `fixtures = 20`, and `authorityEffect = NONE`.

Creation time, manifest size, or apparent completeness is evidence about artifacts, not authority to choose one.

## Full artifact-level diff

Each root lists 13 package files in `SHA256SUMS.txt`. There are nine common paths, and **all nine have different SHA-256 hashes**. Four reference paths are named differently on each side. Across the two checksum sets there are **zero identical SHA-256 values**.

Common paths with divergent bytes:

```text
README.md
SKILL.md
manifest.json
assets/schemas/risk-indicator.schema.json
assets/schemas/supply-risk-analytics-package.schema.json
assets/schemas/supply-risk-analytics-request.schema.json
evals/fixtures.jsonl
references/05_research_provenance.md
scripts/validate_supply_risk.py
```

Candidate A-only reference paths:

```text
references/01_risk_signal_and_scoring_boundary.md
references/02_concentration_dependency_exposure.md
references/03_operational_risk_trends.md
references/04_scenario_stress_testing.md
```

Candidate B-only reference paths:

```text
references/01_risk_taxonomy_scoring_boundary.md
references/02_concentration_exposure_analysis.md
references/03_operational_signal_interpretation.md
references/04_scenario_probability_uncertainty.md
```

Machine-readable per-path hashes are in `registry/supply-risk-canonicalization-diff.json`.

## Normative/API differences

### 1. Request contract

Candidate A requires package-specific context fields such as `counterpartyPackageRefs`, `sourcingPackageRefs`, `procurementPlanRefs`, `logisticsPackageRefs`, `exposureBasisRefs`, `portfolioScope`, and `scenarioProfileRefs`.

Candidate B requires `assessmentScope`, `subjectRefs`, generic `contextPackageRefs`, `timeHorizon`, `riskDimensions`, `scenarioDefinitions`, `sourceRefs`, and `authorityEffect = NONE`.

Both schemas set `additionalProperties = false`. Each requires fields that the other schema does not define. Therefore the request schemas are not mutually wire-compatible.

### 2. RiskIndicator probability policy

Candidate A pins:

```text
probabilityInterpretation = NONE
```

Candidate B permits:

```text
NOT_A_PROBABILITY
MODEL_DERIVED_ESTIMATE
SOURCE_STATED_ESTIMATE
```

and requires non-empty `probabilityBasisRefs[]` for the two estimate modes.

This is a normative policy fork: A forbids interpreted probabilities in v0.1; B permits bounded model/source-stated probability estimates with provenance.

### 3. RiskIndicator shape

Candidate A requires `subjectRefs[]`, `indicatorType`, and `scope`, and supports `methodRef` / `modelVersion`.

Candidate B requires scalar `subjectRef`, `metricName`, `scale`, `severity`, and `probabilityBasisRefs`.

Again, `additionalProperties = false` plus mutually unique required fields means the schemas are not interchangeable.

### 4. Package output contract

Candidate A requires:

```text
dependencyFindings
dataQualityFindings
scenarioAnalyses
mitigationExecutionAuthority = NONE
```

Candidate B instead requires:

```text
scenarioFindings
complianceAuthority = NONE
```

Both preserve `exclusionAuthority = NONE`, `disputeAuthority = NONE`, `stateMutationAuthority = NONE`, and `authorityEffect = NONE`, but their output schemas are not mutually valid.

### 5. Prohibited effects

The sets overlap on 16 guards but neither is a strict superset.

Candidate A has 23 total and uniquely includes:

```text
NO_AUTOMATIC_TERMINATION
NO_CAPACITY_RESERVATION
NO_CONTRACT_EXECUTION
NO_INVENTORY_RESERVATION
NO_LOSS_PROBABILITY_ASSERTION
NO_ORDER_REALLOCATION
NO_RFX_SEND
```

Candidate B has 25 total and uniquely includes:

```text
NO_BLACKLIST
NO_CONTRACT_AMENDMENT
NO_CONTRACT_TERMINATION
NO_OFFER_REJECTION
NO_ORDER_CANCELLATION
NO_ORDER_SUBMISSION
NO_PROBABILITY_ASSERTION_WITHOUT_MODEL
NO_RISK_OF_LOSS_CONCLUSION
NO_SANCTIONS_DETERMINATION
```

A silent choice would therefore silently change safety policy.

### 6. Fixture corpus

Both contain 20 cases, but the expected policy differs. Candidate A's valid-output fixture requires `probabilityInterpretation NONE` and includes silent weight-normalization, random-simulation, denominator-normalization, and direct PO-reallocation cases. Candidate B permits grounded probability estimates and adds negative-media, sanctions, country-risk, false-corroboration, automatic-dispute, and order-cancellation cases.

### 7. Validator implementation

Candidate A imports `Draft202012Validator`, calls `check_schema` for all three schemas, restricts fixture expectations to `PASS|REFUSE`, checks the exact 23-effect set, and asserts `probabilityInterpretation = NONE`.

Candidate B parses all three schema JSON files but the uploaded validator does not call JSON Schema meta-validation. It checks fixture count/ID uniqueness, five package authority fields, the exact 25-effect set, and request `authorityEffect = NONE`.

Neither validator should be silently substituted for the other.

### 8. Research provenance

Candidate A's manifest includes both `supplier-risk-management` and `risk-mitigation` research plus `CandidateAllocationPlan` context. Candidate B's manifest retains `supplier-risk-management` but emphasizes shared `RiskSignal`/`OperationalObservation`, counterparty research, and logistics context. The provenance sets are different.

## Compatibility verdict

```text
same package identity claim:       YES
same bytes:                        NO
same normative contract:           NO
request schema interchangeable:    NO
RiskIndicator interchangeable:     NO
package output interchangeable:    NO
same test policy:                  NO
same validator behavior:           NO
safe to alias silently:            NO
```

No Drive evidence reviewed by this step provides an independent authoritative release/governance record that pins either root ID. Downstream `caem-b2b-engagement@0.1.0` references `caem-supply-risk-analytics@0.1.0` by name/version, which does not resolve root identity.

## Governance options

**A — authorize candidate A.** An explicit maintainer/governance record designates root A as canonical `0.1.0`; candidate B is recorded as superseded/unreleased. Do not delete B until a separate retention decision authorizes cleanup.

**B — authorize candidate B.** Same process with root B canonical and A superseded/unreleased.

**NEW_VERSION — reconcile explicitly.** If no authoritative external release record proves which root was intended as `0.1.0`, keep the current identity blocked and publish a new explicitly reconciled version after reviewing the incompatible contracts. Do not mutate or silently merge either existing `0.1.0` root in place.

## Non-authoritative recommendation

If there is no authoritative release/root-pin record outside the evidence reviewed here, `NEW_VERSION` is the safest governance path. It avoids retroactively declaring one incompatible artifact to have always represented `0.1.0` based on timestamp, size, or apparent completeness.

This recommendation is not a canonicalization decision. `canonicalRootId` remains `null`.

## Required decision record

A blocker-clearing governance record should state at minimum:

```text
decisionId
decidedBy
decidedAt
selectedOption
canonicalRootIdOrNewVersionRootId
rationale
authoritativeReleaseEvidenceRefs
supersededRootHandling
checksumSnapshotRefs
downstreamMigrationOrCompatibilityDecision
```

`PACKAGE_IDENTITY_UNIQUENESS` may be cleared only when exactly one authorized package identity is unambiguous.
