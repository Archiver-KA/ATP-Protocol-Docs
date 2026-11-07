// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

interface IProtocolConfigRegistry {
    struct ModuleConfig {
        address escrowVault;
        address assetRegistry;
        address feePolicy;
        address settlementEngine;
        address delegationManager;
        address arbitrationCaseManager;
        bytes32 authorityProfileHash;
        ATPTypes.ConfigStatus status;
    }

    function activeConfigId() external view returns (bytes32);
    function getConfig(bytes32 configId) external view returns (ModuleConfig memory);
}
