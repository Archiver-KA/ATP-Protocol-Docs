// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Pausable } from "openzeppelin-contracts/utils/Pausable.sol";
import { ReentrancyGuard } from "openzeppelin-contracts/utils/ReentrancyGuard.sol";

import { ATPTypes } from "../types/ATPTypes.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPHashing } from "../libraries/ATPHashing.sol";
import { IAssetRegistry } from "../interfaces/IAssetRegistry.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { IDelegationManager } from "../interfaces/IDelegationManager.sol";
import { IEscrowVault } from "../interfaces/IEscrowVault.sol";
import { IIntentValidator } from "../interfaces/IIntentValidator.sol";
import { IProtocolConfigRegistry } from "../interfaces/IProtocolConfigRegistry.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { IArbitrationCaseManager } from "../interfaces/IArbitrationCaseManager.sol";
import { ISettlementEngine } from "../interfaces/ISettlementEngine.sol";
import { ISettlementFeePolicy } from "../interfaces/ISettlementFeePolicy.sol";

interface ICreationPauseAuthority {
    function canPauseCreation(address account) external view returns (bool);
    function canUnpauseCreation(address account) external view returns (bool);
}

/// @notice Canonical lifecycle and commercial-identity authority for ATP atoms.
/// @dev No receipt call is permitted on any transition or settlement path.
contract AtomCore is Pausable, ReentrancyGuard, IAtomCore, IProtocolModule {
    bytes32 public constant SETTLEMENT_DECISION_TYPEHASH = keccak256(
        "SettlementDecision(uint8 outcome,uint16 sellerShareBps,uint256 entitledToBuyer,uint256 consumedForBuyer,uint256 unlockedToSeller,uint256 burned,bytes32 resolutionId)"
    );

    struct Atom {
        bytes32 profileId;
        address rootBuyer;
        address rootSeller;
        bytes32 objectRef;
        uint256 quantity;
        bool assetReserved;
        address settlementToken;
        uint256 grossValue;
        bytes32 commercialPolicyHash;
        bytes32 configId;
        ATPTypes.CompletionMode completionMode;
        ATPTypes.AtomState state;
        ATPTypes.TerminalOutcome terminalOutcome;
        FinalizationRoute finalizationRoute;
        address finalizedBy;
        bytes32 decisionHash;
        bytes32 resolutionId;
        uint16 sellerShareBps;
        uint64 finalizedAt;
        bool disputeOpened;
        address openedBy;
        ATPTypes.TimePolicy timePolicy;
        ATPTypes.AssetPolicy assetPolicy;
        ATPTypes.ResolutionPolicy resolutionPolicy;
        ATPTypes.FeeSnapshot feeSnapshot;
        ATPTypes.RevisionTerms pendingRevision;
        bytes32 pendingRevisionHash;
        uint64 acceptanceDeadline;
        uint64 reacceptanceDeadline;
        uint64 executionDeadline;
        uint64 challengeDeadline;
    }

    error ZeroAddress();
    error ConfigNotActive(bytes32 configId);
    error InvalidIntent();
    error IntentAlreadyConsumed(bytes32 atomId);
    error InvalidFeeSnapshot();
    error AtomNotFound(bytes32 atomId);
    error InvalidState(ATPTypes.AtomState current);
    error UnauthorizedRoot(address expected, address caller);
    error DeadlinePassed(uint64 deadline);
    error DeadlineNotReached(uint64 deadline);
    error InvalidRevision();
    error InvalidDecision();
    error InvalidConsensusRoute(IArbitrationCaseManager.ConsensusRoute route);
    error InvalidDecisionSource(IArbitrationCaseManager.DecisionSource source);
    error UnauthorizedSubmitter(address expected, address supplied);
    error CaseProjectionMismatch(bytes32 atomId);
    error UnsupportedTimeoutState(ATPTypes.AtomState state);
    error DurationOverflow();
    error UnauthorizedPauseAuthority(address caller);

    event AtomCreated(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        bytes32 indexed profileId,
        address rootBuyer,
        address rootSeller,
        address payer,
        address settlementToken,
        uint256 grossValue,
        ATPTypes.AtomState state
    );
    event AtomPolicySnapshot(
        bytes32 indexed atomId,
        bytes32 indexed objectRef,
        uint256 quantity,
        bytes32 timePolicyHash,
        bytes32 assetPolicyHash,
        bytes32 resolutionPolicyHash,
        bytes32 feePolicyHash,
        bytes32 commercialPolicyHash
    );
    event OriginalTermsAccepted(bytes32 indexed atomId, address indexed actor);
    event RevisionProposed(
        bytes32 indexed atomId,
        bytes32 indexed revisionHash,
        address indexed actor,
        uint64 reacceptanceDeadline
    );
    event RevisionAccepted(
        bytes32 indexed atomId, bytes32 indexed revisionHash, address indexed actor
    );
    event DisputeOpened(
        bytes32 indexed atomId, address indexed openedBy, ATPTypes.DisputeOpeningMode openingMode
    );
    event AtomFinalized(
        bytes32 indexed atomId,
        ATPTypes.TerminalOutcome indexed outcome,
        bytes32 indexed resolutionId,
        FinalizationRoute route,
        address finalizedBy,
        bytes32 decisionHash,
        uint256 buyerOut,
        uint256 sellerOut,
        uint256 companyFee,
        uint256 ecosystemFee,
        uint256 heldDisputeFee
    );

    mapping(bytes32 atomId => Atom atom) private _atoms;
    mapping(bytes32 atomId => bool consumed) public consumedIntent;
    mapping(bytes32 configId => uint256 count) public activeAtomsForConfig;

    IProtocolConfigRegistry public immutable configRegistry;
    IIntentValidator public immutable intentValidator;

    constructor(address configRegistry_, address intentValidator_) {
        if (
            configRegistry_ == address(0) || configRegistry_.code.length == 0
                || intentValidator_ == address(0) || intentValidator_.code.length == 0
        ) {
            revert ZeroAddress();
        }
        configRegistry = IProtocolConfigRegistry(configRegistry_);
        intentValidator = IIntentValidator(intentValidator_);
    }

    function protocolVersion() external pure override returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function pauseCreation() external {
        if (!ICreationPauseAuthority(address(configRegistry)).canPauseCreation(msg.sender)) {
            revert UnauthorizedPauseAuthority(msg.sender);
        }
        _pause();
    }

    function unpauseCreation() external {
        if (!ICreationPauseAuthority(address(configRegistry)).canUnpauseCreation(msg.sender)) {
            revert UnauthorizedPauseAuthority(msg.sender);
        }
        _unpause();
    }

    function createAndEscrow(
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        bytes calldata buyerSignature,
        bytes calldata sellerSignature,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external nonReentrant whenNotPaused returns (bytes32 atomId) {
        (IProtocolConfigRegistry.ModuleConfig memory config, ATPTypes.FeeSnapshot memory fee) =
            _creationContext(intent);
        atomId = intentValidator.validateDirect(
            intent,
            timePolicy,
            assetPolicy,
            resolutionPolicy,
            fee,
            msg.sender,
            buyerSignature,
            sellerSignature,
            buyerRootProof,
            sellerRootProof
        );
        if (consumedIntent[atomId]) revert IntentAlreadyConsumed(atomId);
        _commitCreation(atomId, intent, timePolicy, assetPolicy, resolutionPolicy, fee, config);
    }

    function createAndEscrowWithSession(
        bytes32 sessionId,
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        bytes calldata sellerSignature,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external nonReentrant whenNotPaused returns (bytes32 atomId) {
        (IProtocolConfigRegistry.ModuleConfig memory config, ATPTypes.FeeSnapshot memory fee) =
            _creationContext(intent);
        atomId = intentValidator.validateDelegated(
            intent,
            timePolicy,
            assetPolicy,
            resolutionPolicy,
            fee,
            msg.sender,
            sellerSignature,
            buyerRootProof,
            sellerRootProof
        );
        if (consumedIntent[atomId]) revert IntentAlreadyConsumed(atomId);
        ATPTypes.DelegatedAction memory action = ATPTypes.DelegatedAction({
            configId: intent.configId,
            profileId: intent.profileId,
            settlementToken: intent.settlementToken,
            counterparty: intent.rootSeller,
            objectRef: intent.objectRef,
            assetId: assetPolicy.assetId,
            commercialPolicyHash: intent.commercialPolicyHash,
            assetPolicyHash: intent.assetPolicyHash,
            resolutionPolicyHash: intent.resolutionPolicyHash,
            completionMode: intent.completionMode,
            acceptanceWindow: timePolicy.acceptanceWindow,
            reacceptanceWindow: timePolicy.reacceptanceWindow,
            executionDuration: timePolicy.executionDuration,
            challengeWindow: timePolicy.challengeWindow,
            action: ATPConstants.BUY_CREATE_AND_ESCROW,
            value: intent.grossValue,
            spendValue: intent.grossValue,
            quantity: intent.quantity
        });
        IDelegationManager(config.delegationManager)
            .validateAndConsume(sessionId, intent.rootBuyer, msg.sender, action);
        _commitCreation(atomId, intent, timePolicy, assetPolicy, resolutionPolicy, fee, config);
    }

    function acceptOriginal(bytes32 atomId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.PENDING_ACCEPTANCE);
        _requireBefore(atom.acceptanceDeadline);
        if (msg.sender != atom.rootSeller) revert UnauthorizedRoot(atom.rootSeller, msg.sender);
        _reserveAsset(atomId, atom);
        _activate(atom, atom.timePolicy.executionDuration, atom.timePolicy.challengeWindow);
        emit OriginalTermsAccepted(atomId, msg.sender);
    }

    function acceptOriginalWithSession(bytes32 atomId, bytes32 sessionId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.PENDING_ACCEPTANCE);
        _requireBefore(atom.acceptanceDeadline);
        _consumeDelegation(
            atom,
            sessionId,
            atom.rootSeller,
            ATPConstants.SELL_ACCEPT_ORIGINAL,
            atom.completionMode,
            atom.timePolicy.executionDuration,
            atom.timePolicy.challengeWindow
        );
        _reserveAsset(atomId, atom);
        _activate(atom, atom.timePolicy.executionDuration, atom.timePolicy.challengeWindow);
        emit OriginalTermsAccepted(atomId, msg.sender);
    }

    function proposeRevision(bytes32 atomId, ATPTypes.RevisionTerms calldata terms)
        external
        nonReentrant
    {
        Atom storage atom = _existingAtom(atomId);
        if (msg.sender != atom.rootSeller) revert UnauthorizedRoot(atom.rootSeller, msg.sender);
        _proposeRevision(atomId, atom, terms, msg.sender);
    }

    function proposeRevisionWithSession(
        bytes32 atomId,
        bytes32 sessionId,
        ATPTypes.RevisionTerms calldata terms
    ) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        uint64 delegatedDeadline = _addDuration(block.timestamp, atom.timePolicy.reacceptanceWindow);
        if (terms.proposalDeadline < delegatedDeadline) revert InvalidRevision();
        _consumeDelegation(
            atom,
            sessionId,
            atom.rootSeller,
            ATPConstants.SELL_PROPOSE_REVISION,
            terms.completionMode,
            terms.executionDuration,
            terms.challengeWindow
        );
        _proposeRevision(atomId, atom, terms, msg.sender);
    }

    function acceptRevision(bytes32 atomId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        if (msg.sender != atom.rootBuyer) revert UnauthorizedRoot(atom.rootBuyer, msg.sender);
        _acceptRevision(atomId, atom, msg.sender);
    }

    function acceptRevisionWithSession(bytes32 atomId, bytes32 sessionId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        ATPTypes.RevisionTerms memory terms = atom.pendingRevision;
        _consumeDelegation(
            atom,
            sessionId,
            atom.rootBuyer,
            ATPConstants.BUY_REACCEPT_TERMS,
            terms.completionMode,
            terms.executionDuration,
            terms.challengeWindow
        );
        _acceptRevision(atomId, atom, msg.sender);
    }

    function cancelPending(bytes32 atomId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        if (
            atom.state != ATPTypes.AtomState.PENDING_ACCEPTANCE
                && atom.state != ATPTypes.AtomState.PENDING_REACCEPTANCE
        ) revert InvalidState(atom.state);
        if (atom.state == ATPTypes.AtomState.PENDING_ACCEPTANCE) {
            _requireBefore(atom.acceptanceDeadline);
        } else {
            _requireBefore(atom.reacceptanceDeadline);
        }
        if (msg.sender != atom.rootBuyer && msg.sender != atom.rootSeller) {
            revert UnauthorizedRoot(atom.rootBuyer, msg.sender);
        }
        _finalize(
            atomId,
            atom,
            _refundDecision(atom, ATPTypes.TerminalOutcome.CANCELLED),
            FinalizationRoute.CANCELLED,
            msg.sender
        );
    }

    function confirmCompletion(bytes32 atomId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.ACTIVE);
        _requireBefore(atom.challengeDeadline);
        if (atom.completionMode == ATPTypes.CompletionMode.TIMEOUT_ONLY) {
            revert InvalidIntent();
        }
        if (msg.sender != atom.rootBuyer) revert UnauthorizedRoot(atom.rootBuyer, msg.sender);
        _finalize(
            atomId,
            atom,
            _releaseDecision(atom),
            FinalizationRoute.BUYER_COMPLETION_ROOT,
            msg.sender
        );
    }

    function confirmCompletionWithSession(bytes32 atomId, bytes32 sessionId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.ACTIVE);
        _requireBefore(atom.challengeDeadline);
        if (atom.completionMode != ATPTypes.CompletionMode.ROOT_OR_DELEGATE) {
            revert InvalidIntent();
        }
        _consumeDelegation(
            atom,
            sessionId,
            atom.rootBuyer,
            ATPConstants.BUY_CONFIRM_COMPLETION,
            atom.completionMode,
            atom.timePolicy.executionDuration,
            atom.timePolicy.challengeWindow
        );
        _finalize(
            atomId,
            atom,
            _releaseDecision(atom),
            FinalizationRoute.BUYER_COMPLETION_DELEGATE,
            msg.sender
        );
    }

    function openDispute(bytes32 atomId) external nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.ACTIVE);
        if (atom.resolutionPolicy.openingMode != ATPTypes.DisputeOpeningMode.EITHER_ROOT) {
            revert InvalidIntent();
        }
        if (msg.sender != atom.rootBuyer && msg.sender != atom.rootSeller) {
            revert UnauthorizedRoot(atom.rootBuyer, msg.sender);
        }
        _requireAtOrAfter(atom.executionDeadline);
        _requireBefore(atom.challengeDeadline);

        atom.state = ATPTypes.AtomState.DISPUTED;
        atom.disputeOpened = true;
        atom.openedBy = msg.sender;
        IArbitrationCaseManager(_config(atom.configId).arbitrationCaseManager)
            .openCase(
                atomId,
                atom.configId,
                msg.sender,
                atom.rootBuyer,
                atom.rootSeller,
                atom.resolutionPolicy
            );
        emit DisputeOpened(atomId, msg.sender, atom.resolutionPolicy.openingMode);
    }

    /// @notice Atomically consume an exact 2-of-3 approval and settle a disputed atom.
    /// @dev There is deliberately no consensus finalizer from ACTIVE.
    function finalizeDisputeByConsensus(
        bytes32 atomId,
        IArbitrationCaseManager.ConsensusRoute route,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        IArbitrationCaseManager.SignerSignature calldata first,
        IArbitrationCaseManager.SignerSignature calldata second
    ) external override nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.DISPUTED);

        IProtocolConfigRegistry.ModuleConfig memory config = _config(atom.configId);
        IArbitrationCaseManager manager = IArbitrationCaseManager(config.arbitrationCaseManager);
        // The immutable config-bound ACM checks the exact route and submitter before signatures.
        if (!_isValidDisputeDecision(atomId, atom, decision)) revert InvalidDecision();

        IArbitrationCaseManager.DecisionSource source = manager.consumeConsensusDecision(
            atomId,
            route,
            decision,
            evidenceHash,
            contextHash,
            validUntil,
            first,
            second,
            msg.sender
        );
        FinalizationRoute finalRoute = _finalizationRoute(route, source);

        // No external call is permitted between the manager's CONSUMED write and these Core
        // terminal effects. Any downstream failure rolls both modules back atomically.
        _finalize(atomId, atom, decision, finalRoute, msg.sender);
    }

    function executeTimeout(bytes32 atomId)
        external
        override
        nonReentrant
        returns (bool finalized)
    {
        Atom storage atom = _existingAtom(atomId);
        if (
            atom.state == ATPTypes.AtomState.PENDING_ACCEPTANCE
                || atom.state == ATPTypes.AtomState.PENDING_REACCEPTANCE
        ) {
            _requireAtOrAfter(
                atom.state == ATPTypes.AtomState.PENDING_ACCEPTANCE
                    ? atom.acceptanceDeadline
                    : atom.reacceptanceDeadline
            );
            _finalize(
                atomId,
                atom,
                _refundDecision(atom, ATPTypes.TerminalOutcome.EXPIRED),
                FinalizationRoute.EXPIRED,
                msg.sender
            );
            return true;
        } else if (atom.state == ATPTypes.AtomState.ACTIVE) {
            _requireAtOrAfter(atom.challengeDeadline);
            _finalize(
                atomId, atom, _releaseDecision(atom), FinalizationRoute.ACTIVE_TIMEOUT, msg.sender
            );
            return true;
        } else if (atom.state == ATPTypes.AtomState.DISPUTED) {
            IArbitrationCaseManager manager =
                IArbitrationCaseManager(_config(atom.configId).arbitrationCaseManager);
            manager.advanceCase(atomId);
            return false;
        } else {
            revert UnsupportedTimeoutState(atom.state);
        }
    }

    /// @inheritdoc IAtomCore
    function finalizeDisputeByAward(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        bytes calldata authorityProof
    ) external override nonReentrant {
        Atom storage atom = _existingAtom(atomId);
        _requireState(atom, ATPTypes.AtomState.DISPUTED);
        if (!_isValidDisputeDecision(atomId, atom, decision)) revert InvalidDecision();
        IArbitrationCaseManager.DecisionSource source = IArbitrationCaseManager(
                _config(atom.configId).arbitrationCaseManager
            )
            .consumeAwardDecision(
                atomId, decision, evidenceHash, contextHash, validUntil, authorityProof, msg.sender
            );
        if (source != IArbitrationCaseManager.DecisionSource.ARBITRATION_AWARD) {
            revert InvalidDecisionSource(source);
        }
        // Core and case consumption revert together if any mandatory settlement leg fails.
        _finalize(atomId, atom, decision, FinalizationRoute.DISPUTE_ARBITRATION_AWARD, msg.sender);
    }

    function atomStatus(bytes32 atomId)
        external
        view
        returns (
            ATPTypes.AtomState state,
            ATPTypes.TerminalOutcome outcome,
            bytes32 configId,
            ATPTypes.CompletionMode completionMode
        )
    {
        Atom storage atom = _existingAtom(atomId);
        return (atom.state, atom.terminalOutcome, atom.configId, atom.completionMode);
    }

    /// @inheritdoc IAtomCore
    function isValidResolutionDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision
    ) external view override returns (bool) {
        Atom storage atom = _atoms[atomId];
        return consumedIntent[atomId] && atom.state == ATPTypes.AtomState.DISPUTED
            && _isValidDisputeDecision(atomId, atom, decision);
    }

    function hashSettlementDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        override
        returns (bytes32)
    {
        return _hashDecision(decision);
    }

    function receiptData(bytes32 atomId) external view override returns (ReceiptData memory data) {
        Atom storage atom = _atoms[atomId];
        if (!consumedIntent[atomId]) revert AtomNotFound(atomId);
        data = ReceiptData({
            atomId: atomId,
            configId: atom.configId,
            rootBuyer: atom.rootBuyer,
            rootSeller: atom.rootSeller,
            objectRef: atom.objectRef,
            assetId: atom.assetPolicy.assetId,
            quantity: atom.quantity,
            openingMode: atom.resolutionPolicy.openingMode,
            disputeOpened: atom.disputeOpened,
            openedBy: atom.openedBy,
            route: atom.finalizationRoute,
            finalizedBy: atom.finalizedBy,
            outcome: atom.terminalOutcome,
            sellerShareBps: atom.sellerShareBps,
            decisionHash: atom.decisionHash,
            evidenceHash: bytes32(0),
            resolutionId: atom.resolutionId,
            caseNonce: 0,
            finalizedAt: atom.finalizedAt,
            caseTraceSequence: 0,
            caseTraceRoot: bytes32(0),
            finalized: atom.state == ATPTypes.AtomState.FINALIZED
        });

        if (atom.disputeOpened) {
            (data.evidenceHash, data.caseNonce, data.caseTraceSequence, data.caseTraceRoot) =
                intentValidator.projectDisputeReceipt(
                    IIntentValidator.DisputeReceiptInput({
                        atomId: atomId,
                        configId: atom.configId,
                        rootBuyer: atom.rootBuyer,
                        rootSeller: atom.rootSeller,
                        openedBy: atom.openedBy,
                        route: atom.finalizationRoute,
                        decisionHash: atom.decisionHash,
                        finalizedBy: atom.finalizedBy,
                        finalizedAt: atom.finalizedAt,
                        finalized: data.finalized
                    }),
                    _config(atom.configId).arbitrationCaseManager
                );
        }
    }

    function _creationContext(ATPTypes.AtomIntent calldata intent)
        private
        view
        returns (
            IProtocolConfigRegistry.ModuleConfig memory config,
            ATPTypes.FeeSnapshot memory fee
        )
    {
        if (intent.configId != configRegistry.activeConfigId()) {
            revert ConfigNotActive(intent.configId);
        }
        config = configRegistry.getConfig(intent.configId);
        // Registry only exposes an ACTIVE config as activeConfigId and cannot retire it.
        // Both creation validators bind the actual snapshot hash before any state/budget write.
        fee = ISettlementFeePolicy(config.feePolicy).snapshot(intent.settlementToken);
    }

    function _commitCreation(
        bytes32 atomId,
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        ATPTypes.FeeSnapshot memory fee,
        IProtocolConfigRegistry.ModuleConfig memory config
    ) private {
        consumedIntent[atomId] = true;
        Atom storage atom = _atoms[atomId];
        atom.profileId = intent.profileId;
        atom.rootBuyer = intent.rootBuyer;
        atom.rootSeller = intent.rootSeller;
        atom.objectRef = intent.objectRef;
        atom.quantity = intent.quantity;
        atom.settlementToken = intent.settlementToken;
        atom.grossValue = intent.grossValue;
        atom.commercialPolicyHash = intent.commercialPolicyHash;
        atom.configId = intent.configId;
        atom.completionMode = intent.completionMode;
        atom.timePolicy = timePolicy;
        atom.assetPolicy = assetPolicy;
        atom.resolutionPolicy = resolutionPolicy;
        atom.feeSnapshot = fee;

        if (intent.acceptanceMode == ATPTypes.AcceptanceMode.SELLER) {
            atom.state = ATPTypes.AtomState.PENDING_ACCEPTANCE;
            atom.acceptanceDeadline = _addDuration(block.timestamp, timePolicy.acceptanceWindow);
        } else {
            atom.state = ATPTypes.AtomState.ACTIVE;
            _setActiveDeadlines(atom, timePolicy.executionDuration, timePolicy.challengeWindow);
        }

        activeAtomsForConfig[intent.configId] += 1;

        if (intent.acceptanceMode == ATPTypes.AcceptanceMode.NONE) {
            _reserveAsset(atomId, atom);
        }
        IEscrowVault(config.escrowVault)
            .deposit(
                atomId,
                intent.configId,
                config.settlementEngine,
                intent.settlementToken,
                intent.rootBuyer,
                intent.payer,
                intent.refundBeneficiary,
                intent.grossValue
            );

        emit AtomCreated(
            atomId,
            intent.configId,
            intent.profileId,
            intent.rootBuyer,
            intent.rootSeller,
            intent.payer,
            intent.settlementToken,
            intent.grossValue,
            atom.state
        );
        emit AtomPolicySnapshot(
            atomId,
            intent.objectRef,
            intent.quantity,
            intent.timePolicyHash,
            intent.assetPolicyHash,
            intent.resolutionPolicyHash,
            intent.expectedFeePolicyHash,
            intent.commercialPolicyHash
        );
    }

    function _proposeRevision(
        bytes32 atomId,
        Atom storage atom,
        ATPTypes.RevisionTerms calldata terms,
        address actor
    ) private {
        _requireState(atom, ATPTypes.AtomState.PENDING_ACCEPTANCE);
        _requireBefore(atom.acceptanceDeadline);
        if (terms.challengeWindow == 0 || block.timestamp >= terms.proposalDeadline) {
            revert InvalidRevision();
        }

        uint64 policyDeadline = _addDuration(block.timestamp, atom.timePolicy.reacceptanceWindow);
        atom.reacceptanceDeadline =
            policyDeadline < terms.proposalDeadline ? policyDeadline : terms.proposalDeadline;
        atom.pendingRevision = terms;
        atom.pendingRevisionHash = ATPHashing.hashRevisionTerms(terms);
        atom.state = ATPTypes.AtomState.PENDING_REACCEPTANCE;
        emit RevisionProposed(atomId, atom.pendingRevisionHash, actor, atom.reacceptanceDeadline);
    }

    function _acceptRevision(bytes32 atomId, Atom storage atom, address actor) private {
        _requireState(atom, ATPTypes.AtomState.PENDING_REACCEPTANCE);
        _requireBefore(atom.reacceptanceDeadline);
        ATPTypes.RevisionTerms memory terms = atom.pendingRevision;
        bytes32 revisionHash = atom.pendingRevisionHash;
        atom.completionMode = terms.completionMode;
        atom.timePolicy.executionDuration = terms.executionDuration;
        atom.timePolicy.challengeWindow = terms.challengeWindow;
        delete atom.pendingRevision;
        atom.pendingRevisionHash = bytes32(0);
        _reserveAsset(atomId, atom);
        _activate(atom, terms.executionDuration, terms.challengeWindow);
        emit RevisionAccepted(atomId, revisionHash, actor);
    }

    function _activate(Atom storage atom, uint64 executionDuration, uint64 challengeWindow)
        private
    {
        atom.state = ATPTypes.AtomState.ACTIVE;
        _setActiveDeadlines(atom, executionDuration, challengeWindow);
    }

    function _setActiveDeadlines(
        Atom storage atom,
        uint64 executionDuration,
        uint64 challengeWindow
    ) private {
        atom.executionDeadline = _addDuration(block.timestamp, executionDuration);
        atom.challengeDeadline = _addDuration(atom.executionDeadline, challengeWindow);
        if (atom.resolutionPolicy.openingMode == ATPTypes.DisputeOpeningMode.EITHER_ROOT) {
            // Prove at activation that every otherwise-valid opening timestamp can derive its
            // snapshotted negotiation and award-preparation deadlines without uint64 overflow.
            _addDuration(
                _addDuration(atom.challengeDeadline, atom.resolutionPolicy.negotiationWindow),
                ATPConstants.FILING_WINDOW
            );
        }
    }

    function _consumeDelegation(
        Atom storage atom,
        bytes32 sessionId,
        address expectedRoot,
        uint256 actionId,
        ATPTypes.CompletionMode completionMode,
        uint64 executionDuration,
        uint64 challengeWindow
    ) private {
        ATPTypes.DelegatedAction memory action = ATPTypes.DelegatedAction({
            configId: atom.configId,
            profileId: atom.profileId,
            settlementToken: atom.settlementToken,
            counterparty: expectedRoot == atom.rootBuyer ? atom.rootSeller : atom.rootBuyer,
            objectRef: atom.objectRef,
            assetId: atom.assetPolicy.assetId,
            commercialPolicyHash: atom.commercialPolicyHash,
            assetPolicyHash: ATPHashing.hashAssetPolicy(atom.assetPolicy),
            resolutionPolicyHash: ATPHashing.hashResolutionPolicy(atom.resolutionPolicy),
            completionMode: completionMode,
            acceptanceWindow: atom.timePolicy.acceptanceWindow,
            reacceptanceWindow: atom.timePolicy.reacceptanceWindow,
            executionDuration: executionDuration,
            challengeWindow: challengeWindow,
            action: actionId,
            value: atom.grossValue,
            spendValue: 0,
            quantity: atom.quantity
        });
        IDelegationManager(_config(atom.configId).delegationManager)
            .validateAndConsume(sessionId, expectedRoot, msg.sender, action);
    }

    /// @dev Every automatic or adjudicated decision is canonical or preflighted before this call.
    ///      All Core-local terminal effects precede downstream settlement interactions.
    function _finalize(
        bytes32 atomId,
        Atom storage atom,
        ATPTypes.SettlementDecision memory decision,
        FinalizationRoute route,
        address finalizer
    ) private {
        if (route == FinalizationRoute.NONE || finalizer == address(0)) {
            revert InvalidDecision();
        }

        atom.state = ATPTypes.AtomState.FINALIZED;
        atom.terminalOutcome = decision.outcome;
        atom.finalizationRoute = route;
        atom.finalizedBy = finalizer;
        atom.decisionHash = _hashDecision(decision);
        atom.resolutionId = decision.resolutionId;
        atom.sellerShareBps = decision.sellerShareBps;
        atom.finalizedAt = _timestamp64();
        activeAtomsForConfig[atom.configId] -= 1;

        ATPTypes.SettlementResult memory result = ISettlementEngine(
                _config(atom.configId).settlementEngine
            )
            .settle(
                atom.configId,
                atomId,
                atom.rootBuyer,
                atom.rootSeller,
                atom.feeSnapshot,
                decision,
                atom.finalizationRoute
            );
        emit AtomFinalized(
            atomId,
            decision.outcome,
            decision.resolutionId,
            route,
            finalizer,
            atom.decisionHash,
            result.buyerOut,
            result.sellerOut,
            result.companyFee,
            result.ecosystemFee,
            result.heldDisputeFee
        );
    }

    function _releaseDecision(Atom storage atom)
        private
        view
        returns (ATPTypes.SettlementDecision memory decision)
    {
        decision.outcome = ATPTypes.TerminalOutcome.RELEASE;
        decision.sellerShareBps = ATPTypes.BPS_DENOMINATOR;
        decision.resolutionId = keccak256("ATP_RELEASE");
        _applyDisposition(decision, atom.assetPolicy.releaseDisposition, atom.quantity);
    }

    function _refundDecision(Atom storage atom, ATPTypes.TerminalOutcome outcome)
        private
        view
        returns (ATPTypes.SettlementDecision memory decision)
    {
        decision.outcome = outcome;
        decision.sellerShareBps = 0;
        decision.resolutionId = outcome == ATPTypes.TerminalOutcome.CANCELLED
            ? keccak256("ATP_CANCELLED")
            : keccak256("ATP_EXPIRED");
        if (atom.assetReserved) decision.unlockedToSeller = atom.quantity;
    }

    function _applyDisposition(
        ATPTypes.SettlementDecision memory decision,
        ATPTypes.AssetDisposition disposition,
        uint256 quantity
    ) private pure {
        if (quantity == 0) return;
        if (disposition == ATPTypes.AssetDisposition.ENTITLE_BUYER) {
            decision.entitledToBuyer = quantity;
        } else if (disposition == ATPTypes.AssetDisposition.CONSUME_BUYER) {
            decision.consumedForBuyer = quantity;
        } else if (disposition == ATPTypes.AssetDisposition.UNLOCK_SELLER) {
            decision.unlockedToSeller = quantity;
        } else if (disposition == ATPTypes.AssetDisposition.BURN) {
            decision.burned = quantity;
        } else {
            revert InvalidDecision();
        }
    }

    function _isValidDecision(
        bytes32 atomId,
        Atom storage atom,
        ATPTypes.SettlementDecision memory decision
    ) private view returns (bool) {
        return ISettlementEngine(_config(atom.configId).settlementEngine)
            .isValidDecision(atomId, decision);
    }

    function _isValidDisputeDecision(
        bytes32 atomId,
        Atom storage atom,
        ATPTypes.SettlementDecision memory decision
    ) private view returns (bool) {
        ATPTypes.TerminalOutcome outcome = decision.outcome;
        // RELEASE, REFUND and SPLIT occupy the contiguous v2.3 ordinals 1..3.
        if (outcome < ATPTypes.TerminalOutcome.RELEASE || outcome > ATPTypes.TerminalOutcome.SPLIT)
        {
            return false;
        }
        return _isValidDecision(atomId, atom, decision);
    }

    function _finalizationRoute(
        IArbitrationCaseManager.ConsensusRoute route,
        IArbitrationCaseManager.DecisionSource source
    ) private pure returns (FinalizationRoute result) {
        // The v2.3 ABI assigns the same ordinals (1..3) to routes and decision sources.
        // Validate the bijection before translating to the contiguous final-route ordinals.
        if (route == IArbitrationCaseManager.ConsensusRoute.UNSET || uint8(route) != uint8(source))
        {
            revert InvalidDecisionSource(source);
        }
        // Valid route is 1..3 and EXPIRED is 5, so addition is bounded by 8.
        unchecked {
            return FinalizationRoute(uint8(FinalizationRoute.EXPIRED) + uint8(route));
        }
    }

    function _hashDecision(ATPTypes.SettlementDecision memory decision)
        private
        pure
        returns (bytes32)
    {
        // SettlementDecision is entirely static: tuple encoding is the same seven ABI words
        // as spelling out every field. Reuse the struct encoder to keep Core within EIP-170.
        return keccak256(abi.encode(SETTLEMENT_DECISION_TYPEHASH, decision));
    }

    function _reserveAsset(bytes32 atomId, Atom storage atom) private {
        if (atom.quantity == 0 || atom.assetReserved) return;
        IProtocolConfigRegistry.ModuleConfig memory config = _config(atom.configId);
        IAssetRegistry(config.assetRegistry)
            .reserve(
                atom.configId,
                atomId,
                atom.assetPolicy.assetId,
                config.settlementEngine,
                atom.rootSeller,
                atom.quantity
            );
        atom.assetReserved = true;
    }

    function _config(bytes32 configId)
        private
        view
        returns (IProtocolConfigRegistry.ModuleConfig memory)
    {
        return configRegistry.getConfig(configId);
    }

    function _existingAtom(bytes32 atomId) private view returns (Atom storage atom) {
        atom = _atoms[atomId];
        if (!consumedIntent[atomId]) revert AtomNotFound(atomId);
    }

    function _requireState(Atom storage atom, ATPTypes.AtomState expected) private view {
        if (atom.state != expected) revert InvalidState(atom.state);
    }

    function _requireBefore(uint64 deadline) private view {
        if (block.timestamp >= deadline) revert DeadlinePassed(deadline);
    }

    function _requireAtOrAfter(uint64 deadline) private view {
        if (block.timestamp < deadline) revert DeadlineNotReached(deadline);
    }

    function _addDuration(uint256 start, uint64 duration) private pure returns (uint64 result) {
        uint256 end = start + duration;
        if (end > type(uint64).max) revert DurationOverflow();
        // Safe after the explicit upper-bound check above.
        // forge-lint: disable-next-line(unsafe-typecast)
        result = uint64(end);
    }

    function _timestamp64() private view returns (uint64 result) {
        return _addDuration(block.timestamp, 0);
    }
}
