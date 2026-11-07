// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { TimeExecutor } from "../../src/automation/TimeExecutor.sol";
import { IAtomCore } from "../../src/interfaces/IAtomCore.sol";
import { IArbitrationCaseManager } from "../../src/interfaces/IArbitrationCaseManager.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract TimePeripheralCore is IAtomCore {
    mapping(bytes32 atomId => bool fail) public failures;
    mapping(bytes32 atomId => uint256 count) public executions;

    function setFailure(bytes32 atomId, bool value) external {
        failures[atomId] = value;
    }

    function executeTimeout(bytes32 atomId) external returns (bool) {
        if (failures[atomId]) revert("PERIPHERAL_TIMEOUT_REJECTED");
        executions[atomId] += 1;
        return true;
    }

    function finalizeDisputeByConsensus(
        bytes32,
        IArbitrationCaseManager.ConsensusRoute,
        ATPTypes.SettlementDecision calldata,
        bytes32,
        bytes32,
        uint64,
        IArbitrationCaseManager.SignerSignature calldata,
        IArbitrationCaseManager.SignerSignature calldata
    ) external { }

    function finalizeDisputeByAward(
        bytes32,
        ATPTypes.SettlementDecision calldata,
        bytes32,
        bytes32,
        uint64,
        bytes calldata
    ) external { }

    function isValidResolutionDecision(bytes32, ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bool)
    {
        return false;
    }

    function hashSettlementDecision(ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bytes32)
    {
        return bytes32(0);
    }

    function receiptData(bytes32) external pure returns (ReceiptData memory data) {
        return data;
    }
}

/// @notice Production-import source obligations for TimeExecutor.
/// @dev Bounded automation slices only. Full TIME/CAEM claims remain OPEN.
contract TimeExecutorPeripheralProof is Test {
    bytes32 private constant GOOD_A = keccak256("PERIPHERAL_TIME_GOOD_A");
    bytes32 private constant BAD = keccak256("PERIPHERAL_TIME_BAD");
    bytes32 private constant GOOD_B = keccak256("PERIPHERAL_TIME_GOOD_B");

    TimePeripheralCore private core;
    TimeExecutor private executor;

    function setUp() public {
        core = new TimePeripheralCore();
        executor = new TimeExecutor(address(core));
    }

    /// TIME-01 slice: single execution delegates once and bubbles a core failure.
    function check_TimeSingleExecutionMirrorsCore() public {
        executor.execute(GOOD_A);
        assert(core.executions(GOOD_A) == 1);
        core.setFailure(BAD, true);
        (bool bad,) = address(executor).call(abi.encodeCall(TimeExecutor.execute, (BAD)));
        assert(!bad);
        assert(core.executions(BAD) == 0);
    }

    /// TIME-02 bounded three-atom slice: one failed atom cannot erase neighboring successes.
    function check_TimeThreeAtomBatchFailureIsolation() public {
        core.setFailure(BAD, true);
        bytes32[] memory atomIds = new bytes32[](3);
        atomIds[0] = GOOD_A;
        atomIds[1] = BAD;
        atomIds[2] = GOOD_B;
        (bool[] memory successes,) = executor.executeBatch(atomIds);
        assert(successes.length == 3);
        assert(successes[0]);
        assert(!successes[1]);
        assert(successes[2]);
        assert(core.executions(GOOD_A) == 1);
        assert(core.executions(BAD) == 0);
        assert(core.executions(GOOD_B) == 1);
    }
}
