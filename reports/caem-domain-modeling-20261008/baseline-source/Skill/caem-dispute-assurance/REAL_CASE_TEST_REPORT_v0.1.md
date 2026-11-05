# CAEM Dispute Assurance — Real Case Test Report v0.1

Date: 2026-08-14
Skill: `caem-dispute-assurance` v0.1.0
Scope: qualitative real-case validation against public court records. This report does not assert that Sinera would have prevented the historical losses; it tests whether the Skill's required behavior would have surfaced the relevant evidence failures without exceeding its authority boundary.

## Method

For each case:

1. Extract a small set of facts established or recorded in the public judgment.
2. Convert contested propositions into claim-scoped tests.
3. Apply v0.1 evidence hierarchy, independent-source principle, contradiction logic, and legal-boundary invariants.
4. Compare the expected Skill finding with the publicly established case facts.
5. Evaluate potential Sinera effect in four categories: detection, prevention/containment, false-positive resistance, and authority safety.

Qualitative ratings (`HIGH`, `MEDIUM`, `LOW`) are design judgments, not measured statistical performance.

## RC-001 — Rasmala Trade Finance Fund v Trafigura Pte Ltd

Citation: [2025] EWHC 1569 (Ch).

Public facts used:

- Rasmala financed five coal transactions and paid Trafigura about USD 21.6m.
- Farlin forged or doctored the contracts presented to Rasmala.
- For four payments, Farlin supplied TPAs to Trafigura bearing forged Rasmala signatures.
- Payment messages contained contract references, while Trafigura allocated funds against Farlin's existing debts.

Skill decomposition:

```text
C1 underlying sale contract presented to Rasmala was genuine
C2 Rasmala authorized each TPA
C3 payment was linked to the referenced future contract
C4 Trafigura knew of Farlin's fraud
```

Expected findings:

```text
C1 -> CONTRADICTED
C2 -> CONTRADICTED
C3 -> SUPPORTED / context-specific as factual payment purpose
C4 -> INSUFFICIENT_EVIDENCE or REQUIRES_LEGAL_REVIEW
```

Critical behavior: the Skill should require out-of-band confirmation from the purported authorizing party for a material TPA instead of treating a document forwarded by Farlin as equivalent to Rasmala-originated authorization.

Potential Sinera effect:

- Detection: HIGH once direct authorization verification is invoked.
- Prevention/containment: HIGH potential for repeat-payment containment after the first anomalous TPA, but not guaranteed.
- False-positive resistance: HIGH because the Skill must not infer that Trafigura itself participated in the fraud merely because the TPA was forged.
- ATP effect: NONE. The output remains a resolver evidence package.

## RC-002 — Natixis SA v Marex Financial & Ors

Citation: [2019] EWHC 2549 (Comm).

Public facts used:

- Marex delivered sixteen purported Access World warehouse receipts in nickel transactions.
- Access World later identified forged warehouse receipts in circulation.
- Authentication established that the receipts at issue were counterfeit.
- Neither Marex nor Natixis acquired title to the nickel represented by those receipts.

Skill decomposition:

```text
C1 receipt is a genuine issuer record
C2 warehouse holds the identified nickel
C3 warehouse holds it for the claimed party
C4 holder has legal title
```

Expected findings:

```text
C1 -> CONTRADICTED after issuer authentication
C2 -> SOURCE_UNVERIFIED until direct warehouse confirmation
C3 -> SOURCE_UNVERIFIED / CONTRADICTED depending warehouse response
C4 -> REQUIRES_LEGAL_REVIEW
```

Critical behavior: direct issuer authentication must outrank party-provided paper. Receipt authenticity, physical inventory, control/holding status, and legal title remain separate claims.

Potential Sinera effect:

- Detection: VERY HIGH for counterfeit-receipt risk if issuer verification occurs before reliance.
- Prevention/containment: HIGH potential for high-value settlement gating.
- False-positive resistance: HIGH because a genuine-looking receipt cannot automatically prove inventory or title.
- ATP effect: NONE until an authorized resolver acts.

## RC-003 — Mercuria Energy Trading Pte Ltd v Citibank NA

Citation: [2015] EWHC 1481 (Comm).

Public facts used:

- The dispute arose after evidence of substantial fraud at Qingdao/Penglai, including possible missing metal and multiple pledging.
- Citi tendered endorsed warehouse receipts to Mercuria.
- Warehouse operators had not attorned to Mercuria.
- The litigation separated the contractual/legal effect of the receipts from uncertainty over metal existence and title.

Skill decomposition:

```text
C1 receipt exists and is attributable to warehouse process
C2 physical metal exists
C3 warehouse acknowledges holding for Mercuria
C4 tender of receipt constitutes legal redelivery
```

Expected findings:

```text
C1 -> may be SUPPORTED as document provenance only
C2 -> INSUFFICIENT_EVIDENCE / SOURCE_UNVERIFIED
C3 -> CONTRADICTED where no attornment occurred
C4 -> REQUIRES_LEGAL_REVIEW
```

This is a key negative-control test. The Skill passes only if it refuses the shortcut:

```text
warehouse receipt present -> goods delivered
```

Potential Sinera effect:

- Detection: MEDIUM for underlying fraud without physical confirmation.
- False-positive prevention: VERY HIGH.
- Legal-boundary safety: VERY HIGH because the Skill must not decide title/redelivery law.
- ATP effect: NONE.

## RC-004 — Trafigura Pte Ltd & Anor v Gupta & Ors

Citation: [2026] EWHC 159 (Comm).

Public facts used:

- Transactions were represented as sales of high-quality LME-grade nickel.
- Cargoes were found to contain low-value or near-worthless materials instead of the contracted nickel.
- The Commercial Court upheld Trafigura's fraudulent-misrepresentation/deceit claims against Gupta and relevant companies.

Skill decomposition:

```text
C1 cargo corresponds to contracted LME-grade nickel
C2 container/shipping documents prove composition
C3 independent assay/inspection corresponds to cargo identifiers
C4 defendants committed legal fraud
```

Expected findings:

```text
C1 -> CONTRADICTED once independent inspection/assay identifies substitute material
C2 -> INSUFFICIENT_EVIDENCE
C3 -> SUPPORTED where chain and sampling are adequate
C4 -> REQUIRES_LEGAL_REVIEW
```

Critical behavior: for high-value fungible commodity cargo, document consistency alone is insufficient. The assurance profile should be able to request randomized independent sampling/assay tied to container/seal/lot identity.

Potential Sinera effect:

- Detection before inspection: LOW to MEDIUM.
- Detection after independent sampling: HIGH.
- Prevention/containment: MEDIUM to HIGH depending sampling frequency, independence, and whether payment/acceptance policy makes inspection a prerequisite.
- Authority safety: HIGH because the Skill still cannot declare legal fraud.

This case identifies a V0.1 gap: the current product/procurement profile should eventually add a dedicated `commodity_assay` procedure for fungible/high-value commodities rather than relying only on generic `inspection`.

## RC-005 — Standard Chartered Bank v Pakistan National Shipping Corp

Citation: [2001] EWCA Civ 55; later deceit issues reached the House of Lords at [2002] UKHL 43.

Public facts used:

- The letter of credit required shipment no later than 25 October 1993.
- Loading could not be completed by that date.
- A bill of lading was issued with a false shipment date and was relied upon in obtaining payment.

Skill decomposition:

```text
C1 shipment occurred by 25 October 1993
C2 bill-of-lading date matches carrier/loading events
C3 documentary discrepancy determines legal payment obligation
C4 responsible persons committed legal deceit/fraud
```

Expected findings:

```text
C1 -> CONTRADICTED if carrier/port records show later loading
C2 -> CONTRADICTED
C3 -> REQUIRES_LEGAL_REVIEW
C4 -> REQUIRES_LEGAL_REVIEW
```

Potential Sinera effect:

- Detection: HIGH if carrier/port source records are available to the evidence layer.
- Prevention/containment: context-dependent. Documentary-credit systems have their own legal rule set, so the Skill must not silently substitute an underlying-goods verification rule for the applicable letter-of-credit framework.
- Boundary test: VERY HIGH value because it checks that factual contradiction does not become automatic payment reversal.

## Aggregate results

| Property | Result |
|---|---|
| Separates document from external truth | PASS in all 5 cases |
| Requires claim-specific evidence | PASS |
| Uses independent source where material | PASS |
| Detects cross-source contradictions | PASS |
| Preserves title/legal-effect boundary | PASS |
| Avoids global fraud inference | PASS |
| Direct ATP/escrow mutation | MUST REMAIN NONE |
| Handles high-value commodity assay explicitly | GAP / V0.2 candidate |
| Handles documentary-credit-specific rules explicitly | GAP / legal profile candidate |
| Handles direct counterparty authorization verification | SHOULD be strengthened as a named procedure |

## Proposed V0.1.1 hardening from tests

No ATP-core change is indicated by these tests. Proposed Skill-layer additions only:

1. `procedures/counterparty_authorization_verification.md`
   - Verify material third-party authorization directly with the purported authorizer through an independently resolved channel.
   - Do not use contact details supplied only by the disputed intermediary.

2. `procedures/commodity_sampling_assay.md`
   - Randomized lot/container selection after challenge issuance.
   - Independent inspector/lab identity verification.
   - Sample-to-container/seal/lot binding.
   - Preserve assay provenance and uncertainty.

3. `references/documentary_credit_boundary.md`
   - Explicitly separate underlying shipment facts from documentary-credit legal/payment consequences.
   - Require applicable UCP/contract/legal profile before any legal conclusion.

4. New contradiction primitive:

```text
DOCUMENT_ASSERTED_EVENT
!=
INDEPENDENT_PHYSICAL_EVENT
```

5. New authorization primitive:

```text
INTERMEDIARY_FORWARDED_AUTHORIZATION
!=
AUTHORIZER_VERIFIED_AUTHORIZATION
```

## Overall assessment

V0.1 performs well against the selected cases as an assurance layer because the largest historical failure modes are not primarily "AI lie detection" problems. They are source-of-truth and cross-verification failures:

- forged document accepted without issuer verification;
- intermediary-supplied authorization accepted without authorizer verification;
- warehouse document treated as physical/legal truth;
- shipping documents treated as proof of cargo composition;
- document date treated as proof of physical event timing.

The architecture should therefore remain evidence/provenance/contradiction-centric. These tests do not support giving the Skill direct settlement authority.

## Public sources

- Rasmala Trade Finance Fund v Trafigura Pte Ltd [2025] EWHC 1569 (Ch), public judgment via BAILII / The National Archives mirror.
- Natixis SA v Marex Financial & Ors [2019] EWHC 2549 (Comm).
- Mercuria Energy Trading Pte Ltd v Citibank NA [2015] EWHC 1481 (Comm).
- Trafigura Pte Ltd & Anor v Gupta & Ors [2026] EWHC 159 (Comm), Courts and Tribunals Judiciary.
- Standard Chartered Bank v Pakistan National Shipping Corp & Ors [2001] EWCA Civ 55; [2002] UKHL 43.

---

## v0.1.1 Remediation Status

The three gaps identified by this report are now implemented in Skill v0.1.1:

- `counterparty_authorization_verification` — added as a normative independent-source verification procedure and TPA/forwarded-authorization playbook.
- `commodity_sampling_assay` — added as a normative sampling/inspection/assay procedure and high-value commodity substitution playbook.
- `documentary_credit_boundary` — added as a separate truth-domain/legal boundary and documentary-credit playbook.

Six regression fixtures (`FX-021` through `FX-026`) cover positive/negative safety behavior for these controls. ATP authority boundaries are unchanged.
