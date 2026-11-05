# Independent bounded review of Halmos source-proof acceptance

The reviewed observer correctly binds its normal-path witness to the selected completed
top-level check, serializes the actual uncached path conditions, and applies the pinned
Halmos arithmetic refinement to a separate SMT string. Fourteen independent lightweight
controls passed. This review found two execution-evidence binding issues: the captured-byte
gap has been fixed; excluded Python bytecode caches still require the planned fresh-prefix
guard. No Solidity compilation, symbolic proof or external solver process was run for this review.

## Findings

### HOBS-01 — Captured snapshot bytes not compared directly with the starting baseline — fixed

The original preparer (`0a3f970ee06ad6533c0ee7e8ab4ca2d37528e54d5285a3021b091b388de30127`)
read live source bytes after computing the starting repository hashes, but only compared
the live hashes again at the end. A source changing during capture and then restoring could
therefore leave the captured archive different from the claimed before/after baseline.
The declared check list was also read separately from the captured harness.

The corrected preparer
`0c4f854b608718e9dc85749b415783f24084622568cdebdef2540294e07176e9` captures repository inputs
once, directly requires their digests to equal the initial manifest, and derives check names
from those captured harness bytes. It also saves captured runner/tool-binding files and the
original repository Foundry configuration. Inspection confirms the correction is in `prepare`.

The already completed Award run used the old preparer, so this review separately compared
its actual archive against its recorded repository baseline. All source/remapping hashes,
source path sets, captured runner hashes, check names and generated Foundry configuration
match. Thus the specific race did not affect that retained snapshot. This is a direct
artifact check, not a retrospective assertion that the old code enforced the missing guard.

### HOBS-02 — Excluded `.pyc` files can be imported despite source hash pins — correction pending

`tool_binding` excludes `__pycache__`, while the launch environment sets
`PYTHONDONTWRITEBYTECODE=1`. That setting and Python `-B` prevent writes; they do not prevent
imports from existing timestamp-valid caches. Therefore the source-file hash checks alone
do not bind every executed runtime/dependency module when those caches are excluded.

The isolated [cache control](pyc-controls/20260918T073626457087Z/result.json) compiled a tiny
fixture with value A, replaced its source with same-size value B at the same timestamp, and
observed A under `-B` plus `PYTHONDONTWRITEBYTECODE=1`. A new empty
`PYTHONPYCACHEPREFIX` selected source value B. The fixture changed only review-owned files.

[Current inventory](cache-inventory.json) records 183 runtime/venv cache files. **No cache
exists for Halmos `__main__`, `sevm` or `solve` at this inspection**. The sole Halmos cache is
`__init__.cpython-312.pyc`, SHA256
`baedc26745ebd804c28871fbce111010f3a0d91b3f0ade1f47af89900c53dbf9`.
This is a binding gap, not evidence that a mismatched cache was actually loaded or that the
retained result is false. The inventory does not establish which files a prior process loaded.

On the parent's request, a separate [read-only code-object comparison](cache-source-comparisons/20260918T073954948258Z/result.json)
checked **all 183 caches** against actual pinned source using the selected CPython interpreter,
each cache's optimization level and cached compile filename. Every noncallable `co_*` attribute
and nested constant matched recursively; all source pins and Python magic bytes matched;
there were no source/cache changes or path-set changes during the comparison. Result SHA256:
`12f11fac787d4926adb06180aeb9111b6d76876efb9f0abd456632a3311f60de`.
No installed semantic cache mismatch was found. This establishes current code equivalence,
not retroactive attestation of modules loaded by a past process, and does not remove the need
for the fresh-prefix guard in future runs.

The author has queued a fresh, empty per-run cache prefix for both the outer WSL worker and
the nested isolated observer, retaining disabled writes and checking that the prefix remains
empty. Live Vault execution is intentionally unchanged. This review does not mark that
correction verified before it is applied and inspected.

## Acceptance and formulation review

- **Endpoint selection:** wrapping `entry.run_message` observes original returned Exec objects
  and yields those same objects. The binding checks depth 1, no callback, zero prior transaction
  depth, selected function info/selector/calldata, CALL scheme and target. Completed normal
  witnesses additionally require STOP or RETURN with no error. A successful nested subcall
  alone cannot meet this condition.
- **Classification:** panic/global failure, stuck, error-terminal, then normal classification
  agrees with pinned `__main__.py` lines 1087–1125. Global failure uses the upstream recursive
  check. Ordinary error terminals are not labeled exact revert counts. Counts are cross-checked
  against Halmos's tuple, and setup/test loop warnings remain rejection conditions.
- **Actual constraints:** pinned `Path.to_smt2`, `sevm.py` lines 869–910, serializes every entry
  in `path.conditions` into a fresh solver. Both true and false bookkeeping flags are retained.
  The observer rejects cached-solver mode, avoiding disabled tracking-literal implications;
  it checks the original conditions are unchanged after serialization/refinement.
- **Refinement:** pinned `solve.refine`, lines 596–615, replaces arithmetic abstractions with
  bit-vector multiplication/division/remainder, including EVM division-by-zero behavior. The
  observer rejects remaining `f_evm_` declarations. It adds no equality assumptions for symbolic
  hashes. SAT remains a claim under Halmos's symbolic model, not a concrete EVM/hash witness.
- **Nonvacuity:** SAT is checked on a completed normal path; the same refined query is then run
  with a model request. Raw SMT/stdout/stderr and hashes are retained. Unknown, timeout, nonzero
  witness status, errors, missing model or a witness-attempt bound cannot become acceptance.
  One feasible normal path per check establishes existential feasibility, not coverage of every
  business scenario or arbitrary transaction sequence.
- **Assertion outcomes:** the worker requires the exact suite and check set, zero reported
  counterexamples (including upstream invalid-model candidates), successful normal paths,
  no blocked paths and no bounded loops. Process/JSON failures and raw incomplete markers
  remain failures even if a normal SAT witness exists.
- **Isolation/binding:** source archive paths and hashes are checked; the input is mounted
  read-only in a private mount namespace, networking is isolated, and before/after source/tool
  records are retained. Host repository consistency and captured inputs are separate checks.
  The Python-cache limitation above is not hidden by these controls.

## Independent retained-run checks

[Cached Award review](cached-run-reviews/20260918T073405390065Z/result.json), SHA256
`f3b322df8fdf727cbbcde154937b27c8f05ebca3b20ee66685f2c6ef10be540e`, independently reads run
`20260918T072829876525Z-award` without rewriting it. Every one of the 13 normal witness check
and model SMT files is exactly the pinned refinement of its recorded original path SMT plus
the documented solver commands; all hashes match, with no extra assumptions or unrefined
arithmetic declarations. All inspected files remained unchanged.

The observed trailing-byte counterexample correctly leaves that Award suite
`INCOMPLETE_OR_FAILED` despite 13 normal SAT witnesses. This review reproduced the worker's
rejection from the preserved result and logs; it did not rerun the counterexample or decide
the underlying protocol specification question.

The [14-control result](runs/20260918T073218787243Z/result.json), SHA256
`e7f23ab77b9e6023aa8b4ff9a2efe42290951aacb4af61aa45a752819bfcdd61`, includes exact source
snapshots and these reviewed hashes:

| File | SHA256 |
| --- | --- |
| observer | `3b8811d4603958c30ae39ab1faf0a935742b361aff1f8b98df13b96408a92a9b` |
| worker | `35acbed243dbcd283c147cb5c64bf8957d6f696c2673fca91c1420539e08ef69` |
| corrected preparer | `0c4f854b608718e9dc85749b415783f24084622568cdebdef2540294e07176e9` |
| namespace entry | `1c0ecb0dd447e29967ca5d2d750a78d532c8dee5ff50026313b78710534b3d1f` |
| Halmos `__main__.py` | `49adc2f633fd56d3900c8990bdd99de26e25314716f31c1e9f7d4b16d9296876` |
| Halmos `sevm.py` | `89c29b200c4e94ef4321243d6eb801d1c4b36ca9504f1d822cfd0bcbd5e0edc4` |
| Halmos `solve.py` | `bf481deb6a8d82c35cec80354162556c4eb025fa42bf92bfa15d7b7a567f175a` |

This is a bounded observer/acceptance review. Synthetic fixtures are not source-proof evidence.
It does not certify Halmos, solc, cryptographic abstractions, the full ATP protocol, deployed
bytecode, liveness, or the complete correctness and coverage of the Solidity harnesses.
