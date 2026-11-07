// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";

import { ArbitrationCaseManager } from "../../../src/resolution/ArbitrationCaseManager.sol";
import { ArbitrationAwardAuthority } from "../../../src/resolution/ArbitrationAwardAuthority.sol";

/// @dev Stand-in for a multisig/policy wallet whose ERC-1271 policy rejects everything.
contract BH03RejectingPolicyWallet {
    function isValidSignature(bytes32, bytes calldata) external pure returns (bytes4) {
        return 0xffffffff;
    }
}

/// @notice BH-03 PoC: `code.length != 0` admits a key-controlled address as a "contract"
///         authority, and ACM consensus verification accepts that key's raw ECDSA signature.
/// @dev The 23-byte EIP-7702 delegation designator is installed with vm.etch because the
///      repository pins solc 0.8.24 / Cancun. Whether the local EVM follows the designator to the
///      rejecting policy or treats the 0xEF prefix as invalid code, the ERC-1271 path returns
///      false; only the raw-key ECDSA path, which SignatureChecker tries first, succeeds.
contract BH03CodeLengthAuthorityTest is Test {
    uint256 private constant AUTHORITY_KEY = 0xA11CE;

    function testCodeBearingKeyAddressPassesContractChecksAndSignsWithRawEcdsa() public {
        address authority = vm.addr(AUTHORITY_KEY);
        BH03RejectingPolicyWallet policy = new BH03RejectingPolicyWallet();
        vm.etch(authority, abi.encodePacked(hex"ef0100", address(policy)));
        assertEq(authority.code.length, 23);

        // The ACM constructor's ContractRequired check accepts the address.
        ArbitrationCaseManager manager = new ArbitrationCaseManager(
            address(new BH03RejectingPolicyWallet()),
            authority,
            address(new BH03RejectingPolicyWallet()),
            address(new BH03RejectingPolicyWallet()),
            address(new ArbitrationAwardAuthority(vm.addr(0xAA1), vm.addr(0xAA2), vm.addr(0xAA3)))
        );
        assertEq(manager.sineraApprovalAuthority(), authority);

        bytes32 digest = keccak256("any ACM consensus digest");
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(AUTHORITY_KEY, digest);
        bytes memory signature = abi.encodePacked(r, s, v);

        // ACM._validateSignatures uses isValidSignatureNow: ECDSA is tried before ERC-1271.
        assertTrue(SignatureChecker.isValidSignatureNow(authority, digest, signature));
        // A contract-only (ERC-1271) check does not accept the same raw key signature.
        assertFalse(SignatureChecker.isValidERC1271SignatureNow(authority, digest, signature));
    }
}
