# ATP formal candidate manifest

This directory is the F0 control plane for the private ATP formal-verification program. It contains
finite-model, abstract theorem and executable source-linked results, but no whole-protocol source
or bytecode proof. Every full CAEM claim remains `OPEN` until the complete evidence chain for that
formula is non-vacuous and independently approved against the pinned production candidate.

Files:

- `toolchain-lock.json` pins local tool artifacts and records the observed bootstrap host.
- `assumptions.yaml` is the initial safety/liveness/trust assumption ledger.
- `property-catalog.yaml` is the complete 83-row mandatory CAEM claim register after independently
  audited semantic-footprint repair v1. Its byte-exact SHA-256 is
  `646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af`. Every row remains `OPEN`;
  footprint repair is not a proof result.
- `proof-manifest.yaml` defines admissible evidence states and the candidate boundary.
- `proof-manifest.sha256` is the post-audit, one-way checksum of the final blocked proof manifest.
  The manifest binds `INDEPENDENT_FORMAL_GAP_AUDIT_V2.md`; the report deliberately does not bind
  the manifest, avoiding a circular hash dependency.
- `source-map.csv` maps all 83 catalog obligations to the exact repaired 403 claim/path pairs
  declared by `source_footprint`, with 3,251 resolvable Solidity function, storage, constant, type and modifier
  anchors. This is source traceability only; every mapped full claim remains `OPEN`.
- `source-coverage.csv` is the generated complete 83-claim/path coverage index; its
  `PATH_BOUND_FUNCTION_ANCHOR_OPEN` marker prevents a path-only row from being mistaken for a
  reviewed function/storage anchor. `generate-source-coverage.ps1` reproduces it from the catalog.
- `source-map-completeness.csv` is an exact derivative of the catalog footprint and reviewed anchor
  map. `validate-source-map.ps1` enforces all 83 claims, all 403 unique footprint pairs, in-bounds
  sorted line ranges, resolvable source declarations, and the `OPEN` full-proof gate. The generated
  `COMPLETE_CATALOG_FOOTPRINT_ANCHORS_OPEN` marker closes mapping inventory debt only; refinement,
  proof composition and independent anchor-completeness review remain release gates.
- Semantic-footprint repair v1 added 203 reviewed paths and removed the irrelevant
  `CAEM-PAY-07 -> ATPConstants` pair. Mapping completeness remains relative to that repaired
  footprint: it does not establish source semantics, refinement, generic-N, compiler/EVM or
  bytecode correctness. C4 and L1 additions remain abstract context only.
- `semantic-footprint-repair/v1-applied-review` binds the independently audited proposal to the
  byte-exact applied catalog, 403-pair anchor map and regenerated derivatives. Its
  `APPLICATION_CONTROL_REPLAY_PASS` label still leaves independent post-application semantic
  reproduction and every full formal claim `OPEN`.
- `validate-property-catalog.ps1` checks the catalog against the 83 IDs named by the master plan,
  validates required row fields, assumption references and local source footprints, and emits no
  proof-status promotion.

The tool runners under `../toolchain/` execute with networking disabled. Download and image-pull
steps are deliberately separated from proof execution so an independent reviewer can pre-stage
artifacts, disconnect the host, and reproduce the run without exposing ATP source.

Current bootstrap status:

- Isabelle/HOL: a clean network-disabled build with the exact pinned image passed, with 23
  declarations, no admitted-proof token and explicit non-vacuity witnesses. The result is only
  `PARAMETRIC_PROVED_ABSTRACT_SLICE`.
- MCMAS: seven finite scenarios have 98/98 true formulae over their bounded state spaces; seven
  deliberate mutants were killed with counterexamples. These are `MODEL_CHECKED` slices only.
- NuSMV 2.7.0: 13/13 CTL/LTL properties are true and the deadline mutant is killed with CTL/LTL
  counterexamples. nuXmv was not executed because its license is unsuitable for this use.
- Kontrol/KEVM: pinned, not pulled on this host.
- Candidate source/dependency manifest: 697 entries across `src`, `script`, pinned libraries and
  Foundry configuration, manifest SHA-256
  `ae1ef27932bb3250e48792e4d766874de60d9027b68aabe1ef0b2c610e580329`.
- Host proof capacity: insufficient for whole-protocol Kontrol until memory/swap is increased.
- Repository VCS metadata is absent. The `release-compiler-input` lane now freezes and byte-replays
  the exact solc 0.8.24 standard-json input for the 75-source `DeployATP` target closure. Its output
  matches the captured build-info objects 14/14; the separately frozen current `out` objects differ
  in CBOR/IPFS metadata identity (0/14 full-object matches) while deployed executable runtime after
  CBOR removal matches 14/14. The release commit, compiler correctness, exact full-artifact identity
  and EVM semantic refinement therefore remain mandatory before a bytecode claim.
- Source-linked Foundry bridge: 7/7 `TESTED`, with every mapped formal gate still `OPEN`.
- Current runtime/deployment linkage: 14/14 current normalized runtime templates match the paused
  BSC Testnet candidate; this is `ARTIFACT_LINK_TESTED_NOT_BYTECODE_PROVED`.
- The primary private Halmos production-import lane is frozen as `SOURCE_CHECKED_SCOPED`: 16
  predicates across 57 symbolic paths pass and 9/9 selected source mutants are killed. The
  peripheral-module lane is frozen at 27 predicates/43 paths (9 symbolic-input and 18
  concrete-input checks) with 7/7 sentinel mutants killed. Neither lane can close a whole CAEM row
  without composition, complete entrypoint and mutation coverage, source/runtime refinement and
  independent review.
