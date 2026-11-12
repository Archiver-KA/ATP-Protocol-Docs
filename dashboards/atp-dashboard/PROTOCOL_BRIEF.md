# ATP v2.4.0 Protocol Brief (UI builder's digest)

Digest of the ATP docs for people building dashboard pages. Normative source: `ATP_PROTOCOL_SPECIFICATION.md` (**SPEC**, section numbers below). Derived: `ATP_PROTOCOL_STAGE_MACHINE.md` (**STAGE**), `CONFORMANCE_MATRIX.md` (**CONF**). Release status lives only in `ATP_RELEASE_SECURITY_GATES.md` (**GATES**). Enum names are the ABI strings in `src/lib/atp/enums.ts`. Data comes from `src/lib/atp/queries.ts`; its field names are in `types.ts`.

## 1. Glossary (SPEC 1-3, 8-10, 12-13)

| Term | Meaning |
|---|---|
| **Atom** | One independently stateful Commercial Atom: a single escrowed commercial transaction with its own lifecycle, deadlines and terminal outcome. Identified by `atomId` (bytes32). `AtomCore` is the only writer of coarse state. |
| **rootBuyer / rootSeller** | Immutable principals of one Atom. Only exact roots can cancel, open a dispute, file, or sign consensus. |
| **payer** | Address debited at creation. Never becomes a root. `refundBeneficiary` MUST equal `rootBuyer`. |
| **delegate** | Session actor authorised by a root for 5 bounded commercial actions (SPEC 11). Can never open a dispute, file or sign consensus. |
| **relayer / keeper** | Unprivileged tx submitter (any address). `TimeExecutor` is an optional adapter keepers call; Core records it as `finalizedBy`. |
| **Case** | Dispute procedure record in `ArbitrationCaseManager` (ACM), created atomically when a root opens a dispute. Phases NEGOTIATION -> ARBITRATION -> CONSUMED. Keyed by `atomId` + `caseNonce` (always 1); "CASE-0001" labels are dashboard-only. |
| **Consensus routes** | Exactly 3 two-signature packages: `BUYER_SELLER`, `SINERA_BUYER`, `SINERA_SELLER` (SPEC 9.1). |
| **Independent award (2-of-3)** | Second finalization path: exactly two of three committed committee members sign the same `DisputeAward` digest; executable only at/after `awardEligibleAt = Tn + 14 days` (SPEC 9.5). Decision source `ARBITRATION_AWARD`, route 9. Not a `ConsensusRoute`. |
| **Config** | Append-only `ModuleConfig` snapshotted by `configId` at creation (modules, fee terms, authority profile). A live Atom's config never changes. |
| **Receipt** | Optional soulbound ERC-721 minted once, to `rootBuyer`, after finality. Never part of settlement (SPEC 13). |
| **Fee classes** | `NONE`, `SIN` (150 bps), `SUPPORTED_STABLECOIN` (250 bps) for ordinary completion. Dispute fees are separate: 500 bps (Buyer+Seller) / 1500 bps (Sinera mixed or award). Fee kinds of claims: `COMPANY`, `ECOSYSTEM`, `DISPUTE`. |
| **Sinera authorities** | Config-bound contracts: Approval (signs mixed routes), Execution (only legal submitter of mixed routes), Case Authority (attests filings only), Award Authority (verifies the 3-member committee). |
| **Tn** | `negotiationDeadline = openedAt + negotiationWindow`. |

## 2. Lifecycle (SPEC 7, STAGE 3, 9)

`PENDING_ACCEPTANCE | PENDING_REACCEPTANCE | ACTIVE | DISPUTED | FINALIZED`. `CANCELLED`/`EXPIRED` are terminal *outcomes*, not states. `FINALIZED` is absorbing. Creation with `AcceptanceMode.NONE` starts `ACTIVE`; `SELLER` starts `PENDING_ACCEPTANCE`. A = acceptanceDeadline, R = reacceptanceDeadline, P = proposalDeadline, E = executionDeadline, C = challengeDeadline.

| From | Transition | Who may call | Deadline gate | To / outcome |
|---|---|---|---|---|
| PENDING_ACCEPTANCE | accept original | root Seller, or Seller delegate with session | `now < A` | ACTIVE |
| PENDING_ACCEPTANCE | propose revision (completionMode, executionDuration, challengeWindow) | root Seller or delegate | `now < A` and `now < P` | PENDING_REACCEPTANCE |
| PENDING_ACCEPTANCE | cancel | root Buyer or root Seller (never delegated) | `now < A` | FINALIZED / CANCELLED |
| PENDING_ACCEPTANCE | timeout | anyone | `now >= A` | FINALIZED / EXPIRED |
| PENDING_REACCEPTANCE | accept revision | root Buyer or Buyer delegate | `now < R` | ACTIVE (revised terms) |
| PENDING_REACCEPTANCE | cancel | either root | `now < R` | FINALIZED / CANCELLED |
| PENDING_REACCEPTANCE | timeout | anyone | `now >= R` | FINALIZED / EXPIRED |
| ACTIVE | Buyer completion | root Buyer; Buyer delegate only if mode `ROOT_OR_DELEGATE`; nobody under `TIMEOUT_ONLY` | `now < C` (valid even before E) | FINALIZED / RELEASE |
| ACTIVE | challenge timeout | anyone | `now >= C` | FINALIZED / RELEASE |
| ACTIVE | open dispute (`EITHER_ROOT` only) | exact root Buyer or Seller (never delegated, never payer) | `E <= now < C` | DISPUTED |
| DISPUTED | advance case NEGOTIATION -> ARBITRATION | anyone (case phase only, Atom stays DISPUTED) | `now >= Tn`, once | DISPUTED |
| DISPUTED | Buyer+Seller consensus | any relayer; signed by both roots | any live phase, until finality | FINALIZED / RELEASE, REFUND or SPLIT |
| DISPUTED | Sinera Approval + Buyer/Seller consensus | exact Sinera Execution Authority only | `now < Tn` (even if stored phase is stale NEGOTIATION) | FINALIZED / RELEASE, REFUND or SPLIT |
| DISPUTED | independent award | anyone relays; 2 committee signatures | `now >= Tn + 14d` | FINALIZED / RELEASE, REFUND or SPLIT |

Consensus/award never act on ACTIVE. Time passing alone never executes anything. Creation requires `now < intentDeadline`.

**Finalization route <-> outcome** (SPEC 10.2; `ROUTE_OUTCOMES` in `settlement.ts`). `finalizationRoute` ordinals 1-9:

| Route (ordinal) | May produce | Seller share | Triggered by |
|---|---|---|---|
| BUYER_COMPLETION_ROOT (1) | RELEASE | 10000 | root Buyer completes |
| BUYER_COMPLETION_DELEGATE (2) | RELEASE | 10000 | Buyer delegate completes |
| ACTIVE_TIMEOUT (3) | RELEASE | 10000 | timeout at/after C |
| CANCELLED (4) | CANCELLED | 0 | root cancels while pending |
| EXPIRED (5) | EXPIRED | 0 | pending timeout |
| DISPUTE_BUYER_SELLER (6) | RELEASE, REFUND, SPLIT | 10000 / 0 / 1..9999 | both roots sign |
| DISPUTE_SINERA_BUYER (7) | RELEASE, REFUND, SPLIT | same | Approval + Buyer |
| DISPUTE_SINERA_SELLER (8) | RELEASE, REFUND, SPLIT | same | Approval + Seller |
| DISPUTE_ARBITRATION_AWARD (9) | RELEASE, REFUND, SPLIT | same | committee 2-of-3 |

Mapping bijection (SPEC 9.1, INV-30): consensus routes 1..3 -> `DecisionSource` 1..3 -> final routes 6..8; award -> source 4 -> route 9. `NONE`/`UNSET` are fail-closed sentinels. `finalizedBy` is the *immediate* terminal Core caller (root, delegate, keeper, `TimeExecutor`, relayer, or Sinera Execution).

## 3. Timing (SPEC 6-8, STAGE 8)

`TimePolicy` (seconds, signed in the intent): `acceptanceWindow`, `reacceptanceWindow` (both > 0 for `SELLER` mode), `executionDuration` (may be 0), `challengeWindow` (**must be > 0**). `ResolutionPolicy.negotiationWindow` (> 0 for `EITHER_ROOT`, 0 for `DISABLED`; profile-specific, may be 30 days).

```
A  = createdAt + acceptanceWindow
R  = min(proposalTime + reacceptanceWindow, P)           (P = proposalDeadline > proposalTime)
tA = createdAt (mode NONE) | accept / reaccept time (mode SELLER)
E  = tA + executionDuration        C = E + challengeWindow
dispute window = [E, C)            Tn = openedAt + negotiationWindow     awardEligibleAt = Tn + 14 days (fixed)
```
Rule: actions use `now < T`; the paired timeout/transition is callable at `now >= T`. Completion and dispute-opening can overlap (first tx wins); with `executionDuration = 0`, `E == tA`. Revision may only change completionMode, executionDuration, challengeWindow.

**"Overdue / timeout executable" per state** (implemented in `derive.ts`, `timeoutFor`):

| State | Executable when | Action anyone may take | Result |
|---|---|---|---|
| PENDING_ACCEPTANCE | `now >= A` | `executeTimeout` | EXPIRED |
| PENDING_REACCEPTANCE | `now >= R` | `executeTimeout` | EXPIRED |
| ACTIVE | `now >= C` | `executeTimeout` | RELEASE (route ACTIVE_TIMEOUT). Completion and opening are closed from `C`. |
| DISPUTED, stored phase NEGOTIATION | `now >= Tn` ("stale phase") | `advanceCase` | case -> ARBITRATION; Atom stays DISPUTED, no economics |
| DISPUTED, ARBITRATION | never | none (no terminal timeout; can wait indefinitely) | needs consensus or award |
| FINALIZED | never | none | - |

"Executable" means somebody *may* call; until a keeper does, stored state is unchanged (Atoms can sit overdue).

## 4. Disputes (SPEC 8-9, STAGE 6-7)

Presets: `DISABLED` (no case ever) and `EITHER_ROOT` (either exact root may open once). Opening sets Atom DISPUTED, case NEGOTIATION, `caseNonce = 1`, outcome NONE, custody unchanged, atomically.

- **Case phases** (`CasePhase`): `NONE`, `NEGOTIATION`, `ARBITRATION`, `CONSUMED`. Live = NEGOTIATION or ARBITRATION. Filing calls require *stored* ARBITRATION; filings and attestation are optional metadata, never gate or veto an award.
- **Route availability by time:** `now < Tn`: Buyer+Seller (5%) and Sinera mixed (15%). `Tn <= now < Tn+14d`: Buyer+Seller only. `now >= Tn+14d`: Buyer+Seller and award (15%). Buyer+Seller stays open until finality; first successful tx wins.
- **Ordered case trace** (`CaseTraceKind`, 1-based sequence, one hash-chain step per event): `CASE_OPENED`, `NEGOTIATION_EXPIRED`, `BUYER_FILING_RECORDED`, `SELLER_FILING_RECORDED`, `FILING_ATTESTED`, `CONSENSUS_CONSUMED` | `AWARD_CONSUMED` (last, exactly once). Each root files at most once; at most one attestation (of a recorded filing). An award on a stale NEGOTIATION case appends `NEGOTIATION_EXPIRED` then `AWARD_CONSUMED` in the same tx. First step's hash = `caseGenesisHash`; last = `caseTraceRoot`.

| Route | Exactly two signatures | Required immediate AtomCore caller | Time | Fee |
|---|---|---|---|---|
| BUYER_SELLER | rootBuyer + rootSeller | any relayer (even a signer) | any live phase | 500 bps |
| SINERA_BUYER | Sinera Approval + rootBuyer | exact Sinera Execution Authority | `now < Tn` | 1500 bps |
| SINERA_SELLER | Sinera Approval + rootSeller | exact Sinera Execution Authority | `now < Tn` | 1500 bps |
| award | 2 distinct of 3 committee members | anyone | `now >= Tn + 14d` | 1500 bps |

Stored signer pair is normalised ascending by address. Package valid while `now < validUntil` (no max TTL). Digest binds atom, config, caseNonce, caseGenesisHash, route, decision hash, authority set, policy, nonzero evidence and context hashes. Award package: `authorityProof = abi.encode(first, second)` of `(signer, signature)`; stored as `awardProofHash`, consensus `firstSigner/secondSigner` stay zero. Disputed outcomes: RELEASE (share 10000), REFUND (0), SPLIT (1..9999, 0.01% steps). CANCELLED/EXPIRED/NONE are invalid. Case + Atom + settlement finalise atomically; Receipt never in that tx.

## 5. Money (SPEC 10.2, 19, STAGE 11)

Escrow is deposited at creation and held in `EscrowVault` through all non-terminal stages.

```
sellerGross = floor(escrow * sellerShareBps / 10000)     buyerGross = escrow - sellerGross
ordinary (routes 1-3):  totalFee = floor(sellerGross * totalFeeBps/10000)   companyFee = floor(totalFee/2)   ecosystemFee = totalFee - companyFee
                        sellerOut = sellerGross - totalFee    buyerOut = buyerGross    heldDisputeFee = 0
cancel / expiry:        no fee, buyerOut = escrow
dispute (routes 6-9):   r = 500 (route 6) | 1500 (7,8,9)
                        heldDisputeFee = floor(escrow * r/10000)   sellerFee = floor(sellerGross * r/10000)   buyerFee = heldDisputeFee - sellerFee
                        sellerOut = sellerGross - sellerFee   buyerOut = buyerGross - buyerFee   companyFee = ecosystemFee = 0
CONSERVATION:  buyerOut + sellerOut + companyFee + ecosystemFee + heldDisputeFee = escrowAmount
```
- **Fee snapshot** (immutable per Atom, signed): `feeClass`, `totalFeeBps`, `companyTreasury`, `ecosystemTreasury`, `disputeFeeBps`, `selfSettlementFeeBps`, `disputeFeeTreasury`. Only accepted ordinary pairs: **SIN/150** and **SUPPORTED_STABLECOIN/250**; dispute rates **500** (Buyer+Seller) and **1500** (Sinera mixed, award). No timestamp/phase changes a rate. A full disputed refund still pays the dispute fee; ordinary fees are never added.
- Buyer output goes to `refundBeneficiary` (= rootBuyer); Seller output to rootSeller. Rounding: total dispute fee floored once from the whole escrow; Buyer bears any one-unit remainder; a party allocated 0 pays 0.
- **Dispute fee held separately:** a Vault claim payable only to `disputeFeeTreasury`; "held" is temporary, not final distribution; onward disbursement is off-chain and outside ATP (SPEC 19.2). Wallet receipt (`DisputeFeeHeld`) happens only when the claim is paid.
- **Fee claims:** one per nonzero leg, keyed (atom, kind); created at finalization (`FeeClaimCreated`), paid once by anyone via `claimFee(atomId, kind)` to the fixed recipient (`FeeClaimPaid`). Claim failure never reverses finality. Unpaid claims count toward config drain and `totalAccounted`.
- Examples (SPEC 19.1, escrow 100): mixed/award 60/40 -> seller 51, buyer 34, fee 15; Buyer+Seller 60/40 -> 57/38, fee 5. 7 units, 5000 bps, 15% -> gross 3/4, held 1, seller fee 0, buyer fee 1, net 3/3.
- Fee-on-transfer/rebasing tokens are unsupported.

## 6. Assets and delegation (SPEC 10.3, 11, STAGE 8.7)

**AssetRegistry:** per `(rootSeller, objectRef)` asset `assetId = assetIdFor(seller, objectRef)` (required when `quantity > 0`; `quantity == 0` requires zero asset policy). Reserved at activation (creation for mode NONE; accept/reaccept for mode SELLER). `AssetDisposition`: `NONE`, `ENTITLE_BUYER`, `CONSUME_BUYER`, `UNLOCK_SELLER`, `BURN`. Ordinary RELEASE moves the whole lock into the one bucket named by `AssetPolicy.releaseDisposition`; disputed decisions sign all four buckets, which must sum to the lock. Registry: `totalMinted = available + locked + entitled + consumed + burned`. Receipt ownership is not asset entitlement.

**DelegationTerms** (UI-relevant): `root`, `delegate`, `configId`, `settlementToken`; scopes `profileScope`, `counterpartyScope`, `objectScope`, `assetScope`, policy scopes (zero = wildcard); `completionModeMask`; min/max for acceptance, reacceptance, execution and challenge windows; `actionMask` bits `1 BUY_CREATE_AND_ESCROW`, `2 SELL_ACCEPT_ORIGINAL`, `4 SELL_PROPOSE_REVISION`, `8 BUY_REACCEPT_TERMS`, `16 BUY_CONFIRM_COMPLETION` (buyer sessions 25, seller 6 in the live run); `lifetime`; `validUntil`; `periodSeconds`; caps `maxPerAtom`, `maxPerPeriod`, `lifetimeCap`; `maxQuantity`, `minGrossValue`, `minUnitPrice`, `maxUnitPrice`.
- **Lifetime:** `ONE_SHOT` (dies after first successful action, even zero-spend); `UNTIL_TIMESTAMP` (active while `now < validUntil`); `NO_EXPIRY` (needs positive per-Atom and per-period caps, positive period, bounded profile + counterparty/object/asset scope).
- **Consumption:** only `BUY_CREATE_AND_ESCROW` adds spend; spend never restores after refund; `periodIndex = floor((now - createdAt) / periodSeconds)` (boundary starts the next period); lifetime spend never resets. Root can revoke one session or advance its epoch to kill all older ones. Consumption happens only through Core and rolls back with it.
- Seller sessions need a bounded `minGrossValue`; asset-scoped need nonzero `minUnitPrice`/`maxUnitPrice`. Finding BH-01 concerns object-only Seller scopes (section 8).

## 7. Config, governance, authority (SPEC 2, 12, 20)

- **ModuleConfig:** `escrowVault`, `assetRegistry`, `feePolicy`, `settlementEngine`, `delegationManager`, `arbitrationCaseManager`, `authorityProfileHash`, `status`.
- **ConfigStatus:** `NONE` -> (register) `SETTLE_ONLY` -> (activate) `ACTIVE`; activating another config turns the old one `SETTLE_ONLY`; `SETTLE_ONLY` -> `RETIRED` only when active Atoms, escrows, asset locks **and unpaid fee claims** are all 0. Only the `ACTIVE` config accepts creation; existing Atoms keep their snapshot. No timelock; transaction-ordered, not time-scheduled.
- **Pause:** registry governance or pauser pauses *creation only*; only governance unpauses. Pending/active/disputed/timeout/filing/settlement/receipt exits stay callable.
- **Token admission** (`SettlementFeePolicy`): SIN always at 150; FeePolicy admin enables reviewed stablecoins (250); admin or token guardian may disable, guardian cannot enable. Status values `UNLISTED / ENABLED / DISABLED` (CONF C15). Changes affect future creation only.
- **AuthorityProfile:** `sineraApprovalAuthority`, `sineraExecutionAuthority`, `caseAuthority`, `awardAuthority` (four nonzero, pairwise-distinct deployed contracts, not EIP-7702 delegated) + `awardCommitteeHash`. Committee: exactly 3 distinct members, threshold 2, immutable (no rotation/admin), cannot contain the award authority itself. For `EITHER_ROOT`, both roots + 4 profile addresses are six distinct addresses and neither root is a committee member. Address checks do not prove independent control.
- Governance powers are prospective: nobody can rewrite a finalized Atom, consumed case, or pick an outcome. Roles seen in the deployments: admin, governance, pauser, issuer, emergency (all one address in the testnet runs).

## 8. Release status as of the docs

Verdict (GATES): **`LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`**, reconciled 2026-11-06. Production is not approved. Promotion needs G0-G9 all `PASS` for one manifest.

| Gate | Title | Status | Reason |
|---|---|---|---|
| G0 | Normative specification freeze | OPEN | spec, fee-wallet controller, disbursement conditions, committee not approved/hashed |
| G1 | Source, ABI and traceability freeze | OPEN | local mapping only, no frozen manifest |
| G2 | Build, compiler config, runtime size | LOCAL_PASS | format/lint/size pass; Core headroom limited |
| G3 | Executable verification | LOCAL_PASS | 15 default local lanes pass; frozen binding needs review |
| G4 | Security analysis and finding closure | OPEN | reopened 2026-11-06: BH-01 (Medium) unresolved; no independent campaign |
| G5 | Formal verification and linkage | BLOCKED | award counterexample, 3 open Vault queries |
| G6 | Compiler and bytecode provenance | OPEN | 16 modules reproduce; strict JSON differences undisposed |
| G7 | Fresh deployment and readback | BLOCKED | chain-97 readback exists (2026-09-20) but unapproved; shared authority owner |
| G8 | Canary, soak, operations | BLOCKED | G7 open; no accepted canary/soak; mock stablecoins |
| G9 | Independent review and promotion | BLOCKED | blocked by G0-G8; no independent audit |

**Findings** (`audit/bughunter-2026-11-06`, internal review, 5/5 PoCs pass, 12 candidates rejected, no Critical/High):

| ID | Severity | Title | Remediation status in docs |
|---|---|---|---|
| BH-01 | Medium | Seller session `objectScope` does not bind the inventory sold (also valid as only bounded scope of `NO_EXPIRY`) | Audit: no fix applied. SPEC 6 / CONF C55 now require `assetId == assetIdFor(seller, objectRef)` (commit `ba2491a`); GATES still lists BH-01 unresolved. Treated as `FIX_MAPPED_UNVERIFIED`. |
| BH-02 | Low | Admission accepts fee snapshots the Engine rejects, locking escrow | CONF C56: both admit only SIN/150 and STABLECOIN/250. `FIX_MAPPED_UNVERIFIED`. |
| BH-03 | Low | `code.length` check lets an EIP-7702 EOA act as a Sinera authority | CONF C57 / SPEC 2: `0xef0100` rejected. `FIX_MAPPED_UNVERIFIED`. |

**Conformance matrix** (`CONFORMANCE_MATRIX.md`): 57 rows, ids `ATP-C01` .. `ATP-C57`; 5 columns: ID, ATP requirement, Current implementation, Required evidence scope, Source-mapping note. It deliberately has **no pass/fail column**; "Candidate source path identified" is not a verdict. C55-C57 added 9 Nov 2026.

## 9. Deployment facts (deployment manifests; chain 97 = BNB Smart Chain Testnet, explorer `https://testnet.bscscan.com`)

Two independent fresh v2.4.0 stacks (never combine). **Latest: 2026-10-08.** Neither is production.

| | `bsc-testnet-20261008` (latest) | `bsc-testnet-v24` (2026-09-20) |
|---|---|---|
| Blocks | 135492193 - 135492730 | 132156927 - 132157270 |
| Active config id | `0x7abc539244cf4517dc09c0ea4bb3458eddecf79a2c37249e740da03f3d5b36bd` | `0x5d1738cc79859b6c854d9b3d2a6edd368393b4b3c323cf879bd55689ad802e07` |
| Authority profile hash | `0xb9b2f72cb2f935e41f11647188908aa8e27437b17272e500ca1b8811b1b22058` | `0x3497096da942e89a5a83cfcbb05865b116af60625d8ff77ec6ac33f8f8c39220` |
| Creation paused | false (final readback) | true |
| Deploy txs | 44 | 45 |
| SIN | `0x0cfc12f72acf42433949159700e08e20b8937712` | `0x536e72f1bea36f670378ee0e515222e9a8bf6084` |
| IntentValidator | `0xf93fd14b260e240e01d3aadb2b8ac2541619ee9b` | `0xb02c1a074dd7abe7081a9fe8ab56420b4fe05111` |
| ProtocolConfigRegistry | `0xe13eb0ab51da756a3595644b3b8ba9620131a181` | `0xf0c1dc87c9d6c212918b5a75804c32a1defe65b0` |
| AtomCore | `0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c` | `0xffa709eb291b881e1e24495aa1d1db5d51064737` |
| EscrowVault | `0x0edeeb286d338dea2a8315f7de7aba096e59649b` | `0x0c8a863528c96d62831f807a0cc7154b16d612e1` |
| SettlementFeePolicy | `0x8f75695794d47cb9c53b0494bb6038bfd534531a` | `0x59367fa6b720dacbd31854bc883fc5c0ebd0011b` |
| AssetRegistry | `0x321176242797a9a07b5c317bdbba647d3e3be514` | `0xfb88dc30195324870b11a691b3b6451f53e7d7a9` |
| DelegationManager | `0x1624463de4727d91d027fcc16c6b3d932cbd38d5` | `0x62c83b6a5309fbbd04fc2e4424baef8d3f758882` |
| ArbitrationAwardAuthority | `0x60a5c7cfcf5a09a36e8311fbd36246d2cfe7c959` | `0x4ad1087ea48a47ef5e9e0a552c31070d900714a1` |
| ArbitrationCaseManager | `0xd507edd7a0cde5f6980afadba1798c57e2093b2b` | `0xe206a15ed20d491d3f70b22433170bd0fd9febad` |
| SettlementEngine | `0x47bd36ed2d09ad945faafc4b6cca7cfaba125e33` | `0x1e327f72de0d009fa657337e511496d704a2f4fa` |
| TimeExecutor | `0xef3903f44b40a5253454bc0339a3ab13efe43cd2` | `0xf228328122049bfda672ba33fb330377fb5c51eb` |
| ATPMetadataRegistry | `0x750308185dc93f3d0e2892dc592f7659e96b5abe` | `0xb0f9f16d1759dab2ecb101f7187b4f78a760a63c` |
| ATPReceipt | `0xba7dd2eb89c47a686e8c6c8f0f5125351d5036f8` | `0x96c419afcd4317009b838189e5bbb6de91d6d1ed` |
| SessionExecutorFactory | `0x1721b784acdd2f1f691ec032dca3b86a030b2294` | `0x75d062bf93a07ba1a83be3733a52ffc2df03966c` |
| SessionExecutor | `0x69b041b5a261886b0eaf112dbd3bc8dff3180fdc` | `0xee793133591ac2400cad88c937c9b0645a878676` |

Shared inputs (`public-inputs.json`, both stacks): USDT `0x8800279b4a5528628ef069698169c58b89377809` and USDC `0xbdca834a71f5bff1420eb5d1b0491d58a33141e5` (6 decimals, **test mocks**); SIN initial supply 1,000,000 (18 decimals by OpenZeppelin default, not stated in the docs); admin = governance = pauser = issuer = emergency = company = ecosystem = dispute-fee treasury = `0x282be18838d7079c215f49749a9606d77e00888b`; deployer/broadcaster `0x181900c2a330207f8f2b1659d08bb589a474a17f`; Sinera Approval `0xc468f5143458327bb905f316d9c5c739653c41f2`, Execution `0x9a3ad0067dae41be6cab518af5aaee39cddafe3a`, Case Authority `0xfe48a0d450f1acc9c857dbb52d833277f86cbee6`; committee = those same three addresses, threshold 2, committee hash `0x5662b2bf4e6e20573fae584f49101afc56f514fdcc33e16822c2753091711f9e`. Fee readback: SIN 150, stablecoin 250, dispute 1500, self-settlement 500.
Dates: stack 1 deployed **2026-09-20** (readback 15:32:59 UTC); stack 2 deployed **2026-10-08**, live test of 28 Atoms / 142 txs / 600 checks, no on-chain award run (needs 14-day wait). Solana port: no deployment recorded ("not recorded"); u64 amounts, PDAs, SHA-256/Borsh, Ed25519 signatures, non-NFT receipt, dev program address must be replaced.

## 10. UI invariants (dashboard and fixtures must never violate; checked by `fixtures/check.ts`)

1. `FINALIZED` implies `terminalOutcome != NONE`, `finalizationRoute != NONE` and non-null `finalizedAt/finalizedBy/decisionHash/resolutionId/sellerShareBps/settlement`; non-final Atoms have outcome NONE, route NONE and null terminal fields.
2. `(route, outcome)` must satisfy `ROUTE_OUTCOMES` (routes 1-3 only RELEASE; 4 CANCELLED; 5 EXPIRED; 6-9 RELEASE/REFUND/SPLIT).
3. `sellerShareBps`: RELEASE 10000; REFUND, CANCELLED, EXPIRED 0; SPLIT 1..9999.
4. `refundBeneficiary == rootBuyer`; `rootBuyer != rootSeller`; roots differ from all authority and committee addresses.
5. Conservation: `buyerOut + sellerOut + companyFee + ecosystemFee + heldDisputeFee == escrowAmount`; `grossValue > 0`; amounts are non-negative decimal strings.
6. Fee snapshot pair is SIN/150 or SUPPORTED_STABLECOIN/250 matching the token; dispute rates 1500/500; dispute treasury nonzero and not the Vault.
7. Fee legs follow the formulas in section 5: dispute routes have `companyFee = ecosystemFee = 0` and `heldDisputeFee = floor(escrow * rate / 10000)`; CANCELLED/EXPIRED pay no fee; ordinary `companyFee = floor(total/2)`.
8. `DISPUTED` implies exactly one live case (NEGOTIATION or ARBITRATION), `disputeOpened`, `openedBy` a root, outcome NONE.
9. Case <-> Atom link both ways (`caseId`, `atomId`, `casePhase`); a dispute-route finalization implies the case is `CONSUMED` with matching source/route/`decisionHash`; no dispute implies no case.
10. `DISABLED` implies no case and zero profile/agreement/negotiation fields; `EITHER_ROOT` implies profile hash == config profile, nonzero agreement hash, `negotiationWindow > 0`.
11. Deadline ordering: `A = createdAt + acceptanceWindow`; `E = tA + executionDuration`; `C = E + challengeWindow > E`; dispute opened in `[E, C)`; `Tn = openedAt + negotiationWindow`; `awardEligibleAt = Tn + 14d`; completion `< C`; ACTIVE_TIMEOUT `>= C`; cancel `< pending deadline`; expiry `>= pending deadline`; no timestamp after the fixed NOW.
12. State shape: PENDING_ACCEPTANCE has A and no activation; PENDING_REACCEPTANCE has R and `pendingRevision`; ACTIVE/DISPUTED have `activatedAt`; `pendingRevision` exists only in PENDING_REACCEPTANCE.
13. Actors: root completion by rootBuyer; delegate completion only under `ROOT_OR_DELEGATE` with a Buyer session whose delegate is `finalizedBy`; `TIMEOUT_ONLY` never completes by hand; cancel only by a root.
14. Mixed routes: submitter = Sinera Execution, consumed `< Tn`, signers = Approval + the one root; award: `>= awardEligibleAt`, two distinct committee signers, no consensus signers; Buyer+Seller signers are the two roots; signer pair ascending; `now < validUntil` at consumption.
15. Case trace: sequence 1..n, first `CASE_OPENED` at `openedAt`, non-decreasing time, each of open/expired/buyer filing/seller filing/attest at most once, filings after `NEGOTIATION_EXPIRED`, CONSUMED cases end with exactly one consume entry, ARBITRATION implies `NEGOTIATION_EXPIRED`, `traceSequence/caseTraceRoot/caseGenesisHash` match the trace.
16. Asset policy: `quantity > 0` implies a nonzero `assetId` and disposition != NONE; `quantity == 0` implies none; a reservation exists iff the Atom was activated with quantity > 0; settled iff FINALIZED.
17. Terminal asset buckets sum to the locked quantity; `totalMinted = available + locked + entitled + consumed + burned`; `locked` equals the sum of unsettled reservations.
18. Exactly one fee claim per nonzero fee leg, amount equal to the leg, recipient equal to the snapshot treasury; zero legs have no claim; PAID implies paidAt/paidTx/paidBy.
19. Delegation: consumptions fall inside `[createdAt, min(validUntil, revokedAt))`, use an action in the mask, match root/token/config/scopes, spend only for `BUY_CREATE_AND_ESCROW`, respect caps; ONE_SHOT used at most once; status derives as REVOKED > CONSUMED > EXPIRED > ACTIVE.
20. Receipt: only finalized Atoms, one per Atom, `owner == rootBuyer`, `tokenId == uint256(atomId)`, `claimedAt >= finalizedAt`; non-dispute receipts have null case fields.
21. Activity: chronological, every Atom has one `AtomCreated`, finalized Atoms exactly one `AtomFinalized`.
22. Series: Σ `atomsCreated` == Atoms; Σ `finalizedTotal` == finalized Atoms; closing escrow balance per token == escrow of non-final Atoms.
23. Config counters equal live Atoms / unsettled locks / unpaid claims.
24. Never show a FINALIZED Atom a timeout or next deadline; a DISPUTED Atom's only timeout is `ADVANCE_CASE`.
25. Never display a gate or finding as passed/closed unless the data says so; never render sample records as protocol facts without the "sample" marker.

## 11. Open questions / not in docs

- Whether `escrowAmount` always equals `grossValue` (docs say "exact escrow amount"; fixtures assume equal).
- Acceptance/reacceptance window values for `AcceptanceMode.NONE` Atoms (fixtures use 0).
- No dashboard-facing event/indexer schema, no pagination, no case id (ACM keys by atomId), no `createdAt`/`updatedAt` field on-chain (fixtures derive them from events).
- Registration/activation timestamps of configs; history of earlier configs in the same registry; which of the two deployments is canonical (fixtures treat 2026-10-08 as latest).
- The 28 Atoms of the 2026-10-08 live run are not mapped to ids here; all Atoms/cases/sessions in fixtures are **sample** and pre-date the real deployments (sample window 2026-08-14..2026-11-11).
- Real TVL, volumes, fee totals, claim-payment status of the testnet stacks are not recorded (only the final readback: all counters 0).
- Whether BH-01..03 fixes are verified (docs conflict: CONF/SPEC describe them, GATES says unresolved).
- Disbursement policy and controller of the dispute-fee wallet (explicitly external), approved committee identities, token symbols/names beyond the manifests.
- Solana: no addresses, no deployment, no explorer; per-network amount ranges differ (u64 vs uint256).
- Wallet-level facts (ERC-1271 policy, authority control independence) cannot be read from ATP state.
