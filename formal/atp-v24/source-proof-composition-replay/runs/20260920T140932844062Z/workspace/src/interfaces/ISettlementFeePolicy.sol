// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

interface ISettlementFeePolicy {
    enum TokenStatus {
        UNLISTED,
        ENABLED,
        DISABLED
    }

    function escrowVault() external view returns (address);
    function sinToken() external view returns (address);
    function companyTreasury() external view returns (address);
    function ecosystemTreasury() external view returns (address);
    function disputeFeeTreasury() external view returns (address);
    function tokenStatus(address token) external view returns (TokenStatus);

    function snapshot(address token) external view returns (ATPTypes.FeeSnapshot memory);
    function snapshotHash(address token) external view returns (bytes32);
}
