# External System Adapter Boundary

Carrier, TMS, WMS, warehouse, telematics and Fleetbase-style integrations may emit tracking/status/location/order events through APIs, sockets or webhooks. Adapter code may normalize transport mechanics and identifiers only.

```text
LOGISTICS_EVENT != ATP_STATE
TRACKING_STATUS != COMMERCIAL_ACCEPTANCE
GPS_POSITION != CUSTODY
GEOFENCE_ENTRY != DELIVERY
```

No adapter has CAEM/ATP mutation authority merely because it is connected or authenticated.
