// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";
import { IAccessControl } from "openzeppelin-contracts/access/IAccessControl.sol";
import { EscrowVault } from "../../../src/settlement/EscrowVault.sol";
import { IEscrowVault } from "../../../src/interfaces/IEscrowVault.sol";

/// @dev Exact synchronous token environment with truthful balances and one optional reverting
///      recipient. It has no callbacks, tax, rebasing, dishonest balanceOf or asynchronous writes.
contract VaultExactTokenSourceModel is IERC20 {
    mapping(address account => uint256 amount) private _balances;
    mapping(address owner => mapping(address spender => uint256 amount)) private _allowances;
    uint256 private _supply;
    address public blockedRecipient;

    function mint(address recipient, uint256 amount) external {
        _supply += amount;
        _balances[recipient] += amount;
    }

    function setBlockedRecipient(address recipient) external {
        blockedRecipient = recipient;
    }

    function totalSupply() external view override returns (uint256) {
        return _supply;
    }

    function balanceOf(address account) external view override returns (uint256) {
        return _balances[account];
    }

    function allowance(address owner, address spender) external view override returns (uint256) {
        return _allowances[owner][spender];
    }

    function approve(address spender, uint256 amount) external override returns (bool) {
        _allowances[msg.sender][spender] = amount;
        return true;
    }

    function transfer(address recipient, uint256 amount) external override returns (bool) {
        _transfer(msg.sender, recipient, amount);
        return true;
    }

    function transferFrom(address owner, address recipient, uint256 amount)
        external
        override
        returns (bool)
    {
        uint256 allowed = _allowances[owner][msg.sender];
        if (allowed != type(uint256).max) _allowances[owner][msg.sender] = allowed - amount;
        _transfer(owner, recipient, amount);
        return true;
    }

    function _transfer(address owner, address recipient, uint256 amount) private {
        require(recipient != address(0) && recipient != blockedRecipient, "TOKEN_RECIPIENT_BLOCKED");
        _balances[owner] -= amount;
        _balances[recipient] += amount;
    }
}

/// @dev Actor forwarding only. Separate instances represent immutable Core, snapshotted Engine
///      and an unauthorized actor; no Vault logic or accounting is implemented here.
contract VaultActorSourceModel {
    struct Distribution {
        address buyer;
        uint256 buyerOut;
        address seller;
        uint256 sellerOut;
        address company;
        uint256 companyFee;
        address ecosystem;
        uint256 ecosystemFee;
        address dispute;
        uint256 disputeFee;
    }

    function deposit(
        EscrowVault vault,
        bytes32 atomId,
        bytes32 configId,
        address engine,
        address token,
        address buyer,
        address payer,
        address refund,
        uint256 amount
    ) external {
        vault.deposit(atomId, configId, engine, token, buyer, payer, refund, amount);
    }

    function tryDeposit(
        EscrowVault vault,
        bytes32 atomId,
        bytes32 configId,
        address engine,
        address token,
        address buyer,
        address payer,
        address refund,
        uint256 amount
    ) external returns (bool ok, bytes memory returned) {
        return address(vault).call(
            abi.encodeCall(
                EscrowVault.deposit, (atomId, configId, engine, token, buyer, payer, refund, amount)
            )
        );
    }

    function settle(EscrowVault vault, bytes32 atomId, Distribution calldata d) external {
        vault.settle(
            atomId, d.buyer, d.buyerOut, d.seller, d.sellerOut, d.company, d.companyFee,
            d.ecosystem, d.ecosystemFee, d.dispute, d.disputeFee
        );
    }

    function trySettle(EscrowVault vault, bytes32 atomId, Distribution calldata d)
        external
        returns (bool ok, bytes memory returned)
    {
        return address(vault).call(
            abi.encodeCall(
                EscrowVault.settle,
                (
                    atomId, d.buyer, d.buyerOut, d.seller, d.sellerOut, d.company, d.companyFee,
                    d.ecosystem, d.ecosystemFee, d.dispute, d.disputeFee
                )
            )
        );
    }

    function tryClaim(EscrowVault vault, bytes32 atomId, IEscrowVault.FeeKind kind)
        external
        returns (bool ok, bytes memory returned)
    {
        return address(vault).call(abi.encodeCall(EscrowVault.claimFee, (atomId, kind)));
    }

    function tryWithdraw(EscrowVault vault, address token, address recipient, uint256 amount)
        external
        returns (bool ok, bytes memory returned)
    {
        return address(vault).call(
            abi.encodeCall(EscrowVault.emergencyWithdrawExcess, (token, recipient, amount))
        );
    }
}

/// @notice Scoped checks against production EscrowVault v2.4 under an exact-token environment.
/// @dev PREPARED ONLY. No compile or formal result is claimed. Actor wrappers do not establish
///      Core/Engine authorization semantics; escrow.settled is the Vault terminal marker only.
contract EscrowVaultV24SourceProof is Test {
    address private constant BUYER = address(0xB001);
    address private constant PAYER = address(0xA101);
    address private constant REFUND = address(0xBEEF);
    address private constant SELLER_A = address(0x5E11);
    address private constant SELLER_B = address(0x5E22);
    address private constant COMPANY = address(0xC011);
    address private constant ECOSYSTEM = address(0xEC05);
    address private constant DISPUTE_WALLET = address(0xD155);
    bytes32 private constant ATOM_A = bytes32(uint256(0xA70A));
    bytes32 private constant ATOM_B = bytes32(uint256(0xA70B));
    bytes32 private constant CONFIG = bytes32(uint256(0xC0F1));

    EscrowVault private vault;
    VaultExactTokenSourceModel private token;
    VaultActorSourceModel private core;
    VaultActorSourceModel private engine;
    VaultActorSourceModel private rogue;

    struct TwoAtomExpected {
        uint256 amountA;
        uint256 amountB;
        uint256 feeA;
        uint256 feeB;
        bool settledA;
        bool settledB;
        bool paidA;
        bool paidB;
    }

    function setUp() public {
        core = new VaultActorSourceModel();
        engine = new VaultActorSourceModel();
        rogue = new VaultActorSourceModel();
        vault = new EscrowVault(address(this), address(core));
        token = new VaultExactTokenSourceModel();
        vault.grantRole(vault.DEPOSITOR_ROLE(), address(core));
        vm.prank(PAYER);
        token.approve(address(vault), type(uint256).max);
    }

    /// Granting the admission role to another actor does not replace the immutable Core.
    function check_DepositRequiresExactCore(uint256 amount) public {
        vm.assume(amount > 0);
        token.mint(PAYER, amount);
        vault.grantRole(vault.DEPOSITOR_ROLE(), address(rogue));
        (bool ok, bytes memory reason) = rogue.tryDeposit(
            vault, ATOM_A, CONFIG, address(engine), address(token), BUYER, PAYER, REFUND, amount
        );

        assert(!ok && _selector(reason) == EscrowVault.UnauthorizedAtomCore.selector);
        _assertNoDeposit(amount);
        _depositFromCore(ATOM_A, amount);
        _assertDeposited(ATOM_A, amount);
        assert(token.balanceOf(PAYER) == 0);
        assert(token.balanceOf(address(vault)) == amount);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(vault.activeEscrowsForConfig(CONFIG) == 1);
    }

    /// Admission role revocation blocks NEW deposits even for Core; restoration enables them.
    function check_CoreDepositStillNeedsAdmissionRole(uint256 amount) public {
        vm.assume(amount > 0);
        token.mint(PAYER, amount);
        vault.revokeRole(vault.DEPOSITOR_ROLE(), address(core));
        (bool ok, bytes memory reason) = core.tryDeposit(
            vault, ATOM_A, CONFIG, address(engine), address(token), BUYER, PAYER, REFUND, amount
        );

        assert(!ok && _selector(reason) == IAccessControl.AccessControlUnauthorizedAccount.selector);
        _assertNoDeposit(amount);
        vault.grantRole(vault.DEPOSITOR_ROLE(), address(core));
        _depositFromCore(ATOM_A, amount);
        _assertDeposited(ATOM_A, amount);
    }

    /// Already funded escrow settles through its exact Engine after legacy/admission revocation.
    function check_ExactEngineSettlesAfterRoleRevocation(uint256 amount, uint256 fee) public {
        _assumePositiveFee(amount, fee);
        _deposit(ATOM_A, amount);
        vault.grantRole(vault.SETTLER_ROLE(), address(engine));
        vault.revokeRole(vault.SETTLER_ROLE(), address(engine));
        vault.revokeRole(vault.DEPOSITOR_ROLE(), address(core));
        vault.grantRole(vault.SETTLER_ROLE(), address(rogue));

        _settle(ATOM_A, _oneFee(amount, fee, IEscrowVault.FeeKind.DISPUTE, SELLER_A));
        assert(vault.escrowOf(ATOM_A).settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(token.balanceOf(SELLER_A) == amount - fee);
        _assertSingleUnpaidFee(ATOM_A, fee, IEscrowVault.FeeKind.DISPUTE);
    }

    /// Extra SETTLER_ROLE membership cannot authorize a different Engine or alter accounting.
    function check_WrongEngineCannotSettle(uint256 amount) public {
        vm.assume(amount > 0);
        _deposit(ATOM_A, amount);
        vault.grantRole(vault.SETTLER_ROLE(), address(rogue));
        VaultActorSourceModel.Distribution memory d =
            _oneFee(amount, 0, IEscrowVault.FeeKind.DISPUTE, SELLER_A);
        (bool ok, bytes memory reason) = rogue.trySettle(vault, ATOM_A, d);

        assert(!ok && _selector(reason) == EscrowVault.UnauthorizedSettlementEngine.selector);
        _assertUnsettled(ATOM_A, amount);
        assert(token.balanceOf(SELLER_A) == 0);
        _settle(ATOM_A, d);
        assert(vault.escrowOf(ATOM_A).settled);
        assert(token.balanceOf(SELLER_A) == amount);
        assert(vault.totalAccounted(address(token)) == 0);
    }

    /// All conserving five-leg distributions, with full-width values and zero legs permitted.
    function check_PrincipalAndThreeFeeLegsConserve(
        uint256 amount,
        uint256 buyerOut,
        uint256 companyFee,
        uint256 ecosystemFee,
        uint256 disputeFee
    ) public {
        vm.assume(amount > 0 && buyerOut <= amount);
        uint256 remainder = amount - buyerOut;
        vm.assume(companyFee <= remainder);
        remainder -= companyFee;
        vm.assume(ecosystemFee <= remainder);
        remainder -= ecosystemFee;
        vm.assume(disputeFee <= remainder);
        uint256 sellerOut = remainder - disputeFee;
        _deposit(ATOM_A, amount);
        VaultActorSourceModel.Distribution memory d = _emptyDistribution(SELLER_A);
        d.buyerOut = buyerOut;
        d.sellerOut = sellerOut;
        d.companyFee = companyFee;
        d.ecosystemFee = ecosystemFee;
        d.disputeFee = disputeFee;

        _settle(ATOM_A, d);

        uint256 fees = companyFee + ecosystemFee + disputeFee;
        assert(vault.escrowOf(ATOM_A).settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(token.balanceOf(REFUND) == buyerOut);
        assert(token.balanceOf(SELLER_A) == sellerOut);
        assert(token.balanceOf(COMPANY) == 0);
        assert(token.balanceOf(ECOSYSTEM) == 0);
        assert(token.balanceOf(DISPUTE_WALLET) == 0);
        assert(token.balanceOf(address(vault)) == fees);
        assert(vault.totalAccounted(address(token)) == fees);
        assert(vault.totalFeeClaims(address(token)) == fees);
        assert(buyerOut + sellerOut + token.balanceOf(address(vault)) == amount);
        assert(vault.isSolvent(address(token)));
        uint256 count = (companyFee > 0 ? 1 : 0) + (ecosystemFee > 0 ? 1 : 0)
            + (disputeFee > 0 ? 1 : 0);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == count);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.COMPANY, companyFee, false);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.ECOSYSTEM, ecosystemFee, false);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.DISPUTE, disputeFee, false);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), COMPANY) == companyFee);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), ECOSYSTEM) == ecosystemFee);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), DISPUTE_WALLET) == disputeFee);
    }

    /// An arbitrary caller cannot redirect a fee: the API pays only the stored recipient.
    function check_PermissionlessClaimHasFixedRecipient(
        uint256 amount,
        uint256 fee,
        uint8 kindSeed,
        address caller
    ) public {
        _assumePositiveFee(amount, fee);
        vm.assume(kindSeed < 3);
        IEscrowVault.FeeKind kind = IEscrowVault.FeeKind(kindSeed);
        address recipient = _recipient(kind);
        _deposit(ATOM_A, amount);
        _settle(ATOM_A, _oneFee(amount, fee, kind, SELLER_A));
        uint256 callerBefore = token.balanceOf(caller);

        vm.prank(caller);
        _claimFee(ATOM_A, kind);

        _assertClaim(ATOM_A, kind, fee, true);
        assert(token.balanceOf(recipient) == fee);
        if (caller != recipient && caller != address(vault)) {
            assert(token.balanceOf(caller) == callerBefore);
        }
        assert(token.balanceOf(SELLER_A) == amount - fee);
        assert(token.balanceOf(address(vault)) == 0);
        assert(vault.totalAccounted(address(token)) == 0);
        assert(vault.totalFeeClaims(address(token)) == 0);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), recipient) == 0);
        assert(vault.escrowOf(ATOM_A).settled);
    }

    /// Fee denial cannot veto principal settlement; a failed claim preserves the unpaid leg.
    function check_FailedClaimPreservesLiabilityAndPrincipal(
        uint256 amount,
        uint256 fee,
        uint8 kindSeed
    ) public {
        _assumePositiveFee(amount, fee);
        vm.assume(kindSeed < 3);
        IEscrowVault.FeeKind kind = IEscrowVault.FeeKind(kindSeed);
        address recipient = _recipient(kind);
        _deposit(ATOM_A, amount);
        token.setBlockedRecipient(recipient);
        _settle(ATOM_A, _oneFee(amount, fee, kind, SELLER_A));

        (bool ok,) = rogue.tryClaim(vault, ATOM_A, kind);

        assert(!ok);
        assert(vault.escrowOf(ATOM_A).settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(token.balanceOf(SELLER_A) == amount - fee);
        assert(token.balanceOf(recipient) == 0);
        _assertSingleUnpaidFee(ATOM_A, fee, kind);
        token.setBlockedRecipient(address(0));
        _claimFee(ATOM_A, kind);
        _assertClaim(ATOM_A, kind, fee, true);
        assert(token.balanceOf(recipient) == fee);
        assert(vault.totalAccounted(address(token)) == 0);
        assert(vault.escrowOf(ATOM_A).settled);
    }

    /// A paid fee retains its immutable record and cannot be consumed a second time.
    function check_FeeClaimAtMostOnce(uint256 amount, uint256 fee, uint8 kindSeed) public {
        _assumePositiveFee(amount, fee);
        vm.assume(kindSeed < 3);
        IEscrowVault.FeeKind kind = IEscrowVault.FeeKind(kindSeed);
        _deposit(ATOM_A, amount);
        _settle(ATOM_A, _oneFee(amount, fee, kind, SELLER_A));
        _claimFee(ATOM_A, kind);

        (bool ok, bytes memory reason) = rogue.tryClaim(vault, ATOM_A, kind);

        assert(!ok && _selector(reason) == EscrowVault.FeeClaimAlreadyPaid.selector);
        _assertClaim(ATOM_A, kind, fee, true);
        assert(token.balanceOf(_recipient(kind)) == fee);
        assert(token.balanceOf(SELLER_A) == amount - fee);
        assert(token.balanceOf(address(vault)) == 0);
        assert(vault.totalAccounted(address(token)) == 0);
        assert(vault.totalFeeClaims(address(token)) == 0);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), _recipient(kind)) == 0);
    }

    /// Failure of the SECOND principal transfer rolls back the first and earlier fee writes.
    function check_MandatoryPayoutFailureIsStutter(
        uint256 amount,
        uint256 buyerOut,
        uint256 heldFee
    ) public {
        vm.assume(heldFee > 0 && heldFee < amount);
        vm.assume(buyerOut > 0 && buyerOut < amount - heldFee);
        _deposit(ATOM_A, amount);
        VaultActorSourceModel.Distribution memory d = _emptyDistribution(SELLER_A);
        d.buyerOut = buyerOut;
        d.sellerOut = amount - heldFee - buyerOut;
        d.disputeFee = heldFee;
        token.setBlockedRecipient(SELLER_A);

        (bool ok,) = engine.trySettle(vault, ATOM_A, d);

        assert(!ok);
        _assertUnsettled(ATOM_A, amount);
        assert(token.balanceOf(REFUND) == 0);
        assert(token.balanceOf(SELLER_A) == 0);
        assert(token.balanceOf(DISPUTE_WALLET) == 0);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.DISPUTE, 0, false);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), DISPUTE_WALLET) == 0);
        token.setBlockedRecipient(address(0));
        _settle(ATOM_A, d);
        assert(vault.escrowOf(ATOM_A).settled);
        assert(token.balanceOf(REFUND) == buyerOut);
        assert(token.balanceOf(SELLER_A) == amount - heldFee - buyerOut);
        _assertSingleUnpaidFee(ATOM_A, heldFee, IEscrowVault.FeeKind.DISPUTE);
    }

    /// Nonconserving distributions must fail before any principal or claim can be committed.
    function check_OverdistributionRejected(uint256 amount) public {
        vm.assume(amount > 0 && amount < type(uint256).max);
        _deposit(ATOM_A, amount);
        VaultActorSourceModel.Distribution memory d = _emptyDistribution(SELLER_A);
        d.sellerOut = amount + 1;
        (bool ok, bytes memory reason) = engine.trySettle(vault, ATOM_A, d);

        assert(!ok && _selector(reason) == EscrowVault.DistributionMismatch.selector);
        _assertUnsettled(ATOM_A, amount);
        assert(token.balanceOf(SELLER_A) == 0);
    }

    /// Even the emergency role cannot withdraw unpaid fees as excess custody.
    function check_HeldFeeIsNotWithdrawableExcess(uint256 amount, uint256 fee) public {
        _assumePositiveFee(amount, fee);
        _deposit(ATOM_A, amount);
        _settle(ATOM_A, _oneFee(amount, fee, IEscrowVault.FeeKind.DISPUTE, SELLER_A));
        vault.grantRole(vault.EMERGENCY_ROLE(), address(rogue));

        (bool ok, bytes memory reason) =
            rogue.tryWithdraw(vault, address(token), address(rogue), fee);

        assert(!ok && _selector(reason) == EscrowVault.InsufficientExcess.selector);
        assert(vault.excessBalance(address(token)) == 0);
        assert(token.balanceOf(address(rogue)) == 0);
        assert(vault.escrowOf(ATOM_A).settled);
        _assertSingleUnpaidFee(ATOM_A, fee, IEscrowVault.FeeKind.DISPUTE);
    }

    /// All six valid settle/claim interleavings for two atoms sharing token/config/fee recipient.
    function check_TwoAtomSharedLiabilityIsolation(
        uint256 amountA,
        uint256 feeA,
        uint256 amountB,
        uint256 feeB,
        uint8 order
    ) public {
        _assumePositiveFee(amountA, feeA);
        _assumePositiveFee(amountB, feeB);
        vm.assume(amountB <= type(uint256).max - amountA);
        vm.assume(order < 6);
        _deposit(ATOM_A, amountA);
        _deposit(ATOM_B, amountB);
        TwoAtomExpected memory expected = TwoAtomExpected({
            amountA: amountA, amountB: amountB, feeA: feeA, feeB: feeB,
            settledA: false, settledB: false, paidA: false, paidB: false
        });
        _assertTwoAtoms(expected);
        (uint8 first, uint8 second, uint8 third, uint8 fourth) = _order(order);
        _stepTwoAtoms(expected, first);
        _stepTwoAtoms(expected, second);
        _stepTwoAtoms(expected, third);
        _stepTwoAtoms(expected, fourth);
        assert(expected.settledA && expected.settledB && expected.paidA && expected.paidB);
        assert(vault.totalAccounted(address(token)) == 0);
    }

    function _stepTwoAtoms(TwoAtomExpected memory expected, uint8 action) private {
        if (action == 0) {
            assert(!expected.settledA);
            _settle(ATOM_A,
                _oneFee(expected.amountA, expected.feeA, IEscrowVault.FeeKind.DISPUTE, SELLER_A)
            );
            expected.settledA = true;
        } else if (action == 1) {
            assert(!expected.settledB);
            _settle(ATOM_B,
                _oneFee(expected.amountB, expected.feeB, IEscrowVault.FeeKind.DISPUTE, SELLER_B)
            );
            expected.settledB = true;
        } else if (action == 2) {
            assert(expected.settledA && !expected.paidA);
            _claimFee(ATOM_A, IEscrowVault.FeeKind.DISPUTE);
            expected.paidA = true;
        } else {
            assert(action == 3 && expected.settledB && !expected.paidB);
            _claimFee(ATOM_B, IEscrowVault.FeeKind.DISPUTE);
            expected.paidB = true;
        }
        _assertTwoAtoms(expected);
    }

    function _assertTwoAtoms(TwoAtomExpected memory expected) private view {
        uint256 remainingPrincipalA = expected.settledA ? 0 : expected.amountA;
        uint256 remainingPrincipalB = expected.settledB ? 0 : expected.amountB;
        uint256 unpaidA = expected.settledA && !expected.paidA ? expected.feeA : 0;
        uint256 unpaidB = expected.settledB && !expected.paidB ? expected.feeB : 0;
        uint256 remaining = remainingPrincipalA + remainingPrincipalB + unpaidA + unpaidB;
        uint256 paid = (expected.paidA ? expected.feeA : 0) + (expected.paidB ? expected.feeB : 0);
        uint256 activeEscrows = (expected.settledA ? 0 : 1) + (expected.settledB ? 0 : 1);
        uint256 activeClaims = (expected.settledA && !expected.paidA ? 1 : 0)
            + (expected.settledB && !expected.paidB ? 1 : 0);
        assert(vault.escrowOf(ATOM_A).settled == expected.settledA);
        assert(vault.escrowOf(ATOM_B).settled == expected.settledB);
        assert(vault.escrowOf(ATOM_A).amount == expected.amountA);
        assert(vault.escrowOf(ATOM_B).amount == expected.amountB);
        assert(vault.totalAccounted(address(token)) == remaining);
        assert(vault.totalFeeClaims(address(token)) == unpaidA + unpaidB);
        assert(vault.activeEscrowsForConfig(CONFIG) == activeEscrows);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == activeClaims);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), DISPUTE_WALLET) == unpaidA + unpaidB);
        assert(token.balanceOf(address(vault)) == remaining);
        assert(token.balanceOf(PAYER) == 0);
        assert(token.balanceOf(SELLER_A) == (expected.settledA ? expected.amountA - expected.feeA : 0));
        assert(token.balanceOf(SELLER_B) == (expected.settledB ? expected.amountB - expected.feeB : 0));
        assert(token.balanceOf(DISPUTE_WALLET) == paid);
        assert(vault.isSolvent(address(token)));
        _assertClaim(
            ATOM_A, IEscrowVault.FeeKind.DISPUTE,
            expected.settledA ? expected.feeA : 0, expected.paidA
        );
        _assertClaim(
            ATOM_B, IEscrowVault.FeeKind.DISPUTE,
            expected.settledB ? expected.feeB : 0, expected.paidB
        );
        assert(token.balanceOf(address(vault)) + token.balanceOf(SELLER_A)
            + token.balanceOf(SELLER_B) + token.balanceOf(DISPUTE_WALLET)
            == expected.amountA + expected.amountB);
    }

    function _order(uint8 index) private pure returns (uint8, uint8, uint8, uint8) {
        if (index == 0) return (0, 2, 1, 3);
        if (index == 1) return (0, 1, 2, 3);
        if (index == 2) return (0, 1, 3, 2);
        if (index == 3) return (1, 3, 0, 2);
        if (index == 4) return (1, 0, 3, 2);
        return (1, 0, 2, 3);
    }

    function _assumePositiveFee(uint256 amount, uint256 fee) private pure {
        vm.assume(fee > 0 && fee <= amount);
    }

    function _deposit(bytes32 atomId, uint256 amount) private {
        token.mint(PAYER, amount);
        _depositFromCore(atomId, amount);
    }

    // Intended-success external calls are captured before asserting. Otherwise a custom-error
    // top-level revert could be discarded by a symbolic engine instead of falsifying liveness.
    function _depositFromCore(bytes32 atomId, uint256 amount) private {
        (bool ok,) = core.tryDeposit(
            vault, atomId, CONFIG, address(engine), address(token), BUYER, PAYER, REFUND, amount
        );
        assert(ok);
    }

    function _settle(bytes32 atomId, VaultActorSourceModel.Distribution memory distribution) private {
        (bool ok,) = engine.trySettle(vault, atomId, distribution);
        assert(ok);
    }

    function _claimFee(bytes32 atomId, IEscrowVault.FeeKind kind) private {
        (bool ok,) = address(vault).call(abi.encodeCall(EscrowVault.claimFee, (atomId, kind)));
        assert(ok);
    }

    function _assertNoDeposit(uint256 payerAmount) private view {
        assert(vault.escrowOf(ATOM_A).token == address(0));
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(vault.totalAccounted(address(token)) == 0);
        assert(vault.totalFeeClaims(address(token)) == 0);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == 0);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.COMPANY, 0, false);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.ECOSYSTEM, 0, false);
        _assertClaim(ATOM_A, IEscrowVault.FeeKind.DISPUTE, 0, false);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), COMPANY) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), ECOSYSTEM) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), DISPUTE_WALLET) == 0);
        assert(token.balanceOf(address(vault)) == 0);
        assert(token.balanceOf(PAYER) == payerAmount);
    }

    function _assertDeposited(bytes32 atomId, uint256 amount) private view {
        IEscrowVault.EscrowView memory escrow = vault.escrowOf(atomId);
        assert(escrow.configId == CONFIG && escrow.settlementEngine == address(engine));
        assert(escrow.token == address(token) && escrow.rootBuyer == BUYER);
        assert(escrow.payer == PAYER && escrow.refundBeneficiary == REFUND);
        assert(escrow.amount == amount && !escrow.settled);
    }

    function _assertUnsettled(bytes32 atomId, uint256 amount) private view {
        _assertDeposited(atomId, amount);
        assert(vault.activeEscrowsForConfig(CONFIG) == 1);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == 0);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(vault.totalFeeClaims(address(token)) == 0);
        _assertClaim(atomId, IEscrowVault.FeeKind.COMPANY, 0, false);
        _assertClaim(atomId, IEscrowVault.FeeKind.ECOSYSTEM, 0, false);
        _assertClaim(atomId, IEscrowVault.FeeKind.DISPUTE, 0, false);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), COMPANY) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), ECOSYSTEM) == 0);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), DISPUTE_WALLET) == 0);
        assert(token.balanceOf(address(vault)) == amount);
        assert(token.balanceOf(PAYER) == 0);
        assert(vault.isSolvent(address(token)));
    }

    function _assertSingleUnpaidFee(bytes32 atomId, uint256 fee, IEscrowVault.FeeKind kind)
        private
        view
    {
        _assertClaim(atomId, kind, fee, false);
        assert(vault.escrowOf(atomId).settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(vault.totalAccounted(address(token)) == fee);
        assert(vault.totalFeeClaims(address(token)) == fee);
        assert(vault.activeFeeClaimsForConfig(CONFIG) == 1);
        assert(vault.feeClaimsForRecipient(CONFIG, address(token), _recipient(kind)) == fee);
        assert(token.balanceOf(address(vault)) == fee);
        assert(vault.isSolvent(address(token)));
    }

    function _assertClaim(bytes32 atomId, IEscrowVault.FeeKind kind, uint256 amount, bool paid)
        private
        view
    {
        IEscrowVault.FeeClaimView memory claim = vault.feeClaimOf(atomId, kind);
        assert(claim.amount == amount && claim.claimed == paid);
        if (amount == 0) {
            assert(claim.configId == bytes32(0) && claim.token == address(0));
            assert(claim.recipient == address(0) && !claim.claimed);
        } else {
            assert(claim.configId == CONFIG && claim.token == address(token));
            assert(claim.recipient == _recipient(kind));
        }
    }

    function _oneFee(uint256 amount, uint256 fee, IEscrowVault.FeeKind kind, address seller)
        private
        pure
        returns (VaultActorSourceModel.Distribution memory d)
    {
        d = _emptyDistribution(seller);
        d.sellerOut = amount - fee;
        if (kind == IEscrowVault.FeeKind.COMPANY) d.companyFee = fee;
        else if (kind == IEscrowVault.FeeKind.ECOSYSTEM) d.ecosystemFee = fee;
        else d.disputeFee = fee;
    }

    function _emptyDistribution(address seller)
        private
        pure
        returns (VaultActorSourceModel.Distribution memory d)
    {
        d.buyer = REFUND;
        d.seller = seller;
        d.company = COMPANY;
        d.ecosystem = ECOSYSTEM;
        d.dispute = DISPUTE_WALLET;
    }

    function _recipient(IEscrowVault.FeeKind kind) private pure returns (address) {
        if (kind == IEscrowVault.FeeKind.COMPANY) return COMPANY;
        if (kind == IEscrowVault.FeeKind.ECOSYSTEM) return ECOSYSTEM;
        return DISPUTE_WALLET;
    }

    function _selector(bytes memory reason) private pure returns (bytes4) {
        return reason.length >= 4 ? bytes4(reason) : bytes4(0);
    }
}
