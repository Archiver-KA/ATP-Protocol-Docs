// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

library ATPConstants {
    string internal constant PROTOCOL_VERSION = "2.4.0";
    string internal constant EIP712_NAME = "ATP";
    string internal constant EIP712_VERSION = "2.4.0";

    bytes32 internal constant ATOM_ID_V1 = keccak256("ATP_ATOM_ID_V1");
    bytes32 internal constant CONFIG_ID_DOMAIN = keccak256("ATP_CONFIG_ID_V2_4");
    uint64 internal constant FILING_WINDOW = 14 days;

    uint256 internal constant BUY_CREATE_AND_ESCROW = 1 << 0;
    uint256 internal constant SELL_ACCEPT_ORIGINAL = 1 << 1;
    uint256 internal constant SELL_PROPOSE_REVISION = 1 << 2;
    uint256 internal constant BUY_REACCEPT_TERMS = 1 << 3;
    uint256 internal constant BUY_CONFIRM_COMPLETION = 1 << 4;
}
