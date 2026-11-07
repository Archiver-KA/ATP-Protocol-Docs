# Event Ingestion and Provenance

External logistics feeds are observation sources. Preserve source system, source-native event/status, external object identifiers, event occurrence time, provider update time, observer ingest time, raw payload reference/hash, and authentication/signature metadata when available.

`AUTHENTICATED_FEED != PHYSICAL_TRUTH`. A verified webhook can strengthen provenance of what the sender emitted; it cannot prove warehouse condition, delivery, custody, acceptance, title or ATP state.

Never overwrite source-native status with a normalized label. Store both.
