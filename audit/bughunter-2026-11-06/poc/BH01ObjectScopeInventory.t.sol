// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { AssetRegistry } from "../../../src/asset/AssetRegistry.sol";
import { ProtocolConfigRegistry } from "../../../src/config/ProtocolConfigRegistry.sol";
import { AtomCore } from "../../../src/core/AtomCore.sol";
import { IntentValidator } from "../../../src/core/IntentValidator.sol";
import { DelegationManager } from "../../../src/delegation/DelegationManager.sol";
import { ATPConstants } from "../../../src/libraries/ATPConstants.sol";
import { ArbitrationCaseManager } from "../../../src/resolution/ArbitrationCaseManager.sol";
import { ArbitrationAwardAuthority } from "../../../src/resolution/ArbitrationAwardAuthority.sol";
import { EscrowVault } from "../../../src/settlement/EscrowVault.sol";
import { SettlementEngine } from "../../../src/settlement/SettlementEngine.sol";
import { SettlementFeePolicy } from "../../../src/settlement/SettlementFeePolicy.sol";
import { ATPTypes } from "../../../src/types/ATPTypes.sol";
import { MockERC20 } from "../../../test/settlement/mocks/MockTokens.sol";

/// @dev Dispute authorities need real code; this fixture never asks them to sign.
contract BH01FixtureAuthority {
    function isValidSignature(bytes32, bytes calldata) external pure returns (bytes4) {
        return 0xffffffff;
    }
}

/// @notice BH-01 PoC: a Seller session scoped by objectRef does not bound the inventory sold.
/// @dev Core admits any (objectRef, assetId) pair whose asset belongs to rootSeller. The session's
///      objectScope therefore constrains only a buyer-chosen label. DelegationManager also treats
///      objectScope as sufficient "bounded scope" for NO_EXPIRY sessions.
contract BH01ObjectScopeInventoryTest is Test {
    uint256 private constant BUYER_KEY = 0xB0B;
    uint256 private constant SELLER_KEY = 0x5E11;
    uint256 private constant AGENT_KEY = 0xA631;
    uint256 private constant INVENTORY = 100;
    uint256 private constant QUANTITY = 10;
    uint256 private constant CHEAP_UNIT_FLOOR = 1_000;
    bytes32 private constant PROFILE = keccak256("BH01_PROFILE");
    bytes32 private constant CHEAP_OBJECT = keccak256("cheap-object");
    bytes32 private constant PREMIUM_OBJECT = keccak256("premium-object");

    address private buyer;
    address private seller;
    address private agent;
    MockERC20 private usdc;
    AtomCore private core;
    IntentValidator private validator;
    ProtocolConfigRegistry private registry;
    DelegationManager private manager;
    AssetRegistry private assets;
    EscrowVault private vault;
    SettlementFeePolicy private fees;
    ArbitrationCaseManager private arbitration;
    bytes32 private configId;
    bytes32 private cheapAsset;
    bytes32 private premiumAsset;

    function setUp() public {
        vm.warp(1_000_000);
        buyer = vm.addr(BUYER_KEY);
        seller = vm.addr(SELLER_KEY);
        agent = vm.addr(AGENT_KEY);
        usdc = new MockERC20("USD Coin", "USDC");
        MockERC20 sin = new MockERC20("Sinera", "SIN");
        registry = new ProtocolConfigRegistry(address(this), address(this));
        validator = new IntentValidator();
        core = new AtomCore(address(registry), address(validator));
        registry.bindAtomCore(address(core));
        vault = new EscrowVault(address(this), address(core));
        assets = new AssetRegistry(address(this), address(core));
        fees = new SettlementFeePolicy(
            address(this), address(this), address(vault), address(sin), address(0xC011),
            address(0xEC05), address(0xD15FEE)
        );
        fees.enableStablecoin(address(usdc));
        SettlementEngine engine =
            new SettlementEngine(address(this), address(core), vault, assets, fees);
        manager = new DelegationManager(address(this), address(core));
        arbitration = new ArbitrationCaseManager(
            address(core),
            address(new BH01FixtureAuthority()),
            address(new BH01FixtureAuthority()),
            address(new BH01FixtureAuthority()),
            address(new ArbitrationAwardAuthority(vm.addr(0xAA1), vm.addr(0xAA2), vm.addr(0xAA3)))
        );
        vault.grantRole(vault.DEPOSITOR_ROLE(), address(core));
        assets.grantRole(assets.RESERVER_ROLE(), address(core));
        manager.grantRole(manager.CONSUMER_ROLE(), address(core));
        configId = registry.registerConfig(
            ProtocolConfigRegistry.ConfigInput({
                escrowVault: address(vault),
                assetRegistry: address(assets),
                feePolicy: address(fees),
                settlementEngine: address(engine),
                delegationManager: address(manager),
                arbitrationCaseManager: address(arbitration),
                authorityProfileHash: arbitration.authorityProfileHash()
            })
        );
        registry.activateConfig(configId);

        vm.startPrank(seller);
        cheapAsset = assets.createAsset(CHEAP_OBJECT, INVENTORY, 1, 1);
        premiumAsset = assets.createAsset(PREMIUM_OBJECT, INVENTORY, 1, 1);
        vm.stopPrank();
        usdc.mint(buyer, 10_000_000);
        vm.prank(buyer);
        usdc.approve(address(vault), type(uint256).max);
    }

    /// The Seller intends: "the agent may accept orders for CHEAP_OBJECT at >= 1,000 per unit".
    /// A buyer labels the order CHEAP_OBJECT but reserves the premium inventory at that price.
    function testObjectScopedSellerSessionAcceptsDifferentInventory() public {
        bytes32 sessionId = _sellerSession(ATPTypes.DelegationLifetime.UNTIL_TIMESTAMP);
        bytes32 atomId = _createPending(CHEAP_OBJECT, premiumAsset);

        vm.prank(agent);
        core.acceptOriginalWithSession(atomId, sessionId);

        (ATPTypes.AtomState state,,,) = core.atomStatus(atomId);
        assertEq(uint8(state), uint8(ATPTypes.AtomState.ACTIVE));
        assertEq(core.receiptData(atomId).objectRef, CHEAP_OBJECT);
        assertEq(core.receiptData(atomId).assetId, premiumAsset);
        assertEq(assets.lockOf(atomId).assetId, premiumAsset);
        assertEq(assets.assetOf(premiumAsset).available, INVENTORY - QUANTITY);
        assertEq(assets.assetOf(cheapAsset).available, INVENTORY);
    }

    /// The same mismatch passes the NO_EXPIRY "bounded scope" rule with objectScope alone.
    function testNoExpiryObjectOnlySessionIsAcceptedAndUsableForAnyInventory() public {
        bytes32 sessionId = _sellerSession(ATPTypes.DelegationLifetime.NO_EXPIRY);
        bytes32 atomId = _createPending(CHEAP_OBJECT, premiumAsset);

        vm.prank(agent);
        core.acceptOriginalWithSession(atomId, sessionId);
        assertEq(assets.lockOf(atomId).assetId, premiumAsset);
        assertTrue(manager.isSessionActive(sessionId));
    }

    /// Control: asset scope binds the actual inventory and rejects the substitution.
    function testAssetScopeRejectsTheSameSubstitution() public {
        ATPTypes.DelegationTerms memory terms =
            _terms(ATPTypes.DelegationLifetime.UNTIL_TIMESTAMP);
        terms.assetScope = cheapAsset;
        vm.prank(seller);
        bytes32 sessionId = manager.createSession(terms);
        bytes32 atomId = _createPending(CHEAP_OBJECT, premiumAsset);

        vm.expectRevert(
            abi.encodeWithSelector(DelegationManager.AssetMismatch.selector, cheapAsset, premiumAsset)
        );
        vm.prank(agent);
        core.acceptOriginalWithSession(atomId, sessionId);
    }

    function _sellerSession(ATPTypes.DelegationLifetime lifetime) private returns (bytes32) {
        ATPTypes.DelegationTerms memory terms = _terms(lifetime);
        vm.prank(seller);
        return manager.createSession(terms);
    }

    function _terms(ATPTypes.DelegationLifetime lifetime)
        private
        view
        returns (ATPTypes.DelegationTerms memory terms)
    {
        terms.root = seller;
        terms.delegate = agent;
        terms.configId = configId;
        terms.profileScope = PROFILE;
        terms.settlementToken = address(usdc);
        terms.objectScope = CHEAP_OBJECT;
        terms.resolutionPolicyScope = validator.hashResolutionPolicy(_resolution());
        terms.completionModeMask = uint8(1) << uint8(ATPTypes.CompletionMode.ROOT_ONLY);
        terms.minAcceptanceWindow = 1 days;
        terms.maxAcceptanceWindow = 1 days;
        terms.minReacceptanceWindow = 12 hours;
        terms.maxReacceptanceWindow = 12 hours;
        terms.minExecutionDuration = 1 days;
        terms.maxExecutionDuration = 1 days;
        terms.minChallengeWindow = 1 days;
        terms.maxChallengeWindow = 1 days;
        terms.actionMask = ATPConstants.SELL_ACCEPT_ORIGINAL;
        terms.lifetime = lifetime;
        if (lifetime == ATPTypes.DelegationLifetime.UNTIL_TIMESTAMP) {
            terms.validUntil = uint64(block.timestamp + 7 days);
        }
        terms.periodSeconds = 1 days;
        terms.maxPerAtom = 1_000_000;
        terms.maxPerPeriod = 1_000_000;
        terms.minGrossValue = 1;
        terms.minUnitPrice = CHEAP_UNIT_FLOOR;
    }

    function _createPending(bytes32 objectRef, bytes32 assetId) private returns (bytes32) {
        ATPTypes.TimePolicy memory timePolicy = ATPTypes.TimePolicy(1 days, 12 hours, 1 days, 1 days);
        ATPTypes.AssetPolicy memory assetPolicy =
            ATPTypes.AssetPolicy(assetId, ATPTypes.AssetDisposition.ENTITLE_BUYER);
        ATPTypes.ResolutionPolicy memory resolution = _resolution();
        ATPTypes.AtomIntent memory intent = ATPTypes.AtomIntent({
            profileId: PROFILE,
            rootBuyer: buyer,
            rootSeller: seller,
            payer: buyer,
            refundBeneficiary: buyer,
            objectRef: objectRef,
            quantity: QUANTITY,
            settlementToken: address(usdc),
            grossValue: QUANTITY * CHEAP_UNIT_FLOOR,
            acceptanceMode: ATPTypes.AcceptanceMode.SELLER,
            completionMode: ATPTypes.CompletionMode.ROOT_ONLY,
            timePolicyHash: validator.hashTimePolicy(timePolicy),
            assetPolicyHash: validator.hashAssetPolicy(assetPolicy),
            resolutionPolicyHash: validator.hashResolutionPolicy(resolution),
            expectedFeePolicyHash: fees.snapshotHash(address(usdc)),
            commercialPolicyHash: keccak256("bh01-terms"),
            configId: configId,
            intentDeadline: uint64(block.timestamp + 1 days),
            intentSalt: uint256(keccak256(abi.encode(objectRef, assetId, block.number)))
        });
        vm.prank(buyer);
        return core.createAndEscrow(intent, timePolicy, assetPolicy, resolution, "", "", "", "");
    }

    function _resolution() private view returns (ATPTypes.ResolutionPolicy memory) {
        return ATPTypes.ResolutionPolicy(
            ATPTypes.DisputeOpeningMode.EITHER_ROOT,
            arbitration.authorityProfileHash(),
            keccak256("bh01-agreement"),
            30 days
        );
    }
}

