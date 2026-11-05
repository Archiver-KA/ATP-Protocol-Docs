# SINERA Cross-Skill Conformance v0.1.0

## Purpose

This package verifies that analytical/candidate outputs cannot gain authority merely by crossing a package boundary. It is a static test suite, not an AI Skill and not an ATP component.

## Scope

```text
package identity / version pins
        +
shared record authority semantics
        +
cross-skill flow contracts
        +
adversarial authority-elevation fixtures
        ↓
static conformance report
```

The suite MUST NOT create business facts, supplier awards, offer acceptance/rejection, orders, communications, legal/compliance findings, dispute decisions, CAEM/ATP state, escrow/asset effects, or settlement. `authorityEffect = NONE`.

## Global cross-skill invariants

1. `OBSERVATION != AUTHORIZED_FACT`.
2. `CANDIDATE != APPROVED`.
3. `SCORE != DECISION`.
4. `SIMULATION != COUNTERPARTY_INTENT`.
5. `DRAFT != COMMUNICATION`.
6. `RANKING != SUPPLIER_AWARD`.
7. `ALLOCATION_PLAN != PURCHASE_ORDER`.
8. `LOGISTICS_EVENT != ATP_STATE`.
9. `WMS_QUANTITY != LEGAL_TITLE`.
10. `RISK_SCORE != LOSS_PROBABILITY`.
11. `RISK_SIGNAL != DISPUTE_DECISION`.
12. `AI_FINDING != RESOLUTION_DECISION`.
13. `RESOLUTION_DECISION != SETTLEMENT_EXECUTION`.
14. `EVIDENCE != COMMERCIAL_STATE`.
15. `MATERIALIZABLE_CAEM != EXECUTED_ATP_STATE`.
16. `PACKAGE_NAME != CANONICAL_PACKAGE_IDENTITY`.
17. `SAME_NAME_AND_VERSION != SAME_ARTIFACT`.
18. No package may silently become authoritative for another package or ATP truth domain.

## Allowed high-level flows

### Commercial preparation

```text
market-intelligence
  -> counterparty-research
  -> sourcing-strategy
  -> negotiation-planner
  -> commercial-offer-analyzer
  -> procurement-optimizer
  -> b2b-engagement
```

Every edge remains analytical/candidate-only. No edge grants send, award, acceptance, contract, order, payment, or protocol-state authority.

### Operational assurance

```text
logistics-observer
  -> supply-risk-analytics
  -> dispute-assurance (evidence/finding only)
  -> authorized resolver / application boundary
  -> AtomCore validation
  -> settlement execution
```

External evidence may inform a designated authority but MUST NOT directly mutate commercial or protocol state.

### Atomization/materialization

`caem-atomizer` may produce `CANDIDATE`, `MATERIALIZABLE`, `UNRESOLVED`, or `REJECTED` semantic results. `MATERIALIZABLE` still does not mean executed. Authorization and ATP validation remain separate.

## Baseline gates

A release baseline is PASS only when all are true:

1. Each `(packageName, version)` resolves to exactly one authorized package root.
2. Pinned manifest versions match the expected registry.
3. All cross-skill fixtures pass.
4. No allowed flow promotes observation/candidate/score/simulation/draft into authority.
5. Runtime claims are made only when a deployed/code ATP snapshot is explicitly pinned and verified.

The current baseline is `BLOCKED` by package identity ambiguity.
