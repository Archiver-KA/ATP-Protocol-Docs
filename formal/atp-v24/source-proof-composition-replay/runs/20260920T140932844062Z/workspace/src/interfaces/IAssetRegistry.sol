// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

interface IAssetRegistry {
    function reserve(
        bytes32 configId,
        bytes32 atomId,
        bytes32 assetId,
        address settlementEngine,
        address seller,
        uint256 quantity
    ) external;

    function settle(
        bytes32 configId,
        bytes32 atomId,
        address buyer,
        ATPTypes.SettlementDecision calldata decision
    ) external;

    function activeLocksForConfig(bytes32 configId) external view returns (uint256);
    function lockedQuantity(bytes32 atomId) external view returns (uint256);
    function isValidSettlementDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision
    ) external view returns (bool);
}
