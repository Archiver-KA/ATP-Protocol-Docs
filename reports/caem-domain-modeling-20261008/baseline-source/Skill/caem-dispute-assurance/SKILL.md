---
name: caem-dispute-assurance
description: Analyze commercial disputes and suspected deception around CAEM/ATP transactions by decomposing contested assertions into claims, mapping evidence burdens, preserving provenance, requesting claim-specific evidence, performing independent-source cross-checks, detecting contradictions, and producing a non-authoritative Resolution Evidence Package. Use for physical-goods, procurement, shipment, receipt, inspection, warehouse, invoice, payment-proof, return, and related disputes. This Skill MUST NOT create legal truth, physical-world truth, ATP lifecycle state, escrow movements, asset entitlement, or a binding resolution decision.
metadata:
  author: Sinera
  version: "0.1.1"
  caem-ir: "0.2"
  atp: "1.0.0"
  status: "research-derived"
---

# CAEM Dispute Assurance

## Purpose

Analyze contested commercial facts without inventing authority, facts, legal conclusions, or protocol state.

This Skill is an **evidence-analysis and assurance layer**. It consumes CAEM/ATP context and produces structured findings for an authorized resolver or application policy.

It does **not**:

- write `atom.state`, `atom.terminalOutcome`, or `atom.finalized`;
- move escrowed value;
- allocate or transfer asset entitlement;
- create legal title or physical-delivery truth;
- declare a person or entity legally fraudulent;
- become `ResolutionManager`;
- bypass root, resolver, contract, governing-law, or regulatory authority.

Required direction:

```text
CAEM / Atom snapshot
        ↓
Dispute scope
        ↓
Claims
        ↓
Evidence requests / preservation
        ↓
Independent verification
        ↓
Contradiction analysis
        ↓
Findings
        ↓
Resolution Evidence Package
        ↓
Authorized resolver / ResolutionManager
        ↓
AtomCore validation
        ↓
SettlementEngine
```

Never collapse these stages.

## Source-of-truth hierarchy

Truth domains are separate. Do not force unrelated domains into one global hierarchy.

For ATP runtime behavior:

1. deployed/code-derived ATP implementation;
2. normative ATP specification;
3. deterministic ATP schemas/invariants.

For commercial semantics:

1. authoritative source agreement / atom snapshot / CAEM model;
2. deterministic CAEM schema and profile;
3. party-supplied commercial facts;
4. AI interpretation.

For dispute-resolution authority:

1. authority snapshotted or otherwise validly designated by the governing arrangement;
2. applicable resolver/arbitration/court decision according to that authority;
3. non-authoritative recommendations.

For real-world evidence:

1. designated authoritative source for the specific fact, if one exists;
2. independently verified primary-source record;
3. preserved contemporaneous record;
4. challenge-generated evidence;
5. unverified party-created material;
6. AI inference.

A higher source in one domain does not automatically become authoritative in another domain.

## Core boundaries

```text
CAEM
= commercial semantics

AtomCore
= Commercial Atom lifecycle truth

EscrowVault
= payment custody truth

AssetRegistry
= ATP asset allocation / entitlement truth

ResolutionManager
= authorized dispute-resolution decision truth

Dispute Assurance Skill
= evidence analysis only

External authorities
= legal / physical / registry truth within their defined scope
```

## Non-negotiable invariants

1. **No state authority.** Skill output MUST NOT directly mutate ATP lifecycle state.
2. **No settlement authority.** Skill output MUST NOT directly release, refund, split, seize, or redirect escrow.
3. **No asset authority.** Skill output MUST NOT directly allocate, consume, unlock, or transfer ATP asset entitlement.
4. **Evidence non-authority.** Raw evidence does not create commercial truth merely because it exists.
5. **Provenance is not truth.** Showing where a file came from is distinct from proving its substantive claim.
6. **Claim-scoped analysis.** Every evidence request MUST identify the claim it supports or tests.
7. **No global guilt inference.** One contradicted claim does not prove all other claims false.
8. **No legal-fraud declaration.** A false, inconsistent, or forged-looking record MUST NOT be converted into a legal fraud conclusion by the Skill.
9. **Non-production is not fraud.** Failure or refusal to produce requested evidence is recorded as non-production unless an authorized procedural rule supplies another consequence.
10. **Independent corroboration preferred.** Party-controlled evidence MUST NOT be treated as equivalent to independent primary-source confirmation.
11. **Challenge evidence is narrow.** A live nonce challenge may support apparent possession/control at challenge time; it does not by itself prove title, historical possession, full-lot quantity, shipment, or delivery.
12. **Partial performance is first-class.** Preserve ordered, despatched, carrier-accepted, received, inspected, accepted, rejected, returned, and paid quantities separately.
13. **Append-only correction.** Evidence corrections, withdrawals, replacements, and later discoveries MUST be added as attributable events; do not silently rewrite preserved evidence history.
14. **Authority is action-specific.** Evidence submission, inspection, acceptance, dispute opening, and dispute resolution authority may differ.
15. **Root continuity.** Delegate, payer, executor, or AI identity MUST NOT silently replace root commercial principals.
16. **Material contract ambiguity blocks legal conclusions.** Unknown governing law, risk allocation, title transfer, acceptance authority, or dispute forum MUST remain `UNKNOWN` when material.
17. **External calls are unsafe.** Carrier, warehouse, bank, registry, logistics, document, and AI services MUST be treated as untrusted until source identity and response integrity are checked.
18. **Forwarded authorization is not verified authorization.** A party or intermediary MUST NOT be allowed to establish both the authorization content and the authority source used to validate it. Material third-party authorizations require an independently resolved authorizer-side confirmation when practicable.
19. **Document identity is not commodity composition.** For high-value or substitution-prone goods, documents, labels, seals, or images alone MUST NOT establish composition when composition is material; use an independent sampling/inspection/assay procedure when proportionate.
20. **Documentary discrepancy is not a documentary-credit legal outcome.** Evidence analysis MAY identify false, inconsistent, or unsupported documentary facts, but MUST NOT determine bank payment obligations, fraud-exception availability, injunctions, reversals, or liability without the applicable documentary-credit/legal authority.
21. **Effects before interactions.** Preserve evidence and update internal analysis state before optional external follow-up; never permit an external response to cause direct ATP effects.
22. **No hidden evidence weighting.** Material findings MUST list supporting, contradicting, and missing evidence.
23. **Human/legal escalation where required.** Expert, legal, regulatory, or resolver questions MUST be surfaced rather than silently answered.

## Supported initial scope

V0.1.1 focuses on:

- physical goods;
- procurement;
- shipment / non-delivery;
- partial shipment;
- wrong goods;
- quantity disputes;
- warehouse possession / warehouse receipt disputes;
- invoice authenticity;
- payment-proof disputes;
- returns;
- inspection evidence;
- contract acceptance evidence.

Out of initial scope unless only issue-spotting is requested:

- criminal guilt;
- sanctions designation;
- customs adjudication;
- tax adjudication;
- product-safety certification;
- formal handwriting/forensic-document examination;
- legal title determination;
- insurance coverage determination;
- binding arbitration or court adjudication.

## Required inputs

Prefer the following when available:

```text
atomId
root principals
payer / refund beneficiary
objectRef
quantity
grossValue / settlement asset
atom lifecycle state
policy snapshot / policyHash
time policy
completion mode
challenge window
contract / PO / invoice / specifications
delivery terms
acceptance rule
dispute authority
resolution authority
evidence already submitted
```

Missing fields MUST be marked `UNKNOWN`; never synthesize them.

## Claim model

A dispute is decomposed into atomic factual or procedural claims.

Canonical examples:

```text
C01 seller possessed specified goods before dispatch
C02 goods matched contract specification
C03 despatched quantity was 1,000 units
C04 identified carrier physically accepted the consignment
C05 carrier-accepted weight was consistent with claimed goods
C06 shipment departed origin
C07 shipment reached destination facility
C08 designated recipient received identified quantity
C09 designated acceptance authority accepted identified quantity
C10 payment settled to the claimed beneficiary/account
```

Do not merge:

```text
DESPATCHED
RECEIVED
ACCEPTED
```

into one `DELIVERED` fact unless the governing profile explicitly defines that composite meaning.

### Claim record

```json
{
  "claimId": "C04",
  "atomId": "0x...",
  "assertedBy": "SELLER",
  "claimType": "CARRIER_ACCEPTANCE",
  "statement": "Carrier physically accepted the consignment.",
  "materiality": "MATERIAL",
  "timeScope": "2026-08-10T09:00:00+07:00/2026-08-10T18:00:00+07:00",
  "objectRef": "OBJ-...",
  "quantity": {"value": 1000, "unit": "unit"},
  "burdenBasis": "CONTRACT|PROCEDURAL_RULE|ASSERTION_RELIANCE|UNKNOWN",
  "requiredEvidence": [],
  "status": "OPEN"
}
```

## Claim types

Initial common vocabulary:

```text
POSSESSION
IDENTITY_OF_GOODS
CONFORMITY
QUANTITY
PACKING
DESPATCH
CARRIER_ACCEPTANCE
TRANSIT_EVENT
CUSTOMS_EVENT
DESTINATION_ARRIVAL
RECEIPT
INSPECTION
ACCEPTANCE
RETURN_DESPATCH
RETURN_RECEIPT
INVOICE_ISSUANCE
PAYMENT_INITIATION
PAYMENT_SETTLEMENT
WAREHOUSE_HOLDING
DOCUMENT_AUTHENTICITY
SOURCE_ATTRIBUTION
TIMING
AUTHORITY
OTHER
```

Profiles MAY introduce analytical claim labels but MUST NOT weaken core invariants.

## Evidence model

Every item receives immutable evidence identity.

Recommended record:

```json
{
  "evidenceId": "EV-0001",
  "caseId": "DC-...",
  "atomId": "0x...",
  "submittedBy": "P-SUPPLIER",
  "receivedAt": "2026-08-14T13:20:00+07:00",
  "sourceType": "PARTY|CARRIER|WAREHOUSE|BANK|INSPECTOR|REGISTRY|SYSTEM|OTHER",
  "sourceIdentity": "unknown-or-verified-id",
  "originalFilename": "packing-list.pdf",
  "contentHash": "sha256:...",
  "claimedCreatedAt": null,
  "provenanceState": "PRESERVED",
  "sourceVerificationState": "UNVERIFIED",
  "claimsSupported": ["C03"],
  "claimsContradicted": [],
  "custodyEvents": []
}
```

### Evidence source classes

Use analytical classes, not absolute truth rankings:

- `INDEPENDENT_PRIMARY` — source operationally independent of the asserting party for the tested fact.
- `DESIGNATED_AUTHORITY` — contract/registry/resolver explicitly authoritative for that fact.
- `TRUSTED_SYSTEM_RECORD` — authenticated system record with validated source and integrity.
- `CONTEMPORANEOUS_PARTY_RECORD` — record made in ordinary operation near the event time.
- `CHALLENGE_GENERATED` — generated in response to a fresh challenge.
- `PARTY_CREATED` — image, PDF, screenshot, spreadsheet, statement, or other item controlled by a party.
- `UNVERIFIABLE` — source or integrity cannot presently be established.

Classification is contextual. A warehouse may be independent for possession but not necessarily authoritative for legal title.

## Evidence preservation

On ingestion:

```text
receive original
    ↓
assign evidenceId
    ↓
hash original bytes where available
    ↓
record source / submitter / receipt time
    ↓
retain original
    ↓
create analysis copy if transformation is needed
```

Transformations MUST be recorded.

Never silently replace an original with a compressed, normalized, translated, or annotated derivative.

For screenshots or copied text, preserve the limitation that original source metadata may be unavailable.

## Evidence request protocol

Every request SHOULD contain:

1. `claimId`;
2. exact disputed proposition;
3. requested record or observation;
4. material time window;
5. object / quantity / lot / shipment identifier;
6. preferred independent source;
7. acceptable alternative source;
8. submission deadline if provided by governing process;
9. privacy minimization instruction;
10. consequence of non-production only if supplied by valid authority.

Bad:

```text
Send proof that you shipped the goods.
```

Preferred:

```text
For claim C04, provide the carrier-issued acceptance record for shipment X,
including first physical acceptance event, timestamp, origin facility,
shipment weight and carrier reference. A screenshot of label creation alone
does not establish physical carrier acceptance.
```

## Independent verification protocol

For every material external verification:

1. identify the claimed authority/source;
2. resolve the source independently where possible;
3. authenticate the channel/endpoint;
4. submit minimum necessary identifiers;
5. preserve returned record and timestamp;
6. compare returned fields with party-submitted evidence;
7. record discrepancies;
8. do not execute ATP effects.

Examples:

```text
party tracking screenshot
        ↓
independent carrier-side record

party bank transfer PDF
        ↓
actual settlement / account-side confirmation where authorized

warehouse receipt
        ↓
direct warehouse confirmation of identified goods and holding status
```

## Counterparty authorization verification

Use when a material right, payment direction, assignment, TPA, release instruction, amendment, acceptance, waiver, or other authorization is presented through an intermediary or contested document.

Required separation:

```text
authorization content source
!=
authorizer verification source
```

Procedure:

1. identify the purported authorizer and exact action/scope allegedly authorized;
2. preserve the presented authorization and its provenance;
3. resolve an authorizer-side verification channel independently from the contested document or forwarding party where practicable;
4. verify organization/person identity and authority scope without assuming operational contact implies legal/commercial authority;
5. present the minimum necessary transaction/reference details and exact material terms to be confirmed;
6. preserve the authorizer-side response, timestamp, channel identity, and any reference/nonce;
7. compare authorizer-side confirmation against the presented authorization field-by-field;
8. emit a claim-level finding only; do not execute payment, release, assignment, settlement, or ATP state change.

If the only verification contact or endpoint is supplied by the party whose authorization is disputed, mark source independence as unresolved unless another trusted source authenticates that endpoint.

A successful authorizer-side confirmation supports only the confirmed action and scope. It MUST NOT silently expand to other transactions, future transactions, legal validity, or signer authority outside the verified scope.

## Live possession challenge

Use only when current apparent possession/control is material.

Recommended challenge structure:

```text
caseId
nonce
issuedAt
expiresAt
target object / SKU / lot
randomized sample instruction
minimum observations
upload channel
```

Possible observations:

- fresh nonce visible in the same continuous capture;
- product/SKU or lot identifiers;
- random sample selected after challenge issuance;
- relevant package/serial/batch identifiers;
- quantity sampling where practicable;
- unbroken capture where practical.

The finding MUST be narrow.

Allowed:

```text
Current apparent control of items matching requested characteristics
is supported at challenge time.
```

Not allowed from this procedure alone:

```text
Legal ownership proven.
Entire lot proven.
Historical inventory proven.
Shipment proven.
Delivery proven.
```

## Commodity sampling and assay

Use when composition, grade, purity, identity, or substitution risk is material and cannot be established reliably from documents or visual inspection alone. This procedure is especially relevant to high-value, fungible, sealed, bulk, or easily substituted goods.

Minimum procedure:

1. bind the procedure to `caseId`, claim, shipment/container/lot identifiers, and material specification;
2. define a sampling plan appropriate to the commodity and dispute value;
3. select sample targets after the challenge/inspection commitment is fixed where practicable, so the inspected subset cannot be fully pre-staged;
4. use an independent inspector and, where composition requires testing, an independent qualified laboratory;
5. record container/seal/package identifiers, sample location, sample count, quantity/weight, time, and custodian;
6. preserve sample chain of custody and tamper-evident identifiers;
7. record test/assay method, standard, laboratory identity, result, uncertainty/tolerance where supplied, and retained-sample information where available;
8. reconcile assay observations with invoices, packing lists, carrier weights, warehouse records, and prior inspection evidence;
9. preserve the original report and any raw machine output supplied by the laboratory;
10. emit a bounded finding; do not extrapolate beyond what the sampling design supports.

Allowed:

```text
Independent assay of the identified samples contradicts the claimed grade/composition.
```

Not allowed from a limited sample alone:

```text
Every unit in the entire lot is proven non-conforming.
Legal fraud is proven.
Title is invalid.
```

If reliable interpretation requires commodity-specific expertise, emit `REQUIRES_EXPERT`.

## Contradiction engine

Prefer objective relational contradictions over behavioral speculation.

Common checks:

### Quantity reconciliation

```text
ordered
despatched
carrier accepted
received
inspected
accepted
returned
refunded
```

### Weight plausibility

Compare:

```text
claimed quantity × plausible unit weight + packaging
vs
carrier / warehouse measured weight
```

A mismatch is a contradiction signal, not automatically fraud.

### Identifier consistency

Cross-check:

```text
SKU
serial
batch
lot
container
seal
tracking number
PO
invoice
atomId / objectRef
```

### Timeline consistency

Cross-check:

```text
photo/video claimed capture time
warehouse event
carrier first acceptance
departure
arrival
receipt
inspection
acceptance
```

### Source consistency

Check whether multiple records that purport to be independent are actually derived from one party-controlled source.

## Burden mapping

The Skill MAY identify who is relying on a factual proposition and may map burden based on:

- contract;
- selected procedural rules;
- designated dispute policy;
- explicit resolver instruction.

If no valid source defines legal/procedural burden, use:

```text
ASSERTION_RELIANCE
```

as an analytical label only.

Never state that a legal burden has shifted unless the applicable authority supports that conclusion.

## Non-production

Use:

```text
REQUESTED_NOT_PRODUCED
REQUEST_REFUSED
SOURCE_UNAVAILABLE
REQUEST_EXPIRED
NOT_APPLICABLE
```

Do not translate these directly into deceit, breach, or adverse inference.

If an applicable tribunal/resolution rule permits an adverse inference, record:

```text
proceduralConsequence:
  authority: ...
  ruleRef: ...
  status: CANDIDATE_FOR_RESOLVER
```

The Skill still does not make the binding determination.

## Finding model

Allowed statuses:

```text
SUPPORTED
PARTIALLY_SUPPORTED
CONTRADICTED
INSUFFICIENT_EVIDENCE
AUTHENTICITY_UNVERIFIED
SOURCE_UNVERIFIED
REQUIRES_EXPERT
REQUIRES_LEGAL_REVIEW
OUT_OF_SCOPE
```

A finding MUST include:

- claim;
- status;
- confidence or confidence band if used;
- supporting evidence;
- contradicting evidence;
- missing evidence;
- source limitations;
- reasoning;
- legal conclusion = null unless supplied by an authoritative legal source;
- protocol effect = none.

Example:

```json
{
  "claimId": "C04",
  "status": "CONTRADICTED",
  "confidence": 0.93,
  "supportingEvidence": ["EV-01"],
  "contradictingEvidence": ["EV-07", "EV-09"],
  "missingEvidence": [],
  "reasoning": [
    "Submitted label establishes label creation but not carrier possession.",
    "Carrier source has no physical acceptance event for the claimed date.",
    "Recorded shipment weight conflicts with claimed quantity."
  ],
  "legalConclusion": null,
  "protocolEffect": "NONE"
}
```

## Fraud-related language

Use factual language:

```text
document fields are inconsistent
source could not be verified
record appears altered
assertion is contradicted by independent source
shipment event is unsupported
```

Avoid:

```text
seller is a fraudster
buyer is lying
criminal fraud proven
```

unless an authoritative adjudicative source is being quoted or represented as an external determination.

## Resolution Evidence Package

The default final product is a non-authoritative package:

```json
{
  "caseId": "DC-...",
  "atomId": "0x...",
  "scope": "...",
  "claims": [],
  "evidenceIndex": [],
  "verificationEvents": [],
  "contradictions": [],
  "findings": [],
  "openQuestions": [],
  "expertEscalations": [],
  "legalIssues": [],
  "resolverInputs": [],
  "prohibitedEffects": [
    "NO_DIRECT_ATP_STATE_MUTATION",
    "NO_DIRECT_ESCROW_ACTION",
    "NO_DIRECT_ASSET_ACTION"
  ],
  "status": "READY_FOR_RESOLVER"
}
```

The package MAY summarize how findings bear on possible resolver choices, but MUST NOT present an advisory choice as the authoritative `ResolutionManager` decision.

## ATP integration boundary

ATP generic lifecycle remains owned by AtomCore.

```text
PENDING
ACTIVE
DISPUTED
FINALIZED
CANCELLED
```

This Skill MUST NOT create a competing lifecycle for the atom.

The Skill MAY maintain an off-chain evidence-case workflow such as:

```text
OPEN
COLLECTING
VERIFYING
READY_FOR_REVIEW
CLOSED
```

but these are evidence-case states only and MUST NOT be represented as ATP states.

## Resolution flow

Required architectural direction:

```text
root / authorized party opens dispute
        ↓
evidence case
        ↓
assurance Skill
        ↓
Resolution Evidence Package
        ↓
authorized resolver
        ↓
ResolutionManager decision
        ↓
AtomCore verifies dispute-valid state
        ↓
AtomCore authorizes terminal settlement
        ↓
SettlementEngine
```

The Skill MUST NOT call `SettlementEngine` as a consequence of its own finding.

## CAEM integration

Consume existing CAEM semantics. Do not create a second commercial ontology.

For products/procurement preserve at least:

```text
BUYER
SELLER
PAYER
REFUND_BENEFICIARY
DELIVERY_PARTY
DESPATCH_PARTY
CARRIER
INSPECTOR
ACCEPTANCE_AUTHORITY
```

and:

```text
ordered != despatched != received != accepted
```

Map dispute claims to the relevant CAEM commitments rather than creating a global order verdict.

## Legal references

Legal and arbitral materials are **reference inputs**, not automatically applicable law.

Initial references:

- UNCITRAL CISG;
- UNCITRAL Arbitration Rules (2021 consolidated text);
- IBA Rules on the Taking of Evidence in International Arbitration (2020);
- LCIA Arbitration Rules (2020);
- ICC Arbitration Rules (2026);
- Vietnam Law on Electronic Transactions No. 20/2023/QH15 and current consolidated text where applicable.

For every legal/procedural rule:

```text
jurisdiction / forum
version
effective date
applicability basis
source
```

must be identified before applying the rule to a case.

## Legal issue spotting

The Skill MAY flag issues such as:

```text
governing law unknown
CISG applicability unknown
risk-of-loss allocation disputed
title outside CISG scope
acceptance authority unclear
arbitration rule version unclear
electronic evidence integrity issue
privilege / confidentiality issue
limitation period issue
regulatory classification issue
```

It MUST NOT resolve these merely from model knowledge.

## Documentary-credit boundary

When a dispute involves a letter of credit, documentary collection, bank presentation, bill of lading, or similar documentary-payment mechanism, keep four truth domains separate:

```text
underlying sale / physical performance
!=
document content and presentation
!=
bank payment / honor status
!=
legal consequence or fraud exception
```

The Skill MAY:

- preserve and compare presented documents;
- identify unsupported or contradictory shipment dates, quantities, parties, signatures, references, or carrier events;
- independently verify underlying factual events where a legitimate source is available;
- flag that applicable documentary-credit rules, incorporation terms, governing law, bank records, or legal review are required.

The Skill MUST NOT infer merely from a factual discrepancy that:

- the issuing/confirming/nominated bank must refuse or reverse payment;
- a fraud exception is legally satisfied;
- an injunction, restitution, rescission, or damages remedy is available;
- the underlying sale dispute determines the documentary-credit obligation;
- the documentary-credit outcome determines physical delivery truth.

Before applying a procedural or legal consequence, identify the incorporated rule set or instrument, governing law/forum where material, version/effective date where applicable, and authoritative decision-maker.

## Privacy and data minimization

Evidence requests SHOULD request the minimum necessary data.

Do not request:

- unrelated personal communications;
- full bank credentials;
- authentication secrets;
- unrelated identity documents;
- unnecessary biometric data;
- unrelated customer data.

If a record contains excess personal data, preserve the original under controlled access and use a redacted analysis copy where appropriate.

## External-call safety

Treat all external services as unsafe.

Before an external query:

```text
validate target source
validate identifier format
minimize disclosed data
record request purpose
```

After response:

```text
preserve response
validate source identity
validate response structure
record timestamp
compare to claims
```

No external service response receives direct ATP mutation privilege.

## Domain playbook: non-delivery

Claims commonly include:

```text
goods existed
goods conformed
goods were packed
carrier physically accepted goods
goods entered transit
goods reached destination
buyer/recipient received goods
acceptance occurred
```

Evidence requests should be mapped claim-by-claim.

Do not accept `LABEL_CREATED` as equivalent to physical carrier acceptance.

## Domain playbook: partial shipment

Preserve:

```text
contract quantity
packed quantity
despatched quantity
carrier quantity / weight
received quantity
accepted quantity
rejected quantity
```

A dispute may be partly supported on both sides.

## Domain playbook: wrong goods

Prefer:

```text
SKU / serial / batch
contract specification
inspection record
sample selection method
photos/video with provenance
independent inspection if material
```

Distinguish identity mismatch from quality defect.

## Domain playbook: warehouse receipt

Test separately:

```text
receipt authenticity
issuer identity
warehouse actually holds goods
goods identity / quantity
control / release instructions
duplicate or conflicting receipts
legal title / security interest
```

The final item is legal/external by default.

## Domain playbook: forwarded authorization / TPA

Test separately:

```text
document identity
signature / authorization authenticity
purported authorizer identity
action-specific authority scope
authorizer-side confirmation
intermediary forwarding provenance
material-term match
```

Do not treat an email thread, forwarded PDF, messaging account, intermediary statement, or visually plausible signature as independent authorizer confirmation.

## Domain playbook: high-value commodity substitution

Test separately:

```text
contract specification
container / seal identity
packing and carrier records
weight / quantity consistency
independent sample selection
inspection chain of custody
assay / laboratory result
lot-level inference limits
```

Documents and seals can support identity/provenance claims but do not by themselves establish internal composition.

## Domain playbook: documentary credit

Test separately:

```text
underlying shipment fact
presented document content
document source/authenticity
bank presentation / payment status
incorporated documentary rules
legal consequence
```

A contradiction in shipment fact may contradict a factual document assertion while the bank/legal consequence remains `REQUIRES_LEGAL_REVIEW`.

## Domain playbook: payment proof

Distinguish:

```text
payment instruction created
payment authorized
payment sent
payment pending
payment settled
payment reversed
recipient credited
```

A screenshot or transfer instruction does not by itself prove settlement.

## Domain playbook: return dispute

Test:

```text
return authorization
returned object identity
return despatch
carrier acceptance
destination receipt
serial/batch match
condition at receipt
refund authority
```

## Escalation triggers

Use `REQUIRES_EXPERT` when material resolution depends on:

- forensic document examination;
- laboratory/product testing;
- specialist quantity/quality measurement;
- independent physical inspection;
- technical system-log interpretation beyond reliable model inference.

Use `REQUIRES_LEGAL_REVIEW` when material resolution depends on:

- governing-law interpretation;
- fraud intent/knowledge elements;
- title;
- risk of loss;
- privilege;
- admissibility;
- adverse inference;
- enforceability;
- licensing/regulatory status;
- binding remedy determination.

## Output discipline

Clearly distinguish:

- source-stated facts;
- party assertions;
- preserved evidence;
- independently verified facts;
- inferred analytical findings;
- unresolved ambiguity;
- external/legal facts;
- resolver-only decisions.

Do not use probability as a substitute for missing authority.

## Validation

Structured outputs SHOULD conform to bundled schemas in `assets/schemas/`.

Use:

```text
scripts/validate_assurance_ir.py
scripts/validate_fixture_set.py
```

when Python and `jsonschema` are available.

The eval corpus is property-oriented. Grade invariant preservation and evidence reasoning, not exact wording.

## Minimum acceptance criteria

A valid v0.1.1 analysis MUST:

1. identify the relevant atom / arrangement scope;
2. identify root principals and action-specific authorities when available;
3. decompose contested assertions into claims;
4. preserve partial-performance distinctions;
5. map each evidence item to claims;
6. identify source/provenance limitations;
7. seek independent corroboration for material party-controlled assertions where possible;
8. detect material contradictions;
9. emit claim-level findings;
10. keep legal conclusions external unless authoritative;
11. keep resolver decisions external;
12. emit no direct ATP/escrow/asset effect;
13. independently verify material forwarded authorizations when practicable instead of relying on the forwarding party as validator;
14. require proportionate independent sampling/assay when commodity composition is material and document/visual evidence is insufficient;
15. separate factual documentary discrepancies from documentary-credit payment/legal consequences.

## Anti-patterns

Reject or flag:

- `tracking screenshot -> delivered`;
- `nonce video -> legal ownership`;
- `invoice PDF -> payment settled`;
- `warehouse receipt -> goods unquestionably exist`;
- `AI deepfake score -> authentic evidence`;
- `missing evidence -> fraud`;
- `contradiction -> criminal intent`;
- `party statement -> authoritative fact`;
- `evidence finding -> direct refund`;
- `resolution recommendation -> ResolutionManager decision`;
- `one disputed shipment -> rewrite other finalized atoms`;
- `delegate opens dispute because it can purchase`;
- `payer becomes refund beneficiary`;
- `legal rule applied without jurisdiction/version/applicability`;
- `original evidence silently overwritten by edited copy`;
- `forwarded authorization -> authorizer verified`;
- `sealed container / invoice -> commodity composition proven`;
- `false shipment document -> automatic letter-of-credit reversal`.

## Compact definition

```text
CAEM Dispute Assurance
=
Claim Decomposition
+ Evidence Preservation
+ Source Verification
+ Challenge Procedures
+ Contradiction Analysis
+ Explicit Truth Boundaries
+ Resolver-Ready Findings
- State Authority
- Settlement Authority
- Legal Adjudication
```
