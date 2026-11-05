// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { DisputeCompositionV24SourceProof } from "../source-proof-composition/DisputeCompositionV24SourceProof.t.sol";

/// @notice PREPARED ONLY: one independent concrete test for each of 25 finite scenarios.
/// @dev Foundry invokes the unchanged inherited setUp for each test. No fixture reuse loop.
///      These wrappers retain every assertion in the six original composition predicates.
contract DisputeCompositionV24ConcreteReplay is DisputeCompositionV24SourceProof {
    address private constant KEEPER = address(0xC1A1);

    function test_FirstFinality_BuyerSellerFirst() public {
        check_FirstFinalityBSOrAward(false);
    }

    function test_FirstFinality_AwardFirst() public {
        check_FirstFinalityBSOrAward(true);
    }

    function test_SecondPayoutRollback_BuyerSeller() public {
        check_SecondPayoutRollbackAndSamePackageRetry(false);
    }

    function test_SecondPayoutRollback_Award() public {
        check_SecondPayoutRollbackAndSamePackageRetry(true);
    }

    function test_FailedFeeClaim_BuyerSeller_FixedKeeper() public {
        check_FailedFeeClaimIndependentOfFinality(false, KEEPER);
    }

    function test_FailedFeeClaim_Award_FixedKeeper() public {
        check_FailedFeeClaimIndependentOfFinality(true, KEEPER);
    }

    function test_MixedRoute_SineraBuyer_BeforeTn() public {
        check_MixedRoutesCloseExactlyAtTn(false, 0);
    }

    function test_MixedRoute_SineraBuyer_AtTn() public {
        check_MixedRoutesCloseExactlyAtTn(false, 1);
    }

    function test_MixedRoute_SineraBuyer_AfterTn() public {
        check_MixedRoutesCloseExactlyAtTn(false, 2);
    }

    function test_MixedRoute_SineraSeller_BeforeTn() public {
        check_MixedRoutesCloseExactlyAtTn(true, 0);
    }

    function test_MixedRoute_SineraSeller_AtTn() public {
        check_MixedRoutesCloseExactlyAtTn(true, 1);
    }

    function test_MixedRoute_SineraSeller_AfterTn() public {
        check_MixedRoutesCloseExactlyAtTn(true, 2);
    }

    function test_Award_BeforeTf_Refund() public {
        check_AwardEligibilityAndEndpointsAtTf(0, 0);
    }

    function test_Award_BeforeTf_Split() public {
        check_AwardEligibilityAndEndpointsAtTf(0, 1);
    }

    function test_Award_BeforeTf_Release() public {
        check_AwardEligibilityAndEndpointsAtTf(0, 2);
    }

    function test_Award_AtTf_Refund() public {
        check_AwardEligibilityAndEndpointsAtTf(1, 0);
    }

    function test_Award_AtTf_Split() public {
        check_AwardEligibilityAndEndpointsAtTf(1, 1);
    }

    function test_Award_AtTf_Release() public {
        check_AwardEligibilityAndEndpointsAtTf(1, 2);
    }

    function test_Award_AfterTf_Refund() public {
        check_AwardEligibilityAndEndpointsAtTf(2, 0);
    }

    function test_Award_AfterTf_Split() public {
        check_AwardEligibilityAndEndpointsAtTf(2, 1);
    }

    function test_Award_AfterTf_Release() public {
        check_AwardEligibilityAndEndpointsAtTf(2, 2);
    }

    function test_Expiry_BuyerSeller_BeforeExpiry() public {
        check_StrictExpiryAndFreshPackage(false, false);
    }

    function test_Expiry_BuyerSeller_AtExpiry() public {
        check_StrictExpiryAndFreshPackage(false, true);
    }

    function test_Expiry_Award_BeforeExpiry() public {
        check_StrictExpiryAndFreshPackage(true, false);
    }

    function test_Expiry_Award_AtExpiry() public {
        check_StrictExpiryAndFreshPackage(true, true);
    }
}
