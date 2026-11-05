// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Clones } from "openzeppelin-contracts/proxy/Clones.sol";

import { IDelegationManager } from "../interfaces/IDelegationManager.sol";
import { SessionExecutor } from "./SessionExecutor.sol";

interface IDelegationSessionView is IDelegationManager {
    function sessionDelegate(bytes32 sessionId) external view returns (address);
    function sessionSettlementToken(bytes32 sessionId) external view returns (address);
}

/// @title SessionExecutorFactory
/// @notice Deterministically deploys executors that a root has already bound into a session.
contract SessionExecutorFactory {
    address public immutable core;
    IDelegationSessionView public immutable delegationManager;
    address public immutable implementation;

    mapping(bytes32 sessionId => address executor) public executorForSession;

    error ZeroAddress(bytes32 field);
    error UnknownOrInactiveSession(bytes32 sessionId);
    error UnauthorizedRoot(address caller, address root);
    error ExecutorBindingMismatch(address predicted, address sessionDelegate);
    error TokenBindingMismatch(address supplied, address sessionToken);
    error ExecutorAlreadyExists(bytes32 sessionId, address executor);

    event ExecutorCreated(
        bytes32 indexed sessionId,
        address indexed root,
        address indexed executor,
        address operator,
        address settlementToken,
        bytes32 userSalt
    );

    constructor(address core_, address delegationManager_) {
        if (core_ == address(0)) revert ZeroAddress("core");
        if (delegationManager_ == address(0)) revert ZeroAddress("delegationManager");
        core = core_;
        delegationManager = IDelegationSessionView(delegationManager_);
        implementation = address(new SessionExecutor());
    }

    /// @notice Predict before session creation, then set this address as DelegationTerms.delegate.
    function predictExecutor(
        address root,
        address operator,
        address settlementToken,
        bytes32 userSalt
    ) public view returns (address) {
        return Clones.predictDeterministicAddress(
            implementation, executorSalt(root, operator, settlementToken, userSalt), address(this)
        );
    }

    function executorSalt(address root, address operator, address settlementToken, bytes32 userSalt)
        public
        pure
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                keccak256("ATP_SESSION_EXECUTOR_V1"), root, operator, settlementToken, userSalt
            )
        );
    }

    /// @notice Deploys only after the root has created a live session bound to the prediction.
    function createExecutor(
        bytes32 sessionId,
        address operator,
        address settlementToken,
        bytes32 userSalt
    ) external returns (address executor) {
        if (operator == address(0)) revert ZeroAddress("operator");
        if (settlementToken == address(0)) revert ZeroAddress("settlementToken");

        address root = delegationManager.sessionRoot(sessionId);
        if (root == address(0) || !delegationManager.isSessionActive(sessionId)) {
            revert UnknownOrInactiveSession(sessionId);
        }
        if (msg.sender != root) revert UnauthorizedRoot(msg.sender, root);

        address existing = executorForSession[sessionId];
        if (existing != address(0)) revert ExecutorAlreadyExists(sessionId, existing);

        address predicted = predictExecutor(root, operator, settlementToken, userSalt);
        address sessionDelegate = delegationManager.sessionDelegate(sessionId);
        if (sessionDelegate != predicted) {
            revert ExecutorBindingMismatch(predicted, sessionDelegate);
        }
        address sessionToken = delegationManager.sessionSettlementToken(sessionId);
        if (sessionToken != settlementToken) {
            revert TokenBindingMismatch(settlementToken, sessionToken);
        }

        executor = Clones.cloneDeterministic(
            implementation, executorSalt(root, operator, settlementToken, userSalt)
        );
        SessionExecutor(executor).initialize(root, operator, core, settlementToken, sessionId);
        executorForSession[sessionId] = executor;

        emit ExecutorCreated(sessionId, root, executor, operator, settlementToken, userSalt);
    }
}
