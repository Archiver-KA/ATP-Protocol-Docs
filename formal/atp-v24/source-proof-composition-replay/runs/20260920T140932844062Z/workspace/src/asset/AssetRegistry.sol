// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { IAssetRegistry } from "../interfaces/IAssetRegistry.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice Authoritative seller inventory, atom locks, and terminal asset entitlements.
contract AssetRegistry is AccessControl, IAssetRegistry, IProtocolModule {
    bytes32 private constant ASSET_ID_V1 = keccak256("ATP_ASSET_ID_V1");

    bytes32 public constant ISSUER_ROLE = keccak256("ISSUER_ROLE");
    bytes32 public constant RESERVER_ROLE = keccak256("RESERVER_ROLE");
    /// @dev Legacy identifier only; settlement authorization is the asset lock's exact Engine.
    bytes32 public constant SETTLER_ROLE = keccak256("SETTLER_ROLE");

    struct AssetView {
        address seller;
        uint256 totalMinted;
        uint256 available;
        uint256 locked;
        uint256 entitled;
        uint256 consumed;
        uint256 burned;
        uint256 minimumQuantity;
        uint256 quantityStep;
    }

    struct LockView {
        bytes32 configId;
        bytes32 assetId;
        address settlementEngine;
        address seller;
        uint256 quantity;
        bool settled;
    }

    mapping(bytes32 assetId => AssetView asset) private _assets;
    mapping(bytes32 atomId => LockView lock) private _locks;
    mapping(bytes32 configId => uint256 activeCount) public override activeLocksForConfig;
    mapping(bytes32 assetId => mapping(address beneficiary => uint256 quantity)) public
        entitlementOf;
    mapping(bytes32 assetId => mapping(address beneficiary => uint256 quantity)) public consumedFor;

    address public immutable atomCore;

    error ZeroAddress();
    error InvalidIdentifier();
    error AssetAlreadyExists(bytes32 assetId);
    error AssetNotFound(bytes32 assetId);
    error NotAssetSeller(bytes32 assetId, address caller);
    error InvalidUnit(uint256 minimumQuantity, uint256 quantityStep);
    error InvalidQuantity(uint256 quantity, uint256 minimumQuantity, uint256 quantityStep);
    error InsufficientAvailable(bytes32 assetId, uint256 requested, uint256 available);
    error SellerMismatch(bytes32 assetId, address expected, address supplied);
    error LockAlreadyExists(bytes32 atomId);
    error LockNotFound(bytes32 atomId);
    error LockAlreadySettled(bytes32 atomId);
    error ConfigMismatch(bytes32 expected, bytes32 supplied);
    error AssetConservationViolation(uint256 locked, uint256 distributed);
    error InvalidBeneficiary();
    error UnauthorizedAtomCore(address caller);
    error UnauthorizedSettlementEngine(address expected, address caller);

    event AssetCreated(
        bytes32 indexed assetId,
        address indexed seller,
        uint256 initialQuantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    );
    event InventoryIncreased(
        bytes32 indexed assetId, address indexed seller, uint256 quantity, uint256 totalMinted
    );
    event AssetReserved(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        bytes32 indexed assetId,
        address settlementEngine,
        address seller,
        uint256 quantity
    );
    event AssetSettled(
        bytes32 indexed atomId,
        bytes32 indexed assetId,
        address indexed buyer,
        uint256 entitledToBuyer,
        uint256 consumedForBuyer,
        uint256 unlockedToSeller,
        uint256 burned
    );

    constructor(address admin, address atomCore_) {
        if (admin == address(0) || atomCore_ == address(0)) revert ZeroAddress();
        atomCore = atomCore_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(ISSUER_ROLE, admin);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Creates namespaced inventory owned by the calling root seller.
    function createAsset(
        bytes32 objectRef,
        uint256 initialQuantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    ) external returns (bytes32 assetId) {
        if (objectRef == bytes32(0)) revert InvalidIdentifier();
        assetId = assetIdFor(msg.sender, objectRef);
        _createAsset(assetId, msg.sender, initialQuantity, minimumQuantity, quantityStep);
    }

    function assetIdFor(address seller, bytes32 objectRef) public view returns (bytes32) {
        if (seller == address(0) || objectRef == bytes32(0)) revert InvalidIdentifier();
        return keccak256(abi.encode(ASSET_ID_V1, block.chainid, address(this), seller, objectRef));
    }

    /// @notice Creates inventory for a seller through an authorized issuer adapter or AtomCore.
    function createAssetFor(
        address seller,
        bytes32 objectRef,
        uint256 initialQuantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    ) external onlyRole(ISSUER_ROLE) returns (bytes32 assetId) {
        if (objectRef == bytes32(0)) revert InvalidIdentifier();
        assetId = assetIdFor(seller, objectRef);
        _createAsset(assetId, seller, initialQuantity, minimumQuantity, quantityStep);
    }

    function increaseInventory(bytes32 assetId, uint256 quantity) external {
        AssetView storage asset = _assetOrRevert(assetId);
        if (msg.sender != asset.seller) revert NotAssetSeller(assetId, msg.sender);
        _increaseInventory(assetId, asset, quantity);
    }

    function increaseInventoryFor(bytes32 assetId, uint256 quantity)
        external
        onlyRole(ISSUER_ROLE)
    {
        AssetView storage asset = _assetOrRevert(assetId);
        _increaseInventory(assetId, asset, quantity);
    }

    function reserve(
        bytes32 configId,
        bytes32 atomId,
        bytes32 assetId,
        address settlementEngine,
        address seller,
        uint256 quantity
    ) external onlyRole(RESERVER_ROLE) {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        if (configId == bytes32(0) || atomId == bytes32(0) || assetId == bytes32(0)) {
            revert InvalidIdentifier();
        }
        if (settlementEngine == address(0)) revert ZeroAddress();
        if (_locks[atomId].assetId != bytes32(0)) revert LockAlreadyExists(atomId);

        AssetView storage asset = _assetOrRevert(assetId);
        if (seller != asset.seller) revert SellerMismatch(assetId, asset.seller, seller);
        _validateQuantity(quantity, asset.minimumQuantity, asset.quantityStep);
        if (quantity > asset.available) {
            revert InsufficientAvailable(assetId, quantity, asset.available);
        }

        asset.available -= quantity;
        asset.locked += quantity;
        _locks[atomId] = LockView({
            configId: configId,
            assetId: assetId,
            settlementEngine: settlementEngine,
            seller: seller,
            quantity: quantity,
            settled: false
        });
        activeLocksForConfig[configId] += 1;

        emit AssetReserved(atomId, configId, assetId, settlementEngine, seller, quantity);
    }

    function settle(
        bytes32 configId,
        bytes32 atomId,
        address buyer,
        ATPTypes.SettlementDecision calldata decision
    ) external {
        LockView storage assetLock = _locks[atomId];
        if (assetLock.assetId == bytes32(0)) revert LockNotFound(atomId);
        if (assetLock.settled) revert LockAlreadySettled(atomId);
        if (msg.sender != assetLock.settlementEngine) {
            revert UnauthorizedSettlementEngine(assetLock.settlementEngine, msg.sender);
        }
        if (assetLock.configId != configId) {
            revert ConfigMismatch(assetLock.configId, configId);
        }

        uint256 distributed = decision.entitledToBuyer + decision.consumedForBuyer
            + decision.unlockedToSeller + decision.burned;
        if (distributed != assetLock.quantity) {
            revert AssetConservationViolation(assetLock.quantity, distributed);
        }
        if (
            buyer == address(0) && (decision.entitledToBuyer != 0 || decision.consumedForBuyer != 0)
        ) revert InvalidBeneficiary();

        AssetView storage asset = _assets[assetLock.assetId];
        _validateDispositionQuantity(
            decision.entitledToBuyer, asset.minimumQuantity, asset.quantityStep
        );
        _validateDispositionQuantity(
            decision.consumedForBuyer, asset.minimumQuantity, asset.quantityStep
        );
        _validateDispositionQuantity(
            decision.unlockedToSeller, asset.minimumQuantity, asset.quantityStep
        );
        _validateDispositionQuantity(decision.burned, asset.minimumQuantity, asset.quantityStep);

        assetLock.settled = true;
        asset.locked -= assetLock.quantity;
        activeLocksForConfig[configId] -= 1;

        if (decision.entitledToBuyer != 0) {
            asset.entitled += decision.entitledToBuyer;
            entitlementOf[assetLock.assetId][buyer] += decision.entitledToBuyer;
        }
        if (decision.consumedForBuyer != 0) {
            asset.consumed += decision.consumedForBuyer;
            consumedFor[assetLock.assetId][buyer] += decision.consumedForBuyer;
        }
        if (decision.unlockedToSeller != 0) {
            asset.available += decision.unlockedToSeller;
        }
        if (decision.burned != 0) {
            asset.burned += decision.burned;
        }

        emit AssetSettled(
            atomId,
            assetLock.assetId,
            buyer,
            decision.entitledToBuyer,
            decision.consumedForBuyer,
            decision.unlockedToSeller,
            decision.burned
        );
    }

    function assetOf(bytes32 assetId) external view returns (AssetView memory) {
        return _assets[assetId];
    }

    function lockOf(bytes32 atomId) external view returns (LockView memory) {
        return _locks[atomId];
    }

    function lockedQuantity(bytes32 atomId) external view returns (uint256) {
        LockView storage assetLock = _locks[atomId];
        return assetLock.settled ? 0 : assetLock.quantity;
    }

    /// @notice Preflights a terminal asset split against the immutable lock and unit rules.
    /// @dev AtomCore preflights a consensus decision before consuming the case, so invalid
    ///      asset allocations cannot consume an authorization or commit terminal state.
    function isValidSettlementDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision
    ) external view returns (bool) {
        LockView storage assetLock = _locks[atomId];
        if (assetLock.assetId == bytes32(0) || assetLock.settled) return false;

        (bool sumValid, uint256 distributed) = _assetTotal(decision);
        if (!sumValid || distributed != assetLock.quantity) return false;

        AssetView storage asset = _assets[assetLock.assetId];
        return _isValidDispositionQuantity(
            decision.entitledToBuyer, asset.minimumQuantity, asset.quantityStep
        )
            && _isValidDispositionQuantity(
            decision.consumedForBuyer, asset.minimumQuantity, asset.quantityStep
        )
            && _isValidDispositionQuantity(
            decision.unlockedToSeller, asset.minimumQuantity, asset.quantityStep
        ) && _isValidDispositionQuantity(decision.burned, asset.minimumQuantity, asset.quantityStep);
    }

    function conservationHolds(bytes32 assetId) external view returns (bool) {
        AssetView storage asset = _assets[assetId];
        return asset.totalMinted
            == asset.available + asset.locked + asset.entitled + asset.consumed + asset.burned;
    }

    function _createAsset(
        bytes32 assetId,
        address seller,
        uint256 initialQuantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    ) private {
        if (assetId == bytes32(0)) revert InvalidIdentifier();
        if (seller == address(0)) revert ZeroAddress();
        if (_assets[assetId].seller != address(0)) revert AssetAlreadyExists(assetId);
        if (minimumQuantity == 0 || quantityStep == 0 || minimumQuantity < quantityStep) {
            revert InvalidUnit(minimumQuantity, quantityStep);
        }
        _validateQuantity(initialQuantity, minimumQuantity, quantityStep);

        _assets[assetId] = AssetView({
            seller: seller,
            totalMinted: initialQuantity,
            available: initialQuantity,
            locked: 0,
            entitled: 0,
            consumed: 0,
            burned: 0,
            minimumQuantity: minimumQuantity,
            quantityStep: quantityStep
        });

        emit AssetCreated(assetId, seller, initialQuantity, minimumQuantity, quantityStep);
    }

    function _increaseInventory(bytes32 assetId, AssetView storage asset, uint256 quantity)
        private
    {
        _validateQuantity(quantity, asset.minimumQuantity, asset.quantityStep);
        asset.totalMinted += quantity;
        asset.available += quantity;
        emit InventoryIncreased(assetId, asset.seller, quantity, asset.totalMinted);
    }

    function _assetOrRevert(bytes32 assetId) private view returns (AssetView storage asset) {
        asset = _assets[assetId];
        if (asset.seller == address(0)) revert AssetNotFound(assetId);
    }

    function _validateQuantity(uint256 quantity, uint256 minimumQuantity, uint256 quantityStep)
        private
        pure
    {
        if (quantity < minimumQuantity || quantity % quantityStep != 0) {
            revert InvalidQuantity(quantity, minimumQuantity, quantityStep);
        }
    }

    function _validateDispositionQuantity(
        uint256 quantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    ) private pure {
        if (quantity != 0) {
            _validateQuantity(quantity, minimumQuantity, quantityStep);
        }
    }

    function _isValidDispositionQuantity(
        uint256 quantity,
        uint256 minimumQuantity,
        uint256 quantityStep
    ) private pure returns (bool) {
        return quantity == 0 || (quantity >= minimumQuantity && quantity % quantityStep == 0);
    }

    function _assetTotal(ATPTypes.SettlementDecision calldata decision)
        private
        pure
        returns (bool valid, uint256 total)
    {
        total = decision.entitledToBuyer;
        if (type(uint256).max - total < decision.consumedForBuyer) return (false, 0);
        total += decision.consumedForBuyer;
        if (type(uint256).max - total < decision.unlockedToSeller) return (false, 0);
        total += decision.unlockedToSeller;
        if (type(uint256).max - total < decision.burned) return (false, 0);
        return (true, total + decision.burned);
    }
}
