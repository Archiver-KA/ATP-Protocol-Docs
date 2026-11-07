# Concrete replay of the award suffix finding

Status: **CONCRETE_CASES_PASS**, executed 18 September 2026 and integrity
rechecked against current sources on 20 September 2026.

The [bound result](runs/20260918T083320896153Z/result.json) records four successful
tests, 768 suffix/digest combinations plus the zero-suffix replay, in 29.906 seconds.
Every recorded artifact hash matches, source/tool before-after bindings agree,
and the 365 bound source/config/runner files have no current drift. This result
does not change the original symbolic counterexample or establish a formal PASS.

The first source-import Halmos run retained one counterexample for
`check_TrailingByteRejected(bytes32,uint8)`: suffix zero; digest was absent from
the solver's reported input model. Its other 12 predicates passed under the
recorded model, with normal-terminal SAT witnesses. The whole run remains failed.

The [prior model review](../reviews/award-harness/REVIEW.md) explains a possible
cause: concrete 320-byte proof hashing and symbolic 321-byte hashing are not
linked by Halmos's usual hash-size axioms in this case. This is a prediction to
check, not grounds to discard the counterexample without execution evidence.

[The companion test](ArbitrationAwardAuthorityConcreteReplay.t.sol) imports the
unchanged original harness and its production authority. It replays suffix zero
with digest zero, then enumerates every possible single-byte suffix with each of
three fixed digests (zero, maximum and a named hash). Every invocation requires
the canonical proof to pass before the suffixed proof is rejected.

This is finite concrete EVM testing using real Keccak. If it passes, suffix zero
does not cause the reported failure in this concrete fixture, and all 256 suffix
values are rejected for the three chosen digests. The solver omitted the digest
from its reported model and uses abstract CREATE addresses; this is not a complete
replay of every SMT state assignment. It does not prove arbitrary proof bytes,
all digests/environments, collision resistance, or source/EVM refinement. It will
not overwrite the original symbolic failure or relabel it as a formal PASS.

The original preparation and independent pre-execution review are retained.
Raw Forge output, source/tool bindings, runner snapshot, selected compiler
artifacts and the complete work archive are preserved in the run directory.
Production source and the original symbolic predicate remain unchanged.
