# ATP v2.4 F24-0 source and ABI map

18 September 2026. This package completes the **structural navigation and freeze** part of
F24-0 for the current R-A candidate. It is not a formal proof, an independent audit, a compiler
replay, or deployment evidence. **G5 remains open.**

The normative behavior remains in the [protocol specification](../../../docs/ATP_PROTOCOL_SPECIFICATION.md)
and [stage machine](../../../docs/ATP_PROTOCOL_STAGE_MACHINE.md). Only the
[release gates](../../../docs/ATP_RELEASE_SECURITY_GATES.md) own the release disposition.

## Artifacts and scope

- [source-abi-map.json](source-abi-map.json) is the complete machine-readable map.
- [entrypoints.csv](entrypoints.csv) is the compact, spreadsheet-readable map of all 298 ABI
  functions: 79 mutators and a conservative superset of 219 security-relevant public reads,
  including pure functions and generated getters.
- [baseline.json](baseline.json) binds exact source, artifact, specification, historical-inventory,
  compiler-input and build-info bytes. It is never updated by normal write/check commands.
- [build_source_map.py](build_source_map.py) reproduces the outputs without compilation or network
  access. [mapping_policy.py](mapping_policy.py) records reviewed specification navigation and
  expected mutator names/counts. A new mutator requires an explicit mapping-policy update.
- [checker-tests.json](checker-tests.json) and [checker-tests.log](checker-tests.log) record 16
  successful checker tests, including in-memory rejection witnesses. These are tests of this
  inventory checker, not new Solidity/protocol tests or formal proofs.
- [verification.json](verification.json) records a fresh reproduction check and validates the
  checker-test bindings. [verify_package.py](verify_package.py) regenerates this check record.

| Inventory | Current count |
|---|---:|
| Production Solidity source files | 34 |
| Compiler input/output source units, including dependencies | 67 |
| Selected deployment modules | 16 |
| External/public ABI functions | 298 |
| Mutators / public read superset | 79 / 219 |
| Event ABI entries / error ABI entries across modules | 71 / 272 |
| Explicit constructor ABI entries | 15 |
| Source enums / enums exactly matching normative order | 17 / 14 |
| Source constants / typehash constants | 69 / 25 |
| Historical property dispositions / entrypoint dispositions | 83 / 77 |

Counts for events and errors are per-module ABI entries, not unique event/error signatures.
`IntentValidator` has an implicit constructor; its deployed module/artifact is still included.
All 69 source constants are evaluated, and every typehash preimage occurs verbatim in the
normative specification. This establishes constant spelling and value correspondence, not
correct use of every hash field in program execution.

## What is checked

The generator requires the 34 current source paths to equal the formal inventory and verifies
their raw SHA-256 hashes against both that inventory and the existing v2.4 verification manifest.
It verifies all 16 production artifact hashes and compilation targets. Their full ABIs must agree
with the existing static compiler output. ABI metadata comparison permits only ordering and
the compiler's omitted empty `outputs` field; all fields, tuple components and indexed flags remain
part of the comparison.

Canonical function, event and error signatures recursively expand tuples and retain every array
dimension. Ethereum Keccak-256 recomputes function/error selectors and event hashes. Function
selectors must equal both production and static compiler method identifiers; selector collisions
within a module are rejected. The checker tests include an independently observed Foundry
`cast sig` vector for a nested tuple-array signature.

The compiler AST supplies each function's implementation byte span, line, declaring contract,
modifiers and syntactic function references. Linearized inheritance selects the effective
implementation, so inherited OpenZeppelin role functions, token functions and receipt overloads
are included. Input and return tuple types and mutability are checked against the AST for explicit
functions; compiler ABIs bind generated getter layouts. Constructors are mapped separately.
Event definitions include candidate emit sites and compiler-used declaration IDs. These locations
are navigation data, not a complete transitive callgraph or a reachability proof.

The exact static build-info input must equal the previously bound standard JSON input. Every one
of its 67 source contents must match current raw bytes or documented LF normalization and the
v2.4 manifest's raw file hash. The current capture uses 34 raw representations and 33 LF-normalized
representations. AST source IDs, paths and byte spans are checked against that compiler input.
The build-info itself is frozen by SHA-256. It remains a pre-existing compiler output; this package
does not independently prove that the compiler produced its AST.

Every function has source and specification references, prospective F24 work packages and explicit
`NOT_PROVED_BY_THIS_MAP` refinement status. No missing proof becomes a pass because its ABI or
source path matches. All public reads are included rather than relying on a heuristic to omit
apparently harmless views; ERC-1271 verification, digest calculation, authority/config readback
and receipt projection are therefore covered by the inventory.

The 14 enums written out in the normative specification match names and ordinals exactly.
`IEscrowVault.FeeKind` and `ISettlementFeePolicy.TokenStatus` are source-inventoried and flagged
as lacking an explicit enum code block in that specification. Legacy `ResolutionManager.DecisionSource`
is marked excluded. Both legacy files remain among the 34 source bindings, while the legacy
contract is excluded from the current 16-module deployment set.

## Historical evidence

No historical proof result transfers. All 83 historical properties have an explicit disposition:
54 retain only the claim's intent for reproving against current semantics, 26 require replacing
their historical ResolutionManager composition, and three payment statements require substantive
rewriting for current dispute fees. Their v2.4 proof status stays open.

Of 77 historical mutator rows, 69 have current name candidates requiring ABI and semantic remapping;
seven belong to the excluded historical ResolutionManager; `AtomCore.resolveDispute` is replaced
by the consensus and award finalization family. Old tuple placeholders never establish equivalence
to today's complete tuple schemas. These dispositions are migration bookkeeping, not approvals
of the old premises or proof of the new claims.

## Reproduce and reject stale evidence

From `C:\Sinera\ATP`, with the existing Slither Python environment:

```powershell
.audit-tools/slither-venv/Scripts/python.exe formal/atp-v24/source-map/build_source_map.py --check
.audit-tools/slither-venv/Scripts/python.exe formal/atp-v24/source-map/test_source_map.py
.audit-tools/slither-venv/Scripts/python.exe formal/atp-v24/source-map/verify_package.py
```

`--check` recomputes the map and fails if any bound input or output is missing or changed. It never
rewrites evidence. `--write` refreshes generated outputs only when the existing baseline still
matches. `--initialize-baseline` is a separate one-time operation that refuses to replace an
existing baseline; a future source/spec/artifact candidate needs a reviewed new freeze.

The negative tests substitute in-memory parsed values or mocked read results. They exercise
changed source/artifact hashes, missing source/module/entrypoint, swapped module artifact,
wrong selector, omitted or changed tuple components, changed return layout, enum reordering
and an altered committee typehash. Production files and historical evidence are not modified.

This package cannot close F24-1 through F24-8. In particular it proves no authorization property,
fund conservation, failure atomicity, conditional liveness, source-to-EVM refinement, bytecode
equivalence or deployed configuration. Those require their own execution and evidence.
