# Independent preexecution review: six dispute composition predicates

No blocking source/interface mismatch or contradictory scenario premise was identified in
the reviewed harness. It is suitable to proceed to the separately scheduled compiler/typecheck
and proof attempt. This is a manual source review: no Solidity compiler, Forge test, symbolic
proof or mutation was run, and neither the harness nor production code was edited.

Reviewed harness SHA256:
`4d9b9100468105a91bfc8472b6f726dccde3dfcdfe9c7cd2375d726cc1bae328`.
Preparation SHA256:
`2f83aae042acfc50a55f4f85e392c9e04720001193415a718a3269672d0a3392`.
[Binding evidence](bindings/20260918T074329791760Z/result.json), SHA256
`d187b0455f80141b92b56d3ff6e3aa70298262e17e86e7afe67ad4c522c367d3`, confirms the harness,
documentation, all 34 production sources and selected dependency/configuration inputs still
match the preparation manifest. The source path set and inspected bytes remained unchanged.

## Evidence condition: finite-case feasibility is stronger than per-function feasibility

The README requires feasible terminal-path SAT observation for every required branch. The
current observer sets `satWitness` after one successful normal-path query for a function and
then skips further normal queries. Six function-level SAT witnesses therefore would not show
that all **25 finite route/time/endpoint cases** are feasible; the fee claimant additionally
remains a symbolic address domain. This is an evidence requirement for the later run, not a
reason to skip compiling the prepared harness.

Either provide scenario-specific SAT witnesses/probes, or restrict the nonvacuity statement
to one feasible completed path per predicate. The current observer still explores the
original assertion paths and rejects counterexamples/unknowns/loop cutoffs; the narrower
existential witness must not be conflated with case-by-case feasibility. No new restrictive
assumptions should be added to force a pass.

## Source and scenario checks

| Predicate | Checked premise and expected behavior |
| --- | --- |
| First BS/award finality | BS refund and award release are independently authorized using disjoint wallet sets before submission. Tf admits both routes. Either winner commits; Core checks DISPUTED before the second package or replay, so `AtomCore.InvalidState` is the correct expected failure. |
| Second-payout rollback/retry | Split payouts are positive: 4,750 each for BS or 4,250 each for award. Vault sends buyer first, seller second. Blocking seller therefore exercises failure after the first transfer within the reverted call. Core/ACM/Engine/Vault effects and the buyer transfer revert together. The unchanged package remains valid after unblocking. |
| Failed fee claim/finality | Settlement records the dispute fee liability without paying its recipient. Blocking the fee wallet therefore permits principal finality; later claim failure restores claim/accounting effects. Retry pays the fixed recipient. Arbitrary `claimCaller` changes only immediate caller identity; Vault does not restrict it. |
| Mixed-route Tn boundary | Actual ACM rejects mixed routes when `timestamp >= negotiationDeadline`. Tn−1 success, Tn/Tn+1 rejection and same-time BS replacement match that guard. Calls use the exact execution authority actor and the appropriate approval/root signer pair. |
| Award Tf boundary/endpoints | Actual ACM rejects when `timestamp < awardEligibleAt`. Tf−1 rejection followed by same-package success at Tf, and direct Tf/Tf+1 success, match source. Refund/split/release decisions conserve all 10 locked asset units. No filing, attestation or separate advance is required. |
| Strict package expiry | Consensus and award reject when `timestamp >= validUntil`. Expiry−1 succeeds; exact expiry fails without consumption, then a separately approved expiry+1 package succeeds. Both timestamps are past Tf where required. |

### Admission and persisted phase

The fixture uses one real registered and active module configuration. Constructor bindings
and the Core depositor/reserver/delegation-consumer roles match registry activation checks.
The issuer is the fixture administrator. Root-eligibility approvals use the ACM getter and
contract-wallet proofs; the buyer is the actual Core caller, so its empty direct intent
signature is permitted, while seller-acceptance mode permits deferred seller consent.

Acceptance and dispute opening occur at START. The configured execution duration is zero,
so `executionDeadline == START`; the nonzero challenge window permits immediate opening.
Negotiation is 30 days and the additional filing/preparation interval is 14 days. All fixed
deadlines and sums are comfortably within uint64 bounds; all package expiries exceed Tf.

`caseSummary` reports the stored phase. Time alone does not change NEGOTIATION to ARBITRATION.
Consequently `_assertLive` correctly expects NEGOTIATION after rejected attempts at Tn, Tf−1,
Tf after rolled-back payout, or expiry. Direct eligible award consumption performs the missing
transition and consumes the case atomically. Consensus adds one trace after opening (sequence 2);
direct award adds the phase transition plus consumption (sequence 3). The harness's
DecisionSource/FinalizationRoute offset agrees with the current enum ordinals.

### Calls, errors and observables

Positive predicate-time mutations use captured low-level success and `assert(ok)`, including
actor forwarding, settlement retry and fee-claim retry. Predicate readbacks use `_read` with
`assert(ok)`, so a failing receipt/summary projection cannot silently turn an intended assertion
path into an ordinary revert. Rejection branches assert failure and the exact custom error
selector. The model token error propagates through the installed SafeERC20/Address call path.
Ordinary constructors and fixed setup getters remain setup operations; failed setup must
continue to prevent a proof result.

The fixture's fee tables agree with the current policy and Engine arithmetic for amount 10,000:
BS holds 500; mixed/award holds 1,500. Refund/release pay 9,500 or 8,500 to the relevant party;
50/50 split pays 4,750 or 4,250 to each. No ordinary company/ecosystem fee is also charged.
Before claim, held fees remain both token balance and accounted liability; successful claim
clears the sole active fee record. Asset inventory starts at 100, reserves 10, then records
0/5/10 buyer entitlements and restores the corresponding 10/5/0 units to seller inventory.

The receipt and ACM checks connect finalizer, route/outcome, decision/resolution, evidence,
consumption time, trace root/sequence and award proof hash. Active Atom/escrow/asset-lock
counters and token/asset balances are checked explicitly. The rollback fingerprint covers
the documented public records and counters, not arbitrary private storage, and excludes
the wallet/token fixture controls as stated.

## Limits retained for execution

Compilation/typechecking is still required; source inspection is not a compiler guarantee.
All six predicates share a fixed configuration, one Atom, one amount and three economic
endpoints. This review does not extend them to all uint256 arithmetic, malicious tokens,
arbitrary modules/wallets, delegation, all authority arrangements or universal liveness.
The honest wallet models and production digest getters test successful authorization plumbing,
not independent EIP-712 correctness or cryptographic security.

Fingerprint, trace and canonical ABI comparisons depend on Halmos's hash model. The known
concrete/symbolic hash boundary can create abstract counterexamples and must remain visible;
none should be suppressed or labeled a production defect without concrete investigation.
Loop bounds, unsupported operations, solver unknowns and scenario feasibility remain explicit
execution obligations. The result of this review is **reviewed preparation**, not a proof pass.
