# ATP semantic-footprint repair proposal v1

This directory is a review-only, versioned proposal for repairing the 83 catalog
`source_footprint` sets identified by the frozen F0 semantic-footprint review. It has not changed
the shared `property-catalog.yaml`, `source-map.csv`, production source, scripts, tests, or proof
manifest.

All 83 full claims and the independent repair-review gate remain `OPEN`.

## Proposed delta

| Item | Count |
|---|---:|
| Catalog claims | 83 |
| Claims with a proposed footprint change | 53 |
| Unchanged adequate claims | 30 |
| Path additions | 203 |
| Path removals | 1 |
| Current catalog/source-map pairs | 201 |
| Expected repaired catalog pairs | 403 |

Addition classifications are:

- 146 `CONCRETE_FIRST_PARTY`: missing ATP implementation paths.
- 46 `CONCRETE_INHERITED_LIBRARY`: inherited OpenZeppelin code whose behavior is named by a
  concrete claim.
- 11 `ABSTRACT_CONTEXT`: four additions for `CAEM-C4` and seven for `CAEM-L1`. These expand the
  concrete context only. They do not discharge generic-N, refinement, strategy, fairness,
  knowledge, token/chain environment, or non-vacuity obligations.

The sole removal is `CAEM-PAY-07 -> src/libraries/ATPConstants.sol`, classified
`DECLARED_IRRELEVANT_REMOVAL`. That library has no fee-rate symbol. The proposed rate footprint is
`SettlementFeePolicy`, `SettlementEngine`, `AtomCore`, and `ATPTypes`.

## Artifacts

- `repair-proposal.json` is the canonical 83-row proposal. Every row records the exact baseline
  assumptions and declared footprint, individually classified additions/removals, proposed
  footprint, pair delta, source-anchor work, and open gates.
- `catalog-footprint-patch-plan.json` is apply-ready but not applied. Each of its 53 operations has
  an exact property ID, baseline row hash, old fragment, new fragment, additions/removals, and pair
  delta. The plan refuses baseline drift and requires the final catalog hash.
- `property-catalog.repaired.preview.yaml` is the byte-exact result of applying the patch plan in
  memory. Only `source_footprint` fragments differ from the frozen catalog; all formulas,
  assumptions, targets, witnesses, hashes, and `OPEN` statuses are preserved.
- `source-map-repair-worklist.csv` has 204 ordered operations: 203 anchors to add and the one
  obsolete PAY-07 pair to remove. It is a worklist, not source-map evidence; no invented line or
  symbol anchor is treated as complete.
- `repair-artifacts.sha256` binds the four review artifacts above.
- `validate-repair.ps1` is read-only and fail-closed. It replays the baseline review validator,
  verifies the 697-file source manifest, freezes all input hashes, reconstructs every operation
  from the baseline review, simulates the patch byte-for-byte, checks the preview and worklist,
  and requires all claim/reviewer gates to stay open.
- `build-repair.ps1` is a deterministic authoring aid and writes only inside this v1 directory. It
  is not a verifier and never mutates shared catalog or source-map files.

## Frozen preconditions and expected postcondition

- Baseline semantic review:
  `ece57f62381add430ed65c23bb1440917c15c0dc0fd6182423ea3bf523491d3d`
- Baseline property catalog:
  `ddaff35acd0ca09b98ce0fec303ac791018b4f687e1db8282a2745cf0dc3e197`
- Baseline assumption ledger:
  `2c67ce243438424d5c96050823dd5657c9a541876d29f794103891532f60cd15`
- Baseline source map:
  `8589a2d56857ef02cf1cc1d1399eaf32d87947d7695dfec31e495497a20fdf00`
- Baseline candidate source manifest:
  `ae1ef27932bb3250e48792e4d766874de60d9027b68aabe1ef0b2c610e580329`
- Expected repaired catalog preview:
  `646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af`

## Review and application protocol

1. Independent audit reviews this proposal, especially the 203 additions, PAY-07 removal, and the
   non-promoting treatment of C4/L1.
2. If approved, apply the 53 exact catalog fragment replacements only when the shared catalog hash
   equals the frozen precondition. Require the expected postcondition hash.
3. In the same reviewed change, resolve and add exact line/symbol anchors for all 203 new catalog
   pairs and remove the obsolete PAY-07 source-map pair. The shared source map must reach exactly
   403 unique pairs. Applying the catalog alone would intentionally make the existing source-map
   validator fail.
4. Regenerate source coverage and completeness indexes, rerun all catalog/source-map/identifier and
   proof-manifest validators, then perform a new independent semantic review.
5. Keep every full CAEM claim `OPEN`; a repaired footprint is traceability preparation, not a
   source proof, refinement theorem, generic-N theorem, bytecode proof, or deployment proof.

The plan intentionally contains no automatically invoked shared-file mutation. Its exact
precondition, row hashes, replacements, preview, and postcondition make it deterministic and
apply-ready after independent approval without treating approval as already granted.

## Verification

From repository root:

```powershell
& .\formal\atp-candidate\manifest\semantic-footprint-repair\v1\validate-repair.ps1
```

Expected terminal line:

```text
SEMANTIC_FOOTPRINT_REPAIR_V1_OK claims=83 changed=53 additions=203 concrete_first_party=146 concrete_inherited=46 abstract_context=11 removals=1 pairs=201->403 shared_mutation=NONE catalog_apply=PENDING source_map_apply=PENDING full_claims=OPEN independent_review=OPEN
```

This is an assurance-control repair proposal, not a confirmed Solidity vulnerability report. The
security-audit workflow is used here to prioritize custody, callback, authority, token, settlement,
and projection surfaces while keeping proof and vulnerability labels separate.
