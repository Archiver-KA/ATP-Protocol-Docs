// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { ATPReceipt } from "../../src/receipt/ATPReceipt.sol";
import { IAtomCore } from "../../src/interfaces/IAtomCore.sol";
import { IArbitrationCaseManager } from "../../src/interfaces/IArbitrationCaseManager.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract ReceiptPeripheralCore is IAtomCore {
    mapping(bytes32 atomId => ReceiptData data) private _data;

    function setReceipt(
        bytes32 atomId,
        address root,
        bytes32 objectRef,
        bytes32 assetId,
        uint256 quantity,
        ATPTypes.TerminalOutcome outcome,
        bool finalized
    ) external {
        // Supply the current coherent projection shape; the bounded claims below still concern
        // receipt ownership, immutability and isolation, not Core settlement validity.
        bool dispute = outcome == ATPTypes.TerminalOutcome.REFUND;
        _data[atomId] = ReceiptData({
            atomId: atomId,
            configId: keccak256("PERIPHERAL_RECEIPT_CONFIG"),
            rootBuyer: root,
            rootSeller: address(0x5E11),
            objectRef: objectRef,
            assetId: assetId,
            quantity: quantity,
            openingMode: ATPTypes.DisputeOpeningMode.EITHER_ROOT,
            disputeOpened: dispute,
            openedBy: dispute ? root : address(0),
            route: dispute
                ? FinalizationRoute.DISPUTE_BUYER_SELLER
                : FinalizationRoute.ACTIVE_TIMEOUT,
            finalizedBy: root,
            outcome: outcome,
            sellerShareBps: outcome == ATPTypes.TerminalOutcome.RELEASE ? 10_000 : 0,
            decisionHash: keccak256("PERIPHERAL_RECEIPT_DECISION"),
            evidenceHash: dispute ? keccak256("PERIPHERAL_RECEIPT_EVIDENCE") : bytes32(0),
            resolutionId: keccak256("PERIPHERAL_RECEIPT_RESOLUTION"),
            caseNonce: dispute ? 1 : 0,
            finalizedAt: finalized ? 1 : 0,
            caseTraceSequence: dispute ? 1 : 0,
            caseTraceRoot: dispute ? keccak256("PERIPHERAL_RECEIPT_TRACE") : bytes32(0),
            finalized: finalized
        });
    }

    function executeTimeout(bytes32) external pure returns (bool) {
        return true;
    }

    function finalizeDisputeByConsensus(
        bytes32,
        IArbitrationCaseManager.ConsensusRoute,
        ATPTypes.SettlementDecision calldata,
        bytes32,
        bytes32,
        uint64,
        IArbitrationCaseManager.SignerSignature calldata,
        IArbitrationCaseManager.SignerSignature calldata
    ) external { }

    function finalizeDisputeByAward(
        bytes32,
        ATPTypes.SettlementDecision calldata,
        bytes32,
        bytes32,
        uint64,
        bytes calldata
    ) external { }

    function isValidResolutionDecision(bytes32, ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bool)
    {
        return false;
    }

    function hashSettlementDecision(ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bytes32)
    {
        return bytes32(0);
    }

    function receiptData(bytes32 atomId) external view returns (ReceiptData memory) {
        return _data[atomId];
    }
}

contract ATPReceiptPeripheralBurnHarness is ATPReceipt {
    constructor(address atomCore_) ATPReceipt(atomCore_, address(0)) { }

    function burn(uint256 tokenId) external {
        _burn(tokenId);
    }
}

/// @notice Production-import source obligations for the single, soulbound ATP receipt.
/// @dev Bounded receipt slices only. Full RECEIPT/CAEM claims remain OPEN.
contract ATPReceiptPeripheralProof is Test {
    address private constant ROOT_A = address(0xB0B);
    address private constant ROOT_B = address(0xB0C);
    address private constant KEEPER = address(0xB07);
    address private constant RECIPIENT = address(0xCAFE);
    bytes32 private constant ATOM_A = keccak256("PERIPHERAL_RECEIPT_ATOM_A");
    bytes32 private constant ATOM_B = keccak256("PERIPHERAL_RECEIPT_ATOM_B");
    bytes32 private constant OBJECT_A = keccak256("PERIPHERAL_RECEIPT_OBJECT_A");
    bytes32 private constant OBJECT_B = keccak256("PERIPHERAL_RECEIPT_OBJECT_B");
    bytes32 private constant ASSET_A = keccak256("PERIPHERAL_RECEIPT_ASSET_A");
    bytes32 private constant ASSET_B = keccak256("PERIPHERAL_RECEIPT_ASSET_B");

    ReceiptPeripheralCore private core;
    ATPReceipt private receipt;

    function setUp() public {
        core = new ReceiptPeripheralCore();
        receipt = new ATPReceipt(address(core), address(0));
    }

    /// RECEIPT-01/02 slice: permissionless claim snapshots finalized production-view data once.
    function check_ReceiptPermissionlessClaimSnapshotsData(uint64 quantitySeed) public {
        uint256 quantity = uint256(quantitySeed);
        core.setReceipt(
            ATOM_A, ROOT_A, OBJECT_A, ASSET_A, quantity, ATPTypes.TerminalOutcome.RELEASE, true
        );
        vm.prank(KEEPER);
        uint256 tokenId = receipt.claim(ATOM_A);
        assert(tokenId == uint256(ATOM_A));
        assert(receipt.ownerOf(tokenId) == ROOT_A);
        assert(receipt.isClaimed(ATOM_A));
        assert(receipt.locked(tokenId));

        core.setReceipt(ATOM_A, ROOT_B, OBJECT_B, ASSET_B, 7, ATPTypes.TerminalOutcome.REFUND, true);
        ATPReceipt.ReceiptRecord memory stored = receipt.receiptOf(tokenId);
        assert(stored.atomId == ATOM_A);
        assert(stored.rootBuyer == ROOT_A);
        assert(stored.objectRef == OBJECT_A);
        assert(stored.assetId == ASSET_A);
        assert(stored.quantity == quantity);
        assert(stored.outcome == ATPTypes.TerminalOutcome.RELEASE);
    }

    /// RECEIPT-02 slice: pending claims and replay both fail without changing the projection.
    function check_ReceiptPendingAndReplayAreStutter() public {
        core.setReceipt(ATOM_A, ROOT_A, OBJECT_A, ASSET_A, 1, ATPTypes.TerminalOutcome.NONE, false);
        (bool pending,) = address(receipt).call(abi.encodeCall(ATPReceipt.claim, (ATOM_A)));
        assert(!pending);
        assert(!receipt.isClaimed(ATOM_A));

        core.setReceipt(
            ATOM_A, ROOT_A, OBJECT_A, ASSET_A, 1, ATPTypes.TerminalOutcome.RELEASE, true
        );
        uint256 tokenId = receipt.claim(ATOM_A);
        (bool replay,) = address(receipt).call(abi.encodeCall(ATPReceipt.claim, (ATOM_A)));
        assert(!replay);
        assert(receipt.ownerOf(tokenId) == ROOT_A);
    }

    /// RECEIPT-03/04 slice: approvals cannot make transfer entrypoints move a receipt.
    function check_ReceiptApprovalsCannotBypassSoulbound() public {
        _finalizeA();
        uint256 tokenId = receipt.claim(ATOM_A);
        vm.prank(ROOT_A);
        receipt.approve(RECIPIENT, tokenId);

        vm.prank(RECIPIENT);
        (bool transferOk,) = address(receipt)
            .call(
                abi.encodeWithSignature(
                    "transferFrom(address,address,uint256)", ROOT_A, RECIPIENT, tokenId
                )
            );
        assert(!transferOk);
        assert(receipt.ownerOf(tokenId) == ROOT_A);

        vm.prank(ROOT_A);
        (bool safeOk,) = address(receipt)
            .call(
                abi.encodeWithSignature(
                    "safeTransferFrom(address,address,uint256)", ROOT_A, RECIPIENT, tokenId
                )
            );
        assert(!safeOk);
        assert(receipt.ownerOf(tokenId) == ROOT_A);
    }

    /// RECEIPT-04 slice: the inherited internal burn path is also permanently blocked.
    function check_ReceiptBurnPathIsSoulbound() public {
        ATPReceiptPeripheralBurnHarness burnable =
            new ATPReceiptPeripheralBurnHarness(address(core));
        _finalizeA();
        uint256 tokenId = burnable.claim(ATOM_A);
        (bool burned,) =
            address(burnable).call(abi.encodeCall(ATPReceiptPeripheralBurnHarness.burn, (tokenId)));
        assert(!burned);
        assert(burnable.ownerOf(tokenId) == ROOT_A);
        assert(burnable.locked(tokenId));
    }

    /// RECEIPT-05 bounded multi-atom slice: claims in reverse order remain atom/root isolated.
    function check_ReceiptTwoAtomProjectionIsIndependent(uint32 firstSeed, uint32 secondSeed)
        public
    {
        core.setReceipt(
            ATOM_A,
            ROOT_A,
            OBJECT_A,
            ASSET_A,
            uint256(firstSeed),
            ATPTypes.TerminalOutcome.RELEASE,
            true
        );
        core.setReceipt(
            ATOM_B,
            ROOT_B,
            OBJECT_B,
            ASSET_B,
            uint256(secondSeed),
            ATPTypes.TerminalOutcome.REFUND,
            true
        );
        uint256 tokenB = receipt.claim(ATOM_B);
        uint256 tokenA = receipt.claim(ATOM_A);
        assert(receipt.ownerOf(tokenA) == ROOT_A);
        assert(receipt.ownerOf(tokenB) == ROOT_B);
        ATPReceipt.ReceiptRecord memory storedA = receipt.receiptOf(tokenA);
        ATPReceipt.ReceiptRecord memory storedB = receipt.receiptOf(tokenB);
        assert(storedA.atomId == ATOM_A && storedB.atomId == ATOM_B);
        assert(storedA.quantity == uint256(firstSeed) && storedB.quantity == uint256(secondSeed));
        assert(storedA.outcome == ATPTypes.TerminalOutcome.RELEASE);
        assert(storedB.outcome == ATPTypes.TerminalOutcome.REFUND);
    }

    function _finalizeA() private {
        core.setReceipt(
            ATOM_A, ROOT_A, OBJECT_A, ASSET_A, 1, ATPTypes.TerminalOutcome.RELEASE, true
        );
    }
}
