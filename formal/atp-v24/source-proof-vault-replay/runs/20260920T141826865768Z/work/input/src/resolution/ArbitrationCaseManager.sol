// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { EIP712 } from "openzeppelin-contracts/utils/cryptography/EIP712.sol";
import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";
import { ReentrancyGuard } from "openzeppelin-contracts/utils/ReentrancyGuard.sol";

import { IArbitrationCaseManager } from "../interfaces/IArbitrationCaseManager.sol";
import { IArbitrationAwardAuthority } from "../interfaces/IArbitrationAwardAuthority.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPHashing } from "../libraries/ATPHashing.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice ATP v2.4 R-A dispute procedure, consensus and independent award evidence registry.
/// @dev This contract deliberately has no token, Vault, AssetRegistry, fee or settlement API.
///      Its only economic transitions are AtomCore-only atomic decision consumptions.
contract ArbitrationCaseManager is
    EIP712,
    ReentrancyGuard,
    IProtocolModule,
    IArbitrationCaseManager
{
    uint64 public constant FILING_WINDOW = ATPConstants.FILING_WINDOW;

    bytes32 public constant ROOT_ELIGIBILITY_TYPEHASH = keccak256(
        "RootEligibility(address atomCore,bytes32 atomId,bytes32 configId,bytes32 intentHash,address rootBuyer,address rootSeller,uint64 validUntil)"
    );
    bytes32 public constant AUTHORITY_PROFILE_TYPEHASH = keccak256(
        "AuthorityProfile(address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)"
    );
    bytes32 public constant AUTHORITY_SET_TYPEHASH = keccak256(
        "AuthoritySet(address rootBuyer,address rootSeller,address sineraApprovalAuthority,address sineraExecutionAuthority,address caseAuthority,address awardAuthority,bytes32 awardCommitteeHash)"
    );
    bytes32 public constant DISPUTE_CONSENSUS_APPROVAL_TYPEHASH = keccak256(
        "DisputeConsensusApproval(bytes32 atomId,bytes32 configId,uint64 caseNonce,bytes32 caseGenesisHash,uint8 route,bytes32 decisionHash,bytes32 authoritySetHash,bytes32 resolutionPolicyHash,bytes32 evidenceHash,bytes32 contextHash,uint64 validUntil)"
    );
    bytes32 public constant AWARD_COMMITTEE_TYPEHASH = keccak256(
        "ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)"
    );
    bytes32 public constant DISPUTE_AWARD_TYPEHASH = keccak256(
        "DisputeAward(address atomCore,bytes32 atomId,bytes32 configId,uint64 caseNonce,bytes32 caseGenesisHash,bytes32 decisionHash,bytes32 authorityProfileHash,bytes32 authoritySetHash,bytes32 resolutionPolicyHash,bytes32 evidenceHash,bytes32 contextHash,uint64 validUntil)"
    );

    bytes32 public constant CASE_TRACE_DOMAIN = keccak256("ATP_CASE_TRACE_V2_4");
    bytes32 public constant CASE_TRACE_STEP_TYPEHASH = keccak256(
        "CaseTraceStep(bytes32 previous,uint64 sequence,uint8 eventKind,bytes32 payloadHash)"
    );
    bytes32 public constant CASE_OPENED_TRACE_TYPEHASH = keccak256(
        "CaseOpenedTrace(bytes32 configId,address openedBy,bytes32 policyHash,bytes32 authoritySetHash,uint64 openedAt,uint64 negotiationDeadline)"
    );
    bytes32 public constant CASE_PHASE_TRACE_TYPEHASH =
        keccak256("CasePhaseTrace(uint8 fromPhase,uint8 toPhase,uint64 transitionAt)");
    bytes32 public constant FILING_TRACE_TYPEHASH =
        keccak256("FilingTrace(address filer,bytes32 filingHash)");
    bytes32 public constant FILING_ATTESTED_TRACE_TYPEHASH = keccak256(
        "FilingAttestedTrace(address caseAuthority,bytes32 filingHash,bytes32 proceedingHash)"
    );
    bytes32 public constant CONSENSUS_CONSUMED_TRACE_TYPEHASH = keccak256(
        "ConsensusConsumedTrace(uint8 source,bytes32 decisionHash,bytes32 evidenceHash,bytes32 contextHash,address firstSigner,address secondSigner,address submitter,uint64 consumedAt)"
    );
    bytes32 public constant AWARD_CONSUMED_TRACE_TYPEHASH = keccak256(
        "AwardConsumedTrace(uint8 source,bytes32 decisionHash,bytes32 evidenceHash,bytes32 contextHash,address awardAuthority,bytes32 authorityProofHash,address submitter,uint64 consumedAt)"
    );

    struct CaseData {
        bytes32 configId;
        bytes32 resolutionPolicyHash;
        bytes32 authoritySetHash;
        bytes32 caseGenesisHash;
        bytes32 arbitrationAgreementHash;
        uint64 caseNonce;
        CasePhase phase;
        DecisionSource source;
        address openedBy;
        address rootBuyer;
        address rootSeller;
        uint64 openedAt;
        uint64 negotiationDeadline;
        uint64 awardEligibleAt;
        bytes32 buyerFilingHash;
        bytes32 sellerFilingHash;
        bytes32 proceedingHash;
        bytes32 decisionHash;
        bytes32 evidenceHash;
        bytes32 contextHash;
        address firstSigner;
        address secondSigner;
        address submitter;
        uint64 consumedAt;
        uint64 traceSequence;
        bytes32 caseTraceRoot;
        bytes32 awardProofHash;
    }

    error ZeroAddress();
    error ContractRequired(address actor);
    error InvalidAuthorityProfile();
    error InvalidAwardCommittee();
    error InvalidAtomId();
    error UnauthorizedAtomCore(address caller);
    error CaseAlreadyOpened(bytes32 atomId);
    error CaseNotOpened(bytes32 atomId);
    error InvalidOpenedBy(address openedBy);
    error InvalidResolutionPolicy();
    error InvalidAuthoritySet();
    error InvalidCasePhase(bytes32 atomId, CasePhase phase);
    error NoTransitionAvailable(bytes32 atomId, CasePhase phase);
    error DurationOverflow();
    error InvalidHash();
    error UnauthorizedFiler(address caller);
    error FilingAlreadySubmitted(address root);
    error UnauthorizedCaseAuthority(address caller);
    error UnknownFiling(bytes32 filingHash);
    error FilingAlreadyAttested(bytes32 proceedingHash);
    error InvalidConsensusRoute(ConsensusRoute route);
    error ConsensusRouteClosed(ConsensusRoute route, uint64 negotiationDeadline);
    error AwardNotEligible(uint64 awardEligibleAt);
    error UnauthorizedSubmitter(address submitter);
    error InvalidDecision();
    error InvalidSigner(address signer);
    error DuplicateSigner(address signer);
    error InvalidCoalition();
    error InvalidSignature(address signer);
    error InvalidRootEligibilityProof(address root);
    error SignatureExpired(uint64 validUntil);
    error TraceSequenceOverflow();

    event CaseOpened(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        address indexed openedBy,
        address rootBuyer,
        address rootSeller,
        bytes32 resolutionPolicyHash,
        bytes32 authorityProfileHash,
        bytes32 authoritySetHash,
        uint64 caseNonce,
        uint64 openedAt,
        uint64 negotiationDeadline,
        bytes32 caseGenesisHash
    );
    event CasePhaseChanged(
        bytes32 indexed atomId, CasePhase indexed previousPhase, CasePhase indexed nextPhase
    );
    event FilingNoticeSubmitted(
        bytes32 indexed atomId, address indexed root, bytes32 indexed filingHash
    );
    event FilingAttested(
        bytes32 indexed atomId,
        bytes32 indexed filingHash,
        bytes32 indexed proceedingHash,
        address caseAuthority
    );
    event ConsensusDecisionConsumed(
        bytes32 indexed atomId,
        DecisionSource indexed source,
        bytes32 indexed decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        address firstSigner,
        address secondSigner,
        address submitter,
        uint64 consumedAt
    );
    event CaseTraceCommitted(
        bytes32 indexed atomId,
        uint64 indexed sequence,
        CaseTraceKind indexed eventKind,
        bytes32 payloadHash,
        bytes32 caseTraceRoot
    );
    event AwardDecisionConsumed(
        bytes32 indexed atomId,
        address indexed awardAuthority,
        bytes32 indexed decisionHash,
        bytes32 authorityProofHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        address submitter,
        uint64 consumedAt
    );

    address public immutable override atomCore;
    address public immutable override sineraApprovalAuthority;
    address public immutable override sineraExecutionAuthority;
    address public immutable override caseAuthority;
    address public immutable override awardAuthority;
    bytes32 public immutable override awardCommitteeHash;
    bytes32 public immutable override authorityProfileHash;

    mapping(bytes32 atomId => CaseData data) private _cases;

    modifier onlyAtomCore() {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        _;
    }

    constructor(
        address atomCore_,
        address sineraApprovalAuthority_,
        address sineraExecutionAuthority_,
        address caseAuthority_,
        address awardAuthority_
    ) EIP712(ATPConstants.EIP712_NAME, ATPConstants.EIP712_VERSION) {
        if (
            atomCore_ == address(0) || sineraApprovalAuthority_ == address(0)
                || sineraExecutionAuthority_ == address(0) || caseAuthority_ == address(0)
                || awardAuthority_ == address(0)
        ) revert ZeroAddress();
        if (atomCore_.code.length == 0) revert ContractRequired(atomCore_);
        if (sineraApprovalAuthority_.code.length == 0) {
            revert ContractRequired(sineraApprovalAuthority_);
        }
        if (sineraExecutionAuthority_.code.length == 0) {
            revert ContractRequired(sineraExecutionAuthority_);
        }
        if (caseAuthority_.code.length == 0) revert ContractRequired(caseAuthority_);
        if (awardAuthority_.code.length == 0) revert ContractRequired(awardAuthority_);
        if (
            sineraApprovalAuthority_ == sineraExecutionAuthority_
                || sineraApprovalAuthority_ == caseAuthority_
                || sineraExecutionAuthority_ == caseAuthority_
                || awardAuthority_ == sineraApprovalAuthority_
                || awardAuthority_ == sineraExecutionAuthority_ || awardAuthority_ == caseAuthority_
        ) revert InvalidAuthorityProfile();

        atomCore = atomCore_;
        sineraApprovalAuthority = sineraApprovalAuthority_;
        sineraExecutionAuthority = sineraExecutionAuthority_;
        caseAuthority = caseAuthority_;
        awardAuthority = awardAuthority_;
        bytes32 committeeHash = _validateAwardCommittee(awardAuthority_);
        awardCommitteeHash = committeeHash;
        authorityProfileHash = ATPHashing.hashAuthorityProfile(
            ATPTypes.AuthorityProfile({
                sineraApprovalAuthority: sineraApprovalAuthority_,
                sineraExecutionAuthority: sineraExecutionAuthority_,
                caseAuthority: caseAuthority_,
                awardAuthority: awardAuthority_,
                awardCommitteeHash: committeeHash
            })
        );
    }

    function protocolVersion() external pure override returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function openCase(
        bytes32 atomId,
        bytes32 configId,
        address openedBy,
        address rootBuyer,
        address rootSeller,
        ATPTypes.ResolutionPolicy calldata policy
    ) external override onlyAtomCore nonReentrant {
        if (atomId == bytes32(0) || configId == bytes32(0)) revert InvalidAtomId();
        if (_cases[atomId].phase != CasePhase.NONE) revert CaseAlreadyOpened(atomId);
        if (openedBy != rootBuyer && openedBy != rootSeller) revert InvalidOpenedBy(openedBy);
        _validatePolicy(policy);
        _validateActorSet(rootBuyer, rootSeller);

        uint64 openedAt = _timestamp();
        uint64 negotiationDeadline = _addDuration(openedAt, policy.negotiationWindow);
        uint64 awardEligibleAt = _addDuration(negotiationDeadline, FILING_WINDOW);
        bytes32 resolutionPolicyHash = ATPHashing.hashResolutionPolicy(policy);
        bytes32 authoritySetHash = _authoritySetHash(rootBuyer, rootSeller);

        CaseData storage case_ = _cases[atomId];
        case_.configId = configId;
        case_.resolutionPolicyHash = resolutionPolicyHash;
        case_.authoritySetHash = authoritySetHash;
        case_.arbitrationAgreementHash = policy.arbitrationAgreementHash;
        case_.caseNonce = 1;
        case_.phase = CasePhase.NEGOTIATION;
        case_.openedBy = openedBy;
        case_.rootBuyer = rootBuyer;
        case_.rootSeller = rootSeller;
        case_.openedAt = openedAt;
        case_.negotiationDeadline = negotiationDeadline;
        case_.awardEligibleAt = awardEligibleAt;
        case_.caseTraceRoot = keccak256(
            abi.encode(CASE_TRACE_DOMAIN, block.chainid, address(this), atomId, uint64(1))
        );

        bytes32 payloadHash = keccak256(
            abi.encode(
                CASE_OPENED_TRACE_TYPEHASH,
                configId,
                openedBy,
                resolutionPolicyHash,
                authoritySetHash,
                openedAt,
                negotiationDeadline
            )
        );
        _appendTrace(atomId, case_, CaseTraceKind.CASE_OPENED, payloadHash);
        case_.caseGenesisHash = case_.caseTraceRoot;

        emit CaseOpened(
            atomId,
            configId,
            openedBy,
            rootBuyer,
            rootSeller,
            resolutionPolicyHash,
            authorityProfileHash,
            authoritySetHash,
            1,
            openedAt,
            negotiationDeadline,
            case_.caseGenesisHash
        );
    }

    function advanceCase(bytes32 atomId)
        external
        override
        nonReentrant
        returns (CasePhase resultingPhase)
    {
        CaseData storage case_ = _openCase(atomId);
        if (case_.phase != CasePhase.NEGOTIATION) {
            revert NoTransitionAvailable(atomId, case_.phase);
        }
        if (block.timestamp < case_.negotiationDeadline) {
            revert NoTransitionAvailable(atomId, case_.phase);
        }

        _advanceToArbitration(atomId, case_);
        return CasePhase.ARBITRATION;
    }

    function _advanceToArbitration(bytes32 atomId, CaseData storage case_) private {
        uint64 transitionAt = _timestamp();
        CasePhase previousPhase = case_.phase;
        case_.phase = CasePhase.ARBITRATION;
        bytes32 payloadHash = keccak256(
            abi.encode(
                CASE_PHASE_TRACE_TYPEHASH,
                uint8(previousPhase),
                uint8(CasePhase.ARBITRATION),
                transitionAt
            )
        );
        _appendTrace(atomId, case_, CaseTraceKind.NEGOTIATION_EXPIRED, payloadHash);
        emit CasePhaseChanged(atomId, previousPhase, CasePhase.ARBITRATION);
    }

    function submitFilingNotice(bytes32 atomId, bytes32 filingHash) external override nonReentrant {
        CaseData storage case_ = _openCase(atomId);
        if (case_.phase != CasePhase.ARBITRATION) revert InvalidCasePhase(atomId, case_.phase);
        if (filingHash == bytes32(0)) revert InvalidHash();

        CaseTraceKind traceKind;
        if (msg.sender == case_.rootBuyer) {
            if (case_.buyerFilingHash != bytes32(0)) revert FilingAlreadySubmitted(msg.sender);
            case_.buyerFilingHash = filingHash;
            traceKind = CaseTraceKind.BUYER_FILING_RECORDED;
        } else if (msg.sender == case_.rootSeller) {
            if (case_.sellerFilingHash != bytes32(0)) revert FilingAlreadySubmitted(msg.sender);
            case_.sellerFilingHash = filingHash;
            traceKind = CaseTraceKind.SELLER_FILING_RECORDED;
        } else {
            revert UnauthorizedFiler(msg.sender);
        }

        bytes32 payloadHash = keccak256(abi.encode(FILING_TRACE_TYPEHASH, msg.sender, filingHash));
        _appendTrace(atomId, case_, traceKind, payloadHash);
        emit FilingNoticeSubmitted(atomId, msg.sender, filingHash);
    }

    function attestFiling(bytes32 atomId, bytes32 filingHash, bytes32 proceedingHash)
        external
        override
        nonReentrant
    {
        if (msg.sender != caseAuthority) revert UnauthorizedCaseAuthority(msg.sender);
        CaseData storage case_ = _openCase(atomId);
        if (case_.phase != CasePhase.ARBITRATION) revert InvalidCasePhase(atomId, case_.phase);
        if (filingHash == bytes32(0) || proceedingHash == bytes32(0)) revert InvalidHash();
        if (case_.proceedingHash != bytes32(0)) {
            revert FilingAlreadyAttested(case_.proceedingHash);
        }
        if (filingHash != case_.buyerFilingHash && filingHash != case_.sellerFilingHash) {
            revert UnknownFiling(filingHash);
        }

        case_.proceedingHash = proceedingHash;
        bytes32 payloadHash = keccak256(
            abi.encode(FILING_ATTESTED_TRACE_TYPEHASH, caseAuthority, filingHash, proceedingHash)
        );
        _appendTrace(atomId, case_, CaseTraceKind.FILING_ATTESTED, payloadHash);

        emit FilingAttested(atomId, filingHash, proceedingHash, caseAuthority);
    }

    function consumeConsensusDecision(
        bytes32 atomId,
        ConsensusRoute route,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        SignerSignature calldata first,
        SignerSignature calldata second,
        address submitter
    ) external override onlyAtomCore nonReentrant returns (DecisionSource source) {
        CaseData storage case_ = _openCase(atomId);
        if (!_isLive(case_.phase)) revert InvalidCasePhase(atomId, case_.phase);

        source = _sourceForRoute(route);
        if (route != ConsensusRoute.BUYER_SELLER && block.timestamp >= case_.negotiationDeadline) {
            revert ConsensusRouteClosed(route, case_.negotiationDeadline);
        }
        if (submitter == address(0)) revert UnauthorizedSubmitter(submitter);
        if (
            (route == ConsensusRoute.SINERA_BUYER || route == ConsensusRoute.SINERA_SELLER)
                && submitter != sineraExecutionAuthority
        ) revert UnauthorizedSubmitter(submitter);
        if (evidenceHash == bytes32(0) || contextHash == bytes32(0)) revert InvalidHash();
        if (block.timestamp >= validUntil) revert SignatureExpired(validUntil);
        _validateDecisionShape(decision);

        bytes32 decisionHash = _hashDecision(decision);
        bytes32 digest = _consensusDigest(
            atomId, case_, route, decisionHash, evidenceHash, contextHash, validUntil
        );
        _validateSignatures(digest, case_, route, first, second);

        (address normalizedFirst, address normalizedSecond) =
            _normalize(first.signer, second.signer);
        uint64 consumedAt = _timestamp();
        CasePhase previousPhase = case_.phase;
        case_.phase = CasePhase.CONSUMED;
        case_.source = source;
        case_.decisionHash = decisionHash;
        case_.evidenceHash = evidenceHash;
        case_.contextHash = contextHash;
        case_.firstSigner = normalizedFirst;
        case_.secondSigner = normalizedSecond;
        case_.submitter = submitter;
        case_.consumedAt = consumedAt;

        bytes32 payloadHash = keccak256(
            abi.encode(
                CONSENSUS_CONSUMED_TRACE_TYPEHASH,
                uint8(source),
                decisionHash,
                evidenceHash,
                contextHash,
                normalizedFirst,
                normalizedSecond,
                submitter,
                consumedAt
            )
        );
        _appendTrace(atomId, case_, CaseTraceKind.CONSENSUS_CONSUMED, payloadHash);

        emit ConsensusDecisionConsumed(
            atomId,
            source,
            decisionHash,
            evidenceHash,
            contextHash,
            normalizedFirst,
            normalizedSecond,
            submitter,
            consumedAt
        );
        emit CasePhaseChanged(atomId, previousPhase, CasePhase.CONSUMED);
    }

    function consumeAwardDecision(
        bytes32 atomId,
        ATPTypes.SettlementDecision calldata decision,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil,
        bytes calldata authorityProof,
        address submitter
    ) external override onlyAtomCore nonReentrant returns (DecisionSource source) {
        CaseData storage case_ = _openCase(atomId);
        if (!_isLive(case_.phase)) revert InvalidCasePhase(atomId, case_.phase);
        if (block.timestamp < case_.awardEligibleAt) {
            revert AwardNotEligible(case_.awardEligibleAt);
        }
        if (submitter == address(0)) revert UnauthorizedSubmitter(submitter);
        if (evidenceHash == bytes32(0) || contextHash == bytes32(0)) revert InvalidHash();
        if (block.timestamp >= validUntil) revert SignatureExpired(validUntil);
        _validateDecisionShape(decision);

        bytes32 decisionHash = _hashDecision(decision);
        bytes32 digest =
            _awardDigest(atomId, case_, decisionHash, evidenceHash, contextHash, validUntil);
        if (!SignatureChecker.isValidERC1271SignatureNow(awardAuthority, digest, authorityProof)) {
            revert InvalidSignature(awardAuthority);
        }

        // Filing, attestation and a separate advance transaction cannot veto an eligible award.
        // Keep the trace explicit when the persisted phase has not caught up with the clock.
        if (case_.phase == CasePhase.NEGOTIATION) _advanceToArbitration(atomId, case_);
        source = DecisionSource.ARBITRATION_AWARD;
        uint64 consumedAt = _timestamp();
        bytes32 proofHash = keccak256(authorityProof);
        case_.phase = CasePhase.CONSUMED;
        case_.source = source;
        case_.decisionHash = decisionHash;
        case_.evidenceHash = evidenceHash;
        case_.contextHash = contextHash;
        case_.submitter = submitter;
        case_.consumedAt = consumedAt;
        case_.awardProofHash = proofHash;

        bytes32 payloadHash = keccak256(
            abi.encode(
                AWARD_CONSUMED_TRACE_TYPEHASH,
                uint8(source),
                decisionHash,
                evidenceHash,
                contextHash,
                awardAuthority,
                proofHash,
                submitter,
                consumedAt
            )
        );
        _appendTrace(atomId, case_, CaseTraceKind.AWARD_CONSUMED, payloadHash);
        emit AwardDecisionConsumed(
            atomId,
            awardAuthority,
            decisionHash,
            proofHash,
            evidenceHash,
            contextHash,
            submitter,
            consumedAt
        );
        emit CasePhaseChanged(atomId, CasePhase.ARBITRATION, CasePhase.CONSUMED);
    }

    /// @dev This view deliberately has no only-Core restriction: IntentValidator calls it
    ///      during admission, ensuring ERC-1271 sees this exact ACM as its immediate caller.
    function validateRootEligibility(
        ATPTypes.AtomIntent calldata intent,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external view override {
        if (block.timestamp >= intent.intentDeadline) {
            revert SignatureExpired(intent.intentDeadline);
        }
        bytes32 digest = hashRootEligibility(intent);
        if (
            intent.rootBuyer.code.length != 0
                && !SignatureChecker.isValidERC1271SignatureNow(
                    intent.rootBuyer, digest, buyerRootProof
                )
        ) revert InvalidRootEligibilityProof(intent.rootBuyer);
        if (
            intent.rootSeller.code.length != 0
                && !SignatureChecker.isValidERC1271SignatureNow(
                    intent.rootSeller, digest, sellerRootProof
                )
        ) revert InvalidRootEligibilityProof(intent.rootSeller);
    }

    function hashRootEligibility(ATPTypes.AtomIntent calldata intent)
        public
        view
        override
        returns (bytes32)
    {
        bytes32 atomId = keccak256(
            abi.encode(
                ATPConstants.ATOM_ID_V1,
                block.chainid,
                atomCore,
                intent.rootBuyer,
                intent.intentSalt
            )
        );
        return _hashTypedDataV4(
            keccak256(
                abi.encode(
                    ROOT_ELIGIBILITY_TYPEHASH,
                    atomCore,
                    atomId,
                    intent.configId,
                    ATPHashing.hashAtomIntent(intent),
                    intent.rootBuyer,
                    intent.rootSeller,
                    intent.intentDeadline
                )
            )
        );
    }

    function phaseOf(bytes32 atomId) external view override returns (CasePhase) {
        return _cases[atomId].phase;
    }

    function caseSummary(bytes32 atomId)
        external
        view
        override
        returns (CaseSummary memory summary)
    {
        CaseData storage case_ = _openCase(atomId);
        summary = CaseSummary({
            atomId: atomId,
            configId: case_.configId,
            resolutionPolicyHash: case_.resolutionPolicyHash,
            authorityProfileHash: authorityProfileHash,
            authoritySetHash: case_.authoritySetHash,
            caseGenesisHash: case_.caseGenesisHash,
            arbitrationAgreementHash: case_.arbitrationAgreementHash,
            caseNonce: case_.caseNonce,
            phase: case_.phase,
            source: case_.source,
            openedBy: case_.openedBy,
            rootBuyer: case_.rootBuyer,
            rootSeller: case_.rootSeller,
            sineraApprovalAuthority: sineraApprovalAuthority,
            sineraExecutionAuthority: sineraExecutionAuthority,
            caseAuthority: caseAuthority,
            openedAt: case_.openedAt,
            negotiationDeadline: case_.negotiationDeadline,
            awardEligibleAt: case_.awardEligibleAt,
            buyerFilingHash: case_.buyerFilingHash,
            sellerFilingHash: case_.sellerFilingHash,
            proceedingHash: case_.proceedingHash,
            decisionHash: case_.decisionHash,
            evidenceHash: case_.evidenceHash,
            contextHash: case_.contextHash,
            firstSigner: case_.firstSigner,
            secondSigner: case_.secondSigner,
            submitter: case_.submitter,
            consumedAt: case_.consumedAt,
            traceSequence: case_.traceSequence,
            caseTraceRoot: case_.caseTraceRoot,
            awardAuthority: awardAuthority,
            awardCommitteeHash: awardCommitteeHash,
            awardProofHash: case_.awardProofHash
        });
    }

    function hashDecision(ATPTypes.SettlementDecision calldata decision)
        external
        pure
        override
        returns (bytes32)
    {
        return _hashDecision(decision);
    }

    function hashConsensusApproval(
        bytes32 atomId,
        ConsensusRoute route,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) external view override returns (bytes32) {
        CaseData storage case_ = _openCase(atomId);
        return _consensusDigest(
            atomId, case_, route, decisionHash, evidenceHash, contextHash, validUntil
        );
    }

    function hashAwardApproval(
        bytes32 atomId,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) external view override returns (bytes32) {
        return _awardDigest(
            atomId, _openCase(atomId), decisionHash, evidenceHash, contextHash, validUntil
        );
    }

    function _validatePolicy(ATPTypes.ResolutionPolicy calldata policy) private view {
        if (
            policy.openingMode != ATPTypes.DisputeOpeningMode.EITHER_ROOT
                || policy.authorityProfileHash != authorityProfileHash
                || policy.arbitrationAgreementHash == bytes32(0) || policy.negotiationWindow == 0
        ) revert InvalidResolutionPolicy();
    }

    function _validateActorSet(address rootBuyer, address rootSeller) private view {
        if (
            rootBuyer == address(0) || rootSeller == address(0) || rootBuyer == rootSeller
                || rootBuyer == sineraApprovalAuthority || rootBuyer == sineraExecutionAuthority
                || rootBuyer == caseAuthority || rootSeller == sineraApprovalAuthority
                || rootSeller == sineraExecutionAuthority || rootSeller == caseAuthority
                || rootBuyer == awardAuthority || rootSeller == awardAuthority
        ) revert InvalidAuthoritySet();
        IArbitrationAwardAuthority authority = IArbitrationAwardAuthority(awardAuthority);
        if (authority.committeeHash() != awardCommitteeHash) revert InvalidAwardCommittee();
        for (uint256 i; i < 3; ++i) {
            address member = authority.memberAt(i);
            if (member == rootBuyer || member == rootSeller) revert InvalidAuthoritySet();
        }
    }

    function _validateAwardCommittee(address authorityAddress) private view returns (bytes32) {
        IArbitrationAwardAuthority authority = IArbitrationAwardAuthority(authorityAddress);
        if (authority.threshold() != 2 || authority.memberCount() != 3) {
            revert InvalidAwardCommittee();
        }
        address first = authority.memberAt(0);
        address second = authority.memberAt(1);
        address third = authority.memberAt(2);
        if (
            first == address(0) || second == address(0) || third == address(0) || first == second
                || first == third || second == third || first == authorityAddress
                || second == authorityAddress || third == authorityAddress
        ) revert InvalidAwardCommittee();
        bytes32 computed =
            keccak256(abi.encode(AWARD_COMMITTEE_TYPEHASH, first, second, third, uint256(2)));
        if (authority.committeeHash() != computed) revert InvalidAwardCommittee();
        return computed;
    }

    function _sourceForRoute(ConsensusRoute route) private pure returns (DecisionSource source) {
        if (route == ConsensusRoute.BUYER_SELLER) return DecisionSource.BUYER_SELLER;
        if (route == ConsensusRoute.SINERA_BUYER) return DecisionSource.SINERA_BUYER;
        if (route == ConsensusRoute.SINERA_SELLER) return DecisionSource.SINERA_SELLER;
        revert InvalidConsensusRoute(route);
    }

    function _validateDecisionShape(ATPTypes.SettlementDecision calldata decision) private pure {
        if (decision.resolutionId == bytes32(0)) revert InvalidDecision();
        if (decision.outcome == ATPTypes.TerminalOutcome.RELEASE) {
            if (decision.sellerShareBps != 10_000) revert InvalidDecision();
        } else if (decision.outcome == ATPTypes.TerminalOutcome.REFUND) {
            if (decision.sellerShareBps != 0) revert InvalidDecision();
        } else if (decision.outcome == ATPTypes.TerminalOutcome.SPLIT) {
            if (decision.sellerShareBps == 0 || decision.sellerShareBps >= 10_000) {
                revert InvalidDecision();
            }
        } else {
            revert InvalidDecision();
        }
    }

    function _validateSignatures(
        bytes32 digest,
        CaseData storage case_,
        ConsensusRoute route,
        SignerSignature calldata first,
        SignerSignature calldata second
    ) private view {
        if (first.signer == address(0)) {
            revert InvalidSigner(first.signer);
        }
        if (second.signer == address(0)) revert InvalidSigner(second.signer);
        if (first.signer == second.signer) revert DuplicateSigner(first.signer);

        (address requiredFirst, address requiredSecond) = _requiredSigners(case_, route);
        bool exactSet = (first.signer == requiredFirst && second.signer == requiredSecond)
            || (first.signer == requiredSecond && second.signer == requiredFirst);
        if (!exactSet) revert InvalidCoalition();

        if (!SignatureChecker.isValidSignatureNow(first.signer, digest, first.signature)) {
            revert InvalidSignature(first.signer);
        }
        if (!SignatureChecker.isValidSignatureNow(second.signer, digest, second.signature)) {
            revert InvalidSignature(second.signer);
        }
    }

    function _requiredSigners(CaseData storage case_, ConsensusRoute route)
        private
        view
        returns (address first, address second)
    {
        if (route == ConsensusRoute.BUYER_SELLER) return (case_.rootBuyer, case_.rootSeller);
        if (route == ConsensusRoute.SINERA_BUYER) {
            return (sineraApprovalAuthority, case_.rootBuyer);
        }
        if (route == ConsensusRoute.SINERA_SELLER) {
            return (sineraApprovalAuthority, case_.rootSeller);
        }
        revert InvalidConsensusRoute(route);
    }

    function _consensusDigest(
        bytes32 atomId,
        CaseData storage case_,
        ConsensusRoute route,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) private view returns (bytes32) {
        return _hashTypedDataV4(
            keccak256(
                abi.encode(
                    DISPUTE_CONSENSUS_APPROVAL_TYPEHASH,
                    atomId,
                    case_.configId,
                    case_.caseNonce,
                    case_.caseGenesisHash,
                    uint8(route),
                    decisionHash,
                    case_.authoritySetHash,
                    case_.resolutionPolicyHash,
                    evidenceHash,
                    contextHash,
                    validUntil
                )
            )
        );
    }

    function _authoritySetHash(address rootBuyer, address rootSeller)
        private
        view
        returns (bytes32)
    {
        return ATPHashing.hashAuthoritySet(
            ATPTypes.AuthoritySet({
                rootBuyer: rootBuyer,
                rootSeller: rootSeller,
                sineraApprovalAuthority: sineraApprovalAuthority,
                sineraExecutionAuthority: sineraExecutionAuthority,
                caseAuthority: caseAuthority,
                awardAuthority: awardAuthority,
                awardCommitteeHash: awardCommitteeHash
            })
        );
    }

    function _awardDigest(
        bytes32 atomId,
        CaseData storage case_,
        bytes32 decisionHash,
        bytes32 evidenceHash,
        bytes32 contextHash,
        uint64 validUntil
    ) private view returns (bytes32) {
        return _hashTypedDataV4(
            keccak256(
                abi.encode(
                    DISPUTE_AWARD_TYPEHASH,
                    atomCore,
                    atomId,
                    case_.configId,
                    case_.caseNonce,
                    case_.caseGenesisHash,
                    decisionHash,
                    authorityProfileHash,
                    case_.authoritySetHash,
                    case_.resolutionPolicyHash,
                    evidenceHash,
                    contextHash,
                    validUntil
                )
            )
        );
    }

    function _hashDecision(ATPTypes.SettlementDecision calldata decision)
        private
        pure
        returns (bytes32)
    {
        return ATPHashing.hashSettlementDecision(decision);
    }

    function _appendTrace(
        bytes32 atomId,
        CaseData storage case_,
        CaseTraceKind eventKind,
        bytes32 payloadHash
    ) private {
        if (case_.traceSequence == type(uint64).max) {
            revert TraceSequenceOverflow();
        }
        uint64 sequence = case_.traceSequence + 1;
        bytes32 nextRoot = keccak256(
            abi.encode(
                CASE_TRACE_STEP_TYPEHASH,
                case_.caseTraceRoot,
                sequence,
                uint8(eventKind),
                payloadHash
            )
        );
        case_.traceSequence = sequence;
        case_.caseTraceRoot = nextRoot;
        emit CaseTraceCommitted(atomId, sequence, eventKind, payloadHash, nextRoot);
    }

    function _openCase(bytes32 atomId) private view returns (CaseData storage case_) {
        case_ = _cases[atomId];
        if (case_.phase == CasePhase.NONE) revert CaseNotOpened(atomId);
    }

    function _isLive(CasePhase phase) private pure returns (bool) {
        return phase == CasePhase.NEGOTIATION || phase == CasePhase.ARBITRATION;
    }

    function _normalize(address first, address second)
        private
        pure
        returns (address normalizedFirst, address normalizedSecond)
    {
        return uint160(first) < uint160(second) ? (first, second) : (second, first);
    }

    function _timestamp() private view returns (uint64 timestamp) {
        if (block.timestamp > type(uint64).max) revert DurationOverflow();
        return uint64(block.timestamp);
    }

    function _addDuration(uint64 start, uint64 duration) private pure returns (uint64 deadline) {
        uint256 sum = uint256(start) + duration;
        if (sum > type(uint64).max) revert DurationOverflow();
        return uint64(sum);
    }
}
