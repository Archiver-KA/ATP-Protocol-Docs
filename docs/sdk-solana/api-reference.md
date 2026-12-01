# SDK API reference

## ATP 2.5.0 candidate Seller-paid SIN

Pin `deployment.protocolVersion` to `'2.5.0'` and use the IDL and SDK
generated for the new program deployment. For eligible
USDT/USDC sales, the Seller root prepares an Atom-specific election with a SIN
cap, expiry and Seller-owned source account. Separately approve SIN to the
canonical Seller debit delegate PDA. A source account and its SPL allowance
can serve multiple elections, each with its own enforceable cap and expiry.

| Bound method | Purpose |
| --- | --- |
| `read.sinFee(locator, options?)` | Read the election, pair price and associated fee state. |
| `prepare.sinFeeApproval(seller, source, allowance, options?)` | Prepare an SPL approval instruction for the canonical Seller debit delegate. `allowance` is a `bigint` aggregate or a `SinFeeAllowance`. |
| `prepare.sinFeeElection(locator, seller, source, maxSin, expiresAt, feePayer?, options?)` | Prepare a per-Atom election. Pass a `SinFeeAllowance` in `options` only if the same transaction should also change the SPL allowance. |
| `prepare.disableSinFee(locator, seller, feePayer?, options?)` | Disable the Atom election before finality. Disabling does not change the SPL allowance. |
| `prepare.sinFeeClaim(locator, leg, recipient, feePayer, options?)` | Prepare a permissionless SIN claim for the company or ecosystem. |
| `prepare.closeSinFee(locator, seller, residualTo, feePayer?, options?)` | Prepare the root Seller's `close_sin_fee`. It requires a Finalized Atom with both SIN legs paid. `residualTo` must be a Seller-owned SIN account. |

The SPL delegated amount on a SIN source is one amount shared by all of the
Seller's elected Atoms that use the source. It is separate from each Atom's
`maxSin` cap. SPL `Approve` replaces the delegated amount, so a caller that
elects a further Atom must raise the amount additively. `SinFeeAllowance`
selects how the SDK sets it:

| Field | Meaning |
| --- | --- |
| `aggregateAllowance` | Absolute delegated amount. The SDK refuses a value below the source's current allowance for the canonical delegate unless `replace` is `true`. |
| `additionalAllowance` | Amount added to the current allowance for the canonical delegate, saturating at `u64`. Use it for every Atom after the first. |
| `replace` | Permits `aggregateAllowance` to lower the allowance or to replace a different delegate on the source. `additionalAllowance` cannot replace a different delegate. |

Pass either `aggregateAllowance` or `additionalAllowance`, not both. The SDK
computes the sum from its verified snapshot of the source. A settlement that
debits the source after that snapshot can only leave the new amount larger than
intended, and each collection remains bounded by its own Atom's `maxSin`.

`SinFeeSettled.result` records why an elected release did or did not collect
SIN. The SDK exports the codes as `SinFeeResult`.

| Code | Name | Fee taken |
| --- | --- | --- |
| 0 | `Paid` | SIN |
| 1 | `ElectionExpired` | stablecoin |
| 2 | `PriceUnavailable` | stablecoin |
| 3 | `CapExceeded` | stablecoin |
| 4 | `FundingUnavailable` | stablecoin |
| 5 | `Overflow` | stablecoin |

`Overflow` means the converted SIN fee does not fit `u64`. It is distinct from
`CapExceeded`. `close_sin_fee` rejects an Atom that is not Finalized, even after
`disable_sin_fee`, with program error 6010 `NotFinalized`. It rejects an Atom
with an unpaid SIN leg with 6011 `SinFeeUnpaid`. On success it sends any residual
vault balance, which can only come from direct transfers, to `residualTo`,
returns the election and vault rent to the Seller and clears the Atom's election
marker. The election cannot be recreated for a Finalized Atom.

The existing `prepare.confirmCompletion` and `prepare.executeTimeout` methods
select the elected settlement instruction and its bound accounts when necessary.
Once the Active challenge deadline is reached, the Seller may disable the election
or change the SPL allowance. The client must reject attempts to create or replace an election.
The separate `claim_sin_fee` instruction can pay either of
the two fixed-recipient SIN fee legs. Read the `SinFeeSettled` event for the
actual fee branch and separate SIN amounts. The escrow amounts in `AtomSettled`
remain denominated in the escrow token. The API details and verification
below refer to the ATP 2.4.0 SDK.

> **Candidate status.** Names and signatures below were read from `sdk/typescript/src` at commit
> `cc49bee` and re-checked against the changes to `src/errors.ts`, `src/lifecycle.ts` and
> `src/client.ts` up to `a81eb6f`. The SDK has executed against the compiled SBF program on a local
> `solana-test-validator` through real RPC (CI job `sdk-runtime`, 14 flows; see
> [runtime verification](runtime-verification-2026-11-12.md)); it has not run on a public cluster,
> and the gaps listed there remain (see also the [record](verification-and-implementation-record.md)). `src/index.ts` re-exports every module with
> `export *`, so everything listed under "Lower-level modules" is also importable from
> `@sinera/atp-solana-sdk`; the client facade is the intended entry point.

All amounts, deadlines and quantities are `bigint`; hashes, salts and object references are exact
32-byte `Uint8Array`s; ordinals (`AtomState`, `Outcome`, ...) are `number`s.

## Client

    createAtpSolanaClient(options: { connection: Connection; deployment: Deployment })

Construction performs no network call. It validates the deployment shape and pins a frozen copy. The
returned frozen object exposes:

| Member | Description |
| --- | --- |
| `deployment` | the frozen deployment copy |
| `locator(atom: PublicKey): AtomLocator` | `{ genesisHash, programId, atom }` for this deployment |
| `pdas.*` | the PDA helpers below with `programId` bound (first argument removed) |
| `predictAtom(buyer, salt)` | `{ atom: Pda, vault: Pda, atomKey: Uint8Array }`; `atomKey` is the cross-deployment key from domain, program and Atom address |
| `read.*` | verified, pinned reads |
| `prepare.*` | unsigned transaction preparation |
| `simulate(prepared, options?)` | simulate the exact unsigned message |
| `write(simulation, signers)` | sign with explicit signers and broadcast |
| `waitAndReadback(submitted, options?)` | confirm, check, decode events, read back |

### Types: `Deployment`, `ReadOptions`, `AtomLocator`, `Observation`

    type Commitment = 'finalized' | 'confirmed';
    type ReadOptions = { commitment?: Commitment; minContextSlot?: number };
    type AtomLocator = { genesisHash: string; programId: PublicKey; atom: PublicKey };
    type Deployment = {
      cluster: string; genesisHash: string; programId: PublicKey;
      programData: { executableSha256: string; upgradeAuthority: PublicKey | null; slot?: bigint };
      domain: Uint8Array; sinMint: PublicKey; configId: Uint8Array;
      admin?: PublicKey; guardian?: PublicKey; deploymentSlot?: number;
    };
    type Observation = { genesisHash; slot: number; blockhash: string; blockTime: number | null;
      commitment: Commitment; clock: ClockState; observedAt: string };

`ClockState` is the decoded Clock sysvar of the same snapshot (`slot`, `unixTimestamp`, ...).

## `read.*`

All reads use one pinned multi-account fetch plus a block-hash re-check. Default commitment
`finalized`; `processed` is refused. Every result carries its `observation`.

| Call | Returns |
| --- | --- |
| `verify(o?)` | `VerifiedDeployment & { snapshot }`: `observation`, `registry`, `config`, `configAddress`, `authority`, `fee`, `awardAuthority`, `programData: { address, slot, upgradeAuthority }` |
| `atom(locator, o?)` | `AtomRead`: `locator`, `account`, `state` (decoded model), `atomKey`, `vault: { address, token }`, `timing: AtomTiming`, `observation` |
| `config(o?)` | `{ address, config, authority, fee, awardAuthority, active, creationOpen, observation }` |
| `registry(o?)` | `{ address, registry, programData, observation }` |
| `tokenPolicy(mint, o?)` | `{ address, policy, observation }` |
| `inventory(seller, objectRef, o?)` | `{ address, inventory \| null, observation }` |
| `entitlement(seller, objectRef, buyer, o?)` | `{ address, entitlement \| null, observation }` |
| `delegationRoot(root, o?)` | `{ address, root \| null, observation }` |
| `session(root, nonce, o?)` | `{ address, session, state, rootState, vault, observation }` |
| `receipt(atom, o?)` | the finality receipt read |
| `metadata(atom, publisher, objectRef, o?)` | namespace and RWA binding read |
| `publication(atom, publisher, previousRevision, o?)` | one publication; the seed is the expected **previous** revision |
| `metadataBuffer(root, salt, o?)` | the chunked-metadata buffer |
| `feeClaims(locator, o?)` | `{ atom, legs: { leg, amount, recipientOwner }[], observation }` for the escrow mint. Successful SIN settlement leaves these legs at zero. Use `read.sinFee` for the separate SIN claims. |
| `tokenAccount(address, o?)` | `{ address, token, observation }` (classic SPL layout) |
| `consensusPackage(locator, route, pkg, o?)` | `ConsensusPackage`: the exact message both signers sign. **Reads at `confirmed` by default** |
| `awardPackage(locator, pkg, o?)` | `AwardPackage`. **Reads at `confirmed` by default** |

`AtomTiming` is `{ now, acceptanceOpen, reacceptanceOpen, completionOpen, disputeOpenable,
timeoutExecutable }`, all computed from the snapshot's Clock.

The lower-level `reads` object (`reads.config(connection, deployment, o)`, ...), `readAtom`,
`verifyDeployment`, `verifySnapshot`, `snapshot`, `confirmObservation`, `identityKeys`, `decodeAtom`,
`decodeTarget`, `atomTiming`, `isSessionActive` and `checkDeployment` are also exported.

## `prepare.*`

Every call returns a frozen `PreparedTransaction` (or, for settlement, a `SettleTransaction`
wrapper). None signs or sends. The fee payer is `request.payer` for creation, the actor or
submitter for settlement (override with `PayerOptions.feePayer`), and the stated payer, publisher or
root for the other families. Reads inside preparation default to `confirmed`.

### Public instruction families

The facade covers **29** instructions (`publicInstructions`):

| Call | Instruction(s) | Notes |
| --- | --- | --- |
| `creation(request: CreationRequest, o?)` | `createAtom` | Returns `CreationIntent & { transaction?, missingAuthorization }`: `params`, `createInput`, `message` (32 B), `messagesToSign`, `predicted`, `fee`, `fundingPayer`, `observation`. `transaction` is absent until every authorization is present |
| `acceptOriginal(locator, actor, delegated?)` | `acceptOriginal` | `delegated = { nonce }` |
| `proposeRevision(locator, actor, revision, delegated?)` | `proposeRevision` | `RevisionTerms` |
| `acceptRevision(locator, actor, delegated?)` | `acceptRevision` | |
| `openDispute(locator, actor)` | `openDispute` | no delegation |
| `submitFiling(locator, actor, filing)` | `submitFiling` | |
| `attestFiling(locator, actor, filing, proceeding, payers?)` | `attestFiling` | `payers = { feePayer?: PublicKey; outer?: OuterProgram }` (`TransitionPayers`). The actor is the Case endpoint, which is off-curve and program-owned, so it signs only by CPI: pass `outer` (the controller) and an on-curve `feePayer`. Without `outer` an off-curve actor is refused with `INVALID_INPUT` ("Off-curve actor signs only through its controller: pass outer and feePayer"); an off-curve `feePayer` is refused too. Executed through the SBF controller in the 12 November runtime run (377 bytes, 56,042 CU) |
| `cancelPending(locator, actor, tokens, payers?)` | `cancelPending` | settle family |
| `confirmCompletion(locator, actor, tokens, options?)` | `confirmCompletion` | settle family; `options.delegated` for a delegate |
| `executeTimeout(locator, actor, tokens, payers?)` | `executeTimeout` | settle family; a disputed timeout only advances the case (`caseAdvance`) |
| `consensus(locator, route, pkg, submitter, members, tokens, payers?)` | `finalizeConsensus` | two exact route signers |
| `award(locator, pkg, submitter, members, tokens, payers?)` | `finalizeAward` | two distinct committee members |
| `feeClaim(locator, leg, recipient, feePayer)` | `claimFee` | `leg` is `FeeLeg.Company` / `Ecosystem` / `Dispute`; recipient owner is fixed by the Atom's fee snapshot |
| `receiptClaim(locator, payer)` | `claimReceipt` | optional soulbound-style receipt projection |
| `initEntitlement(locator, payer)` | `initEntitlement` | permissionless, idempotent |
| `metadata(locator, publisher, previousRevision, input)` | `publishMetadata` | `MetadataInput` |
| `metadataBuffered(locator, publisher, previousRevision, input, bufferSalt)` | `initializeMetadataBuffer`, `appendMetadataBuffer` x n, `publishMetadataFromBuffer`, `closeMetadataBuffer` | returns `BufferedPublication`: `buffer`, `bytes`, `expectedHash`, `steps[]` (each packet-checked), `close`. Appends are at most 600 bytes |
| `createAsset(seller, objectRef, initial, minimum, step)` | `createAsset` | seller inventory |
| `increaseInventory(seller, objectRef, quantity)` | `increaseInventory` | |
| `delegationRoot(root)` | `initializeDelegationRoot` | |
| `session(terms: DelegationTerms)` | `createDelegationSession` | result includes `predictedSession` |
| `revokeSession(root, nonce)` | `revokeDelegationSession` | |
| `revokeAll(root)` | `revokeAllDelegationSessions` | synchronous |
| `sessionVault(root, nonce, mint)` | `initializeSessionVault` | executor funding vault |
| `depositSessionVault(root, nonce, rootTokens, amount)` | `depositSessionVault` | |
| `withdrawSessionVault(root, nonce, rootTokens, amount)` | `withdrawSessionVault` | |

Supporting types: `CreationRequest` (`buyer`, `seller`, `payer`, `payerTokens`, `mint`, `salt`,
`terms: CreationTerms`, `delegation?: { nonce, executorFunded }`, `buyerAuthorization?`,
`sellerAuthorization?`), `RootAuthorization` (`{ kind: 'ed25519', signature } | { kind:
'transactionSigner' }`), `SettlementTokens` (`{ buyerTokens, sellerTokens }`), `DecisionPackage`
(`decision`, `evidenceHash`, `contextHash`, `validUntil`), `MemberAuthorization` (`{ member,
authorization }`), `Delegated` (`{ nonce }`), `PayerOptions`, `RentPolicy`, `OuterProgram`.

Settlement-family results (`SettleTransaction`):

    {
      transaction: PreparedTransaction;
      ephemeralRentPayer?: TransactionSigner;   // prefund only: pass to write()
      rent: { mode: 'prefund' | 'direct'; rentPayer: PublicKey; initEntitlement: boolean };
    }

`cancelPending`, `confirmCompletion` and `executeTimeout` add `quote?` (the exact settlement amounts)
and `caseAdvance`; `consensus` adds `package: ConsensusPackage`; `award` adds `package` and
`awardProofHash`.

`PayerOptions`:

    type PayerOptions = {
      feePayer?: PublicKey;                       // default: actor / submitter
      rent?: { mode: 'prefund'; funder: PublicKey }
           | { mode: 'direct'; rentPayer?: PublicKey; acknowledgeSignerExposure?: boolean };
      outer?: { programId: PublicKey; wrap: (atp: TransactionInstruction) => TransactionInstruction };
    };

### Excluded from the facade: admin and role-only instructions (13)

Exposed as `adminInstructions`; `assemble` rejects them ("Not a public ATP instruction"), but
`buildInstruction` still encodes them:

`initialize`, `createConfig`, `activateConfig`, `retireConfig`, `registerToken`, `setTokenEnabled`,
`setCreationPaused`, `setGuardian`, `setOperationRole`, `createAssetFor`, `increaseInventoryFor`,
`emergencyWithdrawExcess`, `recoverAuxiliaryTokens`.

This mirrors the EVM SDK, which also excludes role-admin paths. These are registry/config/token
governance, operation roles, issuer inventory and emergency recovery.

## `simulate`, `write`, `waitAndReadback`

| Call | Behaviour |
| --- | --- |
| `simulate(prepared, { payer?, commitment? }): Promise<Simulation>` | Re-validates the prepared object, verifies the deployment, compiles the exact legacy message with a fresh blockhash (default commitment `confirmed`), calls `simulateTransaction` with `sigVerify: false`, `replaceRecentBlockhash: false`. Throws `PROTOCOL_REVERT` (decoded error, logs, units) on failure. `Simulation`: `prepared`, `blockhash`, `lastValidBlockHeight`, `message`, `logs`, `unitsConsumed`, `events`, `logsTruncated`, `observation` |
| `write(simulation, signers): Promise<Submitted>` | Only an SDK-created `Simulation`. Exactly the required signers (`INVALID_INPUT` for missing or unexpected), unaltered message, valid signatures, valid blockhash (`STALE_BLOCK`). `sendRawTransaction` with `maxRetries: 0`. Unknown broadcast outcome throws `OUTCOME_UNKNOWN` with the signature |
| `waitAndReadback(submitted, { commitment?, read? }): Promise<Readback>` | Default commitment `confirmed`. Checks status, that the included message equals the prepared one, decodes ATP events, reads the Atom back at or after the inclusion slot. `Readback`: `status: 'included'`, `slot`, `signature`, `events`, `logsTruncated`, `unitsConsumed`, `atom?` |

    interface TransactionSigner {
      readonly publicKey: PublicKey;
      signTransaction(transaction: VersionedTransaction): Promise<VersionedTransaction>;
    }

`PreparedTransaction` fields: `kind`, `genesisHash`, `programId`, `feePayer`, `instructions`, `atp`
(index, name, decoded args), `accounts` (path, key, signer, writable per ATP instruction),
`requiredSigners` (fee payer first), `signedMessages`, `size: { bytes, limit, signatures, fits }`,
`prefund?`, `outer?`, `context?`. Also exported: `assemble`, `assembleWithRentPayer`, `estimateSize`,
`publicInstructions`, `adminInstructions`, and the types `MessageToSign`, `PreparedAccount`,
`SizeEstimate`, `Prefund`, `OuterInstruction`, `AssembleExtras`, `Simulation`, `SimulateOptions`,
`Submitted`, `Readback`.

## PDA helpers

`pdas.<name>(programId, ...)` returns `{ address, bump }` (all exported; on the client the
`programId` argument is bound). `predictAtom(programId, buyer, salt)` returns the Atom and vault.
`isCanonicalPda(expected, actual, storedBump?)`.

| Helper | Seeds (after the literal) |
| --- | --- |
| `registry` | `registry` |
| `config(configId)` | `config`, configId |
| `awardAuthority(configId)` | `award-authority`, configId |
| `tokenPolicy(mint)` | `token`, mint |
| `atom(buyer, salt)` | `atom`, buyer, salt |
| `vault(atom)` | `vault`, atom |
| `inventory(seller, objectRef)` | `asset`, seller, objectRef |
| `entitlement(seller, objectRef, buyer)` | `entitlement`, seller, objectRef, buyer |
| `delegationRoot(root)` | `delegation-root`, root |
| `delegationSession(root, nonce)` | `delegation-session`, root, nonce (u64 LE) |
| `sessionVault(session)` | `session-vault`, session |
| `receipt(atom)` | `receipt`, atom |
| `metadataNamespace(atom, publisher)` | `metadata_namespace`, atom, publisher |
| `rwaBinding(objectRef, publisher)` | `rwa`, objectRef, publisher |
| `metadataPublication(atom, publisher, previousRevision)` | `metadata`, atom, publisher, previous revision (u64 LE) |
| `metadataBuffer(root, salt)` | `metadata-buffer`, root, salt |
| `operationRole(role, grantee)` | `operation-role`, role (u8), grantee |
| `programData` | upgradeable-loader ProgramData PDA of the program |

That is 18 helpers (including ProgramData); the Rust vectors check 20 PDA derivations against them.

## Hashing and messages

SHA-256 over concatenation is Solana `hashv`. All functions below are byte-for-byte pinned to Rust
vectors.

| Export | Purpose |
| --- | --- |
| `sha256(...parts)` | `hashv` |
| `metadataDigest(content)` | publisher content digest convention: Keccak-256 of the exact bytes (no JSON canonicalizer) |
| `typedHash(domain, borshValue)` | `SHA256(u32le(len(domain)) \|\| domain \|\| borsh)` |
| `packageMessage(context, action, atom, body)` | the 32-byte package an ATP root signs; `context = { domain, programId }` |
| `creationMessage(context, params)` | create package from `CreateParams` |
| `resolutionPackage(context, 'consensus' \| 'award', atom, state, body)` | resolution package; needs a live case |
| `consensusBody(route, decision, evidenceHash, contextHash, validUntil)`, `awardBody(...)` | package bodies |
| `decisionHash`, `traceStep`, `caseGenesisHash`, `paramsSnapshotHash` | decision and case hashes |
| `atomKey(domain, programId, atom)` | cross-deployment Atom key |
| `feeSnapshotHash`, `authorityProfileHash`, `assetPolicyHash`, `resolutionPolicyHash`, `receiptSnapshotHash`, `sessionCommitment` | snapshot and commitment hashes |
| `memberProof`, `awardProofHash(message, proofs)` | award proof hashes; `MemberProof` is `transactionSigner` or `ed25519` with signature |
| `compareBytes` | byte ordering |
| `Domains`, `PackageAction`, `DelegationActions`, `FeeLeg`, `AWARD_DELAY`, `RELEASE_RESOLUTION_ID`, `CANCELLED_RESOLUTION_ID`, `EXPIRED_RESOLUTION_ID` | constants (domain tags are the program's exact byte strings) |

Also exported from `creation`/`lifecycle`/`disputes`/`delegation`/`metadata`: `expandCreateParams`,
`createInputFromParams`, `expectedFee`, `checkCreateParams`, `validateAuthorityProfile`,
`disputeResolutionPolicy`, `DISABLED_RESOLUTION`, `assembleCreation`, `canonicalDecision`,
`caseCapabilities`, `consensusPair`, `validateTerms`, `actionFor`, `consumeSession`,
`encodeMetadataInput`, `validateMetadataInput`, `validateRwaBinding`.

## Ed25519 helpers

| Export | Purpose |
| --- | --- |
| `ed25519VerifyInstruction(signer, message, signature)` | native verify instruction from an **externally produced** signature |
| `encodeEd25519InstructionData(signer, message, signature)` | the instruction data; one signature, offsets `u16::MAX`, key at 16, signature at 48, message at 112 |
| `verifyEd25519Binding(data, key, message)` | port of `atp_auth::verify_instruction`: `'Ok'`, `'Header'`, `'CrossInstruction'`, `'Bounds'`, `'PublicKey'`, `'Message'` or `'Overlap'`. Structural binding only; the native program does the cryptography |
| `ed25519SignatureOf(data)` | the 64 signature bytes ATP folds into award proof hashes |
| `ED25519_HEADER_SIZE`, `ED25519_PUBKEY_OFFSET`, `ED25519_SIGNATURE_OFFSET`, `ED25519_MESSAGE_OFFSET` | layout constants |
| `@sinera/atp-solana-sdk/dev`: `devKeyFromSeed(seed)` | **test only**: `{ publicKey, signMessage, authorize, signer }` |

## Fees

| Export | Purpose |
| --- | --- |
| `quoteSettlement(amount, decision, route, fee): SettlementQuote` | exact port of the program's settlement: `{ buyerOut, sellerOut, companyFee, ecosystemFee, heldDisputeFee }`. Throws `SettlementRejected` with `reason` of `InvalidFee`, `InvalidDecision` or `Overflow` |
| `feeClaimsOf(quote)` | `[company, ecosystem, heldDispute]` |
| `validateFeeSnapshot`, `validateDisputeDecision`, `decisionAssetTotal`, `isDisputeRoute` | model checks |

Fee classes are fixed: SIN 150 bps; supported stablecoin 250 bps; dispute fee 1,500 bps;
self-settlement 500 bps (the checks in `validateFeeSnapshot`).

## Errors

`AtpError(code, message, options?, details?)`, `asAtpError(error)` (classifies wallet rejection,
program reverts and provider failures), and the decoders below. A program revert at preflight
(web3.js `SendTransactionError`) is now classified from the wrapper's logs and its
`custom program error: 0x…` message and returned as `PROTOCOL_REVERT` with the decoded error, not
as `OUTCOME_UNKNOWN` (fixed 12 November; previously the logs were never read).

| Code | Meaning |
| --- | --- |
| `INVALID_INPUT` | malformed input, failed preflight, missing or unexpected signer, rejected instruction |
| `CHAIN_MISMATCH` | cluster genesis hash differs from the deployment |
| `DEPLOYMENT_MISMATCH` | program, ProgramData, upgrade authority, registry, config or locator mismatch |
| `ACCOUNT_MISMATCH` | owner, discriminator, canonical PDA or layout mismatch |
| `NOT_FOUND` | an account that must exist is absent at the observed slot |
| `REORG` | the observed slot no longer carries the same block hash |
| `STALE_BLOCK` | observation below `deploymentSlot` / `minContextSlot`, or expired blockhash |
| `RPC_ERROR` | transport or provider failure (never turned into "absent") |
| `PROTOCOL_REVERT` | program failure; `details.error` is a `DecodedProgramError` |
| `PACKET_TOO_LARGE` | serialized size above 1,232 bytes; `details` has the sizes |
| `RENT_PAYER_EXPOSED` | a lamport-holding signer would be listed in an untrusted outer program's instruction |
| `USER_REJECTED` | signer declined |
| `OUTCOME_UNKNOWN` | broadcast or confirmation outcome unknown; `details.signature` |

`decodeCustomError(code)`, `decodeTransactionError(err)`, `decodeLogError(logs)` return
`DecodedProgramError = { source: 'atp' | 'anchor' | 'runtime', module, name, code?, message?,
instructionIndex? }`. ATP codes are the 36 IDL codes **6000 to 9008** in four modules (`AtpError`,
`DelegationError`, `ProjectionError`, `OperationsError`). Anchor framework codes are hand-ported
from anchor-lang 0.30.1 (they are not in the IDL). Error decoding was first exercised with synthetic
logs and Rust enum casts; the 12 November runtime run also decoded real validator responses
(`Unauthorized` 6001, `Protocol` 6005, `NoClaim` 6008, and the Ed25519 precompile failure
`InstructionError[0, Custom(2)]`, which is source `runtime`, not an ATP error).

## Events

`decodeEventsFromLogs(logs, programId): { events: DecodedEvent[]; truncated: boolean }` keeps only
`Program data:` lines emitted while ATP is the innermost invoked program, so a sibling or CPI'd
program cannot forge ATP events. `truncated` is true after a `Log truncated` line.
`decodeEventData(bytes)` decodes one discriminator-plus-Borsh payload. `DecodedEvent` is `{ name,
data, logIndex }`. The 11 events: `AtomChanged`, `AtomSettled`, `DelegationSessionConsumed`,
`DelegationSessionCreated`, `ExcessWithdrawn`, `FeeClaimed`, `IssuerInventoryChanged`,
`MetadataPublished`, `OperationRoleChanged`, `ReceiptClaimed`, `RwaIdentityBound`. Real logs have not
been observed.

## Types and lower-level modules

| Module | Exports |
| --- | --- |
| `generated` | `idlInstructions`, `idlAccounts`, `idlEvents`, `idlErrors`, `idlTypes`, `IDL_ADDRESS`, `IDL_NAME`, `IDL_SHA256`, `IDL_SPEC`, `IDL_VERSION`; types `InstructionName`, `IdlAccountName`, `IdlEventName`, `InstructionArgs`, `InstructionAccounts`, `IdlAccountTypes`, `IdlEventTypes`, and one interface per account, event and defined type (for example `AtomAccount`, `MetadataInput`, `RwaIdentity`) |
| `model` | enums as frozen ordinal maps: `AtomState`, `Outcome`, `CompletionMode`, `AcceptanceMode`, `OpeningMode`, `Disposition`, `FeeClass`, `CasePhase`, `ConsensusRoute`, `FinalizationRoute`, `Lifetime`; interfaces `TimePolicy`, `AssetPolicy`, `ResolutionPolicy`, `AuthorityProfile`, `FeeSnapshot`, `Decision`, `RevisionTerms`, `CreateParams`, `Case`, `AtomModel`, `CreateInput`, `Range`, `DelegationTerms`, `DelegationAction`, `DelegationSessionState`; `encodeModel(name, value)`, `decodeModel(name, data)`, `modelTypes` |
| `borsh` | strict Borsh 0.10 codec: `encode`, `decode`, `Reader`, `Writer`, `pubkeyBytes`, types `Ty`, `TypeDef`, `TypeTable` |
| `instructions` | `buildInstruction(programId, name, accounts, args, { signerPaths? })` (encodes all 42; optional accounts take `null`), `encodeInstructionData`, `decodeInstructionData` (rejects trailing bytes and unknown discriminators), `accountRoles`, `accountsByPath`, types `AccountRole`, `DecodedInstruction`, `BuildOptions` |
| `accounts` | `decodeAccountData`, `decodeProgramAccount`, `decodeTokenAccount`, `decodeProgramAccountLink`, `decodeProgramData`, `decodeClock`, `trimTrailingZeros`, types `RawAccount`, `TokenAccount`, `ProgramDataState`, `ClockState` |
| `rent` | `ENTITLEMENT_SPACE` (121 B including the 8-byte discriminator), `entitlementInitialized`, `initEntitlementInstruction`, `settleTransaction`, types `RentPolicy`, `OuterProgram`, `PayerOptions`, `SettleBuild`, `SettleTransaction` |
| `constants` | `PROTOCOL_VERSION` (`'2.4.0'`), program and sysvar ids, `PACKET_DATA_SIZE` (1232), `ANCHOR_DISCRIMINATOR_SIZE`, `BPS`, `MODEL_MAX`, `SESSION_DATA_MAX`, `MAX_URI_BYTES` (2048), `MAX_PARENT_ATOMS` (16), `MAX_METADATA_BUFFER_BYTES` (4096), `MAX_METADATA_CHUNK_BYTES` (600), `PROGRAMDATA_METADATA_SIZE` (45), `ROLE_ISSUER`, `ROLE_EMERGENCY` |
| `validation` | `u64`, `uint`, `bytes32`, `pubkey`, `toHex`, `fromHex`, `toBase58`, `u64le`, `equalBytes`, `concatBytes`, `isZero`, `freezeDeep`, `invalid`, `requireCondition`, `U64_MAX` |

`@sinera/atp-solana-sdk/dev` is a separate entry point and is not re-exported from the main one.
