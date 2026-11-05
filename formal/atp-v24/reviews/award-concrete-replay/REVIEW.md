# Award concrete replay review — 18 September 2026

Disposition: **no substantive assertion or enumeration defect found in the reviewed preparation**.
No compiler, test or prover was run, and no execution result or generated archive is certified by
this review. This is a separate agent's review of the coordinator's replay wrapper/runner; the
reviewer previously authored the imported symbolic harness, so it is not an external audit.

The original `ArbitrationAwardAuthoritySourceProof.t.sol` hash remains
`531268db6a1144c62e5950f6c555bb0cce77c4ca44d3a187cab912cdc9b81bbc`, matching both its preparation
manifest and the prior award-harness review. The wrapper inherits the original contract and
does not override its setup, authority model, helper or assertion. At original lines 187–193,
each call authorizes the selected digest, constructs the canonical proof, requires canonical
acceptance, and then requires rejection of that proof with one appended byte.

The loop variable is `uint256`, starts at zero, continues while less than 256, and increments by
one; conversion to `uint8` therefore covers exactly 0 through 255 without overflow or omission.
The three parameterless tests invoke it with zero, maximum bytes32 and the named Keccak digest.
That is 768 digest/suffix combinations, plus the separate zero-digest/zero-suffix call. If any
positive or negative assertion fails, its entire Forge test fails; there is no catch, skip,
assumption, mocked hash, altered authority or relaxed assertion in the wrapper.

One interpretation limit matters: the solver did not supply a digest, and Halmos uses abstract
CREATE addresses. These tests therefore rerun the reported suffix against three concrete EVM
fixtures, rather than reconstructing the complete original SMT assignment and its raw proof
bytes. Passing them would establish those concrete cases and support investigating the identified
hash abstraction limitation. It would not by itself reproduce every solver assignment, prove
all environments/digests or convert the retained symbolic counterexample into a formal pass.
The replay README already preserves the finite scope and original failed symbolic result.

The runner's planned bindings are adequate to identify this finite local replay, subject to
checking the generated record after execution:

- Separate initially empty output/cache/source/script directories; selected replay test directory;
  environment allowlist, explicit local solc, offline Forge/compiler mode and FFI disabled. The
  record correctly disclaims OS network-namespace isolation.
- SHA256 inputs before/after include the wrapper, imported original harness, runner, Foundry
  configuration/remappings and every `src/` and `lib/` Solidity source. Forge and solc binaries are
  hashed before and checked after; Forge version, command and Foundry overrides are recorded.
- A zero Forge exit is insufficient by itself: four exact expected test names and `Success`
  statuses are required from the single returned suite. Unknown/missing tests or a nonzero exit
  prevent `CONCRETE_CASES_PASS`.
- The replay and authority compiler artifacts are retained as gzip files with both compressed
  and uncompressed hashes; compiler version and settings are recorded. Raw stdout/stderr hashes
  and the runner snapshot are retained. A source/binary change prevents a passing disposition.

The runner compiles from the live repository with before/after hash checks, not a frozen read-only
mount. The review has not tested the JSON parser, compiler invocation or archive production. The
eventual result must be checked against this review's exact original-harness and wrapper hashes,
and all four completed test records and both archive digests must be verified before reporting a
concrete pass. Absence of a completed result, including a post-processing exception, is incomplete
evidence. The review did not alter any coordinator files or retained symbolic evidence.
