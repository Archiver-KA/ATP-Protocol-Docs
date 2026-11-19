# ATP conformance matrix

Status: source-mapping candidate for protocol `2.5.0` / EIP-712 wire version `2.4.0`.

This derived matrix records where the current implementation expresses each ATP requirement. The
sole normative source is [`ATP_PROTOCOL_SPECIFICATION.md`](ATP_PROTOCOL_SPECIFICATION.md); exact
implementation paths and timing are mapped in
[`ATP_PROTOCOL_STAGE_MACHINE.md`](ATP_PROTOCOL_STAGE_MACHINE.md).
`Candidate source path identified` means only that the named source path appears to contain the
behavior. It does not assert completion of tests, formal proof, independent audit, runtime
measurement, deployment verification or production approval. The evidence-scope column names the
kind of evidence needed for traceability; it deliberately carries no live `OPEN`, `BLOCKED`,
`PASS`, or `FAIL` verdict.

Only [`ATP_RELEASE_SECURITY_GATES.md`](ATP_RELEASE_SECURITY_GATES.md) owns the current release
verdict. This matrix cannot close a gate by itself.

All test totals, formal/model-checking/private-prover results, traceability/refinement results,
compiler captures, fork/soak reports and BSC chain-97 readbacks created before the v2.4 R-A revision
are historical. They cannot close a v2.4 gate. This includes prior v2.1, v2.2 and v2.3 local checkpoints. The
original v2.1 rewrite boundary remains documented in
[`formal/atp-candidate/STAGE_MACHINE_V2_SUPERSESSION.md`](../formal/atp-candidate/STAGE_MACHINE_V2_SUPERSESSION.md).

| ID | ATP requirement | Current implementation | Required evidence scope | Source-mapping note |
|---|---|---|---|---|
| ATP-C01 | Clean deployment; no V3 proxy or storage migration | `SIN.sol`; `DeployATP.s.sol`; constructor wiring | fresh deployment and readback evidence | Candidate source path identified |
| ATP-C02 | ORI is replaced by fixed-supply SIN | `SIN` constructor mints once and exposes no mint entry point | constructor, supply and deployment readback | Candidate source path identified |
| ATP-C03 | Atom identity is independent of a global sequence | `IntentValidator._atomId` binds chain, Core, authorizing Buyer root and salt | replay and property evidence | Candidate source path identified |
| ATP-C04 | Intent signatures bind chain, deployment, policy and the `2.4.0` domain | `IntentValidator`, `ATPHashing` and `ATPConstants` | EOA/ERC-1271 and golden-vector matrix | Candidate source path identified |
| ATP-C05 | Dispute approvals bind the actual opened case | The ACM digest binds Atom, config, case nonce/genesis, route, complete decision, authority set, resolution policy, evidence, context and strict expiry | replay and golden-vector matrix | Candidate source path identified |
| ATP-C06 | Payer cannot replace a commercial root or refund beneficiary | Validator root-refund rule; escrow snapshots immutable root/payer/beneficiary | negative authorization tests | Candidate source path identified |
| ATP-C07 | Creation, exact escrow and activation-time asset reservation are atomic | `AtomCore._commitCreation`; activation paths reserve before committing state | lifecycle and integration evidence | Candidate source path identified |
| ATP-C08 | Settlement-token accounting rejects balance drift | Escrow checks exact payer/vault/recipient deltas and post-transfer solvency | adversarial token-behavior evidence | Candidate source path identified |
| ATP-C09 | AtomCore is the sole coarse lifecycle writer and has no outcome-selection admin role | Lifecycle writes remain in immutable-wired `AtomCore`; config authority is external and prospective | authority and entrypoint review | Candidate source path identified |
| ATP-C10 | Pending, active, disputed and final transitions have exact half-open deadline ownership | Core uses strict-before actions and at/after timeout guards; case phase is separate from Core state | `T-1/T/T+1` boundary matrix | Candidate source path identified |
| ATP-C11 | Material Seller revision requires Buyer reacceptance | Explicit `PENDING_REACCEPTANCE` paths | direct and delegated lifecycle tests | Candidate source path identified |
| ATP-C12 | `executionDuration` may be zero while `challengeWindow` is positive | Validator, Core revision path and `DelegationManager` accept zero execution and reject zero challenge | zero-time and boundary evidence | Candidate source path identified |
| ATP-C13 | Pause blocks only new creation; governance alone unpauses | Core pause check is limited to creation; registry owns pause authority | pause and exit-liveness tests | Candidate source path identified |
| ATP-C14 | Fee policy is immutable per Atom | Signed fee hash and Atom snapshot include ordinary rates/treasuries plus `disputeFeeBps`, `selfSettlementFeeBps`, and `disputeFeeTreasury` | snapshot, typed-data golden vectors, consent and rotation tests | Candidate source path identified |
| ATP-C15 | SIN and reviewed chain-specific stablecoins use explicit admission status and fee rates | `SettlementFeePolicy` uses `UNLISTED`/`ENABLED`/`DISABLED`; deployment requires chain inputs | token review and fresh deployment readback | Candidate source path identified; operational token approval is external evidence |
| ATP-C16 | Ordinary non-dispute completion charges Seller gross; non-dispute cancellation/expiry charges no fee | `SettlementEngine` uses ordinary escrow rates of SIN 150 / stablecoin 250 BPS, or attempts the separately elected 150 BPS stablecoin-equivalent SIN fee | arithmetic, non-dispute regression and formal evidence | Candidate source path identified |
| ATP-C17 | Escrow value conserves and settles once, including held dispute fees | Exact five-component escrow distribution, plus separate SIN custody and liabilities where elected | per-token conservation and rollback evidence | Candidate source path identified |
| ATP-C18 | Asset quantity conserves independently of money split | Four-dimensional terminal disposition in `AssetRegistry` | stateful invariant and formal evidence | Candidate source path identified |
| ATP-C19 | Public dispute presets are exactly `DISABLED` and `EITHER_ROOT`; `UNSET` fails closed | `IntentValidator._validateResolutionPolicy` canonicalizes the two public presets | preset and malformed-policy tests | Candidate source path identified |
| ATP-C20 | A dispute opener starts procedure but cannot choose economics or move custody | `AtomCore.openDispute` accepts only an exact root in `[executionDeadline, challengeDeadline)`; ACM has no custody interface | actor and custody-isolation tests | Candidate source path identified |
| ATP-C21 | Consensus and award cannot finalize an `ACTIVE` Atom | Both disputed finalizers require Core state `DISPUTED` before callbacks | state and callback-order tests | Candidate source path identified |
| ATP-C22 | Disputed finalization requires eligible exact consensus or independent quorum | ACM validates Buyer+Seller, pre-Tn mixed pairs, or the immutable award authority's exact 2-of-3 proof | coalition, quorum and signature tests | Candidate source path identified |
| ATP-C23 | Mixed Sinera routes separate approval and execution and close at Tn | Core forwards its actual caller after read-only preflight; ACM enforces exact Execution before signature callbacks and `now < negotiationDeadline` despite stale phase | caller, exact-boundary and delayed-advance tests | Candidate source path identified |
| ATP-C24 | Four authority endpoints and committee commitment are config-bound | Registry checks exact Core backlink, distinct non-delegated endpoint contracts (EIP-7702 designators rejected), award version/quorum/members and profile/committee hashes | config, deployment and wallet-control readback | Interface checks alone cannot prove arbitrary code immutable or truthful |
| ATP-C25 | Roots cannot alias profile endpoints or committee members | Intent validation and ACM opening exclude roots from all four authority endpoints and three committee members | EOA/ERC-1271 and alias tests | Candidate source path identified |
| ATP-C26 | Case procedure has two live phases with R-A route timing | NEGOTIATION to ARBITRATION; Buyer+Seller remains available, mixed routes close at Tn, independent award opens at Tn + 14 days | transition and interleaving evidence | Candidate source path identified |
| ATP-C27 | Negotiation expiry advances procedure but never creates economics | Permissionless `advanceCase` commits only `NEGOTIATION -> ARBITRATION` at/after the deadline | exact-boundary and no-economic-write evidence | Candidate source path identified |
| ATP-C28 | Filing is optional immutable metadata and cannot veto an award | One filing hash per root; exact case attestation; eligible award needs neither and auto-advances stale phase | liveness, policy and formal evidence | Candidate source path identified; quorum/token availability remains conditional |
| ATP-C29 | ACM cannot directly access custody and only exact Core consumes decisions | Consensus/award consumption is immutable-Core only; no custody imports | isolation and rollback evidence | Candidate source path identified; trusted module bytecode remains required |
| ATP-C30 | Permissionless timeout distinguishes case progress from Atom finality | `AtomCore.executeTimeout` returns `false` for the sole case-phase advance; `TimeExecutor` reports success/finality separately | batch and boundary tests | Candidate source path identified |
| ATP-C31 | Core/case finality is atomic | ACM `CONSUMED`, Core terminal fields and downstream settlement occur in one reverting transaction | cross-module rollback and formal evidence | Candidate source path identified |
| ATP-C32 | Canonical order resolves competing valid transactions | No package reserves priority; the first successful transaction reaches absorbing Core/case finality | ordering, MEV and censorship review | Candidate source path identified; operational assumptions require external review |
| ATP-C33 | Receipt cannot block settlement, invoke receiver callbacks or become transferable | Permissionless post-finality non-safe mint and ownership-update lock | Receipt regression tests | Candidate source path identified |
| ATP-C34 | Receipt projects all terminal routes and case trace without ABI growth | `ReceiptData` remains 22 static words; route 9 is appended; immutable stateless Validator checks Core/ACM consistency | consensus/award route, trace, caller and projection tests | Candidate source path identified |
| ATP-C35 | Delegation cannot acquire dispute or case authority and binds exact policy scope | Delegated action mask omits dispute/case operations; terms-forming actions bind policy scope | delegation negative tests | Candidate source path identified |
| ATP-C36 | Session payer exposes only bounded create-and-escrow, transient allowance and root sweep | `SessionExecutor` selector and identity checks | executor tests | Candidate source path identified |
| ATP-C37 | Config is append-only, Atom-snapshotted and backlink checked | Registry config contains `arbitrationCaseManager` and `authorityProfileHash`; activation validates module version/backlinks/profile | rotation and miswire tests | Candidate source path identified |
| ATP-C38 | Old config retires only when Atom, escrow, lock and unpaid-fee-claim counts are zero | `ProtocolConfigRegistry.retireConfig` four-way readback | mixed-stage drain evidence | Candidate source path identified |
| ATP-C39 | Candidate modules expose one version and use a fresh stack | Active modules report `2.4.0`; config and decision domain identifiers are v2.4-specific; deprecated modules cannot pass the candidate registry gate | source, bytecode and deployment binding | Candidate source path identified; artifact binding is separate evidence |
| ATP-C40 | Formal and deployment evidence corresponds to the exact v2.4 source/bytecode | No source path alone can establish this correspondence; it requires a frozen manifest linked through compiler artifacts and deployment readback | source-link, formal, compiler, audit, deployment, canary and soak evidence | Evidence-only mapping; current disposition belongs exclusively to `ATP_RELEASE_SECURITY_GATES.md` |
| ATP-C41 | Core terminal route selects 5% Buyer+Seller or 15% mixed Sinera/independent award, with zero ordinary dispute fee legs | Core forwards its committed route; Engine validates route/outcome consistency and signed fee snapshot | all routes/outcomes/times, full refund, invalid route and caller tests | Candidate source path identified |
| ATP-C42 | Dispute fee rounding preserves the total and exact payouts | `SettlementEngine` floors total fee from escrow and Seller fee from Seller gross; Buyer fee is the difference | smallest-unit/extreme-value fuzz, split and conservation evidence | Candidate source path identified |
| ATP-C43 | Both disputed fee rates create separate claims for the snapshotted holding wallet | `EscrowVault` creates per-Atom/kind claims; `FeeClaimPaid` and `DisputeFeeHeld` identify later successful transfers | claim deltas, attribution, treasury alias, isolated fee-recipient failure and retry evidence | Candidate source path identified |
| ATP-C44 | Holding treasury is consent-bound and deployment-explicit; disbursement is external | Extended `FeeSnapshot`/hash, FeePolicy constructor and Registry reject zero/Vault holding treasury; `DeployATP` requires `ATP_DISPUTE_FEE_TREASURY` | hash tampering, rotation, deployment inputs/readback, custody-controller and disbursement-policy review | Candidate source path identified; wallet retention and distribution require operational evidence |
| ATP-C45 | Admission rejects deployed execution-only contract roots for EITHER_ROOT | ACM-bound RootEligibility ERC-1271 checks before escrow/budget mutation | direct, delegated, context/replay/expiry tests | Implemented; construction/counterfactual and future-wallet-policy limits remain |
| ATP-C46 | Settlement-role revocation cannot freeze an existing obligation | Exact immutable Core / snapshotted Engine, no settlement role modifier or activation requirement | full-Core revoke-role and unauthorized-caller tests | Candidate source identified |
| ATP-C47 | Blocked fee wallets cannot undo party settlement | Separate accounted claims, fixed recipients, replay guards, exact deltas, per-config drain | FeeClaims, FundExitAudit and Core lifecycle suites | Candidate source identified |
| ATP-C48 | Metadata cannot block funds or overwrite another publisher | Separate immutable-Core registry, append-only namespaces, optional Receipt reference | Registry and Receipt tests plus offline RPC-builder tests | Candidate source identified |
| ATP-C49 | Independent award requires exact 2-of-3 committed signatures without implicit caller approval | Built-in authority accepts canonical two-member proof, EOA/ERC-1271 checks and no admin/rotation API | all pairs/orders, duplicate/outsider/malformed proof and mutable-wallet tests | Candidate source identified |
| ATP-C50 | Award is accepted only at/after Tn + 14 days and before signature expiry | ACM enforces both timestamp boundaries; missing advance/filing/attestation is not an authorization gate | exact-boundary, stale-phase and missing-procedure tests | Candidate source identified |
| ATP-C51 | Award signs exact chain/Core/ACM/case/committee/economics | Distinct DisputeAward typed data binds Core, genesis, config/profile/authority set, policy, complete decision, evidence/context and expiry | independent golden vectors, field tampering and replay tests | Candidate source identified |
| ATP-C52 | Buyer+Seller and award races obey first successful finality | No pending award, priority reservation, stay or post-final override; atomic rollback preserves retry after a failed attempt | both race orders, callback, failed-transfer and double-finalization tests | Candidate source identified |
| ATP-C53 | Award provenance is reconstructible without expanding ReceiptData | CaseSummary appends authority/committee/proof hash; source 4, final route 9 and AWARD_CONSUMED trace/event | ABI, ordered trace and receipt projection evidence | Candidate source identified |
| ATP-C54 | Deployment explicitly commits three members and retains no broadcaster seat | Mandatory ATP_AWARD_MEMBER_1/2/3; constructor, config and full deployment readback | local smoke, missing/duplicate/member-collision and independent deployed-bytecode review | Candidate source identified |
| ATP-C55 | Nonzero quantity binds the signed object label to canonical inventory | `IntentValidator._validateCommon` requires `assetId == AssetRegistry.assetIdFor(rootSeller, objectRef)` under the config's registry when `quantity > 0`; `quantity == 0` requires the zero asset policy | object/asset substitution negative tests, delegated acceptance and lifecycle tests | Admission rule added at commit `ba2491a`; clients must resolve the canonical asset before signing |
| ATP-C56 | Admission and settlement accept exactly the same fee-snapshot set | `IntentValidator` and `SettlementEngine` both admit only `SIN`/150 and `SUPPORTED_STABLECOIN`/250 with fixed dispute rates and nonzero treasuries | differential admission/settlement matrix over fee class and rate | The rule is duplicated in both contracts; a shared validator remains recommended to prevent drift |
| ATP-C57 | Authority endpoints cannot be EIP-7702 delegated EOAs | ACM construction, Registry activation and `IntentValidator` reject code beginning `0xef0100`; the four profile slots remain distinct deployed contracts | designator negative tests at construction and activation | Added at commit `ba2491a`; a contract check still cannot prove signer policy |
| ATP-C58 | Only the Seller root can elect or revoke a capped, expiring SIN debit for an eligible Atom | EVM SettlementEngine election and approval scoped to the same engine; Solana election PDA and bounded SPL delegation | root and delegate negatives, revocation, unsupported assets, fallback and timeout | ATP 2.5.0 candidate |
| ATP-C59 | SIN quote is set by authorized publisher for the configured pair and expires | EVM FeePolicy publisher and rate; Solana price PDA scoped to the stablecoin mint | publisher replacement, stale quote, wrong mint and exact expiry | ATP 2.5.0 candidate |
| ATP-C60 | Ordinary SIN settlement pays all escrow to Seller and funds fixed-recipient SIN claims | EVM Vault fee accounting; Solana per-Atom SIN vault; both use normative floor, ceiling and split | exact debit, claim readback, zero legs, duplicate claims, aliasing and drain | ATP 2.5.0 candidate |
| ATP-C61 | Unavailable SIN funding or rate selects stablecoin, a custody failure rolls back, and disputes skip SIN collection | EVM SettlementEngine and Solana ordinary release wrappers gate SIN by the committed route | balance, approval, cap, arithmetic, timed release, rollback and every dispute route | ATP 2.5.0 candidate |

## Release interpretation

ATP 2.4.0 results below describe that revision. ATP 2.5.0 requires evidence bound to its own
candidate source, interfaces, compiler output, deployment and security scope.

This matrix maps source and required evidence; it does not close audit findings or promotion
gates. The v2.2 fund-exit report and v2.3 local verification remain historical baselines. v2.4 adds
the approved R-A committee-award route and mixed-route cutoff; root eligibility proofs remain
scoped to deployed runtime contracts at admission. Fresh v2.4 default local results are now bound
to source, logs and compiler artifacts in [ATP_RELEASE_SECURITY_GATES.md](ATP_RELEASE_SECURITY_GATES.md).
Frozen-candidate, formal, independent-audit and deployment gates remain outstanding; no earlier
test total or audit conclusion is inherited.

The 9 November 2026 specification alignment adds the asset-binding, canonical-fee and
non-delegated-authority admission rules now mapped by ATP-C55 to ATP-C57. The 6 November gate
verdicts are unchanged.
