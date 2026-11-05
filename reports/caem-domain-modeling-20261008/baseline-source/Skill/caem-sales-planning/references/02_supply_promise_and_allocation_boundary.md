# Supply promise and allocation boundary — research adaptation

Status: external research summary; non-normative for Sinera.

Enterprise order-promising systems keep planning supply separate from promise/reservation authority.

Oracle Global Order Promising evaluates configured supply sources and ATP/CTP rules when scheduling or reserving sales-order fulfillment. SAP advanced ATP uses product allocation and supply protection to constrain or protect quantities for customers/regions/channels.

Sinera adaptation:

```text
CandidateAllocationPlan != available inventory
planned supply != available-to-promise
sales allocation scenario != reserved inventory
```

`caem-sales-planning` may consume procurement candidate output only as `CANDIDATE_PROCUREMENT_SUPPLY` with `scenarioOnly = true`.

Until a Sinera ATP/order-promising node is implemented, promise/reservation-dependent readiness remains `PENDING_ATP` unless an independently authoritative external supply source is explicitly provided.

Primary sources consulted 2026-08-16:
- https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26b/fascp/overview-of-global-order-promising.html
- https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26a/faiom/set-up-promising-rules-and-sourcing-rules-for-order-management.html
- https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f132c385e0234fe68ae9ff35b2da178c/c4b704762cbd4611a3ee2dc00c7a7277.html
- https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/cfc8aa5747c46c10e10000000a441470.html
