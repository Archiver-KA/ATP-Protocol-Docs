// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";
import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";

import { IArbitrationAwardAuthority } from "../interfaces/IArbitrationAwardAuthority.sol";
import { IArbitrationCaseManager } from "../interfaces/IArbitrationCaseManager.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";

/// @notice Immutable two-of-three award signing committee for ATP.
/// @dev No administrator, member rotation, transaction execution or custody API exists.
///      Committee members may be EOAs or ERC-1271 wallets; contract signature validity is
///      checked at execution time. The case manager binds this address and committeeHash
///      into the policy accepted by the roots and supplies the domain-separated award digest.
contract ArbitrationAwardAuthority is IArbitrationAwardAuthority {
    bytes32 public constant COMMITTEE_TYPEHASH = keccak256(
        "ArbitrationAwardCommittee(address firstMember,address secondMember,address thirdMember,uint256 threshold)"
    );

    bytes4 private constant INVALID_SIGNATURE = 0xffffffff;

    address private immutable _firstMember;
    address private immutable _secondMember;
    address private immutable _thirdMember;

    bytes32 public immutable override committeeHash;

    error ZeroMember();
    error DuplicateMember(address member);
    error InvalidMemberIndex(uint256 index);

    constructor(address firstMember_, address secondMember_, address thirdMember_) {
        if (firstMember_ == address(0) || secondMember_ == address(0) || thirdMember_ == address(0))
        {
            revert ZeroMember();
        }
        if (firstMember_ == secondMember_ || firstMember_ == thirdMember_) {
            revert DuplicateMember(firstMember_);
        }
        if (secondMember_ == thirdMember_) revert DuplicateMember(secondMember_);

        _firstMember = firstMember_;
        _secondMember = secondMember_;
        _thirdMember = thirdMember_;
        committeeHash = keccak256(
            abi.encode(COMMITTEE_TYPEHASH, firstMember_, secondMember_, thirdMember_, uint256(2))
        );
    }

    function protocolVersion() external pure override returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function threshold() external pure override returns (uint256) {
        return 2;
    }

    function memberCount() external pure override returns (uint256) {
        return 3;
    }

    function memberAt(uint256 index) external view override returns (address) {
        if (index == 0) return _firstMember;
        if (index == 1) return _secondMember;
        if (index == 2) return _thirdMember;
        revert InvalidMemberIndex(index);
    }

    function members() external view override returns (address[3] memory) {
        return [_firstMember, _secondMember, _thirdMember];
    }

    /// @notice Verify exactly two distinct committee members over the supplied digest.
    /// @param proof Canonical abi.encode(SignerSignature first, SignerSignature second).
    /// @dev Pair order does not matter. Invalid signatures return 0xffffffff. Malformed ABI
    ///      may revert; an ERC-1271 caller must treat both a revert and a wrong magic value as
    ///      invalid. No digest is authorized merely because a member submitted the call.
    function isValidSignature(bytes32 digest, bytes calldata proof)
        external
        view
        override
        returns (bytes4)
    {
        (
            IArbitrationCaseManager.SignerSignature memory first,
            IArbitrationCaseManager.SignerSignature memory second
        ) = abi.decode(
            proof,
            (IArbitrationCaseManager.SignerSignature, IArbitrationCaseManager.SignerSignature)
        );

        if (
            first.signer == second.signer || !_isMember(first.signer) || !_isMember(second.signer)
                || keccak256(proof) != keccak256(abi.encode(first, second))
        ) return INVALID_SIGNATURE;
        if (!SignatureChecker.isValidSignatureNow(first.signer, digest, first.signature)) {
            return INVALID_SIGNATURE;
        }
        if (!SignatureChecker.isValidSignatureNow(second.signer, digest, second.signature)) {
            return INVALID_SIGNATURE;
        }
        return IERC1271.isValidSignature.selector;
    }

    function _isMember(address signer) private view returns (bool) {
        return signer == _firstMember || signer == _secondMember || signer == _thirdMember;
    }
}
