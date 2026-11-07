// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";

interface IResolutionManager {
    function openCase(
        bytes32 atomId,
        address rootBuyer,
        address rootSeller,
        uint64 resolutionDeadline
    ) external;

    function consumeDecision(bytes32 atomId)
        external
        returns (ATPTypes.SettlementDecision memory decision);

    function hasDecision(bytes32 atomId) external view returns (bool);

    function decisionOf(bytes32 atomId)
        external
        view
        returns (ATPTypes.SettlementDecision memory decision);
}
