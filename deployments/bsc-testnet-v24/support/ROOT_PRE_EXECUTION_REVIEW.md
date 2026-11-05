# Root pre-execution review

## Execution evidence follow-up — 20 September 2026

The [completed support run](runs/20260920T142710045882Z/result.json) reports and records
exactly 20 successful unit tests in two suites: 12 wallet tests and eight deployment-script tests.
Result SHA-256: ca652a0cf77186fb5a8054ece812a23962d65b354a0bac1740c508ce1b359b06.
The [separate integrity review](../../../formal/atp-v24/reviews/support-concrete-20260920/REVIEW.md)
verified raw names/statuses, all 18 indexed files, 343 repository bindings, 332 frozen inputs,
three tool binaries and all 369 archived work files. Four selected artifacts match compiler
output ABI, metadata and full creation/runtime bytecode. The four reviewed Solidity pins are unchanged.

This follow-up was performed by the preparation author, not an external auditor, and did not
rerun a compiler/test. Script tests use its internal helpers; actual `run()` environment/key
handling, RPC simulation, broadcast and source-to-deployed-runtime linkage remain outside scope.
The original review below is retained as historical pre-execution analysis. Its statements that
tests still needed execution are superseded only by the concrete local results linked above.
No old preparation or execution manifest was rebound.

## Original review — 18 September 2026

Reviewed 18 September 2026; no compiler, tests, signatures or deployment were run for this review.
Scope: the prepared `BscTestnetAuthorityWallet.sol` and its twelve companion tests.

The owner is immutable and checked against `msg.sender` before arbitrary calls. An untrusted
target therefore cannot use a callback to gain owner execution rights. A future delegated-code
owner is still the same owner authority; this small helper does not promise an immutable owner
account policy. There is no delegatecall, upgrade, signature-based execution, module or owner
rotation path. ERC-1271 validation uses the exact supplied digest with the pinned ECDSA checker;
the ATP consumer remains responsible for domain separation.

Explicit-value execution can spend already funded native currency. Empty-data EOA transfers
provide owner recovery; nonempty-data calls require contract code and zero targets are rejected.
Target failures revert the whole call with their original bytes. Token recovery can use ordinary
owner-authorized calls to the token contract. No unsolicited native deposit blocks owner recovery.

The chain-97 guard applies at construction. This is a testnet helper, not a guarantee about
postdeployment forks, operator key loss, future owner account delegation or safe production
governance. Sharing one owner among three instances collapses operational control to one key,
even though ATP still checks two distinct member addresses.

No substantive source defect was identified in this narrow preparation review. The tests still
need actual execution. The exact prepared source/test hashes are in `preparation.json`; constructor
arguments, chosen owner, runtime/immutable linkage and control must be verified for a real deployment.
