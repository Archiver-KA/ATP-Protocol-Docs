// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ATPTypes } from "../types/ATPTypes.sol";
import { IAtomCore } from "./IAtomCore.sol";

interface ISettlementEngine {
    function isValidDecision(bytes32 atomId, ATPTypes.SettlementDecision calldata decision)
        external
        view
        returns (bool);

    /// @dev The immutable AtomCore supplies its recorded terminal route to select the fee.
    function settle(
        bytes32 configId,
        bytes32 atomId,
        address rootBuyer,
        address rootSeller,
        ATPTypes.FeeSnapshot calldata fee,
        ATPTypes.SettlementDecision calldata decision,
        IAtomCore.FinalizationRoute route
    ) external returns (ATPTypes.SettlementResult memory result);
}
