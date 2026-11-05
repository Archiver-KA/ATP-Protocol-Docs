// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { SettlementFeePolicy } from "../../src/settlement/SettlementFeePolicy.sol";
import { ISettlementFeePolicy } from "../../src/interfaces/ISettlementFeePolicy.sol";
import { ATPHashing } from "../../src/libraries/ATPHashing.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract FeePeripheralCodeToken { }

contract FeePeripheralVault { }

contract FeePeripheralDeployer {
    function deploy(
        address admin,
        address guardian,
        address vault,
        address sin,
        address company,
        address ecosystem
    ) external returns (address) {
        return address(new SettlementFeePolicy(admin, guardian, vault, sin, company, ecosystem));
    }
}

/// @notice Production-import source obligations for SettlementFeePolicy.
/// @dev Token admission is governance-vetted; full TOKEN/CAEM claims remain OPEN.
contract SettlementFeePolicyPeripheralProof is Test {
    address private constant COMPANY = address(0xC011);
    address private constant ECOSYSTEM = address(0xEC05);
    address private constant GUARDIAN = address(0x600D);
    address private constant UNAUTHORIZED = address(0xBAD);

    FeePeripheralCodeToken private sin;
    FeePeripheralCodeToken private stable;
    FeePeripheralCodeToken private futureStable;
    FeePeripheralVault private vault;
    FeePeripheralDeployer private deployer;
    SettlementFeePolicy private policy;

    function setUp() public {
        sin = new FeePeripheralCodeToken();
        stable = new FeePeripheralCodeToken();
        futureStable = new FeePeripheralCodeToken();
        vault = new FeePeripheralVault();
        deployer = new FeePeripheralDeployer();
        policy = new SettlementFeePolicy(
            address(this), GUARDIAN, address(vault), address(sin), COMPANY, ECOSYSTEM
        );
        policy.enableStablecoin(address(stable));
    }

    /// FEE-01/02 slice: SIN and enabled stablecoins have distinct immutable fee classes.
    function check_FeeSnapshotsAndCanonicalHashes() public view {
        ATPTypes.FeeSnapshot memory sinFee = policy.snapshot(address(sin));
        ATPTypes.FeeSnapshot memory stableFee = policy.snapshot(address(stable));
        assert(sinFee.feeClass == ATPTypes.FeeClass.SIN);
        assert(sinFee.totalFeeBps == 150);
        assert(stableFee.feeClass == ATPTypes.FeeClass.SUPPORTED_STABLECOIN);
        assert(stableFee.totalFeeBps == 250);
        assert(sinFee.companyTreasury == COMPANY);
        assert(sinFee.ecosystemTreasury == ECOSYSTEM);
        assert(policy.snapshotHash(address(sin)) == ATPHashing.hashFeeSnapshot(sinFee));
        assert(policy.snapshotHash(address(stable)) == ATPHashing.hashFeeSnapshot(stableFee));
    }

    /// FEE-03 slice: guardian disable is fail-closed; only policy admin can re-enable.
    function check_FeeGuardianDisableAndAdminReenable() public {
        vm.prank(GUARDIAN);
        policy.disableStablecoin(address(stable));
        assert(policy.tokenStatus(address(stable)) == ISettlementFeePolicy.TokenStatus.DISABLED);
        (bool disabledSnapshot,) =
            address(policy).call(abi.encodeCall(SettlementFeePolicy.snapshot, (address(stable))));
        assert(!disabledSnapshot);

        vm.prank(GUARDIAN);
        (bool guardianEnable,) = address(policy)
            .call(abi.encodeCall(SettlementFeePolicy.enableStablecoin, (address(stable))));
        assert(!guardianEnable);
        policy.enableStablecoin(address(stable));
        assert(policy.snapshot(address(stable)).totalFeeBps == 250);
    }

    /// FEE-03/04 slice: unlisted tokens and unauthorized admission remain rejected.
    function check_FeeFutureStablecoinAdmissionIsExplicit() public {
        (bool unlisted,) = address(policy)
            .call(abi.encodeCall(SettlementFeePolicy.snapshot, (address(futureStable))));
        assert(!unlisted);
        vm.prank(UNAUTHORIZED);
        (bool unauthorized,) = address(policy)
            .call(abi.encodeCall(SettlementFeePolicy.enableStablecoin, (address(futureStable))));
        assert(!unauthorized);
        policy.enableStablecoin(address(futureStable));
        assert(
            policy.tokenStatus(address(futureStable)) == ISettlementFeePolicy.TokenStatus.ENABLED
        );
        assert(policy.snapshot(address(futureStable)).totalFeeBps == 250);
    }

    /// FEE-05 slice: neither treasury may alias the immutable escrow vault.
    function check_FeeTreasuryVaultAliasRejected() public {
        (bool companyAlias,) = address(deployer)
            .call(
                abi.encodeCall(
                    FeePeripheralDeployer.deploy,
                    (
                        address(this),
                        GUARDIAN,
                        address(vault),
                        address(sin),
                        address(vault),
                        ECOSYSTEM
                    )
                )
            );
        (bool ecosystemAlias,) = address(deployer)
            .call(
                abi.encodeCall(
                    FeePeripheralDeployer.deploy,
                    (address(this), GUARDIAN, address(vault), address(sin), COMPANY, address(vault))
                )
            );
        assert(!companyAlias);
        assert(!ecosystemAlias);
    }
}
