// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IERC1271 } from "openzeppelin-contracts/interfaces/IERC1271.sol";

import { IProtocolModule } from "./IProtocolModule.sol";

/// @notice Immutable two-of-three committee that validates ATP award signatures.
/// @dev The caller must supply the domain-separated award digest committed by the case manager.
///      The authority checks signatures only; it cannot consume a case or move settlement assets.
interface IArbitrationAwardAuthority is IERC1271, IProtocolModule {
    /// @notice Typed commitment to the ordered three members and the fixed threshold.
    function committeeHash() external view returns (bytes32);

    function threshold() external pure returns (uint256);

    function memberCount() external pure returns (uint256);

    function memberAt(uint256 index) external view returns (address);

    function members() external view returns (address[3] memory);
}
