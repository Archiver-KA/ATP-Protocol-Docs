// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";
import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";
import { SafeERC20 } from "openzeppelin-contracts/token/ERC20/utils/SafeERC20.sol";
import { ReentrancyGuard } from "openzeppelin-contracts/utils/ReentrancyGuard.sol";

import { IEscrowVault } from "../interfaces/IEscrowVault.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";

/// @notice ERC20 custody and per-atom escrow accounting for ATP.
contract EscrowVault is AccessControl, ReentrancyGuard, IEscrowVault, IProtocolModule {
    using SafeERC20 for IERC20;

    bytes32 public constant DEPOSITOR_ROLE = keccak256("DEPOSITOR_ROLE");
    /// @dev Legacy identifier only; settlement authorization is the escrow's exact Engine.
    bytes32 public constant SETTLER_ROLE = keccak256("SETTLER_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    mapping(bytes32 atomId => EscrowView escrow) private _escrows;
    mapping(bytes32 atomId => mapping(FeeKind kind => FeeClaimView claim)) private _feeClaims;
    mapping(bytes32 configId => uint256 activeCount) public override activeEscrowsForConfig;
    mapping(bytes32 configId => uint256 activeCount) public override activeFeeClaimsForConfig;
    mapping(address token => uint256 amount) public override totalAccounted;
    mapping(address token => uint256 amount) public override totalFeeClaims;
    mapping(
        bytes32 configId => mapping(address token => mapping(address recipient => uint256 amount))
    )
        public
        override feeClaimsForRecipient;

    address public immutable atomCore;

    error ZeroAddress();
    error InvalidIdentifier();
    error ZeroAmount();
    error EscrowAlreadyExists(bytes32 atomId);
    error EscrowNotFound(bytes32 atomId);
    error EscrowAlreadySettled(bytes32 atomId);
    error ExactDepositRequired(uint256 expected, uint256 received);
    error ExactPayerDebitRequired(uint256 expected, uint256 debited);
    error ExactPayoutRequired(
        address recipient, uint256 expected, uint256 vaultDebited, uint256 recipientCredited
    );
    error DistributionMismatch(uint256 escrowed, uint256 distributed);
    error InvalidRecipient(address recipient);
    error InsufficientExcess(uint256 requested, uint256 available);
    error InsolventToken(address token, uint256 balance, uint256 accounted);
    error UnauthorizedAtomCore(address caller);
    error UnauthorizedSettlementEngine(address expected, address caller);
    error FeeClaimNotFound(bytes32 atomId, FeeKind kind);
    error FeeClaimAlreadyPaid(bytes32 atomId, FeeKind kind);

    event EscrowDeposited(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        address indexed token,
        address settlementEngine,
        address rootBuyer,
        address payer,
        address refundBeneficiary,
        uint256 amount
    );
    event EscrowSettled(
        bytes32 indexed atomId,
        address indexed token,
        uint256 buyerOut,
        uint256 sellerOut,
        uint256 companyFee,
        uint256 ecosystemFee,
        uint256 heldDisputeFee
    );
    event DisputeFeeHeld(
        bytes32 indexed atomId, address indexed token, address indexed feeTreasury, uint256 amount
    );
    event FeeClaimCreated(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        address indexed token,
        FeeKind kind,
        address recipient,
        uint256 amount
    );
    event FeeClaimPaid(
        bytes32 indexed atomId,
        bytes32 indexed configId,
        address indexed token,
        FeeKind kind,
        address recipient,
        uint256 amount
    );
    event ExcessWithdrawn(address indexed token, address indexed recipient, uint256 amount);

    constructor(address admin, address atomCore_) {
        if (admin == address(0) || atomCore_ == address(0)) revert ZeroAddress();
        atomCore = atomCore_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function deposit(
        bytes32 atomId,
        bytes32 configId,
        address settlementEngine,
        address token,
        address rootBuyer,
        address payer,
        address refundBeneficiary,
        uint256 amount
    ) external onlyRole(DEPOSITOR_ROLE) nonReentrant {
        if (msg.sender != atomCore) revert UnauthorizedAtomCore(msg.sender);
        if (atomId == bytes32(0) || configId == bytes32(0)) {
            revert InvalidIdentifier();
        }
        if (
            settlementEngine == address(0) || token == address(0) || rootBuyer == address(0)
                || payer == address(0) || refundBeneficiary == address(0)
        ) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        if (_escrows[atomId].token != address(0)) revert EscrowAlreadyExists(atomId);

        IERC20 settlementToken = IERC20(token);
        uint256 balanceBefore = settlementToken.balanceOf(address(this));
        uint256 payerBalanceBefore = settlementToken.balanceOf(payer);
        settlementToken.safeTransferFrom(payer, address(this), amount);
        uint256 balanceAfter = settlementToken.balanceOf(address(this));
        uint256 payerBalanceAfter = settlementToken.balanceOf(payer);
        uint256 received = balanceAfter >= balanceBefore ? balanceAfter - balanceBefore : 0;
        if (received != amount) revert ExactDepositRequired(amount, received);
        uint256 payerDebited =
            payerBalanceBefore >= payerBalanceAfter ? payerBalanceBefore - payerBalanceAfter : 0;
        if (payerDebited != amount) revert ExactPayerDebitRequired(amount, payerDebited);

        uint256 accountedAfter = totalAccounted[token] + amount;
        if (balanceAfter < accountedAfter) {
            revert InsolventToken(token, balanceAfter, accountedAfter);
        }

        _escrows[atomId] = EscrowView({
            configId: configId,
            settlementEngine: settlementEngine,
            token: token,
            rootBuyer: rootBuyer,
            payer: payer,
            refundBeneficiary: refundBeneficiary,
            amount: amount,
            settled: false
        });
        activeEscrowsForConfig[configId] += 1;
        totalAccounted[token] = accountedAfter;

        emit EscrowDeposited(
            atomId, configId, token, settlementEngine, rootBuyer, payer, refundBeneficiary, amount
        );
    }

    function settle(
        bytes32 atomId,
        address buyerRecipient,
        uint256 buyerOut,
        address sellerRecipient,
        uint256 sellerOut,
        address companyTreasury,
        uint256 companyFee,
        address ecosystemTreasury,
        uint256 ecosystemFee,
        address disputeFeeTreasury,
        uint256 heldDisputeFee
    ) external nonReentrant {
        EscrowView storage escrow = _escrows[atomId];
        if (escrow.token == address(0)) revert EscrowNotFound(atomId);
        if (escrow.settled) revert EscrowAlreadySettled(atomId);
        if (msg.sender != escrow.settlementEngine) {
            revert UnauthorizedSettlementEngine(escrow.settlementEngine, msg.sender);
        }

        uint256 distributed = buyerOut + sellerOut + companyFee + ecosystemFee + heldDisputeFee;
        if (distributed != escrow.amount) {
            revert DistributionMismatch(escrow.amount, distributed);
        }

        _validateRecipient(buyerRecipient, buyerOut);
        _validateRecipient(sellerRecipient, sellerOut);
        _validateRecipient(companyTreasury, companyFee);
        _validateRecipient(ecosystemTreasury, ecosystemFee);
        _validateRecipient(disputeFeeTreasury, heldDisputeFee);

        IERC20 settlementToken = IERC20(escrow.token);
        _requireSolvent(settlementToken);

        escrow.settled = true;
        activeEscrowsForConfig[escrow.configId] -= 1;
        // Unpaid fees remain fully accounted custody, independently of terminal Atom escrow.
        totalAccounted[escrow.token] -= buyerOut + sellerOut;
        _createFeeClaim(atomId, escrow, FeeKind.COMPANY, companyTreasury, companyFee);
        _createFeeClaim(atomId, escrow, FeeKind.ECOSYSTEM, ecosystemTreasury, ecosystemFee);
        _createFeeClaim(atomId, escrow, FeeKind.DISPUTE, disputeFeeTreasury, heldDisputeFee);

        _transferExactIfNonZero(settlementToken, buyerRecipient, buyerOut);
        _transferExactIfNonZero(settlementToken, sellerRecipient, sellerOut);
        _requireSolvent(settlementToken);

        emit EscrowSettled(
            atomId, escrow.token, buyerOut, sellerOut, companyFee, ecosystemFee, heldDisputeFee
        );
    }

    /// @notice Pays one fee leg to its fixed recipient without requiring a keeper or admin role.
    /// @dev A failed token transfer reverts this claim only. Atom finality and other fee legs
    ///      remain independent; effects precede callbacks and every payout checks exact deltas.
    function claimFee(bytes32 atomId, FeeKind kind) external nonReentrant {
        FeeClaimView storage claim = _feeClaims[atomId][kind];
        if (claim.amount == 0) revert FeeClaimNotFound(atomId, kind);
        if (claim.claimed) revert FeeClaimAlreadyPaid(atomId, kind);

        IERC20 token = IERC20(claim.token);
        _requireSolvent(token);
        claim.claimed = true;
        activeFeeClaimsForConfig[claim.configId] -= 1;
        totalFeeClaims[claim.token] -= claim.amount;
        feeClaimsForRecipient[claim.configId][claim.token][claim.recipient] -= claim.amount;
        totalAccounted[claim.token] -= claim.amount;

        _transferExactIfNonZero(token, claim.recipient, claim.amount);
        _requireSolvent(token);
        emit FeeClaimPaid(atomId, claim.configId, claim.token, kind, claim.recipient, claim.amount);
        if (kind == FeeKind.DISPUTE) {
            emit DisputeFeeHeld(atomId, claim.token, claim.recipient, claim.amount);
        }
    }

    function emergencyWithdrawExcess(address token, address recipient, uint256 amount)
        external
        onlyRole(EMERGENCY_ROLE)
        nonReentrant
    {
        if (token == address(0) || recipient == address(0) || recipient == address(this)) {
            revert InvalidRecipient(recipient);
        }
        if (amount == 0) revert ZeroAmount();

        uint256 balance = IERC20(token).balanceOf(address(this));
        uint256 accounted = totalAccounted[token];
        if (balance < accounted) revert InsolventToken(token, balance, accounted);
        uint256 excess = balance - accounted;
        if (amount > excess) revert InsufficientExcess(amount, excess);

        IERC20 settlementToken = IERC20(token);
        _transferExactIfNonZero(settlementToken, recipient, amount);
        _requireSolvent(settlementToken);
        emit ExcessWithdrawn(token, recipient, amount);
    }

    function escrowOf(bytes32 atomId) external view returns (EscrowView memory) {
        return _escrows[atomId];
    }

    function feeClaimOf(bytes32 atomId, FeeKind kind) external view returns (FeeClaimView memory) {
        return _feeClaims[atomId][kind];
    }

    function excessBalance(address token) external view returns (uint256) {
        uint256 balance = IERC20(token).balanceOf(address(this));
        uint256 accounted = totalAccounted[token];
        return balance > accounted ? balance - accounted : 0;
    }

    function isSolvent(address token) external view returns (bool) {
        return IERC20(token).balanceOf(address(this)) >= totalAccounted[token];
    }

    function _validateRecipient(address recipient, uint256 amount) private view {
        if (amount != 0 && (recipient == address(0) || recipient == address(this))) {
            revert InvalidRecipient(recipient);
        }
    }

    function _createFeeClaim(
        bytes32 atomId,
        EscrowView storage escrow,
        FeeKind kind,
        address recipient,
        uint256 amount
    ) private {
        if (amount == 0) return;
        _feeClaims[atomId][kind] = FeeClaimView({
            configId: escrow.configId,
            token: escrow.token,
            recipient: recipient,
            amount: amount,
            claimed: false
        });
        activeFeeClaimsForConfig[escrow.configId] += 1;
        totalFeeClaims[escrow.token] += amount;
        feeClaimsForRecipient[escrow.configId][escrow.token][recipient] += amount;
        emit FeeClaimCreated(atomId, escrow.configId, escrow.token, kind, recipient, amount);
    }

    function _transferExactIfNonZero(IERC20 token, address recipient, uint256 amount) private {
        if (amount == 0) return;

        uint256 vaultBalanceBefore = token.balanceOf(address(this));
        uint256 recipientBalanceBefore = token.balanceOf(recipient);
        token.safeTransfer(recipient, amount);
        uint256 vaultBalanceAfter = token.balanceOf(address(this));
        uint256 recipientBalanceAfter = token.balanceOf(recipient);

        uint256 vaultDebited =
            vaultBalanceBefore >= vaultBalanceAfter ? vaultBalanceBefore - vaultBalanceAfter : 0;
        uint256 recipientCredited = recipientBalanceAfter >= recipientBalanceBefore
            ? recipientBalanceAfter - recipientBalanceBefore
            : 0;
        if (vaultDebited != amount || recipientCredited != amount) {
            revert ExactPayoutRequired(recipient, amount, vaultDebited, recipientCredited);
        }
    }

    function _requireSolvent(IERC20 token) private view {
        address tokenAddress = address(token);
        uint256 balance = token.balanceOf(address(this));
        uint256 accounted = totalAccounted[tokenAddress];
        if (balance < accounted) revert InsolventToken(tokenAddress, balance, accounted);
    }
}
