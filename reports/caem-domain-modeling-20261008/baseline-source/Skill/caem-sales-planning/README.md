# caem-sales-planning

Bounded sales planning for Sinera.

Builds source-bound candidate account, allocation, pricing, revenue/margin, pipeline coverage, channel/territory and engagement-handoff scenarios from market, counterparty, commercial, supply, logistics and risk context.

## Boundary

This package is analytical only:

```text
SALES_PLAN != SALES_COMMITMENT
REVENUE_FORECAST != REVENUE_TRUTH
TARGET_ACCOUNT != QUALIFIED_BUYER
PIPELINE_STAGE != COMMERCIAL_STATE
CANDIDATE_SALES_ALLOCATION != RESERVED_INVENTORY
PRICE_CORRIDOR != AUTHORIZED_PRICE
SALES_TARGET != ATP_OBLIGATION
AI_RECOMMENDATION != COMMERCIAL_DECISION
authorityEffect = NONE
```

`caem-procurement-optimizer` output may be consumed only as scenario-only candidate supply. It never becomes available or reserved inventory.

ATP/order-promising/reservation nodes not yet implemented in Sinera are represented as `PENDING_ATP`. This is a readiness/dependency marker, not lifecycle state, failure, promise, reservation, or authority.

Version: `0.1.0`  
CAEM IR: `0.2`  
ATP interface target: `1.0.0`  
Authority effect: `NONE`
