# ATP concrete-to-CAEM refinement inventory

This directory is pre-proof groundwork for `CAEM-R1`, `CAEM-R2`, and `CAEM-R3`. It proves none of
those claims. Every inventory row remains `OPEN_REFINEMENT`, every trace obligation remains `OPEN`,
and every catalog/source-footprint exception remains `OPEN_EXCEPTION`.

The current frozen inventory contains:

- 77 ABI-visible state-mutating functions across exactly 15 production artifacts. This includes
  inherited AccessControl, ERC-721, ERC-20 and permit entrypoints. Constructors and view/pure
  functions are outside this count.
- Every entrypoint has explicit inherited/library provenance. AccessControl, ERC-721, ERC-20,
  ERC20Permit/Nonces, Pausable, ReentrancyGuard, SafeERC20, Math and Clones cannot disappear behind
  the first-party ABI artifact. Both create paths explicitly include SignatureChecker's EOA and
  ERC-1271 branches through IntentValidator.
- 77 exact CAEM-relevant alpha state-family rows. Commercial observations, immutable module
  bindings, role graphs, ERC-721 ownership and approvals, clone initialization, parameterized
  settlement-token ledgers and inherited reentrancy state are explicit. This is an abstraction
  inventory, not a byte-for-byte Solidity storage-layout claim; non-commercial token/NFT metadata
  is outside alpha.
- 44 trace kinds. Every callback-capable token, adapter, batch and settlement entrypoint uses
  `FINITE_SERIAL`, including `TimeExecutor.executeBatch`. Its item results must remain ordered and
  input-aligned inside the larger finite serial trace.
- Exactly 10 explicit catalog source-footprint exceptions after semantic-footprint repair v1. An exception
  records catalog work still open; it never expands a catalog footprint and never promotes a
  claim.

## Abstraction policies

`alpha-map.csv` uses a closed policy vocabulary:

- `OBSERVE_DIRECT`, `OBSERVE_AGGREGATE`, `OBSERVE_BINDING`, and `OBSERVE_DERIVED` identify state
  that alpha must preserve or derive.
- `ENVIRONMENT_PARAMETER` identifies parameterized SIN/USDT/USDC/future-token balances,
  allowances or supply that the protocol reads or changes but does not own.
- `HIDDEN_STUTTER` identifies implementation-only role, approval and reentrancy fields excluded
  from commercial alpha. Successful hidden-only changes must refine zero abstract actions; reverts
  and transaction-boundary normalization must preserve alpha. Hiding a field does not waive its
  effect on future guards.

The clone executor fields are initialized storage, not Solidity immutables. Direct clone
initialization is guarded only by the first-initializer latch; the factory's root/session checks and
atomic clone-and-initialize transaction establish the intended production binding.

The clone's inherited `ReentrancyGuard._status` starts at zero because constructor storage is not
copied into a minimal proxy. Zero and `NOT_ENTERED` both pass the first guard check; the first
successful guarded call normalizes the clone slot to `NOT_ENTERED`. Both boundary values are hidden
by alpha, while `ENTERED` remains an internal microstep that must be handled by the open source
proof.

## Entrypoint semantics

`max_caem_actions` describes successful calls only; revert behavior is a separate `CAEM-R2`
obligation. `ZERO` is used for hidden role/approval mutations, `ZERO_OR_ONE` only when a successful
call may leave an observed/environment state unchanged, `ONE` for one abstract transition, and
`FINITE_SERIAL` for callback or batch paths. Standalone SIN mutations are explicit environment
steps and do not silently claim `CAEM-R1` or `CAEM-R2`.

`write_scope` is a conservative may-write set. It includes the temporary inherited `_status` write
for exactly the 20 `nonReentrant` ABI entrypoints, even though successful transaction boundaries
restore that slot. Conjunctive authorities such as exact AtomCore plus the required module role are
recorded as conjunctive labels. `external_call_surface` records the reviewed direct/conservative
nested call surface; it remains a proof obligation rather than an assumed call summary.

## Finite traces, callbacks and batches

At transaction boundaries a successful callback-capable entrypoint must refine a finite serial
trace of zero or more permitted abstract actions. Same-contract reentrancy guards do not by
themselves prove that a token callback cannot mutate another atom or another protocol module.
Nested cross-atom actions therefore remain part of the open trace obligation. An outer EVM revert
must erase all tentative nested writes and refine stutter.

For timeout batches, the abstract trace must preserve input order, output length and positional
success/failure alignment, including empty input, duplicate atom IDs and mixed eligible/ineligible
items. Per-item catches do not turn a failed item into a reverted outer transaction. Token
callbacks nested under any successful item are part of the same `FINITE_SERIAL` transaction trace.

## Validator boundary

`validate-refinement-inventory.ps1` checks:

- the exact 77-function set against current `out` ABIs and the exact 15-artifact set;
- exact per-entrypoint inherited/library provenance with existing paths and locked create-time
  SignatureChecker/EOA/ERC-1271 call surfaces;
- exact content hashes for all four machine-readable inventory tables, closed
  authority/action-cardinality vocabularies and locked high-risk semantic rows;
- an allowlist of real write fields, rejecting invented or duplicate fields, plus exact transient
  `_status` coverage for all 20 and only the 20 `nonReentrant` entrypoints;
- the exact 77 alpha components, their source anchors and closed abstraction policies;
- the exact 44 trace-kind set, known catalog IDs, complete catalog footprint records, and explicit
  `CAEM-R3` finality/payout/entitlement/config/receipt observation families, activation-time
  `CFG-02/03` semantics on `CONFIG_ROTATION`, and both asset self-create/createFor issuance paths;
- exact equality between catalog/source-footprint mismatches and
  `claim-scope-exceptions.csv`.

The validator is a consistency gate, not a proof and not an artifact-freshness attestation. Build
and deployed compiler-input linkage remains the responsibility of the separate release evidence.

Still open are executable alpha equations and initial correspondence, complete read/write and
event/return observations, guard equivalence, callback microsteps, exact revert partitions,
cross-contract composition, generic-N lifting, compiler/EVM semantics, source proofs, selected
bytecode proofs and independent semantic reproduction. A validator PASS must never be reported as
`SOURCE_PROVED`, nor as closure of `CAEM-R1`, `CAEM-R2`, or `CAEM-R3`.
