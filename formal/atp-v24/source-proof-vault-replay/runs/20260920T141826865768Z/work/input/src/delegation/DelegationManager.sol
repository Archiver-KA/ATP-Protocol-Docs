// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { IDelegationManager } from "../interfaces/IDelegationManager.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @title DelegationManager
/// @notice Root-controlled, bounded authority for ATP delegated actions.
/// @dev Consumed value is deliberately monotonic. Refunds and downstream outcomes never restore budget.
contract DelegationManager is AccessControl, IDelegationManager, IProtocolModule {
    bytes32 public constant CONSUMER_ROLE = keccak256("CONSUMER_ROLE");
    bytes32 public constant SESSION_ID_V1 = keccak256("ATP_DELEGATION_SESSION_ID_V1");

    uint256 public constant ALL_DELEGATED_ACTIONS = ATPConstants.BUY_CREATE_AND_ESCROW
        | ATPConstants.SELL_ACCEPT_ORIGINAL | ATPConstants.SELL_PROPOSE_REVISION
        | ATPConstants.BUY_REACCEPT_TERMS | ATPConstants.BUY_CONFIRM_COMPLETION;

    struct Session {
        ATPTypes.DelegationTerms terms;
        uint256 epoch;
        uint256 nonce;
        uint64 createdAt;
        bool exists;
        bool revoked;
        bool oneShotConsumed;
    }

    error ZeroAddress(bytes32 field);
    error RootMustCreateSession(address caller, address declaredRoot);
    error InvalidConfigId();
    error InvalidActionMask(uint256 actionMask);
    error InvalidExpiry(ATPTypes.DelegationLifetime lifetime, uint64 validUntil);
    error InvalidPeriodPolicy(uint256 maxPerPeriod, uint64 periodSeconds);
    error UnsafeNoExpiry();
    error SessionAlreadyExists(bytes32 sessionId);
    error SessionUnknown(bytes32 sessionId);
    error SessionInactive(bytes32 sessionId);
    error UnauthorizedRoot(address caller, address root);
    error UnauthorizedConsumer(address caller);
    error RootMismatch(address expected, address actual);
    error ActorMismatch(address expected, address actual);
    error ConfigMismatch(bytes32 expected, bytes32 actual);
    error ProfileMismatch(bytes32 expected, bytes32 actual);
    error TokenMismatch(address expected, address actual);
    error CounterpartyMismatch(address expected, address actual);
    error ObjectMismatch(bytes32 expected, bytes32 actual);
    error AssetMismatch(bytes32 expected, bytes32 actual);
    error CommercialPolicyMismatch(bytes32 expected, bytes32 actual);
    error AssetPolicyMismatch(bytes32 expected, bytes32 actual);
    error ResolutionPolicyMismatch(bytes32 expected, bytes32 actual);
    error CompletionModeNotAllowed(ATPTypes.CompletionMode mode, uint8 mask);
    error AcceptanceWindowOutOfBounds(uint64 supplied, uint64 minimum, uint64 maximum);
    error ReacceptanceWindowOutOfBounds(uint64 supplied, uint64 minimum, uint64 maximum);
    error ExecutionDurationOutOfBounds(uint64 supplied, uint64 minimum, uint64 maximum);
    error ChallengeWindowOutOfBounds(uint64 supplied, uint64 minimum, uint64 maximum);
    error InvalidDelegationPolicy();
    error UnsafeSellerDelegation();
    error MissingUnitPriceBound(uint256 action);
    error InvalidSpendValue(uint256 riskValue, uint256 spendValue, uint256 action);
    error InvalidAction(uint256 action);
    error ActionNotAllowed(uint256 action, uint256 actionMask);
    error PerAtomLimitExceeded(uint256 attempted, uint256 limit);
    error PeriodLimitExceeded(uint256 attempted, uint256 remaining);
    error LifetimeLimitExceeded(uint256 attempted, uint256 remaining);
    error QuantityLimitExceeded(uint256 attempted, uint256 limit);
    error GrossValueBelowMinimum(uint256 attempted, uint256 minimum);
    error UnitPriceBelowMinimum(uint256 value, uint256 quantity, uint256 minimum);
    error UnitPriceAboveMaximum(uint256 value, uint256 quantity, uint256 maximum);

    event SessionCreated(
        bytes32 indexed sessionId,
        address indexed root,
        address indexed delegate,
        uint256 epoch,
        uint256 nonce,
        bytes32 termsHash
    );
    event SessionRevoked(bytes32 indexed sessionId, address indexed root);
    event RootEpochAdvanced(address indexed root, uint256 previousEpoch, uint256 newEpoch);
    event SessionConsumed(
        bytes32 indexed sessionId,
        address indexed consumer,
        address indexed actor,
        uint256 action,
        uint256 riskValue,
        uint256 spendValue,
        uint256 quantity,
        uint256 periodIndex,
        uint256 periodSpend,
        uint256 lifetimeSpend,
        bool oneShotConsumed
    );

    mapping(bytes32 sessionId => Session session) private _sessions;

    /// @notice The epoch under which newly-created sessions for a root are issued.
    mapping(address root => uint256 epoch) public rootEpoch;

    /// @notice The nonce to be used for the next session created by a root.
    mapping(address root => uint256 nonce) public nextSessionNonce;

    /// @notice Monotonic value consumed over a session's entire lifetime.
    mapping(bytes32 sessionId => uint256 value) public lifetimeSpent;

    /// @notice Value consumed in a fixed accounting period.
    mapping(bytes32 sessionId => mapping(uint256 periodIndex => uint256 value)) public
        spentByPeriod;

    address public immutable atomCore;

    constructor(address admin, address atomCore_) {
        if (admin == address(0)) revert ZeroAddress("admin");
        if (atomCore_ == address(0)) revert ZeroAddress("atomCore");
        atomCore = atomCore_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    modifier onlyConsumer() {
        if (!hasRole(CONSUMER_ROLE, msg.sender)) revert UnauthorizedConsumer(msg.sender);
        if (msg.sender != atomCore) revert UnauthorizedConsumer(msg.sender);
        _;
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Creates another independent session for the calling root.
    function createSession(ATPTypes.DelegationTerms calldata terms)
        external
        returns (bytes32 sessionId)
    {
        _validateTerms(terms);
        if (msg.sender != terms.root) revert RootMustCreateSession(msg.sender, terms.root);

        uint256 epoch = rootEpoch[terms.root];
        uint256 nonce = nextSessionNonce[terms.root]++;
        sessionId = computeSessionId(terms, epoch, nonce);
        if (_sessions[sessionId].exists) revert SessionAlreadyExists(sessionId);

        Session storage session = _sessions[sessionId];
        session.terms = terms;
        session.epoch = epoch;
        session.nonce = nonce;
        session.createdAt = uint64(block.timestamp);
        session.exists = true;

        emit SessionCreated(sessionId, terms.root, terms.delegate, epoch, nonce, hashTerms(terms));
    }

    /// @notice Computes the content-bound ID for a session at a known root epoch and nonce.
    function computeSessionId(ATPTypes.DelegationTerms calldata terms, uint256 epoch, uint256 nonce)
        public
        view
        returns (bytes32)
    {
        return keccak256(
            abi.encode(SESSION_ID_V1, block.chainid, address(this), hashTerms(terms), epoch, nonce)
        );
    }

    /// @notice Hashes every authority and economic field of a session.
    function hashTerms(ATPTypes.DelegationTerms calldata terms) public pure returns (bytes32) {
        return keccak256(
            abi.encode(
                terms.root,
                terms.delegate,
                terms.configId,
                terms.profileScope,
                terms.settlementToken,
                terms.counterpartyScope,
                terms.objectScope,
                terms.assetScope,
                terms.commercialPolicyScope,
                terms.assetPolicyScope,
                terms.resolutionPolicyScope,
                terms.completionModeMask,
                terms.minAcceptanceWindow,
                terms.maxAcceptanceWindow,
                terms.minReacceptanceWindow,
                terms.maxReacceptanceWindow,
                terms.minExecutionDuration,
                terms.maxExecutionDuration,
                terms.minChallengeWindow,
                terms.maxChallengeWindow,
                terms.actionMask,
                terms.lifetime,
                terms.validUntil,
                terms.periodSeconds,
                terms.maxPerAtom,
                terms.maxPerPeriod,
                terms.lifetimeCap,
                terms.maxQuantity,
                terms.minGrossValue,
                terms.minUnitPrice,
                terms.maxUnitPrice
            )
        );
    }

    /// @notice Revokes exactly one session without changing the root epoch.
    function revokeSession(bytes32 sessionId) external {
        Session storage session = _requireSession(sessionId);
        address root = session.terms.root;
        if (msg.sender != root) revert UnauthorizedRoot(msg.sender, root);
        if (session.revoked) revert SessionInactive(sessionId);

        session.revoked = true;
        emit SessionRevoked(sessionId, root);
    }

    /// @notice Invalidates all sessions issued under this root's current or earlier epoch.
    function revokeAll() external returns (uint256 newEpoch) {
        uint256 previousEpoch = rootEpoch[msg.sender];
        newEpoch = previousEpoch + 1;
        rootEpoch[msg.sender] = newEpoch;
        emit RootEpochAdvanced(msg.sender, previousEpoch, newEpoch);
    }

    /// @inheritdoc IDelegationManager
    function validateAndConsume(
        bytes32 sessionId,
        address expectedRoot,
        address actor,
        ATPTypes.DelegatedAction calldata action
    ) external onlyConsumer {
        Session storage session = _requireSession(sessionId);
        if (!_isActive(session)) revert SessionInactive(sessionId);

        ATPTypes.DelegationTerms storage terms = session.terms;
        if (expectedRoot != terms.root) revert RootMismatch(terms.root, expectedRoot);
        if (actor != terms.delegate) revert ActorMismatch(terms.delegate, actor);
        if (action.configId != terms.configId) {
            revert ConfigMismatch(terms.configId, action.configId);
        }
        if (action.settlementToken != terms.settlementToken) {
            revert TokenMismatch(terms.settlementToken, action.settlementToken);
        }
        if (terms.profileScope != bytes32(0) && action.profileId != terms.profileScope) {
            revert ProfileMismatch(terms.profileScope, action.profileId);
        }
        if (terms.counterpartyScope != address(0) && action.counterparty != terms.counterpartyScope)
        {
            revert CounterpartyMismatch(terms.counterpartyScope, action.counterparty);
        }
        if (terms.objectScope != bytes32(0) && action.objectRef != terms.objectScope) {
            revert ObjectMismatch(terms.objectScope, action.objectRef);
        }
        if (terms.assetScope != bytes32(0) && action.assetId != terms.assetScope) {
            revert AssetMismatch(terms.assetScope, action.assetId);
        }
        if (
            terms.commercialPolicyScope != bytes32(0)
                && action.commercialPolicyHash != terms.commercialPolicyScope
        ) {
            revert CommercialPolicyMismatch(
                terms.commercialPolicyScope, action.commercialPolicyHash
            );
        }
        if (
            terms.assetPolicyScope != bytes32(0) && action.assetPolicyHash != terms.assetPolicyScope
        ) revert AssetPolicyMismatch(terms.assetPolicyScope, action.assetPolicyHash);
        if (
            terms.resolutionPolicyScope != bytes32(0)
                && action.resolutionPolicyHash != terms.resolutionPolicyScope
        ) {
            revert ResolutionPolicyMismatch(
                terms.resolutionPolicyScope, action.resolutionPolicyHash
            );
        }

        uint8 completionBit = _completionBit(action.completionMode);
        if ((terms.completionModeMask & completionBit) == 0) {
            revert CompletionModeNotAllowed(action.completionMode, terms.completionModeMask);
        }
        if (
            action.acceptanceWindow != 0
                && (action.acceptanceWindow < terms.minAcceptanceWindow
                    || action.acceptanceWindow > terms.maxAcceptanceWindow)
        ) {
            revert AcceptanceWindowOutOfBounds(
                action.acceptanceWindow, terms.minAcceptanceWindow, terms.maxAcceptanceWindow
            );
        }
        if (
            action.reacceptanceWindow != 0
                && (action.reacceptanceWindow < terms.minReacceptanceWindow
                    || action.reacceptanceWindow > terms.maxReacceptanceWindow)
        ) {
            revert ReacceptanceWindowOutOfBounds(
                action.reacceptanceWindow, terms.minReacceptanceWindow, terms.maxReacceptanceWindow
            );
        }
        if (
            action.executionDuration < terms.minExecutionDuration
                || action.executionDuration > terms.maxExecutionDuration
        ) {
            revert ExecutionDurationOutOfBounds(
                action.executionDuration, terms.minExecutionDuration, terms.maxExecutionDuration
            );
        }
        if (
            action.challengeWindow < terms.minChallengeWindow
                || action.challengeWindow > terms.maxChallengeWindow
        ) {
            revert ChallengeWindowOutOfBounds(
                action.challengeWindow, terms.minChallengeWindow, terms.maxChallengeWindow
            );
        }
        _validateAction(terms.actionMask, action.action);
        if (
            (action.action == ATPConstants.BUY_CREATE_AND_ESCROW
                    && action.spendValue != action.value)
                || (action.action != ATPConstants.BUY_CREATE_AND_ESCROW && action.spendValue != 0)
        ) revert InvalidSpendValue(action.value, action.spendValue, action.action);
        if (action.value > terms.maxPerAtom) {
            revert PerAtomLimitExceeded(action.value, terms.maxPerAtom);
        }
        if (terms.maxQuantity != 0 && action.quantity > terms.maxQuantity) {
            revert QuantityLimitExceeded(action.quantity, terms.maxQuantity);
        }
        _validatePriceBounds(terms, action);

        uint256 periodIndex;
        uint256 nextPeriodSpend;
        if (terms.maxPerPeriod != 0) {
            periodIndex = (block.timestamp - session.createdAt) / terms.periodSeconds;
            uint256 currentPeriodSpend = spentByPeriod[sessionId][periodIndex];
            uint256 remainingPeriod = terms.maxPerPeriod - currentPeriodSpend;
            if (action.spendValue > remainingPeriod) {
                revert PeriodLimitExceeded(action.spendValue, remainingPeriod);
            }
            nextPeriodSpend = currentPeriodSpend + action.spendValue;
        }

        uint256 currentLifetimeSpend = lifetimeSpent[sessionId];
        if (terms.lifetimeCap != 0) {
            uint256 remainingLifetime = terms.lifetimeCap - currentLifetimeSpend;
            if (action.spendValue > remainingLifetime) {
                revert LifetimeLimitExceeded(action.spendValue, remainingLifetime);
            }
        }
        uint256 nextLifetimeSpend = currentLifetimeSpend + action.spendValue;

        // Effects are written only after every bound has passed. A downstream revert in the
        // same transaction rolls these writes back atomically; refunds never call this path.
        if (terms.maxPerPeriod != 0) {
            spentByPeriod[sessionId][periodIndex] = nextPeriodSpend;
        }
        lifetimeSpent[sessionId] = nextLifetimeSpend;
        if (terms.lifetime == ATPTypes.DelegationLifetime.ONE_SHOT) {
            session.oneShotConsumed = true;
        }

        emit SessionConsumed(
            sessionId,
            msg.sender,
            actor,
            action.action,
            action.value,
            action.spendValue,
            action.quantity,
            periodIndex,
            nextPeriodSpend,
            nextLifetimeSpend,
            session.oneShotConsumed
        );
    }

    function sessionRoot(bytes32 sessionId) external view returns (address) {
        return _sessions[sessionId].terms.root;
    }

    function sessionConfig(bytes32 sessionId) external view returns (bytes32) {
        return _sessions[sessionId].terms.configId;
    }

    function sessionDelegate(bytes32 sessionId) external view returns (address) {
        return _sessions[sessionId].terms.delegate;
    }

    function sessionSettlementToken(bytes32 sessionId) external view returns (address) {
        return _sessions[sessionId].terms.settlementToken;
    }

    function sessionTerms(bytes32 sessionId)
        external
        view
        returns (ATPTypes.DelegationTerms memory)
    {
        return _requireSession(sessionId).terms;
    }

    function sessionEpoch(bytes32 sessionId) external view returns (uint256) {
        return _requireSession(sessionId).epoch;
    }

    function sessionNonce(bytes32 sessionId) external view returns (uint256) {
        return _requireSession(sessionId).nonce;
    }

    function isSessionActive(bytes32 sessionId) external view returns (bool) {
        Session storage session = _sessions[sessionId];
        return session.exists && _isActive(session);
    }

    function _validateTerms(ATPTypes.DelegationTerms calldata terms) private view {
        if (terms.root == address(0)) revert ZeroAddress("root");
        if (terms.delegate == address(0)) revert ZeroAddress("delegate");
        if (terms.settlementToken == address(0)) revert ZeroAddress("settlementToken");
        if (terms.configId == bytes32(0)) revert InvalidConfigId();
        if (terms.actionMask == 0 || (terms.actionMask & ~ALL_DELEGATED_ACTIONS) != 0) {
            revert InvalidActionMask(terms.actionMask);
        }
        uint256 termsFormingActions = ATPConstants.BUY_CREATE_AND_ESCROW
            | ATPConstants.SELL_ACCEPT_ORIGINAL | ATPConstants.SELL_PROPOSE_REVISION
            | ATPConstants.BUY_REACCEPT_TERMS;
        if (
            (terms.actionMask & termsFormingActions) != 0
                && terms.resolutionPolicyScope == bytes32(0)
        ) revert InvalidDelegationPolicy();

        if ((terms.maxPerPeriod == 0) != (terms.periodSeconds == 0)) {
            revert InvalidPeriodPolicy(terms.maxPerPeriod, terms.periodSeconds);
        }
        uint8 allCompletionModes = _completionBit(ATPTypes.CompletionMode.ROOT_ONLY)
            | _completionBit(ATPTypes.CompletionMode.ROOT_OR_DELEGATE)
            | _completionBit(ATPTypes.CompletionMode.TIMEOUT_ONLY);
        if (
            terms.completionModeMask == 0 || (terms.completionModeMask & ~allCompletionModes) != 0
                || terms.minAcceptanceWindow == 0
                || terms.maxAcceptanceWindow < terms.minAcceptanceWindow
                || terms.minReacceptanceWindow == 0
                || terms.maxReacceptanceWindow < terms.minReacceptanceWindow
                || terms.maxExecutionDuration < terms.minExecutionDuration
                || terms.minChallengeWindow == 0
                || terms.maxChallengeWindow < terms.minChallengeWindow
        ) revert InvalidDelegationPolicy();

        uint256 sellerActions =
            ATPConstants.SELL_ACCEPT_ORIGINAL | ATPConstants.SELL_PROPOSE_REVISION;
        uint256 buyerActions = ATPConstants.BUY_CREATE_AND_ESCROW | ATPConstants.BUY_REACCEPT_TERMS
            | ATPConstants.BUY_CONFIRM_COMPLETION;
        if ((terms.actionMask & sellerActions) != 0) {
            if (
                terms.minGrossValue == 0 || terms.minGrossValue > terms.maxPerAtom
                    || (terms.assetScope != bytes32(0) && terms.minUnitPrice == 0)
            ) revert UnsafeSellerDelegation();
        }
        if (
            (terms.actionMask & buyerActions) != 0 && terms.assetScope != bytes32(0)
                && terms.maxUnitPrice == 0
        ) revert InvalidDelegationPolicy();

        if (terms.lifetime == ATPTypes.DelegationLifetime.UNTIL_TIMESTAMP) {
            if (terms.validUntil <= block.timestamp) {
                revert InvalidExpiry(terms.lifetime, terms.validUntil);
            }
        } else if (terms.validUntil != 0) {
            revert InvalidExpiry(terms.lifetime, terms.validUntil);
        }

        if (terms.lifetime == ATPTypes.DelegationLifetime.NO_EXPIRY) {
            bool hasBoundedScope = terms.profileScope != bytes32(0)
                && (terms.counterpartyScope != address(0)
                    || terms.objectScope != bytes32(0)
                    || terms.assetScope != bytes32(0));
            if (
                terms.maxPerAtom == 0 || terms.maxPerPeriod == 0 || terms.periodSeconds == 0
                    || !hasBoundedScope
            ) {
                revert UnsafeNoExpiry();
            }
        }
    }

    function _validateAction(uint256 actionMask, uint256 action) private pure {
        if (action == 0 || (action & (action - 1)) != 0 || (action & ~ALL_DELEGATED_ACTIONS) != 0) {
            revert InvalidAction(action);
        }
        if ((actionMask & action) == 0) revert ActionNotAllowed(action, actionMask);
    }

    function _validatePriceBounds(
        ATPTypes.DelegationTerms storage terms,
        ATPTypes.DelegatedAction calldata action
    ) private view {
        bool sellerAction = action.action == ATPConstants.SELL_ACCEPT_ORIGINAL
            || action.action == ATPConstants.SELL_PROPOSE_REVISION;
        bool buyerAction = action.action == ATPConstants.BUY_CREATE_AND_ESCROW
            || action.action == ATPConstants.BUY_REACCEPT_TERMS
            || action.action == ATPConstants.BUY_CONFIRM_COMPLETION;

        if (sellerAction) {
            if (action.value < terms.minGrossValue) {
                revert GrossValueBelowMinimum(action.value, terms.minGrossValue);
            }
            if (action.quantity != 0) {
                if (terms.minUnitPrice == 0) revert MissingUnitPriceBound(action.action);
                // value / quantity >= minimum is equivalent to
                // value >= minimum * quantity, without multiplication overflow.
                if (action.value / action.quantity < terms.minUnitPrice) {
                    revert UnitPriceBelowMinimum(action.value, action.quantity, terms.minUnitPrice);
                }
            }
        } else if (buyerAction && action.quantity != 0) {
            if (terms.maxUnitPrice == 0) revert MissingUnitPriceBound(action.action);
            uint256 quotient = action.value / action.quantity;
            uint256 remainder = action.value % action.quantity;
            // Compare the exact rational value/quantity to maxUnitPrice. A plain
            // floored division would incorrectly accept max + a fractional remainder.
            if (quotient > terms.maxUnitPrice || (quotient == terms.maxUnitPrice && remainder != 0))
            {
                revert UnitPriceAboveMaximum(action.value, action.quantity, terms.maxUnitPrice);
            }
        }
    }

    function _isActive(Session storage session) private view returns (bool) {
        if (session.revoked || session.epoch != rootEpoch[session.terms.root]) return false;
        if (
            session.terms.lifetime == ATPTypes.DelegationLifetime.ONE_SHOT
                && session.oneShotConsumed
        ) return false;
        if (
            session.terms.lifetime == ATPTypes.DelegationLifetime.UNTIL_TIMESTAMP
                && block.timestamp >= session.terms.validUntil
        ) return false;
        return true;
    }

    function _completionBit(ATPTypes.CompletionMode mode) private pure returns (uint8) {
        // This is intentionally a bit-mask indexed by the enum value, not an arithmetic shift.
        // forge-lint: disable-next-line(incorrect-shift)
        return uint8(1 << uint8(mode));
    }

    function _requireSession(bytes32 sessionId) private view returns (Session storage session) {
        session = _sessions[sessionId];
        if (!session.exists) revert SessionUnknown(sessionId);
    }
}
