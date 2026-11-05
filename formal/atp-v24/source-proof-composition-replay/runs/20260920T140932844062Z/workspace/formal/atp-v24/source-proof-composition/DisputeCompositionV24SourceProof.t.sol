// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { ERC20 } from "openzeppelin-contracts/token/ERC20/ERC20.sol";
import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";
import { AssetRegistry } from "../../../src/asset/AssetRegistry.sol";
import { ProtocolConfigRegistry } from "../../../src/config/ProtocolConfigRegistry.sol";
import { AtomCore } from "../../../src/core/AtomCore.sol";
import { IntentValidator } from "../../../src/core/IntentValidator.sol";
import { DelegationManager } from "../../../src/delegation/DelegationManager.sol";
import { IAtomCore } from "../../../src/interfaces/IAtomCore.sol";
import { IArbitrationCaseManager } from "../../../src/interfaces/IArbitrationCaseManager.sol";
import { IEscrowVault } from "../../../src/interfaces/IEscrowVault.sol";
import { ArbitrationCaseManager } from "../../../src/resolution/ArbitrationCaseManager.sol";
import { ArbitrationAwardAuthority } from "../../../src/resolution/ArbitrationAwardAuthority.sol";
import { EscrowVault } from "../../../src/settlement/EscrowVault.sol";
import { SettlementEngine } from "../../../src/settlement/SettlementEngine.sol";
import { SettlementFeePolicy } from "../../../src/settlement/SettlementFeePolicy.sol";
import { ATPTypes } from "../../../src/types/ATPTypes.sol";

/// @dev Exact synchronous ERC20 environment. No callback, tax, rebase or dishonest readback.
///      The fixture can make transfers to one recipient revert, including the second payout.
contract CompositionExactTokenSourceModel is ERC20 {
    address public blockedRecipient;
    error ModelRecipientBlocked(address recipient);

    constructor() ERC20("Composition Model Token", "CMT") { }

    function mint(address account, uint256 amount) external { _mint(account, amount); }
    function blockRecipient(address account) external { blockedRecipient = account; }

    function _update(address from, address to, uint256 value) internal override {
        if (to != address(0) && to == blockedRecipient) revert ModelRecipientBlocked(to);
        super._update(from, to, value);
    }
}

/// @dev Caller forwarding only; no ATP decision or accounting logic is replaced.
contract CompositionActorSourceModel {
    function invoke(address target, bytes calldata data) external returns (bool, bytes memory) {
        return target.call(data);
    }
}

/// @dev Deterministic ERC1271 wallet plus transaction actor, not a secure deployable wallet.
///      All setters/invocation are deliberately controlled by the formal fixture environment.
contract CompositionWalletSourceModel is CompositionActorSourceModel, IERC1271 {
    bytes32 private immutable _token;
    bytes32 private _digest;
    bool private _enabled;

    constructor(bytes32 token_) { _token = token_; }

    function approveDigest(bytes32 digest) external {
        _digest = digest;
        _enabled = true;
    }

    function signature() external view returns (bytes memory) { return abi.encode(_token); }

    function isValidSignature(bytes32 digest, bytes calldata proof)
        external view override returns (bytes4)
    {
        if (!_enabled || digest != _digest || proof.length != 32) return 0xffffffff;
        return abi.decode(proof, (bytes32)) == _token ? IERC1271.isValidSignature.selector : bytes4(0xffffffff);
    }
}

/// @notice PREPARED ONLY. Six bounded composition obligations importing all production modules.
/// @dev One fixed valid configuration, 10,000 token units, 10 reserved asset units, no delegation.
///      Symbolic route/time/endpoint selectors are finite; this is not a whole-protocol proof.
contract DisputeCompositionV24SourceProof is Test {
    uint64 private constant START = 1_000_000;
    uint64 private constant NEGOTIATION = 30 days;
    uint64 private constant PREPARATION = 14 days;
    uint64 private constant TN = START + NEGOTIATION;
    uint64 private constant TF = TN + PREPARATION;
    uint64 private constant EXPIRY = TF + 1 days;
    uint256 private constant VALUE = 10_000;
    address private constant COMPANY = address(0xC011);
    address private constant ECOSYSTEM = address(0xEC05);
    address private constant FEE_WALLET = address(0xD15FEE);
    address private constant RELAYER = address(0xBEEF);
    bytes32 private constant OBJECT = bytes32(uint256(0xC011A70));
    bytes32 private constant EVIDENCE = bytes32(uint256(0xE71DE));
    bytes32 private constant CONTEXT = bytes32(uint256(0xC07E));

    CompositionExactTokenSourceModel private token;
    CompositionWalletSourceModel private buyer;
    CompositionWalletSourceModel private seller;
    CompositionWalletSourceModel private approval;
    CompositionWalletSourceModel private member1;
    CompositionWalletSourceModel private member2;
    CompositionWalletSourceModel private member3;
    CompositionActorSourceModel private execution;
    CompositionActorSourceModel private caseAuthority;
    ProtocolConfigRegistry private registry;
    IntentValidator private validator;
    AtomCore private core;
    EscrowVault private vault;
    SettlementFeePolicy private feePolicy;
    AssetRegistry private assets;
    SettlementEngine private engine;
    DelegationManager private delegation;
    ArbitrationAwardAuthority private awardAuthority;
    ArbitrationCaseManager private manager;
    bytes32 private configId;
    bytes32 private assetId;
    bytes32 private atomId;

    struct Package {
        bool award;
        IArbitrationCaseManager.ConsensusRoute route;
        ATPTypes.SettlementDecision decision;
        uint64 expiry;
        IArbitrationCaseManager.SignerSignature first;
        IArbitrationCaseManager.SignerSignature second;
        bytes awardProof;
    }

    function setUp() public {
        vm.warp(START);
        buyer = new CompositionWalletSourceModel(bytes32(uint256(0xB101)));
        seller = new CompositionWalletSourceModel(bytes32(uint256(0x5202)));
        approval = new CompositionWalletSourceModel(bytes32(uint256(0xA303)));
        member1 = new CompositionWalletSourceModel(bytes32(uint256(0xD401)));
        member2 = new CompositionWalletSourceModel(bytes32(uint256(0xD402)));
        member3 = new CompositionWalletSourceModel(bytes32(uint256(0xD403)));
        execution = new CompositionActorSourceModel();
        caseAuthority = new CompositionActorSourceModel();
        token = new CompositionExactTokenSourceModel();
        registry = new ProtocolConfigRegistry(address(this), address(this));
        validator = new IntentValidator();
        core = new AtomCore(address(registry), address(validator));
        _mustCall(address(registry), abi.encodeCall(registry.bindAtomCore, (address(core))));
        vault = new EscrowVault(address(this), address(core));
        feePolicy = new SettlementFeePolicy(address(this), address(this), address(vault), address(token), COMPANY, ECOSYSTEM, FEE_WALLET);
        assets = new AssetRegistry(address(this), address(core));
        engine = new SettlementEngine(address(this), address(core), vault, assets, feePolicy);
        delegation = new DelegationManager(address(this), address(core));
        awardAuthority = new ArbitrationAwardAuthority(address(member1), address(member2), address(member3));
        manager = new ArbitrationCaseManager(address(core), address(approval), address(execution), address(caseAuthority), address(awardAuthority));

        _mustCall(address(vault), abi.encodeCall(vault.grantRole, (vault.DEPOSITOR_ROLE(), address(core))));
        _mustCall(address(assets), abi.encodeCall(assets.grantRole, (assets.RESERVER_ROLE(), address(core))));
        _mustCall(address(delegation), abi.encodeCall(delegation.grantRole, (delegation.CONSUMER_ROLE(), address(core))));
        ProtocolConfigRegistry.ConfigInput memory modules = ProtocolConfigRegistry.ConfigInput({
            escrowVault: address(vault), assetRegistry: address(assets), feePolicy: address(feePolicy),
            settlementEngine: address(engine), delegationManager: address(delegation),
            arbitrationCaseManager: address(manager), authorityProfileHash: manager.authorityProfileHash()
        });
        configId = abi.decode(_mustCall(address(registry), abi.encodeCall(registry.registerConfig, (modules))), (bytes32));
        _mustCall(address(registry), abi.encodeCall(registry.activateConfig, (configId)));
        assetId = abi.decode(_mustCall(address(assets), abi.encodeCall(assets.createAssetFor, (address(seller), OBJECT, 100, 1, 1))), (bytes32));
        _mustCall(address(token), abi.encodeCall(token.mint, (address(buyer), VALUE)));
        _mustActor(buyer, address(token), abi.encodeCall(token.approve, (address(vault), type(uint256).max)));
        _createAndOpen();
        _assertLive();
        IArbitrationCaseManager.CaseSummary memory initial = _summary();
        assert(initial.openedAt == START && initial.negotiationDeadline == TN && initial.awardEligibleAt == TF);
    }

    /// Both routes are eligible at Tf; only the first executed package can commit.
    function check_FirstFinalityBSOrAward(bool awardFirst) public {
        Package memory bs = _consensus(IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER, 0, EXPIRY);
        Package memory aw = _award(2, EXPIRY);
        vm.warp(TF);
        Package memory winner = awardFirst ? aw : bs;
        Package memory loser = awardFirst ? bs : aw;
        _mustPackage(winner);
        _assertSettled(winner, awardFirst ? 2 : 0, awardFirst ? 1500 : 500, false);
        bytes32 committed = _fingerprint();
        (bool ok, bytes memory data) = _tryPackage(loser);
        _assertRejected(ok, data, AtomCore.InvalidState.selector);
        assert(_fingerprint() == committed);
        (ok, data) = _tryPackage(winner);
        _assertRejected(ok, data, AtomCore.InvalidState.selector);
        assert(_fingerprint() == committed);
    }

    /// Failure of seller's second principal transfer rolls Core, ACM, Engine and Vault back.
    function check_SecondPayoutRollbackAndSamePackageRetry(bool byAward) public {
        Package memory package_ = _selected(byAward, 1, EXPIRY);
        vm.warp(TF);
        _block(address(seller));
        bytes32 beforeFailure = _fingerprint();
        (bool ok, bytes memory data) = _tryPackage(package_);
        _assertRejected(ok, data, CompositionExactTokenSourceModel.ModelRecipientBlocked.selector);
        assert(_fingerprint() == beforeFailure);
        _assertLive();
        _block(address(0));
        // Exact same memory package; no fresh approval or policy change is needed for retry.
        _mustPackage(package_);
        _assertSettled(package_, 1, byAward ? 1500 : 500, false);
    }

    /// An unavailable fee recipient cannot veto principal settlement or reverse its finality.
    function check_FailedFeeClaimIndependentOfFinality(bool byAward, address claimCaller) public {
        Package memory package_ = _selected(byAward, 1, EXPIRY);
        vm.warp(TF);
        _block(FEE_WALLET);
        _mustPackage(package_);
        _assertSettled(package_, 1, byAward ? 1500 : 500, false);
        bytes32 committed = _fingerprint();
        vm.prank(claimCaller);
        (bool ok, bytes memory data) = address(vault).call(abi.encodeCall(vault.claimFee, (atomId, IEscrowVault.FeeKind.DISPUTE)));
        _assertRejected(ok, data, CompositionExactTokenSourceModel.ModelRecipientBlocked.selector);
        assert(_fingerprint() == committed);
        _block(address(0));
        vm.prank(claimCaller);
        (ok,) = address(vault).call(abi.encodeCall(vault.claimFee, (atomId, IEscrowVault.FeeKind.DISPUTE)));
        assert(ok);
        _assertSettled(package_, 1, byAward ? 1500 : 500, true);
    }

    /// Selector 0/1/2 means Tn-1/Tn/Tn+1; both rejection boundaries remain in the domain.
    function check_MixedRoutesCloseExactlyAtTn(bool sellerRoute, uint8 boundary) public {
        vm.assume(boundary < 3);
        IArbitrationCaseManager.ConsensusRoute route = sellerRoute
            ? IArbitrationCaseManager.ConsensusRoute.SINERA_SELLER
            : IArbitrationCaseManager.ConsensusRoute.SINERA_BUYER;
        Package memory package_ = _consensus(route, 1, EXPIRY);
        vm.warp(uint256(TN) - 1 + boundary);
        bytes32 beforeAttempt = _fingerprint();
        (bool ok, bytes memory data) = _tryPackage(package_);
        if (boundary == 0) {
            assert(ok);
            _assertSettled(package_, 1, 1500, false);
        } else {
            _assertRejected(ok, data, ArbitrationCaseManager.ConsensusRouteClosed.selector);
            assert(_fingerprint() == beforeAttempt);
            _assertLive();
            // A closed mixed route does not close the buyer/seller route at that timestamp.
            Package memory bs = _consensus(IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER, 1, EXPIRY);
            _mustPackage(bs);
            _assertSettled(bs, 1, 500, false);
        }
    }

    /// Selector 0/1/2 means Tf-1/Tf/Tf+1; endpoint 0/1/2 means refund/split/release.
    function check_AwardEligibilityAndEndpointsAtTf(uint8 boundary, uint8 endpoint) public {
        vm.assume(boundary < 3);
        vm.assume(endpoint < 3);
        Package memory package_ = _award(endpoint, EXPIRY);
        vm.warp(uint256(TF) - 1 + boundary);
        bytes32 beforeAttempt = _fingerprint();
        (bool ok, bytes memory data) = _tryPackage(package_);
        if (boundary == 0) {
            _assertRejected(ok, data, ArbitrationCaseManager.AwardNotEligible.selector);
            assert(_fingerprint() == beforeAttempt);
            _assertLive();
            vm.warp(TF);
            _mustPackage(package_);
        } else {
            assert(ok);
        }
        _assertSettled(package_, endpoint, 1500, false);
    }

    /// Expiry-1 succeeds; expiry itself rejects without consumption, with a live replacement.
    function check_StrictExpiryAndFreshPackage(bool byAward, bool exactlyExpired) public {
        Package memory package_ = _selected(byAward, 1, EXPIRY);
        vm.warp(exactlyExpired ? EXPIRY : EXPIRY - 1);
        bytes32 beforeAttempt = _fingerprint();
        (bool ok, bytes memory data) = _tryPackage(package_);
        if (exactlyExpired) {
            _assertRejected(ok, data, ArbitrationCaseManager.SignatureExpired.selector);
            assert(_fingerprint() == beforeAttempt);
            _assertLive();
            package_ = _selected(byAward, 1, EXPIRY + 1);
            _mustPackage(package_);
        } else {
            assert(ok);
        }
        _assertSettled(package_, 1, byAward ? 1500 : 500, false);
    }

    function _createAndOpen() private {
        ATPTypes.TimePolicy memory time = ATPTypes.TimePolicy(1 days, 12 hours, 0, 1 days);
        ATPTypes.AssetPolicy memory asset = ATPTypes.AssetPolicy(assetId, ATPTypes.AssetDisposition.ENTITLE_BUYER);
        ATPTypes.ResolutionPolicy memory resolution = ATPTypes.ResolutionPolicy(
            ATPTypes.DisputeOpeningMode.EITHER_ROOT, manager.authorityProfileHash(), bytes32(uint256(0xA6EE)), NEGOTIATION
        );
        ATPTypes.AtomIntent memory intent = ATPTypes.AtomIntent({
            profileId: bytes32(uint256(0xC0)), rootBuyer: address(buyer), rootSeller: address(seller),
            payer: address(buyer), refundBeneficiary: address(buyer), objectRef: OBJECT, quantity: 10,
            settlementToken: address(token), grossValue: VALUE, acceptanceMode: ATPTypes.AcceptanceMode.SELLER,
            completionMode: ATPTypes.CompletionMode.ROOT_ONLY, timePolicyHash: validator.hashTimePolicy(time),
            assetPolicyHash: validator.hashAssetPolicy(asset), resolutionPolicyHash: validator.hashResolutionPolicy(resolution),
            expectedFeePolicyHash: feePolicy.snapshotHash(address(token)), commercialPolicyHash: bytes32(uint256(0x7E)),
            configId: configId, intentDeadline: START + 7 days, intentSalt: 1
        });
        bytes32 eligibility = manager.hashRootEligibility(intent);
        _approve(buyer, eligibility);
        _approve(seller, eligibility);
        atomId = abi.decode(_mustActor(buyer, address(core), abi.encodeCall(core.createAndEscrow,
            (intent, time, asset, resolution, bytes(""), bytes(""), buyer.signature(), seller.signature()))), (bytes32));
        _mustActor(seller, address(core), abi.encodeCall(core.acceptOriginal, (atomId)));
        _mustActor(buyer, address(core), abi.encodeCall(core.openDispute, (atomId)));
    }

    function _selected(bool byAward, uint8 endpoint, uint64 expiry) private returns (Package memory) {
        if (byAward) return _award(endpoint, expiry);
        return _consensus(IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER, endpoint, expiry);
    }

    function _consensus(IArbitrationCaseManager.ConsensusRoute route, uint8 endpoint, uint64 expiry)
        private returns (Package memory package_)
    {
        package_.route = route;
        package_.decision = _decision(endpoint);
        package_.expiry = expiry;
        bytes32 decisionHash = abi.decode(_read(address(manager), abi.encodeCall(manager.hashDecision, (package_.decision))), (bytes32));
        bytes32 digest = abi.decode(_read(address(manager), abi.encodeCall(manager.hashConsensusApproval,
            (atomId, route, decisionHash, EVIDENCE, CONTEXT, expiry))), (bytes32));
        CompositionWalletSourceModel first = route == IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER ? buyer : approval;
        CompositionWalletSourceModel second = route == IArbitrationCaseManager.ConsensusRoute.SINERA_BUYER ? buyer : seller;
        _approve(first, digest);
        _approve(second, digest);
        package_.first = _signature(first);
        package_.second = _signature(second);
    }

    function _award(uint8 endpoint, uint64 expiry) private returns (Package memory package_) {
        package_.award = true;
        package_.decision = _decision(endpoint);
        package_.expiry = expiry;
        bytes32 decisionHash = abi.decode(_read(address(manager), abi.encodeCall(manager.hashDecision, (package_.decision))), (bytes32));
        bytes32 digest = abi.decode(_read(address(manager), abi.encodeCall(manager.hashAwardApproval,
            (atomId, decisionHash, EVIDENCE, CONTEXT, expiry))), (bytes32));
        _approve(member1, digest);
        _approve(member2, digest);
        package_.awardProof = abi.encode(_signature(member1), _signature(member2));
    }

    function _decision(uint8 endpoint) private pure returns (ATPTypes.SettlementDecision memory d) {
        // Fixed endpoint table, not a copy of the production fee/settlement calculation.
        d.resolutionId = bytes32(uint256(endpoint) + 1);
        if (endpoint == 0) {
            d.outcome = ATPTypes.TerminalOutcome.REFUND;
            d.unlockedToSeller = 10;
        } else if (endpoint == 1) {
            d.outcome = ATPTypes.TerminalOutcome.SPLIT;
            d.sellerShareBps = 5000;
            d.entitledToBuyer = 5;
            d.unlockedToSeller = 5;
        } else {
            d.outcome = ATPTypes.TerminalOutcome.RELEASE;
            d.sellerShareBps = 10_000;
            d.entitledToBuyer = 10;
        }
    }

    function _signature(CompositionWalletSourceModel wallet) private view returns (IArbitrationCaseManager.SignerSignature memory) {
        bytes memory proof = abi.decode(_read(address(wallet), abi.encodeCall(wallet.signature, ())), (bytes));
        return IArbitrationCaseManager.SignerSignature(address(wallet), proof);
    }

    function _approve(CompositionWalletSourceModel wallet, bytes32 digest) private {
        _mustCall(address(wallet), abi.encodeCall(wallet.approveDigest, (digest)));
    }

    function _block(address recipient) private {
        _mustCall(address(token), abi.encodeCall(token.blockRecipient, (recipient)));
    }

    function _tryPackage(Package memory package_) private returns (bool ok, bytes memory data) {
        bytes memory payload;
        if (package_.award) {
            payload = abi.encodeCall(core.finalizeDisputeByAward,
                (atomId, package_.decision, EVIDENCE, CONTEXT, package_.expiry, package_.awardProof));
        } else {
            payload = abi.encodeCall(core.finalizeDisputeByConsensus,
                (atomId, package_.route, package_.decision, EVIDENCE, CONTEXT, package_.expiry, package_.first, package_.second));
            if (package_.route != IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER) {
                return _tryActor(execution, address(core), payload);
            }
        }
        vm.prank(RELAYER);
        return address(core).call(payload);
    }

    function _mustPackage(Package memory package_) private {
        (bool ok,) = _tryPackage(package_);
        assert(ok);
    }

    function _tryActor(CompositionActorSourceModel actor, address target, bytes memory data)
        private returns (bool ok, bytes memory returned)
    {
        bytes memory outer = _mustCall(address(actor), abi.encodeCall(actor.invoke, (target, data)));
        return abi.decode(outer, (bool, bytes));
    }

    function _mustActor(CompositionActorSourceModel actor, address target, bytes memory data)
        private returns (bytes memory returned)
    {
        bool ok;
        (ok, returned) = _tryActor(actor, target, data);
        assert(ok);
    }

    function _mustCall(address target, bytes memory data) private returns (bytes memory returned) {
        bool ok;
        (ok, returned) = target.call(data);
        assert(ok);
    }

    function _read(address target, bytes memory data) private view returns (bytes memory returned) {
        bool ok;
        (ok, returned) = target.staticcall(data);
        assert(ok);
    }

    function _assertRejected(bool ok, bytes memory data, bytes4 selector) private pure {
        assert(!ok);
        assert(data.length >= 4);
        bytes4 observed;
        assembly ("memory-safe") { observed := mload(add(data, 32)) }
        assert(observed == selector);
    }

    function _summary() private view returns (IArbitrationCaseManager.CaseSummary memory) {
        return abi.decode(_read(address(manager), abi.encodeCall(manager.caseSummary, (atomId))), (IArbitrationCaseManager.CaseSummary));
    }

    function _receipt() private view returns (IAtomCore.ReceiptData memory) {
        return abi.decode(_read(address(core), abi.encodeCall(core.receiptData, (atomId))), (IAtomCore.ReceiptData));
    }

    function _uint(address target, bytes memory data) private view returns (uint256) {
        return abi.decode(_read(target, data), (uint256));
    }

    function _balance(address account) private view returns (uint256) {
        return _uint(address(token), abi.encodeCall(token.balanceOf, (account)));
    }

    function _assertLive() private view {
        (ATPTypes.AtomState state, ATPTypes.TerminalOutcome outcome,,) = abi.decode(
            _read(address(core), abi.encodeCall(core.atomStatus, (atomId))),
            (ATPTypes.AtomState, ATPTypes.TerminalOutcome, bytes32, ATPTypes.CompletionMode));
        assert(state == ATPTypes.AtomState.DISPUTED && outcome == ATPTypes.TerminalOutcome.NONE);
        IArbitrationCaseManager.CaseSummary memory summary = _summary();
        assert(summary.phase == IArbitrationCaseManager.CasePhase.NEGOTIATION);
        assert(summary.source == IArbitrationCaseManager.DecisionSource.NONE && summary.consumedAt == 0);
        assert(summary.traceSequence == 1 && summary.decisionHash == bytes32(0) && summary.awardProofHash == bytes32(0));
        assert(!_receipt().finalized);
        assert(!abi.decode(_read(address(engine), abi.encodeCall(engine.settled, (atomId))), (bool)));
        IEscrowVault.EscrowView memory escrow = abi.decode(_read(address(vault), abi.encodeCall(vault.escrowOf, (atomId))), (IEscrowVault.EscrowView));
        assert(!escrow.settled && escrow.amount == VALUE);
        assert(_uint(address(vault), abi.encodeCall(vault.totalAccounted, (address(token)))) == VALUE);
        assert(_uint(address(vault), abi.encodeCall(vault.totalFeeClaims, (address(token)))) == 0);
        assert(_uint(address(vault), abi.encodeCall(vault.activeFeeClaimsForConfig, (configId))) == 0);
        assert(_uint(address(vault), abi.encodeCall(vault.activeEscrowsForConfig, (configId))) == 1);
        assert(_uint(address(core), abi.encodeCall(core.activeAtomsForConfig, (configId))) == 1);
        assert(_uint(address(assets), abi.encodeCall(assets.activeLocksForConfig, (configId))) == 1);
        assert(_uint(address(assets), abi.encodeCall(assets.lockedQuantity, (atomId))) == 10);
        assert(_uint(address(assets), abi.encodeCall(assets.entitlementOf, (assetId, address(buyer)))) == 0);
        AssetRegistry.AssetView memory asset = abi.decode(_read(address(assets), abi.encodeCall(assets.assetOf, (assetId))), (AssetRegistry.AssetView));
        assert(asset.available == 90 && asset.locked == 10 && asset.entitled == 0);
        assert(_balance(address(vault)) == VALUE && _balance(address(buyer)) == 0 && _balance(address(seller)) == 0);
        assert(_balance(FEE_WALLET) == 0 && _balance(COMPANY) == 0 && _balance(ECOSYSTEM) == 0);
    }

    function _assertSettled(Package memory package_, uint8 endpoint, uint256 fee, bool claimed) private view {
        IAtomCore.ReceiptData memory receipt = _receipt();
        IArbitrationCaseManager.CaseSummary memory summary = _summary();
        IAtomCore.FinalizationRoute finalRoute = package_.award ? IAtomCore.FinalizationRoute.DISPUTE_ARBITRATION_AWARD
            : package_.route == IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER ? IAtomCore.FinalizationRoute.DISPUTE_BUYER_SELLER
            : package_.route == IArbitrationCaseManager.ConsensusRoute.SINERA_BUYER ? IAtomCore.FinalizationRoute.DISPUTE_SINERA_BUYER
            : IAtomCore.FinalizationRoute.DISPUTE_SINERA_SELLER;
        assert(receipt.finalized && receipt.route == finalRoute && receipt.outcome == package_.decision.outcome);
        assert(receipt.atomId == atomId && receipt.configId == configId && receipt.assetId == assetId && receipt.quantity == 10);
        assert(receipt.rootBuyer == address(buyer) && receipt.rootSeller == address(seller));
        assert(receipt.sellerShareBps == package_.decision.sellerShareBps && receipt.resolutionId == package_.decision.resolutionId);
        assert(receipt.finalizedBy == (package_.award || package_.route == IArbitrationCaseManager.ConsensusRoute.BUYER_SELLER ? RELAYER : address(execution)));
        assert(summary.phase == IArbitrationCaseManager.CasePhase.CONSUMED);
        assert(uint8(summary.source) == uint8(finalRoute) - 5);
        assert(summary.decisionHash == receipt.decisionHash && summary.consumedAt == receipt.finalizedAt);
        assert(summary.decisionHash == abi.decode(_read(address(manager), abi.encodeCall(manager.hashDecision, (package_.decision))), (bytes32)));
        assert(summary.evidenceHash == EVIDENCE && summary.contextHash == CONTEXT && receipt.evidenceHash == EVIDENCE);
        assert(summary.awardProofHash == (package_.award ? keccak256(package_.awardProof) : bytes32(0)));
        assert(summary.traceSequence == (package_.award ? 3 : 2));
        assert(summary.caseTraceRoot == receipt.caseTraceRoot && summary.traceSequence == receipt.caseTraceSequence);
        assert(summary.buyerFilingHash == bytes32(0) && summary.sellerFilingHash == bytes32(0) && summary.proceedingHash == bytes32(0));
        assert(abi.decode(_read(address(engine), abi.encodeCall(engine.settled, (atomId))), (bool)));
        IEscrowVault.EscrowView memory escrow = abi.decode(_read(address(vault), abi.encodeCall(vault.escrowOf, (atomId))), (IEscrowVault.EscrowView));
        assert(escrow.settled && escrow.amount == VALUE);
        assert(_uint(address(core), abi.encodeCall(core.activeAtomsForConfig, (configId))) == 0);
        assert(_uint(address(vault), abi.encodeCall(vault.activeEscrowsForConfig, (configId))) == 0);
        assert(_uint(address(assets), abi.encodeCall(assets.activeLocksForConfig, (configId))) == 0);
        assert(_uint(address(assets), abi.encodeCall(assets.lockedQuantity, (atomId))) == 0);
        AssetRegistry.LockView memory lock = abi.decode(_read(address(assets), abi.encodeCall(assets.lockOf, (atomId))), (AssetRegistry.LockView));
        assert(lock.settled);
        uint256 buyerAmount = endpoint == 0 ? (fee == 500 ? 9500 : 8500) : endpoint == 1 ? (fee == 500 ? 4750 : 4250) : 0;
        uint256 sellerAmount = endpoint == 2 ? (fee == 500 ? 9500 : 8500) : endpoint == 1 ? (fee == 500 ? 4750 : 4250) : 0;
        uint256 entitled = endpoint == 0 ? 0 : endpoint == 1 ? 5 : 10;
        assert(_balance(address(buyer)) == buyerAmount && _balance(address(seller)) == sellerAmount);
        assert(_uint(address(assets), abi.encodeCall(assets.entitlementOf, (assetId, address(buyer)))) == entitled);
        AssetRegistry.AssetView memory asset = abi.decode(_read(address(assets), abi.encodeCall(assets.assetOf, (assetId))), (AssetRegistry.AssetView));
        assert(asset.totalMinted == 100 && asset.available == 100 - entitled && asset.entitled == entitled && asset.locked == 0);
        assert(asset.consumed == 0 && asset.burned == 0);
        IEscrowVault.FeeClaimView memory claim = abi.decode(_read(address(vault), abi.encodeCall(vault.feeClaimOf, (atomId, IEscrowVault.FeeKind.DISPUTE))), (IEscrowVault.FeeClaimView));
        assert(claim.configId == configId && claim.token == address(token) && claim.recipient == FEE_WALLET);
        assert(claim.amount == fee && claim.claimed == claimed);
        uint256 liability = claimed ? 0 : fee;
        assert(_uint(address(vault), abi.encodeCall(vault.totalAccounted, (address(token)))) == liability);
        assert(_uint(address(vault), abi.encodeCall(vault.totalFeeClaims, (address(token)))) == liability);
        assert(_uint(address(vault), abi.encodeCall(vault.activeFeeClaimsForConfig, (configId))) == (claimed ? 0 : 1));
        assert(_uint(address(vault), abi.encodeCall(vault.feeClaimsForRecipient, (configId, address(token), FEE_WALLET))) == liability);
        assert(_balance(address(vault)) == liability && _balance(FEE_WALLET) == (claimed ? fee : 0));
        assert(_balance(COMPANY) == 0 && _balance(ECOSYSTEM) == 0);
        assert(_balance(address(vault)) + _balance(address(buyer)) + _balance(address(seller)) + _balance(FEE_WALLET) == VALUE);
    }

    /// Hashes observable full records/counters, not raw private storage. All reads assert success.
    /// Wallet approval policy and token block switch are environmental controls, excluded here.
    function _fingerprint() private view returns (bytes32) {
        bytes32 records = keccak256(abi.encode(
            _read(address(core), abi.encodeCall(core.atomStatus, (atomId))),
            _read(address(core), abi.encodeCall(core.receiptData, (atomId))),
            _read(address(manager), abi.encodeCall(manager.caseSummary, (atomId))),
            _read(address(engine), abi.encodeCall(engine.settled, (atomId))),
            _read(address(vault), abi.encodeCall(vault.escrowOf, (atomId))),
            _read(address(assets), abi.encodeCall(assets.assetOf, (assetId))),
            _read(address(assets), abi.encodeCall(assets.lockOf, (atomId)))
        ));
        bytes32 claims = keccak256(abi.encode(
            _read(address(vault), abi.encodeCall(vault.feeClaimOf, (atomId, IEscrowVault.FeeKind.COMPANY))),
            _read(address(vault), abi.encodeCall(vault.feeClaimOf, (atomId, IEscrowVault.FeeKind.ECOSYSTEM))),
            _read(address(vault), abi.encodeCall(vault.feeClaimOf, (atomId, IEscrowVault.FeeKind.DISPUTE))),
            _read(address(vault), abi.encodeCall(vault.totalAccounted, (address(token)))),
            _read(address(vault), abi.encodeCall(vault.totalFeeClaims, (address(token)))),
            _read(address(vault), abi.encodeCall(vault.activeFeeClaimsForConfig, (configId))),
            _read(address(vault), abi.encodeCall(vault.feeClaimsForRecipient, (configId, address(token), FEE_WALLET)))
        ));
        bytes32 counters = keccak256(abi.encode(
            _read(address(core), abi.encodeCall(core.activeAtomsForConfig, (configId))),
            _read(address(vault), abi.encodeCall(vault.activeEscrowsForConfig, (configId))),
            _read(address(assets), abi.encodeCall(assets.activeLocksForConfig, (configId))),
            _read(address(assets), abi.encodeCall(assets.entitlementOf, (assetId, address(buyer)))),
            _read(address(assets), abi.encodeCall(assets.consumedFor, (assetId, address(buyer))))
        ));
        return keccak256(abi.encode(records, claims, counters, _balance(address(vault)), _balance(address(buyer)),
            _balance(address(seller)), _balance(FEE_WALLET), _balance(COMPANY), _balance(ECOSYSTEM)));
    }
}
