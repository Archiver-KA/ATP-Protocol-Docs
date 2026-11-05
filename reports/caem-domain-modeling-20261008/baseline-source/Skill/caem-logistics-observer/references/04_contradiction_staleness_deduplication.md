# Contradiction, Staleness and Deduplication

Use source namespace + stable external event ID where available. Otherwise use a documented deterministic fingerprint. Same ID + materially different payload is a contradiction/correction candidate, not a silent duplicate.

Preserve event occurrence time, provider update time and ingest time separately. Late/out-of-order events do not roll state backward and are not automatically current. Conflicting source quantities/timestamps remain visible and are not averaged.
