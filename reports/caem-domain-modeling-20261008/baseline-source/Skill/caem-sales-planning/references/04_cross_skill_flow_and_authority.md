# Cross-skill flow and authority

Status: proposed Sinera normative design derived from existing CAEM boundaries.

```text
market-intelligence
  -> counterparty-research
  -> sales-planning
      -> b2b-engagement -> authorized sender/application -> external evidence
      -> negotiation-planner -> b2b-engagement
      <- commercial-offer-analyzer (refresh inputs)
      <- supply-risk-analytics
      <- logistics-observer
      <- procurement-optimizer (scenario-only supply)
      -> atomizer only for independently authorized commercial artifacts
```

No downstream analytical package upgrades authority.

ATP-dependent promise, reservation and sales-order execution nodes are `PENDING_ATP` until implemented.

Global invariant:

```text
plan -> candidate/draft -> authorized principal/application -> execution domain
```

Never:

```text
plan -> direct execution
```
