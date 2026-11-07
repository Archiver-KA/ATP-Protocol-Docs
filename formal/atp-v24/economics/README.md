# ATP v2.4 economics — scoped integer proofs

Status on 18 September 2026: **40 expected SMT outcomes obtained**: 27 universally
quantified properties discharged by an UNSAT negation, four satisfiable non-vacuity
witnesses, and nine satisfiable counterexamples to deliberately incorrect models.
See the [canonical evidence pointer](canonical.json) and the individual SMT-LIB
queries/results beside it. This is part of F24-2; it does **not** close G5.

The script covers the entire uint256 value domain, including `2**256-1`, rather than
enumerating a small balance range. Seller gross is overapproximated by every integer
between zero and value. Separate checks establish the bounds of
`floor(value * sellerShareBps / 10000)` for the full accepted BPS range.

For each fixed route rate (500 and 1500 BPS), it checks nonnegative bounded payouts,
whole-escrow conservation, the zero-or-one-unit Buyer rounding remainder, and complete
refund/release cases. Aggregate custody transitions check that exact-token settlement
and fee payment preserve the sum of principal plus unpaid fee liabilities, solvency,
and commutation of an existing independent fee claim with a settlement. The normal
SIN/stablecoin rates (150/250 BPS on Seller gross) also have payout/treasury-split
checks. Exact-token deposits and excess-only withdrawals preserve aggregate coverage.
In aggregate custody checks, `held_fee` means the total of newly created COMPANY,
ECOSYSTEM and DISPUTE claims, not only the Engine's `heldDisputeFee` field.

The model mutations calculate total dispute fees only on Seller gross, independently
round Buyer fees down, add an ordinary fee, discard held-fee liabilities, or fail to
consume a paid claim, or allow withdrawal of accounted funds. These are arithmetic-model sensitivity checks, not mutations of
deployed Solidity and not reports of current implementation defects.

## Reproduce

```powershell
.audit-tools/formal-v24-venv/Scripts/python.exe formal/atp-v24/economics/prove_economics.py
```

Each run writes a fresh timestamped directory under `runs`; the canonical pointer
changes only after all expected outcomes and final source/runner/baseline checks pass.
The isolated local Python environment contains Z3 5.1.0.0, installed from the official
PyPI Windows wheel with the SHA-256 pinned in [requirements](../toolchain/requirements.txt).
Acquisition metadata is retained under
[dependency retrieval](../../../audit/v24-comprehensive-2026-09-18/dependencies/retrieval.json).
Proof execution makes no network/RPC calls and sends no ATP source to an external
prover. Native Windows execution here is **not** an OS-enforced network sandbox.

## Exact boundary of the result

- The production source and the Z3 native library are hash-bound in the result.
  The reviewed [source baseline](source-baseline.json) must match all five files before
  and after execution. Source changes require renewed translation review. Additional
  snippet/BPS guards identify key expressions; snippet presence alone is not a proof
  that arbitrary surrounding source changes preserve the translation.
- The mathematics assumes `Math.mulDiv` computes the exact floor using its full
  product. Its assembly implementation, compiler code generation and EVM bytecode
  are not proved by this lane.
- Authorization, rate selection, snapshot authenticity, individual claim identity,
  fixed recipient enforcement, callback isolation and failure rollback are separate
  source/composition obligations. A mathematically valid transition is not proof that
  every Solidity path implements that transition.
- Aggregate custody starts from its stated accounting invariant and exact-token
  transfer semantics. It proves preservation in the model, not initialization of all
  production storage or unconditional solvency for arbitrary external token behavior.
- Any UNKNOWN, timeout or unexpected outcome makes the runner fail. No solver result
  is converted to PASS merely because a concrete counterexample was not found.

Required next linkage: source-import symbolic checks for Engine/Vault/Math and
composed Core/ACM/asset transitions, with the actual deployment assumptions. The
existing local tests are complementary evidence and do not replace these obligations.
