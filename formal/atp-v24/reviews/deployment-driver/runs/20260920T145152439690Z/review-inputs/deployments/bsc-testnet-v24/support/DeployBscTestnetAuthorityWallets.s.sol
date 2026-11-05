// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Script } from "forge-std/Script.sol";
import { BscTestnetAuthorityWallet } from "./BscTestnetAuthorityWallet.sol";

/// @notice NOT_FOR_PRODUCTION. Deploy exactly three immutable chain-97 authority wallets.
/// @dev One shared EOA owner is one effective controller, including if the three wallet
///      addresses occupy three award committee seats. This script does not deploy/configure ATP.
contract DeployBscTestnetAuthorityWallets is Script {
    uint256 public constant BSC_TESTNET_CHAIN_ID = 97;

    struct AuthorityWallets {
        BscTestnetAuthorityWallet sineraApprovalAuthority;
        BscTestnetAuthorityWallet sineraExecutionAuthority;
        BscTestnetAuthorityWallet caseAuthority;
    }

    error ExpectedChainMustBeTestnet(uint256 suppliedChainId);
    error UnexpectedChain(uint256 expected, uint256 actual);
    error ZeroBroadcaster();
    error UnexpectedBroadcaster(address expected, address actual);
    error InvalidOwner(address suppliedOwner);
    error BroadcasterCannotOwnWallets(address broadcaster);
    error ReadbackFailed(bytes32 check);

    /// @notice Environment interface matches DeployATP's broadcaster/key convention.
    /// @dev Private key is read only at script execution, never an ABI/CLI argument.
    ///      Public inputs are checked first; all guard checks precede the first CREATE.
    function run() external returns (AuthorityWallets memory deployment) {
        uint256 expectedChainId = vm.envUint("EXPECTED_CHAIN_ID");
        _validateChain(expectedChainId);
        address owner = vm.envAddress("ATP_TESTNET_AUTHORITY_OWNER");
        address expectedBroadcaster = vm.envAddress("EXPECTED_DEPLOYER");
        _validateOwner(owner, expectedBroadcaster);

        uint256 privateKey = vm.envUint("DEPLOYER_PRIVATE_KEY");
        address broadcaster = vm.addr(privateKey);
        _validateExecutionContext(expectedChainId, expectedBroadcaster, broadcaster);

        vm.startBroadcast(privateKey);
        deployment = _deploy(owner, broadcaster);
        vm.stopBroadcast();
    }

    function _validateChain(uint256 expectedChainId) internal view {
        if (expectedChainId != BSC_TESTNET_CHAIN_ID) {
            revert ExpectedChainMustBeTestnet(expectedChainId);
        }
        if (block.chainid != BSC_TESTNET_CHAIN_ID) {
            revert UnexpectedChain(BSC_TESTNET_CHAIN_ID, block.chainid);
        }
    }

    function _validateExecutionContext(
        uint256 expectedChainId,
        address expectedBroadcaster,
        address actualBroadcaster
    ) internal view {
        _validateChain(expectedChainId);
        if (expectedBroadcaster == address(0)) revert ZeroBroadcaster();
        if (actualBroadcaster != expectedBroadcaster) {
            revert UnexpectedBroadcaster(expectedBroadcaster, actualBroadcaster);
        }
    }

    function _validateOwner(address owner, address broadcaster) internal view {
        if (broadcaster == address(0)) revert ZeroBroadcaster();
        if (owner == address(0) || owner.code.length != 0) revert InvalidOwner(owner);
        if (owner == broadcaster) revert BroadcasterCannotOwnWallets(broadcaster);
    }

    /// @dev The test harness calls this same creation/readback path without environment/key IO.
    function _deploy(address owner, address broadcaster)
        internal
        returns (AuthorityWallets memory deployment)
    {
        _validateChain(BSC_TESTNET_CHAIN_ID);
        _validateOwner(owner, broadcaster);
        deployment.sineraApprovalAuthority = new BscTestnetAuthorityWallet(owner);
        deployment.sineraExecutionAuthority = new BscTestnetAuthorityWallet(owner);
        deployment.caseAuthority = new BscTestnetAuthorityWallet(owner);
        _assertDeployment(deployment, owner);
    }

    function _assertDeployment(AuthorityWallets memory deployment, address owner)
        private
        view
    {
        address approval = address(deployment.sineraApprovalAuthority);
        address execution = address(deployment.sineraExecutionAuthority);
        address caseAddress = address(deployment.caseAuthority);
        if (approval == execution || approval == caseAddress || execution == caseAddress) {
            revert ReadbackFailed("distinct-wallets");
        }
        BscTestnetAuthorityWallet[3] memory wallets = [
            deployment.sineraApprovalAuthority,
            deployment.sineraExecutionAuthority,
            deployment.caseAuthority
        ];
        for (uint256 i; i < wallets.length; ++i) {
            if (address(wallets[i]).code.length == 0) revert ReadbackFailed("wallet-code");
            if (wallets[i].owner() != owner) revert ReadbackFailed("wallet-owner");
            if (wallets[i].BSC_TESTNET_CHAIN_ID() != BSC_TESTNET_CHAIN_ID) {
                revert ReadbackFailed("wallet-chain");
            }
        }
    }
}
