# Confirmed findings — ATP v2.4 bug hunt, 6 November 2026

All three findings are reproduced by Foundry PoCs against unchanged production source
(34 `src` files hash-identical before and after). Evidence:
[runs/20261106T154851Z/result.json](runs/20261106T154851Z/result.json) and
[forge-test.log](runs/20261106T154851Z/forge-test.log): **5 tests, 5 passed**, exit 0,
solc 0.8.24 / optimizer 500 / via-IR / Cancun, Forge 1.5.1.

Severity uses impact × likelihood for an unreleased protocol. None of the findings lets an
unprivileged outsider steal escrow.

| ID | Title | Severity | PoC |
|---|---|---|---|
| BH-01 | Seller session `objectScope` does not bind the inventory sold; `NO_EXPIRY` accepts it as the only bounded scope | **Medium** | [BH01ObjectScopeInventory.t.sol](poc/BH01ObjectScopeInventory.t.sol) |
| BH-02 | Fee-snapshot validation is weaker at admission than at settlement; a non-canonical fee module locks every admitted escrow | **Low** (governance/config-dependent, high impact) | [BH02FeeSnapshotLock.t.sol](poc/BH02FeeSnapshotLock.t.sol) |
| BH-03 | `code.length != 0` is the only "contract authority" check; a code-bearing EOA (EIP-7702) passes it and signs with its raw key | **Low** (operational/config) | [BH03CodeLengthAuthority.t.sol](poc/BH03CodeLengthAuthority.t.sol) |

---

## BH-01 — `objectScope` does not bind seller inventory (Medium)

**Root cause.** `AtomIntent.objectRef` is a buyer-chosen label. Admission checks only that it is
nonzero (`IntentValidator.sol:226`) and that `assetPolicy.assetId` is an asset owned by
`rootSeller` (`AssetRegistry.reserve`, `AssetRegistry.sol:167`). Nothing ties `objectRef` to
`assetId` (`AssetRegistry.assetIdFor(seller, objectRef)` is never enforced). The Seller session
check `action.objectRef != terms.objectScope` (`DelegationManager.sol:250`) therefore constrains
only the label. `_validateTerms` additionally accepts `profileScope + objectScope` as a
sufficient "bounded scope" for a `NO_EXPIRY` session (`DelegationManager.sol:467–478`) and only
requires `minUnitPrice` when `assetScope` is set (`DelegationManager.sol:448–453`).

**Attack.** A Seller authorises an agent: "accept orders for object A at ≥ 1,000/unit"
(`objectScope = A`, `minUnitPrice = 1,000`, no `assetScope`). A buyer creates a pending Atom with
`objectRef = A` but `assetPolicy.assetId = premiumAsset` (another asset of the same Seller) at
1,000/unit. The agent's `acceptOriginalWithSession` passes every session check, and Core reserves
the premium inventory. An automated agent that trusts the session scope sells the wrong goods at
the cheap floor. `testObjectScopedSellerSessionAcceptsDifferentInventory` and
`testNoExpiryObjectOnlySessionIsAcceptedAndUsableForAnyInventory` reproduce both variants;
`testAssetScopeRejectsTheSameSubstitution` shows `assetScope` closes it.

**Impact.** Seller inventory sold under a price floor intended for different goods, within the
session's per-Atom/period/quantity caps. Requires a Seller to configure object-only scope; the
specification lists object scope as an equal alternative ("counterparty/object/asset"), and the
wallet guide says "at least one non-wildcard counterparty, object, or asset scope", so this
configuration is documented as safe.

**Recommendation.** Either (a) enforce `assetPolicy.assetId == assetRegistry.assetIdFor(rootSeller,
objectRef)` whenever `quantity > 0`, or (b) in `_validateTerms`, require `assetScope` (not only
`objectScope`) for any session with Seller actions and remove `objectScope` from the
`NO_EXPIRY` bounded-scope alternatives for Seller sessions. Update the spec §11 (line 1073) and
wallet guide §5.1 (line 193) wording, and have agents compare `assetId` to the intended inventory
before accepting.

## BH-02 — admission/settlement fee-snapshot mismatch locks escrow (Low)

**Root cause.** `IntentValidator._validateCommon` accepts any `feeClass != NONE` with
`totalFeeBps <= 10,000` and the fixed dispute rates (`IntentValidator.sol:237–243`).
`ProtocolConfigRegistry._validateBindingsAndRoles` reads back fee-module addresses and treasuries
but never the snapshot values (`ProtocolConfigRegistry.sol:234–243`). `SettlementEngine`
accepts only `SIN/150` or `SUPPORTED_STABLECOIN/250` (`SettlementEngine.sol:222–235`). Every
terminal route — cancel, expiry, completion, timeout, consensus, award — calls `_finalize` →
`SettlementEngine.settle`, so a snapshot outside the Engine's set can never settle.

**Reproduction.** A version-matching fee module that returns `SUPPORTED_STABLECOIN/300` activates,
admits and escrows an Atom; `cancelPending` and `executeTimeout` then both revert with
`InvalidFeeSnapshot(SUPPORTED_STABLECOIN, 300)`, leaving 10,000 units in the Vault and the Atom
non-terminal (`testNonCanonicalSnapshotAdmitsThenBlocksEveryTerminalRoute`). The fee snapshot is
immutable per Atom, so a later config change cannot rescue it, and `retireConfig` stays blocked.

**Likelihood.** Requires governance to register a fee module other than the built-in
`SettlementFeePolicy` (which only emits 150/250), or a future policy edit. The trust boundary
"arbitrary configured modules" is documented, but this specific failure is silent until users have
funded Atoms.

**Recommendation.** Use one shared validator: either make `IntentValidator` enforce exactly the
Engine's two fee classes/rates, or have `activateConfig` call `snapshot()` for the SIN token and
check it against the Engine's rule. Add a regression test that admission rejects every snapshot
the Engine would reject.

## BH-03 — code-length is the only contract check for Sinera authorities (Low)

**Root cause.** The specification requires the three Sinera endpoints to be "contracts"
(spec §2, lines 56–58; `ContractRequired` in `ArbitrationCaseManager.sol:211–219`; registry and
validator checks at `ProtocolConfigRegistry.sol:274–276`, `IntentValidator.sol:361–365`). The only
test is `code.length != 0`. Consensus signatures are verified with
`SignatureChecker.isValidSignatureNow` (`ArbitrationCaseManager.sol:766–770`), which tries ECDSA
recovery **before** ERC-1271. An EOA carrying an EIP-7702 delegation designator has nonzero code,
passes every "contract" check, and its private key alone can produce a valid `SINERA_*` approval
regardless of the delegated wallet's policy.
`testCodeBearingKeyAddressPassesContractChecksAndSignsWithRawEcdsa` deploys the ACM with such an
address (23-byte designator via `vm.etch`) and shows raw-key ECDSA accepted while the ERC-1271 path
returns false.

**Impact.** Breaks the documented assumption that authority signing follows contract (e.g.
multisig) policy; a single key controls the Sinera Approval vote. Sinera Approval is already a
trusted party in mixed routes, so the deviation is operational rather than an outsider exploit.
The same reasoning applies to award committee members only if they are 7702 EOAs, which the spec
already allows as "EOA or ERC-1271".

**Recommendation.** For authority endpoints, verify with `isValidERC1271SignatureNow` only, and/or
reject the `0xef0100` designator prefix in deployment/activation readback. Record the 7702 case in
the threat model and deployment checklist.

---

## Coverage and limits

Ten web3-audit classes and the skill's 2026 additions were swept; see
[CLASS_REVIEW.md](CLASS_REVIEW.md) for per-class evidence and twelve rejected candidates. A
full-suite `forge test` baseline was started but aborted when solc thrashed memory on this 8 GB
host while a solver lane ran (log retained under `.audit-runs`, marked `ABORTED_BY_OPERATOR`); the
isolated PoC project compiled only the 72 files the PoCs import. Existing suites were last
recorded passing in the 18 September verification manifest. No production source was modified.
Findings are reported for remediation; no fix is applied in this change set.

