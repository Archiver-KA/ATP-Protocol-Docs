# Independent review of the retained Vault run

Run `20260918T073138701317Z-vault` remains **INCOMPLETE_OR_FAILED**. The retained
evidence is internally consistent with a 3,600-second wall timeout. This review
ran no compiler, solver, symbolic test, retained execution script or network call,
and changed neither the run nor production/harness sources.

The [independent result](runs/20260920T141327503447Z/result.json) records 45 matching
evidence checks and no mismatch. SHA256:
`afec7a02997328f4ec8e5c026556afd16281f40363a3c72f9986655f5ebf9794`.
The standard-library-only [reviewer](review_run.py) can reproduce these checks.

## Observed outcomes

| Evidence | Disposition |
| --- | --- |
| Nine completed raw `[PASS]` lines | Admission role; exact Core; engine after role revocation; failed claim preserves liability/principal; fee claim at most once; held fee not withdrawable; mandatory payout failure stutters; overdistribution rejected; fixed claim recipient |
| `check_PrincipalAndThreeFeeLegsConserve` | Raw `[TIMEOUT]`, 181 explored endpoints; 11 retained assertion-query timeout SMT files |
| `check_TwoAtomSharedLiabilityIsolation` | Started: observer recorded endpoints and a normal witness. No completed verdict; two timeout queries, five shutdown-error queries and one pending query retained |
| `check_WrongEngineCannotSettle` | No observer entry or completed verdict; not observed as reached before interruption |

Worker exit is 124 with `wallTimeout=true`; Halmos JSON has exit 143 and an empty
`test_results` map. The pinned Halmos implementation writes a contract's results
only after that contract finishes; its SIGTERM handler writes exit `128 + 15`.
This explains why partial console lines survive without complete structured
per-function results. The nine raw PASS lines are **not** a successful full run
or newly accepted source-proof records.

No counterexample is printed in the retained output. This is a statement about
the output, **not proof that no counterexample exists**. In the pinned code,
`[TIMEOUT]` means at least one assertion solver returned unknown. Observer
`panicOrGlobalFailCandidates` counts potential assertion violations before
feasibility is decided; Principal's 148 such candidates are not 148 proven
counterexamples. The 11 normal SAT/model witnesses have matching hashes, raw
outputs and exact recorded query wrappers; they establish existential normal
paths under the symbolic model and do not discharge unresolved assertions.

## Binding checks and limits

All 111 current artifact-index entries and all 108 process-completion entries
match. Postprocessing preserved the original entries and added only the prior
index, derivation script and partial-outcome report. All 363 captured input
files match the input manifest and both frozen-input records. Source/remapping
path sets and hashes match the repository baseline; captured harness names
match the exact 12-check selection. The archived harness hash is
`039ade305a0c7c2ca5e409fc6077853e9013105625c22ee422c33dfa945c3873`.

The recorded 4,338 tool files and 1,028 symlinks match their pinned manifests and
before/after records. Archived runner/tool controls also match the baseline.
The retained compiler input contains 34 sources and 40 contracts; its source
contents match captured bytes, permitting only Foundry's recorded CRLF-to-LF
representation, with solc 0.8.24, optimizer 500, viaIR, Cancun and IPFS/CBOR
metadata. This inspects retained compilation evidence; it is not a recompilation
or proof of deployed bytecode.

The work archive SHA256 is
`0252938047b5aba3841b7e31576c5ae679be4d58ad143fe01f912b6e2a16013c`;
raw output is `85df49533febf1cbc7592dbde6e0ff2bb2af2e4c63047b6ecd0c1509807a0341`.
The machine-readable review binds every retained file before and after review.

Tool equality here compares retained records; it does not attest historical
module loading. This run predates fresh Python cache-prefix isolation. The
earlier [183-cache code-equivalence review](../halmos-observer/REVIEW.md) found no
semantic mismatch, but does not retroactively attest every import. No full-suite,
whole-protocol, deployed-behavior or liveness conclusion follows from this review.
