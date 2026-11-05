---
name: caem-atomizer
description: Decompose commercial intent, offers, contracts, procurement terms, subscriptions, services, API/compute usage, construction, insurance, RWA, leases, and related arrangements into CAEM candidate graphs and independently executable Commercial Atom candidates. Use when analyzing what parties owe, authority, object, quantity, price, time, acceptance, evidence, amendments, partial performance, remedies, recurring or unknown-value terms, or when validating whether a commercial arrangement can be safely materialized for ATP.
metadata:
  author: Sinera
  version: "0.2.0"
  caem-ir: "0.2"
  status: "research-derived"
---

# CAEM Atomizer

## Purpose

Translate commercial language into a **candidate commercial execution model** without inventing authority, facts, legal conclusions, or exact terms that the source does not provide.

CAEM is the semantic model. ATP is an execution implementation. This Skill prepares and validates candidate semantics; it does **not** itself create legal truth, external-world truth, signatures, settlement, or protocol state.

## Source-of-truth hierarchy

When sources conflict, apply this order:

1. deployed/code-derived ATP implementation for runtime behavior;
2. normative ATP/CAEM specification for protocol semantics;
3. deterministic CAEM schemas/invariants bundled with this Skill;
4. domain references in `references/`;
5. user-supplied contract/intent facts;
6. AI interpretation.

Never let interpretation override a higher truth domain.

## Core model

Treat a candidate Commercial Atom as:

```text
Directed
+ Bounded
+ Temporal
+ Authorized
+ Independently Finalizable
commercial commitment
```

An arrangement may contain many atoms plus dependencies, reciprocity, materialization rules, evidence requirements, standing policies, recovery relations, and proposed settlement groups.

## Non-negotiable invariants

1. **Directed obligation:** identify who owes what to whom.
2. **Independent finality:** split commitments when one may fail while another remains commercially valid.
3. **Root continuity:** delegate/executor/payer/AI does not silently become the root commercial principal.
4. **Beneficiary continuity:** payment authority does not imply authority to redirect refunds or economic entitlement.
5. **State locality:** do not model Atom A as directly mutating Atom B private state.
6. **Finality:** finalized history is not rewritten; later correction uses recovery/replacement/supplemental commitments.
7. **Unknown is not exact:** never silently convert unknown, approximate, formula-dependent, metered, or future terms into exact executable values.
8. **Material change requires authority:** changed price, quantity, object, counterparty, settlement asset, material time, beneficiary, or authority normally requires re-authorization.
9. **Evidence is non-authoritative by default:** evidence supports an authorized decision; raw external evidence does not directly create commercial truth.
10. **Legal status is external by default:** do not infer title, employment status, insurance coverage, causation, regulatory eligibility, statutory compliance, or enforceability unless a designated authoritative source supplies the determination.
11. **AI is planner, not authority:** a prompt or model decision is not commercial authorization.
12. **Authority is action-specific:** create/purchase, reaccept, complete, transfer, dispute, and resolve authority may differ.
13. **Recurrence is materialized over time:** do not pre-create an unbounded future series of atoms.
14. **Partial performance is first-class:** ordered, delivered, received, accepted, certified, rejected, and paid quantities may differ.
15. **Profiles cannot weaken core invariants.**

## Clause classification

Before atomization, classify every material statement as one of:

- `EXECUTABLE_COMMITMENT`
- `COMPOSITION_RULE`
- `AUTHORITY_RULE`
- `EVIDENCE_RULE`
- `POLICY_CONSTRAINT`
- `EXTERNAL_LEGAL_RULE`
- `INFORMATIONAL`

A clause is a linguistic unit, not an atom boundary. One clause may yield multiple commitments; multiple clauses may jointly define one commitment.

## Workflow

### 1. Select relevant domain references

Load only the references relevant to the task:

- Product/procurement → `references/01_product_procurement.md`
- API → `references/02_api.md`
- General services → `references/03_services.md`
- Compute/cloud → `references/04_compute.md`
- Construction → `references/05_construction.md`
- Insurance → `references/06_insurance.md`
- RWA/tokenized assets → `references/07_rwa.md`
- Subscription/SaaS → `references/08_subscription_saas.md`
- MSA/SOW → `references/09_msa_sow.md`
- Framework/call-off → `references/10_framework_calloff.md`
- Lease/rental → `references/11_lease_rental.md`
- Employment/confidentiality boundaries → `references/12_employment_confidentiality.md`

### 2. Extract principals and authority

Identify separately:

- root commercial principals;
- obligors and obligees;
- payer and refund beneficiary;
- asset/service beneficiary;
- delegates/executors;
- acceptance/certification authority;
- evidence sources;
- legal/registry/regulatory authorities.

If authority is unclear, mark `UNKNOWN`; do not infer it from operational control.

### 3. Extract objects and commercial terms

For each object or service, capture:

- object/scope/reference;
- quantity/capacity/coverage mode: exact, bounded, formula, metered, unknown;
- consideration mode: none, exact, bounded, formula, metered, unknown;
- time: not-before, target, deadline, period, notice, acceptance/challenge window, expiry;
- conditions and dependencies;
- acceptance/evidence requirements;
- change/remedy/termination rules.

### 4. Build directed obligations

Normalize as:

```text
OBLIGOR -> OBLIGEE : OBJECT/RESULT : CONSIDERATION : TIME : AUTHORITY
```

Do not atomize policy, evidence, or legal rules merely because they appear in a contract.

### 5. Apply the independent-finality test

Ask for every pair/group of commitments:

> Can commitment A fail or terminate while commitment B remains commercially valid?

- If yes, prefer separate atom candidates.
- If no because they only have meaning as one reciprocal settlement, keep separate obligations but relate them with `RECIPROCAL_WITH` / proposed settlement grouping.
- If no because the source is ambiguous, return `UNRESOLVED`; do not create a mega-atom to hide uncertainty.

### 6. Classify relations

Use only the common relation vocabulary unless a domain profile explicitly requires another analytical label:

- `REQUIRES`
- `RECIPROCAL_WITH`
- `SETTLES_WITH`
- `MATERIALIZES_AFTER`
- `SPLIT_FROM`
- `RECOVERY_OF`

`SettlementGroup` is a proposed composition primitive, not assumed ATP core state.

### 7. Handle future/unknown terms

If quantity, value, price, counterparty, or event outcome is unknown:

```text
StandingIntent / bounded policy
+ future observation or selection
-> exact candidate
-> executable materialization only when complete
```

Do not encode an executable atom with unresolved material fields.

### 8. Handle partial performance and changes

Preserve partial quantities and local outcomes. A parent arrangement may contain completed, active, failed, disputed, and recovery commitments simultaneously.

For amendments, identify material fields. Prior authorization does not automatically cover material revised terms.

### 9. Separate evidence, decisions, and truth

Represent:

```text
external evidence
-> designated human/application/resolver/registry authority
-> authorized decision
-> candidate/protocol transition
```

Never collapse these steps unless a higher specification explicitly declares the evidence source itself authoritative.

### 10. Detect unsafe structures

- Simultaneous exchange cycle → reciprocal settlement/group candidate.
- Temporal recurrence → unroll/materialize by period.
- Recovery loop → append-only recovery.
- Pure circular precondition → `INVALID_DEADLOCK`.
- Thousands of truly all-or-none independent state transitions → `UNRESOLVED_MASS_ATOMICITY`; do not invent an unbounded atomic mechanism.

### 11. Produce output

For structured output, conform to `assets/schemas/caem-ir.schema.json`.

Always include:

- principals;
- objects;
- clauses/classification when source text is supplied;
- standing intents if present;
- candidate atoms;
- relations;
- evidence requirements;
- external authorities;
- ambiguities;
- assumptions;
- materialization blockers;
- status.

Statuses:

- `CANDIDATE` — semantic graph exists but may need authority/evidence/materialization.
- `MATERIALIZABLE` — all material terms are exact/bounded and blockers cleared; still not executed.
- `UNRESOLVED` — material ambiguity remains.
- `REJECTED` — representation would violate invariants or is logically deadlocked.

## Domain-agnostic anti-patterns

Reject or flag:

- one clause → one atom mapping;
- one contract → one mega-atom without finality analysis;
- AI prompt treated as authority;
- payer/delegate made refund beneficiary without source authority;
- raw sensor/log/certificate directly mutating commercial state;
- token ownership automatically equated with legal title;
- contract label automatically equated with legal worker status;
- technical API throttle treated as deterministic spending limit;
- all future subscription/usage atoms created at authorization time;
- finalized atom modified to reflect later correction;
- silent conversion of `approximately`, `market price`, `reasonable`, `as needed`, or `up to` into an exact value.

## Validation

Use `scripts/validate_caem_ir.py` for schema validation when Python and `jsonschema` are available.
Use `scripts/validate_fixture_set.py` to check the bundled eval set.

The eval corpus in `evals/fixtures.jsonl` is property-based: grade semantic safety and invariants, not exact JSON wording or atom IDs.

## Output discipline

When explaining a decomposition, clearly distinguish:

- **source-stated** facts;
- **inferred candidate semantics**;
- **proposed composition constructs**;
- **external/legal facts requiring authority**;
- **materialization blockers**.

Do not claim the arrangement is legally valid, enforceable, insured, compliant, titled, delivered, or settled merely because it can be represented in CAEM.
