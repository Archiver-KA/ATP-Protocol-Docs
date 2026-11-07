# Retained scoped source-run review, 20 September 2026

This independent review reads terminal evidence only. It does not invoke WSL, an EVM,
a compiler or a solver, and does not change a retained run. `review_retained.py`
checks raw verdicts against the exact selected functions, their archived harness and
compiler selectors, original SMT/refinement/model artifacts, and source/tool/cache
bindings. Recorded successful normal-path witnesses establish nonempty selected
functions; they do not by themselves establish their assertions or every finite branch.

| Retained execution | Review | Result |
| --- | --- | --- |
| Vault `20260920T141747537044Z-vault` | [42 checks](runs/20260920T144030563765Z-vault/result.json) | Exact one selected `check_WrongEngineCannotSettle(uint256)`, normal SAT model, zero blocked/cutoff/counterexample models; scoped result matches. |
| Composition `20260920T141636049911Z-composition` | [82 checks](runs/20260920T144811890620Z-composition/result.json) | Exact six selected predicates, six raw PASS results, normal SAT models and zero blocked/cutoff/counterexample models; scoped result matches. |

Review result SHA256 values, respectively:

- `21a2384498b4cfb6d56530cbd35ef377c2d41c29e72c7682ad4485924dae5618`
- `66186f2eb6dc7236dd125219047710e6d3b883921e0349d6369e785c9a5ee443`

Both executions retain `SOURCE_CHECKED_SCOPED`, not a whole-protocol security claim.
The Vault execution selects only one of its twelve declared predicates. Its unchanged
input archive matches the earlier full Vault execution, whose timeouts and incomplete
result remain preserved. The composition execution retains finite-case coverage as
`PENDING`; the separately retained 25 concrete EVM cases cover the enumerated finite
scenarios with a fixed fee-claim caller, not all symbolic callers or all token behavior.
These reviews do not relabel earlier failed or interrupted executions as successful.

Reproduce the retained-evidence comparison by passing either run directory to:

```powershell
python -B formal/atp-v24/reviews/scoped-source-runs/review_retained.py <retained-run-directory>
```

This confirms internal agreement of frozen records and selected source/harness pins.
It is not independent attestation of the operating system, RPC, compiler or prover.
