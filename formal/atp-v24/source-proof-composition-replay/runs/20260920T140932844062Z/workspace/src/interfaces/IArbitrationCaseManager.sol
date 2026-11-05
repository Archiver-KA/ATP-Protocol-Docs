// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice Procedural dispute case manager for ATP v2.4 R-A.
/// @dev The manager never owns custody and may consume consensus or award packages only for its
///      immutable AtomCore. Economic settlement remains an atomic AtomCore responsibility.
interface IArbitrationCaseManager {
    enum CasePhase {
        NONE,
        NEGOTIATION,
        ARBITRATION,
        CONSUMED
    }

    enum DecisionSource {
        NONE,
        BUYER_SELLER,
        SINERA_BUYER,
        SINERA_SELLER,
        ARBITRATION_AWARD
    }

    enum ConsensusRoute {
        UNSET,
        BUYER_SELLER,
        SINERA_BUYER,
        SINERA_SELLER
    }

    enum CaseTraceKind {
        NONE,
        CASE_OPENED,
        NEGOTIATION_EXPIRED,
        BUYER_FILING_RECORDED,
        SELLER_FILING_RECORDED,
        FILING_ATTESTED,
        CONSENSUS_CONSUMED,
        AWARD_CONSUMED
    }

    struct SignerSignature {
        address signer;
        bytes signature;
    }

    /// @notice Canonical v2.4 case projection. Award proof hash is zero for consensus.
    struct CaseSummary {
        bytes32 atomId;
        bytes32 configId;
        bytes32 resolutionPolicyHash;
        bytes32 authorityProfileHash;
        bytes32 authoritySetHash;
        bytes32 caseGenesisHash;
        bytes32 arbitrationAgreementHash;
        uint64 caseNonce;
        CasePhase phase;
        DecisionSource source;
        address openedBy;
        address rootBuyer;
        address rootSeller;
        address sineraApprovalAuthority;
        address sineraExecutionAuthority;
        address caseAuthority;
        uint64 openedAt;
        uint64 negotiationDeadline;
        uint64 awardEligibleAt;
        bytes32 buyerFilingHash;
        bytes32 sellerFilingHash;
        bytes32 proceedingHash;
        bytes32 decisionHash;
        bytes32 evidenceHash;
        bytes32 contextHash;
        address firstSigner;
        address secondSigner;
        address submitter;
        uint64 consumedAt;
        uint64 traceSequence;
        bytes32 caseTraceRoot;
        address awardAuthority;
        bytes32 awardCommitteeHash;
        bytes32 awardProofHash;
    }

    function openCase(
        bytes32 atomId,
        bytes32 configId,
        address openedBy,
        address rootBuyer,
        address rootSeller,
        ATPTypes.ResolutionPolicy calldata policy
    ) external;

    function advanceCase(bytes32 atomId) external returns (CasePhase resultingPhase);

    function submitFilingNotice(bytes32 atomId, bytes32 filingHash) external;

    function attestFiling(bytes32 atomId, bytes32 filingHash, bytes32 proceedingHash) external;

    /// @notice Dedicated contract-root admission proof, checked from the future ACM caller context.
    /// @dev Proves present signing capability only; it does not authorize an eventual decision.
    function validateRootEligibility(
        ATPTypes.AtomIntent calldata intent,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external view;

    function hashRootEligibility(ATPTypes.AtomIntent calldata intent)
        external
        view
        returns (bytes32);

    /// @notice AtomCore-only atomic consumption of an exact two-party consensus package.
    /// @dev Mixed Sinera/root routes expire at Tn regardless of the persisted phase.
    /// @param submitter The original caller of AtomCore.finalizeDisputeByConsensus.
    function consumeConsensusDecision(
        bytes32 atomId,
        ConsensusRoute route,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        SignerSignature calldata first,
        SignerSignature calldata second,
        address submitter
    ) external returns (DecisionSource source);

    /// @notice AtomCore-only consumption of an independent award at or after Tn + 14 days.
    /// @dev The immutable 2-of-3 authority validates the proof; no root signature is required.
    ///      `decision.resolutionId` is the signed award identifier. Any nonzero submitter may relay.
    function consumeAwardDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        bytes calldata authorityProof,
        address submitter
    ) external returns (DecisionSource source);

    function phaseOf(bytes32 atomId) external view returns (CasePhase);

    function caseSummary(bytes32 atomId) external view returns (CaseSummary memory summary);

    function hashDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        returns (bytes32);

    /// @notice Returns the canonical EIP-712 digest using the committed case snapshot.
    /// @dev Reverts when no case exists. `decisionHash` must be obtained from `hashDecision`.
    function hashConsensusApproval(
        bytes32 atomId,
        ConsensusRoute route,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) external view returns (bytes32);

    function hashAwardApproval(
        bytes32 atomId,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) external view returns (bytes32);

    function atomCore() external view returns (address);
    function sineraApprovalAuthority() external view returns (address);
    function sineraExecutionAuthority() external view returns (address);
    function caseAuthority() external view returns (address);
    function awardAuthority() external view returns (address);
    function awardCommitteeHash() external view returns (bytes32);
    function authorityProfileHash() external view returns (bytes32);
}
