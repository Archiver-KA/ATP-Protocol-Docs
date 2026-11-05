// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";

library IdentityValidator {
    error InvalidRootSignature(address root);

    function requireValidSignature(address root, bytes32 digest, bytes memory signature)
        internal
        view
    {
        if (!SignatureChecker.isValidSignatureNow(root, digest, signature)) {
            revert InvalidRootSignature(root);
        }
    }
}

