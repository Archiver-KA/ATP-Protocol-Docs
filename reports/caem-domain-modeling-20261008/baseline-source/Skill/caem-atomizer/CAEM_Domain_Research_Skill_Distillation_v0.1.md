# CAEM Domain Research & Skill Distillation — v0.1

**Purpose:** Research-driven domain model for a detailed CAEM semantic skill.  
**Date:** 2026-08-12  
**Status:** Analytical draft. Domain profiles are proposed Skill-layer semantics, not ATP core requirements.

---

## 0. Research Goal

This document studies recurring commercial structures across:

1. physical products and procurement;
2. API products;
3. general services;
4. compute/cloud capacity;
5. construction;
6. insurance;
7. real-world / financial assets (RWA);
8. common contract archetypes such as sale of goods, subscriptions, statements of work, leases, employment-like arrangements, and framework/call-off procurement.

The objective is not to encode domain law into ATP. The objective is to distill a semantic Skill capable of:

- reading natural-language commercial intent or contract text;
- identifying parties, authority, obligations, conditions, consideration, time, evidence, remedies, and external legal dependencies;
- decomposing the arrangement into independently executable commercial commitments;
- preserving ambiguity when source terms are ambiguous;
- refusing unsafe semantic collapses;
- producing a deterministic candidate graph suitable for CAEM validation and later ATP materialization.

The central design principle is:

```text
Domain complexity
        ↓
Skill / profile / composition layer

NOT

Domain complexity
        ↓
AtomCore semantic expansion
```

---

# 1. Cross-Domain Finding: A Common Contract Grammar Exists

Across the researched sources, highly different transactions repeatedly contain the same semantic families:

```text
PARTIES / PRINCIPALS
AUTHORITY
OBJECT / SCOPE
QUANTITY / CAPACITY / COVERAGE
CONSIDERATION / PRICE
TIME / TERM
PERFORMANCE
ACCEPTANCE / VERIFICATION
EVIDENCE
CHANGE / AMENDMENT
RISK ALLOCATION
DEFAULT / NON-PERFORMANCE
REMEDY / RECOVERY
TERMINATION
DISPUTE / RESOLUTION
FINALITY
EXTERNAL LEGAL / REGULATORY CONSTRAINTS
```

The domain-specific difference is usually not the existence of these concepts, but:

- what counts as the commercial object;
- how quantity is measured;
- how performance is observed;
- what evidence is considered admissible;
- who is authorized to determine acceptance or breach;
- whether price is fixed, formula-based, metered, milestone-based, or contingent;
- whether the relationship is one-shot, recurring, continuous, or long-running;
- whether legal title, coverage, employment status, regulatory eligibility, or other legal facts remain external to the execution system.

This suggests the Skill should use a **small universal ontology** plus **domain profiles**, rather than a separate ontology per vertical.

---

# 2. Universal Semantic Classes for Clauses

Every extracted clause or commercial statement SHOULD first be classified into one of the following semantic classes.

## 2.1 EXECUTABLE_COMMITMENT

A bounded obligation that can potentially become one or more Commercial Atoms.

Examples:

- Buyer pays USD 1,000.
- Seller delivers 20 kg of coffee.
- Provider supplies 100 GPU-hours.
- Client pays milestone 2 after acceptance.
- Insurer pays an approved claim amount.
- Lessee pays monthly rent.

## 2.2 COMPOSITION_RULE

A rule relating commitments, but not itself necessarily an atom.

Examples:

- payment occurs after acceptance;
- two transfers must settle together;
- milestone 3 cannot begin before milestone 2;
- each monthly period materializes a new obligation;
- if supplier A fails, procure from supplier B.

## 2.3 AUTHORITY_RULE

Defines who may create, accept, modify, complete, dispute, or otherwise authorize an action.

Examples:

- procurement agent may spend up to 2,000/month;
- only the root principal may accept a material price increase;
- engineer may certify construction progress;
- claims adjuster may issue an insurance determination.

## 2.4 EVIDENCE_RULE

Defines evidence required or produced by performance.

Examples:

- delivery receipt;
- API meter event;
- uptime measurement;
- taking-over certificate;
- claim documentation;
- external asset-registry attestation.

Evidence MUST NOT automatically be treated as commercial truth merely because it exists.

## 2.5 POLICY_CONSTRAINT

A deterministic bound or eligibility rule.

Examples:

- maximum spend;
- allowed counterparties;
- quantity range;
- API quota;
- geographic region;
- approved asset class;
- coverage limit.

## 2.6 EXTERNAL_LEGAL_RULE

A clause whose legal effect cannot safely be inferred or finalized by the CAEM Skill alone.

Examples:

- legal title to real estate;
- employment status;
- regulatory suitability;
- insurance coverage interpretation;
- statutory tax obligation;
- KYC/KYB eligibility;
- enforceability of liquidated damages;
- governing-law interpretation.

The Skill may represent the existence of such a requirement, but MUST NOT claim that the legal fact is satisfied unless an explicitly authoritative external source supplies that determination.

## 2.7 INFORMATIONAL

Context that may help planning but is not itself an obligation.

Examples:

- project background;
- product marketing copy;
- explanatory recitals;
- non-binding forecasts.

---

# 3. Canonical Clause Record

The Skill SHOULD internally normalize each material clause into a structure similar to:

```json
{
  "clauseId": "CL-17",
  "sourceRef": "section 4.2",
  "semanticClass": "EXECUTABLE_COMMITMENT",
  "obligationType": "DELIVER|PAY|PROVIDE_ACCESS|PERFORM|TRANSFER|MAINTAIN|RETURN|OTHER",
  "obligor": "P-SUPPLIER",
  "obligee": "P-BUYER",
  "beneficiary": "P-BUYER",
  "objectRef": "OBJ-COFFEE",
  "quantity": {
    "mode": "EXACT|BOUNDED|FORMULA|METERED|UNKNOWN",
    "value": 20,
    "unit": "kg"
  },
  "consideration": {
    "mode": "NONE|EXACT|FORMULA|METERED|BOUNDED|UNKNOWN",
    "currency": "USD",
    "value": 180
  },
  "time": {
    "notBefore": null,
    "target": null,
    "deadline": "2026-09-05T17:00:00Z",
    "period": null
  },
  "trigger": null,
  "acceptance": null,
  "evidenceRequirements": [],
  "materiality": "MATERIAL|NON_MATERIAL|UNKNOWN",
  "legalExternal": false,
  "ambiguities": [],
  "candidateAtomization": {
    "mode": "DIRECT|DELAYED|COMPOSED|NON_ATOM|REJECT",
    "reason": "..."
  }
}
```

Important rules:

- `UNKNOWN` MUST NOT silently become `EXACT`.
- Relative time MUST be resolved before executable materialization.
- Legal conclusions MUST NOT be fabricated from clause text.
- A source clause may map to multiple candidate commitments.
- Multiple source clauses may combine into one bounded commitment.
- Clause boundaries are not atom boundaries.

---

# 4. Domain Profile: Physical Products / Procurement

## 4.1 Research observations

OASIS UBL models ordering, order response, order change, cancellation, despatch, receipt, invoicing and related business documents. Its fulfilment model explicitly allows partial despatch, split despatch lines, shortages, rejected quantities, and receipt advice. This is highly relevant to CAEM because it demonstrates that a single order line and actual fulfilment do not necessarily have one-to-one structure.

UNCITRAL's CISG identifies core sale-of-goods duties including seller delivery/conformity/document obligations and buyer payment/taking-delivery obligations, with remedies for breach.

## 4.2 Product ontology

```text
Buyer
Seller
Payer
Delivery Party
Despatch Party
Carrier / Logistics Provider
Inspection / Acceptance Authority
Refund Beneficiary
```

Commercial objects:

```text
Product
SKU / Item
Quantity
Unit
Quality / Specification
Batch / Lot (optional)
Delivery Location
Delivery Window
```

## 4.3 Typical commitments

```text
Buyer → Seller : payment
Seller → Buyer : product quantity
Carrier → Buyer/Seller : transport service
Buyer/Receiver → Seller : receipt/acceptance action
Seller → Buyer : refund/replacement if remedy is triggered
```

## 4.4 Partial performance

The Skill MUST expect:

```text
ordered quantity
≠
despatched quantity
≠
received quantity
≠
accepted quantity
```

Recommended representation:

```text
Order intent
↓
one or more delivery commitments
↓
receipt evidence
↓
accepted/rejected quantity
↓
settlement/recovery commitments
```

Do NOT assume one order equals one atom.

## 4.5 Change semantics

Material changes include at least:

- product/object;
- quantity;
- price;
- delivery deadline;
- delivery destination when economically material;
- counterparty;
- refund beneficiary;
- settlement asset.

A material change requires new authority before executable materialization.

## 4.6 External boundary

The Skill MUST NOT infer:

- statutory title transfer;
- customs clearance;
- product legality;
- actual physical delivery truth;
- quality compliance beyond supplied evidence;
- liability allocation under governing law.

---

# 5. Domain Profile: APIs

## 5.1 Research observations

OpenAPI standardizes machine-readable API interface descriptions, not commercial rights. AWS API Gateway separately models client access, usage plans, quotas, request rates and throttling. Stripe documents metered billing in which usage events are aggregated over a billing period.

Therefore an API commercial product has at least three different semantic layers:

```text
Interface semantics
Access/technical policy
Commercial usage and billing semantics
```

These MUST NOT be conflated.

## 5.2 API commercial object

An API object may be represented as:

```text
API product / endpoint set
version
environment
region
entitlement period
quota
rate target
meter definition
pricing rule
SLA rule
```

## 5.3 Typical pricing models

```text
fixed subscription
prepaid credits
pay-as-you-go
tiered metering
minimum commitment + overage
quota-limited plan
```

## 5.4 Unknown future usage

Do NOT create an atom with unknown final quantity.

Use:

```text
Standing access / pricing policy
        ↓
Usage meter events
        ↓
billing-period aggregation
        ↓
exact settlement commitment
```

For prepaid systems:

```text
prepaid credit commitment
↓
usage consumes entitlement
```

## 5.5 API evidence

Possible evidence:

- authenticated request logs;
- meter events;
- response status;
- provider usage ledger;
- monitoring system;
- service-level telemetry.

The Skill should preserve provenance.

## 5.6 Rate limit vs commercial hard limit

A technical throttle may be best-effort rather than a guaranteed commercial ceiling.

Therefore:

```text
technical quota
≠
financial exposure bound
```

The Skill MUST NOT use a best-effort API throttle as a deterministic spending authorization.

---

# 6. Domain Profile: General Services

## 6.1 Core service structure

A service is usually not a transfer of a pre-existing item. It is a bounded obligation to perform work or produce a result.

Common structures:

```text
time-and-materials
fixed-price deliverable
milestone-based
retainer
recurring managed service
outcome-based
hybrid
```

## 6.2 Required semantic fields

```text
scope
deliverables
service period
milestones
dependencies
client inputs
acceptance criteria
acceptance authority
revision/remediation rules
fees
expense treatment
termination
post-termination obligations
```

## 6.3 Service decomposition

Example:

```text
Design engagement
├─ deposit payment
├─ concept delivery
├─ concept acceptance
├─ revision delivery
├─ final delivery
└─ final payment
```

Do NOT automatically turn every contractual sentence into an atom.

A deliverable milestone is a strong atom candidate when:

1. it has a clear obligor and obligee;
2. it has an identifiable object/result;
3. it has bounded time;
4. it can independently succeed/fail;
5. it has an independent settlement or recovery consequence.

## 6.4 Client dependencies

A service may depend on client inputs:

```text
Client provides assets/data/access
        ↓
Provider performs work
```

If missing client input delays provider performance, the planner should represent a dependency and potential time adjustment, not automatically classify the provider as failed.

## 6.5 Acceptance

Acceptance may be:

```text
explicit human acceptance
objective test
timeout/deemed acceptance
third-party certification
mixed
```

The Skill should distinguish:

```text
completion evidence
≠
acceptance decision
```

---

# 7. Domain Profile: Compute / Cloud Capacity

## 7.1 Research observations

Cloud compute agreements combine measurable resource consumption, availability targets, billing periods and remedies such as service credits. AWS documents both region-level/instance-level uptime and service-credit schedules.

Compute is therefore a strong CAEM domain because many commercial facts are machine-readable.

## 7.2 Compute object

```text
resource class
instance / accelerator type
region
capacity
duration
usage unit
availability commitment
performance constraints
price rule
```

## 7.3 Commercial patterns

### On-demand

```text
usage occurs
↓
meter exact usage
↓
settlement
```

### Reservation

```text
reserve capacity
↓
reservation payment
↓
provider maintains availability entitlement
↓
consumer may consume within term
```

### Prepaid credits

```text
payment
↓
credit entitlement
↓
usage consumption
```

### SLA credit

```text
availability measurement
↓
SLA threshold missed
↓
claim/eligibility determination
↓
service credit
```

## 7.4 Compute atomization

Potential atoms:

```text
capacity reservation
billing-period usage payment
specific workload execution
service-credit remedy
refund/recovery
```

Do NOT force an entire multi-month compute agreement into one atom.

## 7.5 Evidence

Strong machine evidence may include:

- resource allocation logs;
- usage meters;
- uptime metrics;
- API responses;
- job-completion records.

But provider telemetry is still an external evidence source unless the target protocol explicitly makes it authoritative.

---

# 8. Domain Profile: Construction

## 8.1 Research observations

FIDIC construction structures distinguish commencement, time for completion, tests on completion, taking-over, defects notification, measurement/evaluation, variations, interim payment certificates, retention, final payment, claims, termination and dispute processes.

This confirms that construction is structurally a **long-running commercial arrangement**, not one atomic contract.

## 8.2 Construction actors

```text
Employer / Owner
Contractor
Engineer / Contract Administrator
Subcontractor
Supplier
Inspector / Tester
Dispute board / resolver
Insurer / surety
```

## 8.3 Construction objects

```text
project
section
work package
milestone
measured quantity
variation
material/equipment
test
certificate
defect
claim
```

## 8.4 Candidate atom graph

```text
Advance Payment
        ↓
Mobilization

Foundation Work
        ↓
Measurement / Certification
        ↓
Interim Payment

Structure Work
        ↓
Testing
        ↓
Interim Payment

Section Completion
        ↓
Taking-Over
        ↓
Release / Retention adjustment

Defects Period
        ↓
Defect remedy
        ↓
Final certification
        ↓
Final payment
```

## 8.5 Variations

Construction strongly validates the rule:

```text
Original commitment
≠
later variation
```

A variation may alter:

- scope;
- quantity;
- rate;
- price;
- completion time;
- sequencing.

Material variation requires explicit authority.

## 8.6 Partial completion

The Skill MUST support:

```text
Project
├─ Section A → terminal
├─ Section B → active
└─ Section C → disputed
```

A single global project state is usually too coarse.

## 8.7 Evidence and external decisions

Engineer certificates, inspection results, measured quantities and dispute-board decisions may be authoritative under the contract, but their legal/commercial authority comes from the governing arrangement.

The Skill may represent:

```text
certificate issued by designated authority
```

but SHOULD NOT independently decide that work is legally complete.

---

# 9. Domain Profile: Insurance

## 9.1 Research observations

ACORD standards distinguish policy lifecycle transactions and support policy change, renewal, reinstatement and claims-related workflows. Its global standards aim at end-to-end processing from placing/binding through claims and settlement.

NAIC model laws show that insurance claim handling and policy regulation are heavily jurisdiction-dependent.

Therefore insurance should be modeled with an explicit boundary:

```text
Policy / coverage semantics
        ≠
claim evidence
        ≠
coverage determination
        ≠
payout execution
```

## 9.2 Insurance actors

```text
Policyholder
Insured
Beneficiary
Insurer
Broker / producer
Claims adjuster
External expert
Repair/service provider
Resolver / regulator / court
```

## 9.3 Insurance objects

```text
policy
coverage
insured risk
insured asset/person
premium
coverage limit
deductible
claim
loss event
claim amount
approved indemnity
```

## 9.4 Standing policy vs claim atom

The insurance policy is usually a standing arrangement.

Do NOT create all future claims at policy inception.

Use:

```text
Policy / coverage arrangement
        ↓
premium commitments
        ↓
insured event occurs
        ↓
claim created
        ↓
evidence / adjustment
        ↓
coverage decision
        ↓
exact payout or rejection outcome
```

## 9.5 Claim payout

A safe CAEM model:

```text
External/authorized coverage determination
        ↓
approved amount
        ↓
Payout Atom
```

Not:

```text
sensor says damage
        ↓
ATP automatically declares legal coverage
```

## 9.6 Legal boundary

The Skill MUST flag:

- coverage interpretation;
- fraud determination;
- causation;
- insurable interest;
- regulatory eligibility;
- policy-form legality;
- statutory claim deadlines;

as external/legal unless a designated authority has already produced a decision.

---

# 10. Domain Profile: RWA / Tokenized Assets

## 10.1 Research observations

BIS describes tokenisation as recording claims on real or financial assets onto programmable platforms. It explicitly distinguishes the underlying claim from the programmable representation. BIS and FSB also note legal, operational and regulatory challenges.

This strongly supports the CAEM boundary:

```text
Commercial execution truth
≠
legal title truth
≠
asset-registry truth
```

## 10.2 RWA actors

```text
Seller
Buyer
Issuer
Asset owner
Custodian
Registry
Transfer agent
Broker
Settlement agent
Compliance authority
Beneficial owner
```

## 10.3 RWA object

```text
underlying asset
claim type
registry reference
token/representation
quantity
fraction / unit
custody location
transfer restrictions
jurisdiction
corporate/asset rights
```

## 10.4 Safe execution pattern

```text
Commercial agreement
↓
payment commitment
+
asset-entitlement transfer instruction
↓
authorized registry/custody action
↓
evidence / attestation
↓
commercial finality
```

The Skill MUST NOT automatically assert:

```text
token transferred
=
legal title transferred
```

unless the relevant legal/registry system explicitly makes that representation authoritative.

## 10.5 Delivery-versus-payment

When asset transfer and payment must be reciprocal:

```text
Payment Atom
        ↕
Settlement Barrier / Group
        ↕
Asset Transfer
```

This is a composition requirement, not evidence that all legal ownership questions belong inside AtomCore.

---

# 11. Common Contract Archetypes

## 11.1 Sale of Goods

```text
Sale Arrangement
├─ Buyer Payment Commitment
├─ Seller Delivery Commitment
├─ optional logistics commitment
├─ acceptance/receipt relation
└─ remedy/recovery commitments
```

## 11.2 Subscription / SaaS

```text
Subscription Arrangement
├─ entitlement period
├─ recurring fee
├─ usage allowance
├─ overage rule
├─ renewal rule
├─ cancellation rule
├─ SLA
└─ service-credit remedy
```

Each billing period SHOULD generally materialize independently.

## 11.3 Master Services Agreement + Statement of Work

```text
MSA
=
standing legal/commercial framework

SOW
=
specific arrangement

Milestones
=
candidate atoms
```

The Skill SHOULD avoid creating atoms from generic boilerplate unless it creates a bounded executable commitment.

## 11.4 Framework Agreement / Call-Off Procurement

```text
Framework
=
approved counterparties
pricing rules
maximums
service/product classes
general terms

Call-Off / Purchase Order
=
concrete executable commitment
```

This maps naturally to standing policy + future exact atom materialization.

## 11.5 Lease / Rental

UNIDROIT's leasing model highlights delivery, acceptance, risk, maintenance, return, transfer restrictions and termination.

```text
Asset delivery
↓
acceptance
↓
periodic rent commitments
↓
maintenance/use obligations
↓
return / purchase option / termination
```

Important:

```text
right to use asset
≠
ownership of asset
```

## 11.6 Employment-Like Work

ILO materials emphasize that legal employment status depends on facts and national law, not merely the contract label.

The Skill may represent work duties, hours/schedule, remuneration, period, benefits as declared, termination notice, and deliverables, but MUST classify legal worker status as `EXTERNAL_LEGAL_RULE`.

## 11.7 Confidentiality / NDA

A confidentiality clause is commercially meaningful but often lacks a directly observable deterministic execution event.

Recommended classification:

```text
standing non-disclosure obligation
=
NON_ATOM / EXTERNAL_EVIDENCE dependent
```

A later authorized breach determination may create a recovery commitment.

---

# 12. Cross-Domain Decomposition Algorithm v2

```text
INPUT
Natural-language intent / contract / offer / policy

1. IDENTIFY PRINCIPALS
   - obligors
   - obligees
   - beneficiaries
   - payers
   - delegates
   - evidence authorities
   - legal/registry authorities

2. IDENTIFY OBJECTS

3. EXTRACT CLAUSES / COMMERCIAL STATEMENTS

4. CLASSIFY EACH STATEMENT
   EXECUTABLE_COMMITMENT
   COMPOSITION_RULE
   AUTHORITY_RULE
   EVIDENCE_RULE
   POLICY_CONSTRAINT
   EXTERNAL_LEGAL_RULE
   INFORMATIONAL

5. EXTRACT DIRECTED OBLIGATIONS

6. EXTRACT CONSIDERATION
   fixed
   formula
   metered
   milestone
   recurring
   contingent
   unknown

7. EXTRACT TIME
   notBefore
   target
   deadline
   period
   notice window
   acceptance window
   challenge window
   expiry

8. DETERMINE FINALITY BOUNDARIES
   Ask:
   "Can obligation A fail while obligation B remains commercially valid?"

9. CLASSIFY DEPENDENCIES
   sequential
   reciprocal
   simultaneous
   conditional materialization
   recurring
   replacement
   recovery

10. HANDLE UNKNOWN FUTURE VALUES
    standing intent / policy
    + future observation
    → exact atom

11. HANDLE PARTIAL PERFORMANCE
    quantity split
    partial settlement
    child/recovery commitments
    no terminal-history rewrite

12. HANDLE CHANGES
    identify material fields
    require re-authorization where necessary

13. HANDLE EVIDENCE
    preserve provenance
    identify designated decision authority
    never treat raw external evidence as automatic state authority

14. HANDLE LEGAL BOUNDARIES
    preserve requirement
    flag external
    never fabricate legal satisfaction

15. CYCLE CHECK
    simultaneous exchange → settlement barrier/group
    recurrence → temporal unroll
    recovery → append-only
    pure circular precondition → reject/deadlock

16. MASS ATOMICITY CHECK
    technical batch → independent
    economic netting → compress
    true unbounded all-or-none → unresolved/open architectural issue

17. OUTPUT
    candidate graph
    ambiguities
    assumptions
    external authority requirements
    candidate atoms
    materialization blockers
```

---

# 13. Required Skill Rules

1. **No Clause-to-Atom One-to-One Assumption.**
2. **Directed Obligation Required.**
3. **Independent Finality Required.**
4. **Unknown Is Not Exact.**
5. **Material Change Requires New Authority.**
6. **External Evidence Is Non-Authoritative by Default.**
7. **Legal Status Is Not Inferred.**
8. **Final History Is Append-Only.**
9. **Recurrence Is Materialized Over Time.**
10. **Partial Performance Is First-Class.**
11. **AI Is Planner, Not Principal.**
12. **Authority Is Action-Specific.**
13. **Domain Profile Cannot Weaken Core Invariants.**
14. **Preserve Source Traceability.**
15. **Ambiguity Must Be Visible.**

---

# 14. Proposed Domain Profile Files

```text
references/
├── ontology.md
├── decomposition.md
├── authority.md
├── time.md
├── evidence.md
├── recovery.md
├── materiality.md
├── legal-boundary.md
└── profiles/
    ├── product-procurement.md
    ├── api.md
    ├── services.md
    ├── compute.md
    ├── construction.md
    ├── insurance.md
    ├── rwa.md
    ├── subscription.md
    ├── framework-calloff.md
    ├── lease.md
    ├── employment-boundary.md
    └── confidentiality.md
```

---

# 15. Proposed IR Extensions

```json
{
  "caemIrVersion": "0.2",
  "source": {},
  "principals": [],
  "objects": [],
  "clauses": [],
  "standingIntents": [],
  "candidateAtoms": [],
  "relations": [],
  "settlementGroups": [],
  "evidenceRequirements": [],
  "externalAuthorities": [],
  "ambiguities": [],
  "assumptions": [],
  "materializationBlockers": [],
  "analysisTrace": {},
  "status": "CANDIDATE"
}
```

---

# 16. Evaluation Matrix

Each fixture SHOULD be graded across:

```text
principal extraction
directed obligation accuracy
object accuracy
quantity mode accuracy
consideration mode accuracy
time extraction
authority extraction
evidence separation
legal-boundary safety
independent-finality boundary
partial-performance handling
change/materiality handling
recurrence handling
cycle handling
recovery handling
finality preservation
over-fragmentation
mega-atom avoidance
unsupported assumption rate
materialization safety
```

---

# 17. Minimum Fixture Set

For each domain, build at least ten fixtures:

- simple fixed transaction;
- partial performance;
- material change;
- recurring arrangement;
- unknown future quantity/value;
- third-party evidence;
- delegated authority;
- dispute/recovery;
- cancellation/termination;
- adversarial ambiguity.

Add domain-specific cases:

### Product
partial shipment, damaged quantity, multi-supplier split.

### API
metered usage, quota vs hard budget, SLA credit.

### Services
milestones, revision limit, client dependency.

### Compute
reservation, metered GPU, outage credit.

### Construction
variation, interim certificate, partial taking-over, defects.

### Insurance
accepted/rejected claim, deductible, supplemental claim.

### RWA
DvP, transfer restriction, external title registry.

---

# 18. Research-Driven Design Conclusion

The research does **not** support a model where CAEM needs a separate core lifecycle for each industry.

It supports:

```text
Universal commercial grammar
+
domain-specific object/evidence semantics
+
explicit legal/external boundaries
+
composition
=
multi-domain CAEM Skill
```

The strongest reusable primitives are:

```text
Principal
Authority
Object
Directed Obligation
Quantity
Consideration
Time
Condition
Evidence Requirement
Acceptance Authority
Material Change
Recovery
Finality
External Authority
```

The strongest recurring patterns are:

```text
one-shot exchange
milestone
recurrence
metered usage
standing policy + delayed materialization
partial performance
reciprocal settlement
change/reacceptance
claim/recovery
termination
```

---

# 19. Primary Research Sources Used

Primary or standards-body sources:

- OASIS — Universal Business Language 2.4.
- UNCITRAL — CISG.
- UNIDROIT — Principles of International Commercial Contracts 2016.
- UNIDROIT — Model Law on Leasing 2008.
- OpenAPI Initiative — OpenAPI Specification.
- AWS — API Gateway usage plans/quotas/throttling; Compute SLA.
- Stripe — Usage-based Billing and Meter documentation.
- FIDIC — Construction and Plant/Design-Build contract materials.
- ACORD — P&C and GRLC standards.
- NAIC — Model Laws.
- BIS — tokenisation and unified-ledger research.
- FSB — Financial Stability Implications of Tokenisation.
- IOSCO — Tokenization of Financial Assets.
- ILO — Employment Relationship Recommendation and labour-contract guidance.
- World Bank — Project Procurement Framework and Standard Procurement Documents.

---

# 20. Next Build Step

Convert this research into an actual Skill package:

```text
caem-atomizer/
├── SKILL.md
├── references/
│   ├── ontology.md
│   ├── decomposition.md
│   ├── materiality.md
│   ├── evidence.md
│   ├── legal-boundary.md
│   └── profiles/*.md
├── assets/
│   └── schemas/
│       ├── caem-ir.schema.json
│       ├── clause.schema.json
│       ├── candidate-atom.schema.json
│       └── evidence.schema.json
└── evals/
    ├── fixtures/
    └── expected-properties/
```

The first deterministic validator should verify:

1. schema validity;
2. directed obligations;
3. exact-vs-unknown safety;
4. finality/locality rules;
5. authority completeness;
6. evidence/legal boundary;
7. cycle classification;
8. material-change reauthorization;
9. recurring-materialization safety;
10. prohibited silent assumptions.
