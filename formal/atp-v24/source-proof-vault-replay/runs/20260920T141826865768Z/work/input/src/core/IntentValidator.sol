// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";

import { ATPTypes } from "../types/ATPTypes.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPHashing } from "../libraries/ATPHashing.sol";
import { IIntentValidator } from "../interfaces/IIntentValidator.sol";
import { IProtocolConfigRegistry } from "../interfaces/IProtocolConfigRegistry.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { IArbitrationCaseManager } from "../interfaces/IArbitrationCaseManager.sol";
import { IArbitrationAwardAuthority } from "../interfaces/IArbitrationAwardAuthority.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";

interface IAtomCoreConfigRegistryReadback {
    function configRegistry() external view returns (address);
}

interface IAuthorityProfileReadback {
    function sineraApprovalAuthority() external view returns (address);
    function sineraExecutionAuthority() external view returns (address);
    function caseAuthority() external view returns (address);
    function awardAuthority() external view returns (address);
    function awardCommitteeHash() external view returns (bytes32);
    function authorityProfileHash() external view returns (bytes32);
}

/// @notice Stateless validation boundary for AtomCore intent signatures and policies.
contract IntentValidator is IIntentValidator, IProtocolModule {
    bytes32 private constant EIP712_DOMAIN_TYPEHASH = keccak256(
        "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
    );
    bytes32 private constant NAME_HASH = keccak256(bytes(ATPConstants.EIP712_NAME));
    bytes32 private constant VERSION_HASH = keccak256(bytes(ATPConstants.EIP712_VERSION));

    error InvalidIntent();
    error IntentExpired(uint64 deadline);
    error UnauthorizedPayer(address expected, address actor);
    error RootRefundRequired();
    error InvalidPolicyHash();
    error InvalidFeeSnapshot();
    error InvalidRootSignature(address root);
    error CaseProjectionMismatch(bytes32 atomId);

    /// @inheritdoc IIntentValidator
    function projectDisputeReceipt(DisputeReceiptInput calldata data, address managerAddress)
        external
        view
        override
        returns (bytes32 evidenceHash, uint64 caseNonce, uint64 traceSequence, bytes32 traceRoot)
    {
        IArbitrationCaseManager manager = IArbitrationCaseManager(managerAddress);
        IArbitrationCaseManager.CaseSummary memory summary = manager.caseSummary(data.atomId);
        if (
            manager.atomCore() != msg.sender || summary.atomId != data.atomId
                || summary.configId != data.configId || summary.rootBuyer != data.rootBuyer
                || summary.rootSeller != data.rootSeller || summary.openedBy != data.openedBy
                || summary.caseNonce == 0 || summary.traceSequence == 0
                || summary.caseTraceRoot == bytes32(0)
        ) revert CaseProjectionMismatch(data.atomId);
        if (data.finalized) {
            // The four dispute routes 6..9 correspond exactly to decision sources 1..4.
            if (
                summary.phase != IArbitrationCaseManager.CasePhase.CONSUMED
                    || summary.source == IArbitrationCaseManager.DecisionSource.NONE
                    || uint8(data.route)
                        != uint8(summary.source) + uint8(IAtomCore.FinalizationRoute.EXPIRED)
                    || summary.decisionHash != data.decisionHash
                    || summary.submitter != data.finalizedBy
                    || summary.consumedAt != data.finalizedAt
            ) revert CaseProjectionMismatch(data.atomId);
        } else if (
            (summary.phase != IArbitrationCaseManager.CasePhase.NEGOTIATION
                    && summary.phase != IArbitrationCaseManager.CasePhase.ARBITRATION)
                || summary.source != IArbitrationCaseManager.DecisionSource.NONE
        ) {
            revert CaseProjectionMismatch(data.atomId);
        }
        return
            (summary.evidenceHash, summary.caseNonce, summary.traceSequence, summary.caseTraceRoot);
    }

    function protocolVersion() external pure override returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function validateDirect(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        ATPTypes.FeeSnapshot calldata fee,
        address actor,
        bytes calldata buyerSignature,
        bytes calldata sellerSignature,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external view override returns (bytes32 atomId) {
        atomId = _validateCommon(intent, timePolicy, assetPolicy, resolutionPolicy, fee, actor);
        bytes32 digest = _hashTypedData(msg.sender, ATPHashing.hashAtomIntent(intent));
        if (!(actor == intent.rootBuyer && buyerSignature.length == 0)) {
            if (!SignatureChecker.isValidSignatureNow(intent.rootBuyer, digest, buyerSignature)) {
                revert InvalidRootSignature(intent.rootBuyer);
            }
        }
        _validateSellerConsent(intent, digest, sellerSignature);
        _validateRootEligibility(intent, resolutionPolicy, buyerRootProof, sellerRootProof);
    }

    function validateDelegated(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        ATPTypes.FeeSnapshot calldata fee,
        address actor,
        bytes calldata sellerSignature,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external view override returns (bytes32 atomId) {
        atomId = _validateCommon(intent, timePolicy, assetPolicy, resolutionPolicy, fee, actor);
        bytes32 digest = _hashTypedData(msg.sender, ATPHashing.hashAtomIntent(intent));
        _validateSellerConsent(intent, digest, sellerSignature);
        _validateRootEligibility(intent, resolutionPolicy, buyerRootProof, sellerRootProof);
    }

    function atomIdFor(address atomCore, address authorizingRoot, uint256 intentSalt)
        external
        view
        override
        returns (bytes32)
    {
        return _atomId(atomCore, authorizingRoot, intentSalt);
    }

    function domainSeparator(address atomCore) public view override returns (bytes32) {
        return keccak256(
            abi.encode(EIP712_DOMAIN_TYPEHASH, NAME_HASH, VERSION_HASH, block.chainid, atomCore)
        );
    }

    function hashIntentDigest(address atomCore, ATPTypes.AtomIntent calldata intent)
        external
        view
        override
        returns (bytes32)
    {
        return _hashTypedData(atomCore, ATPHashing.hashAtomIntent(intent));
    }

    function hashTimePolicy(ATPTypes.TimePolicy calldata policy)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashTimePolicy(policy);
    }

    function hashAssetPolicy(ATPTypes.AssetPolicy calldata policy)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashAssetPolicy(policy);
    }

    function hashResolutionPolicy(ATPTypes.ResolutionPolicy calldata policy)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashResolutionPolicy(policy);
    }

    function hashAuthorityProfile(ATPTypes.AuthorityProfile calldata profile)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashAuthorityProfile(profile);
    }

    function hashAuthoritySet(ATPTypes.AuthoritySet calldata authoritySet)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashAuthoritySet(authoritySet);
    }

    function hashSettlementDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashSettlementDecision(decision);
    }

    function hashFeeSnapshot(ATPTypes.FeeSnapshot calldata fee)
        external
        pure
        override
        returns (bytes32)
    {
        return ATPHashing.hashFeeSnapshot(fee);
    }

    function _validateCommon(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        ATPTypes.FeeSnapshot calldata fee,
        address actor
    ) private view returns (bytes32 atomId) {
        if (
            intent.profileId == bytes32(0) || intent.rootBuyer == address(0)
                || intent.rootSeller == address(0) || intent.payer == address(0)
                || intent.settlementToken == address(0) || intent.objectRef == bytes32(0)
                || intent.grossValue == 0 || intent.rootBuyer == intent.rootSeller
        ) revert InvalidIntent();
        if (intent.payer != actor) revert UnauthorizedPayer(intent.payer, actor);
        if (intent.refundBeneficiary != intent.rootBuyer) revert RootRefundRequired();
        if (block.timestamp >= intent.intentDeadline) revert IntentExpired(intent.intentDeadline);
        if (
            intent.timePolicyHash != ATPHashing.hashTimePolicy(timePolicy)
                || intent.assetPolicyHash != ATPHashing.hashAssetPolicy(assetPolicy)
                || intent.resolutionPolicyHash != ATPHashing.hashResolutionPolicy(resolutionPolicy)
        ) revert InvalidPolicyHash();
        if (
            intent.expectedFeePolicyHash != ATPHashing.hashFeeSnapshot(fee)
                || fee.feeClass == ATPTypes.FeeClass.NONE
                || fee.totalFeeBps > ATPTypes.BPS_DENOMINATOR || fee.companyTreasury == address(0)
                || fee.ecosystemTreasury == address(0) || fee.disputeFeeTreasury == address(0)
                || fee.disputeFeeBps != 1500 || fee.selfSettlementFeeBps != 500
        ) revert InvalidFeeSnapshot();

        _validatePolicies(intent, timePolicy, assetPolicy, resolutionPolicy);
        atomId = _atomId(msg.sender, intent.rootBuyer, intent.intentSalt);
    }

    function _validatePolicies(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy
    ) private view {
        if (timePolicy.challengeWindow == 0) revert InvalidIntent();
        if (
            intent.acceptanceMode == ATPTypes.AcceptanceMode.SELLER
                && (timePolicy.acceptanceWindow == 0 || timePolicy.reacceptanceWindow == 0)
        ) revert InvalidIntent();
        _validateResolutionPolicy(intent, resolutionPolicy);
        _validateLifecycleHorizon(timePolicy, resolutionPolicy);
        if (intent.quantity == 0) {
            if (
                assetPolicy.assetId != bytes32(0)
                    || assetPolicy.releaseDisposition != ATPTypes.AssetDisposition.NONE
            ) revert InvalidIntent();
        } else {
            if (assetPolicy.assetId == bytes32(0)) revert InvalidIntent();
            if (!_isTerminalDisposition(assetPolicy.releaseDisposition)) revert InvalidIntent();
        }
    }

    function _validateResolutionPolicy(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.ResolutionPolicy calldata policy
    ) private view {
        if (policy.openingMode == ATPTypes.DisputeOpeningMode.UNSET) revert InvalidIntent();

        if (policy.openingMode == ATPTypes.DisputeOpeningMode.DISABLED) {
            if (
                policy.authorityProfileHash != bytes32(0)
                    || policy.arbitrationAgreementHash != bytes32(0)
                    || policy.negotiationWindow != 0
            ) revert InvalidIntent();
            return;
        }

        if (
            policy.openingMode != ATPTypes.DisputeOpeningMode.EITHER_ROOT
                || policy.authorityProfileHash == bytes32(0)
                || policy.arbitrationAgreementHash == bytes32(0) || policy.negotiationWindow == 0
        ) revert InvalidIntent();

        IProtocolConfigRegistry.ModuleConfig memory config = _configFor(intent.configId);
        if (
            config.status != ATPTypes.ConfigStatus.ACTIVE
                || config.authorityProfileHash != policy.authorityProfileHash
        ) revert InvalidIntent();

        IAuthorityProfileReadback manager = IAuthorityProfileReadback(config.arbitrationCaseManager);
        ATPTypes.AuthorityProfile memory profile = ATPTypes.AuthorityProfile({
            sineraApprovalAuthority: manager.sineraApprovalAuthority(),
            sineraExecutionAuthority: manager.sineraExecutionAuthority(),
            caseAuthority: manager.caseAuthority(),
            awardAuthority: manager.awardAuthority(),
            awardCommitteeHash: manager.awardCommitteeHash()
        });
        if (
            manager.authorityProfileHash() != policy.authorityProfileHash
                || ATPHashing.hashAuthorityProfile(profile) != policy.authorityProfileHash
                || !_isAuthoritySetValid(intent.rootBuyer, intent.rootSeller, profile)
        ) revert InvalidIntent();
    }

    function _validateLifecycleHorizon(
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy
    ) private view {
        uint256 lifecycleHorizon = block.timestamp + timePolicy.acceptanceWindow
            + timePolicy.reacceptanceWindow + timePolicy.executionDuration
            + timePolicy.challengeWindow + resolutionPolicy.negotiationWindow;
        if (resolutionPolicy.openingMode == ATPTypes.DisputeOpeningMode.EITHER_ROOT) {
            lifecycleHorizon += ATPConstants.FILING_WINDOW;
        }
        if (lifecycleHorizon > type(uint64).max) revert InvalidIntent();
    }

    function _validateRootEligibility(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) private view {
        if (resolutionPolicy.openingMode != ATPTypes.DisputeOpeningMode.EITHER_ROOT) return;
        if (intent.rootBuyer.code.length == 0 && intent.rootSeller.code.length == 0) return;
        IProtocolConfigRegistry.ModuleConfig memory config = _configFor(intent.configId);
        IArbitrationCaseManager(config.arbitrationCaseManager)
            .validateRootEligibility(intent, buyerRootProof, sellerRootProof);
    }

    function _configFor(bytes32 configId)
        private
        view
        returns (IProtocolConfigRegistry.ModuleConfig memory config)
    {
        address registry = IAtomCoreConfigRegistryReadback(msg.sender).configRegistry();
        if (registry == address(0) || registry.code.length == 0) revert InvalidIntent();
        config = IProtocolConfigRegistry(registry).getConfig(configId);
    }

    function _isAuthoritySetValid(
        address rootBuyer,
        address rootSeller,
        ATPTypes.AuthorityProfile memory profile
    ) private view returns (bool) {
        address approval = profile.sineraApprovalAuthority;
        address execution = profile.sineraExecutionAuthority;
        address caseAuthority = profile.caseAuthority;
        address award = profile.awardAuthority;
        bool valid = approval != address(0) && execution != address(0)
            && caseAuthority != address(0) && approval.code.length != 0
            && execution.code.length != 0 && caseAuthority.code.length != 0 && rootBuyer != approval
            && rootBuyer != execution && rootBuyer != caseAuthority && rootSeller != approval
            && rootSeller != execution && rootSeller != caseAuthority && approval != execution
            && approval != caseAuthority && execution != caseAuthority && award.code.length != 0
            && award != approval && award != execution && award != caseAuthority
            && award != rootBuyer && award != rootSeller;
        if (!valid) return false;
        IArbitrationAwardAuthority committee = IArbitrationAwardAuthority(award);
        if (committee.committeeHash() != profile.awardCommitteeHash) return false;
        for (uint256 i; i < 3; ++i) {
            address member = committee.memberAt(i);
            if (member == rootBuyer || member == rootSeller) return false;
        }
        return true;
    }

    function _validateSellerConsent(
        ATPTypes.AtomIntent calldata intent,
        bytes32 digest,
        bytes calldata sellerSignature
    ) private view {
        if (intent.acceptanceMode != ATPTypes.AcceptanceMode.NONE) return;
        if (!SignatureChecker.isValidSignatureNow(intent.rootSeller, digest, sellerSignature)) {
            revert InvalidRootSignature(intent.rootSeller);
        }
    }

    function _atomId(address atomCore, address authorizingRoot, uint256 intentSalt)
        private
        view
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                ATPConstants.ATOM_ID_V1, block.chainid, atomCore, authorizingRoot, intentSalt
            )
        );
    }

    function _hashTypedData(address atomCore, bytes32 structHash) private view returns (bytes32) {
        return keccak256(abi.encodePacked("\x19\x01", domainSeparator(atomCore), structHash));
    }

    function _isTerminalDisposition(ATPTypes.AssetDisposition disposition)
        private
        pure
        returns (bool)
    {
        return disposition == ATPTypes.AssetDisposition.ENTITLE_BUYER
            || disposition == ATPTypes.AssetDisposition.CONSUME_BUYER
            || disposition == ATPTypes.AssetDisposition.UNLOCK_SELLER
            || disposition == ATPTypes.AssetDisposition.BURN;
    }
}
