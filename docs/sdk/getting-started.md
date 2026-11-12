# Getting started

> **Update, 11 November 2026.** Build instructions below name the 6 November commit; `prepare.creation` is stricter at the new pin. See [pin sync 2026-11-11](pin-sync-2026-11-11.md) for the
> move from `bc2891f`/`188cb3e` to `ba2491a`/`96103c0` (SDK branch commit `9a0c40e`, not
> merged or published). The pins and text below describe the 6 November baseline and are
> kept as written.

## Build the candidate

The package has not been published to npm by this work. Build from the pinned
implementation checkout or install the locally produced tarball.

Development requirements are Node 20 or newer, npm, Foundry 1.7.1, Solidity
0.8.24 and Python 3.10 or newer for cross-builder parity tests. Local verification
used Node 24.22.1, npm 11.9.0 and viem 2.53.1. Browser compatibility was checked
by bundling; a browser-wallet journey was not exercised.

    git clone --branch feat/atp-sdk-v0.1 https://github.com/Archiver-KA/ATP-Protocol.git
    cd ATP-Protocol
    git checkout 09e867cf9351c25e77464974905e5da70f2958c2
    forge build --sizes --skip test --skip script
    cd sdk/typescript
    npm ci
    npm run verify
    npm run test:integration
    npm run check:package

The package check creates sinera-atp-sdk-0.1.0.tgz. In a separate consumer:

    npm install /path/to/sinera-atp-sdk-0.1.0.tgz viem@2.53.1

The tarball contains the compiled package, its English source README and
provenance.json. It contains no wallet credentials or deployment selection.

## Select a trusted deployment

A Deployment contains chainId, configId, deploymentBlock and a module map.
Each RuntimeBinding has an address and runtimeHash. The hash is Keccak-256 of
the **complete actual deployed runtime bytes**, including immutable values and
metadata. Core and registry bindings are mandatory; include every module used
by the chosen flow.

Obtain these values from independently accepted deployment evidence. Reading a
runtime hash from an arbitrary RPC and immediately trusting it does not establish
deployment identity. No network, token symbol or address catalog is selected
automatically.

The artifact hashes in provenance.json describe build outputs. Template runtime
hashes have unresolved immutable slots and cannot replace deployed-runtime pins.
The generator verifies 291 source/dependency/config files and actual compiler
settings, and records references to 11 documentation files.

An AtomLocator preserves chainId, atomCore and atomId. Keep the original locator
and config binding for historical Atoms. Do not relabel an old Atom with the
currently selected Core or active config.

## Read before preparing a transaction

Create a client with the consumer's explicit PublicClient and Deployment:

    const atp = createAtpClient({ publicClient, deployment });
    const atom = await atp.read.atom(locator, {
      blockTag: 'finalized',
      maxAgeSeconds: 120n,
    });

The complete, type-checked version is [examples/read.ts](examples/read.ts).

Reads default to finalized. EIP-1898 eth_call and eth_getCode requests use a
blockHash with requireCanonical. The SDK verifies the selected runtime/config
and checks the block hash again before returning. Unsupported providers fail;
there is no silent downgrade to latest.

Choose latest explicitly for local Anvil or another deliberately chosen
preflight/read policy. Use blockNumber for a deliberate historical snapshot.
Set maxAgeSeconds when freshness is required. Observation records retain
chain, block number/hash, timestamp, finality policy and observation time.

read.atom returns public Core state, outcome, config, completion mode and receipt
projection. It reports full private deadlines as unavailable. Additional getters
are available through read.view. A provider failure is not an empty Atom result.

## Construct intent and signing data

CreationInput contains the exact AtomIntent, TimePolicy, AssetPolicy and
ResolutionPolicy, plus the buyer/seller signatures and root-eligibility proofs
required for the selected route.

- Hash policies with hashStruct and bind the current fee snapshot through
  expectedFeePolicyHash.
- Intent typed data uses ATP / 2.4.0 / chain / exact **AtomCore**.
- RootEligibility and dispute typed data use the exact **ArbitrationCaseManager**.
- A direct Root Buyer caller may omit its Buyer signature.
- AcceptanceMode.NONE still requires Seller consent at creation.
- Contract roots in an EITHER_ROOT policy require a separate ACM-context
  eligibility proof. It is not an authorization of a future settlement.

[examples/signing.ts](examples/signing.ts) constructs signing payloads without
choosing a signer. Obtain signatures through the appropriate EOA or contract-wallet
integration and include them before preparing/simulating the final call.

Amounts, quantity, salts, chain/block IDs and uint64/uint256 fields use bigint.
Use stringifyWire for JSON transport and structFromWire for validated reconstruction.
Do not convert token base units through floating-point values.

## Approve, simulate, submit and reconcile

The caller of a creation entrypoint must be intent.payer. A separate payer does
not become Root Buyer or refund beneficiary. Refunds remain bound to Root Buyer.

The ERC-20 spender is the **EscrowVault in the selected config**, not AtomCore.
The helper returns a separate exact-amount approval action:

    const draft = await atp.prepare.creation(input, payer);
    const approval = await atp.simulate(draft.approval);
    const approved = await atp.write(approval, walletClient);
    await atp.waitAndReadback(approved);

    const simulated = await atp.simulate(draft.call);
    const submitted = await atp.write(simulated, walletClient);
    const result = await atp.waitAndReadback(submitted);

See [examples/direct.ts](examples/direct.ts) for the complete function.
Preparation does not sign or submit. Invoke the example only after the caller
has reviewed the proposed action.

The approval helper can explicitly prepare amount zero when a reviewed token
requires an allowance reset. Such a reset is another deliberate wallet action;
the SDK does not silently create standing unlimited allowances.

Simulation uses the same canonical snapshot as runtime verification. Write
requires an SDK-created simulation, repeats preflight and rechecks wallet
chain/account immediately before submission. State can still change before
mining; the contracts decide the actual outcome.

Receipt/readback verifies transaction success, payload, sender, canonical block
and trusted log emitters. It reports included; confirmations and ATP FINALIZED
are different concepts. An OUTCOME_UNKNOWN result preserves available transaction
context. Reconcile the known hash and consumedIntent before retrying; do not
create a new salt or silently repeat a purchase.

## Executor and contract-wallet calls

For delegated purchases, predict the clone, create its root-bound session,
create the clone, verify it with bindExecutor and fund it separately. Operator
triggers the clone; the clone is the actual payer and delegate.

Use the deployment context returned by bindExecutor for executor simulation,
submission and readback. Its internal Vault allowance is exact and transient.
Do not submit the direct-payer approval action for a clone.

[examples/executor.ts](examples/executor.ts) shows this bound-context submission.
Root sweep remains available after revocation. Refunds do not restore consumed
spending counters.

A contract-wallet sender must actually execute the inner Core call. An EOA cannot
send a transaction pretending to have the contract's address. The SDK produces
the inner calldata and checks protocol bindings; the wallet/provider integration
must supply the actual execution route.
