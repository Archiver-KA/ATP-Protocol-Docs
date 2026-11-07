// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

library ATPTypes {
    uint16 internal constant BPS_DENOMINATOR = 10_000;

    enum AtomState {
        PENDING_ACCEPTANCE,
        PENDING_REACCEPTANCE,
        ACTIVE,
        DISPUTED,
        FINALIZED
    }

    enum TerminalOutcome {
        NONE,
        RELEASE,
        REFUND,
        SPLIT,
        CANCELLED,
        EXPIRED
    }

    enum CompletionMode {
        ROOT_ONLY,
        ROOT_OR_DELEGATE,
        TIMEOUT_ONLY
    }

    enum AcceptanceMode {
        NONE,
        SELLER
    }

    /// @dev UNSET is an internal fail-closed sentinel. Only DISABLED and EITHER_ROOT are
    ///      valid public presets.
    enum DisputeOpeningMode {
        UNSET,
        DISABLED,
        EITHER_ROOT
    }

    enum AssetDisposition {
        NONE,
        ENTITLE_BUYER,
        CONSUME_BUYER,
        UNLOCK_SELLER,
        BURN
    }

    enum FeeClass {
        NONE,
        SIN,
        SUPPORTED_STABLECOIN
    }

    enum ConfigStatus {
        NONE,
        ACTIVE,
        SETTLE_ONLY,
        RETIRED
    }

    enum DelegationLifetime {
        ONE_SHOT,
        UNTIL_TIMESTAMP,
        NO_EXPIRY
    }

    struct TimePolicy {
        uint64 acceptanceWindow;
        uint64 reacceptanceWindow;
        uint64 executionDuration;
        uint64 challengeWindow;
    }

    struct AssetPolicy {
        bytes32 assetId;
        AssetDisposition releaseDisposition;
    }

    struct ResolutionPolicy {
        DisputeOpeningMode openingMode;
        bytes32 authorityProfileHash;
        bytes32 arbitrationAgreementHash;
        uint64 negotiationWindow;
    }

    /// @notice Immutable authority profile bound to one ArbitrationCaseManager/config.
    struct AuthorityProfile {
        address sineraApprovalAuthority;
        address sineraExecutionAuthority;
        address caseAuthority;
        address awardAuthority;
        bytes32 awardCommitteeHash;
    }

    /// @notice Exact root and authority authorization set snapshotted for a disputed Atom.
    struct AuthoritySet {
        address rootBuyer;
        address rootSeller;
        address sineraApprovalAuthority;
        address sineraExecutionAuthority;
        address caseAuthority;
        address awardAuthority;
        bytes32 awardCommitteeHash;
    }

    struct AtomIntent {
        bytes32 profileId;
        address rootBuyer;
        address rootSeller;
        address payer;
        address refundBeneficiary;
        bytes32 objectRef;
        uint256 quantity;
        address settlementToken;
        uint256 grossValue;
        AcceptanceMode acceptanceMode;
        CompletionMode completionMode;
        bytes32 timePolicyHash;
        bytes32 assetPolicyHash;
        bytes32 resolutionPolicyHash;
        bytes32 expectedFeePolicyHash;
        bytes32 commercialPolicyHash;
        bytes32 configId;
        uint64 intentDeadline;
        uint256 intentSalt;
    }

    struct RevisionTerms {
        CompletionMode completionMode;
        uint64 executionDuration;
        uint64 challengeWindow;
        uint64 proposalDeadline;
    }

    struct FeeSnapshot {
        FeeClass feeClass;
        uint16 totalFeeBps;
        address companyTreasury;
        address ecosystemTreasury;
        uint16 disputeFeeBps;
        uint16 selfSettlementFeeBps;
        address disputeFeeTreasury;
    }

    struct SettlementDecision {
        TerminalOutcome outcome;
        uint16 sellerShareBps;
        uint256 entitledToBuyer;
        uint256 consumedForBuyer;
        uint256 unlockedToSeller;
        uint256 burned;
        bytes32 resolutionId;
    }

    struct SettlementResult {
        uint256 buyerOut;
        uint256 sellerOut;
        uint256 companyFee;
        uint256 ecosystemFee;
        uint256 heldDisputeFee;
    }

    struct DelegationTerms {
        address root;
        address delegate;
        bytes32 configId;
        bytes32 profileScope;
        address settlementToken;
        address counterpartyScope;
        bytes32 objectScope;
        bytes32 assetScope;
        bytes32 commercialPolicyScope;
        bytes32 assetPolicyScope;
        bytes32 resolutionPolicyScope;
        uint8 completionModeMask;
        uint64 minAcceptanceWindow;
        uint64 maxAcceptanceWindow;
        uint64 minReacceptanceWindow;
        uint64 maxReacceptanceWindow;
        uint64 minExecutionDuration;
        uint64 maxExecutionDuration;
        uint64 minChallengeWindow;
        uint64 maxChallengeWindow;
        uint256 actionMask;
        DelegationLifetime lifetime;
        uint64 validUntil;
        uint64 periodSeconds;
        uint256 maxPerAtom;
        uint256 maxPerPeriod;
        uint256 lifetimeCap;
        uint256 maxQuantity;
        uint256 minGrossValue;
        uint256 minUnitPrice;
        uint256 maxUnitPrice;
    }

    struct DelegatedAction {
        bytes32 configId;
        bytes32 profileId;
        address settlementToken;
        address counterparty;
        bytes32 objectRef;
        bytes32 assetId;
        bytes32 commercialPolicyHash;
        bytes32 assetPolicyHash;
        bytes32 resolutionPolicyHash;
        CompletionMode completionMode;
        uint64 acceptanceWindow;
        uint64 reacceptanceWindow;
        uint64 executionDuration;
        uint64 challengeWindow;
        uint256 action;
        /// @notice Commercial value exposed by the action; checked against maxPerAtom.
        uint256 value;
        /// @notice New spend committed by the action; zero for acceptance/completion actions.
        uint256 spendValue;
        uint256 quantity;
    }
}
