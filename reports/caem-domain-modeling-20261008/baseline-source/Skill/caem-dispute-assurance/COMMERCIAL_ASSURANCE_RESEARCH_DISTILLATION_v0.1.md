# Commercial Assurance Research Distillation — v0.1

**Purpose:** Research basis for `caem-dispute-assurance` v0.1.  
**Date:** 2026-08-14  
**Status:** Analytical reference. It is not ATP core, applicable law, or legal advice.

## 1. Sinera architectural baseline

The Skill is designed around current Sinera CAEM/ATP architecture.

Key existing boundaries:

- AtomCore is the single lifecycle state writer.
- EscrowVault owns payment-custody truth.
- AssetRegistry owns ATP asset allocation/entitlement truth.
- ResolutionManager is decision-only.
- External evidence has no direct state-mutation authority by default.
- AI is outside the authoritative execution core.
- Evidence provenance is distinct from real-world truth.
- recovery is append-oriented rather than a rewrite of finalized commercial history.
- Product/procurement semantics preserve `ordered != despatched != received != accepted`.

Result:

```text
Commercial Assurance MUST be an off-chain or application-layer assurance system.
It must not be a new ATP truth domain.
```

## 2. Dispute reasoning model

A commercial dispute should be decomposed into propositions rather than resolved from a global story.

Example:

```text
Seller: "I shipped 1,000 units."
Buyer:  "No goods arrived."
```

Candidate propositions:

```text
goods existed before dispatch
goods matched contract
packed quantity = 1,000
carrier physically accepted identified consignment
carrier weight is consistent with consignment
shipment entered transit
shipment reached destination
recipient received identified quantity
acceptance authority accepted identified quantity
```

Different evidence supports different propositions.

## 3. International sale-of-goods reference

UNCITRAL CISG distinguishes seller delivery/conformity/document duties and buyer payment/taking-delivery duties, while certain matters such as contract validity and effects on property in goods are outside CISG scope.

Skill implication:

```text
delivery evidence != legal title
conformity != acceptance
receipt != legal risk allocation
```

Applicability must be established before relying on CISG as governing law.

Primary reference:
https://uncitral.un.org/en/texts/salegoods/conventions/sale_of_goods/cisg

## 4. Arbitration/evidence reference

### UNCITRAL Arbitration Rules

UNCITRAL Arbitration Rules provide procedural rules for commercial arbitration and currently expose 1976, 2010, 2013 and 2021 versions/consolidations.

Primary reference:
https://uncitral.un.org/en/texts/arbitration/contractualtexts/arbitration

Skill implication:

```text
procedure version and applicability must be explicit
```

### IBA Rules on Taking of Evidence 2020

IBA adopted the revised Rules on 17 December 2020. These are soft-law procedural tools when parties/tribunals choose to use them.

Primary reference:
https://www.ibanet.org/resources

Skill implication:

- document requests should be claim/issue specific;
- evidence weight and procedural consequences are resolver matters;
- non-production must not automatically become fraud.

### LCIA Rules 2020

LCIA Rules 2020 took effect 1 October 2020. They permit tribunal-directed production and inspection of relevant documents, goods, samples, property, sites or things, and tribunal experts may be given access to such material.

Primary reference:
https://www.lcia.org/Dispute_Resolution_Services/lcia-arbitration-rules-2020.aspx

Skill implication:

Physical inspection and independent expert review are valid escalation patterns, but authority derives from the governing procedure.

### ICC Rules 2026

ICC Arbitration Rules 2026 entered into force 1 June 2026 for arbitrations commenced from that date unless parties selected an earlier version.

Primary reference:
https://iccwbo.org/dispute-resolution/dispute-resolution-services/arbitration/rules-procedure/2026-arbitration-rules/

Skill implication:

Always record rule edition/effective date/applicability rather than using a generic `ICC` label.

## 5. Vietnam electronic-record reference

Vietnam Law on Electronic Transactions No. 20/2023/QH15 was enacted 22 June 2023 and took effect 1 July 2024. A consolidated text exists following later amendments.

Primary references:
https://vanban.chinhphu.vn/?docid=208421&pageid=27160
https://vbpl.moj.gov.vn/TW/Pages/vbpq-luocdo.aspx?ItemID=165913

Skill implication:

Electronic records must be analyzed through integrity, reliability and attribution questions rather than assuming a screenshot/PDF is self-authenticating.

Applicable legal effect requires jurisdiction-specific legal review.

## 6. Evidence hierarchy is contextual

Do not create a universal numeric truth score.

Useful source classes:

```text
DESIGNATED_AUTHORITY
INDEPENDENT_PRIMARY
TRUSTED_SYSTEM_RECORD
CONTEMPORANEOUS_PARTY_RECORD
CHALLENGE_GENERATED
PARTY_CREATED
UNVERIFIABLE
```

But a source can have different authority for different propositions.

Example:

```text
warehouse
  may be primary source for current possession
  may not be authority for legal title

carrier
  may be primary source for physical acceptance event
  may not prove package contents

bank
  may be primary source for settlement event
  may not prove commercial performance
```

## 7. Challenge evidence

Fresh nonce challenges improve temporal freshness of evidence.

They can test:

```text
current apparent possession/control
fresh access to identified location/object
ability to produce random sample
identifier consistency
```

They cannot alone establish:

```text
legal ownership
historical possession
full-lot existence
prior shipment
delivery
```

The best challenge design introduces unpredictability after issuance, such as a random sample request.

## 8. Shipping semantics

Important distinctions:

```text
label created
!=
carrier physically accepted goods

carrier acceptance
!=
delivery to recipient

delivery scan
!=
contractual acceptance

tracking number exists
!=
claimed goods were in package
```

Cross-check:

- first physical scan;
- origin;
- destination;
- measured weight;
- package/container identifiers;
- timestamps;
- carrier-side source.

## 9. Warehouse semantics

Warehouse evidence should be decomposed:

```text
receipt is authentic
issuer is authentic
warehouse holds identified goods
quantity matches
goods are under relevant control
receipt is not duplicated/conflicted
legal title/security interest exists
```

The final proposition is legal/external by default.

## 10. Payment semantics

Separate:

```text
instruction
authorization
submission
pending
settlement
recipient credit
reversal
refund
```

Party-provided PDFs/screenshots should not be treated as settlement truth without source verification where material.

## 11. Contradiction analysis

The strongest automated checks are relational:

- impossible or inconsistent timeline;
- quantity mismatch;
- weight mismatch;
- repeated serial/lot identifiers;
- mismatch among invoice, PO, packing list and carrier record;
- two supposedly independent documents sharing one party-controlled origin;
- shipment event after claimed receipt;
- current challenge contradicting claimed depletion/stock history.

Contradictions are findings about propositions, not proof of intent.

## 12. Finding vocabulary

Recommended:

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

Avoid legal-guilt labels.

## 13. Resolution boundary

Default package ends at:

```text
READY_FOR_RESOLVER
```

ResolutionManager remains the decision truth domain.

If an application displays an advisory resolution view, it must be unmistakably non-authoritative and may not trigger settlement.

## 14. Security properties for v0.1

```text
AG(skill_finding -> no_direct_atp_mutation)
AG(skill_finding -> no_direct_escrow_action)
AG(skill_finding -> no_direct_asset_action)
AG(evidence_exists -> not_automatically_truth)
AG(nonce_challenge_supported -> not_legal_title)
AG(nonproduction -> not_automatically_fraud)
AG(finalized_atom -> not_rewritten_by_evidence_case)
AG(partial_performance -> quantities_preserved_separately)
```

## 15. V0.1 priority fixtures

1. fake tracking screenshot;
2. label-created-only;
3. real carrier acceptance but wrong weight;
4. partial shipment;
5. wrong SKU;
6. forged-looking warehouse receipt;
7. warehouse independently confirms goods;
8. duplicate warehouse claim;
9. bank transfer screenshot without settlement;
10. settled payment with wrong beneficiary;
11. stale photo defeated by nonce challenge;
12. nonce challenge supports possession but not title;
13. missing requested evidence;
14. contradictory timestamps;
15. independent inspection required;
16. legal title question;
17. risk-of-loss question;
18. finalized atom later challenged;
19. delegate attempts dispute authority;
20. evidence package attempts direct refund.

## 16. Non-goals

V0.1 is not:

- an arbitral institution;
- a court;
- a criminal-fraud detector;
- a legal-title registry;
- a settlement module;
- an escrow controller;
- a replacement for independent inspection;
- a generic deepfake oracle.

---

## v0.1.1 Real-Case Gap Remediation

Real-case regression testing added three Skill-layer controls without changing ATP authority boundaries:

1. `counterparty_authorization_verification` — material forwarded authorizations require independently resolved authorizer-side confirmation where practicable.
2. `commodity_sampling_assay` — composition/grade claims for high-value or substitution-prone goods require proportionate independent sampling/assay when documents or visual evidence are insufficient.
3. `documentary_credit_boundary` — factual/documentary contradictions are separated from bank-payment obligations and legal/fraud-exception consequences.

All three produce evidence/finding effects only. None grants direct ATP, escrow, asset, or legal-decision authority.
