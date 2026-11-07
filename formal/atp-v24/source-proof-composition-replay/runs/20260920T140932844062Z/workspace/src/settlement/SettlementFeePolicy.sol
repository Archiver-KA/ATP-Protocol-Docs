// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ISettlementFeePolicy } from "../interfaces/ISettlementFeePolicy.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPHashing } from "../libraries/ATPHashing.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @notice Classifies supported settlement tokens and produces immutable-per-atom fee snapshots.
/// @dev AtomCore is responsible for storing the returned snapshot before economic commitment.
contract SettlementFeePolicy is AccessControl, IProtocolModule, ISettlementFeePolicy {
    bytes32 public constant POLICY_ADMIN_ROLE = keccak256("POLICY_ADMIN_ROLE");
    bytes32 public constant TOKEN_GUARDIAN_ROLE = keccak256("TOKEN_GUARDIAN_ROLE");

    uint16 public constant SIN_TOTAL_FEE_BPS = 150;
    uint16 public constant STABLECOIN_TOTAL_FEE_BPS = 250;
    uint16 public constant DISPUTE_FEE_BPS = 1500;
    uint16 public constant SELF_SETTLEMENT_FEE_BPS = 500;

    address public immutable override escrowVault;
    address public immutable override sinToken;
    address public immutable override companyTreasury;
    address public immutable override ecosystemTreasury;
    address public immutable override disputeFeeTreasury;

    mapping(address token => TokenStatus status) public override tokenStatus;

    error ZeroAddress();
    error InvalidEscrowVault(address escrowVault);
    error InvalidToken(address token);
    error SINCannotBeStablecoin();
    error UnsupportedSettlementToken(address token);
    error TreasuryCannotBeEscrowVault(address treasury);
    error StablecoinNotEnabled(address token, TokenStatus status);
    error UnauthorizedTokenDisabler(address caller);

    event StablecoinStatusUpdated(
        address indexed token,
        TokenStatus previousStatus,
        TokenStatus newStatus,
        address indexed actor
    );

    constructor(
        address admin,
        address tokenGuardian,
        address escrowVault_,
        address sinToken_,
        address companyTreasury_,
        address ecosystemTreasury_,
        address disputeFeeTreasury_
    ) {
        if (
            admin == address(0) || tokenGuardian == address(0) || escrowVault_ == address(0)
                || sinToken_ == address(0) || companyTreasury_ == address(0)
                || ecosystemTreasury_ == address(0) || disputeFeeTreasury_ == address(0)
        ) revert ZeroAddress();
        if (escrowVault_.code.length == 0) revert InvalidEscrowVault(escrowVault_);
        if (sinToken_.code.length == 0) revert InvalidToken(sinToken_);
        if (companyTreasury_ == escrowVault_) {
            revert TreasuryCannotBeEscrowVault(companyTreasury_);
        }
        if (ecosystemTreasury_ == escrowVault_) {
            revert TreasuryCannotBeEscrowVault(ecosystemTreasury_);
        }
        if (disputeFeeTreasury_ == escrowVault_) {
            revert TreasuryCannotBeEscrowVault(disputeFeeTreasury_);
        }

        escrowVault = escrowVault_;
        sinToken = sinToken_;
        companyTreasury = companyTreasury_;
        ecosystemTreasury = ecosystemTreasury_;
        disputeFeeTreasury = disputeFeeTreasury_;
        tokenStatus[sinToken_] = TokenStatus.ENABLED;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(POLICY_ADMIN_ROLE, admin);
        _grantRole(TOKEN_GUARDIAN_ROLE, tokenGuardian);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Enables one exact, governance-vetted stablecoin address for new Atom creation.
    /// @dev ERC20 bytecode cannot prove non-rebasing, no-fee or no-blocklist semantics. Admission
    ///      therefore remains a governance decision backed by chain-specific review and monitoring.
    function enableStablecoin(address token) external onlyRole(POLICY_ADMIN_ROLE) {
        _validateStablecoin(token);

        TokenStatus previous = tokenStatus[token];
        tokenStatus[token] = TokenStatus.ENABLED;
        emit StablecoinStatusUpdated(token, previous, TokenStatus.ENABLED, msg.sender);
    }

    /// @notice Stops one stablecoin from being admitted into new Atoms.
    /// @dev Existing Atoms retain their fee snapshot and settlement path. The guardian cannot
    ///      enable or re-enable a token.
    function disableStablecoin(address token) external {
        if (!hasRole(POLICY_ADMIN_ROLE, msg.sender) && !hasRole(TOKEN_GUARDIAN_ROLE, msg.sender)) {
            revert UnauthorizedTokenDisabler(msg.sender);
        }
        if (token == sinToken) revert SINCannotBeStablecoin();

        TokenStatus previous = tokenStatus[token];
        if (previous != TokenStatus.ENABLED) revert StablecoinNotEnabled(token, previous);

        tokenStatus[token] = TokenStatus.DISABLED;
        emit StablecoinStatusUpdated(token, previous, TokenStatus.DISABLED, msg.sender);
    }

    function snapshot(address token) public view returns (ATPTypes.FeeSnapshot memory feeSnapshot) {
        ATPTypes.FeeClass feeClass;
        uint16 totalFeeBps;

        if (token == sinToken) {
            feeClass = ATPTypes.FeeClass.SIN;
            totalFeeBps = SIN_TOTAL_FEE_BPS;
        } else if (tokenStatus[token] == TokenStatus.ENABLED) {
            feeClass = ATPTypes.FeeClass.SUPPORTED_STABLECOIN;
            totalFeeBps = STABLECOIN_TOTAL_FEE_BPS;
        } else {
            revert UnsupportedSettlementToken(token);
        }

        feeSnapshot = ATPTypes.FeeSnapshot({
            feeClass: feeClass,
            totalFeeBps: totalFeeBps,
            companyTreasury: companyTreasury,
            ecosystemTreasury: ecosystemTreasury,
            disputeFeeBps: DISPUTE_FEE_BPS,
            selfSettlementFeeBps: SELF_SETTLEMENT_FEE_BPS,
            disputeFeeTreasury: disputeFeeTreasury
        });
    }

    function snapshotHash(address token) external view returns (bytes32) {
        ATPTypes.FeeSnapshot memory feeSnapshot = snapshot(token);
        return ATPHashing.hashFeeSnapshot(feeSnapshot);
    }

    function _validateStablecoin(address token) private view {
        if (token == address(0)) revert ZeroAddress();
        if (token == sinToken) revert SINCannotBeStablecoin();
        if (token.code.length == 0) revert InvalidToken(token);
    }
}
