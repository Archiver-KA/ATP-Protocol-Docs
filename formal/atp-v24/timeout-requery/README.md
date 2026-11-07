# Vault timeout re-decision lane (F24-2/F24-4 continuation)

Date: 6 November 2026. Status: **PARTIAL — 13 of 16 retained timeout queries UNSAT; 3 OPEN; 0 SAT**
(counts from the recorded run linked below).

## Why this lane exists

Two retained source-import Halmos executions over the unchanged `EscrowVault` harness ended
with `[TIMEOUT]` (Halmos exit code 2 for the check):

| Retained execution | Check | Halmos outcome |
|---|---|---|
| `20260918T073138701317Z-vault` | `check_PrincipalAndThreeFeeLegsConserve` | `[TIMEOUT]`, 181 paths, 11 unknown assertion queries |
| `20260918T073138701317Z-vault` | `check_TwoAtomSharedLiabilityIsolation` | interrupted by the 3,600 s wall cap, 2 unknown queries retained |
| `20260920T141712110009Z-vault` | `check_TwoAtomSharedLiabilityIsolation` | **executed 6 November 2026**: `[TIMEOUT]`, 88 paths (24 normal, 0 blocked), 3 unknown queries, 1,698 s, no wall timeout, no counterexample model |

The 6 November execution was the previously prepared-but-never-executed snapshot
`20260920T141712110009Z-vault`. Its frozen 363-file input, tool bindings and Python cache
prefixes were unchanged before and after execution (`worker-status.json`). Its runner status
remains **INCOMPLETE_OR_FAILED** and is not relabelled here.

In the pinned Halmos 0.3.3 (`__main__.py`, SHA-256 `49adc2f6…`), a check is `[TIMEOUT]` only
when no assertion query returned `sat` or an error and at least one returned `unknown`; every
`unknown` query is written verbatim to `tmp/<check>-<id>-timeout/<path>.smt2`. Those files are
retained inside each run's hash-bound `work-artifacts.tar.gz`. Re-deciding exactly those queries
therefore addresses the only open assertion obligations of these two checks **within Halmos's
recorded symbolic model**.

## Method

[`requery.py`](requery.py):

1. verifies each run's `work-artifacts.tar.gz` against that run's own `artifact-hashes.json`;
2. extracts every `tmp/*-timeout/*.smt2` member byte-for-byte to WSL scratch and records its
   SHA-256;
3. submits each **unchanged** query to the pinned solvers already installed in the Halmos
   environment — Yices 2.6.4 (`yices-smt2`) first, then Z3 4.12.6 — with a per-query limit;
4. records verdict, time, solver path/hash and stdout digest, and checks that all 34 production
   `src/**/*.sol` files are unchanged before and after.

Queries are `QF_AUFBV`, each with one `(check-sat)`. No query, assumption, Keccak axiom or
production/harness file is changed. `unsat` means the specific violation candidate is
infeasible under the recorded symbolic path condition. `sat` would be a candidate counterexample
that needs concrete replay. A solver timeout stays **OPEN**.

## Results

First pass: 900 s per solver, 3 parallel jobs —
[`runs/20261106T150450Z/result.json`](runs/20261106T150450Z/result.json).

| Check (retained run) | Queries | UNSAT | OPEN |
|---|---:|---:|---:|
| PrincipalAndThreeFeeLegsConserve (18 Sep) | 11 | 10 | 1 (`178.smt2`) |
| TwoAtomSharedLiabilityIsolation (18 Sep) | 2 | 1 | 1 (`78.smt2`) |
| TwoAtomSharedLiabilityIsolation (6 Nov) | 3 | 2 | 1 (`65.smt2`) |
| **Total** | **16** | **13** | **3** |

Yices decided 12 queries in 0.2–83 s and `80.smt2` in 398 s; Z3 had previously returned unknown
on all 16 at Halmos's 120 s assertion limit. No query returned `sat`.

A second pass on only the three open queries (3,600 s per solver, Yices then Z3, started
6 November 2026 ≈15:16 UTC with `--only`) was still running when this record was committed;
Yices had not decided any of them after 49 minutes. Its result will be a new
`runs/<UTC>/result.json` with `selection` listing the three members. Until such a record shows
`unsat`, the three queries remain **OPEN** and both Halmos checks remain unproved.

## What this does and does not establish

- It removes 13 unknown assertion obligations from the two timeout checks. It does **not** turn
  either Halmos run into a PASS: the remaining open queries, the original runner status and the
  fact that path exploration was not repeated all stand.
- `78.smt2` (18 Sep) and `65.smt2` (6 Nov) are the same `TwoAtom` path family under two
  executions; their byte hashes differ, so they are counted separately.
- Concrete companions already cover selected cases:
  [43 Vault boundary witnesses](../source-proof-vault-replay/README.md) and
  [25 composition cases](../source-proof-composition-replay/README.md).
- The token model remains exact and synchronous; fee-on-transfer, rebasing, hooks, blacklist and
  pause behaviour are outside this lane. G5 remains **BLOCKED**.

## Reproduce

```powershell
wsl.exe -d Ubuntu -- bash -lc "cd /mnt/c/Sinera/ATP/formal/atp-v24/timeout-requery && PYTHONDONTWRITEBYTECODE=1 /home/orina/.local/share/atp-halmos-v24/venv/bin/python requery.py --timeout 900 --jobs 3 --order yices,z3"
```

Each invocation writes a new timestamped `runs/<UTC>/result.json` plus a snapshot of the runner.
