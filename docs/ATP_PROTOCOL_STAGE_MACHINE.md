# ATP 2.5.0 Protocol Stage Machine and Timing

**Implementation candidate:** ATP `2.5.0`

**Document role:** derived, source-linked implementation map for review. Normative semantics live
only in [`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md); a conflict is a release
blocker rather than an alternate interpretation.

This document describes the implemented R-A candidate: dispute-only consensus plus an independent
award from the committee accepted in the config/policy. If this derived map, the normative
specification, source or deployed bytecode diverge,
release is blocked until they are reconciled; none silently overrides another.

Its scope is the Registry-admissible 2.5.0 deployment graph. The retained
`1.0.0-DEPRECATED` `ResolutionManager` and `IResolutionManager` artifacts are historical only: the
Registry version gate rejects them and the deployment script does not use them.

The protocol version is `2.5.0` and the EIP-712 wire version is `2.4.0`
([`ATPConstants`](../src/libraries/ATPConstants.sol)). The five coarse Atom states, terminal
outcomes, completion modes, acceptance modes, and the only two public dispute presets are defined in
[`ATPTypes`](../src/types/ATPTypes.sol).

## 1. Roles and terminology

- **Root Buyer** and **Root Seller** are the two commercial principals snapshotted into an Atom.
  They may be EOAs or ERC-1271 wallets.
- **Sinera Approval Authority** is the config-bound contract wallet/adapter that supplies the
  Sinera approval signature for a mixed consensus route.
- **Sinera Execution Authority** is a separate config-bound contract wallet/adapter that must be the
  immediate caller of AtomCore for either mixed consensus route.
- **Case Authority** is a third config-bound contract wallet/adapter. It can attest that a filing
  notice corresponds to an external proceeding; it cannot select settlement economics.
- **Award Authority** is the fourth config-bound contract, with an immutable three-member
  committee and threshold two. It validates an independent award without root re-signature.
- A commercial or international tribunal operates **off-chain**. It is not an on-chain signer role
  and is not the `ArbitrationCaseManager`. External records are represented only by hashes.
- A **relayer/keeper** submits an already-authorized call. Relaying does not grant authority to choose
  a decision.

The four profile authorities must be nonzero, pairwise distinct deployed contracts. A delegated EOA
whose code is the EIP-7702 `0xef0100` designator is not a contract for this purpose. For an
`EITHER_ROOT` Atom, the roots must be distinct from each other, all four authorities and each of
the three committee members. The manager enforces this topology when opening a case
([constructor](../src/resolution/ArbitrationCaseManager.sol),
[case actor validation](../src/resolution/ArbitrationCaseManager.sol)); activation and creation
independently re-check the config-bound profile and non-delegated contract code
([registry activation](../src/config/ProtocolConfigRegistry.sol),
[policy validation](../src/core/IntentValidator.sol)).

`code.length > 0` proves only that an address currently has code; it does not exclude a 7702
designator or prove Sinera ownership, legal identity, or a stable internal signer set. The built-in
award contract fixes its member addresses and threshold, but ERC-1271 member wallet policies can
change. Registry interface checks cannot prove arbitrary configured modules immutable or truthful.
Exact bytecode and wallet control are deployment and monitoring obligations.

## 2. Module and trust-boundary map

`ArbitrationCaseManager` (ACM) is a procedural registry and signature verifier. It has no token,
Vault, AssetRegistry, fee, or settlement interface
([contract boundary](../src/resolution/ArbitrationCaseManager.sol)).

```mermaid
flowchart LR
    U["Roots / payer / delegates"] -->|"create, accept, revise, complete, open"| C["AtomCore"]
    S["Exact root / Sinera signature pair"] -->|"time-eligible consensus package"| C
    W["Any award relayer"] -->|"signed award at or after Tn + 14 days"| C
    K["Keeper"] --> T["TimeExecutor"]
    T -->|"executeTimeout"| C

    G["Governance"] --> R["ProtocolConfigRegistry"]
    R -->|"active config + immutable module/profile binding"| C
    C --> V["IntentValidator"]
    C --> D["DelegationManager"]

    C -->|"deposit / reserve"| E["EscrowVault + AssetRegistry"]
    C -->|"open case / consume package"| A["ArbitrationCaseManager"]
    U -->|"filing notices"| A
    CA["Case Authority"] -->|"attest filing"| A
    A -->|"verify independent award"| AA["Immutable 2-of-3 Award Authority"]

    C -->|"terminal decision only"| SE["SettlementEngine"]
    SE -->|"party payouts / fee claims"| EV["EscrowVault"]
    SE -->|"atomic asset disposition"| AR["AssetRegistry"]

    RC["ATPReceipt"] -->|"read FINAL projection on claim"| C
```

| Module | What it may decide/write | What it cannot do |
|---|---|---|
| `AtomCore` | canonical Atom state, terminal outcome, route, finalizer, deadlines | discretionary admin settlement |
| `IntentValidator` | stateless intent/policy/signature validation and Core/case receipt projection | hold funds or write lifecycle |
| `ProtocolConfigRegistry` | append-only config status and the one current active config | rewrite a live Atom's snapshot |
| `DelegationManager` | bounded root-created sessions and monotonic consumption | open or resolve a dispute |
| `ArbitrationCaseManager` | case phase, filings, trace, consensus/award verification and consumption | custody or unsigned economics |
| `ArbitrationAwardAuthority` | check exactly two distinct committed member signatures | admin override, member rotation, case consumption or custody |
| `SettlementEngine` | validate and execute Core-selected economics exactly once | originate an outcome |
| `EscrowVault` | escrow accounting, exact party payouts, fee claims and their independent payment | choose recipients or outcome |
| `AssetRegistry` | inventory reservation and conserved disposition | choose a dispute decision |
| `TimeExecutor` | permissionless adapter/batch around Core timeout calls | bypass a deadline or choose economics |
| `ATPReceipt` | optional post-final soulbound projection | participate in settlement |

Config activation checks module version, exact Core/module backlinks, required roles, and the ACM's
authority profile before a config can become active
([activation checks](../src/config/ProtocolConfigRegistry.sol),
[binding checks](../src/config/ProtocolConfigRegistry.sol)).

## 3. Canonical Atom lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING_ACCEPTANCE: create / AcceptanceMode.SELLER
    [*] --> ACTIVE: create / AcceptanceMode.NONE

    PENDING_ACCEPTANCE --> ACTIVE: Seller accepts original
    PENDING_ACCEPTANCE --> PENDING_REACCEPTANCE: Seller proposes revision
    PENDING_ACCEPTANCE --> FINALIZED: either root cancels / CANCELLED
    PENDING_ACCEPTANCE --> FINALIZED: acceptance timeout / EXPIRED

    PENDING_REACCEPTANCE --> ACTIVE: Buyer accepts revision
    PENDING_REACCEPTANCE --> FINALIZED: either root cancels / CANCELLED
    PENDING_REACCEPTANCE --> FINALIZED: reacceptance timeout / EXPIRED

    ACTIVE --> FINALIZED: Buyer completion / RELEASE
    ACTIVE --> FINALIZED: challenge timeout / RELEASE
    ACTIVE --> DISPUTED: exact root opens EITHER_ROOT

    state DISPUTED {
        [*] --> NEGOTIATION
        NEGOTIATION --> ARBITRATION: explicit advance at/after negotiation deadline
    }

    DISPUTED --> FINALIZED: eligible consensus or award / RELEASE, REFUND, or SPLIT
    FINALIZED --> FINALIZED
```

Important closure rules:

1. `FINALIZED` is absorbing.
2. Consensus and award entrypoints first require the Atom to be `DISPUTED`
   ([`finalizeDisputeByConsensus` and `finalizeDisputeByAward`](../src/core/AtomCore.sol)).
3. `DISABLED` can never enter `DISPUTED`. After activation it exits only through Buyer completion
   when allowed, or the ordinary `ACTIVE` timeout release.
4. `EITHER_ROOT` permits exactly one root to open; Buyer+Seller do not need to co-sign the opening.
5. No disputed timeout constructs a refund, release, or split. Only the final `ARBITRATION` stage
   has no further time transition.

The terminal route enum preserves how finality occurred, including root versus delegated Buyer
completion, the three consensus routes and independent award route 9
([`FinalizationRoute`](../src/interfaces/IAtomCore.sol)).

| Pre-state/path | Terminal outcome | Seller share |
|---|---:|---:|
| Buyer completion | `RELEASE` | 10,000 BPS |
| still `ACTIVE` at `challengeDeadline` | `RELEASE` | 10,000 BPS |
| either root cancels while pending | `CANCELLED` | 0 BPS |
| pending acceptance/reacceptance expires | `EXPIRED` | 0 BPS |
| eligible disputed consensus or award | `RELEASE`, `REFUND`, or `SPLIT` | respectively 10,000, 0, or 1..9,999 BPS |

## 4. Creation, acceptance, and revision

### 4.1 Creation authorization

Both creation paths require:

- `msg.sender == intent.payer`;
- `refundBeneficiary == rootBuyer`;
- a nonexpired intent;
- exact signed policy hashes and the current canonical fee snapshot (SIN/150 or enabled supported
  stablecoin/250);
- for `quantity > 0`, `assetId == assetIdFor(rootSeller, objectRef)` under the config's
  AssetRegistry; `quantity == 0` requires the zero asset policy instead;
- `configId` equal to the registry's current `ACTIVE` config; and
- an unused Atom ID derived from chain ID, AtomCore, authorizing Buyer root, and salt.

See common validation in
[`IntentValidator._validateCommon`](../src/core/IntentValidator.sol) and the config lookup in
[`AtomCore._creationContext`](../src/core/AtomCore.sol).

For direct creation, the Buyer supplies an EIP-712/ERC-1271 signature unless the payer is the exact
root Buyer and intentionally uses the empty-signature direct-call shortcut. Delegated creation
replaces Buyer intent-signature authority with an exact active session consumed by AtomCore.

Acceptance mode determines Seller consent:

| `AcceptanceMode` | Seller authority at creation | Initial state |
|---|---|---|
| `NONE` | exact Seller EIP-712/ERC-1271 signature required | `ACTIVE` immediately |
| `SELLER` | no Seller intent signature; Seller must act before acceptance deadline | `PENDING_ACCEPTANCE` |

For `EITHER_ROOT`, each root with runtime code must also supply a valid, separate ACM-context
eligibility proof before funding or delegated budget consumption. This proof does not replace
the Seller consent described above; construction/counterfactual addresses and later wallet policy
remain limitations described in Section 15.

Creation always deposits the escrow. A nonzero asset quantity is reserved immediately for
`AcceptanceMode.NONE`, or only when later acceptance/reacceptance activates the Atom
([creation commit](../src/core/AtomCore.sol)).

### 4.2 Original acceptance

While `PENDING_ACCEPTANCE` and strictly before `acceptanceDeadline`:

- exact root Seller or an authorized Seller delegate may accept the original terms;
- exact root Seller or an authorized Seller delegate may propose one revision; or
- either exact root may cancel.

Acceptance reserves any asset and sets `ACTIVE` deadlines from the acceptance transaction timestamp
([original acceptance](../src/core/AtomCore.sol)).

### 4.3 Revision

Only a Seller action from `PENDING_ACCEPTANCE` can propose a revision. The revision replaces:

- `completionMode`;
- `executionDuration`; and
- `challengeWindow`.

`challengeWindow` must remain positive. A direct proposal must have
`proposalDeadline > block.timestamp`. Its effective Buyer deadline is:

```text
reacceptanceDeadline =
    min(proposalTimestamp + original reacceptanceWindow, proposalDeadline)
```

A delegated proposal additionally requires `proposalDeadline` to cover the entire snapshotted
reacceptance window. Once proposed, original acceptance is no longer available: the exact root Buyer
or an authorized Buyer delegate must accept the revision, either root may cancel, or anyone may
execute expiry
([proposal and acceptance](../src/core/AtomCore.sol)).

Revision acceptance reserves any asset and computes `ACTIVE` deadlines from the reacceptance
transaction timestamp, using the revised execution/challenge values.

## 5. `ACTIVE` behavior and public dispute presets

### 5.1 Completion modes

| `CompletionMode` | Root Buyer completion | Buyer delegate completion | Timeout release |
|---|---:|---:|---:|
| `ROOT_ONLY` | yes | no | yes |
| `ROOT_OR_DELEGATE` | yes | yes, with exact session | yes |
| `TIMEOUT_ONLY` | no | no | yes |

Buyer completion is valid at every timestamp strictly before `challengeDeadline`; it is not delayed
until `executionDeadline`
([root/delegate completion](../src/core/AtomCore.sol)).

### 5.2 Resolution-policy presets

Only these public presets are valid
([resolution-policy validation](../src/core/IntentValidator.sol)):

| Preset | Required policy fields | Dispute opening |
|---|---|---|
| `DISABLED` | `authorityProfileHash = 0`, `arbitrationAgreementHash = 0`, `negotiationWindow = 0` | impossible |
| `EITHER_ROOT` | config-exact nonzero profile hash, nonzero agreement hash, positive negotiation window | either exact root, once `executionDeadline <= now < challengeDeadline` |

`UNSET` is only a fail-closed enum sentinel and cannot be signed into a valid Atom.

Opening is root-only and cannot be delegated. AtomCore changes to `DISPUTED` and ACM opens its unique
case in the same transaction; any manager failure rolls the Core write back
([`openDispute`](../src/core/AtomCore.sol),
[`openCase`](../src/resolution/ArbitrationCaseManager.sol)).

### 5.3 Zero execution duration and the completion/open race

`executionDuration == 0` is valid. On activation:

```text
executionDeadline = activationTimestamp
challengeDeadline = executionDeadline + challengeWindow
```

Because `challengeWindow > 0`, the Atom still has a nonempty challenge interval. Under
`EITHER_ROOT`, a root may open immediately after activation, including another transaction with the
same block timestamp. Buyer completion is also eligible. The first successfully ordered transaction
changes the state; the other then fails its `ACTIVE` precondition. The same race exists throughout
`[executionDeadline, challengeDeadline)`
([deadline construction](../src/core/AtomCore.sol)).

## 6. Two live dispute phases

```mermaid
stateDiagram-v2
    [*] --> NEGOTIATION: exact root opens
    NEGOTIATION --> ARBITRATION: anyone advances at or after Tn
    NEGOTIATION --> CONSUMED: Buyer+Seller at any time or mixed only before Tn
    ARBITRATION --> CONSUMED: Buyer+Seller or eligible independent award
```

### 6.1 Negotiation and fixed deadlines

The ACM stores `negotiationDeadline = openedAt + negotiationWindow` and
`awardEligibleAt = negotiationDeadline + 14 days`. Core remains DISPUTED during both live phases.
Anyone may advance at or after Tn. A late caller does not reset the preparation interval. There is no
FILING enum, no third live stage, no filing/attestation gate for entering ARBITRATION, and no
automatic transaction merely because a deadline passes.

### 6.2 Filing inside ARBITRATION

Each exact root may submit one immutable nonzero filing hash in stored ARBITRATION, including
after `awardEligibleAt`; that milestone is not a filing cutoff. The exact Case Authority may
attest one recorded hash with a proceeding hash. Attestation is metadata, does not change phase,
and does not prevent the other root filing later. It cannot choose economics or reset time.

### 6.3 Final-stage authority and indefinite waiting

R-A closes both mixed Sinera/root routes at Tn, even if the stored phase has not advanced.
Buyer+Seller remains available at 5% until the first successful finalization. The independent
award becomes executable at `Tn + 14 days`, requires exactly two distinct committed committee
signatures and charges 15%. During the preparation interval only Buyer+Seller may finalize.

`finalizeDisputeByAward` is permissionlessly relayable. The committee authority was committed in
the profile accepted with the transaction; neither root signs again. An eligible valid award
auto-advances stale NEGOTIATION storage and consumes the case in one atomic transaction. Missing
filing, attestation or a prior advance transaction cannot veto it. ARBITRATION still has no
automatic terminal timeout: absent a usable Buyer+Seller package or award quorum, or with failing
settlement dependencies, it can remain open indefinitely.

Source: [ACM](../src/resolution/ArbitrationCaseManager.sol) and
[case interface](../src/interfaces/IArbitrationCaseManager.sol).

### 6.4 Ordered case trace

Every committed case event appends one typed hash-chain step: case open, negotiation expiry,
Buyer filing, Seller filing, filing attestation, consensus consumption or award consumption.
An award that auto-advances the case appends negotiation expiry then award consumption.
The first step's root is
also the immutable `caseGenesisHash`. Later signatures bind that genesis while Receipt stores the
final trace sequence/root
([trace append](../src/resolution/ArbitrationCaseManager.sol)).

The trace is a commitment to ordered events, not storage for plaintext filings, confidential
evidence, or legal records.

## 7. Disputed consensus and independent awards

Consensus is accepted only while the Atom is `DISPUTED` and the ACM phase is one of
`NEGOTIATION` or `ARBITRATION`
([live-phase predicate](../src/resolution/ArbitrationCaseManager.sol)).

### 7.1 Signer and submitter matrix

| `ConsensusRoute` | Exact two signatures | Required immediate AtomCore caller | `DecisionSource` / final route |
|---|---|---|---|
| `BUYER_SELLER` | root Buyer + root Seller | any nonzero relayer, including either signer | `BUYER_SELLER` / `DISPUTE_BUYER_SELLER` |
| `SINERA_BUYER` (only `now < Tn`) | Sinera Approval + root Buyer | exact Sinera Execution Authority | `SINERA_BUYER` / `DISPUTE_SINERA_BUYER` |
| `SINERA_SELLER` (only `now < Tn`) | Sinera Approval + root Seller | exact Sinera Execution Authority | `SINERA_SELLER` / `DISPUTE_SINERA_SELLER` |

No singleton, duplicate signer, substituted root, Case Authority, Sinera Execution signature, or
non-enumerated pair is accepted. Signer order is flexible but the stored pair is normalized. The
coalition checks use `SignatureChecker.isValidSignatureNow`, supporting ECDSA EOAs and ERC-1271
wallets
([signature validation](../src/resolution/ArbitrationCaseManager.sol)).

For a mixed route, Core forwards its actual immediate caller after read-only decision preflight.
ACM checks that caller against exact Sinera Execution before signature callbacks and consumption
([Core caller forwarding](../src/core/AtomCore.sol),
[ACM caller gate](../src/resolution/ArbitrationCaseManager.sol)).

An off-chain institution receives no vote from its name or status. The separate independent-award
path uses the exact three committee addresses committed by the accepted authority profile.

### 7.2 Signed package

The EIP-712 digest binds:

| Case identity/snapshot | Proposed result | Context/lifetime |
|---|---|---|
| `atomId`, `configId`, `caseNonce`, `caseGenesisHash` | `route`, full `decisionHash` | `evidenceHash`, `contextHash`, `validUntil` |
| `authoritySetHash`, `resolutionPolicyHash` | outcome, BPS and all asset quantities through `decisionHash` | EIP-712 chain ID and ACM verifying contract |

Both evidence and context hashes must be nonzero. The package is valid only while
`block.timestamp < validUntil`
([digest construction](../src/resolution/ArbitrationCaseManager.sol)).

For an EOA, this is a bearer authorization until expiry within the route's permitted interval:
mixed routes close at Tn even if their signatures remain unexpired. There is no cancellation nonce
or maximum protocol TTL in v2.4. Conflicting valid packages race; the first successful
transaction moves ACM to `CONSUMED` and Core to `FINALIZED`, making every later package fail.
ERC-1271 validity can change under the wallet's own policy.

### 7.3 Permitted economics and split precision

Only these disputed outcomes are valid
([decision-shape check](../src/resolution/ArbitrationCaseManager.sol)):

- `RELEASE`: `sellerShareBps = 10_000`;
- `REFUND`: `sellerShareBps = 0`; or
- `SPLIT`: any integer `sellerShareBps` from 1 through 9,999.

Therefore a signed split can allocate the Seller **0.01% through 99.99%** in 0.01% increments; the
Buyer receives the monetary remainder. There is no automatic or default split.

For disputed money, Core's committed finalization route selects `r = 500` BPS for
`DISPUTE_BUYER_SELLER` or `r = 1500` BPS for either `DISPUTE_SINERA_*` route or independent award:

```text
sellerGross   = floor(escrowAmount * sellerShareBps / 10_000)
buyerGross    = escrowAmount - sellerGross
heldDisputeFee = floor(escrowAmount * r / 10_000)
sellerFee     = floor(sellerGross * r / 10_000)
buyerFee      = heldDisputeFee - sellerFee
sellerOut     = sellerGross - sellerFee
buyerOut      = buyerGross - buyerFee
companyFee    = 0
ecosystemFee  = 0
```

The held fee becomes a separate Vault claim payable only to `disputeFeeTreasury`. Both
rates and the holding destination are bound by the signed, immutable `FeeSnapshot`. Buyer bears
any one-unit fee remainder. A disputed full refund still pays the route's fee. Buyer+Seller
uses 5% in every live case phase; no clock or phase transition changes it. The complete normative
rules and custody boundary are in specification Sections 10.2 and 19.

For an asset lock, the signed `entitledToBuyer + consumedForBuyer + unlockedToSeller + burned` must
equal the exact locked quantity. A valid disputed decision may differ from the ordinary
`AssetPolicy.releaseDisposition` because all quantities are signed and separately preflighted
([decision preflight](../src/settlement/SettlementEngine.sol),
[settlement calculations](../src/settlement/SettlementEngine.sol)).

### 7.4 Atomic consume and settlement

A successful dispute transaction is indivisible:

1. Core checks `DISPUTED` and decision validity, then forwards its actual immediate caller.
2. ACM verifies the live case, route timing, exact coalition or award quorum and expiry, then writes `CONSUMED`.
3. Core immediately writes all terminal fields and decrements its config Atom counter.
4. Core forwards its committed terminal route; the snapshotted SettlementEngine marks settlement,
   pays party outputs and creates independent fee claims through the Vault, and applies the exact
   asset disposition.
5. Core emits the finalization event.

No external call occurs between ACM consumption returning and Core terminal effects. Any signature
callback failure, token failure, payout failure, asset failure, or other revert within this
finalization transaction rolls every write, counter, and transfer in that transaction back. The
package remains retryable if still valid
([Core finalization](../src/core/AtomCore.sol),
[engine settlement](../src/settlement/SettlementEngine.sol)).

A subsequent fee-claim payment is a separate operation. Its failure preserves the committed
finalization and rolls back only that claim's attempted payment and accounting changes.

Receipt minting is deliberately absent from this transaction.

### 7.5 Independent award API and proof

Core accepts `finalizeDisputeByAward(atomId, decision, evidenceHash, contextHash, validUntil,
authorityProof)`. The digest helper is ACM's `hashAwardApproval(atomId, decisionHash, evidenceHash,
contextHash, validUntil)`, using the exact `DisputeAward` type in specification Section 9.5 and
ATP/2.4.0/current-chain/exact-ACM domain. It binds immutable Core, case genesis/nonce, config,
profile/committee, authority set, policy, complete decision, context/evidence and strict expiry.
`decision.resolutionId` is the signed nonzero award ID.

The proof is canonical `abi.encode(SignerSignature first, SignerSignature second)`: exactly two
different member addresses, each with a valid signature on that same digest. Pair order may vary;
duplicate/outsider/malformed/trailing proofs fail. The caller contributes no implicit signature.
ERC-1271 members see the award authority as the immediate validation caller. No partial approval
is stored and the award authority has no admin, rotation or custody selector.

The resulting source is `ARBITRATION_AWARD = 4`; Core route is `DISPUTE_ARBITRATION_AWARD = 9`.
CaseSummary appends `awardAuthority`, `awardCommitteeHash` and `awardProofHash`. For awards the
consensus signer fields remain zero, while the proof hash commits the submitted member proof.
There is no root veto, pending award, review/stay or priority reservation. The first valid onchain
finalization wins, including Buyer+Seller settlement while an award exists only offchain.

## 8. Exact time and transaction-order boundaries

EVM timestamps are integer seconds but need not advance by exactly one between blocks. In the tables,
`T-1` means any last representable timestamp before `T`, and `T+1` means any later timestamp.
Where an action has a paired timeout/transition boundary, it uses `now < T` and the paired
timeout/transition becomes callable at `now >= T`
([deadline helpers](../src/core/AtomCore.sol)). Intent/signature expiry and the `awardEligibleAt`
milestone do not create a transition. Time passing alone never executes a transaction.

### 8.1 Intent creation

Let `I = intentDeadline`.

| Boundary | `I-1` | `I` | `I+1` |
|---|---|---|---|
| direct or delegated creation | allowed if every other check passes | reverts `IntentExpired` | reverts `IntentExpired` |

There is no grace block and no keeper transition for an unconsumed signed intent.

### 8.2 Seller acceptance

For `AcceptanceMode.SELLER`, let
`A = creationTimestamp + acceptanceWindow`. Both acceptance and reacceptance windows must be
positive for this mode
([time-policy validation](../src/core/IntentValidator.sol)).

| Boundary | `A-1` | `A` | `A+1` |
|---|---|---|---|
| Seller accept original | allowed | closed | closed |
| Seller propose revision | allowed, subject to proposal deadline | closed | closed |
| either root cancel pending | allowed | closed | closed |
| permissionless timeout | not due | `EXPIRED` | `EXPIRED` if still pending |

### 8.3 Revision proposal and Buyer reacceptance

Let `P = proposalDeadline`. A proposal call itself requires `now < P`:

| Proposal boundary | `P-1` | `P` | `P+1` |
|---|---|---|---|
| propose revision | allowed if still before `A` | closed | closed |

After a successful proposal at `tP`, let
`R = min(tP + reacceptanceWindow, P)`.

| Reacceptance boundary | `R-1` | `R` | `R+1` |
|---|---|---|---|
| Buyer accept revision | allowed | closed | closed |
| either root cancel | allowed | closed | closed |
| permissionless timeout | not due | `EXPIRED` | `EXPIRED` if still pending |

### 8.4 `ACTIVE` execution and challenge

Let `tA` be activation, `E = tA + executionDuration`, and
`C = E + challengeWindow`. `challengeWindow > 0`.

Execution boundary:

| Action | `E-1` | `E` | `E+1` while `< C` |
|---|---|---|---|
| Buyer completion when mode permits | allowed | allowed | allowed |
| exact root opens `EITHER_ROOT` dispute | too early | allowed | allowed |
| `ACTIVE` timeout | too early | too early unless `E == C`, which positive challenge forbids | too early while `< C` |

Challenge boundary:

| Action | `C-1` | `C` | `C+1` |
|---|---|---|---|
| Buyer completion | allowed | closed | closed |
| exact root opens `EITHER_ROOT` dispute | allowed | closed | closed |
| permissionless `ACTIVE` timeout | not due | `RELEASE` | `RELEASE` if still active |

For `executionDuration = 0`, `E == tA`: the `E-1` row is outside that Atom's active lifetime and
opening is immediately eligible at activation time. Positive challenge time still makes `C > E`.

### 8.5 Disputed timing boundaries

| Action | `now < Tn` | `Tn <= now < Tn + 14 days` | `now >= Tn + 14 days` |
|---|---|---|---|
| advanceCase | reverts | moves NEGOTIATION to ARBITRATION once | same; never resets deadlines |
| Buyer+Seller | available | available in either stored live phase | available until finality |
| mixed Sinera/root | available with exact caller/signatures | closed even if storage is NEGOTIATION | closed |
| independent award | unavailable | unavailable | quorum required; auto-advances stale phase |
| submit/attest filing | unavailable | only in stored ARBITRATION | only in stored ARBITRATION; no cutoff |

At `awardEligibleAt = Tn + 14 days`, a valid signed award becomes executable without a third live
phase. Passage of time alone writes nothing. A repeated advance reverts. No timeout invents a
filing, proceeding or award, and metadata activity does not reset either deadline.

### 8.6 Consensus and award signature expiry

Let `V = validUntil`.

| Boundary | `V-1` | `V` | `V+1` |
|---|---|---|---|
| exact consensus/award package | valid if route time and all other checks pass | reverts `SignatureExpired` | reverts `SignatureExpired` |

The contract does not impose a global maximum TTL.

### 8.7 Delegation lifetime and accounting periods

For `UNTIL_TIMESTAMP`, session creation requires `validUntil > creation time`. Let
`Vd = validUntil`:

| Boundary | `Vd-1` | `Vd` | `Vd+1` |
|---|---|---|---|
| delegated action | session can be active | inactive | inactive |

For a session created at `tS` with `periodSeconds = P`:

```text
periodIndex(now) = floor((now - tS) / P)
period k          = [tS + kP, tS + (k + 1)P)
```

At `tS + (k+1)P - 1`, spending is charged to period `k`. At the exact boundary it is charged to
period `k+1` with a fresh per-period counter. Lifetime spending does not reset
([period accounting](../src/delegation/DelegationManager.sol)).

`ONE_SHOT` becomes inactive immediately after its first successful delegated action, including a
zero-spend acceptance/completion action. `NO_EXPIRY` has no timestamp cutoff but is accepted only
with nonzero per-Atom/per-period bounds, a positive period, and bounded commercial scope
([lifetime validation](../src/delegation/DelegationManager.sol),
[activity predicate](../src/delegation/DelegationManager.sol)).

Delegated time bounds can explicitly permit `executionDuration = 0` when
`minExecutionDuration = 0` and the supplied duration does not exceed the maximum.

### 8.8 Config activation and drain

Config lifecycle is transaction-ordered, not timestamp-scheduled:

```text
NONE --register--> SETTLE_ONLY --activate--> ACTIVE
ACTIVE --activate another config--> SETTLE_ONLY
SETTLE_ONLY --all four counters are zero--> RETIRED
```

| Transaction boundary | Before | Boundary transaction | After |
|---|---|---|---|
| activation | prior config accepts new creation | governance activates next config; prior becomes `SETTLE_ONLY` | creation accepts only the new active ID |
| drain | any Atom/escrow/lock/unpaid-fee-claim counter nonzero; retirement reverts | terminal settlement decrements Atom/escrow/lock counters and creates nonzero fee claims; successful claim payments decrement the claim counter | retirement may succeed once all four counters read zero |

There is no activation timelock, retirement delay, or batch migration. Activation requires every
profile authority to be a deployed contract whose code is not the EIP-7702 `0xef0100` designator;
creation repeats the check from the ACM readback. Existing Atoms continue to use every module and
authority profile snapshotted by their old config. Retirement checks the four independent counters
([register/activate](../src/config/ProtocolConfigRegistry.sol),
[retirement](../src/config/ProtocolConfigRegistry.sol)).

### 8.9 Receipt claim

Receipt claim has no wall-clock deadline. Its boundary is EVM call order:

| Order boundary | Pre-final Core state | Terminal Core call | Following call after Core returns |
|---|---|---|---|
| `claim(atomId)` | reverts `AtomNotFinalized` | the protocol settlement path never calls Receipt | any caller may claim exactly once, later in the same outer transaction or in any later transaction |

The token is minted to the immutable root Buyer, not the claimer. It is permanently locked and
cannot be transferred or burned
([`claim`](../src/receipt/ATPReceipt.sol),
[soulbound update guard](../src/receipt/ATPReceipt.sol)).

### 8.10 Creation pause and fee-token admission

These controls also have no scheduled time transition:

- pausing affects only the two creation selectors; pending, active, disputed, timeout, settlement,
  filing, and Receipt exits remain callable;
- a fee-token enable/disable affects future creation only; every existing Atom retains its exact
  fee snapshot, including both dispute rates and the holding wallet. No fee rate changes with
  elapsed time or case phase.

See [creation pause](../src/core/AtomCore.sol) and
[fee snapshot admission](../src/settlement/SettlementFeePolicy.sol).

## 9. Exact lifecycle/case caller matrix

“Exact root” below means the immutable root address, not an arbitrary delegate. All state and
deadline preconditions still apply.

| Entry/action | Immediate caller | Additional authorization/effect |
|---|---|---|
| direct create and escrow | exact payer | Buyer intent signature unless exact Buyer direct shortcut; Seller intent signature for `AcceptanceMode.NONE`; separate eligibility proofs for `EITHER_ROOT` roots with runtime code |
| delegated create and escrow | exact payer and session delegate | active Buyer-root session; Seller intent signature for `AcceptanceMode.NONE`; separate eligibility proofs for `EITHER_ROOT` roots with runtime code |
| accept original | exact root Seller | none |
| accept original with session | exact Seller delegate | exact active Seller-root session consumed by Core |
| propose revision | exact root Seller | none |
| propose revision with session | exact Seller delegate | exact active Seller-root session and full reacceptance coverage |
| accept revision | exact root Buyer | none |
| accept revision with session | exact Buyer delegate | exact active Buyer-root session consumed by Core |
| cancel pending | exact root Buyer or exact root Seller | never delegated |
| confirm completion | exact root Buyer | mode cannot be `TIMEOUT_ONLY` |
| confirm completion with session | exact Buyer delegate | mode must be `ROOT_OR_DELEGATE` |
| open dispute | exact root Buyer or exact root Seller | `EITHER_ROOT` only; never delegated |
| Buyer+Seller consensus | any nonzero relayer | exact signatures from both roots |
| Sinera Approval+Buyer consensus | exact Sinera Execution Authority | exact Sinera Approval + root Buyer signatures, `now < Tn` |
| Sinera Approval+Seller consensus | exact Sinera Execution Authority | exact Sinera Approval + root Seller signatures, `now < Tn` |
| independent award | anyone | exactly two committed member signatures, `now >= Tn + 14 days`, valid decision/expiry |
| execute Core timeout directly | anyone | Core applies the exact state/deadline transition |
| execute via `TimeExecutor` | anyone/keeper calls adapter | Core sees `TimeExecutor` as immediate caller |
| advance ACM case directly | anyone | only `NEGOTIATION -> ARBITRATION` at/after deadline |
| submit filing notice | exact root Buyer or exact root Seller | one immutable hash per root, `ARBITRATION` only |
| attest filing | exact Case Authority | known root filing, `ARBITRATION` only |
| claim Receipt | anyone | mints once to root Buyer after finality |
| claim fee | anyone | pays one existing, unpaid fee leg to its fixed snapshotted recipient; cannot redirect it |
| create/revoke one delegation session | exact declared root | root controls its own session |
| revoke all root sessions | exact root | increments root epoch |
| validate/consume delegation | exact AtomCore holding `CONSUMER_ROLE` | supplied actor must equal session delegate |
| register/activate/retire config | `GOVERNANCE_ROLE` | append-only status rules and binding/drain checks |
| pause creation | `PAUSER_ROLE` or `GOVERNANCE_ROLE` | creation only |
| unpause creation | `GOVERNANCE_ROLE` | creation only |
| settle money/assets | exact AtomCore through snapshotted SettlementEngine | no public human/authority outcome selector |

The five delegated action bits are only Buyer create, Seller original acceptance, Seller revision,
Buyer reacceptance, and Buyer completion
([delegated action set](../src/delegation/DelegationManager.sol)). Dispute opening, consensus,
filing, attestation and award-signing authority cannot be acquired through delegation. A delegate
may relay an already-authorized award only under the same permissionless rule as any outsider.

## 10. `TimeExecutor` attribution

`TimeExecutor.execute` bubbles a failed Core call; `executeBatch` catches each item independently.
A successful pending/`ACTIVE` timeout returns `finalized = true`. A successful disputed
`NEGOTIATION -> ARBITRATION` advance returns `success = true, finalized = false`
([single and batch execution](../src/automation/TimeExecutor.sol)).

`AtomCore.finalizedBy` always records the immediate caller of the terminal Core entrypoint:

- a direct keeper address when it calls Core directly; or
- the `TimeExecutor` contract when a keeper uses the adapter.

The external keeper remains attributable through
`TimeExecutor.TimeoutExecutionResult.caller`. The protocol does not use `tx.origin`. Receipt
preserves Core's immediate-caller semantics
([`ReceiptData.finalizedBy`](../src/interfaces/IAtomCore.sol)).

## 11. Settlement, custody, and conservation

Escrow is deposited at creation and remains in the snapshotted Vault through every nonterminal
stage. ACM cannot move it.

On finality, SettlementEngine:

1. verifies exact Core authority, config, escrow, roots, outcome, route compatibility and fee snapshot;
2. calculates Buyer/Seller outputs and treasury fee obligations using Core's committed route;
3. requires signed asset quantities to equal the lock;
4. marks the Atom settled;
5. directs exact Buyer/Seller transfers and creates independent fee claims in the Vault; and
6. settles the asset lock when one exists.

Escrow-token conservation is:

```text
buyerOut + sellerOut + companyFee + ecosystemFee + heldDisputeFee = escrowAmount
```

An ordinary non-dispute completion uses the default 150 BPS for SIN escrow or 250 BPS for
stablecoin escrow. A Seller-root election on an eligible USDT/USDC Atom can authorize a separate
SIN debit. At confirmation or ordinary timeout, settlement evaluates the election cap and expiry,
authorized pair rate and expiry, and available SIN and spending authority. Success transfers the
full stablecoin escrow to the Seller, funds two SIN fee legs, and leaves the escrow fee legs zero.
The separate SIN debit equals the two SIN claims; each amount is in SIN base units. An unusable
election, quote or funding routes to the default stablecoin deduction. A custody or conservation
failure rolls back settlement. Once the SIN branch is selected, such a failure is not converted to the
stablecoin deduction in the same settlement. The protocol specification gives the exact calculation,
rounding and the fallback and rollback classes.

On EVM, the Seller elects on the snapshotted SettlementEngine, approves that Engine for SIN, and
uses the same release entry points as other Atoms. The FeePolicy identifies the publisher and
rate per stablecoin. On Solana, SPL approval goes to the Seller's canonical debit delegate PDA.
Each election binds its own source, cap and expiry. An elected ordinary release supplies its canonical bound accounts
to the dedicated completion or timeout instruction so the program can attempt or skip SIN
collection. Its fallback can settle without a fresh Seller signature. On Solana, after the Atom is
Finalized and both SIN claim legs are paid, the Seller root may call `close_sin_fee` to close the
election and SIN vault and sweep any residual vault balance to its own SIN account. It is not a
stage transition: it changes no Atom stage, escrow or claim counter, and a closed election cannot be
recreated.

Non-dispute cancellation and expiry charge no fee. A disputed release is still a dispute route.
Every dispute route creates only an escrow-token dispute claim and uses the formula in Section 7.3.

The Vault creates a fee liability and emits `FeeClaimCreated` for each nonzero fee kind. Anyone
may later `claimFee(atomId, kind)` to its fixed recipient. Successful payment emits `FeeClaimPaid`
and, for a dispute leg, `DisputeFeeHeld`. Failure of a subsequent fee payment affects only that
claim, not committed Atom finality or party payouts. Claims remain in `totalAccounted`, `totalFeeClaims` and config
drain accounting until paid. Emergency withdrawal cannot sweep these obligations. External fee
wallet retention and onward distribution remain outside ATP.

Asset conservation is:

```text
available + locked + entitled + consumed + burned = totalMinted
```

The first equation is enforced by settlement construction
([`SettlementEngine.settle`](../src/settlement/SettlementEngine.sol)); the second is exposed by
[`AssetRegistry.conservationHolds`](../src/asset/AssetRegistry.sol).

Each successful finalization decrements the Core and escrow config counters; a nonzero asset lock
also decrements the lock counter. Each nonzero fee leg increments the unpaid-fee-claim counter.
These changes share one finalization transaction and roll back together. Each successful claim
payment later decrements the claim counter; finalizing every Atom alone does not complete config drain.

## 12. FINAL Receipt projection

`ATPReceipt` is optional and permissionlessly claimable after finality. Its canonical record contains
([`ReceiptRecord`](../src/receipt/ATPReceipt.sol)):

- Atom/config IDs, both roots, object/asset IDs, and original quantity;
- `openingMode`, whether a dispute opened, and the exact opener;
- exact `FinalizationRoute` and `finalizedBy`, distinguishing root and delegated completion;
- terminal outcome, Seller BPS, canonical decision hash, and resolution ID;
- evidence hash for a disputed consensus or award;
- finalization timestamp; and
- case nonce plus ordered case-trace sequence/root for a disputed Atom.

For a non-dispute route, case/evidence/trace fields must remain canonical zero. For a dispute route,
Core delegates case projection to immutable stateless `IntentValidator.projectDisputeReceipt`.
The helper checks the ACM-to-Core backlink, Atom/config/roots/opener and, after finality, consumed
source/route, decision hash, submitter and consumption timestamp before returning a valid projection
([Core receipt projection](../src/core/AtomCore.sol),
[Receipt validation](../src/receipt/ATPReceipt.sol)).

`ReceiptData` stays 22 static ABI words; only the route enum appends award value 9. Award authority,
committee and proof commitments are retrieved from the expanded CaseSummary and ACM events.
The helper receives a compact ten-field Core input and returns only evidence hash, case nonce,
trace sequence and trace root; public ReceiptData and receipt ownership remain unchanged.

The Receipt is a final snapshot plus an ordered trace commitment, not a plaintext array of every
stage event. Full reconstruction uses Core/ACM events and the committed trace. It intentionally does
not store confidential filings, `contextHash`, individual signer addresses, or payout amounts.

Receipt minting uses `_mint` rather than `_safeMint`, so a contract Buyer cannot use an ERC-721
receiver callback to affect already-committed finality.

## 13. Review invariants

These are obligations for tests and formal models, not proof claims:

1. `FINALIZED` and ACM `CONSUMED` are absorbing; every field shared by their terminal projections
   agrees, while each module retains its own canonical fields.
2. Consensus or award success implies the pre-state Atom was `DISPUTED`.
3. No consensus or award route succeeds from `ACTIVE`.
4. `DISABLED` implies no case ever opens.
5. A successful open has an exact root caller and
   `executionDeadline <= now < challengeDeadline`.
6. No singleton or non-enumerated coalition can dispute-finalize.
7. Mixed routes require `now < Tn`, exact signatures and distinct Sinera Execution call.
8. Buyer+Seller remains permissionless-relayable in every live case phase.
9. Filing and phase transitions preserve all custody and economic counters.
10. No disputed timeout, missing filing, or passage of time synthesizes economics.
11. ACM consumption, Core finality, party payouts, fee-claim creation and asset disposition commit
    or revert together.
12. Monetary quantities, including unpaid fee obligations, and asset quantities conserve the
    exact escrow and lock. Core terminal route selects the snapshotted fee; disputes pay no ordinary fee.
13. Every committed case event adds one trace step; auto-advanced awards add transition then consumption; a revert adds none.
14. A valid `EITHER_ROOT` Atom binds the exact four-authority profile/committee and excludes roots from all endpoints/members.
15. `executionDuration == 0` implies `executionDeadline == activationTimestamp`.
16. Paired action/timeout boundaries use `< T` and `>= T` respectively. Intent/signature expiry
    and `awardEligibleAt` alone confer no phase transition or economic authority.
17. Config rotation is prospective and retirement requires all four drain counters to be zero.
18. Delegation never expands into dispute or case authority.
19. Receipt is a post-final projection and cannot influence settlement.
20. Actions on one Atom frame every unrelated Atom except explicit shared module serialization.
21. Independent awards require the fixed 2-of-3 committee, strict expiry and `now >= Tn + 14 days`; no filing, attestation or missing advance can veto an eligible package.

## 14. Verification authority

Test results, evidence freshness, formal linkage, compiler and bytecode provenance, deployment
readback, canary or soak results, independent-review requirements, and the live release verdict are
defined and tracked only in [`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md).
This derived stage map intentionally carries no mutable evidence count or gate status.

## 15. v2.4 admission and provenance additions

Both creation selectors now include two dedicated root-eligibility proof byte arguments.
EITHER_ROOT roots with runtime code must validate the ACM-bound RootEligibility digest before
escrow or delegated consumption. This does not establish future signature cooperation, nor does
code.length classify contracts in construction or counterfactual addresses as deployed contracts.
See specification Section 20 and the v2.4 implementation report for that remaining edge.

Settlement uses immutable Core and snapshotted Engine caller checks; nominal settlement roles
are ineffective. Only deposit/reservation/delegation admission roles remain activation conditions.
Retirement additionally requires zero unpaid fee claims, alongside Atom, escrow and asset-lock
counters. Claims can drain a SETTLE_ONLY configuration without enabling new creation.

ATPMetadataRegistry appends immutable revision records under (canonical atomKey, publisher).
The key binds chainId/Core/atomId. objectRef comes from Core; RWA bindings and parentAtomKeys are
publisher assertions. Buyer and Seller namespaces are separate. Receipt tokenURI exposes snapshot
facts and an optional Buyer publication reference; clients resolve that registry revision for URI,
digest, schema, RWA mapping and lineage. Neither settlement nor claim calls the metadata registry.

Admission also binds a nonzero `quantity` to `AssetRegistry.assetIdFor(rootSeller, objectRef)` under
the config's registry, admits only the two canonical ordinary fee snapshot pairs, and rejects
EIP-7702 delegated authority endpoints at ACM construction, config activation and creation. The
normative rules are specification Sections 2, 5, 6 and 10; the 6 November 2026 bug hunt findings
BH-01, BH-02 and BH-03 motivated them.
