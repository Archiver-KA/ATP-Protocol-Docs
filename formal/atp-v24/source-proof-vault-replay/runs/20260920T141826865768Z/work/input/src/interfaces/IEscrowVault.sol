// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IEscrowVault {
    enum FeeKind {
        COMPANY,
        ECOSYSTEM,
        DISPUTE
    }

    struct FeeClaimView {
        bytes32 configId;
        address token;
        address recipient;
        uint256 amount;
        bool claimed;
    }

    struct EscrowView {
        bytes32 configId;
        address settlementEngine;
        address token;
        address rootBuyer;
        address payer;
        address refundBeneficiary;
        uint256 amount;
        bool settled;
    }

    function deposit(
        bytes32 atomId,
        bytes32 configId,
        address settlementEngine,
        address token,
        address rootBuyer,
        address payer,
        address refundBeneficiary,
        uint256 amount
    ) external;

    /// @dev Pays Buyer/Seller and records each nonzero fee as an independently claimable liability.
    function settle(
        bytes32 atomId,
        address buyerRecipient,
        uint256 buyerOut,
        address sellerRecipient,
        uint256 sellerOut,
        address companyTreasury,
        uint256 companyFee,
        address ecosystemTreasury,
        uint256 ecosystemFee,
        address disputeFeeTreasury,
        uint256 heldDisputeFee
    ) external;

    function escrowOf(bytes32 atomId) external view returns (EscrowView memory);
    /// @notice Anyone may pay one complete fee leg to its immutable snapshotted recipient.
    function claimFee(bytes32 atomId, FeeKind kind) external;
    function feeClaimOf(bytes32 atomId, FeeKind kind) external view returns (FeeClaimView memory);
    function activeEscrowsForConfig(bytes32 configId) external view returns (uint256);
    function activeFeeClaimsForConfig(bytes32 configId) external view returns (uint256);
    function totalFeeClaims(address token) external view returns (uint256);
    function feeClaimsForRecipient(bytes32 configId, address token, address recipient)
        external
        view
        returns (uint256);
    /// @notice Total unsettled escrow plus unpaid fee claims; no part is withdrawable excess.
    function totalAccounted(address token) external view returns (uint256);
    function isSolvent(address token) external view returns (bool);
}
