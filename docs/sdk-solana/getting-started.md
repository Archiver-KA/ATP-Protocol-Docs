# Getting started

> **Candidate status.** The Solana program is not deployed and has had no external audit. The SDK
> has run against the compiled SBF program on a local validator in CI (12 November, see
> [runtime verification](runtime-verification-2026-11-12.md)) but on no public cluster. Nothing below
> authorizes a deployment, a signature or a transaction. See the [README](README.md) for status and
> [verification record](verification-and-implementation-record.md) for what is still lacking.

## Install from the repository

The package is **not published to npm**. Build it from the source checkout (documented at commit
`a81eb6f` of `Archiver-KA/ATP-Protocol-Solana`, directory `sdk/typescript`; recorded at `cc49bee` on 11 November, with the 12 November SDK fixes noted in the [API reference](api-reference.md)). Requirements: Node 20 or
newer (verified with Node 22) and npm. A Rust toolchain is only needed to regenerate the golden
vectors, not to use the SDK.

    cd sdk/typescript
    npm ci
    npm run verify          # format, generate --check, typecheck, API types, tests, build
    npm run check:package   # tarball contents, isolated ESM consumer, browser bundle

`check:package` writes `sinera-atp-solana-sdk-0.1.0.tgz`. In a separate consumer project:

    npm install /path/to/sinera-atp-solana-sdk-0.1.0.tgz @solana/web3.js@1.98.4

`@solana/web3.js` is a `1.98.x` peer dependency and is not bundled. The tarball contains the compiled
package, its README and `provenance.json`; it contains no wallet credentials and selects no
deployment. The package exposes two entry points: `@sinera/atp-solana-sdk` and
`@sinera/atp-solana-sdk/dev` (test-only signer).

## Select a trusted deployment

A `Deployment` is explicit, trusted input. **Nothing is defaulted, discovered or inferred.** Every
value must come from a reviewed deployment record, not from the RPC you are about to verify.

| Field | What it pins | Checked against |
| --- | --- | --- |
| `cluster` | informational label only | not checked |
| `genesisHash` | the cluster | `getGenesisHash()` (`CHAIN_MISMATCH` on difference) |
| `programId` | the program | executable upgradeable-loader Program account linking to its canonical ProgramData PDA |
| `programData.executableSha256` | the build | SHA-256 of the ProgramData bytes after the 45-byte header, trailing zero padding removed |
| `programData.upgradeAuthority` | upgrade custody | exact key, or `null` to require an immutable program |
| `programData.slot` (optional) | last deploy/upgrade slot | exact match; pins against a silent upgrade |
| `domain` | the signing domain every package binds | Registry PDA |
| `sinMint`, `admin?`, `guardian?` | registry settings | Registry PDA |
| `configId` | the config | Config PDA, its authority and fee snapshots, and the Award authority PDA and committee |
| `deploymentSlot` (optional) | earliest acceptable observation | observations at lower slots are `STALE_BLOCK` |

The ELF hash convention is the SDK's own, because a program cannot attest its build. Compute it the
same way for the compiled `.so`:

    import { PROGRAMDATA_METADATA_SIZE, sha256, toHex, trimTrailingZeros } from '@sinera/atp-solana-sdk';

    // `programData` = raw account data of the ProgramData account of the deployed program
    const executableSha256 = toHex(
      sha256(trimTrailingZeros(programData.subarray(PROGRAMDATA_METADATA_SIZE))),
    );

This convention was checked on 12 November against a real ProgramData account on a local validator
(see [runtime verification](runtime-verification-2026-11-12.md#deployment-identity-the-executable-hash)).
It is **not** the SHA-256 of the raw `.so`: the SDK value is the hash of the `.so` with trailing zero
bytes trimmed (`aef4cd89…10d2` for the recorded build, whose raw file hash is `dd2523df…87b7`). A
deployment record must store the trimmed hash; `read.verify()` rejects the raw one with
`DEPLOYMENT_MISMATCH`. A redeploy with extra `--max-len` padding was not tried.

`domain` must uniquely identify the cluster and deployment (for example a pinned genesis hash combined
with a deployment nonce). Solana exposes no chain-ID sysvar, so the program cannot prove domain
uniqueness. See [security assumptions](security-assumptions.md).

Create a client and verify. Construction makes no network call, freezes a copy of the deployment and
re-checks its shape:

    import { createAtpSolanaClient } from '@sinera/atp-solana-sdk';

    const atp = createAtpSolanaClient({ connection, deployment });
    const verified = await atp.read.verify();   // throws AtpError on any mismatch
    // verified.observation: { genesisHash, slot, blockhash, blockTime, commitment, clock, observedAt }

Complete, type-checked variants are in [solana-read.ts](../developer/examples/solana-read.ts).

## Pinned reads

Every read fetches the deployment identity accounts, the Clock sysvar and its targets in **one**
`getMultipleAccountsInfoAndContext` call, so all decoded state comes from one bank. It then fetches the
block of that slot and re-checks its hash before returning (`REORG` otherwise).

- Default commitment of `atp.read.*` is `finalized`. `confirmed` is explicit. `processed` is refused
  (`INVALID_INPUT`). `minContextSlot` is supported (for example after a write).
- Decoding checks the owner, the Anchor discriminator, the canonical PDA address and stored bump, and
  exact Borsh length for model payloads.
- Deadline-dependent facts (`read.atom(...).timing`, preflight checks) use the **Clock sysvar of the same
  snapshot**, never the local clock.
- A missing account that must exist is `NOT_FOUND`. An RPC failure is `RPC_ERROR`. They are never
  conflated.
- `prepare.*` and `simulate` read at `confirmed` unless a commitment is given. That includes
  `read.consensusPackage` and `read.awardPackage`, which are thin wrappers over the preparation reads.
  Pass `{ commitment: 'finalized' }` where finality matters.
- There are no historical-slot reads: a read always observes the commitment's current slot.

    const atom = await atp.read.atom(atp.locator(atomAddress), { commitment: 'finalized' });
    atom.state.state;          // AtomState ordinal
    atom.timing.timeoutExecutable;
    atom.atomKey;              // SHA-256 with domain, program and Atom address

An `AtomLocator` is `{ genesisHash, programId, atom }`. Keep it with any record of the Atom. A locator
for another cluster or program is rejected as `DEPLOYMENT_MISMATCH`.

## The explicit flow: prepare, simulate, write, waitAndReadback

    const intent = await atp.prepare.creation(request);       // message to sign; no transaction yet
    const signature = await buyerWallet.signMessage(intent.message);   // outside the SDK
    const draft = await atp.prepare.creation({
      ...request,
      buyerAuthorization: { kind: 'ed25519', signature },
    });
    const simulation = await atp.simulate(draft.transaction!);   // logs, units, events, typed errors
    const submitted = await atp.write(simulation, [payerSigner]); // explicit signers only
    const result = await atp.waitAndReadback(submitted);          // inclusion, exact message, Atom readback

- `prepare.*` is pure with respect to keys: it never signs and never sends. It returns a frozen
  `PreparedTransaction`: unsigned `TransactionInstruction[]` (Ed25519 verifiers first), decoded ATP
  arguments, account metas with their IDL role path, required signers, the off-transaction messages
  already bound into verify instructions, and a serialized-size estimate.
- `simulate` re-validates the prepared object, verifies the deployment, compiles the exact **legacy**
  message with a fresh blockhash and calls `simulateTransaction` with `sigVerify: false` and
  `replaceRecentBlockhash: false`. A failing program path throws `PROTOCOL_REVERT` with the decoded
  error, logs and units.
- `write` accepts only a simulation created by the SDK. It requires **exactly** the required signers
  through the `TransactionSigner` interface (`publicKey`, `signTransaction(VersionedTransaction)`),
  rejects a signer that alters the message or returns an invalid signature, checks the blockhash is
  still valid (`STALE_BLOCK` otherwise) and broadcasts with `maxRetries: 0`.
- An unknown broadcast or confirmation outcome is `OUTCOME_UNKNOWN` and carries the signature.
  Reconcile it before any retry. **The SDK never creates a new salt and never resubmits.**
- `waitAndReadback` waits for the signature, checks success and that the included message equals the
  prepared one, decodes only ATP-attributed events (see [security assumptions](security-assumptions.md))
  and reads the Atom back at or after the inclusion slot.

Complete, type-checked variants: [solana-prepare-simulate.ts](../developer/examples/solana-prepare-simulate.ts)
and [solana-readback.ts](../developer/examples/solana-readback.ts). None of them signs or sends.

## Signing model

- **Packages are 32-byte SHA-256 messages**, not typed data. The create package is
  `SHA256("ATP_SOLANA_V1" || domain || program_id || action || atom || body)`. Resolution packages
  (`consensus`, `award`) additionally bind the params snapshot hash, case genesis hash, case nonce,
  `opened_at` and `opened_by`. They are Solana formats and are deliberately not EIP-712 or
  Keccak compatible.
- **Native Ed25519 proofs.** A commercial root or committee member that is an on-curve key authorizes
  with a detached signature over the package. The SDK takes the **externally produced** 64-byte
  signature, verifies it locally (strict RFC 8032, `zip215: false`), and assembles a native Ed25519
  verify instruction in the exact layout the program accepts: one signature, every offset index
  `u16::MAX` (this instruction), public key at offset 16, signature at 48, message at 112. The verify
  instruction precedes the ATP instruction. The proof signer appears only as a **non-signer** account.
  The SDK never signs an ATP package.
- **Transaction signers.** A root may instead authorize by signing the transaction:
  `{ kind: 'transactionSigner' }`. The key then appears in `requiredSigners` and must be supplied to
  `write`.
- **Off-curve roots and authority endpoints** (PDAs) cannot use Ed25519. They authorize only by their
  controlling program's CPI. Off-curve roots must be actual transaction signers at creation; the SDK
  reports a missing authorization instead of guessing.
- **Delegated purchase.** `request.delegation = { nonce, executorFunded }`. The delegate is `payer` and
  signs the transaction; the session decides what is allowed. Delegated creation by an off-curve Buyer
  is unsatisfiable by program design.
- **Dev-only signer.** `devKeyFromSeed(seed)` from `@sinera/atp-solana-sdk/dev` signs packages and
  transactions from a raw seed held in memory. Never use it with production keys.
- **Approval.** There is no ERC-20-style approval transaction. The payer signs the SPL transfer inside
  `create_atom`.

The program relies on the Solana runtime having verified the Ed25519 precompile instruction; it only
binds the key, message and offsets of that instruction. See
[security assumptions](security-assumptions.md).

## Rent policy for settlement

`cancelPending`, `confirmCompletion`, `executeTimeout`, `finalizeConsensus` and `finalizeAward` carry
`rent_payer` (writable signer) immediately after a read-only `actor`. It funds only the rent of a fresh
Entitlement PDA, has **no protocol authority**, and is debited nothing when the Entitlement already
exists. Choose a policy with `PayerOptions.rent`:

| Policy | Transaction | Use when |
| --- | --- | --- |
| `{ mode: 'direct' }` (default for instructions sent straight to ATP) | `rentPayer` (default: the fee payer) signs as `rent_payer` | No outer program is involved. A distinct `rentPayer` is an extra signer |
| `{ mode: 'prefund', funder }` (default when `outer` is set; available everywhere) | Top-level ATP `init_entitlement` paid by `funder`, then an **empty single-use** `rent_payer` returned as `ephemeralRentPayer` | A controller program that CPIs ATP is involved (mixed consensus routes 2 and 3, PDA-wallet roots) |

    const settled = await atp.prepare.confirmCompletion(locator, buyer, tokens, {
      feePayer: funder,
      rent: { mode: 'prefund', funder },
    });
    const simulation = await atp.simulate(settled.transaction);
    // The ephemeral key must be passed to write() with every other required signer
    // (here the funder as fee payer and the Buyer as actor):
    await atp.write(simulation, [funderSigner, buyerSigner, settled.ephemeralRentPayer!]);

- `init_entitlement` is permissionless and idempotent. If the Entitlement appears first, it only
  verifies the stored (Seller, object, Buyer) triple and the funder pays the fee only. It is omitted
  only when the pinned read proves the Entitlement is already initialised
  (`settled.rent.initEntitlement` tells you which).
- The funder never appears in the controller's instruction. Under an outer program,
  `direct` throws `RENT_PAYER_EXPOSED` unless `acknowledgeSignerExposure: true`; then use a dedicated
  low-balance relayer key, because its signature passes through the controller.
- The SDK never emits a raw System transfer into an Entitlement PDA. That earlier approach strands
  lamports when the Entitlement is created concurrently, which is why `init_entitlement` exists.
- `prepare.initEntitlement(locator, payer)` prepares `init_entitlement` on its own, for example as an
  earlier transaction.
- For an outer program, supply `outer: { programId, wrap }`. `wrap` builds the controller instruction
  that CPIs the ATP instruction and must not list the funder. No controller program ships with this
  repository's SDK; its instruction format is yours to supply and review.

The exposure analysis and the measured sizes are in [security assumptions](security-assumptions.md).

## Packet size and compute budget

Preparation computes the exact serialized size of the signed legacy transaction. Above
**1,232 bytes** it throws `PACKET_TOO_LARGE`; the error `details` carry the size estimate (`bytes`,
`limit`, `signatures`, `fits`). The SDK never silently drops a signer or replaces a requested one.

Practical handling:

- A distinct `rentPayer` adds a key (32 B) and a signature (64 B). If that alone overflows the packet,
  preparation throws `PACKET_TOO_LARGE` with both sizes in `details`. Use the fee payer as the rent
  payer, or move `init_entitlement` to its own transaction with `prepare.initEntitlement`.
- Wrapping route 1 (two Ed25519 proofs) in a controller with a distinct funder measures 1,322 B and is
  rejected. Route 1 needs no controller.
- The mixed-route zero-exposure transaction leaves room for **no** compute-budget instruction (see the
  sizes in [security assumptions](security-assumptions.md)). If more compute is needed, send
  `init_entitlement` in a prior transaction; it is idempotent.
- Large metadata uses the chunked buffer (`prepare.metadataBuffered`), whose steps are each
  packet-checked (at most 600 bytes per append).
- **Compute-budget instructions cannot currently be added through the SDK.** The validator inside
  `assemble` and `simulate` admits only ATP instructions, native Ed25519 verifiers and the declared
  controller instruction, and rejects any other program (`INVALID_INPUT`, "Instruction targets another
  program"). Measured by calling `assemble` with a `ComputeBudget` instruction against the built
  package. Under SBF on a local validator, the highest compute measured for an SDK transaction was
  132,411 units (mixed route via the controller), below the 200,000 default, with no compute-budget
  instruction; a priority fee remains unsupported.
- Address Lookup Tables and v0 transactions are not supported.

## Errors

`AtpError.code` is one of `INVALID_INPUT`, `CHAIN_MISMATCH`, `DEPLOYMENT_MISMATCH`,
`ACCOUNT_MISMATCH`, `NOT_FOUND`, `REORG`, `STALE_BLOCK`, `RPC_ERROR`, `PROTOCOL_REVERT`,
`PACKET_TOO_LARGE`, `RENT_PAYER_EXPOSED`, `USER_REJECTED`, `OUTCOME_UNKNOWN`. Program failures are
`PROTOCOL_REVERT` with a decoded ATP or Anchor error (`details.error`). Real failure responses from a local
validator were observed on 12 November (`Unauthorized`, `Protocol`, `NoClaim`, a rejected Ed25519
precompile); behaviour on a public cluster, reorgs and dropped broadcasts were not. See the
[API reference](api-reference.md#errors).
