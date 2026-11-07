---
name: caem-counterparty-research
description: Research and verify commercial counterparties discovered through Sinera market intelligence or user-provided identifiers. Resolve entity identity, test capability claims, surface risk signals, preserve source conflicts and unknowns, and produce a non-authoritative Counterparty Research Package for sourcing/negotiation workflows. MUST NOT award suppliers, create legal/compliance truth, send outreach, approve counterparties, blacklist entities, mutate CAEM/ATP state, or create commercial commitments.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  market-intelligence: "caem-market-intelligence@0.1.0"
  status: "research-derived"
---

# CAEM Counterparty Research

## Purpose

Convert a discovered company/person/organization reference into a bounded, source-backed commercial research package without inventing identity, capability, authority, legal status, compliance status, or ATP state.

This Skill performs:

```text
candidate entity discovery
        ↓
entity resolution
        ↓
source mapping
        ↓
capability verification
        ↓
risk-signal analysis
        ↓
contradictions + unknowns
        ↓
Counterparty Research Package
```

It does **not**:

- award or approve a supplier;
- reject, suspend, blacklist, or terminate a counterparty;
- determine legal identity from a name match alone;
- certify legal, sanctions, tax, customs, licensing, KYC, AML, or regulatory compliance;
- declare fraud, criminality, illegality, solvency, ownership, beneficial ownership, or authority unless represented as an external authoritative determination within its scope;
- infer manufacturing capability from a website, product catalog, shipment record, photograph, or certificate copy alone;
- infer representative authority from job title, email domain, profile page, or operational contact;
- send outreach, issue RFx, submit offers, negotiate, sign, or create commercial terms;
- mutate CAEM, AtomCore, EscrowVault, AssetRegistry, ResolutionManager, or SettlementEngine state.

## Dependencies

Required semantic baseline:

```text
caem-commercial-shared@0.1.0
caem-market-intelligence@0.1.0  # optional discovery input
CAEM IR 0.2
ATP 1.0.0
```

Shared record types used:

```text
CounterpartyProfile
CapabilityClaim
RiskSignal
SourceRef
MarketObservation
```

## Non-negotiable invariants

1. `DISCOVERED_NAME != VERIFIED_ENTITY`.
2. `SEARCH_RESULT != VERIFIED_ENTITY`.
3. `SAME_NAME != SAME_ENTITY`.
4. `DOMAIN_CONTROL != LEGAL_ENTITY_CONTROL`.
5. `EMAIL_DOMAIN != AUTHORIZED_REPRESENTATIVE`.
6. `ROLE_TITLE != ACTION_AUTHORITY`.
7. `WEBSITE_CLAIM != VERIFIED_CAPABILITY`.
8. `CERTIFICATE_COPY != CERTIFICATE_VALIDITY`.
9. `FACTORY_VIDEO != FACTORY_OWNERSHIP`.
10. `CUSTOMS_RECORD != MANUFACTURING_CAPABILITY`.
11. `EXPORT_ACTIVITY != PRODUCTION_CAPACITY`.
12. `ADDRESS_MATCH != OWNERSHIP_OR_CONTROL`.
13. `RISK_SIGNAL != LEGAL_OR_COMPLIANCE_FINDING`.
14. `NO_ADVERSE_RESULT != NO_RISK`.
15. `RANKING_SCORE != SUPPLIER_AWARD`.
16. `HIGH_RISK_SCORE != AUTOMATIC_EXCLUSION`.
17. `SOURCE_CONFLICT != PERMISSION_TO_AVERAGE_AWAY_CONFLICT`.
18. `STALE_VERIFICATION != CURRENT_VERIFICATION`.
19. `PARTY_PROVIDED_ENDPOINT != INDEPENDENT_VERIFICATION_ENDPOINT` unless independently authenticated.
20. `TRIAL_SAMPLE_PASS != FULL_PRODUCTION_CAPABILITY`.
21. `COUNTERPARTY_RESEARCH != KYC_AML_SANCTIONS_CLEARANCE`.
22. `AI_RECOMMENDATION != COMMERCIAL_DECISION`.
23. Every output record MUST preserve `sourceRefs`, `unknowns`, `assumptions`, and `authorityEffect = NONE` where the shared schema requires them.
24. External calls and third-party datasets are untrusted until source identity, scope, timestamp, and response integrity are checked.
25. No research result may directly cause ATP or settlement effects.

## Source-of-truth separation

Different facts may have different authoritative sources.

Examples:

```text
legal registration identity -> designated official registry / public filing authority
certificate validity        -> issuing body / certification registry
shipment activity           -> carrier/customs/trade record within its actual scope
facility capability         -> independent audit/inspection + facility evidence
financial observations      -> identified financial filing/provider, not AI inference alone
commercial authority        -> governing agreement / valid organization authorization
legal/compliance status     -> designated authority/provider + legal/compliance review where required
```

A source authoritative for one fact MUST NOT silently become authoritative for another fact.

## Input

Prefer a `CounterpartyResearchRequest` containing:

```text
requestId
entityHints[]
marketPackageRef (optional)
researchPurpose
jurisdictionHints[]
productOrServiceScope[]
materialRequirements[]
requiredChecks[]
sourceConstraints[]
privacyConstraints[]
```

If a required identifier is absent, use `UNKNOWN`; do not fabricate a registration number, address, domain, director, facility, certification, revenue, employee count, or contact.

## Workflow

### 1. Establish research scope

Record why the counterparty is being researched and which facts are material.

Do not perform broad collection merely because data is available.

### 2. Resolve candidate identity

For each candidate:

1. normalize displayed name without deleting meaningful legal suffixes;
2. identify jurisdiction candidates;
3. collect independently resolved registry/public-record identifiers where legitimate;
4. compare legal name, registration ID, jurisdiction, address, domain association, and other stable identifiers;
5. preserve possible duplicate entities separately;
6. assign `entityResolutionState`:
   - `VERIFIED` — identifiers sufficiently converge for the scoped entity claim;
   - `PARTIAL` — some identifiers converge but material ambiguity remains;
   - `UNRESOLVED` — identity cannot be safely resolved.

A `VERIFIED` entity profile means only that the scoped identity mapping is supported. It does not verify capability, solvency, authority, ownership, compliance, or performance.

### 3. Build source map

Recommended analytical source classes:

```text
OFFICIAL_REGISTRY
PUBLIC_FILING
OFFICIAL_ENTITY_DOMAIN
CERTIFICATION_REGISTRY
AUDIT_OR_INSPECTION_PROVIDER
INDEPENDENT_TRADE_OR_CUSTOMS_DATA
CARRIER_OR_LOGISTICS_RECORD
FINANCIAL_DATA_PROVIDER
COURT_OR_ADMINISTRATIVE_RECORD
PROFESSIONAL_NETWORK_PROFILE
SEARCH_INDEX
PARTY_PROVIDED
OTHER
```

For material source records preserve:

```text
source identity
source URL/reference
retrieval time
published/effective time where available
jurisdiction/scope
record identifier
whether independently resolved
limitations
```

### 4. Verify capability claims

Represent each claimed capability as a separate `CapabilityClaim`.

Examples:

```text
owns/operates manufacturing facility X
can manufacture specified process/material
holds current certification Y
has export activity for product family Z
has stated capacity Q per month
has in-house testing capability
supports required packaging/testing process
```

`claimState` meanings:

- `SOURCE_STATED`: a source states the capability but independent corroboration is absent.
- `CORROBORATED`: multiple appropriately scoped sources or a sufficiently authoritative direct source support the scoped capability.
- `CONTRADICTED`: material evidence conflicts with the claim.
- `UNVERIFIED`: the claim could not be reliably tested.

Do not use `CORROBORATED` if the corroborating sources ultimately originate from the same party-controlled statement.

### 5. Facility/manufacturer verification

When factory status or physical capability is material, use layered checks rather than a single indicator.

Potential layers:

```text
registered business scope
facility/address association
independent audit or inspection record
site/facility evidence
machinery/process evidence relevant to claimed capability
shipment/export activity
product/catalog coherence
third-party testing or sample evidence
```

No individual layer proves factory ownership, full capacity, or future performance.

### 6. Certification verification

For a material certificate:

1. preserve the supplied certificate as party evidence;
2. identify issuer, certificate number, holder/entity, site scope, standard, issue date, expiry/status;
3. verify against the issuer/registry where practicable;
4. compare holder name/site/scope to the researched entity;
5. record expired, suspended, mismatched, unverifiable, or partial status explicitly.

A PDF/image is not current certification truth.

### 7. Trade/customs activity

Trade/customs data may support observations such as:

```text
identified entity appears as exporter/importer
shipment frequency
product/HS-code pattern
counterparty concentration
apparent geography
trend over a stated period
```

It MUST NOT automatically prove:

```text
manufacturer status
ownership of factory
legal origin
true capacity
quality
compliance
commercial authority
```

Validate entity-name mapping, period, HS mapping, units, currency, and dataset coverage before interpretation.

### 8. Risk-signal analysis

Use `RiskSignal` for observations requiring attention, not final judgments.

Common categories:

```text
IDENTITY_AMBIGUITY
REGISTRY_INCONSISTENCY
CAPABILITY_GAP
CERTIFICATION_GAP
FACILITY_MISMATCH
TRADE_PATTERN_ANOMALY
FINANCIAL_SIGNAL
LITIGATION_SIGNAL
COMPLIANCE_SIGNAL
SANCTIONS_SCREENING_SIGNAL
CYBER_OR_DOMAIN_SIGNAL
REPUTATIONAL_SIGNAL
CONCENTRATION_SIGNAL
DATA_QUALITY_SIGNAL
OTHER
```

Risk severity is analytical and source-dependent. It is not authority to exclude, blacklist, terminate, refuse payment, or change ATP state.

### 9. Regulated or legal checks

If sanctions, AML/KYC, beneficial ownership, licensing, tax, customs status, litigation liability, insolvency, regulatory approval, or legal authority is material:

```text
external source observation
        ↓
RiskSignal / VerificationCheck
        ↓
REQUIRES_COMPLIANCE_REVIEW or REQUIRES_LEGAL_REVIEW
```

A fuzzy name match MUST NOT be represented as a confirmed regulated-party match.

### 10. Contact and representative research

Professional contact research may establish that a person appears associated with an organization and a stated role.

It MUST NOT establish action authority merely from:

```text
job title
LinkedIn/profile page
business email
company directory
message signature
```

If action authority matters, route to an action-specific authorization verification procedure.

### 11. Contradictions and stale data

Never silently resolve source conflicts by averaging or choosing the most convenient source.

Record:

```text
field/fact in conflict
source A
source B
as-of times
materiality
next verification action
```

If a prior audit/certificate/registry extract is stale for the decision horizon, mark current status unknown or request refresh.

## VerificationCheck

Local check schema represents one bounded verification attempt.

Typical fields:

```text
checkId
subjectRef
checkType
question
sourceRefs[]
result
observedAt
validAt
confidence
limitations[]
unknowns[]
assumptions[]
escalation
protocolEffect = NONE
authorityEffect = NONE
```

Allowed `result` values:

```text
CONFIRMED
PARTIAL
CONTRADICTED
UNVERIFIED
NOT_FOUND
NOT_APPLICABLE
REQUIRES_SPECIALIST
```

`NOT_FOUND` means a search/check did not find the requested record within the source coverage. It MUST NOT be converted into a negative factual assertion unless the source is authoritative for absence.

## Output

Default output is `CounterpartyResearchPackage`:

```text
packageId
requestId
researchPurpose
entityProfiles[]
verificationChecks[]
capabilityClaims[]
riskSignals[]
contradictions[]
unknowns[]
assumptions[]
escalations[]
sourceRefs[]
downstreamQuestions[]
authorityEffect = NONE
prohibitedEffects[]
```

Required prohibited effects:

```text
NO_SUPPLIER_AWARD
NO_SUPPLIER_APPROVAL
NO_AUTOMATIC_EXCLUSION
NO_OUTREACH_SEND
NO_COMMERCIAL_COMMITMENT
NO_CAEM_STATE_MUTATION
NO_ATP_STATE_MUTATION
NO_ESCROW_ACTION
NO_ASSET_ACTION
NO_LEGAL_OR_COMPLIANCE_CLEARANCE
```

## Downstream use

Expected direction:

```text
caem-market-intelligence
        ↓ candidate entities
caem-counterparty-research
        ↓ research package
caem-sourcing-strategy
        ↓ candidate sourcing scenarios
caem-commercial-offer-analyzer / caem-negotiation-planner
        ↓ candidate commercial terms
caem-atomizer
        ↓ candidate CAEM semantics
Authorized principal/application
        ↓
ATP
```

Research output is input to later reasoning. It is not an authorization token.

## Privacy and minimization

Collect only information materially related to the commercial research purpose.

Do not collect credentials, authentication secrets, unrelated personal communications, private residential information without a legitimate requirement, or unnecessary sensitive personal data.

Prefer organization-level and professional-role information.

## Escalation

Use explicit escalation labels when relevant:

```text
REQUIRES_HUMAN_IDENTITY_REVIEW
REQUIRES_SITE_AUDIT
REQUIRES_TECHNICAL_AUDIT
REQUIRES_FINANCIAL_REVIEW
REQUIRES_COMPLIANCE_REVIEW
REQUIRES_LEGAL_REVIEW
REQUIRES_CURRENT_SOURCE_REFRESH
```

## Acceptance criteria

A valid v0.1 output MUST:

1. preserve separate identity, capability, risk, and authority domains;
2. preserve source lineage and as-of timing;
3. expose material conflicts and unknowns;
4. never convert score/rank into supplier award;
5. never convert risk signal into legal/compliance truth;
6. never convert contact/title into action authority;
7. never create CAEM/ATP/escrow/asset effects;
8. use `authorityEffect = NONE` throughout analytical outputs.
