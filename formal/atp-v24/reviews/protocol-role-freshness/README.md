# Explicit CREATE-based role-history freshness

The optional mode replaces an unavailable historical-state query with a different,
explicitly recorded freshness basis. It does **not** establish that code was absent
at `deploymentFromBlock - 1`, and never records an `absentBeforeDeployment` PASS in
CREATE mode. Default operation still requires the original historical code-absence
queries. Earlier archive/state failures and the original verifier/tests in `before/`
remain preserved.

The coordinator observed `missing trie node` responses when querying the old state
root on the selected BSC endpoint and public alternatives. Block headers, transactions,
receipts and logs can remain available after a node prunes historical account state.
That distinction motivates this explicitly selected mode; an RPC exception alone does
not authorize skipping checks or assuming an empty account.

## Evidence required

Both flags are required together:

```powershell
python -B deployments/bsc-testnet-v24/verify_role_history.py `
  --inputs deployments/bsc-testnet-v24/public-inputs.json `
  --manifest deployments/bsc-testnet-v24/deployment-manifest.json `
  --creation-report deployments/bsc-testnet-v24/driver-evidence/20260920T151041333658Z-broadcast-protocol.json `
  --creation-check deployments/bsc-testnet-v24/protocol-creation-check-20260920.json `
  --batch-size 25 --chunk-blocks 1000 --output <new-report.json>
```

The verifier requires a completed protocol **broadcast** report and matching complete
constructor/artifact check. It binds these to the same public inputs, manifest and
artifact bundle. It locally repeats `check_creation_inputs.verify`, including all
15 outer CREATE input/address checks, full compiler-source/artifact bindings and the
sixteen-module manifest address mapping. This local repetition makes current helper
changes explicit instead of trusting only an old report's PASS string. Source and
OpenZeppelin constructor/event semantics used by the new mode have exact reviewed pins.

For each of the six AccessControl modules, it then requires:

1. Its complete current runtime at the pinned finalized block matches the compiler
   template with expected immutable values, including metadata.
2. A successful mined outer-CREATE transaction matching the reviewed sender, nonce,
   zero value, complete initcode/constructor arguments, fixed legacy gas body and
   nonce-derived manifest address. The transaction and receipt agree on hash, block,
   index, sender/target, contract address and gas fields.
3. The transaction occupies the reported slot in a canonical block within the deployment
   interval, at or before the pinned finalized state block.
4. The complete constructor receipt emits the exact ordered role events required by
   the pinned source: Registry 4, FeePolicy 3, Vault 1, AssetRegistry 2, Delegation 1,
   SettlementEngine 1. Each event is bound to its receipt identity and global log index.
5. Every constructor event is present exactly in the range-query reconstruction. An
   omitted entire constructor receipt cannot evade checking merely because `eth_getLogs`
   omitted that transaction. Events before a module's creation anchor reject.

The existing strict role reconstruction remains: unknown roles, inconsistent ordering,
duplicate grants, revokes without grants, discontinuous admin changes, incomplete
receipt/range agreement, unexpected final members/admins and retained broadcaster
membership fail. The pinned block and chain are rechecked. Source, artifact, public-input
and encoder bindings are rechecked before the result is accepted.

The optional batch size affects only independent `eth_call` reads of expected state.
Calldata uses the same bound local encoder, every call specifies the same finalized
block, and the base helper maps responses by exact unique IDs. Incomplete/failed batches
cannot become successful rows. Default sequential behavior remains unchanged. No read
is silently redirected to `latest` when old state expires.

## Why this is a different valid basis

Under the chain's standard CREATE execution and initialization rules, successful
creation cannot overwrite an account with nonzero destination nonce or code
([EIP-684](https://eips.ethereum.org/EIPS/eip-684)); the created account nonce is set
before its constructor runs ([EIP-161](https://eips.ethereum.org/EIPS/eip-161)). Together
with exact successful initcode/runtime linkage and the constructor event anchor, the
reviewed nonproxy modules have an identified initial instance from which to reconstruct
their role history. This uses chain execution semantics, compiler/source correctness,
Keccak collision resistance and absence of privileged state rewriting as assumptions.
It is not a proof of code absence at an earlier queried block or of the complete chain.

Important counterexamples remain excluded or explicit:

- A simulation row, a failed CREATE receipt, a CALL to a preexisting contract, an internal
  factory CREATE substituted for an outer transaction, or a mismatched nonce/address
  cannot serve as this anchor.
- A proxy or different constructor can start with unrelated role/storage semantics;
  exact initcode, full current runtime and constructor/event source pins are required.
- If constructor logs are omitted, accepting only later handoff logs can hide initial
  members. The mandatory receipt anchor and exact range inclusion prevent that shortcut.
- A dishonest provider could omit a whole later grant-and-revoke pair, or both a hidden
  holder and its events. Final-state checks alone cannot detect every such omission.
  Complete truthful RPC logs/receipts/state remain the same explicit assumption as in
  historical-code-absence mode.

## Retained local validation

[37 tests and actual public-artifact revalidation](runs/20260920T154208362790Z/result.json)
passed with real subprocess and URL operations forbidden. The result binds 108 inputs
before/after, retains exact source snapshots and the raw test log, and locally rebuilds
the six runtime expectations from retained artifacts using Python Keccak. No compiler,
EVM, cast, key, signing or real RPC operation ran in this preparation validation.

Result SHA256: `2b3e1cf3afec9708174dd278b5cf69404bf0fb5f562d9911cd30ce2c3a01d1e7`.
Verifier SHA256: `9b3eb27f6c93ed011a76576177e05497948a92411a03822e98f213df8e4a8f99`.
Tests SHA256: `20a66cf6b5e98280ceb6d336378bad7407fa031bdea9a3afa6209d4d9f7afce1`.
Base verifier dependency at validation:
`14a020be864860898246ad9e23997494c15f7bf550be4457551d4ba3b7cfc9d4`.

The local result is not a live role-history PASS. Actual execution must produce its own
fresh result with `freshnessEvidenceMode = CANONICAL_OUTER_CREATE_AND_CONSTRUCTOR_LOGS`
and `historicalCodeAbsenceChecked = false`. The mode covers only the six ATP
AccessControl modules; external token roles, wallet-controller independence, canaries,
soak and production approval remain separate.
