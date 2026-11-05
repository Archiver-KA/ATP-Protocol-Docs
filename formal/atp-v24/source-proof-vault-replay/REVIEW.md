# Bounded pre-execution wrapper review

Reviewed 18 September 2026. This is an internal preparation review by the
original base-harness author, not an independent external audit or formal
result. No substantive wrapper/manifest defect was found. No Solidity
compilation, EVM test, proof or network operation was performed.

The inherited base source is unchanged at SHA-256:
039ade305a0c7c2ca5e409fc6077853e9013105625c22ee422c33dfa945c3873.

Wrapper: b482b74a106a76c2234e2efbcbd6eb69ea720fcf0f169cec4934d2b3c0626938.
Manifest: 1282793e485470388bb00fc98ea9c61e30eaec4d93eb9c164ca2799ab7a16fe5.

## Non-vacuity and finite coverage

Each of 43 parameterless tests inherits the original setup and calls exactly
one unchanged public predicate once. No setup override, assumption, suppression,
copied Vault implementation or weakened assertion is introduced.

For check_PrincipalAndThreeFeeLegsConserve, Seller is the remainder after
Buyer and the three fees. The 31 nonempty masks use bit 0 for Buyer, bit 1
for Seller, then Company/Ecosystem/Dispute. Amount is the mask population count;
each present leg is one. Every mask satisfies the sequential remainder
assumptions and derives exactly its intended Seller leg.

Five singleton cases place uint256.max in one leg. The all-five case assigns
MAX-4 to Buyer and one to Seller and each fee. All conserve value without
intermediate overflow. These are selected large values, not all distributions.

For check_TwoAtomSharedLiabilityIsolation, Atom A has amount MAX-10 and fee
MAX-11; Atom B has amount 10 and fee 9. Each principal is one, both fees are
nonzero, and total mint/deposit is exactly MAX. Total fees are MAX-2; intermediate
expected-state and token additions fit uint256. Orders 0..5 enumerate the six
linear orders satisfying settle A before claim A and settle B before claim B.
Both deposits precede the four actions.

The unchanged base predicate checks custody, per-Atom state, principal balances,
aggregate liability, fee records/counters and shared recipient balances
initially and after each action. Intended-success deposit/settle/claim helpers
assert low-level call success. The wrappers preserve these assertions.
Static review establishes that every inherited vm.assume accepts each listed
case. Runtime reachability and assertions remain **NOT_EXECUTED** until the
scheduled concrete run succeeds.

## Scope remaining open

The single-Atom distribution predicate records fees but does not claim all three
fee kinds within that predicate. The two-Atom schedules exercise successful
dispute-fee claims sharing a recipient, not callbacks, rejected transfers or
interleaved new deposits.

The synchronous truthful exact-token model and forwarding Core/Engine actors
remain assumptions. Actors represent immediate Vault callers, not real
Core/Engine admission or route authorization. There is one token/config and
two fixed Atom IDs. No arbitrary-N, fee-rate/rounding or metadata proof is implied.

Prepared-runner syntax, case validation, source/tool preflight and strict parser
checks passed without external executable invocation. Ten malformed result
shapes and three malformed/duplicate JSON samples were rejected. These Python
checks are not results for any Solidity test.
