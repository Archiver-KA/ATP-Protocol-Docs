// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";

import { AssetRegistry } from "../../src/asset/AssetRegistry.sol";
import { ProtocolConfigRegistry } from "../../src/config/ProtocolConfigRegistry.sol";
import { AtomCore } from "../../src/core/AtomCore.sol";
import { IntentValidator } from "../../src/core/IntentValidator.sol";
import { DelegationManager } from "../../src/delegation/DelegationManager.sol";
import { IAtomCore } from "../../src/interfaces/IAtomCore.sol";
import { IEscrowVault } from "../../src/interfaces/IEscrowVault.sol";
import { ResolutionManager } from "../../src/resolution/ResolutionManager.sol";
import { EscrowVault } from "../../src/settlement/EscrowVault.sol";
import { SettlementEngine } from "../../src/settlement/SettlementEngine.sol";
import { SettlementFeePolicy } from "../../src/settlement/SettlementFeePolicy.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";
import { FeeOnTransferToken, MockERC20 } from "../../test/settlement/mocks/MockTokens.sol";

/// @notice Executable source-linked refinement witnesses for the production ATP contracts.
/// @dev These tests are TESTED evidence. They are neither SOURCE_PROVED nor BYTECODE_PROVED.
contract AtomCoreSourceLinkedTest is Test {
    uint256 private constant BUYER_KEY = 0xB0B;
    uint256 private constant SELLER_KEY = 0x5E11;
    uint256 private constant START_TIME = 1_000_000;
    uint256 private constant FUNDING = 10 ** 30;
    uint256 private constant INVENTORY = 10 ** 24;

    address private constant COMPANY = address(0xC011);
    address private constant ECOSYSTEM = address(0xEC05);
    address private constant KEEPER = address(0xBEEF);

    bytes32 private constant PROFILE = keccak256("ATP_SOURCE_LINK_PROFILE");
    bytes32 private constant OBJECT_A = keccak256("ATP_SOURCE_LINK_OBJECT_A");
    bytes32 private constant OBJECT_B = keccak256("ATP_SOURCE_LINK_OBJECT_B");

    address private buyer;
    address private seller;

    MockERC20 private sin;
    MockERC20 private stable;
    ProtocolConfigRegistry private registry;
    IntentValidator private validator;
    AtomCore private core;
    SettlementFeePolicy private feePolicy;
    EscrowVault private vault;
    AssetRegistry private assets;
    SettlementEngine private engine;
    DelegationManager private delegation;
    ResolutionManager private resolution;

    bytes32 private configId;
    bytes32 private assetA;
    bytes32 private assetB;

    function setUp() public {
        vm.warp(START_TIME);
        buyer = vm.addr(BUYER_KEY);
        seller = vm.addr(SELLER_KEY);

        sin = new MockERC20("Sinera", "SIN");
        stable = new MockERC20("Exact Stable", "XST");
        registry = new ProtocolConfigRegistry(address(this), address(this));
        validator = new IntentValidator();
        core = new AtomCore(address(registry), address(validator));
        registry.bindAtomCore(address(core));

        vault = new EscrowVault(address(this), address(core));
        feePolicy = new SettlementFeePolicy(
            address(this), address(this), address(vault), address(sin), COMPANY, ECOSYSTEM
        );
        assets = new AssetRegistry(address(this), address(core));
        engine = new SettlementEngine(address(this), address(core), vault, assets, feePolicy);
        delegation = new DelegationManager(address(this), address(core));
        resolution = new ResolutionManager(address(this), address(core));

        ProtocolConfigRegistry.ConfigInput memory modules = ProtocolConfigRegistry.ConfigInput({
            escrowVault: address(vault),
            assetRegistry: address(assets),
            feePolicy: address(feePolicy),
            settlementEngine: address(engine),
            delegationManager: address(delegation),
            resolutionManager: address(resolution)
        });
        configId = registry.registerConfig(modules);

        vault.grantRole(vault.DEPOSITOR_ROLE(), address(core));
        vault.grantRole(vault.SETTLER_ROLE(), address(engine));
        assets.grantRole(assets.RESERVER_ROLE(), address(core));
        assets.grantRole(assets.SETTLER_ROLE(), address(engine));
        delegation.grantRole(delegation.CONSUMER_ROLE(), address(core));
        registry.activateConfig(configId);

        feePolicy.enableStablecoin(address(stable));
        assetA = assets.createAssetFor(seller, OBJECT_A, INVENTORY, 1, 1);
        assetB = assets.createAssetFor(seller, OBJECT_B, INVENTORY, 1, 1);

        sin.mint(buyer, FUNDING);
        stable.mint(buyer, FUNDING);
        vm.startPrank(buyer);
        sin.approve(address(vault), type(uint256).max);
        stable.approve(address(vault), type(uint256).max);
        vm.stopPrank();
    }

    /// CAEM-ID-01, CAEM-ATOM-01/02, CAEM-PAY-02/03, CAEM-ASSET-01/02, CAEM-R1.
    function testFuzz_SRC_SA01_CreateRefinesAtomicActiveTransition(
        uint96 grossSeed,
        uint64 quantitySeed
    ) public {
        uint256 gross = bound(uint256(grossSeed), 10_000, 10 ** 24);
        uint256 quantity = bound(uint256(quantitySeed), 1, 10 ** 18);
        ATPTypes.AtomIntent memory intent = _intent(
            101,
            ATPTypes.AcceptanceMode.NONE,
            ATPTypes.CompletionMode.ROOT_ONLY,
            address(sin),
            assetA,
            OBJECT_A,
            quantity,
            gross
        );
        bytes32 expectedId = validator.atomIdFor(address(core), buyer, intent.intentSalt);

        uint256 buyerBefore = sin.balanceOf(buyer);
        uint256 vaultBefore = sin.balanceOf(address(vault));
        AssetRegistry.AssetView memory assetBefore = assets.assetOf(assetA);

        bytes32 atomId = _create(intent);

        assertEq(atomId, expectedId, "concrete atom ID must match the source ID function");
        assertNotEq(atomId, bytes32(0), "success antecedent must be reachable");
        assertTrue(core.consumedIntent(atomId), "intent consumption did not commit");

        (
            ATPTypes.AtomState state,
            ATPTypes.TerminalOutcome outcome,
            bytes32 observedConfig,
            ATPTypes.CompletionMode completionMode
        ) = core.atomStatus(atomId);
        assertEq(uint8(state), uint8(ATPTypes.AtomState.ACTIVE));
        assertEq(uint8(outcome), uint8(ATPTypes.TerminalOutcome.NONE));
        assertEq(observedConfig, configId);
        assertEq(uint8(completionMode), uint8(ATPTypes.CompletionMode.ROOT_ONLY));

        IAtomCore.ReceiptData memory receipt = core.receiptData(atomId);
        assertEq(receipt.rootBuyer, buyer);
        assertEq(receipt.objectRef, OBJECT_A);
        assertEq(receipt.assetId, assetA);
        assertEq(receipt.quantity, quantity);
        assertFalse(receipt.finalized);

        IEscrowVault.EscrowView memory escrow = vault.escrowOf(atomId);
        assertEq(escrow.configId, configId);
        assertEq(escrow.settlementEngine, address(engine));
        assertEq(escrow.token, address(sin));
        assertEq(escrow.rootBuyer, buyer);
        assertEq(escrow.payer, buyer);
        assertEq(escrow.refundBeneficiary, buyer);
        assertEq(escrow.amount, gross);
        assertFalse(escrow.settled);

        AssetRegistry.LockView memory lock = assets.lockOf(atomId);
        assertEq(lock.configId, configId);
        assertEq(lock.assetId, assetA);
        assertEq(lock.settlementEngine, address(engine));
        assertEq(lock.seller, seller);
        assertEq(lock.quantity, quantity);
        assertFalse(lock.settled);

        assertEq(core.activeAtomsForConfig(configId), 1);
        assertEq(vault.activeEscrowsForConfig(configId), 1);
        assertEq(assets.activeLocksForConfig(configId), 1);
        assertEq(vault.totalAccounted(address(sin)), gross);
        assertEq(sin.balanceOf(buyer), buyerBefore - gross);
        assertEq(sin.balanceOf(address(vault)), vaultBefore + gross);
        assertTrue(vault.isSolvent(address(sin)));

        AssetRegistry.AssetView memory assetAfter = assets.assetOf(assetA);
        assertEq(assetAfter.available, assetBefore.available - quantity);
        assertEq(assetAfter.locked, assetBefore.locked + quantity);
        assertTrue(assets.conservationHolds(assetA));
    }

    /// CAEM-LIFE-04, CAEM-ATOM-04, CAEM-PAY-04, CAEM-ASSET-01, CAEM-R3.
    function testFuzz_SRC_SA02_FinalizeReleaseIsAtomicAndFinal(
        uint96 grossSeed,
        uint64 quantitySeed
    ) public {
        uint256 gross = bound(uint256(grossSeed), 10_000, 10 ** 24);
        uint256 quantity = bound(uint256(quantitySeed), 1, 10 ** 18);
        bytes32 atomId = _create(
            _intent(
                102,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                quantity,
                gross
            )
        );

        uint256 sellerBefore = sin.balanceOf(seller);
        uint256 companyBefore = sin.balanceOf(COMPANY);
        uint256 ecosystemBefore = sin.balanceOf(ECOSYSTEM);
        _confirm(atomId);

        uint256 totalFee = gross * 150 / 10_000;
        uint256 companyFee = totalFee / 2;
        uint256 ecosystemFee = totalFee - companyFee;
        uint256 sellerOut = gross - totalFee;
        assertGt(totalFee, 0, "fee-bearing release witness was not reached");

        (ATPTypes.AtomState state, ATPTypes.TerminalOutcome outcome,,) = core.atomStatus(atomId);
        assertEq(uint8(state), uint8(ATPTypes.AtomState.FINALIZED));
        assertEq(uint8(outcome), uint8(ATPTypes.TerminalOutcome.RELEASE));
        assertTrue(engine.settled(atomId));
        assertTrue(vault.escrowOf(atomId).settled);
        assertTrue(assets.lockOf(atomId).settled);
        assertEq(core.activeAtomsForConfig(configId), 0);
        assertEq(vault.activeEscrowsForConfig(configId), 0);
        assertEq(assets.activeLocksForConfig(configId), 0);
        assertEq(vault.totalAccounted(address(sin)), 0);
        assertEq(sin.balanceOf(address(vault)), 0);
        assertEq(sin.balanceOf(seller) - sellerBefore, sellerOut);
        assertEq(sin.balanceOf(COMPANY) - companyBefore, companyFee);
        assertEq(sin.balanceOf(ECOSYSTEM) - ecosystemBefore, ecosystemFee);
        assertEq(sellerOut + companyFee + ecosystemFee, gross);
        assertEq(assets.entitlementOf(assetA, buyer), quantity);
        assertTrue(assets.conservationHolds(assetA));

        bytes32 terminalDigest = _atomPrivateDigest(atomId);
        vm.expectRevert(
            abi.encodeWithSelector(AtomCore.InvalidState.selector, ATPTypes.AtomState.FINALIZED)
        );
        vm.prank(buyer);
        core.confirmCompletion(atomId);

        vm.expectRevert(
            abi.encodeWithSelector(
                AtomCore.UnsupportedTimeoutState.selector, ATPTypes.AtomState.FINALIZED
            )
        );
        vm.prank(KEEPER);
        core.executeTimeout(atomId);
        assertEq(_atomPrivateDigest(atomId), terminalDigest, "terminal observation changed");
    }

    /// CAEM-LIFE-02/03. Both sides of the exact acceptance boundary are reached.
    function test_SRC_SA03_DeadlinePartitionHasNoGapOrOverlap() public {
        ATPTypes.TimePolicy memory policy = _timePolicy();
        bytes32 atomId = _create(
            _intent(
                103,
                ATPTypes.AcceptanceMode.SELLER,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                10,
                10_000
            )
        );
        uint256 acceptanceDeadline = START_TIME + policy.acceptanceWindow;
        uint256 snapshotId = vm.snapshotState();

        vm.warp(acceptanceDeadline - 1);
        vm.prank(seller);
        core.acceptOriginal(atomId);
        (ATPTypes.AtomState beforeState,,,) = core.atomStatus(atomId);
        assertEq(uint8(beforeState), uint8(ATPTypes.AtomState.ACTIVE));
        assertEq(assets.lockedQuantity(atomId), 10, "before-deadline witness did not activate");

        assertTrue(vm.revertToState(snapshotId));
        vm.warp(acceptanceDeadline);
        vm.expectRevert(
            abi.encodeWithSelector(AtomCore.DeadlinePassed.selector, uint64(acceptanceDeadline))
        );
        vm.prank(seller);
        core.acceptOriginal(atomId);

        vm.prank(KEEPER);
        core.executeTimeout(atomId);
        (ATPTypes.AtomState atState, ATPTypes.TerminalOutcome atOutcome,,) = core.atomStatus(atomId);
        assertEq(uint8(atState), uint8(ATPTypes.AtomState.FINALIZED));
        assertEq(uint8(atOutcome), uint8(ATPTypes.TerminalOutcome.EXPIRED));
        assertTrue(engine.settled(atomId), "at-deadline timeout witness did not finalize");
        assertEq(assets.lockedQuantity(atomId), 0);
    }

    /// CAEM-ATOM-05, CAEM-PAY-11 and CAEM-R2 across Core -> Asset -> fee token -> Vault.
    function test_SRC_SA04_DownstreamTokenFailureRefinesWholeTransactionToStutter() public {
        bytes32 victimId = _create(
            _intent(
                104,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                11,
                20_000
            )
        );

        FeeOnTransferToken hostile = new FeeOnTransferToken();
        feePolicy.enableStablecoin(address(hostile));
        hostile.mint(buyer, 100_000);
        vm.prank(buyer);
        hostile.approve(address(vault), type(uint256).max);

        ATPTypes.AtomIntent memory failedIntent = _intent(
            105,
            ATPTypes.AcceptanceMode.NONE,
            ATPTypes.CompletionMode.ROOT_ONLY,
            address(hostile),
            assetA,
            OBJECT_A,
            13,
            30_000
        );
        bytes32 failedId = validator.atomIdFor(address(core), buyer, failedIntent.intentSalt);
        bytes32 beforeDigest = _rollbackDigest(victimId, failedId, address(hostile));
        bytes memory failedSellerSignature = _sellerSignature(failedIntent);

        vm.expectRevert(
            abi.encodeWithSelector(EscrowVault.ExactDepositRequired.selector, 30_000, 29_700)
        );
        vm.prank(buyer);
        core.createAndEscrow(
            failedIntent,
            _timePolicy(),
            _assetPolicy(assetA),
            _resolutionPolicy(),
            bytes(""),
            failedSellerSignature
        );

        assertEq(
            _rollbackDigest(victimId, failedId, address(hostile)),
            beforeDigest,
            "reverted cross-module create did not refine stutter"
        );
        assertFalse(core.consumedIntent(failedId));
        assertEq(vault.escrowOf(failedId).token, address(0));
        assertEq(assets.lockOf(failedId).assetId, bytes32(0));
    }

    /// CAEM-ID-04 and CAEM-C1 with shared token, asset and config aggregates.
    function test_SRC_MA01_FinalizingAFramesPrivateRecordOfB() public {
        bytes32 atomA = _create(
            _intent(
                201,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                17,
                30_000
            )
        );
        bytes32 atomB = _create(
            _intent(
                202,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                19,
                40_000
            )
        );
        assertNotEq(atomA, atomB);
        bytes32 privateB = _atomPrivateDigest(atomB);

        _confirm(atomA);

        assertEq(_atomPrivateDigest(atomB), privateB, "action A changed atom B private state");
        assertFalse(engine.settled(atomB));
        assertEq(assets.lockedQuantity(atomB), 19);
        assertEq(core.activeAtomsForConfig(configId), 1);
        assertEq(vault.activeEscrowsForConfig(configId), 1);
        assertEq(assets.activeLocksForConfig(configId), 1);
    }

    /// CAEM-C2 for two atom-private/token/asset-disjoint finalizations. Config counters are shared
    /// additive footprints and are included in the equality observation.
    function testFuzz_SRC_MA02_DisjointFinalizationsCommute(
        uint96 grossASeed,
        uint96 grossBSeed,
        uint64 quantityASeed,
        uint64 quantityBSeed
    ) public {
        uint256 grossA = bound(uint256(grossASeed), 10_000, 10 ** 24);
        uint256 grossB = bound(uint256(grossBSeed), 10_000, 10 ** 24);
        uint256 quantityA = bound(uint256(quantityASeed), 1, 10 ** 18);
        uint256 quantityB = bound(uint256(quantityBSeed), 1, 10 ** 18);
        bytes32 atomA = _create(
            _intent(
                203,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                quantityA,
                grossA
            )
        );
        bytes32 atomB = _create(
            _intent(
                204,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(stable),
                assetB,
                OBJECT_B,
                quantityB,
                grossB
            )
        );
        assertNotEq(atomA, atomB);
        assertEq(core.activeAtomsForConfig(configId), 2, "two-atom antecedent not reached");
        uint256 snapshotId = vm.snapshotState();

        _confirm(atomA);
        _confirm(atomB);
        bytes32 aThenB = _systemDigest(atomA, atomB, assetA, assetB, address(sin), address(stable));

        assertTrue(vm.revertToState(snapshotId));
        _confirm(atomB);
        _confirm(atomA);
        bytes32 bThenA = _systemDigest(atomA, atomB, assetA, assetB, address(sin), address(stable));

        assertEq(aThenB, bThenA, "disjoint terminal transitions did not commute");
    }

    /// CAEM-C3 bounded witness: same token/asset/config aggregates settle in either serial order.
    function testFuzz_SRC_MA03_SharedAdditiveFinalizationsAreSerializable(
        uint96 grossASeed,
        uint96 grossBSeed,
        uint64 quantityASeed,
        uint64 quantityBSeed
    ) public {
        uint256 grossA = bound(uint256(grossASeed), 10_000, 10 ** 24);
        uint256 grossB = bound(uint256(grossBSeed), 10_000, 10 ** 24);
        uint256 quantityA = bound(uint256(quantityASeed), 1, 10 ** 18);
        uint256 quantityB = bound(uint256(quantityBSeed), 1, 10 ** 18);
        bytes32 atomA = _create(
            _intent(
                205,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                quantityA,
                grossA
            )
        );
        bytes32 atomB = _create(
            _intent(
                206,
                ATPTypes.AcceptanceMode.NONE,
                ATPTypes.CompletionMode.ROOT_ONLY,
                address(sin),
                assetA,
                OBJECT_A,
                quantityB,
                grossB
            )
        );
        assertEq(vault.totalAccounted(address(sin)), grossA + grossB);
        assertEq(assets.assetOf(assetA).locked, quantityA + quantityB);
        uint256 snapshotId = vm.snapshotState();

        _confirm(atomA);
        _confirm(atomB);
        bytes32 aThenB = _systemDigest(atomA, atomB, assetA, assetA, address(sin), address(sin));

        assertTrue(vm.revertToState(snapshotId));
        _confirm(atomB);
        _confirm(atomA);
        bytes32 bThenA = _systemDigest(atomA, atomB, assetA, assetA, address(sin), address(sin));

        assertEq(aThenB, bThenA, "shared additive transitions lack a common serial result");
        assertTrue(assets.conservationHolds(assetA));
        assertTrue(vault.isSolvent(address(sin)));
    }

    function _intent(
        uint256 salt,
        ATPTypes.AcceptanceMode acceptanceMode,
        ATPTypes.CompletionMode completionMode,
        address token,
        bytes32 targetAsset,
        bytes32 objectRef,
        uint256 quantity,
        uint256 gross
    ) private view returns (ATPTypes.AtomIntent memory intent) {
        ATPTypes.TimePolicy memory timePolicy = _timePolicy();
        ATPTypes.AssetPolicy memory assetPolicy = _assetPolicy(targetAsset);
        ATPTypes.ResolutionPolicy memory resolutionPolicy = _resolutionPolicy();
        intent = ATPTypes.AtomIntent({
            profileId: PROFILE,
            rootBuyer: buyer,
            rootSeller: seller,
            payer: buyer,
            refundBeneficiary: buyer,
            objectRef: objectRef,
            quantity: quantity,
            settlementToken: token,
            grossValue: gross,
            acceptanceMode: acceptanceMode,
            completionMode: completionMode,
            timePolicyHash: validator.hashTimePolicy(timePolicy),
            assetPolicyHash: validator.hashAssetPolicy(assetPolicy),
            resolutionPolicyHash: validator.hashResolutionPolicy(resolutionPolicy),
            expectedFeePolicyHash: feePolicy.snapshotHash(token),
            commercialPolicyHash: keccak256(abi.encode("ATP_SOURCE_LINK_TERMS", salt)),
            configId: configId,
            intentDeadline: uint64(block.timestamp + 7 days),
            intentSalt: salt
        });
    }

    function _create(ATPTypes.AtomIntent memory intent) private returns (bytes32 atomId) {
        bytes memory sellerSignature = intent.acceptanceMode == ATPTypes.AcceptanceMode.NONE
            ? _sellerSignature(intent)
            : bytes("");
        vm.prank(buyer);
        atomId = core.createAndEscrow(
            intent,
            _timePolicy(),
            _assetPolicy(intent.quantity == 0 ? bytes32(0) : _assetFromIntent(intent)),
            _resolutionPolicy(),
            bytes(""),
            sellerSignature
        );
    }

    function _assetFromIntent(ATPTypes.AtomIntent memory intent) private view returns (bytes32) {
        if (intent.objectRef == OBJECT_A) return assetA;
        if (intent.objectRef == OBJECT_B) return assetB;
        revert("unknown source-linked object");
    }

    function _confirm(bytes32 atomId) private {
        vm.prank(buyer);
        core.confirmCompletion(atomId);
    }

    function _timePolicy() private pure returns (ATPTypes.TimePolicy memory) {
        return ATPTypes.TimePolicy({
            acceptanceWindow: 1 days,
            reacceptanceWindow: 12 hours,
            executionDuration: 2 days,
            challengeWindow: 1 days,
            resolutionWindow: 1 days
        });
    }

    function _assetPolicy(bytes32 targetAsset) private pure returns (ATPTypes.AssetPolicy memory) {
        return ATPTypes.AssetPolicy({
            assetId: targetAsset,
            releaseDisposition: targetAsset == bytes32(0)
                ? ATPTypes.AssetDisposition.NONE
                : ATPTypes.AssetDisposition.ENTITLE_BUYER,
            staleDisposition: targetAsset == bytes32(0)
                ? ATPTypes.AssetDisposition.NONE
                : ATPTypes.AssetDisposition.UNLOCK_SELLER
        });
    }

    function _resolutionPolicy() private pure returns (ATPTypes.ResolutionPolicy memory) {
        return ATPTypes.ResolutionPolicy({ staleSellerShareBps: 5_000 });
    }

    function _sellerSignature(ATPTypes.AtomIntent memory intent)
        private
        view
        returns (bytes memory)
    {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(
            SELLER_KEY, validator.hashIntentDigest(address(core), intent)
        );
        return abi.encodePacked(r, s, v);
    }

    function _atomPrivateDigest(bytes32 atomId) private view returns (bytes32) {
        (
            ATPTypes.AtomState state,
            ATPTypes.TerminalOutcome outcome,
            bytes32 observedConfig,
            ATPTypes.CompletionMode completionMode
        ) = core.atomStatus(atomId);
        IAtomCore.ReceiptData memory receipt = core.receiptData(atomId);
        IEscrowVault.EscrowView memory escrow = vault.escrowOf(atomId);
        AssetRegistry.LockView memory lock = assets.lockOf(atomId);
        return keccak256(
            abi.encode(
                state,
                outcome,
                observedConfig,
                completionMode,
                receipt,
                escrow,
                lock,
                core.consumedIntent(atomId),
                engine.settled(atomId)
            )
        );
    }

    function _rollbackDigest(bytes32 victimId, bytes32 failedId, address hostileToken)
        private
        view
        returns (bytes32)
    {
        IEscrowVault.EscrowView memory failedEscrow = vault.escrowOf(failedId);
        AssetRegistry.LockView memory failedLock = assets.lockOf(failedId);
        return keccak256(
            abi.encode(
                _atomPrivateDigest(victimId),
                core.consumedIntent(failedId),
                failedEscrow,
                failedLock,
                assets.assetOf(assetA),
                core.activeAtomsForConfig(configId),
                vault.activeEscrowsForConfig(configId),
                assets.activeLocksForConfig(configId),
                vault.totalAccounted(address(sin)),
                vault.totalAccounted(hostileToken),
                sin.balanceOf(address(vault)),
                IERC20(hostileToken).balanceOf(address(vault)),
                IERC20(hostileToken).balanceOf(buyer)
            )
        );
    }

    function _systemDigest(
        bytes32 atomIdA,
        bytes32 atomIdB,
        bytes32 observedAssetA,
        bytes32 observedAssetB,
        address tokenA,
        address tokenB
    ) private view returns (bytes32) {
        return keccak256(
            abi.encode(
                _atomPrivateDigest(atomIdA),
                _atomPrivateDigest(atomIdB),
                assets.assetOf(observedAssetA),
                assets.assetOf(observedAssetB),
                assets.entitlementOf(observedAssetA, buyer),
                assets.entitlementOf(observedAssetB, buyer),
                core.activeAtomsForConfig(configId),
                vault.activeEscrowsForConfig(configId),
                assets.activeLocksForConfig(configId),
                vault.totalAccounted(tokenA),
                vault.totalAccounted(tokenB),
                IERC20(tokenA).balanceOf(address(vault)),
                IERC20(tokenB).balanceOf(address(vault)),
                IERC20(tokenA).balanceOf(buyer),
                IERC20(tokenB).balanceOf(buyer),
                IERC20(tokenA).balanceOf(seller),
                IERC20(tokenB).balanceOf(seller),
                IERC20(tokenA).balanceOf(COMPANY),
                IERC20(tokenB).balanceOf(COMPANY),
                IERC20(tokenA).balanceOf(ECOSYSTEM),
                IERC20(tokenB).balanceOf(ECOSYSTEM),
                vault.isSolvent(tokenA),
                vault.isSolvent(tokenB),
                assets.conservationHolds(observedAssetA),
                assets.conservationHolds(observedAssetB)
            )
        );
    }
}
