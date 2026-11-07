// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";
import { ATPConstants } from "./ATPConstants.sol";

library ATPHashing {
    bytes32 internal constant TIME_POLICY_TYPEHASH = keccak256(
        "TimePolicy(uint64 acceptanceWindow,uint64 reacceptanceWindow,uint64 executionDuration,uint64 challengeWindow)"
    );
    bytes32 internal constant ASSET_POLICY_TYPEHASH =
        keccak256("AssetPolicy(bytes32 assetId,uint8 releaseDisposition)");
    bytes32 internal constant AUTHORITY_PROFILE_TYPEHASH = keccak256(
        "AuthorityProfile(address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)"
    );
    bytes32 internal constant AUTHORITY_SET_TYPEHASH = keccak256(
        "AuthoritySet(address rootBuyer,address rootSeller,address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)"
    );
    bytes32 internal constant RESOLUTION_POLICY_TYPEHASH = keccak256(
        "ResolutionPolicy(uint8 openingMode,bytes32 authorityProfileHash,bytes32 arbitrationAgreementHash,uint64 negotiationWindow)"
    );
    bytes32 internal constant SETTLEMENT_DECISION_TYPEHASH = keccak256(
        "SettlementDecision(uint8 outcome,uint16 sellerShareBps,uint256 entitledToBuyer,uint256 consumedForBuyer,uint256 unlockedToSeller,uint256 burned,bytes32 resolutionId)"
    );
    bytes32 internal constant FEE_SNAPSHOT_TYPEHASH = keccak256(
        "FeeSnapshot(uint8 feeClass,uint16 totalFeeBps,address companyTreasury,address ecosystemTreasury,uint16 disputeFeeBps,uint16 selfSettlementFeeBps,address disputeFeeTreasury)"
    );
    bytes32 internal constant ATOM_INTENT_TYPEHASH = keccak256(
        "AtomIntent(bytes32 profileId,address rootBuyer,address rootSeller,address payer,address refundBeneficiary,bytes32 objectRef,uint256 quantity,address settlementToken,uint256 grossValue,uint8 acceptanceMode,uint8 completionMode,bytes32 timePolicyHash,bytes32 assetPolicyHash,bytes32 resolutionPolicyHash,bytes32 expectedFeePolicyHash,bytes32 commercialPolicyHash,bytes32 configId,uint64 intentDeadline,uint256 intentSalt)"
    );
    bytes32 internal constant REVISION_TERMS_TYPEHASH = keccak256(
        "RevisionTerms(uint8 completionMode,uint64 executionDuration,uint64 challengeWindow,uint64 proposalDeadline)"
    );

    function hashTimePolicy(ATPTypes.TimePolicy memory policy) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(
                TIME_POLICY_TYPEHASH,
                policy.acceptanceWindow,
                policy.reacceptanceWindow,
                policy.executionDuration,
                policy.challengeWindow
            )
        );
    }

    function hashAssetPolicy(ATPTypes.AssetPolicy memory policy) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(ASSET_POLICY_TYPEHASH, policy.assetId, uint8(policy.releaseDisposition))
        );
    }

    function hashAuthorityProfile(ATPTypes.AuthorityProfile memory profile)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                AUTHORITY_PROFILE_TYPEHASH,
                profile.sineraApprovalAuthority,
                profile.sineraExecutionAuthority,
                profile.caseAuthority,
                profile.awardAuthority,
                profile.awardCommitteeHash
            )
        );
    }

    function hashAuthoritySet(ATPTypes.AuthoritySet memory authoritySet)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                AUTHORITY_SET_TYPEHASH,
                authoritySet.rootBuyer,
                authoritySet.rootSeller,
                authoritySet.sineraApprovalAuthority,
                authoritySet.sineraExecutionAuthority,
                authoritySet.caseAuthority,
                authoritySet.awardAuthority,
                authoritySet.awardCommitteeHash
            )
        );
    }

    function hashResolutionPolicy(ATPTypes.ResolutionPolicy memory policy)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                RESOLUTION_POLICY_TYPEHASH,
                uint8(policy.openingMode),
                policy.authorityProfileHash,
                policy.arbitrationAgreementHash,
                policy.negotiationWindow
            )
        );
    }

    function hashSettlementDecision(ATPTypes.SettlementDecision memory decision)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                SETTLEMENT_DECISION_TYPEHASH,
                uint8(decision.outcome),
                decision.sellerShareBps,
                decision.entitledToBuyer,
                decision.consumedForBuyer,
                decision.unlockedToSeller,
                decision.burned,
                decision.resolutionId
            )
        );
    }

    function hashConfigId(
        uint256 chainId,
        address atomCore,
        address escrowVault,
        address assetRegistry,
        address feePolicy,
        address settlementEngine,
        address delegationManager,
        address arbitrationCaseManager,
        bytes32 authorityProfileHash
    ) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(
                ATPConstants.CONFIG_ID_DOMAIN,
                chainId,
                atomCore,
                escrowVault,
                assetRegistry,
                feePolicy,
                settlementEngine,
                delegationManager,
                arbitrationCaseManager,
                authorityProfileHash
            )
        );
    }

    function hashFeeSnapshot(ATPTypes.FeeSnapshot memory fee) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(
                FEE_SNAPSHOT_TYPEHASH,
                uint8(fee.feeClass),
                fee.totalFeeBps,
                fee.companyTreasury,
                fee.ecosystemTreasury,
                fee.disputeFeeBps,
                fee.selfSettlementFeeBps,
                fee.disputeFeeTreasury
            )
        );
    }

    function hashAtomIntent(ATPTypes.AtomIntent memory intent) internal pure returns (bytes32) {
        return keccak256(
            abi.encode(
                ATOM_INTENT_TYPEHASH,
                intent.profileId,
                intent.rootBuyer,
                intent.rootSeller,
                intent.payer,
                intent.refundBeneficiary,
                intent.objectRef,
                intent.quantity,
                intent.settlementToken,
                intent.grossValue,
                uint8(intent.acceptanceMode),
                uint8(intent.completionMode),
                intent.timePolicyHash,
                intent.assetPolicyHash,
                intent.resolutionPolicyHash,
                intent.expectedFeePolicyHash,
                intent.commercialPolicyHash,
                intent.configId,
                intent.intentDeadline,
                intent.intentSalt
            )
        );
    }

    function hashRevisionTerms(ATPTypes.RevisionTerms memory terms)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                REVISION_TERMS_TYPEHASH,
                uint8(terms.completionMode),
                terms.executionDuration,
                terms.challengeWindow,
                terms.proposalDeadline
            )
        );
    }
}
