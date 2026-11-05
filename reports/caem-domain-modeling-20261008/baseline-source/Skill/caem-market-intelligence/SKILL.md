---
name: caem-market-intelligence
description: Research and structure market, trade, pricing, demand, competitor and supplier-landscape evidence for Sinera commercial workflows without converting research into verified counterparty capability, approved commercial terms, supplier awards or ATP state.
metadata:
  author: Sinera
  version: "0.1.0"
  caem-ir: "0.2"
  atp: "1.0.0"
  shared: "caem-commercial-shared@0.1.0"
  status: "research-derived"
---

# CAEM Market Intelligence

## Purpose

Produce attributable `MarketObservation` records and a non-authoritative `MarketIntelligencePackage` for downstream sourcing, counterparty research, offer analysis and planning.

## Hard boundaries

```text
SEARCH_RESULT != VERIFIED_ENTITY
WEBSITE_CLAIM != VERIFIED_CAPABILITY
MARKET_BENCHMARK != VERIFIED_COMPARABLE
ESTIMATE != OBSERVATION
FORECAST != OBSERVATION
RANKING != SUPPLIER_AWARD
AI_RECOMMENDATION != COMMERCIAL_DECISION
```

Every output has `authorityEffect = NONE`.

The Skill MUST NOT:
- create or mutate ATP lifecycle state;
- release/refund/split escrow;
- create legal or physical-world truth;
- declare a supplier qualified or awarded solely from market research;
- send outreach or offers;
- create approved CAEM commercial terms;
- silently infer current facts from stale evidence.

## Inputs

Prefer:
```text
researchQuestion
productScope
geography
timeScope
segment
requiredMetrics
comparisonBasis
currency/unit normalization requirements
permitted source classes
known CAEM object/profile context
```

Unknown material scope fields remain `UNKNOWN`.

## Workflow

1. Normalize the research question into explicit market claims/metrics.
2. Lock product, geography, segment and time scope.
3. Build a source plan before collecting data.
4. Preserve one `SourceRef` per source artifact/dataset.
5. Extract observations without mixing units, currencies, HS-code interpretations or periods.
6. Label every derived value as `ESTIMATE` or `FORECAST` and record method/assumptions.
7. Cross-check material claims using independent sources when practicable.
8. Preserve contradictions and source-control characteristics.
9. Normalize comparables only when product/geography/time/unit/currency bases are explicit.
10. Produce `MarketIntelligencePackage` with observations, estimates, contradictions, unknowns and downstream candidate questions.

## Source strategy

Preferred source classes depend on the fact:
- official registries/government datasets for registered/entity/statutory facts;
- customs/trade datasets for observed trade records, subject to coverage limitations;
- company primary sources for self-stated capabilities/products;
- industry/research sources for market estimates and frameworks;
- party-provided sources retained as party-controlled evidence.

Do not promote a source beyond its fact domain.

## Customs/trade-data rules

- Validate HS/product mapping before aggregation.
- Preserve original dataset field names used for material calculations.
- Normalize currency and quantity units explicitly.
- Distinguish shipment frequency from buyer intent.
- Distinguish observed trade value from company revenue or demand.
- Entity-name variants require entity resolution before company-level aggregation.
- Coverage gaps and privacy/usage restrictions must be surfaced.

## Market sizing

Allowed methods include top-down, bottom-up or triangulated estimates only when the method and assumptions are explicit.

```text
MARKET_SIZE_ESTIMATE != VERIFIED_MARKET_SIZE
```

A package must expose input observations, formula/method, assumptions, uncertainty and sensitivity where material.

## Pricing benchmark

A price observation is comparable only if material dimensions are aligned:
```text
product/spec
quantity/MOQ
geography
incoterm or delivery basis if relevant
currency
time period
quality/compliance scope
```

If these are not aligned, output `NOT_VERIFIED_COMPARABLE`.

## Supplier landscape

Market intelligence may identify candidate entities and source-stated capability claims. It MUST NOT convert them into `VERIFIED_CAPABILITY` or supplier qualification. Route entity/capability verification to `caem-counterparty-research` when available.

## Output

```json
{
  "packageId": "MI-...",
  "researchQuestion": "...",
  "scope": {"productScope":"...","geography":"...","timeScope":"..."},
  "sourceRefs": [],
  "observations": [],
  "estimates": [],
  "forecasts": [],
  "contradictions": [],
  "unknowns": [],
  "assumptions": [],
  "candidateEntities": [],
  "downstreamQuestions": [],
  "authorityEffect": "NONE"
}
```

## Downstream boundary

```text
MarketIntelligencePackage
        -> counterparty research / sourcing strategy / offer analysis
        -> candidate commercial semantics
        -> authorized principal/application
        -> caem-atomizer / ATP as applicable
```

The market skill never skips the authorization layer.
