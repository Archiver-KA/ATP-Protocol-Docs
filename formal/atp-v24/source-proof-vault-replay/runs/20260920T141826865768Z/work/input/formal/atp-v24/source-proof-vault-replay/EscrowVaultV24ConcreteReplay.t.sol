// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { EscrowVaultV24SourceProof } from "../source-proof-vault/EscrowVaultV24SourceProof.t.sol";

/// @notice Finite EVM witnesses; never reclassifies an incomplete symbolic proof.
/// @dev Each test gets fresh inherited setup and calls an unchanged predicate exactly once.
contract EscrowVaultV24ConcreteReplay is EscrowVaultV24SourceProof {
    function test_DistributionPresence_00001() public {
        check_PrincipalAndThreeFeeLegsConserve(1, 1, 0, 0, 0);
    }

    function test_DistributionPresence_00010() public {
        check_PrincipalAndThreeFeeLegsConserve(1, 0, 0, 0, 0);
    }

    function test_DistributionPresence_00011() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 1, 0, 0, 0);
    }

    function test_DistributionPresence_00100() public {
        check_PrincipalAndThreeFeeLegsConserve(1, 0, 1, 0, 0);
    }

    function test_DistributionPresence_00101() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 1, 1, 0, 0);
    }

    function test_DistributionPresence_00110() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 1, 0, 0);
    }

    function test_DistributionPresence_00111() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 1, 0, 0);
    }

    function test_DistributionPresence_01000() public {
        check_PrincipalAndThreeFeeLegsConserve(1, 0, 0, 1, 0);
    }

    function test_DistributionPresence_01001() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 1, 0, 1, 0);
    }

    function test_DistributionPresence_01010() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 0, 1, 0);
    }

    function test_DistributionPresence_01011() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 0, 1, 0);
    }

    function test_DistributionPresence_01100() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 1, 1, 0);
    }

    function test_DistributionPresence_01101() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 1, 1, 0);
    }

    function test_DistributionPresence_01110() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 0, 1, 1, 0);
    }

    function test_DistributionPresence_01111() public {
        check_PrincipalAndThreeFeeLegsConserve(4, 1, 1, 1, 0);
    }

    function test_DistributionPresence_10000() public {
        check_PrincipalAndThreeFeeLegsConserve(1, 0, 0, 0, 1);
    }

    function test_DistributionPresence_10001() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 1, 0, 0, 1);
    }

    function test_DistributionPresence_10010() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 0, 0, 1);
    }

    function test_DistributionPresence_10011() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 0, 0, 1);
    }

    function test_DistributionPresence_10100() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 1, 0, 1);
    }

    function test_DistributionPresence_10101() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 1, 0, 1);
    }

    function test_DistributionPresence_10110() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 0, 1, 0, 1);
    }

    function test_DistributionPresence_10111() public {
        check_PrincipalAndThreeFeeLegsConserve(4, 1, 1, 0, 1);
    }

    function test_DistributionPresence_11000() public {
        check_PrincipalAndThreeFeeLegsConserve(2, 0, 0, 1, 1);
    }

    function test_DistributionPresence_11001() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 1, 0, 1, 1);
    }

    function test_DistributionPresence_11010() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 0, 0, 1, 1);
    }

    function test_DistributionPresence_11011() public {
        check_PrincipalAndThreeFeeLegsConserve(4, 1, 0, 1, 1);
    }

    function test_DistributionPresence_11100() public {
        check_PrincipalAndThreeFeeLegsConserve(3, 0, 1, 1, 1);
    }

    function test_DistributionPresence_11101() public {
        check_PrincipalAndThreeFeeLegsConserve(4, 1, 1, 1, 1);
    }

    function test_DistributionPresence_11110() public {
        check_PrincipalAndThreeFeeLegsConserve(4, 0, 1, 1, 1);
    }

    function test_DistributionPresence_11111() public {
        check_PrincipalAndThreeFeeLegsConserve(5, 1, 1, 1, 1);
    }

    function test_MaxValueSingleton_Buyer() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, type(uint256).max, 0, 0, 0);
    }

    function test_MaxValueSingleton_Seller() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, 0, 0, 0, 0);
    }

    function test_MaxValueSingleton_Company() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, 0, type(uint256).max, 0, 0);
    }

    function test_MaxValueSingleton_Ecosystem() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, 0, 0, type(uint256).max, 0);
    }

    function test_MaxValueSingleton_Dispute() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, 0, 0, 0, type(uint256).max);
    }

    function test_MaxValueAllFiveLegs() public {
        check_PrincipalAndThreeFeeLegsConserve(type(uint256).max, type(uint256).max - 4, 1, 1, 1);
    }

    function test_MaxAggregateTwoAtoms_Order0() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 0);
    }

    function test_MaxAggregateTwoAtoms_Order1() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 1);
    }

    function test_MaxAggregateTwoAtoms_Order2() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 2);
    }

    function test_MaxAggregateTwoAtoms_Order3() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 3);
    }

    function test_MaxAggregateTwoAtoms_Order4() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 4);
    }

    function test_MaxAggregateTwoAtoms_Order5() public {
        check_TwoAtomSharedLiabilityIsolation(type(uint256).max - 10, type(uint256).max - 11, 10, 9, 5);
    }
}
