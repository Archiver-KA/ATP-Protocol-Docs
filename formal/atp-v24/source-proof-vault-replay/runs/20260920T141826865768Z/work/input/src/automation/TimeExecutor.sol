// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";

/// @notice Permissionless adapter for deterministic AtomCore timeout transitions.
/// @dev Batch execution catches each item independently so one ineligible atom cannot block others.
contract TimeExecutor is IProtocolModule {
    error ZeroAddress();

    event TimeoutExecutionResult(
        bytes32 indexed atomId,
        address indexed caller,
        bool success,
        bool finalized,
        bytes revertData
    );

    IAtomCore public immutable atomCore;

    constructor(address atomCore_) {
        if (atomCore_ == address(0) || atomCore_.code.length == 0) revert ZeroAddress();
        atomCore = IAtomCore(atomCore_);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Attempt one timeout transition and bubble an AtomCore failure to the caller.
    /// @dev AtomCore observes this adapter as its immediate caller; this event preserves the
    ///      external keeper identity without relying on `tx.origin`.
    /// @return finalized True only when the atom reached its terminal state. Arbitration phase
    ///         advancement is a successful transition but returns false.
    function execute(bytes32 atomId) external returns (bool finalized) {
        finalized = atomCore.executeTimeout(atomId);
        emit TimeoutExecutionResult(atomId, msg.sender, true, finalized, "");
    }

    /// @notice Attempt every timeout transition, preserving successes around failed items.
    /// @return successes A positionally aligned transition result for each supplied atom ID.
    /// @return finalizeds True only for items that reached AtomCore.FINALIZED.
    function executeBatch(bytes32[] calldata atomIds)
        external
        returns (bool[] memory successes, bool[] memory finalizeds)
    {
        uint256 length = atomIds.length;
        successes = new bool[](length);
        finalizeds = new bool[](length);

        for (uint256 i; i < length; ++i) {
            bytes32 atomId = atomIds[i];
            try atomCore.executeTimeout(atomId) returns (bool finalized) {
                successes[i] = true;
                finalizeds[i] = finalized;
                emit TimeoutExecutionResult(atomId, msg.sender, true, finalized, "");
            } catch (bytes memory revertData) {
                emit TimeoutExecutionResult(atomId, msg.sender, false, false, revertData);
            }
        }
    }
}
