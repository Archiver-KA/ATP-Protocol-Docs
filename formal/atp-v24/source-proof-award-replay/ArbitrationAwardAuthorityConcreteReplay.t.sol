// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ArbitrationAwardAuthoritySourceProof } from
    "../source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol";

/// @notice Concrete EVM replay of the retained symbolic suffix finding.
/// @dev Imports the unchanged original predicate and production authority. These tests use
///      real Keccak; they do not turn the original Halmos counterexample into a formal PASS.
contract ArbitrationAwardAuthorityConcreteReplay is ArbitrationAwardAuthoritySourceProof {
    function test_ReportedZeroSuffixWithZeroDigest() public {
        check_TrailingByteRejected(bytes32(0), 0);
    }

    function test_All256SuffixesWithZeroDigest() public {
        _everySuffix(bytes32(0));
    }

    function test_All256SuffixesWithMaxDigest() public {
        _everySuffix(bytes32(type(uint256).max));
    }

    function test_All256SuffixesWithNamedDigest() public {
        _everySuffix(keccak256("ATP v2.4 concrete canonical-proof replay"));
    }

    function _everySuffix(bytes32 digest) private {
        for (uint256 suffix; suffix < 256; ++suffix) {
            check_TrailingByteRejected(digest, uint8(suffix));
        }
    }
}
