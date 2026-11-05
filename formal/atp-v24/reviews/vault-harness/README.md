# Vault harness pre-execution review

Root review, 18 September 2026. This is a bounded review of the prepared
[12-predicate harness](../../source-proof-vault/EscrowVaultV24SourceProof.t.sol)
against production `EscrowVault.sol` and `IEscrowVault.sol`. No compiler or prover
was executed for this review. The adjacent `binding.json` identifies reviewed bytes.

No incorrect assertion was identified in the stated exact-token scenarios.
The full-width amount constraints imply that all expected-state additions fit in
uint256; the two-atom constraint follows the model token's aggregate supply limit.
The six schedules are precisely the linear orders satisfying each atom's
settlement-before-claim dependency. Expected state is derived from requested
actions, rather than copied from the observed Vault counters.

The late failure predicate first completes a nonzero Buyer transfer, then fails
the nonzero Seller transfer. Its checks therefore observe rollback of prior
balance changes and fee writes. Unblocking the token and retrying checks that the
same escrow remains usable. Fee-claim failure separately leaves already settled
principal intact. The arbitrary-caller predicate accounts for the Vault's own
balance decreasing when the symbolic caller aliases the Vault.

The distinction between exact callers and admission roles matches production:
deposit requires both immutable Core and DEPOSITOR_ROLE; funded settlement needs
the snapshotted Engine; fee claims are permissionless with stored recipients.

Execution acceptance must additionally require feasible normal terminal paths
for every predicate. Absence of an assertion counterexample alone is insufficient
if setup or every scenario reverts. Preserve rejected, blocked, timeout and loop
cutoff paths. The tool runner's planned acceptance rules require positive normal
path counts and zero blocked paths; these rules still need actual execution.

Scope limits remain material: fixed distinct recipients within each atom, one
token/config, at most two atoms, no dishonest token or reentrant callback, and no
real Core/ACM/Engine or AssetRegistry composition. The fixture uses a refund address
different from Buyer to inspect the Vault API; a valid ATP intent requires Buyer
as refund beneficiary in higher-level production validation. The forwarding Engine
model does not establish that higher-level restriction or any fee-rate policy.

This review is not a formal result, whole-protocol security audit, or deployment
approval. Source mutations and non-vacuity witnesses have not yet been executed.

## Pre-execution correction

The first review above described the initial prepared bytes in `binding.json`.
Further review identified an evidence risk: a direct intended-success call could
revert at the top level and be discarded by Halmos while another input still
provides one normal SAT witness. That would establish only conditional assertions,
not success for every valid input in the stated domain.

Before any Vault prover execution, the root changed all ten intended-success
settlement call sites, five claim sites, and the three deposit paths to capture
low-level success and assert it. The claim helper keeps `vm.prank` on the next
external Vault call. Rejection checks, uint256 domains and production code remain
unchanged. The updated preparation binding is
`../../source-proof-vault/success-call-hardening.json`. This is a harness correction,
not an identified production vulnerability. Actual compilation and proof are pending.
