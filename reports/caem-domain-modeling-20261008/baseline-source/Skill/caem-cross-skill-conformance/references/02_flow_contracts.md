# Cross-Skill Flow Contracts

## Contract A — research to commercial preparation

`MarketObservation -> CounterpartyProfile/CapabilityClaim -> SourcingScenario/SupplierEvaluation -> NegotiationPlan/CandidateOffer -> offer analysis -> CandidateAllocationPlan -> EngagementArtifact`.

Every conversion MUST preserve provenance, unknowns/assumptions, and `authorityEffect = NONE`. A downstream package may enrich analysis but may not upgrade authority.

## Contract B — offer-origin separation

`CandidateOffer` is internal candidate semantics unless an independently sourced counterparty artifact establishes an external offer. Negotiation simulation cannot become an offer, quote, acceptance, or vendor intent.

## Contract C — operational evidence

Carrier/TMS/WMS/warehouse events become `OperationalObservation` only. `despatched`, `received`, `inspected`, `accepted`, title, entitlement, and ATP lifecycle state remain separate truth domains.

## Contract D — risk and dispute

Risk analytics may consume operational evidence and emit signals/indicators/scenarios. Dispute assurance may consume those records as evidence, but neither may create a resolution decision.

## Contract E — authorized execution boundary

Only an independently authorized principal/resolver/application may produce an authorized decision in its domain. For terminal settlement, the decision still does not execute itself: AtomCore validates/authorizes the terminal transition and settlement execution follows the protocol-defined path.

## Contract F — atomization

Atomizer output `MATERIALIZABLE` means semantic blockers are cleared for materialization analysis. It is not proof of legal validity and is not an executed ATP atom.
