# Real-world sales-planning patterns — research adaptation

Status: external research summary; non-normative for Sinera.

Observed enterprise patterns from primary vendor documentation:

- Salesforce Sales Planning separates segmentation, territory planning, quota planning and quota-attainment planning. Quota plans can be allocated across segments/products and later published into forecasting; planning and forecasting are distinct operations.
- Oracle Sales Planning supports top-down/bottom-up quota planning by territory/product/account and what-if/predictive scenarios. Forecasts and quotas are compared after planning; predicted values are optional planning inputs, not inherently targets.
- Microsoft Dynamics 365 forecasting combines pipeline activity, forecast categories, quotas and hierarchy rollups for planning. Forecast categories express planning confidence and are not legal/commercial acceptance states.

Clean-room adaptation for Sinera:

```text
segmentation -> target-account candidates -> scenario planning -> pipeline coverage -> engagement handoff
```

Do not import vendor defaults, probabilities, status meanings, quota formulas or planning multipliers as Sinera truth.

Primary sources consulted 2026-08-16:
- https://help.salesforce.com/s/articleView?id=sf.sales_planning.htm&language=en_US&type=5
- https://help.salesforce.com/s/articleView?id=sales.quota_planning.htm&language=en_US&type=5
- https://docs.oracle.com/en/cloud/saas/enterprise-performance-management-common/cgsad/1_sp_cloud_overview_100xcb989d3a.html
- https://learn.microsoft.com/en-us/dynamics365/sales/project-accurate-revenue-sales-forecasting
