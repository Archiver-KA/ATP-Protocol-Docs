// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { DelegationManager } from "../../src/delegation/DelegationManager.sol";
import { ATPConstants } from "../../src/libraries/ATPConstants.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract DelegationPeripheralConsumer {
    DelegationManager private _manager;

    function initialize(DelegationManager manager_) external {
        require(address(_manager) == address(0));
        _manager = manager_;
    }

    function consume(
        bytes32 sessionId,
        address root,
        address actor,
        ATPTypes.DelegatedAction calldata action
    ) external returns (bool ok) {
        (ok,) = address(_manager)
            .call(
                abi.encodeCall(
                    DelegationManager.validateAndConsume, (sessionId, root, actor, action)
                )
            );
    }
}

/// @notice Production-import source obligations for DelegationManager.
/// @dev Bounded delegation slices only. Full DEL/CAEM claims remain OPEN.
contract DelegationManagerPeripheralProof is Test {
    address private constant ROOT = address(0xA11CE);
    address private constant OTHER_ROOT = address(0xB0B);
    address private constant DELEGATE = address(0xD311);
    address private constant EXTRA_CONSUMER = address(0xBAD);
    address private constant COUNTERPARTY = address(0xCAFE);
    address private constant TOKEN = address(0x5151);
    bytes32 private constant CONFIG = keccak256("PERIPHERAL_DELEGATION_CONFIG");
    bytes32 private constant PROFILE = keccak256("PERIPHERAL_DELEGATION_PROFILE");
    bytes32 private constant OBJECT = keccak256("PERIPHERAL_DELEGATION_OBJECT");
    bytes32 private constant ASSET = keccak256("PERIPHERAL_DELEGATION_ASSET");
    bytes32 private constant COMMERCIAL = keccak256("PERIPHERAL_COMMERCIAL_POLICY");
    bytes32 private constant ASSET_POLICY = keccak256("PERIPHERAL_ASSET_POLICY");
    bytes32 private constant RESOLUTION = keccak256("PERIPHERAL_RESOLUTION_POLICY");
    uint64 private constant PERIOD = 1 days;

    DelegationManager private manager;
    DelegationPeripheralConsumer private consumer;

    function setUp() public {
        vm.warp(1_000_000);
        consumer = new DelegationPeripheralConsumer();
        manager = new DelegationManager(address(this), address(consumer));
        consumer.initialize(manager);
        manager.grantRole(manager.CONSUMER_ROLE(), address(consumer));
    }

    /// DEL-02/AUTH-01 bounded slice: exact consumer and authority scopes reject without spending.
    function check_DelegationExactConsumerAndScopes() public {
        bytes32 sessionId = _create(_terms());
        manager.grantRole(manager.CONSUMER_ROLE(), EXTRA_CONSUMER);
        ATPTypes.DelegatedAction memory action = _action(10, 1);

        vm.prank(EXTRA_CONSUMER);
        (bool directOk,) = address(manager)
            .call(
                abi.encodeCall(
                    DelegationManager.validateAndConsume, (sessionId, ROOT, DELEGATE, action)
                )
            );
        assert(!directOk);

        action.objectRef = keccak256("WRONG_OBJECT");
        bool scopedOk = consumer.consume(sessionId, ROOT, DELEGATE, action);
        assert(!scopedOk);
        assert(manager.lifetimeSpent(sessionId) == 0);
        assert(manager.spentByPeriod(sessionId, 0) == 0);
        assert(manager.isSessionActive(sessionId));
    }

    /// DEL-03/04 bounded multi-session slice: interleaved sessions never share spend ledgers.
    function check_DelegationTwoSessionBudgetInterleaving(uint8 firstSeed, uint8 secondSeed)
        public
    {
        bytes32 first = _create(_terms());
        bytes32 second = _create(_terms());
        uint256 firstSpend = (uint256(firstSeed) % 100) + 1;
        uint256 secondSpend = (uint256(secondSeed) % 100) + 1;

        assert(consumer.consume(first, ROOT, DELEGATE, _action(firstSpend, 1)));
        assert(consumer.consume(second, ROOT, DELEGATE, _action(secondSpend, 1)));
        assert(consumer.consume(first, ROOT, DELEGATE, _action(1, 1)));

        assert(manager.lifetimeSpent(first) == firstSpend + 1);
        assert(manager.spentByPeriod(first, 0) == firstSpend + 1);
        assert(manager.lifetimeSpent(second) == secondSpend);
        assert(manager.spentByPeriod(second, 0) == secondSpend);
    }

    /// DEL-04/05 bounded clock slice: period budgets reset, lifetime budgets do not.
    function check_DelegationPeriodBoundaryKeepsLifetimeMonotonic() public {
        ATPTypes.DelegationTerms memory terms = _terms();
        terms.maxPerAtom = 100;
        terms.maxPerPeriod = 100;
        terms.lifetimeCap = 150;
        bytes32 sessionId = _create(terms);
        uint256 createdAt = block.timestamp;

        assert(consumer.consume(sessionId, ROOT, DELEGATE, _action(100, 1)));
        vm.warp(createdAt + PERIOD);
        assert(consumer.consume(sessionId, ROOT, DELEGATE, _action(50, 1)));
        bool overLifetime = consumer.consume(sessionId, ROOT, DELEGATE, _action(1, 1));

        assert(!overLifetime);
        assert(manager.spentByPeriod(sessionId, 0) == 100);
        assert(manager.spentByPeriod(sessionId, 1) == 50);
        assert(manager.lifetimeSpent(sessionId) == 150);
    }

    /// DEL-07 bounded sequential slice: per-session and root-epoch revocation remain isolated.
    function check_DelegationRevocationIsolation() public {
        ATPTypes.DelegationTerms memory terms = _terms();
        bytes32 first = _create(terms);
        bytes32 second = _create(terms);

        vm.prank(ROOT);
        manager.revokeSession(first);
        assert(!manager.isSessionActive(first));
        assert(manager.isSessionActive(second));
        assert(consumer.consume(second, ROOT, DELEGATE, _action(1, 1)));

        vm.prank(ROOT);
        uint256 nextEpoch = manager.revokeAll();
        assert(nextEpoch == 1);
        assert(!manager.isSessionActive(second));
        bytes32 third = _create(terms);
        assert(manager.sessionEpoch(third) == 1);
        assert(manager.isSessionActive(third));
    }

    /// DEL-03/06 bounded slice: a rejected combined action cannot consume a one-shot session.
    function check_DelegationOneShotConsumesOnlyValidAction() public {
        ATPTypes.DelegationTerms memory terms = _terms();
        terms.lifetime = ATPTypes.DelegationLifetime.ONE_SHOT;
        terms.validUntil = 0;
        bytes32 sessionId = _create(terms);
        ATPTypes.DelegatedAction memory action = _action(10, 1);
        action.action = ATPConstants.BUY_CREATE_AND_ESCROW | ATPConstants.BUY_REACCEPT_TERMS;

        assert(!consumer.consume(sessionId, ROOT, DELEGATE, action));
        assert(manager.lifetimeSpent(sessionId) == 0);
        assert(manager.isSessionActive(sessionId));
        assert(consumer.consume(sessionId, ROOT, DELEGATE, _action(10, 1)));
        assert(manager.lifetimeSpent(sessionId) == 10);
        assert(!manager.isSessionActive(sessionId));
        assert(!consumer.consume(sessionId, ROOT, DELEGATE, _action(1, 1)));
    }

    function _create(ATPTypes.DelegationTerms memory terms) private returns (bytes32 sessionId) {
        vm.prank(terms.root);
        sessionId = manager.createSession(terms);
    }

    function _terms() private pure returns (ATPTypes.DelegationTerms memory terms) {
        terms.root = ROOT;
        terms.delegate = DELEGATE;
        terms.configId = CONFIG;
        terms.profileScope = PROFILE;
        terms.settlementToken = TOKEN;
        terms.counterpartyScope = COUNTERPARTY;
        terms.objectScope = OBJECT;
        terms.assetScope = ASSET;
        terms.commercialPolicyScope = COMMERCIAL;
        terms.assetPolicyScope = ASSET_POLICY;
        terms.resolutionPolicyScope = RESOLUTION;
        terms.completionModeMask = uint8(1 << uint8(ATPTypes.CompletionMode.ROOT_ONLY));
        terms.minAcceptanceWindow = 1 hours;
        terms.maxAcceptanceWindow = 7 days;
        terms.minReacceptanceWindow = 1 hours;
        terms.maxReacceptanceWindow = 7 days;
        terms.minExecutionDuration = 1 hours;
        terms.maxExecutionDuration = 30 days;
        terms.minChallengeWindow = 1 hours;
        terms.maxChallengeWindow = 7 days;
        terms.minResolutionWindow = 1 hours;
        terms.maxResolutionWindow = 7 days;
        terms.actionMask = ATPConstants.BUY_CREATE_AND_ESCROW | ATPConstants.BUY_REACCEPT_TERMS;
        terms.lifetime = ATPTypes.DelegationLifetime.NO_EXPIRY;
        terms.periodSeconds = PERIOD;
        terms.maxPerAtom = 255;
        terms.maxPerPeriod = 512;
        terms.lifetimeCap = 1_000;
        terms.maxQuantity = 10;
        terms.maxUnitPrice = 255;
    }

    function _action(uint256 value, uint256 quantity)
        private
        pure
        returns (ATPTypes.DelegatedAction memory action)
    {
        action.configId = CONFIG;
        action.profileId = PROFILE;
        action.settlementToken = TOKEN;
        action.counterparty = COUNTERPARTY;
        action.objectRef = OBJECT;
        action.assetId = ASSET;
        action.commercialPolicyHash = COMMERCIAL;
        action.assetPolicyHash = ASSET_POLICY;
        action.resolutionPolicyHash = RESOLUTION;
        action.completionMode = ATPTypes.CompletionMode.ROOT_ONLY;
        action.acceptanceWindow = 1 days;
        action.reacceptanceWindow = 1 days;
        action.executionDuration = 1 days;
        action.challengeWindow = 1 days;
        action.resolutionWindow = 1 days;
        action.action = ATPConstants.BUY_CREATE_AND_ESCROW;
        action.value = value;
        action.spendValue = value;
        action.quantity = quantity;
    }
}
