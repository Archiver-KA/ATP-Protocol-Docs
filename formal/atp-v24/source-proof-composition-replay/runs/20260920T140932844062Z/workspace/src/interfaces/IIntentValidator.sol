// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";
import { IAtomCore } from "./IAtomCore.sol";

interface IIntentValidator {
    struct DisputeReceiptInput {
        bytes32 atomId;
        bytes32 configId;
        address rootBuyer;
        address rootSeller;
        address openedBy;
        IAtomCore.FinalizationRoute route;
        bytes32 decisionHash;
        address finalizedBy;
        uint64 finalizedAt;
        bool finalized;
    }

    /// @notice Verify and merge the snapshotted dispute-case projection for a Core receipt.
    function projectDisputeReceipt(DisputeReceiptInput calldata data, address manager)
        external
        view
        returns (bytes32 evidenceHash, uint64 caseNonce, uint64 traceSequence, bytes32 traceRoot);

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
    ) external view returns (bytes32 atomId);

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
    ) external view returns (bytes32 atomId);

    function atomIdFor(address atomCore, address authorizingRoot, uint256 intentSalt)
        external
        view
        returns (bytes32);

    function domainSeparator(address atomCore) external view returns (bytes32);
    function hashIntentDigest(address atomCore, ATPTypes.AtomIntent calldata intent)
        external
        view
        returns (bytes32);

    function hashTimePolicy(ATPTypes.TimePolicy calldata policy) external pure returns (bytes32);
    function hashAssetPolicy(ATPTypes.AssetPolicy calldata policy) external pure returns (bytes32);
    function hashResolutionPolicy(ATPTypes.ResolutionPolicy calldata policy)
        external
        pure
        returns (bytes32);
    function hashAuthorityProfile(ATPTypes.AuthorityProfile calldata profile)
        external
        pure
        returns (bytes32);
    function hashAuthoritySet(ATPTypes.AuthoritySet calldata authoritySet)
        external
        pure
        returns (bytes32);
    function hashSettlementDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        returns (bytes32);
    function hashFeeSnapshot(ATPTypes.FeeSnapshot calldata fee) external pure returns (bytes32);
}
