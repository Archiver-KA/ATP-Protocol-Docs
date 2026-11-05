// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";
import { SignatureChecker } from "openzeppelin-contracts/utils/cryptography/SignatureChecker.sol";
import { BscTestnetAuthorityWallet } from "./BscTestnetAuthorityWallet.sol";

contract TestnetAuthorityCallTarget {
    address public caller;
    uint256 public received;
    bytes32 public recorded;

    error TargetFailure(uint256 code, bytes32 context);

    function record(bytes32 value) external payable returns (bytes32) {
        caller = msg.sender;
        received += msg.value;
        recorded = value;
        return keccak256(abi.encode(value, msg.sender, msg.value));
    }

    function fail(uint256 code, bytes32 context) external pure {
        revert TargetFailure(code, context);
    }

    function emptyRevert() external pure {
        assembly ("memory-safe") { revert(0, 0) }
    }
}

/// @dev Public fixture keys only; neither is selected as an actual deployment owner.
///      PREPARED ONLY until a separately scheduled compile/test run is recorded.
contract BscTestnetAuthorityWalletTest is Test {
    uint256 private constant OWNER_KEY = 0xA17;
    uint256 private constant OUTSIDER_KEY = 0xB18;
    uint256 private constant CURVE_ORDER =
        0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141;
    bytes32 private constant DIGEST = keccak256("ATP testnet wallet domain-separated fixture");
    bytes4 private constant INVALID_SIGNATURE = 0xffffffff;

    BscTestnetAuthorityWallet private wallet;
    TestnetAuthorityCallTarget private target;
    address private owner;
    address private outsider;

    function setUp() public {
        vm.chainId(97);
        owner = vm.addr(OWNER_KEY);
        outsider = vm.addr(OUTSIDER_KEY);
        wallet = new BscTestnetAuthorityWallet(owner);
        target = new TestnetAuthorityCallTarget();
    }

    function test_ValidOwnerSignatureAcceptedByActualERC1271Consumer() public {
        bytes memory proof = _signature(OWNER_KEY, DIGEST);
        assertEq(wallet.owner(), owner);
        assertEq(wallet.BSC_TESTNET_CHAIN_ID(), 97);
        assertEq(wallet.isValidSignature(DIGEST, proof), IERC1271.isValidSignature.selector);
        assertTrue(SignatureChecker.isValidERC1271SignatureNow(address(wallet), DIGEST, proof));
    }

    function test_InvalidSignerAndAlteredDigestAreRejected() public {
        bytes memory outsiderProof = _signature(OUTSIDER_KEY, DIGEST);
        bytes memory ownerProof = _signature(OWNER_KEY, DIGEST);
        bytes32 different = keccak256("different ATP fixture digest");
        assertEq(wallet.isValidSignature(DIGEST, outsiderProof), INVALID_SIGNATURE);
        assertEq(wallet.isValidSignature(different, ownerProof), INVALID_SIGNATURE);
        assertFalse(SignatureChecker.isValidERC1271SignatureNow(address(wallet), DIGEST, outsiderProof));
        assertFalse(SignatureChecker.isValidERC1271SignatureNow(address(wallet), different, ownerProof));
    }

    function test_MalformedLengthInvalidVAndHighSAreRejectedWithoutRevert() public {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(OWNER_KEY, DIGEST);
        assertEq(wallet.isValidSignature(DIGEST, bytes("")), INVALID_SIGNATURE);
        // Compact 64-byte encoding is not accepted by the pinned bytes-signature overload.
        assertEq(wallet.isValidSignature(DIGEST, abi.encodePacked(r, s)), INVALID_SIGNATURE);
        assertEq(wallet.isValidSignature(DIGEST, abi.encodePacked(r, s, uint8(0))), INVALID_SIGNATURE);
        bytes32 highS = bytes32(CURVE_ORDER - uint256(s));
        uint8 flippedV = v == 27 ? 28 : 27;
        assertEq(wallet.isValidSignature(DIGEST, abi.encodePacked(r, highS, flippedV)), INVALID_SIGNATURE);
        assertEq(wallet.isValidSignature(DIGEST, abi.encodePacked(r, s, v)), IERC1271.isValidSignature.selector);
    }

    function test_UnauthorizedExecuteCannotReachTarget() public {
        bytes32 value = bytes32(uint256(0xCA11));
        vm.prank(outsider);
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.UnauthorizedOwner.selector, outsider));
        wallet.execute(address(target), 0, abi.encodeCall(target.record, (value)));
        assertEq(target.caller(), address(0));
        assertEq(target.recorded(), bytes32(0));
        assertEq(target.received(), 0);
    }

    function test_OwnerExecutePreservesWalletCallerIdentityReturnDataAndValue() public {
        bytes32 value = bytes32(uint256(0xCA12));
        vm.deal(address(wallet), 1 ether);
        vm.prank(owner);
        bytes memory returned = wallet.execute(address(target), 0.25 ether, abi.encodeCall(target.record, (value)));
        assertEq(target.caller(), address(wallet));
        assertEq(target.recorded(), value);
        assertEq(target.received(), 0.25 ether);
        assertEq(address(target).balance, 0.25 ether);
        assertEq(address(wallet).balance, 0.75 ether);
        assertEq(abi.decode(returned, (bytes32)), keccak256(abi.encode(value, address(wallet), uint256(0.25 ether))));
    }

    function test_TargetRevertBytesArePreservedExactly() public {
        bytes32 context = bytes32(uint256(0xFA17));
        bytes memory expected = abi.encodeWithSelector(TestnetAuthorityCallTarget.TargetFailure.selector, 73, context);
        vm.prank(owner);
        (bool ok, bytes memory returned) = address(wallet).call(
            abi.encodeCall(wallet.execute, (address(target), 0, abi.encodeCall(target.fail, (73, context))))
        );
        assertFalse(ok);
        assertEq(returned, expected);
    }

    function test_EmptyTargetRevertIsNotReplacedOrSwallowed() public {
        vm.prank(owner);
        (bool ok, bytes memory returned) = address(wallet).call(
            abi.encodeCall(wallet.execute, (address(target), 0, abi.encodeCall(target.emptyRevert, ())))
        );
        assertFalse(ok);
        assertEq(returned.length, 0);
    }

    function test_ExecuteRejectsNonContractDestination() public {
        vm.prank(owner);
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.TargetHasNoCode.selector, outsider));
        wallet.execute(outsider, 0, abi.encodeCall(target.record, (bytes32(uint256(1)))));
        vm.prank(owner);
        vm.expectRevert(BscTestnetAuthorityWallet.ZeroTarget.selector);
        wallet.execute(address(0), 0, bytes(""));
    }

    function test_PlainNativeDepositAndOwnerRecoveryWithEmptyCalldata() public {
        vm.deal(address(this), 1 ether);
        (bool funded,) = address(wallet).call{ value: 0.4 ether }(bytes(""));
        assertTrue(funded);
        assertEq(address(wallet).balance, 0.4 ether);
        uint256 ownerBefore = owner.balance;
        vm.prank(outsider);
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.UnauthorizedOwner.selector, outsider));
        wallet.execute(owner, 0.4 ether, bytes(""));
        assertEq(address(wallet).balance, 0.4 ether);
        vm.prank(owner);
        bytes memory returned = wallet.execute(owner, 0.4 ether, bytes(""));
        assertEq(returned.length, 0);
        assertEq(address(wallet).balance, 0);
        assertEq(owner.balance, ownerBefore + 0.4 ether);
    }

    function test_AttachedValueCanFundExplicitExecution() public {
        bytes32 value = bytes32(uint256(0xCA13));
        vm.deal(owner, 1 ether);
        vm.prank(owner);
        wallet.execute{ value: 0.2 ether }(address(target), 0.2 ether, abi.encodeCall(target.record, (value)));
        assertEq(target.caller(), address(wallet));
        assertEq(target.received(), 0.2 ether);
        assertEq(address(wallet).balance, 0);
    }

    function test_ConstructorRejectsZeroAndDeployedContractOwner() public {
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.InvalidOwner.selector, address(0)));
        new BscTestnetAuthorityWallet(address(0));
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.InvalidOwner.selector, address(target)));
        new BscTestnetAuthorityWallet(address(target));
    }

    function test_ConstructorRejectsEthereumAndBscMainnet() public {
        vm.chainId(1);
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.WrongChain.selector, uint256(1)));
        new BscTestnetAuthorityWallet(owner);
        vm.chainId(56);
        vm.expectRevert(abi.encodeWithSelector(BscTestnetAuthorityWallet.WrongChain.selector, uint256(56)));
        new BscTestnetAuthorityWallet(owner);
        vm.chainId(97);
        BscTestnetAuthorityWallet allowed = new BscTestnetAuthorityWallet(owner);
        assertEq(allowed.owner(), owner);
    }

    function _signature(uint256 key, bytes32 digest) private returns (bytes memory) {
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(key, digest);
        return abi.encodePacked(r, s, v);
    }
}
