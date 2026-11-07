// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";
import { SafeERC20 } from "openzeppelin-contracts/token/ERC20/utils/SafeERC20.sol";
import { ReentrancyGuard } from "openzeppelin-contracts/utils/ReentrancyGuard.sol";

import { IProtocolConfigRegistry } from "../interfaces/IProtocolConfigRegistry.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @dev This local interface freezes the only core call a SessionExecutor may make.
interface IDelegatedAtomCore {
    function createAndEscrowWithSession(
        bytes32 sessionId,
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata timePolicy,
        ATPTypes.AssetPolicy calldata assetPolicy,
        ATPTypes.ResolutionPolicy calldata resolutionPolicy,
        bytes calldata sellerSignature,
        bytes calldata buyerRootProof,
        bytes calldata sellerRootProof
    ) external returns (bytes32 atomId);
}

interface IAtomCoreConfigView {
    function configRegistry() external view returns (IProtocolConfigRegistry);
}

/// @title SessionExecutor
/// @notice A cloneable, single-session payer that can only call AtomCore.createAndEscrowWithSession.
/// @dev Protocol authority is bound to this executor address. `operator` merely triggers it.
contract SessionExecutor is ReentrancyGuard {
    using SafeERC20 for IERC20;

    bytes4 public constant CREATE_AND_ESCROW_WITH_SESSION_SELECTOR =
        IDelegatedAtomCore.createAndEscrowWithSession.selector;

    address public root;
    address public operator;
    address public core;
    IERC20 public settlementToken;
    bytes32 public sessionId;

    bool private _initialized;

    error AlreadyInitialized();
    error ZeroAddress(bytes32 field);
    error UnauthorizedOperator(address caller);
    error UnauthorizedRoot(address caller);
    error InvalidCoreSelector(bytes4 selector);
    error SessionIdMismatch(bytes32 expected, bytes32 actual);
    error IntentRootMismatch(address expected, address actual);
    error IntentPayerMismatch(address expected, address actual);
    error RefundBeneficiaryMismatch(address expected, address actual);
    error SettlementTokenMismatch(address expected, address actual);
    error ApprovalAmountMismatch(uint256 approvedAmount, uint256 grossValue);
    error EscrowVaultUnavailable(bytes32 configId);
    error TokenSpendMismatch(uint256 expected, uint256 actual);

    event Initialized(
        address indexed root,
        address indexed operator,
        address indexed core,
        address settlementToken,
        bytes32 sessionId
    );
    event CreateExecuted(bytes32 indexed sessionId, uint256 amount, bytes returnData);
    event SweptToRoot(address indexed token, address indexed root, uint256 amount);

    /// @dev Locks the standalone implementation while leaving clone storage uninitialized.
    constructor() {
        _initialized = true;
    }

    function initialize(
        address root_,
        address operator_,
        address core_,
        address settlementToken_,
        bytes32 sessionId_
    ) external {
        if (_initialized) revert AlreadyInitialized();
        if (root_ == address(0)) revert ZeroAddress("root");
        if (operator_ == address(0)) revert ZeroAddress("operator");
        if (core_ == address(0)) revert ZeroAddress("core");
        if (settlementToken_ == address(0)) revert ZeroAddress("settlementToken");
        if (sessionId_ == bytes32(0)) revert ZeroAddress("sessionId");

        _initialized = true;
        root = root_;
        operator = operator_;
        core = core_;
        settlementToken = IERC20(settlementToken_);
        sessionId = sessionId_;

        emit Initialized(root_, operator_, core_, settlementToken_, sessionId_);
    }

    /// @notice Executes the sole allowed core entrypoint with an exact, transient allowance.
    function executeCreate(bytes calldata coreCall, uint256 approvalAmount)
        external
        nonReentrant
        returns (bytes memory returnData)
    {
        if (msg.sender != operator) revert UnauthorizedOperator(msg.sender);

        bytes4 selector;
        if (coreCall.length >= 4) {
            assembly ("memory-safe") {
                selector := calldataload(coreCall.offset)
            }
        }
        if (selector != CREATE_AND_ESCROW_WITH_SESSION_SELECTOR) {
            revert InvalidCoreSelector(selector);
        }

        (bytes32 callSessionId, ATPTypes.AtomIntent memory intent,,,,,,) = abi.decode(
            coreCall[4:],
            (
                bytes32,
                ATPTypes.AtomIntent,
                ATPTypes.TimePolicy,
                ATPTypes.AssetPolicy,
                ATPTypes.ResolutionPolicy,
                bytes,
                bytes,
                bytes
            )
        );
        if (callSessionId != sessionId) revert SessionIdMismatch(sessionId, callSessionId);
        if (intent.rootBuyer != root) revert IntentRootMismatch(root, intent.rootBuyer);
        if (intent.payer != address(this)) {
            revert IntentPayerMismatch(address(this), intent.payer);
        }
        if (intent.refundBeneficiary != root) {
            revert RefundBeneficiaryMismatch(root, intent.refundBeneficiary);
        }
        if (intent.settlementToken != address(settlementToken)) {
            revert SettlementTokenMismatch(address(settlementToken), intent.settlementToken);
        }
        if (approvalAmount != intent.grossValue) {
            revert ApprovalAmountMismatch(approvalAmount, intent.grossValue);
        }

        IProtocolConfigRegistry registry = IAtomCoreConfigView(core).configRegistry();
        address escrowVault = registry.getConfig(intent.configId).escrowVault;
        if (escrowVault == address(0)) revert EscrowVaultUnavailable(intent.configId);

        uint256 balanceBefore = settlementToken.balanceOf(address(this));
        // AtomCore coordinates creation, but EscrowVault is the ERC20 spender that calls
        // transferFrom(payer, vault, amount). The allowance therefore belongs to the
        // config-snapshotted vault rather than to AtomCore itself.
        settlementToken.forceApprove(escrowVault, approvalAmount);

        bool success;
        (success, returnData) = core.call(coreCall);
        if (!success) _bubbleRevert(returnData);

        settlementToken.forceApprove(escrowVault, 0);
        uint256 balanceAfter = settlementToken.balanceOf(address(this));
        uint256 spent = balanceBefore >= balanceAfter ? balanceBefore - balanceAfter : 0;
        if (spent != approvalAmount) revert TokenSpendMismatch(approvalAmount, spent);

        emit CreateExecuted(sessionId, approvalAmount, returnData);
    }

    /// @notice Lets the root reclaim all unused working capital without revoking authority.
    function sweepToRoot() external nonReentrant returns (uint256 amount) {
        if (msg.sender != root) revert UnauthorizedRoot(msg.sender);
        amount = settlementToken.balanceOf(address(this));
        if (amount != 0) settlementToken.safeTransfer(root, amount);
        emit SweptToRoot(address(settlementToken), root, amount);
    }

    function _bubbleRevert(bytes memory revertData) private pure {
        assembly ("memory-safe") {
            revert(add(revertData, 0x20), mload(revertData))
        }
    }
}
