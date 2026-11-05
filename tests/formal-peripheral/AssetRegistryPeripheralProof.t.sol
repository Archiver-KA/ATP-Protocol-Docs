// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { AssetRegistry } from "../../src/asset/AssetRegistry.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract AssetPeripheralRoleCaller {
    function reserve(
        AssetRegistry registry,
        bytes32 configId,
        bytes32 atomId,
        bytes32 assetId,
        address settlementEngine,
        address seller,
        uint256 quantity
    ) external returns (bool ok) {
        (ok,) = address(registry)
            .call(
                abi.encodeCall(
                    AssetRegistry.reserve,
                    (configId, atomId, assetId, settlementEngine, seller, quantity)
                )
            );
    }

    function settle(
        AssetRegistry registry,
        bytes32 configId,
        bytes32 atomId,
        address buyer,
        ATPTypes.SettlementDecision calldata decision
    ) external returns (bool ok) {
        (ok,) = address(registry)
            .call(abi.encodeCall(AssetRegistry.settle, (configId, atomId, buyer, decision)));
    }
}

/// @notice Production-import source obligations for AssetRegistry.
/// @dev This is a bounded source slice. Full ASSET/CAEM claims remain OPEN.
contract AssetRegistryPeripheralProof is Test {
    address private constant SELLER = address(0x5E11);
    address private constant BUYER = address(0xB0B);
    bytes32 private constant CONFIG = keccak256("PERIPHERAL_ASSET_CONFIG");
    bytes32 private constant OBJECT = keccak256("PERIPHERAL_ASSET_OBJECT");
    bytes32 private constant ATOM_A = keccak256("PERIPHERAL_ASSET_ATOM_A");
    bytes32 private constant ATOM_B = keccak256("PERIPHERAL_ASSET_ATOM_B");
    bytes32 private constant ATOM_AUTH = keccak256("PERIPHERAL_ASSET_ATOM_AUTH");
    bytes32 private constant ATOM_UNIT = keccak256("PERIPHERAL_ASSET_ATOM_UNIT");

    AssetRegistry private registry;
    AssetPeripheralRoleCaller private roleCaller;
    bytes32 private assetId;

    function setUp() public {
        registry = new AssetRegistry(address(this), address(this));
        registry.grantRole(registry.RESERVER_ROLE(), address(this));
        registry.grantRole(registry.SETTLER_ROLE(), address(this));
        roleCaller = new AssetPeripheralRoleCaller();
        assetId = registry.createAssetFor(SELLER, OBJECT, 1_000, 1, 1);
    }

    /// ASSET-01/02 bounded two-atom slice: settlement order cannot mix independent locks.
    function check_AssetTwoAtomInterleavingConserves(
        uint8 firstSeed,
        uint8 secondSeed,
        uint8 splitSeed
    ) public {
        uint256 first = uint256(firstSeed) + 1;
        uint256 second = uint256(secondSeed) + 1;
        registry.reserve(CONFIG, ATOM_A, assetId, address(this), SELLER, first);
        registry.reserve(CONFIG, ATOM_B, assetId, address(this), SELLER, second);

        uint256 entitled = uint256(splitSeed) % (second + 1);
        registry.settle(CONFIG, ATOM_B, BUYER, _decision(entitled, 0, second - entitled, 0));
        AssetRegistry.AssetView memory middle = registry.assetOf(assetId);
        assert(registry.activeLocksForConfig(CONFIG) == 1);
        assert(registry.lockedQuantity(ATOM_A) == first);
        assert(registry.lockedQuantity(ATOM_B) == 0);
        assert(middle.locked == first);
        assert(registry.conservationHolds(assetId));

        registry.settle(CONFIG, ATOM_A, BUYER, _decision(first, 0, 0, 0));
        assert(registry.activeLocksForConfig(CONFIG) == 0);
        assert(registry.lockedQuantity(ATOM_A) == 0);
        assert(registry.conservationHolds(assetId));
    }

    /// ASSET-02 bounded stutter slice: an inexact disposition leaves the lock and inventory intact.
    function check_AssetInvalidDispositionIsStutter(uint8 quantitySeed) public {
        uint256 quantity = uint256(quantitySeed) + 1;
        registry.reserve(CONFIG, ATOM_A, assetId, address(this), SELLER, quantity);
        AssetRegistry.AssetView memory beforeAsset = registry.assetOf(assetId);

        uint256 inexact = quantity - 1;
        (bool ok,) = address(registry)
            .call(
                abi.encodeCall(
                    AssetRegistry.settle, (CONFIG, ATOM_A, BUYER, _decision(inexact, 0, 0, 0))
                )
            );

        AssetRegistry.AssetView memory afterAsset = registry.assetOf(assetId);
        assert(!ok);
        assert(registry.lockedQuantity(ATOM_A) == quantity);
        assert(registry.activeLocksForConfig(CONFIG) == 1);
        assert(afterAsset.available == beforeAsset.available);
        assert(afterAsset.locked == beforeAsset.locked);
        assert(registry.conservationHolds(assetId));
    }

    /// ASSET-03 bounded caller slice: role membership cannot bypass immutable caller snapshots.
    function check_AssetExactCoreAndEngineCallers(uint8 quantitySeed) public {
        uint256 quantity = uint256(quantitySeed) + 1;
        registry.grantRole(registry.RESERVER_ROLE(), address(roleCaller));
        registry.grantRole(registry.SETTLER_ROLE(), address(roleCaller));

        bool reserved = roleCaller.reserve(
            registry, CONFIG, ATOM_AUTH, assetId, address(this), SELLER, quantity
        );
        assert(!reserved);
        assert(registry.lockedQuantity(ATOM_AUTH) == 0);

        registry.reserve(CONFIG, ATOM_AUTH, assetId, address(this), SELLER, quantity);
        bool settled =
            roleCaller.settle(registry, CONFIG, ATOM_AUTH, BUYER, _decision(quantity, 0, 0, 0));
        assert(!settled);
        assert(registry.lockedQuantity(ATOM_AUTH) == quantity);
        assert(registry.conservationHolds(assetId));
    }

    /// ASSET-04 bounded refinement slice: unit preflight agrees with the accepted production split.
    function check_AssetUnitPreflightMatchesSettlement() public {
        bytes32 unitAsset =
            registry.createAssetFor(SELLER, keccak256("PERIPHERAL_UNIT_OBJECT"), 100, 4, 2);
        registry.reserve(CONFIG, ATOM_UNIT, unitAsset, address(this), SELLER, 20);
        ATPTypes.SettlementDecision memory valid = _decision(8, 0, 12, 0);
        ATPTypes.SettlementDecision memory invalid = _decision(7, 0, 13, 0);

        assert(registry.isValidSettlementDecision(ATOM_UNIT, valid));
        assert(!registry.isValidSettlementDecision(ATOM_UNIT, invalid));
        registry.settle(CONFIG, ATOM_UNIT, BUYER, valid);
        assert(registry.entitlementOf(unitAsset, BUYER) == 8);
        assert(registry.lockedQuantity(ATOM_UNIT) == 0);
        assert(registry.conservationHolds(unitAsset));
    }

    function _decision(uint256 entitled, uint256 consumed, uint256 unlocked, uint256 burned)
        private
        pure
        returns (ATPTypes.SettlementDecision memory)
    {
        return ATPTypes.SettlementDecision({
            outcome: ATPTypes.TerminalOutcome.SPLIT,
            sellerShareBps: 5_000,
            entitledToBuyer: entitled,
            consumedForBuyer: consumed,
            unlockedToSeller: unlocked,
            burned: burned,
            resolutionId: bytes32(0)
        });
    }
}
