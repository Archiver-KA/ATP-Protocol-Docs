# SDK API reference

## ATP 2.5.0 candidate Seller-paid SIN

The candidate uses protocol version 2.5.0 and EIP-712 wire version 2.4.0.
Pin the verifying contracts and config for the exact deployment.

| Bound method | Purpose |
| --- | --- |
| `read.sinFee(locator, options?)` | Read the Seller election, stablecoin rate and expiry, fee quote and ordinary fee claims at one verified observation. The rate's `publisher` is `undefined` when no publisher is appointed. Older deployments report the feature as unsupported. |
| `prepare.sinFeeElection(locator, seller, maxSinFee, validUntil)` | Prepare the Seller root's capped Atom-specific election. Pass zero for both cap and deadline to clear it. |
| `prepare.sinFeeApproval(locator, seller, change)` | Prepare the Seller's SIN approval of the snapshotted SettlementEngine after checking the Atom, policy token and engine. `change` is a `SinAllowanceChange`: `{ increaseBy: bigint }` or `{ revoke: true }`. |
| `prepare.feeClaim(locator, kind, payer)` | Prepare a permissionless claim. The claim identifies the actual token, including SIN after a successful separate collection. |

The Seller's SIN allowance for the SettlementEngine is one ERC-20 allowance shared by
all of the Seller's Atoms on that engine. It is separate from each Atom's elected cap.
`{ increaseBy }` adds to the allowance observed when the call is prepared and saturates
at the maximum `uint256`. Only `{ revoke: true }` lowers it, to zero. Pass no absolute
amount for a SIN approval: `prepare.approval` accepts only the pinned EscrowVault as
spender and refuses the SettlementEngine with `UNSAFE_APPROVAL`.

A prepared SIN approval records its basis in `PreparedCall.sinAllowance` (type
`SinAllowanceBasis`: the observed allowance as `from`, and either `increaseBy` or
`revoke`). `simulate` and `write` refuse an engine approval that does not follow from
its basis, or that would lower the current allowance without `revoke`, with
`UNSAFE_APPROVAL`. They refuse an increase whose starting allowance has changed since it
was prepared with `ALLOWANCE_CHANGED`; prepare the approval again. The settlement of
another elected Atom consumes the shared allowance, so `ALLOWANCE_CHANGED` is an
expected, retryable outcome. Confirm each increase before preparing the next.

The SDK cannot stop a Seller from calling the SIN token directly. The checks run at
simulation, so the ordinary ERC-20 `approve` race between simulation and inclusion
remains. The package also exports `SinAllowanceBasis`, `sinAllowanceTotal` (the total a
basis sets) and `sinFeeApprovalCall` (builds the call from a basis).

For a 2.5.0 deployment, `read.verify()` and `read.inspect()` accept protocol version
2.4.0 or 2.5.0, and `read.verify()` returns the verified `protocolVersion`. The
configuration id is hashed under the label of the reported version. A 2.5.0 record must
pin `SettlementEngine`, `SettlementFeePolicy` and `SIN`, and two further checks apply.
`engineFeePolicy` requires the pinned engine's immutable `feePolicy()` to equal the
configured fee policy. `sinBinding` requires the configured policy's `sinToken()` to equal
the pinned SIN; a read that reverts is a mismatch with nothing observed. `read.verify()`
throws `DEPLOYMENT_MISMATCH` with `Engine fee policy mismatch` or `SIN binding mismatch`.
It throws the first runtime mismatch, in record order, before reading any contract state.
The deployment record is the root of trust: the SDK compares the SIN code with the pinned
runtime hash, not with a canonical SIN template. Confirming that the pinned token is the
canonical SIN asset is a deployment readback obligation, recorded in the
[release gates](../ATP_RELEASE_SECURITY_GATES.md) and required by Section 10.2.1 of the
[specification](../ATP_PROTOCOL_SPECIFICATION.md).

Settlement uses the ordinary confirmation or timeout method. A preparation
quote uses the rate at the observed block. Read the committed company's and
ecosystem's claims to reconcile the actual token and amount, and reconcile
treasury receipt from the later claim payment. The API details and verification
records below refer to the ATP 2.4.0 SDK.

> **Update, 11 November 2026.** New entries are listed under "Admission checks added at ba2491a" below. See [pin sync 2026-11-11](pin-sync-2026-11-11.md) for the
> move from `bc2891f`/`188cb3e` to `ba2491a`/`96103c0` (SDK branch commit `9a0c40e`, not
> merged or published). The pins and text below describe the 6 November baseline and are
> kept as written.

This reference targets the [0.1.0 implementation](https://github.com/Archiver-KA/ATP-Protocol/tree/09e867cf9351c25e77464974905e5da70f2958c2/sdk/typescript/src).
Exact TypeScript signatures and tuple layouts are exported by the package.
This document does not introduce protocol states, actors or authority.

## Client construction

createAtpClient({ publicClient, deployment }) returns a frozen client bound to
a cloned deployment configuration. Construction and module import perform no
RPC request, signing, approval or submission.

| Bound method                                          | Purpose                                                                                                     |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| read.verify(options?)                                 | Verify selected runtime/config bindings and return the config plus observation                              |
| read.atom(locator, options?)                          | Read Core state and receipt projection with provenance                                                      |
| read.view(module, method, args, options?)             | Verified typed view/pure getter                                                                             |
| read.decisionData(atomId, package, route?)            | Actual-case-bound payload, canonical digest and decision preflight; omit route for award                    |
| read.bindExecutor(address)                            | Verify clone/factory/session bindings and return a clone-bound context                                      |
| prepare.call(module, method, args, account)           | Encode an allowlisted public action                                                                         |
| prepare.creation(input, payer, session?)              | Validate current creation context and return call, separate approval, typed data, fee and predicted Atom ID |
| prepare.approval(token, spender, amount, owner)       | Prepare an explicit approval to the pinned Vault                                                            |
| prepare.session(terms, root, now)                     | Validate terms and prepare root session creation                                                            |
| prepare.receiptClaim(locator, payer)                  | Prepare a post-final receipt claim or report already-claimed                                                |
| prepare.feeClaim(locator, kind, payer)                | Prepare payment of an existing unpaid fee obligation to its fixed recipient                                 |
| prepare.metadata(locator, publisher, revision, input) | Validate finalized root publication and expected previous revision                                          |
| simulate(call)                                        | Read-only canonical preflight with actual caller                                                            |
| write(simulation, wallet)                             | Explicit submission after fresh preflight and wallet checks                                                 |
| waitAndReadback(submitted, options?)                  | Receipt/payload/canonical-block/event/Core reconciliation                                                   |

Standalone equivalents accept PublicClient and Deployment explicitly. Helper
families below are also exported directly.

## Admission checks added at ba2491a

Added by the [11 November pin sync](pin-sync-2026-11-11.md); names checked against the
source at `9a0c40e`. Contracts remain authoritative.

| Name | Purpose |
| ---- | ------- |
| read.authorityEndpoints(options?) | Verified readback of the four ArbitrationCaseManager authority endpoints and award committee hash; checks the profile hash against the config and rejects empty code or an EIP-7702 designator. Returns profile and observation |
| read.canonicalAssetId(rootSeller, objectRef, options?) | Reads AssetRegistry.assetIdFor from the config-bound registry; returns assetId, assetRegistry and observation |
| assertAdmittedFeeSnapshot(fee) | Throws unless the snapshot is SIN/150 or SUPPORTED_STABLECOIN/250 with 1500 dispute, 500 self-settlement and nonzero treasuries |
| verifyAuthorityEndpoints / authorityEndpointsAt | Standalone equivalents of read.authorityEndpoints (the second takes a verified observation) |
| readCanonicalAssetId / canonicalAssetIdAt | Standalone equivalents of read.canonicalAssetId (the second takes a verified observation) |
| isDelegationDesignator(code) / isContractAuthorityCode(code) | Mirror the contracts' authority-code rule (nonempty code not starting with 0xef0100). Defined in src/validation.ts but not re-exported by the package root at 9a0c40e, so not importable from the package |

prepare.creation now also: requires assetPolicy.assetId to equal the canonical asset id when
quantity is nonzero; rejects a fee snapshot outside the two admitted pairs; and, for
EITHER_ROOT resolution, rejects an authority endpoint that is empty or an EIP-7702 delegated
EOA. This adds RPC reads (one assetIdFor call; six ACM getters and four eth_getCode requests)
and may throw where it previously prepared a call.

## Data and observations

| Type            | Required meaning                                                                             |
| --------------- | -------------------------------------------------------------------------------------------- |
| RuntimeBinding  | address and runtimeHash of complete deployed bytes                                           |
| Deployment      | bigint chainId/deploymentBlock, bytes32 configId and module bindings; Core/registry required |
| AtomLocator     | bigint chainId, exact atomCore address and bytes32 atomId                                    |
| ReadOptions     | Optional finalized/safe/latest blockTag, explicit blockNumber and maxAgeSeconds              |
| Observation     | chainId, blockNumber, blockHash, timestamp, finality and observedAt                          |
| CreationInput   | AtomIntent, TimePolicy, AssetPolicy, ResolutionPolicy and applicable signatures/root proofs  |
| PreparedCall    | module, functionName, args, chainId, configId, to, account, calldata and zero native value   |
| Simulation      | Prepared call, decoded preflight result and observation                                      |
| Submitted       | submitted status, transaction hash and prepared call                                         |
| DecisionPackage | Complete SettlementDecision, evidenceHash, contextHash and strict validUntil                 |
| BoundExecutor   | Clone-bound deployment, executor/root/operator/token/session and observed active flag        |

Amounts, salts, quantity and wide uint fields use bigint. Enum and small-width
fields follow viem's ABI number representation. Models are generated from exact
canonical field lists; do not hand-reorder tuple members.

read.atom returns state, outcome, configId, completionMode, receipt and observation.
Its deadlines object explicitly reports unavailable because Core has no full
deadline getter. An RPC failure throws; it does not synthesize not-found data.

## Public action allowlist

| Module                      | Actions                                                                                                                                    |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| AtomCore                    | createAndEscrow; acceptOriginal; proposeRevision; acceptRevision; cancelPending; confirmCompletion; openDispute; executeTimeout            |
| AtomCore session variants   | createAndEscrowWithSession; acceptOriginalWithSession; proposeRevisionWithSession; acceptRevisionWithSession; confirmCompletionWithSession |
| AtomCore dispute finalizers | finalizeDisputeByConsensus; finalizeDisputeByAward                                                                                         |
| DelegationManager           | createSession; revokeSession; revokeAll                                                                                                    |
| SessionExecutorFactory      | createExecutor                                                                                                                             |
| SessionExecutor             | executeCreate; sweepToRoot                                                                                                                 |
| AssetRegistry               | createAsset; increaseInventory                                                                                                             |
| ArbitrationCaseManager      | advanceCase; submitFilingNotice; attestFiling                                                                                              |
| TimeExecutor                | execute; executeBatch                                                                                                                      |
| EscrowVault                 | claimFee                                                                                                                                   |
| ATPReceipt                  | claim                                                                                                                                      |
| ATPMetadataRegistry         | publish                                                                                                                                    |

Authorization, deadline and state validity remain contract checks. For example,
listing attestFiling does not allow an arbitrary caller to act as Case Authority.
An execution-authority contract must actually relay a mixed consensus call.

The facade excludes governance/admin mutations, direct module consumption,
Vault settlement/deposit shortcuts and removed paths such as settleMutually.
The exported concrete ABIs support separately authorized tooling; they do not
grant authority by themselves.

## Hashing and typed data

| Helper                                           | Result                                                          |
| ------------------------------------------------ | --------------------------------------------------------------- |
| hashStruct(name, model)                          | Canonical typed struct hash using exact field order/widths      |
| typedData(name, model, context)                  | EIP-712 payload with caller-supplied chain/verifying contract   |
| intentDigest(intent, chainId, atomCore)          | Canonical Core-domain intent digest                             |
| atomId(chainId, core, rootBuyer, salt)           | Identity independent of global sequence and intent term changes |
| atomKey(chainId, core, atomId)                   | Cross-deployment Atom key                                       |
| configId(chainId, core, modules)                 | Exact v2.4 module/profile config commitment                     |
| assetId(chainId, registry, seller, objectRef)    | Seller/registry-namespaced inventory ID                         |
| hashTerms(terms)                                 | All DelegationTerms fields in source order                      |
| sessionId(chainId, manager, terms, epoch, nonce) | Content-bound session prediction                                |
| executorSalt(root, operator, token, userSalt)    | Deterministic executor salt                                     |
| predictExecutor(factory, implementation, salt)   | EIP-1167 clone prediction                                       |
| encodeAwardProof(pair) / decodeAwardProof(bytes) | Exactly two distinct canonical dynamic signer/signature tuples  |

The struct map includes TimePolicy, AssetPolicy, AuthorityProfile, AuthoritySet,
ArbitrationAwardCommittee, ResolutionPolicy, SettlementDecision, FeeSnapshot,
AtomIntent, RevisionTerms, RootEligibility, DisputeConsensusApproval and DisputeAward.

Intent signatures use Core. The root-eligibility, consensus and award helpers
use ACM. An award has no ConsensusRoute ordinal. The proof codec checks canonical
encoding and distinct signer addresses, not the current validity of their
signatures or committee membership. Those checks occur onchain.

## Delegation and executor helpers

- validateDelegation checks terms, masks, scopes, expiry, bounded time ranges and
  applicable seller/buyer price constraints.
- prepareSession requires the declared root and matching config.
- bindExecutor verifies actual factory/clone runtime and the session's exact
  root, delegate, Core, token and config relationships.
- prepareExecutorCreation wraps only the allowed creation selector with its
  exact gross-value approval amount.
- fundExecutorCall prepares separate root funding to the bound clone.
- sweepExecutorCall prepares return of unused capital to the bound root.

Predictions depend on root epoch/nonce; reconcile the actual SessionCreated
event. A revoked/inactive session does not remove the root's sweep path.
The observed active flag is not a reservation of future authority.

## Dispute helpers

caseCapabilities(summary, now) reports Buyer+Seller, mixed Sinera, award and
advance availability from the current case/time model. It does not authorize
a signature, reserve priority or guarantee execution.

consensusTypedData and awardTypedData bind the complete decision hash, config,
case nonce/genesis, authority and policy commitments, evidence/context and strict
expiry. rootEligibilityTypedData binds the prospective intent and exact ACM.

canonicalDecisionData reads the actual case, compares the local digest with the
ACM getter and asks Core to preflight the decision/state. prepareConsensusCall
checks the exact pair and submitter. prepareAwardCall checks eligibility and
canonical proof encoding. Simulation/execution still verifies signature validity,
including current ERC-1271 behavior.

## Fees, claims, receipt and metadata

quoteSettlement(amount, sellerShareBps, route, feeSnapshot) returns buyerOut,
sellerOut, companyFee, ecosystemFee and heldDisputeFee. It uses integer arithmetic
and the protocol's route-dependent rounding; the supplied snapshot must belong to
the intended context.

Ordinary SIN/stablecoin fees are 150/250 BPS. Buyer+Seller disputes use 500 BPS;
mixed Sinera and award routes use 1500 BPS. Dispute fees apply to total escrow
with the specified Buyer remainder; ordinary company/ecosystem fees are zero
on dispute routes. These are explanations of the normative rules, not a separate
fee policy.

A fee claim remains an unpaid obligation until successful collection. Its caller
cannot change the fixed recipient. Receipt claim is post-final and may be paid
by another account, while ownership stays with Root Buyer. It is optional and
soulbound.

Metadata helpers validate URI byte length, schema/digest, publisher revision,
RWA zero/nonzero rules and at most 16 nonzero, distinct, non-self parent keys.
They do not certify RWA ownership or parent lineage:

- canonicalMetadataBytes accepts a safe JSON subset, sorts Unicode code points,
  writes UTF-8 with final LF, and rejects unsafe numbers/special objects.
- metadataDigest hashes exact supplied bytes.
- verifyMetadataBytes checks those bytes against a commitment.
- stringifyWire converts bigint to canonical decimal strings without silently
  dropping unsupported values.
- structFromWire reconstructs and validates a named canonical model.

## Events, errors and outcome handling

decodeEvents filters trusted emitters and removed logs. timeoutResults preserves
each batch item's log index, success, finalized flag and revert data. A successful
batch transaction can contain failed items; successful dispute advancement can
still have finalized false.

Input validation can throw TypeError, RangeError or Error before RPC work.
AtpError codes used by the operation layer are:

| Code                | Host interpretation                                            |
| ------------------- | -------------------------------------------------------------- |
| INVALID_INPUT       | Invalid operation context, including changed wallet account    |
| CHAIN_MISMATCH      | Selected client/wallet chain does not match                    |
| DEPLOYMENT_MISMATCH | Runtime, module/config, locator or projection mismatch         |
| REORG               | A canonical block changed                                      |
| STALE_BLOCK         | A predeployment or explicitly stale/future observation         |
| RPC_ERROR           | Transport/provider or unclassified RPC failure                 |
| PROTOCOL_REVERT     | Recognized protocol rejection or reverted transaction          |
| USER_REJECTED       | Wallet request rejected by the user                            |
| OUTCOME_UNKNOWN     | Broadcast/receipt outcome requires reconciliation before retry |

decodeProtocolError and asAtpError retain the underlying cause and available
decoded details. A decoded module identifies a matching ABI, not guaranteed
origin when several modules share the same error signature. Use the actual
call/revert context for attribution.

waitAndReadback defaults to one confirmation and a 60-second receipt wait, and
uses the receipt block for Core readback unless the caller supplies a read policy.
It checks the actual transaction's destination, sender, calldata and native value,
including replacement/mismatch handling. Never interpret an uncertain network
response as permission to issue a fresh purchase.
