// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";
import { ECDSA } from "openzeppelin-contracts/utils/cryptography/ECDSA.sol";

/// @notice NOT_FOR_PRODUCTION. Minimal immutable key-controlled authority for BSC testnet.
/// @dev Deploys only on chain 97. No proxy, upgrades, owner rotation, modules or delegatecall.
///      Signatures approve the supplied digest; the ATP consumer must provide domain separation.
contract BscTestnetAuthorityWallet is IERC1271 {
    uint256 public constant BSC_TESTNET_CHAIN_ID = 97;
    bytes4 private constant INVALID_SIGNATURE = 0xffffffff;

    address public immutable owner;

    error WrongChain(uint256 actualChainId);
    error InvalidOwner(address suppliedOwner);
    error UnauthorizedOwner(address caller);
    error ZeroTarget();
    error TargetHasNoCode(address target);

    constructor(address owner_) {
        if (block.chainid != BSC_TESTNET_CHAIN_ID) revert WrongChain(block.chainid);
        if (owner_ == address(0) || owner_.code.length != 0) revert InvalidOwner(owner_);
        owner = owner_;
    }

    /// @notice Verify an owner's 65-byte ECDSA signature over the exact supplied ATP digest.
    /// @dev No personal_sign prefix is added. Invalid encoding/signatures return invalid magic.
    function isValidSignature(bytes32 digest, bytes calldata signature)
        external view override returns (bytes4)
    {
        (address recovered, ECDSA.RecoverError error,) = ECDSA.tryRecover(digest, signature);
        if (error == ECDSA.RecoverError.NoError && recovered == owner) {
            return IERC1271.isValidSignature.selector;
        }
        return INVALID_SIGNATURE;
    }

    /// @notice Make an ordinary call as this authority, spending the explicit value from its balance.
    /// @dev Required for the Sinera execution and case-authority roles. It cannot use a signature
    ///      as a substitute for msg.sender == owner. Empty-calldata transfers also support native
    ///      recovery to an EOA. Nonempty calls require deployed code. Target reverts are preserved.
    function execute(address target, uint256 value, bytes calldata data)
        external payable returns (bytes memory result)
    {
        if (msg.sender != owner) revert UnauthorizedOwner(msg.sender);
        if (target == address(0)) revert ZeroTarget();
        if (data.length != 0 && target.code.length == 0) revert TargetHasNoCode(target);
        bool success;
        (success, result) = target.call{ value: value }(data);
        if (!success) {
            assembly ("memory-safe") {
                revert(add(result, 32), mload(result))
            }
        }
    }

    receive() external payable { }
}
