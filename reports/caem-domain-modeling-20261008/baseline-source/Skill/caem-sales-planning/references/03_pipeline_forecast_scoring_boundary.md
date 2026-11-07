# Pipeline, forecast and scoring boundary — research adaptation

Status: external research summary; non-normative for Sinera.

CRM systems commonly use forecast categories, quotas, pipeline stages and predictive scores to support planning and prioritization. These are application/model outputs.

Sinera adaptation:

```text
PIPELINE_STAGE != COMMERCIAL_STATE
FORECAST_CATEGORY != OFFER_STATUS
LEAD_SCORE != PURCHASE_PROBABILITY
PIPELINE_PROBABILITY != DEAL_PROBABILITY unless documented model
COMMITTED_FORECAST_LABEL != COMMERCIAL_COMMITMENT
```

If probability is emitted, preserve model identity/version, source features, as-of time and supplied calibration scope. Otherwise probability is null.

Primary sources consulted 2026-08-16:
- https://learn.microsoft.com/en-us/dynamics365/sales/work-predictive-lead-scoring
- https://learn.microsoft.com/en-us/dynamics365/sales/capture-forecast-category-opportunity
- https://help.salesforce.com/s/articleView?id=sales.forecasts3_quotas_intro.htm&language=en_US&type=5
