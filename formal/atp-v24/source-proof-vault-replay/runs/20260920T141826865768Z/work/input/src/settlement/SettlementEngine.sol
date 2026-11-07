// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";
import { Math } from "openzeppelin-contracts/utils/math/Math.sol";
import { ReentrancyGuard } from "openzeppelin-contracts/utils/ReentrancyGuard.sol";

import { IAssetRegistry } from "../interfaces/IAssetRegistry.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { IEscrowVault } from "../interfaces/IEscrowVault.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ISettlementEngine } from "../interfaces/ISettlementEngine.sol";
import { ISettlementFeePolicy } from "../interfaces/ISettlementFeePolicy.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice Executes an AtomCore-authorized terminal resource decision atomically.
/// @dev This contract validates decision consistency but has no authority to originate a decision.
contract SettlementEngine is AccessControl, ReentrancyGuard, ISettlementEngine, IProtocolModule {
    /// @dev Legacy identifier only; settlement authorization is the immutable exact AtomCore.
    bytes32 public constant ATOM_CORE_ROLE = keccak256("ATOM_CORE_ROLE");

    address public immutable atomCore;
    IEscrowVault public immutable escrowVault;
    IAssetRegistry public immutable assetRegistry;
    ISettlementFeePolicy public immutable feePolicy;

    mapping(bytes32 atomId => bool settled) public settled;

    error ZeroAddress();
    error InvalidModule(address module);
    error UnauthorizedAtomCore(address caller);
    error InvalidIdentifier();
    error EscrowNotFound(bytes32 atomId);
    error AlreadySettled(bytes32 atomId);
    error ConfigMismatch(bytes32 expected, bytes32 supplied);
    error RootBuyerMismatch(address expected, address supplied);
    error InvalidSeller();
    error InvalidOutcome(ATPTypes.TerminalOutcome outcome, uint16 sellerShareBps);
    error InvalidFinalizationRoute(
        IAtomCore.FinalizationRoute route, ATPTypes.TerminalOutcome outcome
    );
    error InvalidFeeSnapshot(ATPTypes.FeeClass feeClass, uint16 totalFeeBps);
    error InvalidDisputeFeeSnapshot(uint16 disputeFeeBps, uint16 selfSettlementFeeBps);
    error InvalidFeeRecipient();
    error AssetConservationViolation(uint256 locked, uint256 distributed);

    event SettlementExecuted(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        ATPTypes.TerminalOutcome indexed outcome,
        uint256 buyerOut,
        uint256 sellerOut,
        uint256 companyFee,
        uint256 ecosystemFee,
        uint256 heldDisputeFee,
        bytes32 resolutionId
    );

    constructor(
        address admin,
        address atomCore_,
        IEscrowVault escrowVault_,
        IAssetRegistry assetRegistry_,
        ISettlementFeePolicy feePolicy_
    ) {
        if (
            admin == address(0) || atomCore_ == address(0) || address(escrowVault_) == address(0)
                || address(assetRegistry_) == address(0) || address(feePolicy_) == address(0)
        ) revert ZeroAddress();
        if (atomCore_.code.length == 0) revert InvalidModule(atomCore_);
        if (address(escrowVault_).code.length == 0) {
            revert InvalidModule(address(escrowVault_));
        }
        if (address(assetRegistry_).code.length == 0) {
            revert InvalidModule(address(assetRegistry_));
        }
        if (address(feePolicy_).code.length == 0) revert InvalidModule(address(feePolicy_));

        atomCore = atomCore_;
        escrowVault = escrowVault_;
        assetRegistry = assetRegistry_;
        feePolicy = feePolicy_;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Validates outcome semantics and the exact immutable asset split without mutation.
    function isValidDecision(bytes32 atomId, ATPTypes.SettlementDecision calldata decision)
        external
        view
        returns (bool)
    {
        if (atomId == bytes32(0) || decision.resolutionId == bytes32(0)) return false;
        if (!_isValidOutcome(decision.outcome, decision.sellerShareBps)) return false;

        uint256 lockedAsset = assetRegistry.lockedQuantity(atomId);
        if (lockedAsset == 0) {
            return decision.entitledToBuyer == 0 && decision.consumedForBuyer == 0
                && decision.unlockedToSeller == 0 && decision.burned == 0;
        }
        return assetRegistry.isValidSettlementDecision(atomId, decision);
    }

    function settle(
        bytes32 configId,
        bytes32 atomId,
        address rootBuyer,
        address rootSeller,
        ATPTypes.FeeSnapshot calldata fee,
        ATPTypes.SettlementDecision calldata decision,
        IAtomCore.FinalizationRoute route
    ) external nonReentrant returns (ATPTypes.SettlementResult memory result) {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        if (configId == bytes32(0) || atomId == bytes32(0)) revert InvalidIdentifier();
        if (settled[atomId]) revert AlreadySettled(atomId);
        if (rootSeller == address(0)) revert InvalidSeller();

        IEscrowVault.EscrowView memory escrow = escrowVault.escrowOf(atomId);
        if (escrow.token == address(0)) revert EscrowNotFound(atomId);
        if (escrow.settled) revert AlreadySettled(atomId);
        if (escrow.configId != configId) revert ConfigMismatch(escrow.configId, configId);
        if (escrow.rootBuyer != rootBuyer) {
            revert RootBuyerMismatch(escrow.rootBuyer, rootBuyer);
        }

        _validateOutcome(decision.outcome, decision.sellerShareBps);
        _validateFinalizationRoute(route, decision.outcome);
        _validateFeeSnapshot(fee);

        uint256 sellerGross =
            Math.mulDiv(escrow.amount, decision.sellerShareBps, ATPTypes.BPS_DENOMINATOR);
        result.buyerOut = escrow.amount - sellerGross;

        if (_isDisputeRoute(route)) {
            uint16 heldFeeBps = route == IAtomCore.FinalizationRoute.DISPUTE_BUYER_SELLER
                ? fee.selfSettlementFeeBps
                : fee.disputeFeeBps;
            // Charge the full escrow once. The buyer bears the remainder so fractional
            // base units cannot reduce the total fee across a split decision.
            result.heldDisputeFee = Math.mulDiv(escrow.amount, heldFeeBps, ATPTypes.BPS_DENOMINATOR);
            uint256 sellerFee = Math.mulDiv(sellerGross, heldFeeBps, ATPTypes.BPS_DENOMINATOR);
            result.sellerOut = sellerGross - sellerFee;
            result.buyerOut -= result.heldDisputeFee - sellerFee;
        } else {
            uint256 totalFee = Math.mulDiv(sellerGross, fee.totalFeeBps, ATPTypes.BPS_DENOMINATOR);
            result.companyFee = totalFee / 2;
            result.ecosystemFee = totalFee - result.companyFee;
            result.sellerOut = sellerGross - totalFee;
        }

        uint256 assetDistributed = decision.entitledToBuyer + decision.consumedForBuyer
            + decision.unlockedToSeller + decision.burned;
        uint256 lockedAsset = assetRegistry.lockedQuantity(atomId);
        if (assetDistributed != lockedAsset) {
            revert AssetConservationViolation(lockedAsset, assetDistributed);
        }

        settled[atomId] = true;
        escrowVault.settle(
            atomId,
            escrow.refundBeneficiary,
            result.buyerOut,
            rootSeller,
            result.sellerOut,
            fee.companyTreasury,
            result.companyFee,
            fee.ecosystemTreasury,
            result.ecosystemFee,
            fee.disputeFeeTreasury,
            result.heldDisputeFee
        );

        if (lockedAsset != 0) {
            assetRegistry.settle(configId, atomId, rootBuyer, decision);
        }

        emit SettlementExecuted(
            atomId,
            configId,
            decision.outcome,
            result.buyerOut,
            result.sellerOut,
            result.companyFee,
            result.ecosystemFee,
            result.heldDisputeFee,
            decision.resolutionId
        );
    }

    function _validateOutcome(ATPTypes.TerminalOutcome outcome, uint16 sellerShareBps)
        private
        pure
    {
        if (!_isValidOutcome(outcome, sellerShareBps)) {
            revert InvalidOutcome(outcome, sellerShareBps);
        }
    }

    function _isValidOutcome(ATPTypes.TerminalOutcome outcome, uint16 sellerShareBps)
        private
        pure
        returns (bool valid)
    {
        if (outcome == ATPTypes.TerminalOutcome.RELEASE) {
            valid = sellerShareBps == ATPTypes.BPS_DENOMINATOR;
        } else if (
            outcome == ATPTypes.TerminalOutcome.REFUND
                || outcome == ATPTypes.TerminalOutcome.CANCELLED
                || outcome == ATPTypes.TerminalOutcome.EXPIRED
        ) {
            valid = sellerShareBps == 0;
        } else if (outcome == ATPTypes.TerminalOutcome.SPLIT) {
            valid = sellerShareBps != 0 && sellerShareBps < ATPTypes.BPS_DENOMINATOR;
        }
    }

    function _validateFeeSnapshot(ATPTypes.FeeSnapshot calldata fee) private pure {
        bool valid = (fee.feeClass == ATPTypes.FeeClass.SIN && fee.totalFeeBps == 150)
            || (fee.feeClass == ATPTypes.FeeClass.SUPPORTED_STABLECOIN && fee.totalFeeBps == 250);
        if (!valid) revert InvalidFeeSnapshot(fee.feeClass, fee.totalFeeBps);
        if (fee.disputeFeeBps != 1500 || fee.selfSettlementFeeBps != 500) {
            revert InvalidDisputeFeeSnapshot(fee.disputeFeeBps, fee.selfSettlementFeeBps);
        }
        if (
            fee.companyTreasury == address(0) || fee.ecosystemTreasury == address(0)
                || fee.disputeFeeTreasury == address(0)
        ) {
            revert InvalidFeeRecipient();
        }
    }

    /// @dev Only the immutable AtomCore can supply this route, after recording its
    ///      terminal state. Outcome alone cannot distinguish normal and dispute release.
    function _validateFinalizationRoute(
        IAtomCore.FinalizationRoute route,
        ATPTypes.TerminalOutcome outcome
    ) private pure {
        bool valid;
        if (
            route == IAtomCore.FinalizationRoute.BUYER_COMPLETION_ROOT
                || route == IAtomCore.FinalizationRoute.BUYER_COMPLETION_DELEGATE
                || route == IAtomCore.FinalizationRoute.ACTIVE_TIMEOUT
        ) {
            valid = outcome == ATPTypes.TerminalOutcome.RELEASE;
        } else if (route == IAtomCore.FinalizationRoute.CANCELLED) {
            valid = outcome == ATPTypes.TerminalOutcome.CANCELLED;
        } else if (route == IAtomCore.FinalizationRoute.EXPIRED) {
            valid = outcome == ATPTypes.TerminalOutcome.EXPIRED;
        } else if (_isDisputeRoute(route)) {
            valid = outcome == ATPTypes.TerminalOutcome.RELEASE
                || outcome == ATPTypes.TerminalOutcome.REFUND
                || outcome == ATPTypes.TerminalOutcome.SPLIT;
        }
        if (!valid) revert InvalidFinalizationRoute(route, outcome);
    }

    function _isDisputeRoute(IAtomCore.FinalizationRoute route) private pure returns (bool) {
        return route == IAtomCore.FinalizationRoute.DISPUTE_BUYER_SELLER
            || route == IAtomCore.FinalizationRoute.DISPUTE_SINERA_BUYER
            || route == IAtomCore.FinalizationRoute.DISPUTE_SINERA_SELLER
            || route == IAtomCore.FinalizationRoute.DISPUTE_ARBITRATION_AWARD;
    }
}
