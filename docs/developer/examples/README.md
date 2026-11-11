# Developer code examples

Small, explicitly invoked TypeScript functions for the EVM SDK. None of them selects a
wallet, a network or a deployment on import, and none can sign or send a transaction:
the read, prepare/simulate and readback files take no `WalletClient`. They are
non-normative integration guidance and do not change any release gate.

| File | Purpose | Uses |
| --- | --- | --- |
| [evm-read.ts](evm-read.ts) | Verify a deployment, read an Atom by locator, inspect authority endpoints, resolve the canonical asset id | `read.verify`, `read.atom`, `read.authorityEndpoints`, `read.canonicalAssetId` |
| [evm-prepare-simulate.ts](evm-prepare-simulate.ts) | Prepare a creation, simulate approval and creation, return calldata for review | `prepare.creation`, `simulate` |
| [evm-readback.ts](evm-readback.ts) | Reconcile an already-submitted transaction hash against its prepared call | `waitAndReadback`, `asAtpError` |

The older examples in [../../sdk/examples/](../../sdk/examples/) (including the wallet
submission flow in `direct.ts`) remain the 6 November set.

## Type-check status

The three files were type-checked on 11 November 2026 against the SDK **built from
implementation commit `9a0c40e`**: a clean export of `sdk/typescript` at that commit,
`npm ci`, `npm run build`, then `tsc --noEmit` with `strict`, `NodeNext`,
`noUncheckedIndexedAccess`, `exactOptionalPropertyTypes` and `verbatimModuleSyntax`, the
package resolved as `@sinera/atp-sdk`. Result: exit 0, no diagnostics. Not done: running the
functions against any RPC, Anvil or testnet; formatting with the SDK's Prettier settings.
`9a0c40e` is a branch commit, not a published package; the import name assumes the
package is installed under `@sinera/atp-sdk` as in the other SDK pages.

## Solana examples

<!-- SOLANA-PLACEHOLDER: examples to be added by the Solana documentation pass. -->
Placeholder. Solana examples will be added after the Solana TypeScript client reaches
developer-interface parity; see the [Solana SDK documentation](../../sdk-solana/README.md)
(not yet created). No Solana example or API is documented here.
