# Frozen v2.4 source-check runner

Prepare without compilation or solver execution:

```powershell
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --lane award --prepare-only
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --lane vault --prepare-only
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --lane composition --loop 64 --prepare-only
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --lane vault --check check_TwoAtomSharedLiabilityIsolation --prepare-only
```

Execute a previously prepared snapshot, or prepare and execute a fresh one:

```powershell
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --prepared <run-directory> --execute
python formal/atp-v24/toolchain/halmos/source-proof-runner.py --lane award --execute
```

Execution must be scheduled when the machine's other heavy compiler/prover lane is terminal.
The runner's Linux file lock prevents two instances of this runner from proving concurrently;
it does not schedule unrelated compiler processes.

`--check` accepts an exact declared function name and may be repeated. Discovery uses the captured
original harness bytes; the complete declared set, selected set and anchored Halmos regular expression
are recorded. Duplicate/unknown names and overloaded check names are rejected. The whole original
harness and all domains remain unchanged. A subset result makes no claim about unselected functions.
Selections cannot be changed when resuming a prepared snapshot.

## Snapshot and compilation boundary

The archive contains only current `src/**/*.sol`, `lib/**/*.sol`, the one selected harness,
`remappings.txt`, and a generated Foundry configuration. Each captured repository byte sequence
must match the starting hash manifest; the check list is extracted from those same captured harness
bytes. Starting and ending repository bindings must agree. Captured runner sources, tool manifests,
and the repository's original Foundry configuration are archived separately for review.

The input archive is extracted into a run-specific ext4 directory, verified against its manifest,
and mounted read-only in a private mount namespace. A preflight requires an actual `EROFS` write
failure and observes only a down loopback interface with no routes. No `.env`, key, credential or
unselected harness is included by the source allowlist.

The outer WSL worker starts with an empty environment, a newly created empty cache prefix,
`PYTHONDONTWRITEBYTECODE=1`, `PYTHONNOUSERSITE=1`, and `PYTHONUNBUFFERED=1`. Namespace Python processes
use another fresh empty prefix. Both prefixes are checked before and after; the preflight records the
interpreter's actual `sys.pycache_prefix`/write guard. Existing installed `.pyc` caches therefore are
not selected by these launches. This guard applies only to new runs; historical cache/source comparison
evidence does not retroactively attest which files were loaded by older processes.

The generated profile uses empty `src` and `script` entry directories and the selected harness's
directory as `test`. Copied production/library files are compiled only through that harness's imports.
Compiler settings are solc 0.8.24, optimizer 500, viaIR, Cancun, IPFS bytecode metadata and CBOR.
Build-info is enabled. Compiler outputs/cache and any SMT failure files are preserved in
`work-artifacts.tar.gz`; the canonical frozen source remains in `input.tar`.

## Bounds and acceptance

Defaults are one external solver at a time, two CPU cores, 1,024 MiB solver memory,
3,072 MiB address space **per process**, 120-second assertion timeout, 30-second normal-witness
timeout, and a 3,600-second total proof wall limit. The address-space limit is not an aggregate
cgroup memory guarantee. Loop unrolling defaults to two; any exercised incomplete loop rejects
acceptance. Width and depth are unlimited. Every Panic code is checked. Limits are recorded with
the full executed command, process ID, raw output and terminal status. Composition requires an explicit
loop bound of at least 64 because production and generated ABI/memory loops exceed the original default;
zero reported cutoffs is still required. Historical Award/Vault bounds remain unchanged.

A passing assertion JSON alone receives `ASSERTION_CHECKS_PASS_NONVACUITY_PENDING`. Final scoped
acceptance additionally requires the exact complete selected check set, positive normal path counts,
no blocked paths, no models, zero incomplete loops, no unsupported/unknown/error markers, and a
normal-terminal SAT model for each check. Timeouts and solver errors remain incomplete evidence.
Any counterexample keeps the whole lane failed, even if other checks pass.

Composition additionally records `requiredFiniteCaseCoverage: PENDING`: one feasible normal model per
selected function does not establish feasibility of every required finite business case. Scoped function
acceptance cannot close that separate coverage obligation. On whole-run timeout, Halmos may not retain
per-function structured results for its in-progress contract. Unbuffered raw verdicts and partial witness
files remain diagnostic evidence; neither missing verdicts nor normal witnesses may be promoted to PASS.

## Normal-path observer

The observer is a separately hash-bound Python entrypoint. It verifies the pinned Halmos version and
the reviewed `__main__.py`, `sevm.py` and `solve.py` hashes. It wraps `run_message` in memory and yields
each original `Exec` unchanged. No installed tool, production source, harness assertion or path
constraint is edited. A shared lock serializes upstream and observer external-solver invocations.

Witnesses require the selected `check_` signature/selector/calldata/target, call depth one, no callback,
no prior arbitrary transaction, and completed STOP/RETURN with no error. Setup and nested-call returns
are excluded. Normal path constraints are serialized using pinned `Path.to_smt2`; a separate query
uses upstream arithmetic refinement. No Keccak inequality or collision assumption is added to force
a result. Original/refined SMT, solver commands, stdout, stderr and SAT model outputs are hash-bound.

These witnesses establish existential feasibility **under the pinned Halmos symbolic model**. They
are not concrete EVM replays and do not prove that every explored normal candidate is feasible.
The reports retain Halmos's `[total, normal, blocked]` counts plus observer endpoint categories.
`total - normal - blocked` is explicitly not labelled an exact revert count: it can include
infeasible assertion or stuck candidates.

Manual review remains necessary for compiler warnings, harness assumptions, abstraction limitations,
and the substantive meaning of every claim. A scoped result is neither whole-protocol correctness
nor deployed-bytecode proof. Each run's terminal `worker-status.json`, `host-status.json` and
`artifact-hashes.json` are authoritative; historical prepare-only runs and failed runs remain retained.
