# Award harness read-only review — 18 September 2026

Disposition: **prepared obligations are coherent for the documented deterministic ERC-1271
fixture, but no proof result is established by this review**. A mixed concrete/symbolic Keccak
limitation and stronger non-vacuity evidence must be addressed when interpreting execution.
No production vulnerability or current incorrect assertion was established. This is a self-review
by the harness author, not an independent external audit.

Scope: the 13 predicates in `source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol`,
the imported authority and OpenZeppelin signature checker, and the locally installed Halmos
0.3.3 implementation. No compiler or prover was invoked. The review does not cover ACM
composition, settlement, ECDSA, real committee wallets, arbitrary authority implementations,
deployment bytecode, or whole-protocol security.

`inputs.json` binds 13 repository inputs and five installed Halmos source files. Their hashes
match the installed tool manifest. `halmos-source-excerpts.txt` retains exact numbered excerpts;
`capture_review.py` only reads files and hashes them. This capture precedes the separately planned
runner enhancement; subsequent runner versions need their own binding.

## Findings

### AHR-01 — symbolic suffix check can encounter a spurious hash counterexample

**Proof interpretation issue; execution not performed here.** Harness line 187 creates a canonical
two-tuple proof and appends a symbolic `uint8` byte. Its canonical proof is 320 bytes: 64 bytes of
top-level offsets plus two 128-byte dynamic tuples. Addresses and wallet tokens are fixed by the
fixture; the symbolic digest is not inside the proof. The resulting canonical proof is concrete,
whereas the appended proof is a symbolic 321-byte value.

Installed `halmos/sevm.py:1502` computes concrete Keccak when possible. At line 1510 it immediately
returns the digest for concrete preimages longer than 128 bytes, before registering that hash or
adding inverse constraints. Symbolic inputs instead receive a length-indexed uninterpreted hash
function, range restrictions, and local inverse axioms. Therefore those axioms need not relate the
symbolic 321-byte hash to this unregistered concrete 320-byte digest. The solver can potentially
assign them the same hash even though no corresponding concrete collision exists.

This is a source-level explanation of a possible **false counterexample**, not an observed execution
failure and not evidence that production accepts trailing bytes. `halmos/solve.py:596` refines
arithmetic abstractions; it does not concretely replay or refine Keccak. Even a model marked valid
by Halmos is not automatically a concrete Keccak witness.

Required interpretation: retain any failure/unknown as open, inspect its hash assignments, and
replay a candidate against real Keccak/EVM before calling it an authority bug. Do not suppress
the predicate or assume its desired inequality to manufacture a pass. A later separately bound
lane may exhaust all 256 concrete suffixes, or use a reviewed symbolic-preimage fixture with its
additional collision assumptions explicit. No such change was made during this review.

### AHR-02 — successful-path count alone is insufficient SAT evidence

**Non-vacuity evidence gap in the reviewed runner snapshot.** The worker checks that all 13 names
appear, exit codes pass, counterexamples are absent, `num_paths[1] > 0`, blocked paths are zero,
and no loop cutoffs or incomplete markers occur. Those are useful checks. Halmos itself reports
`REVERT_ALL` if no normal path exists.

However, `halmos/__main__.py:1125` increments the normal-path count without independently solving
that terminal path for satisfiability. `vm.assume` appends constraints (`cheatcodes.py:1119`);
normal-path counts must not be advertised as SAT witnesses for every desired branch. The current
harness assumptions are simple and visibly satisfiable (`pair/memberIndex < 3`, distinct digests,
wrong token unequal to the correct token); no contradictory assumption was found. This does not
replace execution evidence, including satisfiable successful paths for the positive pair branches.

The coordinator has assigned feasible terminal-path SAT observation to the runner agent. Its
implementation and results are outside this snapshot. Until recorded, non-vacuity remains a
release-evidence obligation. The positive pair test and positive controls after wallet restoration
are meaningful: an always-rejecting authority should fail them once their paths are shown feasible.

### AHR-03 — harness return recognizer is narrower than the real consumer

**Limited future mutation/coverage issue; no mismatch for the current authority.** Harness line 261
accepts only a 32-byte return and decodes `bytes4`. The production ACM uses the real
`SignatureChecker.isValidERC1271SignatureNow`, whose predicate permits return lengths of at least
32 bytes and compares the complete first ABI word to padded magic. The current Solidity authority
returns standard ABI `bytes4`, so its successful returns are exactly 32 bytes with canonical padding;
the existing predicates remain appropriate for this source.

Do not extrapolate them to an arbitrary replacement authority or a source mutant that returns
extra bytes or malformed padding. Such a mutant could be classified differently by the helper and
the real consumer. Consumer-equivalent return recognition belongs in a later composition or
replacement-authority lane, not a claim silently attached to this one.

## Confirmed scope and assumptions

- The actual production decoder, membership, duplicate check, both signature checks and canonical
  encoding comparison are imported. There is no copied authority implementation in the harness.
- All three member pairs and both orders are selected by satisfiable finite branches. Denial,
  revert and short return are exercised in either position for pair 1/2, with acceptance restored
  afterward. Arbitrary caller is passed through a supported `vm.prank(address)` to the next actual
  authority call; private helpers do not consume it. This supports caller independence within the
  fixture, not transaction-origin or real-wallet policy independence.
- All approving signatures are 32 bytes, deliberately failing the ECDSA length gate before the
  ERC-1271 fallback. Wallet tokens are public model inputs, not private keys. Wallet policies are
  configured by unrestricted fixture setters; this does not prove real wallet security.
- `check_DigestBinding` checks the digest forwarded to modeled wallets. It does not prove ACM
  EIP-712 construction, expiry, chain/atom/case/policy binding or replay protection.
- Symbolic Keccak is a length-indexed uninterpreted function. Halmos locally assumes invertibility
  of the **low 160 bits**, along with a nonzero hash and an upper bound of `2^256 - 2^64`
  (`sevm.py:1519` and `1542`). These are engine assumptions, not cryptographic theorems.
- Halmos generates a 256-bit ABI word for static parameters (`calldata.py:243`); compiled Solidity
  decoder checks constrain narrower integers, addresses and booleans. No dynamic argument is
  supplied to these 13 predicates: proof layouts and signature lengths are constructed by the
  harness. Thus a completed run is not a proof over all ABI byte strings, arbitrary signature
  lengths, gas exhaustion, malicious wallet code, constructor input or committee-hash correctness.
- One tuple, missing second signature, wrong token and one appended byte are selected malformed
  families. Negative checks intentionally allow either a revert or invalid magic. They do not
  prove a particular rejection reason or complete ABI canonicality.

## Required evidence before assigning a scoped checked label

Keep all 13 predicate results, current source/compiler/tool hashes and raw outputs. Establish
feasible positive terminal paths; retain unknowns, unsupported behavior, cutoffs and timeouts as
open. Classify any Keccak-dependent counterexample with concrete replay. Run the separately
planned staged membership, duplicate, second-signature and canonicality mutations to demonstrate
the assertions detect those omissions; this review neither creates nor runs those mutations.
Even completed evidence under these assumptions cannot close the whole-protocol formal gate.
