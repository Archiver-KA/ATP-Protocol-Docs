# ArbitrationAwardAuthority production-import proof harness

Status: **12 SCOPED SYMBOLIC CHECKS PASS; 1 COUNTEREXAMPLE RETAINED**, 18 September 2026.

The [first execution](../toolchain/halmos/runs/20260918T072829876525Z-award/worker-status.json)
compiled and ran all 13 predicates against the frozen production imports. Twelve assertion checks
passed; `check_TrailingByteRejected(bytes32,uint8)` reported a model with suffix zero. All thirteen
checks also had a feasible normal-terminal model-SAT witness; that existential evidence does not
erase the failing assertion or prove that every finite branch is feasible. No blocked paths or
bounded-loop cutoffs were reported. The overall result remains **INCOMPLETE_OR_FAILED**.

The [model review](../reviews/award-harness/REVIEW.md) predicted a mixed concrete/symbolic Keccak
limitation affecting the suffix rule. A [concrete EVM companion](../source-proof-award-replay/README.md)
is prepared to investigate; it has not run yet. The independent
[observer review](../reviews/halmos-observer/REVIEW.md) checked the actual witness SMT, archived
source capture and current cache/source equivalence. Its process-load provenance qualifications
remain explicit. These are scoped model results, not whole-protocol or deployed-code proofs.

[ArbitrationAwardAuthoritySourceProof.t.sol](ArbitrationAwardAuthoritySourceProof.t.sol) imports the
actual current `src/resolution/ArbitrationAwardAuthority.sol` and its OpenZeppelin signature checks.
It does not copy or replace the authority's quorum/membership/ABI validation. Four small ERC-1271
wallet models provide a deterministic environment: three immutable committee members and an
outsider. No production or historical formal file is changed.

The entry contract for the Halmos run is `ArbitrationAwardAuthoritySourceProof`, with
functions prefixed `check_`. Halmos 0.3.3 execution, isolated compiler configuration and memory
scheduling are owned by the root coordinator. The initial files were prepared without running
a compiler or prover; their original source comments and preparation manifest preserve that
history. Current execution evidence is linked above rather than rewriting the frozen harness.

## Predicates

| Function | Symbolic inputs and restricted domain | Actual assertion scope |
|---|---|---|
| `check_DistinctMemberPairAndReverse` | Digest `bytes32`; pair `uint8 < 3` | Each of the three distinct committee pairs authorizes, in both proof orders |
| `check_DuplicateMemberRejected` | Digest `bytes32`; member index `uint8 < 3` | Duplicating one member's valid approval is rejected |
| `check_ApprovingOutsiderRejected` | Digest `bytes32`; member index `uint8 < 3` | A valid approval from an outsider plus one member fails in both orders |
| `check_MissingSecondSignatureRejected` | Digest `bytes32` | A canonical two-slot package with one empty signature is rejected |
| `check_SingleTupleProofRejected` | Digest `bytes32` | A single encoded `SignerSignature` cannot substitute for the two required tuples |
| `check_DigestBinding` | Two distinct `bytes32` digests | The same correct package passes only for the configured digest, with positive checks before and after rejection |
| `check_MemberSignatureBinding` | Digest and wrong `bytes32` token, unequal to member 2's token | Replacing the second wallet's token is rejected; the valid package still passes |
| `check_WrongMagicFailsClosed` | Digest; choice of first or second denying member | Wrong magic from either selected member fails closed; restoring its response restores acceptance |
| `check_RevertingMemberFailsClosed` | Digest; choice of first or second reverting member | A member revert is not approval; restoring its response restores acceptance |
| `check_TruncatedMagicFailsClosed` | Digest; choice of first or second short-return member | A four-byte raw magic return without a full ABI return word is rejected |
| `check_TrailingByteRejected` | Digest; one arbitrary `uint8` suffix | Valid proof passes; the same proof with one extra byte fails canonical-encoding validation |
| `check_ArbitraryCallerHasNoImplicitVote` | Digest; arbitrary caller `address` | A valid pair remains valid for any caller; one approval remains insufficient even if the caller is a committee member |
| `check_SwappedSignatureTokensRejected` | Digest `bytes32` | Two wallet-specific approvals cannot be swapped between signer addresses |

The positive distinct-pair predicate prevents an always-rejecting implementation from satisfying
the negative checks. Negative predicates use the actual authority call and accept a revert or an
invalid return as failure to authorize; they do not assert a diagnostic selector. Positive calls
require an exact ABI return word containing ERC-1271 magic.

## ERC-1271 model and trust boundary

Each modeled wallet owns a fixed non-secret 32-byte token and one configured accepted digest.
It returns the magic selector only when both match. The helper configures these digest policies
before querying the authority. Alternative modes deliberately return wrong magic, revert, or
return only four bytes. Setters are unrestricted because these are local deterministic test
environments, not proposed deployable wallets. No mocked authority or mocked `SignatureChecker`
is used.

All positive signature payloads are exactly 32 bytes. This intentionally exercises the ERC-1271
path in the real OpenZeppelin checker; its ECDSA recovery rejects those lengths. This lane does
not establish security of ECDSA recovery, a real Safe/EOA, offchain private keys, or a wallet's
mutable owner/module/guard policy.

`check_DigestBinding` verifies forwarding/acceptance against the digest input of this contract.
It does **not** establish ACM's EIP-712 construction, chain/Core/ACM/config/atom/case binding,
expiry, evidence context or signed economic values. Those require ACM and composed source rules.

The production contract uses `keccak256(proof) == keccak256(abi.encode(decoded...))` for canonical
encoding. A future symbolic run must document the prover's exact Keccak abstraction and collision
assumptions. Equal known encodings and unequal lengths/contents must not be silently treated as a
cryptographic theorem. A timeout, unknown, unsupported opcode/cheatcode, unresolved hash query,
loop cutoff or vacuous path is an open result, not a pass.

The malformed/trailing-proof cases here are specific families: one tuple, one missing approval,
one appended byte, and a wrong 32-byte member token. They do not quantify arbitrary byte arrays,
all ABI malleability, unbounded signature lengths, out-of-gas return data or every malicious-wallet
behavior. Transaction gas/resource bounds are outside this harness.

## Planned execution and mutations

Before execution, capture the harness, production/dependency source hashes, exact standard-JSON
compiler input/output, compiler version/settings, Halmos/Z3 versions, command, memory/time bounds
and start/end source snapshots. Use isolated output/cache directories. Preserve every result and
counterexample; report predicate/path counts only from the completed run.

Selected future source mutations should target duplicate-member rejection, outsider membership,
the second signature check, the canonical-encoding comparison and implicit-caller approval.
Mutation edits belong only in staged copies and must be byte-hash bound. **No source mutation was
created or run during preparation.**

The strongest eventual label is a scoped production-import check for this contract under the
listed ERC-1271/Keccak/engine assumptions. It cannot close whole-protocol G5, prove settlement
composition, or justify deployment by itself.
