// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";

import { ResolutionManager } from "../../src/resolution/ResolutionManager.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract ResolutionPeripheralCoreCaller {
    function open(
        ResolutionManager manager,
        bytes32 atomId,
        address buyer,
        address seller,
        uint64 deadline
    ) external returns (bool ok) {
        (ok,) = address(manager)
            .call(abi.encodeCall(ResolutionManager.openCase, (atomId, buyer, seller, deadline)));
    }
}

/// @notice Production-import source obligations for ResolutionManager.
/// @dev Bounded resolution slices only. Full RES/CAEM claims remain OPEN.
contract ResolutionManagerPeripheralProof is Test {
    address private constant BUYER = address(0xB0B);
    address private constant SELLER = address(0x5E11);
    address private constant RESOLVER = address(0xA11CE);
    bytes32 private constant ATOM_A = keccak256("PERIPHERAL_RESOLUTION_ATOM_A");
    bytes32 private constant ATOM_B = keccak256("PERIPHERAL_RESOLUTION_ATOM_B");
    bytes32 private constant ATOM_AUTH = keccak256("PERIPHERAL_RESOLUTION_ATOM_AUTH");

    ResolutionManager private manager;
    ResolutionPeripheralCoreCaller private coreCaller;

    function setUp() public {
        vm.warp(2_000_000);
        manager = new ResolutionManager(address(this), address(this));
        manager.grantRole(manager.RESOLVER_ROLE(), RESOLVER);
        coreCaller = new ResolutionPeripheralCoreCaller();
    }

    function isValidResolutionDecision(bytes32, ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bool)
    {
        return true;
    }

    /// RES-01/02 bounded slice: mismatched root approvals cannot materialize a decision.
    function check_ResolutionMutualApprovalsRequireSameHash() public {
        _open(ATOM_A);
        ATPTypes.SettlementDecision memory release = _release(keccak256("MUTUAL_RELEASE"));
        ATPTypes.SettlementDecision memory refund = _refund(keccak256("MUTUAL_REFUND"));

        vm.prank(BUYER);
        manager.approveDecision(ATOM_A, release);
        vm.prank(SELLER);
        manager.approveDecision(ATOM_A, refund);
        assert(!manager.hasDecision(ATOM_A));

        vm.prank(SELLER);
        manager.approveDecision(ATOM_A, release);
        assert(manager.hasDecision(ATOM_A));
        ATPTypes.SettlementDecision memory consumed = manager.consumeDecision(ATOM_A);
        assert(consumed.outcome == ATPTypes.TerminalOutcome.RELEASE);
        (,,,,,,, bool wasConsumed) = manager.caseStatus(ATOM_A);
        assert(wasConsumed);
    }

    /// RES-03 bounded terminal slice: a recorded decision is consumable at most once.
    function check_ResolutionDecisionConsumesAtMostOnce() public {
        _open(ATOM_A);
        vm.prank(RESOLVER);
        manager.recordDecision(ATOM_A, _release(keccak256("ONE_CONSUME")));
        manager.consumeDecision(ATOM_A);

        (bool second,) =
            address(manager).call(abi.encodeCall(ResolutionManager.consumeDecision, (ATOM_A)));
        assert(!second);
        assert(!manager.hasDecision(ATOM_A));
        (,,,,,,, bool wasConsumed) = manager.caseStatus(ATOM_A);
        assert(wasConsumed);
    }

    /// RES-04/AUTH bounded slice: extra role membership and the exact deadline are fail-closed.
    function check_ResolutionExactCoreAndDeadlineBoundary() public {
        manager.grantRole(manager.CORE_ROLE(), address(coreCaller));
        bool roleOpen =
            coreCaller.open(manager, ATOM_AUTH, BUYER, SELLER, uint64(block.timestamp + 1 days));
        assert(!roleOpen);

        uint64 deadline = uint64(block.timestamp + 100);
        manager.openCase(ATOM_AUTH, BUYER, SELLER, deadline);
        vm.warp(deadline);
        vm.prank(RESOLVER);
        (bool late,) = address(manager)
            .call(
                abi.encodeCall(
                    ResolutionManager.recordDecision,
                    (ATOM_AUTH, _release(keccak256("LATE_DECISION")))
                )
            );
        assert(!late);
        assert(!manager.hasDecision(ATOM_AUTH));
    }

    /// RES-01/03 bounded multi-atom slice: interleaved cases retain independent decisions.
    function check_ResolutionTwoCaseInterleavingIsIndependent() public {
        _open(ATOM_A);
        _open(ATOM_B);
        ATPTypes.SettlementDecision memory release = _release(keccak256("ATOM_A_RELEASE"));
        ATPTypes.SettlementDecision memory refund = _refund(keccak256("ATOM_B_REFUND"));

        vm.prank(BUYER);
        manager.approveDecision(ATOM_A, release);
        vm.prank(RESOLVER);
        manager.recordDecision(ATOM_B, refund);
        vm.prank(SELLER);
        manager.approveDecision(ATOM_A, release);

        ATPTypes.SettlementDecision memory consumedB = manager.consumeDecision(ATOM_B);
        assert(consumedB.outcome == ATPTypes.TerminalOutcome.REFUND);
        assert(manager.hasDecision(ATOM_A));
        assert(!manager.hasDecision(ATOM_B));
        ATPTypes.SettlementDecision memory consumedA = manager.consumeDecision(ATOM_A);
        assert(consumedA.outcome == ATPTypes.TerminalOutcome.RELEASE);
    }

    function _open(bytes32 atomId) private {
        manager.openCase(atomId, BUYER, SELLER, uint64(block.timestamp + 1 days));
    }

    function _release(bytes32 resolutionId)
        private
        pure
        returns (ATPTypes.SettlementDecision memory)
    {
        return ATPTypes.SettlementDecision({
            outcome: ATPTypes.TerminalOutcome.RELEASE,
            sellerShareBps: 10_000,
            entitledToBuyer: 10,
            consumedForBuyer: 0,
            unlockedToSeller: 0,
            burned: 0,
            resolutionId: resolutionId
        });
    }

    function _refund(bytes32 resolutionId)
        private
        pure
        returns (ATPTypes.SettlementDecision memory)
    {
        return ATPTypes.SettlementDecision({
            outcome: ATPTypes.TerminalOutcome.REFUND,
            sellerShareBps: 0,
            entitledToBuyer: 0,
            consumedForBuyer: 0,
            unlockedToSeller: 10,
            burned: 0,
            resolutionId: resolutionId
        });
    }
}
