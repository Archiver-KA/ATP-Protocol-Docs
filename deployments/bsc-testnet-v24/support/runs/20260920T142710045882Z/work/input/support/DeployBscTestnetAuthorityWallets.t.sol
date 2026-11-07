// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { BscTestnetAuthorityWallet } from "./BscTestnetAuthorityWallet.sol";
import { DeployBscTestnetAuthorityWallets } from "./DeployBscTestnetAuthorityWallets.s.sol";

/// @dev Exposes the exact script guards and creation path; no environment/key operations.
contract TestnetWalletDeploymentHarness is DeployBscTestnetAuthorityWallets {
    function validateContext(uint256 expectedChain, address expected, address actual) external view {
        _validateExecutionContext(expectedChain, expected, actual);
    }

    function deployForTest(address owner, address broadcaster)
        external
        returns (AuthorityWallets memory)
    {
        return _deploy(owner, broadcaster);
    }
}

contract TestnetWalletDeploymentCallTarget {
    address public lastCaller;
    uint256 public calls;

    function record() external returns (address) {
        lastCaller = msg.sender;
        ++calls;
        return msg.sender;
    }
}

/// @notice PREPARED ONLY: local script guards/returns, separate from the unchanged wallet12 suite.
/// @dev Public fixture addresses only; does not call run(), env loaders, startBroadcast or vm.sign.
contract DeployBscTestnetAuthorityWalletsTest is Test {
    address private constant OWNER = address(0xA170);
    address private constant BROADCASTER = address(0xB170);
    address private constant OTHER = address(0xC170);

    TestnetWalletDeploymentHarness private deploymentScript;

    function setUp() public {
        vm.chainId(97);
        deploymentScript = new TestnetWalletDeploymentHarness();
    }

    function test_MatchingPublicExecutionContextAccepted() public view {
        deploymentScript.validateContext(97, BROADCASTER, BROADCASTER);
    }

    function test_RejectsExpectedChainOtherThan97() public {
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.ExpectedChainMustBeTestnet.selector, uint256(56)
        ));
        deploymentScript.validateContext(56, BROADCASTER, BROADCASTER);
    }

    function test_RejectsActualEthereumAndBscMainnet() public {
        vm.chainId(1);
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.UnexpectedChain.selector, uint256(97), uint256(1)
        ));
        deploymentScript.validateContext(97, BROADCASTER, BROADCASTER);
        vm.chainId(56);
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.UnexpectedChain.selector, uint256(97), uint256(56)
        ));
        deploymentScript.deployForTest(OWNER, BROADCASTER);
    }

    function test_RejectsZeroOrUnexpectedBroadcaster() public {
        vm.expectRevert(DeployBscTestnetAuthorityWallets.ZeroBroadcaster.selector);
        deploymentScript.validateContext(97, address(0), address(0));
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.UnexpectedBroadcaster.selector, BROADCASTER, OTHER
        ));
        deploymentScript.validateContext(97, BROADCASTER, OTHER);
        vm.expectRevert(DeployBscTestnetAuthorityWallets.ZeroBroadcaster.selector);
        deploymentScript.deployForTest(OWNER, address(0));
    }

    function test_RejectsZeroAndContractOwnerWithoutCreatingWallets() public {
        uint64 nonceBefore = vm.getNonce(address(deploymentScript));
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.InvalidOwner.selector, address(0)
        ));
        deploymentScript.deployForTest(address(0), BROADCASTER);
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.InvalidOwner.selector, address(this)
        ));
        deploymentScript.deployForTest(address(this), BROADCASTER);
        assertEq(vm.getNonce(address(deploymentScript)), nonceBefore);
    }

    function test_RejectsBroadcasterAsOwnerWithoutCreatingWallets() public {
        uint64 nonceBefore = vm.getNonce(address(deploymentScript));
        vm.expectRevert(abi.encodeWithSelector(
            DeployBscTestnetAuthorityWallets.BroadcasterCannotOwnWallets.selector, BROADCASTER
        ));
        deploymentScript.deployForTest(BROADCASTER, BROADCASTER);
        assertEq(vm.getNonce(address(deploymentScript)), nonceBefore);
    }

    function test_ReturnsExactlyThreeDistinctWalletsWithExplicitOwner() public {
        uint64 nonceBefore = vm.getNonce(address(deploymentScript));
        DeployBscTestnetAuthorityWallets.AuthorityWallets memory d =
            deploymentScript.deployForTest(OWNER, BROADCASTER);

        assertEq(vm.getNonce(address(deploymentScript)), uint256(nonceBefore) + 3);
        address approval = address(d.sineraApprovalAuthority);
        address execution = address(d.sineraExecutionAuthority);
        address caseAddress = address(d.caseAuthority);
        assertTrue(approval != execution && approval != caseAddress && execution != caseAddress);
        BscTestnetAuthorityWallet[3] memory wallets =
            [d.sineraApprovalAuthority, d.sineraExecutionAuthority, d.caseAuthority];
        for (uint256 i; i < wallets.length; ++i) {
            assertGt(address(wallets[i]).code.length, 0);
            assertEq(wallets[i].owner(), OWNER);
            assertEq(wallets[i].BSC_TESTNET_CHAIN_ID(), 97);
            assertTrue(address(wallets[i]) != OWNER && address(wallets[i]) != BROADCASTER);
        }
    }

    function test_ReturnedWalletsEnforceOwnerAndExposeTheirOwnCaller() public {
        DeployBscTestnetAuthorityWallets.AuthorityWallets memory d =
            deploymentScript.deployForTest(OWNER, BROADCASTER);
        TestnetWalletDeploymentCallTarget target = new TestnetWalletDeploymentCallTarget();
        BscTestnetAuthorityWallet[3] memory wallets =
            [d.sineraApprovalAuthority, d.sineraExecutionAuthority, d.caseAuthority];
        for (uint256 i; i < wallets.length; ++i) {
            vm.prank(BROADCASTER);
            vm.expectRevert(abi.encodeWithSelector(
                BscTestnetAuthorityWallet.UnauthorizedOwner.selector, BROADCASTER
            ));
            wallets[i].execute(address(target), 0, abi.encodeCall(target.record, ()));
            assertEq(target.calls(), i);

            vm.prank(OWNER);
            bytes memory returned =
                wallets[i].execute(address(target), 0, abi.encodeCall(target.record, ()));
            assertEq(abi.decode(returned, (address)), address(wallets[i]));
            assertEq(target.lastCaller(), address(wallets[i]));
            assertEq(target.calls(), i + 1);
        }
    }
}
