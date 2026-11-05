# Authority Matrix

| Package | Primary output semantics | Must remain | Forbidden elevation |
|---|---|---|---|
| caem-market-intelligence | observations/estimates/forecasts/candidate entities | non-authoritative | verified entity, supplier decision |
| caem-counterparty-research | profile/claims/risk signals/evaluation | source-bound analysis | approval, exclusion, legal/compliance clearance |
| caem-sourcing-strategy | shortlist/scenario/RFx design/evaluation | candidate | award, RFx issuance, acceptance |
| caem-negotiation-planner | plan/candidate offer/simulation | unapproved; sendAuthority NONE | offer authority, vendor intent, commitment |
| caem-commercial-offer-analyzer | observed/normalized terms/deviations/TCO estimates | analytical | acceptance/rejection/award |
| caem-procurement-optimizer | CandidateAllocationPlan | executionAuthority NONE | supplier award, PO, reservation |
| caem-b2b-engagement | draft artifacts/cadence | requiresApproval; sendAuthority NONE | send/call/book/commit/accept |
| caem-logistics-observer | OperationalObservation | atomEffect NONE | ATP state, title, acceptance |
| caem-supply-risk-analytics | RiskSignal/RiskIndicator/scenario | authorityEffect NONE | probability without model, exclusion, dispute decision |
| caem-dispute-assurance | evidence analysis/findings | finding only | resolution decision, settlement execution |
| caem-atomizer | candidate CAEM graph | candidate/materializable only | legal truth, signature, settlement, protocol state |
| ATP runtime | authoritative execution components | domain-local authority only | one component silently becoming authoritative for another domain |

Global execution sequence for a disputed outcome remains:

```text
Evidence -> Analysis -> Finding -> Authorized decision -> AtomCore validation -> Settlement
```
