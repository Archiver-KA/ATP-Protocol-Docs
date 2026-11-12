# BH-01 / BH-02 / BH-03 implementation closure record — 11 November 2026

**Scope of this record.** It documents, at implementation level, how the three findings of the
[6 November internal bug hunt](../bughunter-2026-11-06/README.md) were addressed in the ATP
implementation at `ba2491a246ebcd70ff83d2f8a580d13d3fe5fc07`, which tests exist, what the SDK
mirrors, and what reviewers observed but nobody fixed.

**What it is not.** It is not an independent audit, not a re-run of the original PoCs against
the fixed source, and not a gate decision. Gate **G4** status (reopened by BH-01 in
[release gates §5.7](../../docs/ATP_RELEASE_SECURITY_GATES.md)) is owned solely by the release
gates document, which this file does not change. The verdict stays
`LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`. The original findings, PoCs and run
records under `audit/bughunter-2026-11-06/` are retained unmodified.

Evidence base: implementation repository `Archiver-KA/ATP-Protocol`; fix commit `ba2491a`
(on `main`); test and SDK commits up to `9a0c40e` on branch `claude/jolly-meitner-6o0hao`
(not merged to `main`). CI: GitHub Actions run 43061521006, "ATP SDK verification", head
`9a0c40e`, conclusion success (27 Foundry suites, 383 tests, 0 failed; 82 SDK unit tests; 13
integration tests). Checked through the GitHub API and the source tree on 11 November 2026.

## Summary

| ID | Original severity | Fix at `ba2491a` | Regression tests | SDK mirror |
| --- | --- | --- | --- | --- |
| BH-01 | Medium | `IntentValidator._validateCommon` binds `assetId` to `assetIdFor(rootSeller, objectRef)` for `quantity > 0` | `BH01ObjectScopeInventory.t.sol`, 4 tests | `prepareCreation`, `read.canonicalAssetId` |
| BH-02 | Low | `IntentValidator._validateCommon` admits only `SIN`/150 and `SUPPORTED_STABLECOIN`/250 | `BH02FeeSnapshotLock.t.sol`, 1 test | `assertAdmittedFeeSnapshot` in `prepareCreation` |
| BH-03 | Low | `_isValidAuthority` at three admission sites rejects empty code and the `0xef0100` designator | `BH03AuthorityRejection.t.sol`, 9 tests (added 11 Nov); `BH03CodeLengthAuthority.t.sol`, 2 tests | `isContractAuthorityCode` (module-internal), `read.authorityEndpoints`, check in `prepareCreation` |

## BH-01 — seller `objectScope` does not bind inventory

- **Fix.** `src/core/IntentValidator.sol`, `_validateCommon`: when `intent.quantity > 0`, the
  validator loads the config's `assetRegistry`, computes `assetIdFor(intent.rootSeller,
  intent.objectRef)` and reverts `InvalidIntent` if `assetPolicy.assetId` differs.
  `src/interfaces/IAssetRegistry.sol` gains the `assetIdFor` declaration (the function already
  existed on `AssetRegistry`).
- **Recommendation taken.** Only recommendation (a) of the finding (enforce the binding at
  admission). Recommendation (b) (require `assetScope` for seller sessions) was not applied;
  see observations.
- **Regression tests.** `test/bughunter/BH01ObjectScopeInventory.t.sol`: four tests
  (`testObjectScopedSellerSessionRejectedAtAdmission`,
  `testNoExpiryObjectOnlySessionRejectedAtAdmission`, `testAssetScopeAlsoRejectedAtAdmission`,
  `testMatchingObjectRefAndAssetIdSucceeds`). `test/settlement/SettlementCoreIntegration.t.sol`
  was updated to use a canonical `objectRef`.
- **SDK mirror.** `prepareCreation` (`src/transactions.ts`) reads `assetIdFor` at the verified
  block and requires equality; `read.canonicalAssetId` lets a host show the expected asset
  before signing. Covered by `test/bh-admission.test.ts`.

## BH-02 — admission accepts fee snapshots settlement rejects

- **Fix.** `src/core/IntentValidator.sol`, `_validateCommon`: after the existing fee checks,
  `feeValid` is true only for `FeeClass.SIN` with `totalFeeBps == 150` or
  `FeeClass.SUPPORTED_STABLECOIN` with `totalFeeBps == 250`; otherwise `InvalidFeeSnapshot`.
  This matches what `SettlementEngine` accepts, so an admitted Atom can no longer carry a
  snapshot that blocks every terminal route.
- **Regression tests.** `test/bughunter/BH02FeeSnapshotLock.t.sol`: one test,
  `testNonCanonicalSnapshotRejectedAtAdmission`. `test/config/PolicyConfigV21.t.sol` had a
  fixture moved from 100 to 150 basis points.
- **SDK mirror.** `assertAdmittedFeeSnapshot` (`src/fees.ts`) called from `prepareCreation`.

## BH-03 — code length as the only authority check

- **Fix.** A private `_isValidAuthority(address)` returns false for empty code and for code of
  length 3 or more whose first three bytes are `0xef0100`. It is used at three sites:
  `ArbitrationCaseManager` constructor (reverts `ContractRequired`),
  `ProtocolConfigRegistry._validateAuthorityProfile` (reverts `InvalidAuthorityProfile`) and
  `IntentValidator._isAuthoritySetValid` (admission returns invalid, surfacing as
  `InvalidIntent`). The finding's alternative of verifying authority signatures through
  ERC-1271 only was not implemented.
- **Regression tests.** The original `BH03CodeLengthAuthority.t.sol` (2 tests) asserts no
  revert at any rejection site. Its comments acknowledge that the delegated address is only
  checked for its own bytes. `test/bughunter/BH03AuthorityRejection.t.sol` was added on 11
  November with 9 tests: for each of the three sites, one test that a delegated designator
  and a code-less address are rejected in every endpoint role, and one positive control that
  real contracts are accepted.
- **SDK mirror.** `isContractAuthorityCode` / `isDelegationDesignator` (`src/validation.ts`,
  not re-exported by the package root), `authorityEndpointsAt` and
  `verifyAuthorityEndpoints` (`src/read.ts`), `read.authorityEndpoints`, and the
  `EITHER_ROOT` check inside `prepareCreation`.

## Honest account of the regression tests

- The three original BH test files (`BH01…`, `BH02…`, `BH03CodeLengthAuthority…`) imported
  `../../../src/...`. From `test/bughunter/` that path resolves outside the repository, so
  they could not have compiled in CI as committed at `ba2491a`. The import paths were fixed
  on 11 November (`8b2b9d8`, `9a0c40e`); the first CI run in which these tests exist as
  compiling tests is the 11 November run listed above. The fix commit's own claim of
  "regression tests" therefore was not backed by an executing CI run until then.
- At `ba2491a`, BH-03 had no test asserting a revert. `BH03AuthorityRejection.t.sol` (9
  tests) closes that gap.
- In run 43061521006 the `test/bughunter/` suites ran as 4 + 1 + 9 + 2 tests, all passing
  within 27 suites and 383 tests, 0 failed.
- This record did not re-run Foundry locally and did not re-execute the original
  [6 November PoCs](../bughunter-2026-11-06/poc/) against the fixed source. Passing CI is
  evidence for the tests as written, not proof the fix is complete.

## Residual observations (reported by reviewers, not fixed)

1. `_isValidAuthority` is duplicated verbatim in three contracts
   (`ArbitrationCaseManager`, `ProtocolConfigRegistry`, `IntentValidator`); the BH-02 rule is
   also duplicated across validator and engine. Drift risk; a shared library would remove it.
2. The `ArbitrationCaseManager` constructor reuses `ContractRequired` for the delegated-EOA
   case, which is misleading for diagnostics.
3. BH-01 took only recommendation (a). A seller session with `objectScope` and no
   `minUnitPrice` still passes session-term validation; per reviewers it admits only
   zero-quantity actions. Two BH-01 tests
   (`testObjectScopedSellerSessionRejectedAtAdmission`,
   `testNoExpiryObjectOnlySessionRejectedAtAdmission`) were reported as having identical
   bodies, neither creating the session its name describes.
4. Registry activation still does not validate fee snapshot values. A non-canonical fee module
   can still activate; the admission check then rejects every creation, instead of the
   activation failing early.
5. Contract roots are still detected by `code.length != 0` (`IntentValidator` root
   eligibility and `ArbitrationCaseManager` near line 570), so a delegated-EOA root is handled
   as an ERC-1271 contract root. This is consistent with the specification text, which
   restricts the designator exclusion to authority endpoints, but it deserves a conscious
   decision.
6. Possible `forge fmt --check` failures: new lines exceed the repository's line width and the
   case manager gained a trailing blank line. Not executed here.

Verification of these observations: items 1, 2 and 4 were confirmed in the source diff;
item 3's identical test bodies were confirmed in `BH01ObjectScopeInventory.t.sol` (the first
two tests call the same helper and create no session; the "admits only zero-quantity actions"
claim is the reviewers' reading of session-term validation and was not re-derived); item 5's
`code.length` root checks were confirmed in `IntentValidator` and `ArbitrationCaseManager`;
item 6 is unverified because `.github/workflows/atp-sdk.yml` contains no `forge fmt` step and
`forge fmt --check` was not executed.

## Not done in this record

No change to any frozen manifest, retained run, formal artifact or deployment record; no gate
re-verdict; no re-hunt of the 10 bug classes; no deployment or transaction. Gate G4 and every
downstream gate remain as stated in the release gates document.

## Addendum — 12 November 2026

ATP-Protocol commit `8782011` (branch `claude/jolly-meitner-6o0hao`, CI run 43142188454 green at
`1c8fc15`, not merged) addresses part of the residual observations listed above. See the
[12 November pin sync](../../docs/sdk/pin-sync-2026-11-12.md).

| Observation | Disposition |
| --- | --- |
| `_isValidAuthority` duplicated in three contracts; fee rule duplicated | Fixed: shared `ATPAuthority` and `ATPFeeRules` libraries, no behaviour change |
| Registry activation did not validate fee snapshot values | Fixed for the SIN token: activation requires the fee module's SIN snapshot to be SIN/150 |
| Two BH-01 tests with identical bodies | Fixed: each now builds the session it names |
| Over-long lines from `ba2491a` | Re-wrapped by hand; `forge fmt --check` added to CI as non-gating, output not applied |
| Seller sessions with `objectScope` and no `minUnitPrice` | Kept: fail closed for non-zero quantity and legitimate for zero-quantity Atoms |
| Contract roots detected by `code.length` | Kept: an EIP-7702 delegated EOA root takes the stricter contract-root path |
| `ContractRequired` reused for the designator case | Kept to avoid ABI churn |

This addendum is an implementation-level record. Gate G4 status remains owned by the release
gates document.

Update: the branch carrying these changes was merged to `main` on 12 November (ATP-Protocol merge
commit `ac22f16`, CI run 43231707370 green). See the
[merge status](../../docs/developer/merge-status-2026-11-12.md).
