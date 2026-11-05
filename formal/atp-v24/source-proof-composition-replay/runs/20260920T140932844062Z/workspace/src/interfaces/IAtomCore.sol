// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IArbitrationCaseManager } from "./IArbitrationCaseManager.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

interface IAtomCore {
    /// @dev Ordinals are part of the v2.1 Receipt ABI and must remain stable.
    enum FinalizationRoute {
        NONE,
        BUYER_COMPLETION_ROOT,
        BUYER_COMPLETION_DELEGATE,
        ACTIVE_TIMEOUT,
        CANCELLED,
        EXPIRED,
        DISPUTE_BUYER_SELLER,
        DISPUTE_SINERA_BUYER,
        DISPUTE_SINERA_SELLER,
        DISPUTE_ARBITRATION_AWARD
    }

    /// @notice Complete canonical source projection used by the optional soulbound receipt.
    struct ReceiptData {
        bytes32 atomId;
        bytes32 configId;
        address rootBuyer;
        address rootSeller;
        bytes32 objectRef;
        bytes32 assetId;
        uint256 quantity;
        ATPTypes.DisputeOpeningMode openingMode;
        bool disputeOpened;
        address openedBy;
        FinalizationRoute route;
        /// @dev Immediate caller of the terminal AtomCore entrypoint. For adapter-driven
        ///      timeouts this is TimeExecutor; its event separately attributes the keeper.
        address finalizedBy;
        ATPTypes.TerminalOutcome outcome;
        uint16 sellerShareBps;
        bytes32 decisionHash;
        bytes32 evidenceHash;
        bytes32 resolutionId;
        uint64 caseNonce;
        uint64 finalizedAt;
        uint64 caseTraceSequence;
        bytes32 caseTraceRoot;
        bool finalized;
    }

    /// @return finalized True when this call terminally settled the atom; false when it only
    ///         advanced the sole non-terminal dispute timeout transition.
    function executeTimeout(bytes32 atomId) external returns (bool finalized);

    function finalizeDisputeByConsensus(
        bytes32 atomId,
        IArbitrationCaseManager.ConsensusRoute route,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        IArbitrationCaseManager.SignerSignature calldata first,
        IArbitrationCaseManager.SignerSignature calldata second
    ) external;

    function isValidResolutionDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision
    ) external view returns (bool);

    /// @notice Relay a committee award after the fixed preparation deadline. The relay
    ///         caller has no discretion to alter its decision or the snapshotted fee.
    function finalizeDisputeByAward(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        bytes calldata authorityProof
    ) external;

    function hashSettlementDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        returns (bytes32);

    function receiptData(bytes32 atomId) external view returns (ReceiptData memory);
}
