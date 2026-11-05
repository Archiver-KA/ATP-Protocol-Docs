# EscrowVault v2.4 production-import proof harness

Status: **PREPARED_NOT_COMPILED_OR_PROVED**, 18 September 2026.

[EscrowVaultV24SourceProof.t.sol](EscrowVaultV24SourceProof.t.sol) calls the actual current
`src/settlement/EscrowVault.sol`. It provides an explicit synchronous exact ERC-20 model and
three forwarding actor contracts representing immutable Core, the snapshotted Engine and an
unauthorized actor. Neither the token nor the actors copy Vault accounting or authorization code.

The future Halmos entry contract is `EscrowVaultV24SourceProof`, with **12 `check_` predicates**.
No compiler, Forge test, source mutation or prover was run during preparation. The root coordinator
must schedule compilation/execution with isolated outputs and capture actual source/tool evidence.

Before first execution, root review hardened intended-success deposit, settlement and fee-claim
calls: each now captures the external call's success and asserts it. A production custom-error
revert in a valid scenario therefore becomes a harness assertion failure, rather than a discarded
top-level revert. Deliberate rejection paths still inspect their low-level failure. No input domain
or production logic was changed. The initial preparation manifest is retained as historical;
`success-call-hardening.json` binds the updated harness.

## Actual authority boundary

`deposit` still requires **both** the immutable Core caller and `DEPOSITOR_ROLE`. Revoking that
admission role blocks new deposits. Restoring it permits Core admission again. Giving the role to
another actor never makes that actor Core.

For already funded escrow, `settle` authenticates the exact Engine stored at deposit. Revoking
legacy `SETTLER_ROLE` membership or Core's deposit role does not veto settlement. `claimFee` is
permissionless and pays the recipient already stored in its claim; callers cannot supply a new
recipient. The harness preserves this distinction instead of assuming every role is irrelevant.

Actor wrappers deliberately have no entry authorization of their own. They isolate the immediate
caller seen by the real Vault; they are not models or proofs of real Core/Engine policy admission,
intent signatures, fixed principal recipients or dispute decision authenticity. A trusted Engine
can supply payout values/recipients to the Vault API. Those higher-level restrictions require the
actual Core/Engine composition lane.

## Predicates and input bounds

All amount parameters are symbolic **uint256**. There is no uint64/uint96 or arbitrary small-amount
cap. Constraints below are explicit preconditions for the target scenario, not a silent narrowing
of successful solver runs.

| Function | Preconditions | Observable assertion scope |
|---|---|---|
| `check_DepositRequiresExactCore` | `amount > 0` | Extra deposit-role holder receives exact caller error and makes no observed accounting/token change; correct Core then deposits successfully |
| `check_CoreDepositStillNeedsAdmissionRole` | `amount > 0` | Revoked Core admission role rejects without a deposit; restoration enables the same valid deposit |
| `check_ExactEngineSettlesAfterRoleRevocation` | `0 < fee <= amount` | Principal settles and fee remains fully accounted after both legacy Engine-role and Core-admission-role revocation |
| `check_WrongEngineCannotSettle` | `amount > 0` | Another SETTLER-role holder cannot settle; exact Engine subsequently succeeds |
| `check_PrincipalAndThreeFeeLegsConserve` | `amount > 0`; Buyer and three fee legs fit successively inside amount; Seller gets the remaining value | Every conserving five-leg allocation is represented; principal balances, three claim records, held custody, aggregate recipient liabilities and active counters agree, including zero-fee legs |
| `check_PermissionlessClaimHasFixedRecipient` | `0 < fee <= amount`; kind in `0..2`; arbitrary caller address | Only stored recipient receives fee; other caller balance is unchanged except when caller is the Vault itself; liability counters clear and Vault escrow remains settled |
| `check_FailedClaimPreservesLiabilityAndPrincipal` | `0 < fee <= amount`; kind in `0..2` | Blocking a fee recipient before settlement does not block principal; failed fee claim preserves unpaid liability and settled escrow; unblocking enables retry |
| `check_FeeClaimAtMostOnce` | `0 < fee <= amount`; kind in `0..2` | Second claim gets `FeeClaimAlreadyPaid`; stored paid record, balances and aggregate counters do not change |
| `check_MandatoryPayoutFailureIsStutter` | `0 < heldFee < amount`; `0 < buyerOut < amount-heldFee` | Seller transfer fails after a nonzero Buyer transfer; Buyer transfer, unsettled escrow counters and newly created dispute-fee claim all roll back; healthy retry succeeds |
| `check_OverdistributionRejected` | `0 < amount < uint256.max` | Seller payout of `amount+1` produces `DistributionMismatch` before custody/claim changes |
| `check_HeldFeeIsNotWithdrawableExcess` | `0 < fee <= amount` | Even an emergency-role holder cannot withdraw a fully accounted fee as excess; claim remains unpaid and principal remains settled |
| `check_TwoAtomSharedLiabilityIsolation` | Both amounts/fees positive, each fee no greater than its amount; `amountA+amountB <= uint256.max`; order in `0..5` | Two funded atoms share token, config and fee recipient; independent expected state is reconciled after every settlement/claim in all six valid interleavings |

The conserving distribution predicate constructs only valid total allocations. It does not by
itself establish rejection of every invalid allocation; the separate overdistribution check
covers one concrete invalid family with arbitrary full-width base amount. No fee rate or rounding
policy is asserted here: the Vault accepts a conserving allocation from its Engine, whereas
5%/15% selection and `mulDiv` rounding belong to SettlementEngine.

No implicit nonzero Seller principal assumption is made by the single-fee properties: `fee == amount`
is allowed. The mandatory transfer-failure property explicitly requires both principal transfers
to be nonzero so its late failure witness is meaningful. Independent fixed recipient addresses
exclude within-atom recipient aliasing; fee recipient aliasing **across the two atoms** is intentional.

## Two-atom schedule and accounting specification

Both deposits complete first. The two settlement/claim pairs satisfy only the necessary ordering
`settle A < claim A` and `settle B < claim B`. The six linear orders are:

1. Settle A, claim A, settle B, claim B.
2. Settle A, settle B, claim A, claim B.
3. Settle A, settle B, claim B, claim A.
4. Settle B, claim B, settle A, claim A.
5. Settle B, settle A, claim B, claim A.
6. Settle B, settle A, claim A, claim B.

A separate in-memory expected-state record tracks which requested actions have completed. It is
updated from the known schedule, not inferred from Vault state. After each action, the harness checks:

- Each atom's own settled marker and escrow amount.
- Total custody liability = every unsettled principal + every unpaid fee.
- Outstanding fee amount, active escrow/claim counts and the shared recipient's aggregate claim.
- Both Seller balances, the shared fee recipient balance, Payer balance and actual Vault balance.
- Each atom's fee record and its paid/unpaid status, solvency and total token-value conservation.

The aggregate non-overflow premise follows the uint256 token supply/environment: the fixture cannot
mint more than `uint256.max`. It is not an artificial per-atom amount bound. This lane is bounded to
two fixed nonzero atom IDs and one token/config/Engine/fee recipient. It does not establish arbitrary-N
lifting, concurrent callbacks, config rotation, interleaved deposits, failing multi-atom schedules
or cross-config/token isolation.

## Token model and semantic limits

The token has truthful synchronous `balanceOf`, exact transfer debit/credit, ordinary allowances
and standard boolean success. A selected recipient can make transfer revert before its balance
write. The mandatory settlement failure still occurs *after an earlier successful transfer* in
the outer Vault transaction, testing its rollback rather than only a first-call rejection.

The model has no fee-on-transfer behavior, recipient/sender taxes, rebasing, asynchronous balance
changes, deceptive balances, hooks or reentrant callbacks. These remain separate hostile-token and
EVM-composition obligations. The model's setters and mint are intentionally unrestricted fixture
operations, not a deployable token security policy.

Principal terminal assertions refer to `EscrowView.settled`. No real AtomCore is deployed in this
harness, so preservation of Core finality, ACM consumption, asset locks, registry drain state or
receipt projection is not proved. The source uses the real Vault and OpenZeppelin calls, but a
successful future source run must still name compiler/EVM, hash/storage and token-model assumptions.

## Execution gate and proposed mutations

Before any proof label, compile the harness and run the selected obligations against hash-bound
production/dependency inputs. Record exact compiler settings, Halmos/Z3 versions, paths, commands,
symbolic domains, path counts and all warnings. Preserve full-width inputs on the first attempt;
timeouts or unknowns must be reported rather than silently replaced by a narrower amount domain.
There are no harness loops; any compiler/library loop bound still needs explicit completeness review.

Selected future source mutations can remove immutable-Core authentication, replace exact Engine
authentication with SETTLER_ROLE, pay fees eagerly, clear the wrong atom's claim, allow a second claim,
omit liability decrements, divert a claim to `msg.sender`, or expose unpaid fee custody as excess.
Mutation edits must be isolated staged copies; none were made during preparation.

This package is preparation for scoped source-import verification. It cannot close G5 or establish
whole-protocol exploit freedom or deployment readiness by itself.
