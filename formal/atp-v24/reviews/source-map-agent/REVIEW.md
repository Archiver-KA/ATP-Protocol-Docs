# Independent bounded review of economics and dependency evidence

18 September 2026. Reviewer scope: formulation, assumptions, vacuity, source-link limitations,
compiler-advisory source graph and cached OpenZeppelin provenance. This is an independent
agent review of the listed artifacts, not an independent organization audit or a whole-protocol
security certification. No canonical evidence, Solidity source or compiler artifacts were edited.

## Replayed evidence

[review_evidence.py](review_evidence.py) writes only this directory. Its [replay.json](replay.json)
binds the exact input hashes and records these observations:

- All 40 cached economics query hashes match their recorded evidence. Replaying them locally
  yields all 40 expected results: 27 UNSAT obligations and 13 SAT witnesses/model mutations.
- For each query, solving its assumptions without the final violation/witness assertion returns
  SAT. None of the recorded obligations is discharged through contradictory premises.
- The current Engine expressions agree with the mathematical dispute and ordinary fee formulas.
  Quantifying over every `0 <= sellerGross <= value <= 2**256 - 1` safely overapproximates actual
  gross amounts. Z3 integer division is the floor operation here because every denominator is
  positive and the relevant numerators are nonnegative.
- Custody invariants are conditional inductive arithmetic obligations. The assumptions imply
  bounded initial principal, outstanding fees and accounted liability; exact successful transfers
  preserve those quantities in the model. The model does not prove token behavior, correct
  initialization, per-claim identity, caller authorization, reentrancy isolation or EVM rollback.
- The full-product bound does not prove the OpenZeppelin `Math.mulDiv` assembly. The README's
  explicit mathematical-helper and source-refinement limits are appropriate.
- All 33 compiled OpenZeppelin source files match the retained release archive after line-ending
  normalization. The closure contains no source Yul function definition, no raw
  `sload`/`sstore`/`tload`/`tstore` site and no internal-function-pointer variable declaration.

The cached compiler bug descriptions and OpenZeppelin advisory ranges support the narrow manual
review conclusions for the inspected settings/version. Source graph applicability remains
conditional on the AST/output and generated-helper limitations explicitly stated in the review.

## Corrections reported to the root agent

1. **Two actual source-call edges were omitted.** The dependency analyzer visits `fn.body` but
   not modifier argument expressions. This misses `AccessControl.grantRole -> getRoleAdmin` and
   `AccessControl.revokeRole -> getRoleAdmin`. `getRoleAdmin` only reads its mapping, so these
   edges do not create recursion in this candidate. The claimed graph completeness/count still
   needs correction: visit modifier/constructor argument expressions and record the resulting
   graph. A future omitted modifier argument could matter to a recursion conclusion.

2. **The cached OpenZeppelin archive was not acquisition-pinned by the analyzer.** The reviewed
   script accepts any existing file at its archive path, records its hash and associates the
   hard-coded official URL with it. `retrieval.json` has catalog/PyPI entries but no archive
   acquisition row. The 33 normalized comparisons are valid comparisons to the retained cache;
   they alone do not authenticate that cache's origin. Bind an independently acquired archive
   hash and record acquisition/revalidation honestly, without inventing an earlier timestamp.
   Bind the analyzer and catalog/advisory input hashes in the applicability result as well.

3. **The original economics translation guard was too weak for future reruns.** It checked
   snippets but not the value of `ATPTypes.BPS_DENOMINATOR`; added arithmetic could also leave
   every old snippet present. The root subsequently added an exact five-source hash baseline
   and an explicit 10,000 BPS guard. The guarded successful run at
   `runs/20260918T065002216307Z/result.json` has exactly the same 40 query hashes as this review's
   replayed set. Its result hash was
   `3d88ac79ba178d9c9093f72fe7e2d309643c8d65eeaf87d25b7a95300b8c9034`, and its runner hash was
   `736c2b70db85b296b2381c5ec56cb54b2a19e16e610730fca437e9a9f3178497` when checked.

4. **Recheck the source freeze before publishing a successful result.** The guarded runner
   initially checked source hashes before solving, then re-read hashes/snapshots at the end
   without requiring equality to the starting baseline. A concurrent edit could bind a final
   result to different source or runner bytes. This is a reproducibility safeguard; the inspected
   successful run's source hashes matched the reviewed baseline. Capture runner/baseline bytes
   at start and reject source drift before writing PASS/canonical pointers.

5. **Clarify the custody model's `held_fee` mapping.** For C01/C03 it must denote the sum of all
   newly created COMPANY, ECOSYSTEM and DISPUTE claims, rather than only the Engine field named
   `heldDisputeFee`. Vault retains all three fee kinds and subtracts only party principal. The
   generic theorem allows that sum, so this is a documentation/linkage clarification, not an
   arithmetic counterexample.

6. **One economics README link escaped the workspace.** The retrieval link used four parent
   segments; three are correct. The root has corrected this link.

These are evidence/mapping corrections. No production arithmetic defect was identified by this
bounded review. Their remediation does not close source/bytecode refinement or G5.

## Original reviewed hashes

| Artifact | SHA-256 |
|---|---|
| economics/prove_economics.py | `4dab5900660d90664ee165d85c1ff25dc2efdf27d03785c6d0be82fdea7f6dcb` |
| economics/README.md | `29e1f8c3512085f7fc42b1d5ff5d9433dfa9f711cb517898d50086d754a69c80` |
| economics/evidence-full-rates/result.json | `be7b59bdd4d0aaf56d47c6dbe07759b459c82816167e810f62d072d872acd565` |
| dependencies/review_dependencies.py | `2fc835f52f9f2afa951e905ea6d81250dd676c1f7298c9bb201de5878cd468a6` |
| dependencies/REVIEW.md | `4e72a8aa798316bc67a7c4b4eea307ae23c6aa7992d887d420d8ef00748a72c8` |
| dependencies/applicability-evidence.json | `fa5ad02f5e8cfc348ba28a0f2e29ffe5054bddd7db296c55662302fbc1a7ad85` |

Subsequent root changes require their own updated bindings. The replay record intentionally
describes the cached query set reviewed here and does not overwrite the root's canonical results.

## Fix verification addendum — 18 September 2026, 06:55 UTC

All six corrections above are addressed in the inspected revisions. This close-out was read-only:
no solver, compiler or protocol tests were rerun. [close-out.json](close-out.json) records 14
successful file/result binding checks and exact updated hashes.

- The dependency analyzer walks complete function nodes, including modifier arguments. Updated
  evidence and its README record 491 internal edges, with no unresolved internal calls or cycles.
- The archive's fresh HTTPS re-acquisition is explicitly timestamped as a new check, matches the
  retained bytes, and has an enforced fixed SHA-256. Acquisition records, raw public inputs and
  the analyzer itself are now bound in the applicability evidence.
- Economics checks all five approved source hashes before and after solving, captures the
  initial runner/baseline bytes, and rejects source/runner/baseline drift before publishing PASS
  or changing its canonical pointer. The 10,000 BPS guard remains explicit.
- The README link is corrected, and both documentation and result assumptions define `held_fee`
  as the sum of newly created COMPANY, ECOSYSTEM and DISPUTE claims.
- Canonical run `runs/20260918T065326765816Z/result.json` has 40 expected outcomes and the exact
  same 40 SMT query hashes as the independently replayed set. Source, runner, snapshot, baseline
  and canonical pointer hashes all match. Result SHA-256:
  `6d0364a1987ddc92e6309c580a2819d39f39aa8be701d37eee7aacac8cc50fde`.
- Corrected dependency evidence SHA-256:
  `37530c899dc7bf7a6d87019b2aa708d76a8d7d6ed5613483c34b4fcf9315adbf`.

No correction from this bounded review remains open. The original model/source/bytecode scope
limits still apply; this close-out does not discharge G5 or certify the whole protocol.
