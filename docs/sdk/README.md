# ATP TypeScript SDK

For the ATP 2.5.0 candidate, see [seller-paid SIN in the API reference](api-reference.md#atp-250-candidate-seller-paid-sin).
The dated pins and verification below describe the ATP 2.4.0 SDK.

> **Update, 11 November 2026.** The SDK now mirrors the BH-01/02/03 admission rules. See [pin sync 2026-11-11](pin-sync-2026-11-11.md) for the
> move from `bc2891f`/`188cb3e` to `ba2491a`/`96103c0` (SDK branch commit `9a0c40e`, not
> merged or published). The pins and text below describe the 6 November baseline and are
> kept as written.

English documentation for the **0.1.0 SDK candidate targeting ATP Protocol 2.4.0**.
This documentation describes the implementation and its verified scope; it is
non-normative integration guidance.

## Version and authority

| Item                            | Pinned reference                                                                                                                 |
| ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| SDK implementation              | [ATP-Protocol@09e867c](https://github.com/Archiver-KA/ATP-Protocol/tree/09e867cf9351c25e77464974905e5da70f2958c2/sdk/typescript) |
| Solidity contract baseline      | ATP-Protocol@bc2891f9290302d208292586b3216904ffda22a0                                                                            |
| Protocol specification baseline | ATP-Protocol-Docs@188cb3ec99320bb6c59a4758ce341ff27f6adb3e                                                                       |
| SDK package version             | 0.1.0                                                                                                                            |
| Protocol / EIP-712 version      | 2.4.0 / 2.4.0                                                                                                                    |
| Runtime dependency              | viem 2.53.x; verified with 2.53.1                                                                                                |
| Recorded local verification     | 5 November 2026; source rechecked before the 6 November commit                                                                   |

The [documentation authority index](../ATP_DOCUMENTATION_INDEX.md) determines
authority. The [protocol specification](../ATP_PROTOCOL_SPECIFICATION.md) owns
protocol semantics, and [release/security gates](../ATP_RELEASE_SECURITY_GATES.md)
own the release verdict. The ATP 2.4.0 record below was classified
**LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED**. SDK commits, translated
guides and passing SDK tests do not close protocol gates.

The SDK source is committed to a feature branch. This work does not merge that
branch, publish the npm package, deploy contracts, migrate sinera-app or
authorize production transactions.

## Reading order

1. [Getting started](getting-started.md): build, deployment identity, reads,
   signing payloads and explicit transaction submission.
2. [API reference](api-reference.md): public methods, data types, errors and
   supported action boundaries.
3. [Architecture and design](architecture-and-design.md): protocol-to-SDK
   mapping, trust boundaries and checkpoint dependencies.
4. [Testing and code review](testing-and-code-review.md): preview, RED, GREEN,
   fix loops, approval and reproducible checks.
5. [Verification and implementation record](verification-and-implementation-record.md):
   eight commits, actual results, resolved findings and evidence limitations.
6. [Checkpoint review template](checkpoint-review-template.md): the reusable
   review record for a subsequent change.

The [examples directory](examples/) contains small, explicitly invoked
TypeScript functions. They do not configure a wallet, choose a deployment or
send a transaction on import.

## Supported consumer scope

- Concrete ABIs, schema-derived types, canonical enums, identifiers, hashes,
  typed data, award proof codecs and integer fee estimates.
- Runtime/config verification and reads with canonical block provenance.
- Explicit prepare, simulate, wallet submit and receipt/readback operations.
- Direct Atom lifecycle, seller inventory, bounded delegation and executor flows.
- Case procedure, exact consensus routes and independent awards.
- Separate fee claims, optional soulbound receipts and publisher metadata.

The SDK does not reconstruct unavailable private deadlines, infer ATP state from
an application Order, delegate dispute authority, select an economic outcome,
fetch arbitrary metadata URIs automatically, or retry a purchase with a new salt.
AA, EIP-7702, Privy and gas sponsorship are separate integrations.

For source-level implementation and evidence, use the pinned
[SDK README](https://github.com/Archiver-KA/ATP-Protocol/blob/09e867cf9351c25e77464974905e5da70f2958c2/sdk/typescript/README.md)
and [tests](https://github.com/Archiver-KA/ATP-Protocol/tree/09e867cf9351c25e77464974905e5da70f2958c2/sdk/typescript/test).
The Vietnamese planning and review files retained beside the implementation
remain historical working records. This English documentation is the SDK
integration entry point in the documentation repository.
