# Commercial Skill Boundaries

```text
SEARCH_RESULT != VERIFIED_ENTITY
WEBSITE_CLAIM != VERIFIED_CAPABILITY
RANKING_SCORE != SUPPLIER_AWARD
MARKET_BENCHMARK != VERIFIED_COMPARABLE
NEGOTIATION_PLAN != AUTHORITY_TO_OFFER
SIMULATED_VENDOR_RESPONSE != ACTUAL_VENDOR_INTENT
GENERATED_TERM != APPROVED_TERM
OPTIMIZATION_RESULT != EXECUTION_AUTHORITY
LOGISTICS_EVENT != ATP_STATE
WMS_QUANTITY != LEGAL_TITLE
AI_RECOMMENDATION != COMMERCIAL_DECISION
```

All shared records default to `authorityEffect = NONE`.

Only a separately authorized principal/application/resolver may convert analysis into a commercial action, and ATP must still validate the resulting action in its own truth domain.
