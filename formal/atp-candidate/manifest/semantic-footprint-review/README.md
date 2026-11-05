# ATP F0 semantic-footprint review

This directory records a source-footprint adequacy review for all 83 mandatory CAEM catalog
claims. It does not modify the property catalog or source map, does not promote a claim, and is not
a Solidity, source-to-bytecode, refinement, or whole-protocol proof.

All 83 full claims and the independent reviewer gate remain `OPEN`.

## Result

| Adequacy label | Count | Meaning |
|---|---:|---|
| `ADEQUATE` | 30 | The declared catalog paths cover the in-repository semantic implementation surface identified in this review. This says nothing about proof completeness. |
| `PARTIAL` | 51 | One or more in-repository implementation or inherited-library paths needed to review the formula are absent from the declared footprint. |
| `ABSTRACT_ONLY` | 2 | Concrete paths are only vocabulary for a theorem that also requires non-source transition, refinement, fairness, knowledge, or environment semantics. |

Gap severity is 19 `CRITICAL`, 34 `HIGH`, 0 `MEDIUM`, and 30 `NONE`. The 51 partial and two
abstract-only rows contain 203 claim/path gap references. These are traceability gaps, not 203
distinct vulnerabilities or files. `CAEM-PAY-07` also has one declared path that is not a semantic
fee-rate source.

The two `ABSTRACT_ONLY` rows are:

- `CAEM-C4`: generic-N lifting needs a full parametric CAEM transition, frame, aggregate-delta, and
  concrete-refinement theorem.
- `CAEM-L1`: conditional progress needs explicit scheduler, inclusion, token, role/drain, knowledge,
  fairness, and non-vacuity semantics.

## Release-blocking footprint examples

- `CAEM-R2` says every reverted concrete transaction stutters, but the declared footprint omits
  `TimeExecutor`, `SessionExecutor`, `SessionExecutorFactory`, `ResolutionManager`, `FeePolicy`,
  `ConfigRegistry`, `ATPReceipt`, `SIN`, and inherited role/token/NFT/call behavior.
- `CAEM-ATOM-06` says callback and batch execution preserve all invariants, but the declared paths
  omit settlement, asset, delegation, config, policy, resolution, receipt, inherited reentrancy,
  and ERC-20 call semantics.
- `CAEM-S5` says every privileged or delegated transition is confined. Five additional
  role-bearing contracts, executor provenance, and inherited `AccessControl` administration are
  required.
- `CAEM-PAY-11` needs the cross-module callback entry surface and victim Core, Engine, Asset,
  Delegation, SessionExecutor, Resolution, and batch state; Vault and token admission alone are not
  sufficient.
- `CAEM-AUTH-05` is deployment-wide. It requires all seven AccessControl-bearing deployments,
  inherited grant/revoke/renounce semantics, and complete fixed-block `RoleGranted`, `RoleRevoked`,
  and role-admin event reconstruction. Source review alone cannot close the event-history gate.
- `CAEM-PAY-07` is implemented by `SettlementFeePolicy`, independently accepted by
  `SettlementEngine`, and admitted as a snapshot by `AtomCore`. `ATPConstants` contains no fee-rate
  symbol, so it is recorded as declared but not required for the rate claim.

Additional material gaps include:

- `CAEM-ASSET-07` is call-order sensitive: Core writes terminal state before entering Engine;
  Engine calls Vault, Vault makes token calls, and Engine commits the Asset entitlement afterward.
  The omitted Engine/Vault/SafeERC20 paths are therefore required to analyze callback-visible
  intermediate state. This review records a proof-coverage gap, not a confirmed exploit.
- `CAEM-REC-03` must include inherited ERC-721 `transferFrom`, both `safeTransferFrom` overloads,
  operator authorization, and the internal burn route that dispatch to the receipt `_update`
  override.
- `CAEM-CFG-02` needs each activated module's backlink, version, role constant, role enforcement,
  and inherited role-membership semantics; registry-side readback code is not sufficient alone.
- `CAEM-CFG-06` reads active-atom, escrow, and lock counters from three contracts, whose producer
  and decrement paths are absent from the catalog footprint.
- `CAEM-LIFE-10` cannot establish non-vacuity from Core alone; valid configured admission, funding,
  inventory, authorization, dispute, and settlement witnesses require the full module stack.

## Files and trust boundary

- `semantic-footprint-review.json` is the canonical machine-readable 83-row review. Each row binds
  the exact assumption dependencies and declared paths from the catalog, lists semantically
  required paths, mechanically derived missing/declared-only paths, missing symbol families,
  rationale, gap severity, and `reviewer_status: OPEN`.
- `semantic-footprint-review.sha256` binds the canonical JSON.
- `validate-semantic-footprint-review.ps1` is read-only and fail-closed. It validates the exact 83
  IDs and dependency lists, all 201 source-map pairs, input hashes, the current 697-file candidate
  source manifest, path containment/existence, duplicates, derived path differences, frozen
  counts, priority blockers, and the all-`OPEN` gates.
- `build-review.ps1` is a deterministic authoring aid. It writes the canonical JSON and is not a
  verifier. Any intentional regeneration must also update the checksum and pass the independent
  read-only validator.

The canonical review binds these input file hashes inside the JSON:

- property catalog: `ddaff35acd0ca09b98ce0fec303ac791018b4f687e1db8282a2745cf0dc3e197`
- assumption ledger: `2c67ce243438424d5c96050823dd5657c9a541876d29f794103891532f60cd15`
- source map: `8589a2d56857ef02cf1cc1d1399eaf32d87947d7695dfec31e495497a20fdf00`
- candidate source manifest: `ae1ef27932bb3250e48792e4d766874de60d9027b68aabe1ef0b2c610e580329`

Run from repository root:

```powershell
& .\formal\atp-candidate\manifest\semantic-footprint-review\validate-semantic-footprint-review.ps1
```

Expected terminal line:

```text
SEMANTIC_FOOTPRINT_REVIEW_OK claims=83 adequate=30 partial=51 abstract_only=2 critical=19 high=34 missing_path_refs=203 declared_only_refs=1 full_claims=OPEN
```

## Residual work

The review does not independently approve formula semantics, add missing catalog claims, prove
entrypoint completeness, or discharge any assumption. In particular, the existing catalog gap for
mutual identical-hash resolution approval and single decision consumption remains outside this
83-row review because this task intentionally did not alter the catalog. Independent human sign-off,
whole-source refinement, generic-N composition, EVM semantics, bytecode linkage, and deployment
evidence remain required before formal release.
