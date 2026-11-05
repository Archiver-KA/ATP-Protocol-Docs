# Concrete companion for the six composition predicates

The retained execution `runs/20260920T140932844062Z` completed **25/25 concrete tests**.
Its original runner result remains **INCOMPLETE_OR_FAILED** because the artifact validator
rejected Foundry's source-only `console2` import-alias artifact. A separate supplemental
revalidation checks the original archives and raw results with the corrected strict classifier;
it does not rerun compilation or the EVM. See the retained revalidation section below.

Preparation manifests describe unexecuted snapshots of the then-current runner. The preparation
binder itself launches no compiler, test runner or prover.

[DisputeCompositionV24ConcreteReplay.t.sol](DisputeCompositionV24ConcreteReplay.t.sol) imports
and inherits the [unchanged composition harness](../source-proof-composition/DisputeCompositionV24SourceProof.t.sol),
SHA256 `4d9b9100468105a91bfc8472b6f726dccde3dfcdfe9c7cd2375d726cc1bae328`.
It declares exactly 25 zero-argument `test_` wrappers. Each calls one original `check_`
predicate with concrete selectors. No assertion, assumption, environment model, time logic or
settlement logic is copied or weakened. The inherited `setUp` is neither overridden nor called
manually: each independently executed Foundry test receives a fresh inherited fixture.

## Exact case inventory

| Predicate | Concrete arguments | Tests |
| --- | --- | ---: |
| First finality | `awardFirst = false / true` | 2 |
| Second-payout rollback and same-package retry | `byAward = false / true` | 2 |
| Failed fee claim independent of finality | `byAward = false / true`, fixed keeper `address(0xC1A1)` | 2 |
| Mixed-route Tn closure | `sellerRoute = false / true`, each with boundary `0 / 1 / 2` | 6 |
| Award Tf eligibility and endpoint | boundary `0 / 1 / 2`, each with endpoint `0 / 1 / 2` | 9 |
| Strict expiry and replacement package | `byAward = false / true`, each with `exactlyExpired = false / true` | 4 |
| **Total** | | **25** |

Boundary 0/1/2 means deadline−1, deadline, deadline+1. Endpoint 0/1/2 means refund, split,
release. Expiry uses expiry−1 and exact expiry. Before-Tf and exact-expiry cases retain their
original rejection assertions and subsequent successful retry/replacement; second-payout and
failed-fee-claim cases retain both the failed attempt and successful retry. There is no loop
that reuses or reinitializes a fixture across cases.

The manifest lists every wrapper name, original predicate and argument expression. Inherited
`check_` functions remain symbolic-harness entrypoints; only these 25 `test_` functions belong
to the concrete companion's intended test selection.

## What later execution can establish

If all 25 independently selected tests compile and pass under a separately frozen Foundry
run, they provide concrete feasibility witnesses for the listed finite route/time/endpoint
cases with all original assertions intact. Test execution must retain exact source/tool and
compiler settings, the complete 25-test selection, fresh fixtures, individual outcomes and
failure logs. Preparation manifests retain **NOT_RUN** because they do not execute cases;
the separate timestamped execution/revalidation evidence records actual outcomes.

The fee-claim caller is fixed to one keeper in this companion. The original predicate's
arbitrary `claimCaller` address domain remains symbolic-only scope; these two concrete calls
do not prove it for other callers. The base harness's one configuration, one Atom, fixed amount,
asset quantities, honest ERC-1271 wallets and exact token limitations also remain unchanged.

Concrete witnesses do not turn any Halmos failure, counterexample, timeout, unknown, loop cutoff
or missing coverage into a pass. They do not replace symbolic assertions, prove all inputs,
certify the hash model or establish deployed behavior. The prior observation of one normal
SAT path per symbolic predicate remains distinct from this future case-by-case concrete evidence.

## Preparation binding

`python formal/atp-v24/source-proof-composition-replay/bind_preparation.py` performs local reads
and writes only a timestamped preparation manifest plus its pointer. It checks the unchanged
base harness pin, exact wrapper inventory/bodies and preparation source bindings. It does not
invoke a compiler, test runner or prover.

`preparation.json` points to the exact timestamped manifest, which records companion files,
the inherited preparation manifest, current production/dependency/configuration bindings and
all 25 cases. This is preparation evidence, not successful execution evidence. A future runner
must separately freeze the full transitive build input and execute the intended companion contract.

## Prepared serial runner

The current `run_replay.py` includes the strict source-only-alias correction. Its modes are:

```powershell
# Local validation and a frozen input snapshot; does not start either tool:
python formal/atp-v24/source-proof-composition-replay/run_replay.py --validate-only
# Pinned Forge and solc --version only; no compilation or tests:
python formal/atp-v24/source-proof-composition-replay/run_replay.py --preflight
# Only after the coordinator grants the sole heavy execution slot:
python formal/atp-v24/source-proof-composition-replay/run_replay.py --run --confirm-serial-slot
```

The runner pins native Windows Forge 1.5.1 and solc 0.8.24 by SHA256 in
`runner-inputs.json`. It captures every regular file under `src` and `lib`, both
harnesses, remappings, the original repository configuration and all preparation
controls. Captured bytes must match their initial hashes and the preparation
manifest; all paths, source/settings/control bytes and both tool binaries are
checked again after completion. Symlinks and paths escaping the repository are
rejected. The companion and base harness are not rewritten.

Each invocation creates a timestamped `runs` directory, stages captured build
inputs and uses an explicit local Foundry configuration: optimizer 500 runs,
viaIR, Cancun, IPFS metadata with CBOR, offline mode, disabled FFI, and one
thread. The child environment is cleared, with child-only `USERPROFILE`,
`APPDATA`, `LOCALAPPDATA` and temporary directories isolated within the run.
The parent environment is never changed; `HOME` and `CODEX_HOME` are not set.
Existing user-global `.foundry/foundry.toml` is rejected and checked again after
completion. An existing repository-root `.env` causes refusal without reading
its contents. The staged workspace has an intentionally empty `.env` to prevent
dotenv's upward search from loading an ancestor file. No RPC, fork, signing or
broadcast arguments are supplied. This is native offline execution, **not an OS
network namespace**.

`windows_job.py` creates an owned Windows Job Object with kill-on-close, starts
the child suspended, assigns it to that job and then resumes it. The job is
terminated on timeout or controller cancellation; unrelated processes are not
targeted. The default execution timeout is 3,600 seconds, configurable with
`--timeout-seconds` from 60 through 7,200 seconds. Version calls have separate
30-second limits. The serial-slot flag is the caller's scheduling assertion;
an exclusive companion-local lock prevents duplicate runner invocations, but
does not detect other agents' compiler processes.

Acceptance requires exactly the pinned companion suite, exactly the 25 full
test signatures from the preparation manifest, and `Success` for every test.
Every compiled artifact and full build-info is checked for compiler/settings
and source identity. Compiler source contents must match staged bytes; when
Foundry uses LF for CRLF source files, that precise representation difference
is recorded. Every compiler-output contract must have exactly one artifact.
An artifact without raw metadata is accepted only as a separately reported
source-only named-import alias: exact empty ABI and bytecode/link maps; exact
source id/AST match to one full compiler output; no compiled contract for that
source; pragma/import-only top-level nodes; a singular named import whose local
export, foreign declaration id, imported source unit and exported compiled
contract/library all agree. A real contract with omitted metadata still fails.
Source-only aliases are archived and counted separately from compiled contracts.

The evidence preserves runner/helper snapshots, original and staged input
archives, commands, version output, raw test stdout/stderr, before/after
bindings, and **all files** in compiled `out` and `cache` as a tar.gz archive.
The helper executes directly from captured source bytes without importing a
cached `.pyc`. Failure, timeout and caught crashes produce a failed/incomplete
result with the reason and retained artifacts. A controller terminated before
finalization leaves its initial `INCOMPLETE_RUN_NOT_ACCEPTED` record; it cannot
be treated as a pass. No successful canonical pointer is written and no Halmos
disposition is changed.

## Retained execution and supplemental revalidation

The original failed report has SHA256
`ddf629ab642c5036f1e24940aac9c69773e0523ff55eb96f375b6c7b7237b20d`;
raw Forge output has SHA256
`4bef57b0b6b80e34f3c6beaad47f99c8a2e0c31fafd12935de31f133a8e763d8`.
The original report, files and archives are preserved unchanged.

`python formal/atp-v24/source-proof-composition-replay/revalidate_retained.py`
performs only local retained-artifact checks. It writes a new timestamped
`revalidations` result, snapshots its validator code and copies the original
failed report for reference. It checks the exact original result/output pins,
every archived input/control/output member, original and current retained
workspace hashes, original preparation and tool/version bindings, current
source/tool before/after hashes, compiler settings and all 25 exact successes.
The 88 compiled contracts remain subject to normal metadata validation; the
single `console2` alias is separately classified against compiler AST evidence.

`test_artifact_alias.py` supplies positive and negative controls for the alias
classifier, including nonempty bytecodes/ABI/link maps, wrong source id/AST,
incorrect import/export references, undeclared foreign targets and a real
contract with metadata removed, including one artificially emptied afterward.
The nine controls passed. These controls run no compiler, EVM or solver.

Supplemental status `RETAINED_CONCRETE_25_CASES_REVALIDATED` is a validation of the
retained successful concrete execution. It does not relabel the original failed
runner report, imply a new execution, alter Halmos results or prove arbitrary
caller/transaction inputs. Every original harness assertion remains unchanged.

The [completed supplemental result](revalidations/20260920T142647553215Z/result.json)
has SHA256 `09629a6357255db12936bf805cb01eabf4248ceae8cbe85d455050b855dd7869`.
