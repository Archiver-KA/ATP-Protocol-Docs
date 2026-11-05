// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

interface IDelegationManager {
    function validateAndConsume(
        bytes32 sessionId,
        address expectedRoot,
        address actor,
        ATPTypes.DelegatedAction calldata action
    ) external;

    function sessionRoot(bytes32 sessionId) external view returns (address);
    function sessionConfig(bytes32 sessionId) external view returns (bytes32);
    function isSessionActive(bytes32 sessionId) external view returns (bool);
}

