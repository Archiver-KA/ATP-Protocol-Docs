// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";
import { IArbitrationCaseManager } from "../../../src/interfaces/IArbitrationCaseManager.sol";
import { ArbitrationAwardAuthority } from "../../../src/resolution/ArbitrationAwardAuthority.sol";

/// @dev Deterministic ERC-1271 environment, not a production wallet or cryptographic signer.
///      Each member accepts its own fixed 32-byte token for one configured digest. Mutable
///      response modes model a wallet denying, reverting or returning truncated magic.
contract AwardMemberSourceModel is IERC1271 {
    enum Mode {
        MATCH,
        WRONG_MAGIC,
        REVERT_CALL,
        SHORT_MAGIC
    }

    bytes32 private immutable _signatureToken;
    bytes32 public acceptedDigest;
    Mode public mode;

    constructor(bytes32 signatureToken) {
        _signatureToken = signatureToken;
    }

    function setDigest(bytes32 digest) external {
        acceptedDigest = digest;
    }

    function setMode(Mode nextMode) external {
        mode = nextMode;
    }

    function isValidSignature(bytes32 digest, bytes calldata signature)
        external
        view
        override
        returns (bytes4)
    {
        if (mode == Mode.REVERT_CALL) revert("MODEL_WALLET_REJECTS");
        if (mode == Mode.WRONG_MAGIC) return 0xffffffff;
        if (mode == Mode.SHORT_MAGIC) {
            // Correct-looking magic without the ABI's required full return word.
            assembly ("memory-safe") {
                mstore(0, shl(224, 0x1626ba7e))
                return(0, 4)
            }
        }
        if (digest != acceptedDigest || signature.length != 32) return 0xffffffff;
        if (abi.decode(signature, (bytes32)) != _signatureToken) return 0xffffffff;
        return IERC1271.isValidSignature.selector;
    }
}

/// @notice Scoped production-import obligations for the actual immutable award authority.
/// @dev PREPARED ONLY until an exact-source prover run is recorded. ERC-1271 models replace
///      real wallets. No ECDSA, ACM typed-data, settlement or whole-protocol proof is claimed.
contract ArbitrationAwardAuthoritySourceProof is Test {
    bytes32 private constant TOKEN_1 = bytes32(uint256(0xA101));
    bytes32 private constant TOKEN_2 = bytes32(uint256(0xA202));
    bytes32 private constant TOKEN_3 = bytes32(uint256(0xA303));
    bytes32 private constant TOKEN_OUTSIDER = bytes32(uint256(0xAFF4));

    ArbitrationAwardAuthority private authority;
    AwardMemberSourceModel private member1;
    AwardMemberSourceModel private member2;
    AwardMemberSourceModel private member3;
    AwardMemberSourceModel private outsider;

    function setUp() public {
        member1 = new AwardMemberSourceModel(TOKEN_1);
        member2 = new AwardMemberSourceModel(TOKEN_2);
        member3 = new AwardMemberSourceModel(TOKEN_3);
        outsider = new AwardMemberSourceModel(TOKEN_OUTSIDER);
        authority = new ArbitrationAwardAuthority(address(member1), address(member2), address(member3));
    }

    /// Every committee pair and both proof orders can actually authorize a selected digest.
    function check_DistinctMemberPairAndReverse(bytes32 digest, uint8 pair) public {
        vm.assume(pair < 3);
        _authorizeDigest(digest);
        (address a, bytes32 tokenA, address b, bytes32 tokenB) = _pair(pair);

        assert(_accepted(digest, _proof(a, abi.encode(tokenA), b, abi.encode(tokenB))));
        assert(_accepted(digest, _proof(b, abi.encode(tokenB), a, abi.encode(tokenA))));
    }

    /// Two identical valid approvals do not become two committee votes.
    function check_DuplicateMemberRejected(bytes32 digest, uint8 memberIndex) public {
        vm.assume(memberIndex < 3);
        _authorizeDigest(digest);
        (address signer, bytes32 token) = _member(memberIndex);

        assert(!_accepted(digest, _proof(signer, abi.encode(token), signer, abi.encode(token))));
    }

    /// A conforming and approving ERC-1271 wallet outside the immutable set has no vote.
    function check_ApprovingOutsiderRejected(bytes32 digest, uint8 memberIndex) public {
        vm.assume(memberIndex < 3);
        _authorizeDigest(digest);
        (address signer, bytes32 token) = _member(memberIndex);

        bytes memory memberSignature = abi.encode(token);
        bytes memory outsiderSignature = abi.encode(TOKEN_OUTSIDER);
        assert(!_accepted(digest, _proof(address(outsider), outsiderSignature, signer, memberSignature)));
        assert(!_accepted(digest, _proof(signer, memberSignature, address(outsider), outsiderSignature)));
    }

    /// A canonical two-slot package with only one real approval fails closed.
    function check_MissingSecondSignatureRejected(bytes32 digest) public {
        _authorizeDigest(digest);
        bytes memory proof = _proof(address(member1), abi.encode(TOKEN_1), address(member2), "");

        assert(!_accepted(digest, proof));
    }

    /// A one-tuple ABI package cannot be accepted as the required two-tuple proof.
    function check_SingleTupleProofRejected(bytes32 digest) public {
        _authorizeDigest(digest);
        bytes memory single = abi.encode(
            IArbitrationCaseManager.SignerSignature({
                signer: address(member1), signature: abi.encode(TOKEN_1)
            })
        );

        assert(!_accepted(digest, single));
    }

    /// Real production forwarding must preserve the digest seen by each member wallet.
    function check_DigestBinding(bytes32 agreedDigest, bytes32 differentDigest) public {
        vm.assume(agreedDigest != differentDigest);
        _authorizeDigest(agreedDigest);
        bytes memory proof = _validPair12();

        assert(_accepted(agreedDigest, proof));
        assert(!_accepted(differentDigest, proof));
        assert(_accepted(agreedDigest, proof));
    }

    /// Replacing the second member's approval with any other 32-byte token fails.
    function check_MemberSignatureBinding(bytes32 digest, bytes32 wrongToken) public {
        vm.assume(wrongToken != TOKEN_2);
        _authorizeDigest(digest);
        bytes memory proof =
            _proof(address(member1), abi.encode(TOKEN_1), address(member2), abi.encode(wrongToken));

        assert(!_accepted(digest, proof));
        assert(_accepted(digest, _validPair12()));
    }

    /// Either signer returning wrong magic is insufficient even when the other signer approves.
    function check_WrongMagicFailsClosed(bytes32 digest, bool denyFirst) public {
        _authorizeDigest(digest);
        AwardMemberSourceModel denying = denyFirst ? member1 : member2;
        denying.setMode(AwardMemberSourceModel.Mode.WRONG_MAGIC);

        assert(!_accepted(digest, _validPair12()));
        denying.setMode(AwardMemberSourceModel.Mode.MATCH);
        assert(_accepted(digest, _validPair12()));
    }

    /// ERC-1271 wallet reverts cannot turn into approval or leave a cached approval behind.
    function check_RevertingMemberFailsClosed(bytes32 digest, bool revertFirst) public {
        _authorizeDigest(digest);
        AwardMemberSourceModel rejecting = revertFirst ? member1 : member2;
        rejecting.setMode(AwardMemberSourceModel.Mode.REVERT_CALL);

        assert(!_accepted(digest, _validPair12()));
        rejecting.setMode(AwardMemberSourceModel.Mode.MATCH);
        assert(_accepted(digest, _validPair12()));
    }

    /// A raw four-byte magic return is not a conforming ABI bytes4 response.
    function check_TruncatedMagicFailsClosed(bytes32 digest, bool truncateFirst) public {
        _authorizeDigest(digest);
        AwardMemberSourceModel rejecting = truncateFirst ? member1 : member2;
        rejecting.setMode(AwardMemberSourceModel.Mode.SHORT_MAGIC);

        assert(!_accepted(digest, _validPair12()));
        rejecting.setMode(AwardMemberSourceModel.Mode.MATCH);
        assert(_accepted(digest, _validPair12()));
    }

    /// The decoder accepting a suffix must not bypass the production canonical encoding check.
    function check_TrailingByteRejected(bytes32 digest, uint8 suffix) public {
        _authorizeDigest(digest);
        bytes memory canonical = _validPair12();
        bytes memory noncanonical = abi.encodePacked(canonical, bytes1(suffix));

        assert(_accepted(digest, canonical));
        assert(!_accepted(digest, noncanonical));
    }

    /// An arbitrary relayer, including a committee member, is never an implicit second signature.
    function check_ArbitraryCallerHasNoImplicitVote(bytes32 digest, address caller) public {
        _authorizeDigest(digest);
        bytes memory goodProof = _validPair12();
        bytes memory oneApproval =
            _proof(address(member1), abi.encode(TOKEN_1), address(member2), "");

        vm.prank(caller);
        assert(_accepted(digest, goodProof));
        vm.prank(caller);
        assert(!_accepted(digest, oneApproval));
    }

    /// A mismatched signer address cannot borrow an approval intended for another wallet.
    function check_SwappedSignatureTokensRejected(bytes32 digest) public {
        _authorizeDigest(digest);
        bytes memory swapped =
            _proof(address(member1), abi.encode(TOKEN_2), address(member2), abi.encode(TOKEN_1));

        assert(!_accepted(digest, swapped));
        assert(_accepted(digest, _validPair12()));
    }

    function _authorizeDigest(bytes32 digest) private {
        member1.setDigest(digest);
        member2.setDigest(digest);
        member3.setDigest(digest);
        outsider.setDigest(digest);
    }

    function _member(uint8 index) private view returns (address signer, bytes32 token) {
        if (index == 0) return (address(member1), TOKEN_1);
        if (index == 1) return (address(member2), TOKEN_2);
        return (address(member3), TOKEN_3);
    }

    function _pair(uint8 pair)
        private
        view
        returns (address a, bytes32 tokenA, address b, bytes32 tokenB)
    {
        if (pair == 0) return (address(member1), TOKEN_1, address(member2), TOKEN_2);
        if (pair == 1) return (address(member1), TOKEN_1, address(member3), TOKEN_3);
        return (address(member2), TOKEN_2, address(member3), TOKEN_3);
    }

    function _validPair12() private view returns (bytes memory) {
        return _proof(address(member1), abi.encode(TOKEN_1), address(member2), abi.encode(TOKEN_2));
    }

    function _proof(address a, bytes memory signatureA, address b, bytes memory signatureB)
        private
        pure
        returns (bytes memory)
    {
        return abi.encode(
            IArbitrationCaseManager.SignerSignature({ signer: a, signature: signatureA }),
            IArbitrationCaseManager.SignerSignature({ signer: b, signature: signatureB })
        );
    }

    function _accepted(bytes32 digest, bytes memory proof) private view returns (bool) {
        (bool ok, bytes memory returned) = address(authority).staticcall(
            abi.encodeCall(ArbitrationAwardAuthority.isValidSignature, (digest, proof))
        );
        if (!ok || returned.length != 32) return false;
        return abi.decode(returned, (bytes4)) == IERC1271.isValidSignature.selector;
    }
}
