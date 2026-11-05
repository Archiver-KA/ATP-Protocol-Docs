// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { IResolutionManager } from "../interfaces/IResolutionManager.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice Deprecated ATP 1.x dispute manager retained only to decode historical deployments.
/// @dev AtomCore is the only consumer. A decision is supplied either by an authorized resolver or
///      by byte-for-byte-equivalent approvals from both atom roots.
contract ResolutionManager is AccessControl, IProtocolModule, IResolutionManager {
    bytes32 public constant CORE_ROLE = keccak256("CORE_ROLE");
    bytes32 public constant RESOLVER_ROLE = keccak256("RESOLVER_ROLE");

    enum DecisionSource {
        NONE,
        MUTUAL_ROOTS,
        RESOLVER
    }

    struct CaseData {
        address rootBuyer;
        address rootSeller;
        uint64 resolutionDeadline;
        bytes32 buyerApprovalHash;
        bytes32 sellerApprovalHash;
        DecisionSource source;
        bool opened;
        bool decisionAvailable;
        bool consumed;
        ATPTypes.SettlementDecision decision;
    }

    error ZeroAddress();
    error InvalidAtomId();
    error IdenticalRoots();
    error InvalidResolutionDeadline(uint64 deadline);
    error CaseAlreadyOpened(bytes32 atomId);
    error CaseNotOpened(bytes32 atomId);
    error ResolutionDeadlineElapsed(bytes32 atomId, uint64 deadline);
    error NotCaseRoot(bytes32 atomId, address caller);
    error DecisionAlreadyAvailable(bytes32 atomId);
    error DecisionNotAvailable(bytes32 atomId);
    error DecisionAlreadyConsumed(bytes32 atomId);
    error InvalidDecisionOutcome(ATPTypes.TerminalOutcome outcome);
    error InvalidSellerShareBps(ATPTypes.TerminalOutcome outcome, uint16 sellerShareBps);
    error InvalidResolutionId();
    error InvalidAssetQuantities();
    error DecisionInvalidForAtom(bytes32 atomId);
    error UnauthorizedAtomCore(address caller);

    event CaseOpened(
        bytes32 indexed atomId,
        address indexed rootBuyer,
        address indexed rootSeller,
        uint64 resolutionDeadline
    );
    event RootDecisionApproved(
        bytes32 indexed atomId, address indexed root, bytes32 indexed decisionHash
    );
    event DecisionRecorded(
        bytes32 indexed atomId,
        bytes32 indexed decisionHash,
        DecisionSource indexed source,
        ATPTypes.TerminalOutcome outcome,
        uint16 sellerShareBps,
        uint256 entitledToBuyer,
        uint256 consumedForBuyer,
        uint256 unlockedToSeller,
        uint256 burned,
        bytes32 resolutionId
    );
    event DecisionConsumed(bytes32 indexed atomId, bytes32 indexed decisionHash);

    address public immutable atomCore;

    mapping(bytes32 atomId => CaseData data) private _cases;

    constructor(address admin, address atomCore_) {
        if (admin == address(0) || atomCore_ == address(0)) revert ZeroAddress();

        atomCore = atomCore_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(CORE_ROLE, atomCore_);
    }

    function protocolVersion() external pure returns (string memory) {
        return "1.0.0-DEPRECATED";
    }

    /// @inheritdoc IResolutionManager
    function openCase(
        bytes32 atomId,
        address rootBuyer,
        address rootSeller,
        uint64 resolutionDeadline
    ) external onlyRole(CORE_ROLE) {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        if (atomId == bytes32(0)) revert InvalidAtomId();
        if (rootBuyer == address(0) || rootSeller == address(0)) revert ZeroAddress();
        if (rootBuyer == rootSeller) revert IdenticalRoots();
        if (resolutionDeadline <= block.timestamp) {
            revert InvalidResolutionDeadline(resolutionDeadline);
        }

        CaseData storage case_ = _cases[atomId];
        if (case_.opened) revert CaseAlreadyOpened(atomId);

        case_.rootBuyer = rootBuyer;
        case_.rootSeller = rootSeller;
        case_.resolutionDeadline = resolutionDeadline;
        case_.opened = true;

        emit CaseOpened(atomId, rootBuyer, rootSeller, resolutionDeadline);
    }

    /// @notice Approve a proposed terminal decision as one of the two atom roots.
    /// @dev The decision becomes consumable only when both roots approve the identical hash.
    function approveDecision(bytes32 atomId, ATPTypes.SettlementDecision calldata decision)
        external
    {
        CaseData storage case_ = _openDecidableCase(atomId);
        _validateDecision(atomId, decision);

        bytes32 decisionHash = hashDecision(decision);
        if (msg.sender == case_.rootBuyer) {
            case_.buyerApprovalHash = decisionHash;
        } else if (msg.sender == case_.rootSeller) {
            case_.sellerApprovalHash = decisionHash;
        } else {
            revert NotCaseRoot(atomId, msg.sender);
        }

        emit RootDecisionApproved(atomId, msg.sender, decisionHash);

        if (
            case_.buyerApprovalHash != bytes32(0)
                && case_.buyerApprovalHash == case_.sellerApprovalHash
        ) {
            _recordDecision(atomId, case_, decision, DecisionSource.MUTUAL_ROOTS, decisionHash);
        }
    }

    /// @notice Record an adjudicated terminal decision.
    /// @dev This function stores data only. Settlement authority remains exclusively in AtomCore.
    function recordDecision(bytes32 atomId, ATPTypes.SettlementDecision calldata decision)
        external
        onlyRole(RESOLVER_ROLE)
    {
        CaseData storage case_ = _openDecidableCase(atomId);
        _validateDecision(atomId, decision);

        bytes32 decisionHash = hashDecision(decision);
        _recordDecision(atomId, case_, decision, DecisionSource.RESOLVER, decisionHash);
    }

    /// @inheritdoc IResolutionManager
    function consumeDecision(bytes32 atomId)
        external
        onlyRole(CORE_ROLE)
        returns (ATPTypes.SettlementDecision memory decision)
    {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        CaseData storage case_ = _cases[atomId];
        if (!case_.opened) revert CaseNotOpened(atomId);
        if (case_.consumed) revert DecisionAlreadyConsumed(atomId);
        if (!case_.decisionAvailable) revert DecisionNotAvailable(atomId);

        case_.consumed = true;
        decision = case_.decision;

        emit DecisionConsumed(atomId, hashDecision(decision));
    }

    function caseStatus(bytes32 atomId)
        external
        view
        returns (
            address rootBuyer,
            address rootSeller,
            uint64 resolutionDeadline,
            bytes32 buyerApprovalHash,
            bytes32 sellerApprovalHash,
            DecisionSource source,
            bool decisionAvailable,
            bool consumed
        )
    {
        CaseData storage case_ = _cases[atomId];
        if (!case_.opened) revert CaseNotOpened(atomId);

        return (
            case_.rootBuyer,
            case_.rootSeller,
            case_.resolutionDeadline,
            case_.buyerApprovalHash,
            case_.sellerApprovalHash,
            case_.source,
            case_.decisionAvailable,
            case_.consumed
        );
    }

    function decisionOf(bytes32 atomId)
        external
        view
        returns (ATPTypes.SettlementDecision memory decision)
    {
        CaseData storage case_ = _cases[atomId];
        if (!case_.opened) revert CaseNotOpened(atomId);
        if (!case_.decisionAvailable) revert DecisionNotAvailable(atomId);
        return case_.decision;
    }

    function hasDecision(bytes32 atomId) external view returns (bool) {
        CaseData storage case_ = _cases[atomId];
        return case_.opened && case_.decisionAvailable && !case_.consumed;
    }

    function hashDecision(ATPTypes.SettlementDecision memory decision)
        public
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                decision.outcome,
                decision.sellerShareBps,
                decision.entitledToBuyer,
                decision.consumedForBuyer,
                decision.unlockedToSeller,
                decision.burned,
                decision.resolutionId
            )
        );
    }

    function _openDecidableCase(bytes32 atomId) private view returns (CaseData storage case_) {
        case_ = _cases[atomId];
        if (!case_.opened) revert CaseNotOpened(atomId);
        if (case_.consumed) revert DecisionAlreadyConsumed(atomId);
        if (case_.decisionAvailable) revert DecisionAlreadyAvailable(atomId);
        if (block.timestamp >= case_.resolutionDeadline) {
            revert ResolutionDeadlineElapsed(atomId, case_.resolutionDeadline);
        }
    }

    function _recordDecision(
        bytes32 atomId,
        CaseData storage case_,
        ATPTypes.SettlementDecision calldata decision,
        DecisionSource source,
        bytes32 decisionHash
    ) private {
        case_.decision = decision;
        case_.source = source;
        case_.decisionAvailable = true;

        emit DecisionRecorded(
            atomId,
            decisionHash,
            source,
            decision.outcome,
            decision.sellerShareBps,
            decision.entitledToBuyer,
            decision.consumedForBuyer,
            decision.unlockedToSeller,
            decision.burned,
            decision.resolutionId
        );
    }

    function _validateDecision(bytes32 atomId, ATPTypes.SettlementDecision calldata decision)
        private
        view
    {
        if (decision.resolutionId == bytes32(0)) revert InvalidResolutionId();

        if (decision.outcome == ATPTypes.TerminalOutcome.RELEASE) {
            if (decision.sellerShareBps != ATPTypes.BPS_DENOMINATOR) {
                revert InvalidSellerShareBps(decision.outcome, decision.sellerShareBps);
            }
        } else if (decision.outcome == ATPTypes.TerminalOutcome.REFUND) {
            if (decision.sellerShareBps != 0) {
                revert InvalidSellerShareBps(decision.outcome, decision.sellerShareBps);
            }
        } else if (decision.outcome == ATPTypes.TerminalOutcome.SPLIT) {
            if (decision.sellerShareBps == 0 || decision.sellerShareBps >= ATPTypes.BPS_DENOMINATOR)
            {
                revert InvalidSellerShareBps(decision.outcome, decision.sellerShareBps);
            }
        } else {
            revert InvalidDecisionOutcome(decision.outcome);
        }

        // The registry validates this total against the atom's locked quantity. ResolutionManager
        // still rejects arithmetic-overflow encodings before they can become an approved hash.
        uint256 total = decision.entitledToBuyer;
        if (type(uint256).max - total < decision.consumedForBuyer) {
            revert InvalidAssetQuantities();
        }
        total += decision.consumedForBuyer;
        if (type(uint256).max - total < decision.unlockedToSeller) {
            revert InvalidAssetQuantities();
        }
        total += decision.unlockedToSeller;
        if (type(uint256).max - total < decision.burned) revert InvalidAssetQuantities();
        if (!IAtomCore(atomCore).isValidResolutionDecision(atomId, decision)) {
            revert DecisionInvalidForAtom(atomId);
        }
    }
}
