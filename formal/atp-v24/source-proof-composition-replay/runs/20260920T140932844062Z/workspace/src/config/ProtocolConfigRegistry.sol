// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { ATPTypes } from "../types/ATPTypes.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPHashing } from "../libraries/ATPHashing.sol";
import { IAssetRegistry } from "../interfaces/IAssetRegistry.sol";
import { IEscrowVault } from "../interfaces/IEscrowVault.sol";
import { IProtocolConfigRegistry } from "../interfaces/IProtocolConfigRegistry.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ISettlementFeePolicy } from "../interfaces/ISettlementFeePolicy.sol";

interface IAtomConfigUsage {
    function activeAtomsForConfig(bytes32 configId) external view returns (uint256);
}

interface ISettlementEngineReadback {
    function atomCore() external view returns (address);
    function escrowVault() external view returns (address);
    function assetRegistry() external view returns (address);
    function feePolicy() external view returns (address);
}

interface IAtomCoreReadback {
    function atomCore() external view returns (address);
}

interface IArbitrationCaseManagerReadback {
    function atomCore() external view returns (address);
    function sineraApprovalAuthority() external view returns (address);
    function sineraExecutionAuthority() external view returns (address);
    function caseAuthority() external view returns (address);
    function awardAuthority() external view returns (address);
    function awardCommitteeHash() external view returns (bytes32);
    function authorityProfileHash() external view returns (bytes32);
}

interface IArbitrationAwardAuthorityReadback {
    function threshold() external view returns (uint256);
    function memberCount() external view returns (uint256);
    function memberAt(uint256 index) external view returns (address);
    function committeeHash() external view returns (bytes32);
}

interface IAccessControlReadback {
    function hasRole(bytes32 role, address account) external view returns (bool);
}

/// @notice Append-only module configuration registry. Activated entries are immutable.
contract ProtocolConfigRegistry is AccessControl, IProtocolConfigRegistry, IProtocolModule {
    bytes32 public constant GOVERNANCE_ROLE = keccak256("GOVERNANCE_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");
    bytes32 public constant CONFIG_ID_DOMAIN = ATPConstants.CONFIG_ID_DOMAIN;

    struct ConfigInput {
        address escrowVault;
        address assetRegistry;
        address feePolicy;
        address settlementEngine;
        address delegationManager;
        address arbitrationCaseManager;
        bytes32 authorityProfileHash;
    }

    error ZeroAddress();
    error AtomCoreAlreadySet();
    error InvalidModule(address module);
    error ModuleVersionMismatch(address module);
    error ConfigAlreadyExists(bytes32 configId);
    error ConfigNotFound(bytes32 configId);
    error ConfigNotSettleOnly(bytes32 configId);
    error ConfigStillInUse(
        bytes32 configId, uint256 activeAtoms, uint256 escrows, uint256 locks, uint256 feeClaims
    );
    error ModuleBindingMismatch(address module);
    error InvalidAuthorityProfile(bytes32 authorityProfileHash);
    error RoleWiringMissing(address module, bytes32 role, address account);

    event AtomCoreBound(address indexed atomCore);
    event ConfigRegistered(bytes32 indexed configId, ConfigInput modules);
    event ConfigActivated(bytes32 indexed configId, bytes32 indexed previousConfigId);
    event ConfigRetired(bytes32 indexed configId);

    mapping(bytes32 configId => ModuleConfig config) private _configs;

    bytes32 public override activeConfigId;
    address public atomCore;

    constructor(address admin, address governance) {
        if (admin == address(0) || governance == address(0)) revert ZeroAddress();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(GOVERNANCE_ROLE, governance);
        _grantRole(PAUSER_ROLE, governance);
        _setRoleAdmin(PAUSER_ROLE, GOVERNANCE_ROLE);
    }

    function protocolVersion() external pure override returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function canPauseCreation(address account) external view returns (bool) {
        return hasRole(PAUSER_ROLE, account) || hasRole(GOVERNANCE_ROLE, account);
    }

    function canUnpauseCreation(address account) external view returns (bool) {
        return hasRole(GOVERNANCE_ROLE, account);
    }

    function bindAtomCore(address atomCore_) external onlyRole(GOVERNANCE_ROLE) {
        if (atomCore_ == address(0) || atomCore_.code.length == 0) revert ZeroAddress();
        if (atomCore != address(0)) revert AtomCoreAlreadySet();
        atomCore = atomCore_;
        emit AtomCoreBound(atomCore_);
    }

    function computeConfigId(ConfigInput calldata input) public view returns (bytes32) {
        return ATPHashing.hashConfigId(
            block.chainid,
            atomCore,
            input.escrowVault,
            input.assetRegistry,
            input.feePolicy,
            input.settlementEngine,
            input.delegationManager,
            input.arbitrationCaseManager,
            input.authorityProfileHash
        );
    }

    function registerConfig(ConfigInput calldata input)
        external
        onlyRole(GOVERNANCE_ROLE)
        returns (bytes32 configId)
    {
        if (atomCore == address(0)) revert ZeroAddress();
        _requireModule(input.escrowVault);
        _requireModule(input.assetRegistry);
        _requireModule(input.feePolicy);
        _requireModule(input.settlementEngine);
        _requireModule(input.delegationManager);
        _requireModule(input.arbitrationCaseManager);
        if (input.authorityProfileHash == bytes32(0)) {
            revert InvalidAuthorityProfile(input.authorityProfileHash);
        }

        configId = computeConfigId(input);
        if (_configs[configId].status != ATPTypes.ConfigStatus.NONE) {
            revert ConfigAlreadyExists(configId);
        }
        _configs[configId] = ModuleConfig({
            escrowVault: input.escrowVault,
            assetRegistry: input.assetRegistry,
            feePolicy: input.feePolicy,
            settlementEngine: input.settlementEngine,
            delegationManager: input.delegationManager,
            arbitrationCaseManager: input.arbitrationCaseManager,
            authorityProfileHash: input.authorityProfileHash,
            status: ATPTypes.ConfigStatus.SETTLE_ONLY
        });
        emit ConfigRegistered(configId, input);
    }

    function activateConfig(bytes32 configId) external onlyRole(GOVERNANCE_ROLE) {
        ModuleConfig storage next = _configs[configId];
        if (next.status != ATPTypes.ConfigStatus.SETTLE_ONLY) {
            revert ConfigNotSettleOnly(configId);
        }
        _validateBindingsAndRoles(next);
        bytes32 previous = activeConfigId;
        if (previous != bytes32(0)) {
            _configs[previous].status = ATPTypes.ConfigStatus.SETTLE_ONLY;
        }
        next.status = ATPTypes.ConfigStatus.ACTIVE;
        activeConfigId = configId;
        emit ConfigActivated(configId, previous);
    }

    function retireConfig(bytes32 configId) external onlyRole(GOVERNANCE_ROLE) {
        ModuleConfig storage config = _configs[configId];
        if (config.status != ATPTypes.ConfigStatus.SETTLE_ONLY) {
            revert ConfigNotSettleOnly(configId);
        }
        uint256 atoms = IAtomConfigUsage(atomCore).activeAtomsForConfig(configId);
        uint256 escrows = IEscrowVault(config.escrowVault).activeEscrowsForConfig(configId);
        uint256 locks = IAssetRegistry(config.assetRegistry).activeLocksForConfig(configId);
        uint256 feeClaims = IEscrowVault(config.escrowVault).activeFeeClaimsForConfig(configId);
        if (atoms != 0 || escrows != 0 || locks != 0 || feeClaims != 0) {
            revert ConfigStillInUse(configId, atoms, escrows, locks, feeClaims);
        }
        config.status = ATPTypes.ConfigStatus.RETIRED;
        emit ConfigRetired(configId);
    }

    function getConfig(bytes32 configId)
        external
        view
        override
        returns (ModuleConfig memory config)
    {
        config = _configs[configId];
        if (config.status == ATPTypes.ConfigStatus.NONE) revert ConfigNotFound(configId);
    }

    function _requireModule(address module) private view {
        if (module == address(0) || module.code.length == 0) revert InvalidModule(module);
        try IProtocolModule(module).protocolVersion() returns (string memory version) {
            if (keccak256(bytes(version)) != keccak256(bytes(ATPConstants.PROTOCOL_VERSION))) {
                revert ModuleVersionMismatch(module);
            }
        } catch {
            revert InvalidModule(module);
        }
    }

    function _validateBindingsAndRoles(ModuleConfig storage config) private view {
        ISettlementEngineReadback engine = ISettlementEngineReadback(config.settlementEngine);
        if (
            engine.atomCore() != atomCore || engine.escrowVault() != config.escrowVault
                || engine.assetRegistry() != config.assetRegistry
                || engine.feePolicy() != config.feePolicy
        ) revert ModuleBindingMismatch(config.settlementEngine);
        if (IAtomCoreReadback(config.escrowVault).atomCore() != atomCore) {
            revert ModuleBindingMismatch(config.escrowVault);
        }
        if (IAtomCoreReadback(config.assetRegistry).atomCore() != atomCore) {
            revert ModuleBindingMismatch(config.assetRegistry);
        }
        if (IAtomCoreReadback(config.delegationManager).atomCore() != atomCore) {
            revert ModuleBindingMismatch(config.delegationManager);
        }
        _validateAuthorityProfile(config);
        ISettlementFeePolicy feePolicy = ISettlementFeePolicy(config.feePolicy);
        if (
            feePolicy.escrowVault() != config.escrowVault
                || feePolicy.companyTreasury() == config.escrowVault
                || feePolicy.ecosystemTreasury() == config.escrowVault
                || feePolicy.disputeFeeTreasury() == address(0)
                || feePolicy.disputeFeeTreasury() == config.escrowVault
        ) {
            revert ModuleBindingMismatch(config.feePolicy);
        }

        _requireRole(config.escrowVault, keccak256("DEPOSITOR_ROLE"), atomCore);
        _requireRole(config.assetRegistry, keccak256("RESERVER_ROLE"), atomCore);
        _requireRole(config.delegationManager, keccak256("CONSUMER_ROLE"), atomCore);
    }

    function _validateAuthorityProfile(ModuleConfig storage config) private view {
        IArbitrationCaseManagerReadback manager =
            IArbitrationCaseManagerReadback(config.arbitrationCaseManager);
        if (manager.atomCore() != atomCore) {
            revert ModuleBindingMismatch(config.arbitrationCaseManager);
        }

        ATPTypes.AuthorityProfile memory profile = ATPTypes.AuthorityProfile({
            sineraApprovalAuthority: manager.sineraApprovalAuthority(),
            sineraExecutionAuthority: manager.sineraExecutionAuthority(),
            caseAuthority: manager.caseAuthority(),
            awardAuthority: manager.awardAuthority(),
            awardCommitteeHash: manager.awardCommitteeHash()
        });
        if (
            profile.sineraApprovalAuthority == address(0)
                || profile.sineraExecutionAuthority == address(0)
                || profile.caseAuthority == address(0) || profile.awardAuthority == address(0)
                || profile.sineraApprovalAuthority == profile.sineraExecutionAuthority
                || profile.sineraApprovalAuthority == profile.caseAuthority
                || profile.sineraExecutionAuthority == profile.caseAuthority
                || profile.awardAuthority == profile.sineraApprovalAuthority
                || profile.awardAuthority == profile.sineraExecutionAuthority
                || profile.awardAuthority == profile.caseAuthority
                || profile.sineraApprovalAuthority.code.length == 0
                || profile.sineraExecutionAuthority.code.length == 0
                || profile.caseAuthority.code.length == 0 || profile.awardAuthority.code.length == 0
        ) revert InvalidAuthorityProfile(config.authorityProfileHash);

        _validateAwardCommittee(profile, config.authorityProfileHash);

        bytes32 computedProfileHash = ATPHashing.hashAuthorityProfile(profile);
        if (
            computedProfileHash != config.authorityProfileHash
                || manager.authorityProfileHash() != config.authorityProfileHash
        ) revert ModuleBindingMismatch(config.arbitrationCaseManager);
    }

    function _validateAwardCommittee(ATPTypes.AuthorityProfile memory profile, bytes32 profileHash)
        private
        view
    {
        _requireModule(profile.awardAuthority);
        IArbitrationAwardAuthorityReadback authority =
            IArbitrationAwardAuthorityReadback(profile.awardAuthority);
        if (authority.threshold() != 2 || authority.memberCount() != 3) {
            revert InvalidAuthorityProfile(profileHash);
        }
        address first = authority.memberAt(0);
        address second = authority.memberAt(1);
        address third = authority.memberAt(2);
        if (
            first == address(0) || second == address(0) || third == address(0) || first == second
                || first == third || second == third || first == profile.awardAuthority
                || second == profile.awardAuthority || third == profile.awardAuthority
        ) revert InvalidAuthorityProfile(profileHash);

        bytes32 computedCommitteeHash = keccak256(
            abi.encode(
                keccak256(
                    "ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)"
                ),
                first,
                second,
                third,
                uint256(2)
            )
        );
        if (
            computedCommitteeHash != profile.awardCommitteeHash
                || authority.committeeHash() != computedCommitteeHash
        ) revert InvalidAuthorityProfile(profileHash);
    }

    function _requireRole(address module, bytes32 role, address account) private view {
        if (!IAccessControlReadback(module).hasRole(role, account)) {
            revert RoleWiringMissing(module, role, account);
        }
    }
}
