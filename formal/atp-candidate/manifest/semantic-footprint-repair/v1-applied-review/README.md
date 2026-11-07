# Semantic-footprint repair v1 applied review

Status: `APPLICATION_CONTROL_REPLAY_PASS`; all 83 full claims remain `OPEN` and formal release
remains blocked.

This post-application control binds the independently audited v1 proposal to the shared catalog and
traceability files. It is not a new independent semantic audit, source proof, refinement theorem,
generic-N theorem, compiler/EVM proof, bytecode proof, or release approval.

Applied result:

- the shared property catalog byte-matches the audited preview;
- 53 catalog rows changed only in `source_footprint`;
- 203 reviewed paths were added and the irrelevant
  `CAEM-PAY-07 -> src/libraries/ATPConstants.sol` pair was removed;
- catalog, coverage and source map contain exactly 403 unique claim/path pairs;
- all 203 additions have real in-bounds declaration anchors;
- the source map has 3,251 resolvable function, storage, constant, type or modifier tokens;
- the completeness index contains all 83 claims;
- formulas and assumption dependencies remain those in the audited preview and every full claim
  remains `OPEN`;
- C4 and L1 additions remain context for abstract obligations only.

The ten remaining refinement exception rows are maintained separately under `../../../refinement`.
They identify trace-to-claim source omissions still present after the broader catalog repair.

Run from repository root:

```powershell
& .\formal\atp-candidate\manifest\semantic-footprint-repair\v1-applied-review\validate-v1-applied.ps1
```

Expected terminal label:

```text
SEMANTIC_FOOTPRINT_REPAIR_V1_APPLIED_OK claims=83 changed=53 additions=203 removals=1 pairs=403 anchors=3251 statuses=OPEN independent_semantic_reproduction=OPEN
```

