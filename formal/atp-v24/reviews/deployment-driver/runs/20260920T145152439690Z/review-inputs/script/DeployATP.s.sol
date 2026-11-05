// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Script } from "forge-std/Script.sol";

import { AccessControl } from "openzeppelin-contracts/access/AccessControl.sol";

import { AssetRegistry } from "../src/asset/AssetRegistry.sol";
import { TimeExecutor } from "../src/automation/TimeExecutor.sol";
import { ProtocolConfigRegistry } from "../src/config/ProtocolConfigRegistry.sol";
import { AtomCore } from "../src/core/AtomCore.sol";
import { IntentValidator } from "../src/core/IntentValidator.sol";
import { DelegationManager } from "../src/delegation/DelegationManager.sol";
import { SessionExecutorFactory } from "../src/delegation/SessionExecutorFactory.sol";
import { IAssetRegistry } from "../src/interfaces/IAssetRegistry.sol";
import { IEscrowVault } from "../src/interfaces/IEscrowVault.sol";
import { IProtocolConfigRegistry } from "../src/interfaces/IProtocolConfigRegistry.sol";
import { IProtocolModule } from "../src/interfaces/IProtocolModule.sol";
import { ISettlementFeePolicy } from "../src/interfaces/ISettlementFeePolicy.sol";
import { ATPTypes } from "../src/types/ATPTypes.sol";
import { ATPConstants } from "../src/libraries/ATPConstants.sol";
import { ATPHashing } from "../src/libraries/ATPHashing.sol";
import { ATPMetadataRegistry } from "../src/metadata/ATPMetadataRegistry.sol";
import { ATPReceipt } from "../src/receipt/ATPReceipt.sol";
import { ArbitrationCaseManager } from "../src/resolution/ArbitrationCaseManager.sol";
import { ArbitrationAwardAuthority } from "../src/resolution/ArbitrationAwardAuthority.sol";
import { EscrowVault } from "../src/settlement/EscrowVault.sol";
import { SettlementEngine } from "../src/settlement/SettlementEngine.sol";
import { SettlementFeePolicy } from "../src/settlement/SettlementFeePolicy.sol";
import { SIN } from "../src/token/SIN.sol";

/// @notice Deploys an isolated ATP stack and removes every protocol role from the broadcaster.
/// @dev The authority addresses must not equal the broadcaster. Use a Safe/timelock or other
///      separately controlled address for each production authority.
contract DeployATP is Script {
    string private constant PROTOCOL_VERSION = ATPConstants.PROTOCOL_VERSION;

    struct DeployParams {
        address admin;
        address governance;
        address pauser;
        address issuer;
        address emergency;
        address sinInitialHolder;
        uint256 sinInitialSupply;
        address companyTreasury;
        address ecosystemTreasury;
        address disputeFeeTreasury;
        address usdt;
        address usdc;
        address sineraApprovalAuthority;
        address sineraExecutionAuthority;
        address caseAuthority;
        address awardMember1;
        address awardMember2;
        address awardMember3;
    }

    struct Deployment {
        SIN sin;
        IntentValidator intentValidator;
        ProtocolConfigRegistry configRegistry;
        AtomCore atomCore;
        SettlementFeePolicy feePolicy;
        EscrowVault escrowVault;
        AssetRegistry assetRegistry;
        DelegationManager delegationManager;
        ArbitrationCaseManager arbitrationCaseManager;
        ArbitrationAwardAuthority awardAuthority;
        SettlementEngine settlementEngine;
        TimeExecutor timeExecutor;
        ATPReceipt receipt;
        ATPMetadataRegistry metadataRegistry;
        SessionExecutorFactory executorFactory;
        address executorImplementation;
        bytes32 configId;
    }

    error ZeroInput(bytes32 field);
    error UnexpectedChain(uint256 expected, uint256 actual);
    error UnexpectedDeployer(address expected, address actual);
    error DeployerCannotRetainAuthority(address deployer);
    error ReadbackFailed(bytes32 check);

    function run() external returns (Deployment memory deployment) {
        uint256 privateKey = vm.envUint("DEPLOYER_PRIVATE_KEY");
        address deployer = vm.addr(privateKey);
        uint256 expectedChainId = vm.envUint("EXPECTED_CHAIN_ID");
        address expectedDeployer = vm.envAddress("EXPECTED_DEPLOYER");
        _validateExecutionContext(expectedChainId, expectedDeployer, deployer);
        DeployParams memory params = DeployParams({
            admin: vm.envAddress("ATP_ADMIN"),
            governance: vm.envAddress("ATP_GOVERNANCE"),
            pauser: vm.envAddress("ATP_PAUSER"),
            issuer: vm.envAddress("ATP_ISSUER"),
            emergency: vm.envAddress("ATP_EMERGENCY"),
            sinInitialHolder: vm.envAddress("SIN_INITIAL_HOLDER"),
            sinInitialSupply: vm.envUint("SIN_INITIAL_SUPPLY"),
            companyTreasury: vm.envAddress("ATP_COMPANY_TREASURY"),
            ecosystemTreasury: vm.envAddress("ATP_ECOSYSTEM_TREASURY"),
            disputeFeeTreasury: vm.envAddress("ATP_DISPUTE_FEE_TREASURY"),
            usdt: vm.envAddress("ATP_USDT"),
            usdc: vm.envAddress("ATP_USDC"),
            sineraApprovalAuthority: vm.envAddress("ATP_SINERA_APPROVAL_AUTHORITY"),
            sineraExecutionAuthority: vm.envAddress("ATP_SINERA_EXECUTION_AUTHORITY"),
            caseAuthority: vm.envAddress("ATP_CASE_AUTHORITY"),
            awardMember1: vm.envAddress("ATP_AWARD_MEMBER_1"),
            awardMember2: vm.envAddress("ATP_AWARD_MEMBER_2"),
            awardMember3: vm.envAddress("ATP_AWARD_MEMBER_3")
        });

        vm.startBroadcast(privateKey);
        deployment = _deploy(params, deployer);
        vm.stopBroadcast();
    }

    function _validateExecutionContext(
        uint256 expectedChainId,
        address expectedDeployer,
        address deployer
    ) internal view {
        if (block.chainid != expectedChainId) {
            revert UnexpectedChain(expectedChainId, block.chainid);
        }
        if (deployer != expectedDeployer) {
            revert UnexpectedDeployer(expectedDeployer, deployer);
        }
    }

    /// @dev Kept internal so the deployment smoke-test can exercise the exact production path.
    function _deploy(DeployParams memory params, address deployer)
        internal
        returns (Deployment memory deployment)
    {
        _validateInputs(params, deployer);

        // 1. Economic asset and stateless validation boundary.
        deployment.sin = new SIN(params.sinInitialHolder, params.sinInitialSupply);
        deployment.intentValidator = new IntentValidator();

        // 2. Registry/core cycle is resolved by the registry's one-time bind.
        deployment.configRegistry = new ProtocolConfigRegistry(deployer, deployer);
        deployment.atomCore =
            new AtomCore(address(deployment.configRegistry), address(deployment.intentValidator));
        deployment.configRegistry.bindAtomCore(address(deployment.atomCore));
        // No public creation is permitted between config activation and independent post-broadcast
        // verification. Final governance must deliberately unpause the verified deployment.
        deployment.atomCore.pauseCreation();

        // 3. Config-snapshotted modules. Constructors bind immutable backlinks where required.
        deployment.escrowVault = new EscrowVault(deployer, address(deployment.atomCore));
        deployment.feePolicy = new SettlementFeePolicy(
            deployer,
            params.pauser,
            address(deployment.escrowVault),
            address(deployment.sin),
            params.companyTreasury,
            params.ecosystemTreasury,
            params.disputeFeeTreasury
        );
        deployment.assetRegistry = new AssetRegistry(deployer, address(deployment.atomCore));
        deployment.delegationManager = new DelegationManager(deployer, address(deployment.atomCore));
        deployment.awardAuthority = new ArbitrationAwardAuthority(
            params.awardMember1, params.awardMember2, params.awardMember3
        );
        deployment.arbitrationCaseManager = new ArbitrationCaseManager(
            address(deployment.atomCore),
            params.sineraApprovalAuthority,
            params.sineraExecutionAuthority,
            params.caseAuthority,
            address(deployment.awardAuthority)
        );
        deployment.settlementEngine = new SettlementEngine(
            deployer,
            address(deployment.atomCore),
            IEscrowVault(address(deployment.escrowVault)),
            IAssetRegistry(address(deployment.assetRegistry)),
            ISettlementFeePolicy(address(deployment.feePolicy))
        );

        // 4. Optional projections/adapters never sit on the settlement critical path.
        deployment.timeExecutor = new TimeExecutor(address(deployment.atomCore));
        deployment.metadataRegistry = new ATPMetadataRegistry(address(deployment.atomCore));
        deployment.receipt =
            new ATPReceipt(address(deployment.atomCore), address(deployment.metadataRegistry));
        deployment.executorFactory = new SessionExecutorFactory(
            address(deployment.atomCore), address(deployment.delegationManager)
        );
        deployment.executorImplementation = deployment.executorFactory.implementation();

        deployment.feePolicy.enableStablecoin(params.usdt);
        deployment.feePolicy.enableStablecoin(params.usdc);

        // 5. Exact contract-to-contract authorities.
        deployment.escrowVault
            .grantRole(deployment.escrowVault.DEPOSITOR_ROLE(), address(deployment.atomCore));
        deployment.assetRegistry
            .grantRole(deployment.assetRegistry.RESERVER_ROLE(), address(deployment.atomCore));
        deployment.delegationManager
            .grantRole(deployment.delegationManager.CONSUMER_ROLE(), address(deployment.atomCore));

        // ArbitrationCaseManager uses an immutable exact Core and immutable config-bound authority
        // profile. It has no AccessControl admin or revocable Core role.
        deployment.assetRegistry.grantRole(deployment.assetRegistry.ISSUER_ROLE(), params.issuer);
        deployment.escrowVault.grantRole(deployment.escrowVault.EMERGENCY_ROLE(), params.emergency);

        // 6. Register and activate only after all immutable/backlink wiring exists.
        ProtocolConfigRegistry.ConfigInput memory modules = ProtocolConfigRegistry.ConfigInput({
            escrowVault: address(deployment.escrowVault),
            assetRegistry: address(deployment.assetRegistry),
            feePolicy: address(deployment.feePolicy),
            settlementEngine: address(deployment.settlementEngine),
            delegationManager: address(deployment.delegationManager),
            arbitrationCaseManager: address(deployment.arbitrationCaseManager),
            authorityProfileHash: deployment.arbitrationCaseManager.authorityProfileHash()
        });
        deployment.configId = deployment.configRegistry.registerConfig(modules);
        deployment.configRegistry.activateConfig(deployment.configId);

        // 7. Handoff human/governance authorities before removing the temporary deployer.
        deployment.configRegistry
            .grantRole(deployment.configRegistry.GOVERNANCE_ROLE(), params.governance);
        deployment.configRegistry.grantRole(deployment.configRegistry.PAUSER_ROLE(), params.pauser);
        deployment.feePolicy.grantRole(deployment.feePolicy.POLICY_ADMIN_ROLE(), params.governance);

        _grantDefaultAdmin(deployment.configRegistry, params.admin);
        _grantDefaultAdmin(deployment.feePolicy, params.admin);
        _grantDefaultAdmin(deployment.escrowVault, params.admin);
        _grantDefaultAdmin(deployment.assetRegistry, params.admin);
        _grantDefaultAdmin(deployment.delegationManager, params.admin);
        _grantDefaultAdmin(deployment.settlementEngine, params.admin);

        // 8. Remove every temporary operational role, then every temporary admin role.
        deployment.configRegistry.renounceRole(deployment.configRegistry.PAUSER_ROLE(), deployer);
        deployment.configRegistry
            .renounceRole(deployment.configRegistry.GOVERNANCE_ROLE(), deployer);
        deployment.feePolicy.renounceRole(deployment.feePolicy.POLICY_ADMIN_ROLE(), deployer);
        deployment.assetRegistry.renounceRole(deployment.assetRegistry.ISSUER_ROLE(), deployer);

        _renounceDefaultAdmin(deployment.configRegistry, deployer);
        _renounceDefaultAdmin(deployment.feePolicy, deployer);
        _renounceDefaultAdmin(deployment.escrowVault, deployer);
        _renounceDefaultAdmin(deployment.assetRegistry, deployer);
        _renounceDefaultAdmin(deployment.delegationManager, deployer);
        _renounceDefaultAdmin(deployment.settlementEngine, deployer);

        _assertDeployment(deployment, params, deployer);
    }

    function _grantDefaultAdmin(AccessControl target, address admin) private {
        target.grantRole(target.DEFAULT_ADMIN_ROLE(), admin);
    }

    function _renounceDefaultAdmin(AccessControl target, address deployer) private {
        target.renounceRole(target.DEFAULT_ADMIN_ROLE(), deployer);
    }

    function _validateInputs(DeployParams memory params, address deployer) private view {
        if (deployer == address(0)) revert ZeroInput("deployer");
        if (params.admin == address(0)) revert ZeroInput("admin");
        if (params.governance == address(0)) revert ZeroInput("governance");
        if (params.pauser == address(0)) revert ZeroInput("pauser");
        if (params.issuer == address(0)) revert ZeroInput("issuer");
        if (params.emergency == address(0)) revert ZeroInput("emergency");
        if (params.sinInitialHolder == address(0)) revert ZeroInput("sinInitialHolder");
        if (params.sinInitialSupply == 0) revert ZeroInput("sinInitialSupply");
        if (params.companyTreasury == address(0)) revert ZeroInput("companyTreasury");
        if (params.ecosystemTreasury == address(0)) revert ZeroInput("ecosystemTreasury");
        if (params.disputeFeeTreasury == address(0)) revert ZeroInput("disputeFeeTreasury");
        if (params.usdt == address(0)) revert ZeroInput("usdt");
        if (params.usdc == address(0)) revert ZeroInput("usdc");
        if (params.sineraApprovalAuthority == address(0)) {
            revert ZeroInput("sineraApprovalAuthority");
        }
        if (params.sineraExecutionAuthority == address(0)) {
            revert ZeroInput("sineraExecutionAuthority");
        }
        if (params.caseAuthority == address(0)) revert ZeroInput("caseAuthority");
        if (params.awardMember1 == address(0)) revert ZeroInput("awardMember1");
        if (params.awardMember2 == address(0)) revert ZeroInput("awardMember2");
        if (params.awardMember3 == address(0)) revert ZeroInput("awardMember3");
        if (
            params.awardMember1 == params.awardMember2 || params.awardMember1 == params.awardMember3
                || params.awardMember2 == params.awardMember3
        ) revert ZeroInput("awardMemberCollision");
        if (params.usdt == params.usdc) revert ZeroInput("stablecoinCollision");
        if (
            params.sineraApprovalAuthority == params.sineraExecutionAuthority
                || params.sineraApprovalAuthority == params.caseAuthority
                || params.sineraExecutionAuthority == params.caseAuthority
        ) revert ZeroInput("authorityProfileCollision");
        if (
            params.sineraApprovalAuthority.code.length == 0
                || params.sineraExecutionAuthority.code.length == 0
                || params.caseAuthority.code.length == 0
        ) revert ZeroInput("authorityProfileCode");

        if (
            params.admin == deployer || params.governance == deployer || params.pauser == deployer
                || params.issuer == deployer || params.emergency == deployer
                || params.sineraApprovalAuthority == deployer
                || params.sineraExecutionAuthority == deployer || params.caseAuthority == deployer
                || params.awardMember1 == deployer || params.awardMember2 == deployer
                || params.awardMember3 == deployer
        ) revert DeployerCannotRetainAuthority(deployer);
    }

    function _assertDeployment(Deployment memory d, DeployParams memory params, address deployer)
        private
        view
    {
        _require(address(d.sin) != address(0) && address(d.sin).code.length != 0, "sin-code");
        _require(d.sin.totalSupply() == params.sinInitialSupply, "sin-supply");
        _require(d.sin.balanceOf(params.sinInitialHolder) == params.sinInitialSupply, "sin-holder");
        _require(_same(d.sin.name(), "Sinera") && _same(d.sin.symbol(), "SIN"), "sin-identity");

        _require(d.configRegistry.atomCore() == address(d.atomCore), "registry-core");
        _require(address(d.atomCore.configRegistry()) == address(d.configRegistry), "core-registry");
        _require(
            address(d.atomCore.intentValidator()) == address(d.intentValidator), "core-validator"
        );
        _require(d.atomCore.paused(), "core-creation-paused");
        _require(d.configRegistry.activeConfigId() == d.configId, "active-config-id");

        IProtocolConfigRegistry.ModuleConfig memory modules = d.configRegistry.getConfig(d.configId);
        _require(modules.escrowVault == address(d.escrowVault), "config-vault");
        _require(modules.assetRegistry == address(d.assetRegistry), "config-assets");
        _require(modules.feePolicy == address(d.feePolicy), "config-fees");
        _require(modules.settlementEngine == address(d.settlementEngine), "config-settlement");
        _require(modules.delegationManager == address(d.delegationManager), "config-delegation");
        _require(
            modules.arbitrationCaseManager == address(d.arbitrationCaseManager),
            "config-arbitration"
        );
        _require(
            modules.authorityProfileHash == d.arbitrationCaseManager.authorityProfileHash(),
            "config-authority-profile"
        );
        _require(modules.status == ATPTypes.ConfigStatus.ACTIVE, "config-status");

        _require(d.feePolicy.sinToken() == address(d.sin), "fee-sin");
        _require(d.feePolicy.escrowVault() == address(d.escrowVault), "fee-vault");
        _require(d.feePolicy.companyTreasury() == params.companyTreasury, "company-treasury");
        _require(d.feePolicy.ecosystemTreasury() == params.ecosystemTreasury, "ecosystem-treasury");
        _require(
            d.feePolicy.disputeFeeTreasury() == params.disputeFeeTreasury, "dispute-fee-treasury"
        );
        _require(
            d.feePolicy.tokenStatus(params.usdt) == ISettlementFeePolicy.TokenStatus.ENABLED,
            "usdt-support"
        );
        _require(
            d.feePolicy.tokenStatus(params.usdc) == ISettlementFeePolicy.TokenStatus.ENABLED,
            "usdc-support"
        );

        _require(d.settlementEngine.atomCore() == address(d.atomCore), "engine-core");
        _require(d.escrowVault.atomCore() == address(d.atomCore), "vault-core");
        _require(d.assetRegistry.atomCore() == address(d.atomCore), "asset-core");
        _require(d.delegationManager.atomCore() == address(d.atomCore), "delegation-core");
        _require(
            address(d.settlementEngine.escrowVault()) == address(d.escrowVault), "engine-vault"
        );
        _require(
            address(d.settlementEngine.assetRegistry()) == address(d.assetRegistry), "engine-assets"
        );
        _require(address(d.settlementEngine.feePolicy()) == address(d.feePolicy), "engine-fees");
        _require(d.arbitrationCaseManager.atomCore() == address(d.atomCore), "arbitration-core");
        _require(
            d.arbitrationCaseManager.sineraApprovalAuthority() == params.sineraApprovalAuthority,
            "arbitration-approval"
        );
        _require(
            d.arbitrationCaseManager.sineraExecutionAuthority() == params.sineraExecutionAuthority,
            "arbitration-execution"
        );
        _require(
            d.arbitrationCaseManager.caseAuthority() == params.caseAuthority,
            "arbitration-case-authority"
        );
        _assertAwardCommittee(d, params, modules.authorityProfileHash);
        _require(address(d.timeExecutor.atomCore()) == address(d.atomCore), "time-core");
        _require(address(d.receipt.atomCore()) == address(d.atomCore), "receipt-core");
        _require(address(d.metadataRegistry.atomCore()) == address(d.atomCore), "metadata-core");
        _require(
            address(d.receipt.metadataRegistry()) == address(d.metadataRegistry), "receipt-metadata"
        );
        _require(d.executorFactory.core() == address(d.atomCore), "factory-core");
        _require(
            address(d.executorFactory.delegationManager()) == address(d.delegationManager),
            "factory-delegation"
        );
        _require(
            d.executorImplementation == d.executorFactory.implementation()
                && d.executorImplementation.code.length != 0,
            "executor-implementation"
        );

        _require(
            d.escrowVault.hasRole(d.escrowVault.DEPOSITOR_ROLE(), address(d.atomCore)),
            "vault-depositor"
        );
        _require(
            d.assetRegistry.hasRole(d.assetRegistry.RESERVER_ROLE(), address(d.atomCore)),
            "asset-reserver"
        );
        _require(
            d.delegationManager.hasRole(d.delegationManager.CONSUMER_ROLE(), address(d.atomCore)),
            "delegation-consumer"
        );
        _assertFinalAuthorities(d, params, deployer);
        _assertModuleVersions(d);
    }

    function _assertAwardCommittee(
        Deployment memory d,
        DeployParams memory params,
        bytes32 configuredProfileHash
    ) private view {
        _require(address(d.awardAuthority).code.length != 0, "award-code");
        _require(
            d.arbitrationCaseManager.awardAuthority() == address(d.awardAuthority),
            "arbitration-award"
        );
        _require(d.awardAuthority.threshold() == 2, "award-threshold");
        _require(d.awardAuthority.memberCount() == 3, "award-member-count");
        _require(d.awardAuthority.memberAt(0) == params.awardMember1, "award-member-1");
        _require(d.awardAuthority.memberAt(1) == params.awardMember2, "award-member-2");
        _require(d.awardAuthority.memberAt(2) == params.awardMember3, "award-member-3");
        bytes32 committeeHash = keccak256(
            abi.encode(
                keccak256(
                    "ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)"
                ),
                params.awardMember1,
                params.awardMember2,
                params.awardMember3,
                uint256(2)
            )
        );
        _require(d.awardAuthority.committeeHash() == committeeHash, "award-committee-hash");
        _require(
            d.arbitrationCaseManager.awardCommitteeHash() == committeeHash,
            "arbitration-committee-hash"
        );
        ATPTypes.AuthorityProfile memory profile = ATPTypes.AuthorityProfile({
            sineraApprovalAuthority: params.sineraApprovalAuthority,
            sineraExecutionAuthority: params.sineraExecutionAuthority,
            caseAuthority: params.caseAuthority,
            awardAuthority: address(d.awardAuthority),
            awardCommitteeHash: committeeHash
        });
        _require(
            configuredProfileHash == ATPHashing.hashAuthorityProfile(profile), "award-profile-hash"
        );
    }

    function _assertFinalAuthorities(
        Deployment memory d,
        DeployParams memory params,
        address deployer
    ) private view {
        bytes32 defaultAdmin = bytes32(0);
        _require(
            d.configRegistry.getRoleAdmin(d.configRegistry.GOVERNANCE_ROLE()) == defaultAdmin,
            "registry-governance-admin"
        );
        _require(
            d.configRegistry.getRoleAdmin(d.configRegistry.PAUSER_ROLE())
                == d.configRegistry.GOVERNANCE_ROLE(),
            "registry-pauser-admin"
        );
        _require(
            d.feePolicy.getRoleAdmin(d.feePolicy.POLICY_ADMIN_ROLE()) == defaultAdmin,
            "fee-policy-admin"
        );
        _require(
            d.feePolicy.getRoleAdmin(d.feePolicy.TOKEN_GUARDIAN_ROLE()) == defaultAdmin,
            "token-guardian-admin"
        );
        _require(
            d.escrowVault.getRoleAdmin(d.escrowVault.DEPOSITOR_ROLE()) == defaultAdmin,
            "vault-depositor-admin"
        );
        _require(
            d.escrowVault.getRoleAdmin(d.escrowVault.EMERGENCY_ROLE()) == defaultAdmin,
            "vault-emergency-admin"
        );
        _require(
            d.assetRegistry.getRoleAdmin(d.assetRegistry.ISSUER_ROLE()) == defaultAdmin,
            "asset-issuer-admin"
        );
        _require(
            d.assetRegistry.getRoleAdmin(d.assetRegistry.RESERVER_ROLE()) == defaultAdmin,
            "asset-reserver-admin"
        );
        _require(
            d.delegationManager.getRoleAdmin(d.delegationManager.CONSUMER_ROLE()) == defaultAdmin,
            "delegation-consumer-admin"
        );

        _require(d.configRegistry.hasRole(defaultAdmin, params.admin), "registry-admin");
        _require(d.feePolicy.hasRole(defaultAdmin, params.admin), "fee-admin");
        _require(d.escrowVault.hasRole(defaultAdmin, params.admin), "vault-admin");
        _require(d.assetRegistry.hasRole(defaultAdmin, params.admin), "asset-admin");
        _require(d.delegationManager.hasRole(defaultAdmin, params.admin), "delegation-admin");
        _require(d.settlementEngine.hasRole(defaultAdmin, params.admin), "settlement-admin");

        _require(
            d.configRegistry.hasRole(d.configRegistry.GOVERNANCE_ROLE(), params.governance),
            "registry-governance"
        );
        _require(
            d.feePolicy.hasRole(d.feePolicy.POLICY_ADMIN_ROLE(), params.governance),
            "fee-governance"
        );
        _require(d.configRegistry.hasRole(d.configRegistry.PAUSER_ROLE(), params.pauser), "pauser");
        _require(
            d.feePolicy.hasRole(d.feePolicy.TOKEN_GUARDIAN_ROLE(), params.pauser), "token-guardian"
        );
        _require(d.assetRegistry.hasRole(d.assetRegistry.ISSUER_ROLE(), params.issuer), "issuer");
        _require(
            d.escrowVault.hasRole(d.escrowVault.EMERGENCY_ROLE(), params.emergency), "emergency"
        );

        _require(!d.configRegistry.hasRole(defaultAdmin, deployer), "deployer-registry-admin");
        _require(!d.feePolicy.hasRole(defaultAdmin, deployer), "deployer-fee-admin");
        _require(!d.escrowVault.hasRole(defaultAdmin, deployer), "deployer-vault-admin");
        _require(!d.assetRegistry.hasRole(defaultAdmin, deployer), "deployer-asset-admin");
        _require(!d.delegationManager.hasRole(defaultAdmin, deployer), "deployer-delegation-admin");
        _require(!d.settlementEngine.hasRole(defaultAdmin, deployer), "deployer-settlement-admin");
        _require(
            !d.configRegistry.hasRole(d.configRegistry.GOVERNANCE_ROLE(), deployer),
            "deployer-registry-governance"
        );
        _require(
            !d.configRegistry.hasRole(d.configRegistry.PAUSER_ROLE(), deployer), "deployer-pauser"
        );
        _require(
            !d.feePolicy.hasRole(d.feePolicy.POLICY_ADMIN_ROLE(), deployer), "deployer-policy-admin"
        );
        _require(
            !d.assetRegistry.hasRole(d.assetRegistry.ISSUER_ROLE(), deployer), "deployer-issuer"
        );
        _require(
            !d.feePolicy.hasRole(d.feePolicy.TOKEN_GUARDIAN_ROLE(), deployer),
            "deployer-token-guardian"
        );
        _require(
            !d.escrowVault.hasRole(d.escrowVault.DEPOSITOR_ROLE(), deployer),
            "deployer-vault-depositor"
        );
        _require(
            !d.escrowVault.hasRole(d.escrowVault.EMERGENCY_ROLE(), deployer), "deployer-emergency"
        );
        _require(
            !d.assetRegistry.hasRole(d.assetRegistry.RESERVER_ROLE(), deployer),
            "deployer-asset-reserver"
        );
        _require(
            !d.delegationManager.hasRole(d.delegationManager.CONSUMER_ROLE(), deployer),
            "deployer-delegation-consumer"
        );
    }

    function _assertModuleVersions(Deployment memory d) private pure {
        _require(_version(address(d.intentValidator)), "version-validator");
        _require(_version(address(d.configRegistry)), "version-registry");
        _require(_version(address(d.atomCore)), "version-core");
        _require(_version(address(d.feePolicy)), "version-fees");
        _require(_version(address(d.escrowVault)), "version-vault");
        _require(_version(address(d.assetRegistry)), "version-assets");
        _require(_version(address(d.delegationManager)), "version-delegation");
        _require(_version(address(d.arbitrationCaseManager)), "version-arbitration");
        _require(_version(address(d.awardAuthority)), "version-award-authority");
        _require(_version(address(d.settlementEngine)), "version-settlement");
        _require(_version(address(d.timeExecutor)), "version-time");
        _require(_version(address(d.receipt)), "version-receipt");
        _require(_version(address(d.metadataRegistry)), "version-metadata");
    }

    function _version(address module) private pure returns (bool) {
        return _same(IProtocolModule(module).protocolVersion(), PROTOCOL_VERSION);
    }

    function _same(string memory a, string memory b) private pure returns (bool) {
        return keccak256(bytes(a)) == keccak256(bytes(b));
    }

    function _require(bool condition, bytes32 check) private pure {
        if (!condition) revert ReadbackFailed(check);
    }
}
