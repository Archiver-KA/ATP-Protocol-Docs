// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IProtocolModule {
    function protocolVersion() external pure returns (string memory);
}

