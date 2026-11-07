# Bounded v2.4 dispute composition harness

Status: **PREPARED_NOT_COMPILED_OR_PROVED**, 18 September 2026.

`DisputeCompositionV24SourceProof.t.sol` imports the actual AtomCore, IntentValidator,
ProtocolConfigRegistry, ArbitrationCaseManager, ArbitrationAwardAuthority, SettlementEngine,
EscrowVault, AssetRegistry, SettlementFeePolicy and DelegationManager. It has six `check_`
entrypoints. No production or historical evidence file is modified. No compiler, Forge test,
Halmos run or staged mutation was executed for this preparation.

The source-proof runner currently selects the award/vault lanes. This new lane requires a
separately reviewed runner selection and an explicitly scheduled frozen build/run. The file
imports only `src/`, `lib/` and its own local models; it does not depend on the ordinary tests or
the other formal harnesses. `preparation.json` binds its initial source inputs and all 34 current
production Solidity files. It is preparation evidence, never a proof result.

## Exact fixture and domain

One valid configuration is registered and activated through the real registry. Actual contract
roots create a seller-acceptance Atom through the real admission path, including the dedicated
ERC-1271 root eligibility proofs. The seller accepts, the asset is reserved, and the buyer opens
the dispute. There is no storage injection or mocked production module. The fixture grants only
the Core's three admission roles required by config activation; legacy settler roles are unused.

- Initial time is `1,000,000`, execution duration is zero, challenge window one day, negotiation
  window 30 days, and preparation/filing window 14 days. `Tn = START + 30 days`, `Tf = Tn + 14 days`.
- One exact token represents the configured SIN token. Exactly 10,000 smallest units are minted
  to the buyer and escrowed. Initial inventory is 100 units; this Atom reserves 10. The minimum
  quantity and step are both one. There are no other escrows, liabilities, inventory holders,
  donations, asset minting or token changes during the tested calls.
- Endpoint selector 0 is a full refund/unlock; 1 is a 50/50 monetary split and five buyer
  entitlements plus five seller units unlocked; 2 is full release with ten buyer entitlements.
  Expected net amounts use an explicit fixture table: 9,500 or 8,500 for a whole payout,
  4,750 or 4,250 for each half. Expected held fees are 500 for BS and 1,500 for mixed/award.
  This does not establish arbitrary-amount rounding or arbitrary asset dispositions.
- `boundary < 3` selects each of `deadline-1`, `deadline`, `deadline+1`; no assumption removes
  the rejected timestamp. Endpoint assumptions likewise select all three listed fixtures.
  Booleans choose route/order/expiry alternatives. The fee claimant is an arbitrary ABI address,
  including addresses equal to existing participants; it is modeled as the immediate caller via
  `vm.prank`, not as a claim about that address's real transaction capabilities.

## Six obligations

| Predicate | Inputs | Observable requirement |
|---|---|---|
| `check_FirstFinalityBSOrAward` | Which route executes first | At Tf, the winning BS refund or independent award release commits. A conflicting competing package and a repeat of the winning package both revert with `AtomCore.InvalidState`; all snapshotted observables remain unchanged. |
| `check_SecondPayoutRollbackAndSamePackageRetry` | BS or award | Both split principal legs are positive. Blocking the seller makes the second transfer revert with the model token's error. Core/ACM/Engine/Vault/Asset/claims/balances remain in their pre-attempt state, and the identical package succeeds after unblocking without fresh approval. |
| `check_FailedFeeClaimIndependentOfFinality` | BS or award; claimant | Blocking the fee wallet before settlement does not block principal finality. A later failed fee claim leaves the complete snapshot intact. Unblocking and retrying pays only the fixed fee recipient and clears the liability; principal/asset finality is unchanged. |
| `check_MixedRoutesCloseExactlyAtTn` | Buyer or seller mixed route; three boundary choices | The exact execution authority succeeds before Tn. At Tn and Tn+1 the route rejects with `ConsensusRouteClosed`, without commitment. A newly approved BS package still succeeds at that same timestamp. |
| `check_AwardEligibilityAndEndpointsAtTf` | Three boundary choices; three economic endpoints | Award at Tf-1 rejects with `AwardNotEligible` and preserves the snapshot, then the same package succeeds at Tf. Tf/Tf+1 succeed directly for refund, split and release. There is no filing, attestation or advance transaction. |
| `check_StrictExpiryAndFreshPackage` | BS or award; expiry-1 or expiry | The package succeeds at expiry-1. Exactly at expiry it rejects with `SignatureExpired`, leaving the Atom live; a newly approved package with expiry+1 then succeeds. |

Every positive route asserts terminal Core receipt and ACM phase/source/decision/trace agreement,
Engine and Vault settled flags, zero active-Atom/escrow/asset-lock counters, asset allocation,
buyer/seller balances, fixed fee claim recipient, liability accounting and token conservation.
The first-finality check prepares both packages before either is submitted.

`_fingerprint` commits the full public Core status/receipt, ACM summary, Engine settled marker,
Vault escrow/three fee records/accounting, AssetRegistry asset/lock and relevant counters,
beneficiary totals and token balances. It is an observable-state comparison, not a raw-storage
theorem. Wallet policy setters and the token's block switch are explicit environment controls,
excluded from that snapshot. Critical live/terminal assertions also inspect fields individually.

## Environment and proof limitations

The token model extends the actual OpenZeppelin ERC20 implementation and adds one switchable
recipient revert. Its behavior is synchronous and exact, with truthful balances. No callback,
rebasing, transfer tax, arbitrary return data or dishonest token is modeled. Blocking the second
principal payout checks rollback after a successful first payout inside the reverted call. It
does not simulate AssetRegistry failing after both payouts or a malicious replacement module.

Root, approval and committee wallets accept one configured digest and their own fixed 32-byte
token. Their setters and actor forwarding are unrestricted fixture operations. This represents
honest willing authorization, not secure wallet ownership, private-key cryptography or governance.
The actual immutable 2-of-3 authority verifies the two committee wallet signatures; no authority
approval is stubbed. These 32-byte signatures deliberately take the real ERC-1271 branch, excluding
ECDSA recovery. The fixture uses production digest getters to authorize honest packages; it is
not an independent EIP-712/domain/replay correctness proof.

All intended successful mutation calls, including root actor forwarding and retry, use a low-level
call with `assert(ok)`. Predicate-time view calls use `_read` with `assert(ok)` as well, so a Core
receipt projection revert cannot silently discard a mismatch path. Fixed setup constructors and
constant setup getters are ordinary calls; a failed setup prevents the lane from running and must
never become a pass. Rejection checks capture both failure and the exact expected selector.

The harness has no user loops, but imported production admission includes a three-member loop and
the Solidity compiler emits ABI/memory loops. A future execution must choose adequate loop bounds
and require zero reported cutoffs. Increasing a bound is not itself evidence of completeness.
Every required branch needs feasible terminal-path SAT observation, beyond positive normal-path
counts, and all unknowns/unsupported instructions/timeouts remain open.

Keccak assumptions apply to production policy/decision/trace/ABI hashes and the observable
fingerprint. Installed Halmos 0.3.3 uses local inverse axioms for the low 160 hash bits, nonzero and
range assumptions for symbolic hashes, and concrete evaluation where possible. Its special
handling of concrete preimages over 128 bytes can leave comparisons with symbolic hashes
underconstrained; see `../reviews/award-harness/REVIEW.md`. Such counterexamples need concrete
replay and must not be relabeled as production bugs or suppressed to produce a pass.

This is a fixed valid configuration and a small amount/asset/time subdomain. It does not cover
arbitrary uint256 arithmetic, multi-Atom interference, malicious callbacks/modules/wallets,
configuration retirement or role changes, delegation, all unauthorized actors, all decision
shapes, metadata/RWA adapters, receipt minting, procedural timeout, deployment constraints,
cryptographic security or universal liveness. It cannot establish that no funds can ever be
stuck, or close the whole-protocol formal gate.

## Source map and next evidence

| Obligation boundary | Actual source entrypoints |
|---|---|
| Real admitted/escrowed/disputed state | `AtomCore.createAndEscrow`, `acceptOriginal`, `openDispute`; `IntentValidator.validateDirect`; `ACM.validateRootEligibility/openCase`; `EscrowVault.deposit`; `AssetRegistry.reserve` |
| Atomic finality and rollback | `AtomCore.finalizeDisputeByConsensus`, `finalizeDisputeByAward`, `_finalize`; `ACM.consumeConsensusDecision/consumeAwardDecision`; `SettlementEngine.settle`; `EscrowVault.settle`; `AssetRegistry.settle` |
| Tn, Tf and expiry | `ACM.consumeConsensusDecision` (line 399) and `consumeAwardDecision` (line 475) |
| Fee independence | `EscrowVault.claimFee` (line 216), production dispute fee snapshot and Engine fee calculation |
| Canonical terminal receipt readback | `AtomCore.receiptData` and `IntentValidator.projectDisputeReceipt` |

Root coordination must first typecheck and review this file, then create immutable inputs and
capture exact compiler settings/artifacts, tool/source hashes, command, resource bounds,
per-predicate path/SAT evidence and complete outputs. Suggested separately staged mutations are
weakening the Core terminal-state guard, changing `< Tf` to `<= Tf`, changing mixed `>= Tn` to
`> Tn`, and changing expiry `>= validUntil` to `> validUntil`. No mutation is prepared or executed
here. A small concrete Forge replay may help separate harness/model failures from source behavior;
it does not replace symbolic or refinement evidence.
