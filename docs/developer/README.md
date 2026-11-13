# ATP developer portal

Entry point for integrating with ATP 2.4.0. Everything here is **non-normative
integration guidance**. Protocol requirements are owned by the
[normative specification](../ATP_PROTOCOL_SPECIFICATION.md) and release status only by the
[release and security gates](../ATP_RELEASE_SECURITY_GATES.md), per the
[documentation authority index](../ATP_DOCUMENTATION_INDEX.md). The verdict remains
**LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED**; nothing in the portal closes a gate,
authorizes a deployment or authorizes a signature.

The plan for turning these surfaces into a unified access layer is in
[ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md](ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md)
(Vietnamese, matching the repository's planning-document convention).

## Five surfaces

| Surface | Content | Where | Status (11 Nov 2026) |
| --- | --- | --- | --- |
| Documentation | API reference, installation, architecture, security assumptions | EVM: [docs/sdk](../sdk/README.md), [pin sync](../sdk/pin-sync-2026-11-11.md), [threat model](../THREAT_MODEL.md). Solana: [docs/sdk-solana](../sdk-solana/README.md) | EVM: available, branch baseline `9a0c40e` not merged or published. Solana: available as a candidate description (SDK 0.1.0); program not deployed; the SDK has run against the compiled SBF program on a local `solana-test-validator` in CI (14 flows, see the [runtime verification](../sdk-solana/runtime-verification-2026-11-12.md)), not on any public cluster |
| Code Examples | EVM and Solana integration, transaction preparation, readback | [examples/](examples/README.md); older set in [docs/sdk/examples](../sdk/examples/) | EVM: available, type-checked against SDK build at `9a0c40e`, not executed against a chain. Solana: [solana-read.ts](examples/solana-read.ts), [solana-prepare-simulate.ts](examples/solana-prepare-simulate.ts), [solana-readback.ts](examples/solana-readback.ts), type-checked against the SDK build; the examples themselves were not executed against any RPC or validator (the SDK's own integration suite was, see the runtime verification above) |
| Network Explorer | Verify a deployment; read an Atom by locator | Specified in the plan (section 4). Related reads: `read.verify`, `read.atom` in the EVM SDK | Specified only. No application exists |
| Interactive Playground | Prepare a transaction, inspect calldata or instructions, simulate | Specified in the plan (section 5). Related calls: `prepare.*`, `simulate` | Specified only. No application exists. No signing in v1 |
| Developer Dashboard | API keys, accounts, analytics, billing | Planned in the plan (section 6) | PLANNED only. Not designed in detail, not built |

Two applications that cover parts of the Network Explorer, Interactive Playground and Developer
Dashboard rows were built on 12 November; see the
[dashboard status](dashboard-status-2026-11-12.md) and its
[follow-up of 13 November](dashboard-status-2026-11-13.md). The status cells above predate both.

"Available" means the documents and examples exist in this repository. It is not a
statement about production readiness of the protocol.

## Reading order

1. [Documentation authority index](../ATP_DOCUMENTATION_INDEX.md): which document owns what.
2. [Release and security gates](../ATP_RELEASE_SECURITY_GATES.md): current verdict and blockers.
3. [Threat model](../THREAT_MODEL.md): trust assumptions and residual risk.
4. [SDK documentation](../sdk/README.md), then [getting started](../sdk/getting-started.md) and
   [API reference](../sdk/api-reference.md).
5. [Pin sync 2026-11-11](../sdk/pin-sync-2026-11-11.md): what changed for the BH-01/02/03 baseline.
6. [Code examples](examples/README.md).
7. [BH-01/02/03 closure record](../../audit/bughunter-2026-11-06-closure/BH_CLOSURE_2026-11-11.md)
   (implementation-level; gate status stays with the release gates).
8. [Unified developer platform plan](ATP_UNIFIED_DEVELOPER_PLATFORM_PLAN_VI.md), then the
   [dashboard status of 12 November](dashboard-status-2026-11-12.md) and
   [of 13 November](dashboard-status-2026-11-13.md).
9. Solana: [Solana SDK documentation](../sdk-solana/README.md).

## Verification of this portal

[documentation-verification-2026-11-11.json](documentation-verification-2026-11-11.json)
lists the files added or changed on 11 November with SHA-256 and the relative-link check
counts as of the first pass; the Solana links it lists as placeholders now resolve.

Both SDK branches were merged to `main` on 12 November; see the
[merge status](merge-status-2026-11-12.md). Status cells above that say "not merged" predate it.
