// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ERC20 } from "openzeppelin-contracts/token/ERC20/ERC20.sol";
import { ERC20Permit } from "openzeppelin-contracts/token/ERC20/extensions/ERC20Permit.sol";

/// @notice Fixed-supply native economic asset for ATP.
/// @dev ORI compatibility and migration are intentionally outside protocol core.
contract SIN is ERC20, ERC20Permit {
    error ZeroInitialHolder();
    error ZeroInitialSupply();

    string public constant VERSION = "1.0.0";

    constructor(address initialHolder, uint256 initialSupply)
        ERC20("Sinera", "SIN")
        ERC20Permit("Sinera")
    {
        if (initialHolder == address(0)) revert ZeroInitialHolder();
        if (initialSupply == 0) revert ZeroInitialSupply();
        _mint(initialHolder, initialSupply);
    }
}
