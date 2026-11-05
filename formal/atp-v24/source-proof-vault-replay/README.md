# Concrete Vault boundary witnesses

Status: **CONCRETE_43_CASES_PASS** on 20 September 2026.

The [completed run](runs/20260920T141826865768Z/result.json) reports exactly 43
successful tests, no failures, unchanged source/tool bindings and retained compiler
artifacts. Execution and artifact collection took 167 seconds. This is concrete
EVM evidence for the cases below, not a full-domain symbolic proof.

The unchanged source-import Vault harness is inherited by 43 independent concrete
test wrappers. Each receives a fresh inherited setup and invokes exactly one
existing predicate; no assertion, assumption or production code is changed.

- 31 tests exercise all possible nonempty zero/nonzero presence patterns for the
  two principal and three fee legs. Each present leg receives one unit.
- Five tests place the entire uint256 maximum into each individual leg.
- One test distributes the uint256 maximum across all five nonzero legs.
- Six tests cover all valid two-Atom settle/claim orders with aggregate deposits
  equal to the uint256 maximum; both principals and both fees are nonzero.

The source-import solver retains its full uint256 domains and its original
outcomes. These completed concrete tests establish only the
listed cases. In particular, all presence patterns at tiny values and selected
maximum values do not establish all conserving distributions or all interleavings
at arbitrary values. They are not a substitute for unknown assertions or a formal
proof, and use the same exact synchronous token and forwarding-actor assumptions
as the base harness.

The [case manifest](cases.json) records every wrapper and argument expression and
the unchanged base-source SHA-256. The [runner](RUNNER.md) and
[bounded pre-execution review](REVIEW.md) describe the source/tool pins in
`runner-preparation.json`. The completed run retains raw test output, frozen inputs,
compiler artifacts, before/after bindings and the work archive. It did not use RPC,
real signing keys or transaction broadcasting.
