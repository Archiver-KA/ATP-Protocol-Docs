# ATP Protocol Specification

**Document ID:** `ATP-PROTOCOL-2.5`\
**Protocol version:** `2.5.0` implementation candidate\
**EIP-712 wire version:** `2.4.0`\
**Normative role:** sole protocol-semantics specification for the ATP 2.5.0 candidate

This document defines the ATP 2.5.0 candidate. The
[ATP 2.4.0 specification](https://github.com/Archiver-KA/ATP-Protocol-Docs/blob/b2615f07c1fc4f0eae416b05316baf07b91b0430/docs/ATP_PROTOCOL_SPECIFICATION.md)
remains authoritative for existing 2.4.0 deployments. Requirements stated with **MUST**,
**MUST NOT**, **SHALL**, or **SHALL NOT** are mandatory.

[`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md) is a source-linked, derived review
map. It is useful for diagrams and implementation navigation, but it is not a second normative
specification. [`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md) exclusively owns
verification, audit, deployment, and production-release gates. Neither document may override this
specification.

The Solidity links in this document identify the current implementation surface; source code does
not silently amend the specification. Any conflict among this specification, the implementation,
generated ABI/hash artifacts, or a derived document **MUST block release** until the conflict is
resolved by an explicit versioned change.

## 1. Protocol boundary and truth domains

ATP is a deterministic settlement protocol for independently stateful Commercial Atoms. The
normative module graph is:

| Module | Authoritative domain | Forbidden authority |
|---|---|---|
| [`AtomCore`](../src/core/AtomCore.sol) | Atom identity, lifecycle, deadlines, terminal outcome, final route | discretionary admin settlement |
| [`IntentValidator`](../src/core/IntentValidator.sol) | intent/policy/signature validation and stateless Core/case receipt consistency projection | custody or lifecycle writes |
| [`ProtocolConfigRegistry`](../src/config/ProtocolConfigRegistry.sol) | append-only module configurations and current admission config | rewriting a live Atom snapshot |
| [`DelegationManager`](../src/delegation/DelegationManager.sol) | root-created bounded sessions and monotonic consumption | dispute opening or resolution |
| [`ArbitrationCaseManager`](../src/resolution/ArbitrationCaseManager.sol) | dispute procedure, filings, trace, consensus and independent-award verification | custody or unsigned economics |
| [`ArbitrationAwardAuthority`](../src/resolution/ArbitrationAwardAuthority.sol) | immutable 2-of-3 committee signature verification | admin override, member rotation, case consumption or custody |
| [`SettlementEngine`](../src/settlement/SettlementEngine.sol) | validation and execution of a Core-authorized terminal decision | originating an outcome |
| [`EscrowVault`](../src/settlement/EscrowVault.sol) | exact ERC-20 escrow accounting and transfers | selecting an outcome |
| [`AssetRegistry`](../src/asset/AssetRegistry.sol) | inventory, reservations, and conserved terminal disposition | selecting a dispute decision |
| [`TimeExecutor`](../src/automation/TimeExecutor.sol) | optional permissionless batching of Core timeout calls | bypassing a deadline |
| [`ATPReceipt`](../src/receipt/ATPReceipt.sol) | optional post-finality projection | participating in settlement |
| [`ATPMetadataRegistry`](../src/metadata/ATPMetadataRegistry.sol) | append-only root-publisher metadata commitments | custody, settlement, or verifying physical/legal RWA claims |

`AtomCore` is the sole writer of coarse Atom lifecycle state. `SettlementEngine` is the only
terminal resource coordinator for a snapshotted configuration. The Receipt, indexers, wallets,
funding providers, user interfaces, artificial-intelligence systems, document stores, and
arbitration institutions are outside protocol commercial truth.

## 2. Canonical actors and authority separation

The normative actors are:

- `rootBuyer`: immutable Buyer principal for one Atom;
- `rootSeller`: immutable Seller principal for one Atom;
- `payer`: address debited at creation; it does not replace either root;
- `refundBeneficiary`: MUST equal `rootBuyer`;
- `delegate`: root-authorized session actor with only enumerated bounded actions;
- `sineraApprovalAuthority`: config-bound contract identity that may supply the Sinera signature;
- `sineraExecutionAuthority`: separate config-bound contract that MUST submit a mixed Sinera route;
- `caseAuthority`: separate config-bound contract that may attest filing metadata only;
- `awardAuthority`: separate config-bound signature-verifier contract for the preaccepted committee;
- award committee member: one of exactly three committed EOA or ERC-1271 addresses; and
- relayer/keeper: an unprivileged transaction submitter.

Buyer-side and Seller-side counsel, party-appointed arbitrators, and commercial or international
tribunals operate off-chain. They receive no ATP role or vote merely because they act for a party.
There is no generic on-chain `ARBITRATOR` role.

An [`AuthorityProfile`](../src/types/ATPTypes.sol) contains the three Sinera authorities,
`awardAuthority`, and `awardCommitteeHash`. Its four authority addresses MUST be nonzero, pairwise
distinct contracts and MUST match the immutable readback of the config-bound
`ArbitrationCaseManager`. A contract for this purpose MUST have deployed runtime code whose first
three bytes are not the EIP-7702 delegation designator `0xef0100`; an EOA carrying that designator
is not a contract authority even though it has nonzero code. The same exclusion applies when
activation reads the profile back from the ACM. For an `EITHER_ROOT` Atom, `rootBuyer`, `rootSeller`,
and all four profile addresses MUST form a nonzero, pairwise-distinct six-address set. Neither root
may equal any committed committee member. The built-in committee has exactly three nonzero,
pairwise-distinct members and a fixed threshold of two. The committee cannot contain its own
authority address. Root consent to the intent and its resolution-policy/config hashes binds the
authority address and committee commitment before an Atom becomes active; no root re-signature is
required for an eligible independent award.

These checks prove address-level separation only. Contract code does not prove legal identity,
beneficial-controller independence, wallet threshold, owner set, modules, guard, implementation, or
fallback-handler policy. The supplied `ArbitrationAwardAuthority` bytecode fixes its three member
addresses and threshold without an admin or rotation API, but an ERC-1271 member's internal policy
can change. Registry interface/version/readback checks alone cannot prove arbitrary configured
module code immutable or truthful. Operational identity, exact deployed bytecode and continuing
wallet-control assurance belong to the release gates.

## 3. Canonical enums and ABI ordinals

The order below preserves the normative 2.4.0 ABI ordinals. Removed values MUST NOT be silently
reused.

```solidity
enum AtomState {
    PENDING_ACCEPTANCE,
    PENDING_REACCEPTANCE,
    ACTIVE,
    DISPUTED,
    FINALIZED
}

enum TerminalOutcome {
    NONE,
    RELEASE,
    REFUND,
    SPLIT,
    CANCELLED,
    EXPIRED
}

enum CompletionMode {
    ROOT_ONLY,
    ROOT_OR_DELEGATE,
    TIMEOUT_ONLY
}

enum AcceptanceMode {
    NONE,
    SELLER
}

enum DisputeOpeningMode {
    UNSET,
    DISABLED,
    EITHER_ROOT
}

enum AssetDisposition {
    NONE,
    ENTITLE_BUYER,
    CONSUME_BUYER,
    UNLOCK_SELLER,
    BURN
}

enum FeeClass {
    NONE,
    SIN,
    SUPPORTED_STABLECOIN
}

enum ConfigStatus {
    NONE,
    ACTIVE,
    SETTLE_ONLY,
    RETIRED
}

enum DelegationLifetime {
    ONE_SHOT,
    UNTIL_TIMESTAMP,
    NO_EXPIRY
}
```

The case and consensus ordinals are defined by
[`IArbitrationCaseManager`](../src/interfaces/IArbitrationCaseManager.sol):

```solidity
enum CasePhase {
    NONE,
    NEGOTIATION,
    ARBITRATION,
    CONSUMED
}

enum DecisionSource {
    NONE,
    BUYER_SELLER,
    SINERA_BUYER,
    SINERA_SELLER,
    ARBITRATION_AWARD
}

enum ConsensusRoute {
    UNSET,
    BUYER_SELLER,
    SINERA_BUYER,
    SINERA_SELLER
}

enum CaseTraceKind {
    NONE,
    CASE_OPENED,
    NEGOTIATION_EXPIRED,
    BUYER_FILING_RECORDED,
    SELLER_FILING_RECORDED,
    FILING_ATTESTED,
    CONSENSUS_CONSUMED,
    AWARD_CONSUMED
}
```

The final projection ordinals are defined by
[`IAtomCore`](../src/interfaces/IAtomCore.sol):

```solidity
enum FinalizationRoute {
    NONE,
    BUYER_COMPLETION_ROOT,
    BUYER_COMPLETION_DELEGATE,
    ACTIVE_TIMEOUT,
    CANCELLED,
    EXPIRED,
    DISPUTE_BUYER_SELLER,
    DISPUTE_SINERA_BUYER,
    DISPUTE_SINERA_SELLER,
    DISPUTE_ARBITRATION_AWARD
}
```

`UNSET`, `NONE`, and unknown enum encodings are fail-closed sentinels wherever they are not an
explicit pre-state.

## 4. Canonical data schemas

The core policy and decision layouts are:

```solidity
struct TimePolicy {
    uint64 acceptanceWindow;
    uint64 reacceptanceWindow;
    uint64 executionDuration;
    uint64 challengeWindow;
}

struct AssetPolicy {
    bytes32 assetId;
    AssetDisposition releaseDisposition;
}

struct ResolutionPolicy {
    DisputeOpeningMode openingMode;
    bytes32 authorityProfileHash;
    bytes32 arbitrationAgreementHash;
    uint64 negotiationWindow;
}

struct AuthorityProfile {
    address sineraApprovalAuthority;
    address sineraExecutionAuthority;
    address caseAuthority;
    address awardAuthority;
    bytes32 awardCommitteeHash;
}

struct AuthoritySet {
    address rootBuyer;
    address rootSeller;
    address sineraApprovalAuthority;
    address sineraExecutionAuthority;
    address caseAuthority;
    address awardAuthority;
    bytes32 awardCommitteeHash;
}

struct FeeSnapshot {
    FeeClass feeClass;
    uint16 totalFeeBps;
    address companyTreasury;
    address ecosystemTreasury;
    uint16 disputeFeeBps;
    uint16 selfSettlementFeeBps;
    address disputeFeeTreasury;
}

struct SettlementResult {
    uint256 buyerOut;
    uint256 sellerOut;
    uint256 companyFee;
    uint256 ecosystemFee;
    uint256 heldDisputeFee;
}

struct RevisionTerms {
    CompletionMode completionMode;
    uint64 executionDuration;
    uint64 challengeWindow;
    uint64 proposalDeadline;
}

struct SettlementDecision {
    TerminalOutcome outcome;
    uint16 sellerShareBps;
    uint256 entitledToBuyer;
    uint256 consumedForBuyer;
    uint256 unlockedToSeller;
    uint256 burned;
    bytes32 resolutionId;
}
```

The exact signed intent is:

```solidity
struct AtomIntent {
    bytes32 profileId;
    address rootBuyer;
    address rootSeller;
    address payer;
    address refundBeneficiary;
    bytes32 objectRef;
    uint256 quantity;
    address settlementToken;
    uint256 grossValue;
    AcceptanceMode acceptanceMode;
    CompletionMode completionMode;
    bytes32 timePolicyHash;
    bytes32 assetPolicyHash;
    bytes32 resolutionPolicyHash;
    bytes32 expectedFeePolicyHash;
    bytes32 commercialPolicyHash;
    bytes32 configId;
    uint64 intentDeadline;
    uint256 intentSalt;
}
```

The module tuple snapshotted by `configId` is:

```solidity
struct ModuleConfig {
    address escrowVault;
    address assetRegistry;
    address feePolicy;
    address settlementEngine;
    address delegationManager;
    address arbitrationCaseManager;
    bytes32 authorityProfileHash;
    ConfigStatus status;
}
```

The complete delegation layout is the `DelegationTerms` struct in
[`ATPTypes`](../src/types/ATPTypes.sol). It binds root, delegate, config, token, optional
profile/counterparty/object/asset/policy scopes, completion-mode mask, all four time ranges, action
mask, lifetime/expiry, period and spending caps, quantity, gross-value, and unit-price bounds.
Changing any field creates different session terms.

## 5. Hash domains and typed data

All canonical hashes use `keccak256(abi.encode(...))` unless this section explicitly specifies
EIP-712 envelope packing. `abi.encodePacked` MUST NOT replace a canonical `abi.encode`.

### 5.1 Version and type strings

[`ATPConstants`](../src/libraries/ATPConstants.sol) fixes:

```text
PROTOCOL_VERSION = "2.5.0"
EIP712_NAME       = "ATP"
EIP712_VERSION    = "2.4.0"
CONFIG_ID_DOMAIN  = keccak256("ATP_CONFIG_ID_V2_5")
ATOM_ID_V1        = keccak256("ATP_ATOM_ID_V1")
```

Existing signed objects keep their field order, type strings and EIP-712 wire version. The new
EVM deployment uses fresh verifying contract addresses and V2_5 config IDs. A signature for an
old deployment MUST NOT authorize an action on the new deployment. Seller SIN elections are
on-chain root actions and do not change the signed AtomIntent or FeeSnapshot. Section 10.2.1 owns
the separate SIN authorization.

[`ATPHashing`](../src/libraries/ATPHashing.sol) uses the exact type strings:

```text
TimePolicy(uint64 acceptanceWindow,uint64 reacceptanceWindow,uint64 executionDuration,uint64 challengeWindow)

AssetPolicy(bytes32 assetId,uint8 releaseDisposition)

AuthorityProfile(address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)

AuthoritySet(address rootBuyer,address rootSeller,address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)

ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)

ResolutionPolicy(uint8 openingMode,bytes32 authorityProfileHash,bytes32 arbitrationAgreementHash,uint64 negotiationWindow)

SettlementDecision(uint8 outcome,uint16 sellerShareBps,uint256 entitledToBuyer,uint256 consumedForBuyer,uint256 unlockedToSeller,uint256 burned,bytes32 resolutionId)

FeeSnapshot(uint8 feeClass,uint16 totalFeeBps,address companyTreasury,address ecosystemTreasury,uint16 disputeFeeBps,uint16 selfSettlementFeeBps,address disputeFeeTreasury)

AtomIntent(bytes32 profileId,address rootBuyer,address rootSeller,address payer,address refundBeneficiary,bytes32 objectRef,uint256 quantity,address settlementToken,uint256 grossValue,uint8 acceptanceMode,uint8 completionMode,bytes32 timePolicyHash,bytes32 assetPolicyHash,bytes32 resolutionPolicyHash,bytes32 expectedFeePolicyHash,bytes32 commercialPolicyHash,bytes32 configId,uint64 intentDeadline,uint256 intentSalt)

RevisionTerms(uint8 completionMode,uint64 executionDuration,uint64 challengeWindow,uint64 proposalDeadline)
```

Each struct hash is `keccak256(abi.encode(TYPEHASH, fields...))`, with enum values encoded as
`uint8`. `decisionHash` always means the complete `SettlementDecision` hash above.

### 5.2 Atom identity and intent signature

Atom identity is content-separated from any global sequence:

```text
atomId = keccak256(abi.encode(
    ATOM_ID_V1,
    block.chainid,
    atomCore,
    rootBuyer,
    intentSalt
))
```

The intent EIP-712 domain is:

```text
EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)
name              = "ATP"
version           = "2.4.0"
chainId           = block.chainid
verifyingContract = exact AtomCore address
```

The digest is `keccak256("\x19\x01" || domainSeparator || atomIntentStructHash)`.
Unrelated Atom creation MUST NOT change another signed intent's ID or validity.

### 5.3 Config, asset, and delegation identifiers

The exact configuration ID is:

```text
configId = keccak256(abi.encode(
    CONFIG_ID_DOMAIN,
    block.chainid,
    atomCore,
    escrowVault,
    assetRegistry,
    feePolicy,
    settlementEngine,
    delegationManager,
    arbitrationCaseManager,
    authorityProfileHash
))
```

Asset identity is namespaced by `keccak256("ATP_ASSET_ID_V1")`, chain, exact registry, Seller, and
`objectRef` as implemented by [`AssetRegistry.assetIdFor`](../src/asset/AssetRegistry.sol).
Creation MUST enforce that derivation: a nonzero `quantity` requires
`assetPolicy.assetId == assetIdFor(rootSeller, objectRef)` under the config's AssetRegistry
(Section 6), so a buyer-chosen `objectRef` cannot select inventory registered under another object.

A delegation session ID is:

```text
keccak256(abi.encode(
    keccak256("ATP_DELEGATION_SESSION_ID_V1"),
    block.chainid,
    delegationManager,
    hashTerms(all DelegationTerms fields in source order),
    rootEpoch,
    rootNonce
))
```

The deterministic executor salt is defined by
[`SessionExecutorFactory`](../src/delegation/SessionExecutorFactory.sol); it is an address-creation
binding, not a new delegation capability.

## 6. Creation, consent, and policy admission

Creation MUST satisfy all of the following:

1. `configId` is the Registry's current `ACTIVE` config and all supplied policy hashes equal their
   exact canonical hashes.
2. `profileId`, both distinct roots, `payer`, `settlementToken`, `objectRef`, and `grossValue` are
   nonzero.
3. `refundBeneficiary == rootBuyer`.
4. `block.timestamp < intentDeadline`; equality is expired.
5. The config fee policy currently admits the settlement token, its snapshot hash equals
   `expectedFeePolicyHash`, and its `(feeClass, totalFeeBps)` pair is one of the two admitted
   ordinary pairs of Section 10 (`SIN`/`150` or `SUPPORTED_STABLECOIN`/`250`).
6. The same `atomId` has not been consumed.
7. `payer` is the immediate creation actor. A separate payer never becomes a root or refund
   beneficiary.
8. Direct creation requires valid Buyer authorization, except that the exact root Buyer may submit
   its own intent with an empty Buyer signature. Delegated creation substitutes an active,
   matching Buyer session for that Buyer signature.
9. `AcceptanceMode.NONE` requires a valid Seller EIP-712/ERC-1271 signature at creation.
   `AcceptanceMode.SELLER` defers Seller consent to an on-chain acceptance action.

Root signatures use OpenZeppelin `SignatureChecker` and therefore support ECDSA EOAs and ERC-1271
wallets. Signature validity is evaluated at execution time.

Policy admission is fail-closed:

- `challengeWindow` MUST be positive; `executionDuration` MAY be zero.
- `AcceptanceMode.SELLER` requires positive acceptance and reacceptance windows.
- All reachable deadlines, including negotiation and the subsequent fixed 14-day preparation
  interval for `EITHER_ROOT`, MUST fit `uint64`.
- `quantity == 0` requires zero `assetId` and `AssetDisposition.NONE`.
- `quantity > 0` requires a nonzero `assetId` equal to `assetIdFor(rootSeller, objectRef)` under the
  config's AssetRegistry and one terminal release disposition.
- `DISABLED` requires zero authority-profile hash, zero arbitration-agreement hash, and zero
  negotiation window.
- `EITHER_ROOT` requires the config's exact nonzero authority-profile hash, a nonzero
  arbitration-agreement hash, a positive negotiation window, and the valid root/profile/committee actor set.
- Each `EITHER_ROOT` root with runtime code must pass the separate ACM-context eligibility
  proof described in Section 20 before funding or delegated budget consumption.

Creation, intent consumption, Atom storage, config usage, exact escrow deposit, and any immediate
asset reservation are one transaction. A failure in any component MUST roll back all of them.

For `AcceptanceMode.NONE`, creation activates the Atom and reserves any asset immediately. For
`AcceptanceMode.SELLER`, creation escrows funds but leaves the Atom in `PENDING_ACCEPTANCE`; asset
reservation occurs only on valid acceptance or reacceptance.

## 7. Canonical Atom lifecycle and timing

The only coarse transition relation is:

```text
PENDING_ACCEPTANCE
    -- Seller accepts ----------------------------> ACTIVE
    -- Seller proposes revision ------------------> PENDING_REACCEPTANCE
    -- either root cancels before deadline -------> FINALIZED / CANCELLED
    -- permissionless timeout at deadline --------> FINALIZED / EXPIRED

PENDING_REACCEPTANCE
    -- Buyer accepts revision ---------------------> ACTIVE
    -- either root cancels before deadline -------> FINALIZED / CANCELLED
    -- permissionless timeout at deadline --------> FINALIZED / EXPIRED

ACTIVE
    -- valid Buyer completion ---------------------> FINALIZED / RELEASE
    -- permissionless challenge timeout ----------> FINALIZED / RELEASE
    -- exact root opens EITHER_ROOT dispute -------> DISPUTED

DISPUTED
    -- eligible exact consensus or independent award -> FINALIZED / RELEASE|REFUND|SPLIT

FINALIZED
    -- no transition ------------------------------> FINALIZED
```

`CANCELLED` and `EXPIRED` are terminal outcomes, not additional Atom states. `FINALIZED` is
absorbing.

### 7.1 Pending acceptance and revision

Let `createdAt = t0`.

```text
acceptanceDeadline = t0 + acceptanceWindow
```

Seller acceptance and revision proposal, and either-root pending cancellation, require
`now < acceptanceDeadline`. The permissionless pending timeout owns `now >= acceptanceDeadline`.

A revision may change only `completionMode`, `executionDuration`, and `challengeWindow`, and binds a
future `proposalDeadline`. It requires `now < proposalDeadline` and a positive revised challenge
window. At proposal time `tp`:

```text
reacceptanceDeadline =
    min(tp + original reacceptanceWindow, proposalDeadline)
```

Buyer reacceptance and either-root cancellation require `now < reacceptanceDeadline`; the
permissionless timeout owns `now >= reacceptanceDeadline`. A delegated Seller proposal additionally
MUST leave the full snapshotted reacceptance window before `proposalDeadline`.

### 7.2 Activation, completion, opening, and timeout

Let `tA` be the create time for `AcceptanceMode.NONE`, or the successful accept/reaccept time for
`AcceptanceMode.SELLER`:

```text
executionDeadline = tA + executionDuration
challengeDeadline = executionDeadline + challengeWindow
challengeWindow   > 0
```

Buyer completion is valid at every `now < challengeDeadline`; it is not delayed until
`executionDeadline`.

| Completion mode | Root Buyer | Buyer delegate | Challenge timeout |
|---|---:|---:|---:|
| `ROOT_ONLY` | yes | no | yes |
| `ROOT_OR_DELEGATE` | yes | yes, with matching session action | yes |
| `TIMEOUT_ONLY` | no | no | yes |

An `EITHER_ROOT` dispute may open only in:

```text
[executionDeadline, challengeDeadline)
```

At exact `challengeDeadline`, completion and opening are closed and the permissionless ACTIVE
timeout owns the boundary. That timeout produces canonical `RELEASE`.

When `executionDuration == 0`, `executionDeadline == tA`; opening may be immediately eligible.
Completion and opening can therefore overlap. The first successful transaction in canonical chain
execution order wins. Signature time, relay time, or mempool arrival creates no reservation.

Where an action has a paired timeout or phase-transition boundary, the action uses `< T` and
the timeout or transition becomes callable at `>= T`. Expiry alone does not create a transition,
and a timestamp never executes a transaction autonomously.

## 8. Public dispute presets and case procedure

ATP exposes exactly two public presets:

- `DISABLED`: neither root can open a dispute, no case exists, and no consensus route is reachable.
- `EITHER_ROOT`: either exact root may independently open once during the opening window.

Dispute opening is root-only; no payer, delegate, Sinera authority, case authority, or outsider may
open. Opening does not require two-party agreement and does not select economics.

A successful open and `ArbitrationCaseManager.openCase` MUST commit atomically:

```text
Atom.state               = DISPUTED
Case.phase               = NEGOTIATION
Case.openedBy            = exact root caller
Case.caseNonce           = 1
Case.openedAt            = block.timestamp
Case.negotiationDeadline = openedAt + negotiationWindow
Case.awardEligibleAt     = negotiationDeadline + 14 days
TerminalOutcome          = NONE
custody/counters          = unchanged
```

The second root cannot reopen, replace `openedBy`, reset time, or create a second nonce.

The procedural case machine has exactly two live phases:

```text
NONE -- Core opens --> NEGOTIATION
NEGOTIATION -- explicit advance at/after Tn --> ARBITRATION
NEGOTIATION -- mixed consensus strictly before Tn --> CONSUMED
NEGOTIATION or ARBITRATION -- Buyer+Seller consensus --> CONSUMED
ARBITRATION -- eligible independent award --> CONSUMED
Tn = openedAt + negotiationWindow
awardEligibleAt = Tn + 14 days
```

Passage of time does not mutate storage. Anyone may call `advanceCase` at or after Tn;
filing calls require the stored ARBITRATION phase and do not lazily advance it. Advance MUST
NOT depend on a filing or attestation. A late advance MUST NOT reset either deadline.

In ARBITRATION each root may record one nonzero immutable filing hash, including late filings.
The exact `caseAuthority` may attest one already-recorded hash with a nonzero proceeding hash.
Attestation is immutable metadata only: it does not change phase, reset time or choose economics.
A second root may still file after the first filing has been attested.

The approved R-A schedule is mandatory:

| Time while the Atom remains DISPUTED | Buyer+Seller | Sinera Approval+Buyer or Seller | Independent award |
|---|---|---|---|
| `now < Tn` | available, 5% | available with exact Execution caller, 15% | unavailable |
| `Tn <= now < awardEligibleAt` | available, 5% | closed | unavailable |
| `now >= awardEligibleAt` | available, 5% | closed | available with committee quorum, 15% |

The mixed-route cutoff MUST use the timestamp even if stored phase remains NEGOTIATION because
no keeper has advanced it. At/after `awardEligibleAt`, a valid award MUST advance a still-stored
NEGOTIATION phase and consume the case atomically. Missing filing, attestation or separate advance
MUST NOT veto that award. Filing remains optional, immutable metadata and has no award deadline.

ARBITRATION has no terminal timeout. Time alone never produces economics. A valid signed award
or Buyer+Seller package still needs a transaction and successful settlement dependencies. Neither
an offchain award nor publication of its hash reserves priority over another valid finalization.

## 9. Disputed consensus and independent awards

There is no consensus or award finalization from `ACTIVE`. Every disputed finalization selector MUST first require
`Atom.state == DISPUTED`, before any ERC-1271 callback.

### 9.1 Exact coalitions and submitters

| Consensus route | Exact two signatures | Required immediate `AtomCore` caller | Time condition |
|---|---|---|---|
| `BUYER_SELLER` | root Buyer + root Seller | any relayer | either live phase until finality |
| `SINERA_BUYER` | Sinera Approval + root Buyer | exact Sinera Execution Authority | strictly before Tn |
| `SINERA_SELLER` | Sinera Approval + root Seller | exact Sinera Execution Authority | strictly before Tn |

Sinera Execution is a submitter constraint, not a signature, substitute vote, or fourth decision
actor. Core MUST forward its actual immediate caller to ACM. After Core's read-only decision
preflight, ACM MUST enforce the exact mixed-route submitter before signature callbacks.
One signer, duplicate signers, an outsider, substituted root, wrong route, Case
Authority, or any non-enumerated pair MUST fail closed.

The two signer orders are accepted, but the stored signer pair MUST be normalized in ascending
address order. No partial approval is stored.

The successful mapping is a fixed bijection:

```text
BUYER_SELLER  -> DecisionSource.BUYER_SELLER
              -> FinalizationRoute.DISPUTE_BUYER_SELLER

SINERA_BUYER  -> DecisionSource.SINERA_BUYER
              -> FinalizationRoute.DISPUTE_SINERA_BUYER

SINERA_SELLER -> DecisionSource.SINERA_SELLER
              -> FinalizationRoute.DISPUTE_SINERA_SELLER
```

### 9.2 Consensus signed object

The exact approval type string is:

```text
DisputeConsensusApproval(bytes32 atomId,bytes32 configId,uint64 caseNonce,bytes32 caseGenesisHash,uint8 route,bytes32 decisionHash,bytes32 authoritySetHash,bytes32 resolutionPolicyHash,bytes32 evidenceHash,bytes32 contextHash,uint64 validUntil)
```

The consensus EIP-712 domain is:

```text
EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)
name              = "ATP"
version           = "2.4.0"
chainId           = block.chainid
verifyingContract = exact ArbitrationCaseManager address
```

Both selected signers sign the same digest. It binds the exact Atom, config, case nonce and genesis,
route, complete decision, authority set, resolution policy, nonzero evidence and context hashes,
and strict expiry. The package is valid only while `block.timestamp < validUntil`; equality is
expired.

Filing does not invalidate an otherwise exact package. A mixed package becomes unusable at Tn
regardless of its signature expiry or stored phase. Within its route's permitted time interval,
an EOA signature is a bearer authorization until explicit expiry: v2.4 has no cancellation nonce
or protocol-wide maximum TTL. ERC-1271 validity may change under the wallet's current
policy. Conflicting valid packages race; the first successful canonical transaction consumes the
case.

`caseGenesisHash` binds the first committed trace step, including the actual opener and opening
time. The canonical digest helper MUST reject a nonexistent case. ATP does not claim to prove the
wall-clock time at which an otherwise exact signature was produced.

### 9.3 Ordered case trace

The ACM is the sole owner of the ordered case trace. The exact domains are:

```text
CASE_TRACE_DOMAIN = keccak256("ATP_CASE_TRACE_V2_4")

CaseTraceStep(bytes32 previous,uint64 sequence,uint8 eventKind,bytes32 payloadHash)

CaseOpenedTrace(bytes32 configId,address openedBy,bytes32 policyHash,bytes32 authoritySetHash,uint64 openedAt,uint64 negotiationDeadline)

CasePhaseTrace(uint8 fromPhase,uint8 toPhase,uint64 transitionAt)

FilingTrace(address filer,bytes32 filingHash)

FilingAttestedTrace(address caseAuthority,bytes32 filingHash,bytes32 proceedingHash)

ConsensusConsumedTrace(uint8 source,bytes32 decisionHash,bytes32 evidenceHash,bytes32 contextHash,address firstSigner,address secondSigner,address submitter,uint64 consumedAt)

AwardConsumedTrace(uint8 source,bytes32 decisionHash,bytes32 evidenceHash,bytes32 contextHash,address awardAuthority,bytes32 authorityProofHash,address submitter,uint64 consumedAt)
```

Initialization and recurrence are:

```text
trace[0] = keccak256(abi.encode(
    CASE_TRACE_DOMAIN,
    block.chainid,
    arbitrationCaseManager,
    atomId,
    caseNonce
))

trace[n] = keccak256(abi.encode(
    CASE_TRACE_STEP_TYPEHASH,
    trace[n-1],
    sequence,
    uint8(eventKind),
    payloadHash
))
```

The first committed step uses sequence one; its root is stored once as `caseGenesisHash`. Each
committed case event appends exactly one typed step. A successful award that also advances a stale
NEGOTIATION phase appends `NEGOTIATION_EXPIRED` then `AWARD_CONSUMED` in the same transaction.
Reverts append none. Plaintext evidence,
filings, confidential case numbers, and personally identifiable information MUST remain off-chain.

### 9.4 Canonical case projection

The canonical case projection contains:

```solidity
struct CaseSummary {
    bytes32 atomId;
    bytes32 configId;
    bytes32 resolutionPolicyHash;
    bytes32 authorityProfileHash;
    bytes32 authoritySetHash;
    bytes32 caseGenesisHash;
    bytes32 arbitrationAgreementHash;
    uint64 caseNonce;
    CasePhase phase;
    DecisionSource source;
    address openedBy;
    address rootBuyer;
    address rootSeller;
    address sineraApprovalAuthority;
    address sineraExecutionAuthority;
    address caseAuthority;
    uint64 openedAt;
    uint64 negotiationDeadline;
    uint64 awardEligibleAt;
    bytes32 buyerFilingHash;
    bytes32 sellerFilingHash;
    bytes32 proceedingHash;
    bytes32 decisionHash;
    bytes32 evidenceHash;
    bytes32 contextHash;
    address firstSigner;
    address secondSigner;
    address submitter;
    uint64 consumedAt;
    uint64 traceSequence;
    bytes32 caseTraceRoot;
    address awardAuthority;
    bytes32 awardCommitteeHash;
    bytes32 awardProofHash;
}
```

The ABI may group getters for code-size reasons, but field meaning and canonical values MUST remain
identical.

### 9.5 Independent award package and execution

Any caller may relay `AtomCore.finalizeDisputeByAward(atomId, decision, evidenceHash, contextHash,
validUntil, authorityProof)`. The Core MUST require DISPUTED and validate the complete decision
before invoking `consumeAwardDecision` on its snapshotted ACM. ACM consumption MUST be exact-Core
only, require a live case, `now >= awardEligibleAt`, nonzero evidence/context hashes and
`now < validUntil`. `decision.resolutionId` is the nonzero signed award identifier.

The award EIP-712 domain is ATP / 2.4.0 / current chain / exact ACM. Its exact type string is:

```text
DisputeAward(address atomCore,bytes32 atomId,bytes32 configId,uint64 caseNonce,bytes32 caseGenesisHash,bytes32 decisionHash,bytes32 authorityProfileHash,bytes32 authoritySetHash,bytes32 resolutionPolicyHash,bytes32 evidenceHash,bytes32 contextHash,uint64 validUntil)
```

Clients obtain the complete decision hash from `hashDecision(decision)` and the canonical digest
from `hashAwardApproval(atomId, decisionHash, evidenceHash, contextHash, validUntil)` on the exact
ACM. A nonexistent case MUST be rejected. The profile hash binds the exact award authority and
ordered committee commitment; the case and policy hashes bind the accepted agreement and roots.

`authorityProof` is canonical `abi.encode(SignerSignature first, SignerSignature second)`, where
each struct is `(address signer, bytes signature)`. Exactly two different committed members MUST
validate the same award digest using EOA or current ERC-1271 signature validation. Either pair
order is accepted. Missing, duplicate, outsider, malformed or additional proof data MUST fail
closed; member submission is not a substitute signature. No partial approvals are stored.
Contract members see the award authority, not Core or ACM, as their signature-check caller.

Successful consumption records `DecisionSource.ARBITRATION_AWARD = 4`, the decision, evidence,
context, submitter, consumption time and `awardProofHash = keccak256(authorityProof)`.
Consensus-only `firstSigner`/`secondSigner` remain zero; member signatures remain in transaction
calldata, committed by the proof hash. Core MUST commit `DISPUTE_ARBITRATION_AWARD = 9`, apply the
15% fee and finalize atomically with case trace, party payouts, fee claims and asset disposition.
There is no root veto, separate execution authority, pending-award state, review/stay selector or
post-finality override. Buyer+Seller can still finalize first with its valid 5% package.

## 10. Terminal decisions, settlement, and assets

### 10.1 Outcome shapes

Valid disputed outcomes are:

- `RELEASE` with `sellerShareBps == 10_000`;
- `REFUND` with `sellerShareBps == 0`; or
- `SPLIT` with `1 <= sellerShareBps <= 9_999`.

`NONE`, `CANCELLED`, and `EXPIRED` are invalid disputed outcomes. Every decision requires a nonzero
`resolutionId`.

Canonical non-dispute decisions use:

```text
RELEASE:
    sellerShareBps = 10_000
    resolutionId   = keccak256("ATP_RELEASE")
    asset quantity = the one full-quantity bucket selected by releaseDisposition

CANCELLED:
    sellerShareBps = 0
    resolutionId   = keccak256("ATP_CANCELLED")
    reserved asset = full unlockedToSeller, otherwise all asset fields zero

EXPIRED:
    sellerShareBps = 0
    resolutionId   = keccak256("ATP_EXPIRED")
    reserved asset = full unlockedToSeller, otherwise all asset fields zero
```

All unlisted decision fields are canonical zero.

### 10.2 Monetary settlement and fees

The exact escrow amount and signed decision define the gross allocations:

```text
sellerGross = floor(escrowAmount * sellerShareBps / 10_000)
buyerGross  = escrowAmount - sellerGross
```

`SPLIT` has 0.01% BPS granularity. It cannot encode every arbitrary smallest-unit award. Seller
allocation is floored and Buyer receives the allocation remainder before fees. Buyer output goes
to the snapshotted `refundBeneficiary`, necessarily `rootBuyer`; Seller output goes to `rootSeller`.

Core MUST supply its committed `FinalizationRoute` to the snapshotted SettlementEngine. An
untrusted submitter flag, outcome alone, case phase, or elapsed time MUST NOT select the fee.
The engine MUST reject `NONE` and any route/outcome combination incompatible with Core semantics.
The four dispute routes allow only `RELEASE`, `REFUND`, or `SPLIT`; ordinary completion routes
require `RELEASE`, pending cancellation requires `CANCELLED`, and pending expiry requires `EXPIRED`.

| Core finalization route | Fee basis | Rate | Claim destination |
|---|---|---|---|
| Ordinary non-dispute completion using the escrow token | Seller gross | SIN `150` BPS; supported stablecoin `250` BPS | separate company/ecosystem claims in the escrow token |
| Ordinary non-dispute USDT or USDC completion with successful Seller SIN collection | Seller gross, converted to SIN | `150` BPS, then conversion as specified in Section 10.2.1 | separate company/ecosystem claims in SIN |
| Non-dispute pending cancellation or expiry | Zero Seller gross | no fee | no fee claim |
| `DISPUTE_BUYER_SELLER` | Entire escrow, allocated between parties below | `selfSettlementFeeBps = 500` | Vault claim payable to `disputeFeeTreasury` |
| `DISPUTE_SINERA_BUYER` or `DISPUTE_SINERA_SELLER` | Entire escrow, allocated between parties below | `disputeFeeBps = 1500` | Vault claim payable to `disputeFeeTreasury` |
| `DISPUTE_ARBITRATION_AWARD` | Entire escrow, allocated between parties below | `disputeFeeBps = 1500` | Vault claim payable to `disputeFeeTreasury` |

For ordinary settlement using the escrow token and for non-dispute cancellation or expiry:

```text
totalFee       = floor(sellerGross * totalFeeBps / 10_000)
companyFee     = floor(totalFee / 2)
ecosystemFee   = totalFee - companyFee
sellerOut      = sellerGross - totalFee
buyerOut       = buyerGross
heldDisputeFee = 0
```

The only admitted ordinary fee classes are SIN at `150` BPS and enabled supported stablecoins at
`250` BPS. Creation MUST reject any other class or rate before escrow, and settlement MUST revalidate
the snapshotted pair against the same set. Referral logic MUST NOT increase the payer-facing fee and
is outside protocol settlement.

For a dispute route, let `r` be its snapshotted rate (`500` or `1500`). The user-approved
smallest-unit rounding rule is:

```text
heldDisputeFee = floor(escrowAmount * r / 10_000)
sellerFee      = floor(sellerGross * r / 10_000)
buyerFee       = heldDisputeFee - sellerFee
sellerOut      = sellerGross - sellerFee
buyerOut       = buyerGross - buyerFee
companyFee     = 0
ecosystemFee   = 0
```

The total fee MUST be floored once from the entire escrow; separately flooring both party fees
MUST NOT replace this rule. Buyer may bear one extra smallest token unit relative to flooring
its own gross fee independently. A party allocated zero bears zero fee. A full disputed Buyer
refund still bears its route's 5% or 15% fee; ordinary fees MUST NOT be added.

The 5% Buyer+Seller rate applies in `NEGOTIATION` and `ARBITRATION`. "Initial phase"
means the initial released fee policy, not the case's negotiation phase. No timestamp-based rate
change exists. A successor rate requires an explicit versioned change under Section 18.

Escrow fee terms, including both dispute rates and `disputeFeeTreasury`, MUST be in the immutable
per-Atom `FeeSnapshot` and its exact Section 5 typehash. `AtomIntent.expectedFeePolicyHash` binds
consent to these terms. Config rotation or token disabling MUST NOT change an existing snapshot.
The holding treasury MUST be nonzero and differ from the escrow Vault; its address is a required
deployment input, not an address assigned by this specification. The holding address may equal
a company/ecosystem treasury address; the claim kind and payment-event attribution MUST still
remain separate, and such an alias does not enforce operational segregation of the wallet balance.

The escrow token MUST conserve, including when ordinary fees are collected separately in SIN:

```text
buyerOut + sellerOut + companyFee + ecosystemFee + heldDisputeFee = escrowAmount
```

Settlement MUST transfer party outputs and create an independent claim for each nonzero escrow
fee leg (COMPANY, ECOSYSTEM or DISPUTE) and for each SIN fee leg when Section 10.2.1 applies. Each
claim MUST bind the Atom, config, fee kind, token, recipient, and amount. Any caller may pay a
claim exactly once to its fixed recipient. The caller MUST NOT redirect the payment.
Failure of a subsequent fee claim MUST NOT reverse committed Atom finality, party payouts or
other fee claims.
A failed claim MUST roll back that claim's paid flag, counters and balances so it can be retried.

`FeeClaimCreated` records the obligation; `FeeClaimPaid` records its successful discharge.
`DisputeFeeHeld` MUST be emitted only upon successful DISPUTE claim payment to the fee wallet.
The held amounts in `AtomFinalized`, `EscrowSettled` and `SettlementExecuted` are fee obligations,
not evidence of receipt by the external fee wallet. Wallet receipt is not final distribution.

`totalAccounted(token)` MUST include unsettled escrows plus unpaid fee claims. `totalFeeClaims`
and `activeFeeClaimsForConfig` MUST track the outstanding amounts and nonzero legs. Converting
escrow to claims MUST NOT double-count funds. Zero fee legs create no claim. Aliased recipient
addresses MUST NOT merge different fee kinds or Atoms.
Finalization increments the config's fee-claim counter once per nonzero fee leg; each successful
claim payment decrements it once. Atom/escrow/lock drain alone is insufficient for retirement.

The Vault MUST enforce exact payer debit and deposit receipt, exact Buyer/Seller and claim
payout deltas, distribution equality, and solvency. A party payout failure MUST revert the entire
settlement atomically. Fee-on-transfer and recipient-tax tokens remain unsupported. Issuer pause,
blacklist, seizure, rebase or upgraded token behavior can prevent actual transfers.

Emergency withdrawal MUST use only balance in excess of all accounted escrow and fee liabilities.
No claim may be swept as excess. Successfully paid external fee-wallet balances are outside Vault
accounting and depend on the wallet's separately approved retention policy.

### 10.2.1 Seller-paid SIN for ordinary USDT or USDC release

The Buyer MUST fund the full gross amount in the escrow token. Governance MUST identify eligible
USDT and USDC by exact reviewed address or mint and appoint a rate publisher for each eligible
stablecoin and SIN pair. The configured SIN asset MUST be the deployment's canonical SIN token
or mint. The publisher may publish only a positive ratio for its pair and a validity deadline.
The ratio is SIN base units per stablecoin base unit. A quote is usable through its expiry time.
Replacing or removing a publisher MUST invalidate that pair's outstanding rate.

Only the Atom's Seller root may elect, replace, or revoke SIN fee payment. A standing election
MUST bind the Atom, the maximum SIN base units that can be collected, and a validity deadline.
An election is usable through its expiry time. The Seller authorizes a separate debit from its SIN
funds, and the custody adapter MUST have valid spending authority at execution. The protocol MUST
NOT require a SIN deposit or lock SIN for the election, creation, or acceptance. Commercial
delegation and release callers MUST NOT grant or modify the Seller's SIN payment authorization.
Any token allowance is a separate limit from the per-Atom cap. Authorizing a second Atom MUST
leave the first Atom's election and existing token allowance unchanged. A shared allowance can
fund multiple elected Atoms until it is exhausted.

Core's ordinary release route MUST use the following calculation when the election and rate
are usable:

```text
discountedStableFee = floor(sellerGross * 150 / 10_000)
sinFee              = ceil(discountedStableFee * numerator / denominator)
sinCompanyFee       = floor(sinFee / 2)
sinEcosystemFee     = sinFee - sinCompanyFee
```

The calculation uses base units and MUST preserve the specified rounding order. The computed SIN fee
MUST fit the supported amount type and MUST NOT exceed the elected cap. A zero SIN fee creates no
claims. With a usable election and rate, a `sellerGross` of 66 base units or less yields a zero
discounted fee, so the release settles with no fee in either token. The stablecoin path would have
charged 1 base unit for a `sellerGross` from 40 through 66. This is accepted behavior, and a zero
cap is sufficient to reach it. If SIN collection succeeds, the Seller receives the entire stablecoin
escrow, the escrow fee legs are zero, and the exact SIN debit equals the two funded SIN claim legs.
Claim recipients are the company and ecosystem treasuries from the Atom's fee snapshot. The claims
are permissionlessly payable and subject to the same accounting, fixed-recipient and retirement
rules as escrow fee claims. A funded claim is an obligation until the treasury successfully receives
payment.

With no election, use the ordinary 250 BPS stablecoin fee. This applies to ordinary timeout release
as well as confirmation. An implementation may require the caller to supply the elected account
bindings to evaluate either branch, but MUST allow an ordinary release with stale or unavailable
Seller SIN funds and without renewed Seller participation. On Solana, once an Active Atom reaches
its challenge deadline, the Seller MUST NOT create or replace the SIN election. Disabling it or
revoking the SPL allowance remains possible. A keeper who already supplied the bound accounts MUST
be able to complete the timeout with the stablecoin fee after either revocation. EVM settlement
obtains the election and token from storage and needs no extra caller-supplied accounts.

Settlement classifies a SIN failure as fallback or rollback.

- **Fallback class.** A condition that settlement evaluates before any SIN debit MUST select the
  ordinary 250 BPS stablecoin fee with zero SIN debit and zero SIN fee claims. The conditions are:
  no election; an expired election; an expired, absent or unusable rate; arithmetic overflow or a
  conversion that the supported amount type cannot represent; an exceeded cap; insufficient Seller
  SIN balance or spending authority; and, where the platform can observe it before the debit, a
  Seller source account that is not in a spendable state. On Solana, before the debit the program
  treats a source account that is absent, not an SPL Token account, uninitialized or frozen, a
  native account, owned by another party, of another mint, not delegated to the canonical fee
  delegate, or funded or delegated below the fee as unavailable funding. It does the same for a
  SIN fee vault that is not initialized or cannot hold the added amount.
- **Rollback class.** Once the SIN branch is selected, a failing custody transfer or exact-delta
  check MUST roll back the whole settlement. An implementation MUST NOT convert such a failure
  into the stablecoin branch within the same settlement. Successful settlement commits party
  payouts, fee accounting, asset disposition and terminal effects atomically.

The configured SIN asset MUST transfer exactly the requested amount. It MUST NOT be pausable,
freezable, subject to blacklisting, fee-on-transfer or rebasing, or carry transfer hooks. An
operator MUST verify this for the exact deployed token or mint before recording token or publisher
readiness for the deployment, as part of the readback in gate G7 of the
[release gates](ATP_RELEASE_SECURITY_GATES.md). Under this constraint no condition outside the
fallback class can make the SIN transfer fail or deliver a different amount, so the requirement
that an ordinary release MUST proceed without renewed Seller participation is met by the
fallback class.

Informative. Solana `initialize` accepts only a legacy SPL Token mint with positive supply and
with neither mint authority nor freeze authority, which excludes freezing, further minting and
Token-2022 transfer hooks. On EVM the canonical SIN is the fixed-supply ERC-20 in
`src/token/SIN.sol`, and the fee policy holds its address as an immutable. The on-chain
registry does not itself verify the token implementation, so EVM conformance with the preceding
paragraph is a deployment-verification obligation. For an EVM deployment whose SIN asset violates
it, an affected Atom remains releasable without the Seller once its election expires, once the
pair's published rate expires, or once governance removes the pair's rate publisher, because each
causes the fallback class before any SIN transfer. The Seller can also revoke the election with
`setSinFeeElection(atomId, 0, 0)` until the Atom is settled, disputed or finalized.

On Solana, the Seller pays the rent for each Atom's election and SIN fee vault. Once the Atom is
Finalized by any route and both SIN claim legs are paid, the Seller root MAY close them with
`close_sin_fee`. The instruction MUST fail with `NotFinalized` unless the Atom is Finalized, even
after the election was disabled, and with `SinFeeUnpaid` while a SIN claim leg is unpaid. It
transfers any residual vault balance to a SIN account owned by the Seller, closes the vault and the
election to the Seller, and clears the Atom's election marker. A closed election cannot be
recreated, because `elect_sin_fee` rejects a Finalized Atom. Closing holds no escrow and creates or
releases no claim, and it changes no fee claim counter, because each paid leg was already counted
down by `claim_sin_fee`. The settlement `SinFeeSettled` result code `5`, `Overflow`, records a
converted SIN fee that does not fit `u64`. It is distinct from code `3`, `CapExceeded`, and both
select the stablecoin fee.

Cancellation and expiry MUST create no fee claims. Disputed routes MUST calculate the existing
500/1,500 BPS dispute fee in the escrow token, including a disputed decision with a RELEASE outcome.
They MUST NOT consume the Seller's election, consult a SIN quote, or collect SIN for the ordinary
fee. A dispute whose escrow token is SIN still uses SIN as its escrow token.

### 10.3 Asset settlement

When an Atom has an asset lock:

```text
entitledToBuyer
+ consumedForBuyer
+ unlockedToSeller
+ burned
= exact locked quantity
```

Each nonzero bucket MUST satisfy the asset's immutable minimum-quantity and quantity-step rules.
The AssetRegistry conservation equation is:

```text
totalMinted = available + locked + entitled + consumed + burned
```

`AssetPolicy.releaseDisposition` selects the single full-quantity bucket for ordinary non-dispute
`RELEASE`. A valid disputed package may choose a different conserved four-bucket disposition
because every quantity is explicitly signed and independently preflighted.

Receipt ownership is not asset entitlement. `AssetRegistry` is the authoritative inventory and
entitlement domain.

### 10.4 Atomic finalization

A successful disputed finalization is one indivisible EVM transaction:

1. Core requires `DISPUTED`, validates the complete decision and forwards the actual immediate caller.
2. ACM requires exact immutable Core, a live case, eligible route time, the exact consensus
   coalition or award quorum, caller, domain, snapshot, hashes, and expiry.
3. ACM records the accepted package and changes the case to `CONSUMED`.
4. Before another external interaction, Core records every terminal field, changes the Atom to
   `FINALIZED`, and decrements its active-config counter.
5. Core forwards its committed terminal route; the snapshotted SettlementEngine pays Buyer/Seller
   outputs, creates route-selected fee claims in the Vault, and applies asset disposition exactly once.
6. Canonical completion events are emitted after successful settlement.

No external call may occur between ACM consumption returning and Core terminal effects. Token,
Vault, AssetRegistry, fee-policy, or downstream failure within this finalization transaction MUST
roll back case consumption, Core finality, balances, allowances, locks, counters, trace, and events.
No successful state may expose `case == CONSUMED && Atom == DISPUTED`. Subsequent fee-claim
payments have their own rollback boundary as specified in Section 10.2.

Receipt minting is not part of this transaction.

## 11. Delegation and session execution

The only delegated action bits are:

```text
1 << 0  BUY_CREATE_AND_ESCROW
1 << 1  SELL_ACCEPT_ORIGINAL
1 << 2  SELL_PROPOSE_REVISION
1 << 3  BUY_REACCEPT_TERMS
1 << 4  BUY_CONFIRM_COMPLETION
```

No delegated dispute or case action exists. Purchase, acceptance, revision, or completion
delegation MUST NOT imply dispute authority.

A session:

- is created on-chain by its declared root;
- binds one exact root, delegate, config, token, action mask, policy/time/economic bounds, lifetime,
  epoch, and nonce;
- is consumed only through the exact config-bound Core;
- validates root, immediate actor, all nonzero scopes, completion mask, time ranges, action bit,
  risk value, spend value, quantity, and applicable price bounds;
- counts new spend only for `BUY_CREATE_AND_ESCROW`; later lifecycle actions carry zero new spend;
- never restores period or lifetime budget after refund or another downstream outcome; and
- rolls its consumption back when the surrounding Core transaction reverts.

Seller-side delegated terms require a bounded minimum gross value; asset-scoped terms require a
nonzero minimum unit price, and every Seller action with nonzero quantity enforces that price
bound. Buyer-side asset-scoped terms require a maximum unit price, and every Buyer action with
nonzero quantity enforces it. Terms-forming actions require an exact resolution-policy scope. A
Seller session scoped only by counterparty or object does not require `minUnitPrice` at creation, but
every Seller action with nonzero quantity still enforces the bound; such a session without a nonzero
`minUnitPrice` can therefore admit only zero-quantity actions.

Lifetime semantics are:

- `ONE_SHOT`: the first successful delegated action consumes the session, including a zero-spend
  lifecycle action;
- `UNTIL_TIMESTAMP`: active only while `now < validUntil`; and
- `NO_EXPIRY`: no time cutoff, but requires positive per-Atom and per-period caps, a positive period,
  and bounded profile plus counterparty/object/asset scope.

The root may revoke one session or advance its root epoch to invalidate every older session.
Per-period accounting uses:

```text
periodIndex(now) = floor((now - session.createdAt) / periodSeconds)
```

The exact boundary starts the next period; lifetime spend never resets.

[`SessionExecutor`](../src/delegation/SessionExecutor.sol) is a narrow optional prefunded payer. It
may call only `createAndEscrowWithSession` for its exact session, root, token, payer address, and
root refund beneficiary. It grants the config Vault an exact transient allowance, verifies exact
spend, clears the allowance, and lets only the root sweep residual funds. The operator is a
trigger, not a root or broader protocol authority.

## 12. Configuration, governance, and automation

### 12.1 Append-only configuration

Registration creates an immutable module tuple in `SETTLE_ONLY`. Governance may activate it:

```text
NONE -- register --> SETTLE_ONLY -- activate --> ACTIVE
ACTIVE -- activate another config --> SETTLE_ONLY
SETTLE_ONLY -- all usage counters zero --> RETIRED
```

Activation MUST verify:

- protocol version `2.5.0` for every module in the EVM candidate;
- exact Core/module backlinks;
- SettlementEngine bindings to the config Vault, AssetRegistry, and FeePolicy;
- FeePolicy binding to the same Vault and nonzero, non-Vault company, ecosystem, and dispute-fee treasuries;
- required depositor, reserver, and delegation-consumer admission roles; and
- ACM's exact immutable Core, four separate non-delegated authority contracts (Section 2), and
  profile hash;
- award-authority protocol version, exact threshold two/member count three, nonzero distinct
  members, exclusion of the authority's own address, and independently recomputed committee hash.

An Atom snapshots `configId`; later activation cannot rewrite its modules, fee snapshot, policies,
or authority profile. Profile, committee or module rotation requires a fresh authority/manager/config
where applicable and is prospective. The built-in authority exposes no member rotation. Interface
readbacks cannot establish that arbitrary supplied module code has the built-in implementation's
immutability or signature policy; frozen bytecode provenance remains a release requirement.
A `SETTLE_ONLY` config may retire only when its active Atom, escrow, asset-lock, and unpaid-fee-claim counters are all
zero.

The ATP 2.5.0 EVM candidate is a fresh non-upgradeable stack. The Solana release MUST use a
fresh program ID and deployment domain. Solana retains the deployment- and program-specific
message layout and adds instructions and accounts for the Seller SIN option. Do not upgrade
an existing Solana program in place on the assumption that live 2.4.0 Atoms retain their
original fee eligibility. Earlier Atoms, escrows, assets, receipts, delegations, cases, roles
and deployment-bound signed messages remain with their original deployments.

### 12.2 Pause and token admission

Registry governance or pauser may pause new creation; governance alone may unpause. Pause MUST NOT
block pending, active, disputed, timeout, filing, settlement, or Receipt exits.

SIN is admitted at `150` BPS for ordinary non-dispute settlement. The FeePolicy administrator may enable a reviewed contract stablecoin
for future creation. The administrator or token guardian may disable an enabled stablecoin; the
guardian cannot enable or re-enable. Admission changes MUST NOT alter an existing Atom's fee
snapshot or settlement path.

Governance powers are prospective. No governance, Sinera, emergency, or module-admin selector may
rewrite a finalized Atom or consumed case, choose an arbitrary outcome, or claw back settled
resources.

### 12.3 Permissionless time execution

`AtomCore.executeTimeout` is directly permissionless and derives the only eligible transition from
stored state and deadlines. `TimeExecutor` is an unprivileged adapter:

- a terminal pending/active timeout returns `finalized == true`;
- the sole disputed `NEGOTIATION -> ARBITRATION` advance returns `finalized == false`;
- an ineligible direct call reverts; and
- a batch catches failures per item without rolling back successful items.

When `TimeExecutor` drives a terminal timeout, Core records the adapter as immediate
`finalizedBy`; the adapter event separately records the external keeper. ATP does not use
`tx.origin`.

## 13. Final Receipt projection

Receipt claim is permissionless, one-time, and has no deadline. The Receipt is minted to immutable
`rootBuyer`, not the claimer. It uses `_mint`, not `_safeMint`, invokes no receiver callback, and is
permanently soulbound: transfer and burn are forbidden even if ERC-721 approvals are recorded.

The canonical Receipt record is:

```solidity
struct ReceiptRecord {
    bytes32 atomId;
    bytes32 configId;
    address rootBuyer;
    address rootSeller;
    bytes32 objectRef;
    bytes32 assetId;
    uint256 quantity;
    DisputeOpeningMode openingMode;
    bool disputeOpened;
    address openedBy;
    FinalizationRoute route;
    address finalizedBy;
    TerminalOutcome outcome;
    uint16 sellerShareBps;
    bytes32 decisionHash;
    bytes32 evidenceHash;
    bytes32 resolutionId;
    uint64 caseNonce;
    uint64 finalizedAt;
    uint64 caseTraceSequence;
    bytes32 caseTraceRoot;
}
```

`tokenId = uint256(atomId)`. `finalizedAt` is Core settlement time, not claim time.
`finalizedBy` is the immediate terminal Core caller: root, delegate, timeout caller/adapter,
Buyer+Seller/award relayer, or exact Sinera Execution for the matching mixed route.

For every non-dispute finalization, including an `EITHER_ROOT` Atom that never opened,
`disputeOpened` is false and `openedBy`, `evidenceHash`, `caseNonce`, `caseTraceSequence`, and
`caseTraceRoot` are canonical zero. A dispute Receipt requires a consumed case whose Atom/config,
roots, opener, terminal source/route, `decisionHash`, submitter and consumption time agree with Core.

`IAtomCore.ReceiptData` retains its existing 22 static ABI words (the 21 record fields above plus
trailing `bool finalized`). Route 9 is appended without changing that layout. Core delegates its
disputed read projection to immutable `IntentValidator.projectDisputeReceipt(input, manager)`;
this stateless helper verifies the ACM's backlink to its Core caller and the complete projection
consistency before returning evidence hash, case nonce, trace sequence and trace root. Its compact
input contains Atom/config IDs, both roots, opener, route, decision hash, finalizer, finalization
time and finalized flag; it does not replace the public ReceiptData layout or write lifecycle/custody. Award
authority, committee and proof commitments are available through the expanded `CaseSummary` and
ACM events, not extra ReceiptData words.

The Receipt deliberately omits plaintext stage history, `contextHash`, filing/proceeding data,
individual signers, and payout amounts. Ordered reconstruction uses Core/ACM events and the committed
trace. Receipt failure MUST NOT prevent, reverse, or change settlement.

## 14. Ordering, finality, and liveness

Canonical chain execution order decides every race:

- completion versus dispute opening;
- Buyer opening versus Seller opening;
- conflicting valid consensus/award packages; and
- phase advancement versus eligible finalization.

Each call revalidates state, phase, authority, deadline, expiry, and signatures. The first
successful incompatible transition changes canonical state. A failed transaction reserves no
priority. A chain reorganization can remove an included transaction; ATP finality is protocol-state
finality on the current canonical chain, not a guarantee of blockchain consensus finality.

After `FINALIZED` and, for a dispute, `CONSUMED`, the original Atom and case cannot reopen or change.
Later negotiation, appeal, litigation, arbitration, or external challenge is stutter over ATP state.
Any correction must be a new attributable append-only mechanism.

Dispute liveness is conditional only:

```text
DISPUTED
AND a route-eligible consensus pair or, from awardEligibleAt, a valid committee quorum remains available
AND an eligible submitter eventually calls Core
AND the transaction is included
AND settlement dependencies eventually succeed
IMPLIES eventually FINALIZED + CONSUMED
```

ATP MUST NOT claim unconditional `DISPUTED -> eventually FINALIZED`. Without a permitted consensus
pair or eligible award quorum, escrow,
asset lock, Atom, case, and old configuration may remain live indefinitely.

## 15. Mandatory protocol invariants

These invariants are normative obligations, not claims that a particular proof or test gate has
closed:

| ID | Invariant |
|---|---|
| `INV-01` | `FINALIZED` is absorbing and every terminal Atom field remains identical. |
| `INV-02` | `CONSUMED` is absorbing and every case package, signer, submitter, timestamp, and trace field remains identical. |
| `INV-03` | Consensus success implies the pre-state Atom was `DISPUTED`; no consensus route succeeds from `ACTIVE`. |
| `INV-04` | `DISABLED` implies no case can open. |
| `INV-05` | Successful opening implies pre-state `ACTIVE`, `EITHER_ROOT`, exact root caller, no case, valid config/profile, and `executionDeadline <= now < challengeDeadline`. |
| `INV-06` | Core state change and case opening commit or revert together; a live `DISPUTED` Atom has exactly one live case. |
| `INV-07` | Every disputed finalization uses atomic exact consensus or a valid independent award from the committed 2-of-3 authority. |
| `INV-08` | A singleton, duplicate member, outsider or procedural Case Authority alone cannot satisfy a finalization quorum. |
| `INV-09` | A mixed route requires `now < Tn`, both exact signatures and exact distinct Sinera Execution submitter; Core forwards its actual caller and ACM enforces identity before signature callbacks. |
| `INV-10` | Buyer+Seller authorization remains relayable by any caller. |
| `INV-11` | The accepted digest equals the stored Atom, case genesis, policy, config, authority set, decision, evidence, context, domain, and expiry. |
| `INV-12` | Filing, attestation, phase advancement, and passage of time preserve custody and economic counters and never synthesize economics. |
| `INV-13` | ACM consumption, Core terminal effects, party payouts, fee-claim creation, asset disposition, counters, trace, and events commit or revert together. |
| `INV-14` | No callback observes `CONSUMED + DISPUTED`; terminal callbacks observe `CONSUMED + FINALIZED` or the pre-transaction state. |
| `INV-15` | A failed transaction is stutter over ATP storage, token balances/allowances, and asset observations; gas and transaction nonce are outside this relation. |
| `INV-16` | Party payouts and escrow-token fee obligations sum exactly to the snapshotted escrow. The optional seller-funded SIN debit equals its separate funded SIN claims. Each settlement occurs once. |
| `INV-17` | Asset terminal buckets sum exactly to the lock and global asset inventory conserves. |
| `INV-18` | Each committed case event adds one canonical trace step; auto-advanced award appends transition then award consumption; failure adds none. |
| `INV-19` | No case implies the complete canonical zero case/Receipt projection. |
| `INV-20` | A valid `EITHER_ROOT` Atom binds the exact four-authority profile and committee commitment; roots are distinct from all endpoints and committee members. |
| `INV-21` | Actions on Atom A frame Atom B except for explicit shared-resource serialization. |
| `INV-22` | Receipt is post-final projection only and cannot influence settlement. |
| `INV-23` | `challengeWindow > 0`; `executionDuration == 0` implies `executionDeadline == activationTime`. |
| `INV-24` | Paired action/timeout boundaries use `< D` and `>= D` respectively; intent/signature expiry or the `awardEligibleAt` milestone alone grants no transition or economic authority. |
| `INV-25` | No persistent ready-decision/pending-award, automatic disputed fallback, review or stay state is reachable. |
| `INV-26` | Every finalized Atom has a non-`NONE` route and `finalizedBy` equals the immediate committed terminal caller. |
| `INV-27` | An open case's config, roots, authority profile, policy, nonce, genesis, and opener are immutable; rotation is prospective. |
| `INV-28` | ACM open/consume authority is its immutable exact Core and cannot be revoked or replaced by an admin role. |
| `INV-29` | A per-Atom policy cannot substitute non-config Sinera Approval, Execution, Case or Award Authority addresses or committee commitment. |
| `INV-30` | Consensus routes map to sources 1..3 / final routes 6..8; independent award maps to source 4 / final route 9 and has no ConsensusRoute ordinal. |
| `INV-31` | Unrelated creation cannot invalidate an intent; no global sequence participates in authorization. |
| `INV-32` | Payer/delegate cannot replace roots, redirect the Buyer refund, expand session scope, or restore consumed budget. |
| `INV-33` | Config activation is prospective and retirement requires zero active Atom, escrow, asset-lock, and unpaid-fee-claim counters. |
| `INV-34` | Core terminal route selects fees: Buyer+Seller uses 500 BPS, mixed Sinera or independent award uses 1500 BPS, and all dispute routes have zero ordinary company/ecosystem fee. |
| `INV-35` | The signed immutable fee snapshot binds both dispute rates and holding treasury; total dispute fee is floored from escrow, Seller fee from Seller gross, and Buyer bears the fee remainder. |
| `INV-36` | An independent award requires `now >= Tn + 14 days`, strict signature expiry and exactly two distinct committed members over the same typed digest; no root re-signature or implicit caller vote substitutes for quorum. |
| `INV-37` | Filing, attestation or a missing advance transaction cannot block an otherwise valid eligible award; R-A mixed routes close at Tn even with stale stored phase. |
| `INV-38` | Only a live, capped Seller-root election and live authorized rate can enable ordinary SIN fee collection. Unusable SIN terms or insufficient funding select the escrow-token fee and create no SIN debits or claims. Custody failure rolls back settlement. Disputes, cancellations, and expiries cannot draw on the election. |

All hash-equality properties assume canonical encoding and the collision/preimage resistance of
Keccak-256. A hash proves equality to a committed byte string under that assumption; it does not
prove the truth, legality, authorship, or meaning of an off-chain document.

## 16. Explicitly removed or forbidden paths

ATP MUST NOT expose or emulate:

- consensual settlement from `ACTIVE`, including `settleMutually`;
- public unsigned dispute resolution or public manager decision submission;
- a manager-created persistent ready-decision success state;
- delegated dispute opening or delegated case authority;
- automatic no-filing `REFUND`, `RELEASE`, or `SPLIT`;
- stale decision or stale split fallback;
- on-chain award review, replacement, withdrawal, stay, or lift;
- `MEDIATED_REVIEW`, `CONFLICTED`, or equivalent economic case phases;
- manager, Case Authority, governance, or emergency custody/settlement bypass;
- receipt minting on the settlement path; or
- post-finality reopen, seizure, rewrite, or clawback of the original Atom.

## 17. Out of scope

This specification does not:

- determine whether an agreement, filing, proceeding, evidence item, or award is legally valid;
- designate a tribunal or create legal jurisdiction;
- store confidential evidence or personally identifiable information on-chain;
- give party-appointed arbitrators implicit ATP authority;
- mandate a universal one-month period—`negotiationWindow` is signed/profile-specific and may be
  configured to 30 days;
- guarantee transaction inclusion, signer availability, token availability, or bounded dispute
  finality;
- prove Safe ownership, organizational independence, or immutable controller sets;
- define Privy, MoonPay, fiat custody, wallet recovery, frontend, indexer, keeper, document-storage,
  bridge, oracle, or artificial-intelligence behavior; or
- certify production readiness.

Those integration, threat, verification, deployment, and release concerns are governed outside
protocol semantics, with release closure tracked only in
[`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).

## 18. Normative source map and change control

The EVM implementation surfaces corresponding to this specification are:

- enums and structs: [`ATPTypes.sol`](../src/types/ATPTypes.sol);
- constants and canonical hashes: [`ATPConstants.sol`](../src/libraries/ATPConstants.sol) and
  [`ATPHashing.sol`](../src/libraries/ATPHashing.sol);
- intent validation: [`IntentValidator.sol`](../src/core/IntentValidator.sol);
- lifecycle and finalization: [`AtomCore.sol`](../src/core/AtomCore.sol);
- case procedure and signatures:
  [`IArbitrationCaseManager.sol`](../src/interfaces/IArbitrationCaseManager.sol) and
  [`ArbitrationCaseManager.sol`](../src/resolution/ArbitrationCaseManager.sol);
- immutable award quorum: [`ArbitrationAwardAuthority.sol`](../src/resolution/ArbitrationAwardAuthority.sol)
  and [`IArbitrationAwardAuthority.sol`](../src/interfaces/IArbitrationAwardAuthority.sol);
- config and authority binding:
  [`ProtocolConfigRegistry.sol`](../src/config/ProtocolConfigRegistry.sol);
- payment and asset settlement:
  [`SettlementFeePolicy.sol`](../src/settlement/SettlementFeePolicy.sol),
  [`EscrowVault.sol`](../src/settlement/EscrowVault.sol),
  [`SettlementEngine.sol`](../src/settlement/SettlementEngine.sol), and
  [`AssetRegistry.sol`](../src/asset/AssetRegistry.sol);
- delegation and bounded payer execution:
  [`DelegationManager.sol`](../src/delegation/DelegationManager.sol),
  [`SessionExecutor.sol`](../src/delegation/SessionExecutor.sol), and
  [`SessionExecutorFactory.sol`](../src/delegation/SessionExecutorFactory.sol);
- time adapter: [`TimeExecutor.sol`](../src/automation/TimeExecutor.sol); and
- final projection: [`ATPReceipt.sol`](../src/receipt/ATPReceipt.sol).

A semantic, enum, schema, type-string, hash-domain, caller, deadline, or invariant change requires:

1. an explicit versioned specification change;
2. matching source, ABI, client, and derived-document updates; and
3. renewed evidence under `ATP_RELEASE_SECURITY_GATES.md`.

No historical ATP/V3 document, deprecated `ResolutionManager` artifact, generated client, test,
formal model, deployment, or derived diagram may override this specification.

## 19. Separately held dispute fee: implementation and operational boundary

**Baseline:** carried forward from ATP `2.4.0`. Section 10.2 is the normative
executable arithmetic, including the confirmed 5% custody destination and smallest-unit rounding.
This statement is not a verification or deployment approval; current evidence and remaining
release gates belong only to [`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).

### 19.1 Confirmed route examples

The following examples use amounts exactly representable in token units:

| Route | Transaction value | Seller / Buyer gross allocation | Seller / Buyer net payout | Fee claim created |
|---|---|---|---|---|
| Eligible mixed Sinera route or independent award | 100 | 60 / 40 | 51 / 34 | 15 |
| Eligible mixed Sinera route or independent award | 100 | 100 / 0 | 85 / 0 | 15 |
| Eligible mixed Sinera route or independent award | 100 | 0 / 100 | 0 / 85 | 15 |
| Buyer+Seller | 100 | 60 / 40 | 57 / 38 | 5 |
| Buyer+Seller | 100 | 100 / 0 | 95 / 0 | 5 |
| Buyer+Seller | 100 | 0 / 100 | 0 / 95 | 5 |

Ordinary ATP fees are not added to these net payouts. For amounts with token-unit remainders,
Section 10.2 controls. For example, at 15%, escrow of 7 smallest units and `sellerShareBps = 5000`
gives Seller gross 3, Buyer gross 4, held fee 1, Seller fee 0, Buyer fee 1, and net payouts 3 / 3.

### 19.2 Separate custody and temporary retention

Both the **15% mixed Sinera/independent-award dispute fee** and the **5% Buyer+Seller self-settlement fee** MUST be
recorded, when nonzero, as separate Vault claims payable only to the snapshotted **fee wallet**,
`disputeFeeTreasury`, and remain attributable as held dispute funds. They MUST NOT be automatically distributed through the ordinary
company/ecosystem fee split. Deployment requires the explicit `ATP_DISPUTE_FEE_TREASURY` address.
No actual address is supplied by this specification.

**The fee is temporarily held for the platform and necessary arbitration activities. Receipt
into the holding destination is not final fee distribution.** The 15% arbitration-fee retention
requirement awaits an off-chain arbitration decision and the arbitration unit's disbursement
conditions. The 5% self-settlement fee is also held separately, including when settlement occurs
without such a decision; its later disposition requires that unit's explicit operational policy.

**Conditions and authority for disbursement depend on Sinera's arbitration unit.** A posted hash,
case attestation, consumed case, or off-chain decision alone neither authorizes nor triggers onward
disbursement from the external fee wallet. Anyone may pay an existing Vault claim to its fixed
holding destination; that payment does not authorize onward distribution. The candidate implements
no external-wallet disbursement role or contract,
automatic release, or retention timer. An ordinary external fee wallet does not enforce retention
on-chain; control of that wallet is a separate custody trust assumption.

The holding destination is not an Atom lifecycle authority. Subsequent handling of held funds
MUST NOT reopen the finalized Atom, rewrite allocations, or claw back Buyer/Seller payouts.

### 19.3 Deployment and release prerequisites

Local implementation can be reviewed without inventing an address or operational controller.
Before deployment or activation, the release process MUST bind and review:

- the exact fee-wallet address, custody implementation, authorized controllers, and control policy;
- concrete disbursement conditions and evidence/verification rules supplied by Sinera's arbitration unit;
- final platform/arbitration allocation and handling of unused held funds;
- disposition of the 5% self-settlement fee when no off-chain arbitration decision exists; and
- independent readback and reconciliation of the snapshotted treasury, per-Atom fee claims,
  successful claim payments, and held-fee receipt events.

These operational items are release prerequisites, not missing arithmetic decisions. No new ATP
role or final fee allocation is granted by this section.

### 19.4 Versioned integration and finality boundary

The v2.4 `FeeSnapshot` retains `disputeFeeBps`, `selfSettlementFeeBps`, and `disputeFeeTreasury`
in that exact trailing ABI and typehash order. `SettlementResult` retains `heldDisputeFee`. Core forwards
its committed finalization route through the Engine settlement interface; the Vault settlement
interface receives the holding treasury and held amount. The 2.5.0 protocol revision retains the EIP-712 wire version `2.4.0`, uses config domain
`ATP_CONFIG_ID_V2_5`, and requires the exact new deployment domain. Clients MUST check the
deployment, config, and interface capabilities before preparing transactions.

Buyer+Seller settlement still requires `DISPUTED`, exact root signatures and all Core/ACM checks.
It remains available in every live case phase at 5% until an explicit successor version. The fee
change creates no settlement path from `ACTIVE` and grants no new submitter authority.

Core remains the single source of Atom lifecycle and terminal-route truth. Case consumption,
Core finalization, creation of fee claims, party payouts, asset disposition, and counters MUST commit or
revert together. After ACM consumption returns, Core terminal effects precede the next external
call; settlement accounting effects precede token transfers. All external calls remain unsafe.

## 20. Contract-root admission and immutable settlement authority

Both Core creation APIs append `buyerRootProof` and `sellerRootProof` after the existing signature
arguments (eight arguments total). SessionExecutor MUST use the new selector and tuple. There
are no legacy overloads. The two proof arguments are separate from intent signatures and Seller
acceptance. EOA roots may use empty proof bytes; DISABLED resolution does not require proofs.

Before any EITHER_ROOT escrow or delegated budget mutation, every root with deployed code MUST
validate an ERC-1271 RootEligibility digest from the exact config-bound ACM caller context:

```text
RootEligibility(address atomCore,bytes32 atomId,bytes32 configId,bytes32 intentHash,address rootBuyer,address rootSeller,uint64 validUntil)
```

The ACM EIP-712 domain binds chain and ACM, the payload binds immutable Core, canonical Atom,
full intent hash, config, both roots, and `validUntil = intentDeadline`. Expiry is strict
`now < validUntil`. Proof validity is present capability only; mutable wallet policy or future
refusal to sign can still prevent consensus. It does not authorize a future settlement decision.
Contract addresses in construction or not yet deployed have no runtime code at this check and
therefore do not require this proof. They may later expose incompatible wallet code. This admission
rule does not establish signing capability for every future contract root or close that residual path.
R-A provides a separate eligible award route without root re-signature, but committee/token
availability is still required; it does not turn the admission proof into an all-root guarantee.
The lifecycle overflow horizon includes the fixed 14-day preparation interval.

Engine settlement MUST require the immutable exact Core. Vault and AssetRegistry settlement MUST
require the Engine snapshotted on the escrow/lock. Revoking or granting nominal SETTLER_ROLE or
ATOM_CORE_ROLE MUST neither block the correct caller nor admit an incorrect caller. Those role
constants confer no settlement authority. New deposits/reservations/delegation consumption retain
their existing admission roles. Activation checks admission roles and immutable backlinks; it
MUST NOT require the ineffective settlement roles.

## 21. Optional provenance metadata

The canonical Atom key is `keccak256(abi.encode(uint256 chainId, address Core, bytes32 atomId))`.
A receipt token ID alone MUST NOT identify an Atom across chains or Core deployments.
`objectRef` remains the Core-signed stable commercial reference across document revisions.

An immutable-Core `ATPMetadataRegistry` accepts publication only from a finalized Atom's root
Buyer or root Seller. Publications use independent `(atomKey, publisher)` namespaces; neither
root can overwrite the other. Each append checks expected previous revision, retains every old
record, and stores URI, contentDigest, schemaVersion, publisher, revision/timestamp, previous
content digest, Core config/object/asset/decision/finalization fields, RWA binding and parent keys.
`contentDigest` is the metadata digest: Keccak-256 of the exact published bytes before parsing or
reserialization. URI length is 1..2048 bytes; digest and schemaVersion must be nonzero. URI is
opaque untrusted data, not a safe browser destination.

RWA binding explicitly identifies chainId, tokenContract, tokenId and lotRef. An all-zero binding
means absent; tokenId zero is valid. The first nonzero binding is immutable within
`(objectRef, publisher)`, including across later Atoms. Up to 16 distinct, nonzero parentAtomKeys
may express transaction lineage; the current key cannot be its own parent. These links, the RWA
mapping, content and physical/legal claims are publisher assertions, not ATP-verified ownership
or ancestry. No external RWA supply is decremented by this registry or receipt.

Receipt construction may optionally bind a registry with a matching Core backlink. Receipt claim
MUST NOT call metadata or token receivers. Its tokenURI displays snapshot Core facts separately
from a root-Buyer publication reference, labelled `publisherAssertions`; no untrusted URI bytes
are interpolated into JSON. Resolve the exact registry/key/publisher/revision with `metadataAt`
to obtain URI, digest, binding and lineage. Seller publications remain independently queryable.
A registry read reverting at tokenURI falls back to Core facts. Registry/resolver failures MUST
NOT affect settlement or receipt ownership. Clients MUST verify metadata bytes against the
published digest and separate trusted Core/events from publisher assertions.
