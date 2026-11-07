// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";

import { ATPTypes } from "../../src/types/ATPTypes.sol";
import { ATPConstants } from "../../src/libraries/ATPConstants.sol";
import { AtomCore } from "../../src/core/AtomCore.sol";
import { ProtocolConfigRegistry } from "../../src/config/ProtocolConfigRegistry.sol";
import { EscrowVault } from "../../src/settlement/EscrowVault.sol";
import { SettlementEngine } from "../../src/settlement/SettlementEngine.sol";
import { IAssetRegistry } from "../../src/interfaces/IAssetRegistry.sol";
import { IEscrowVault } from "../../src/interfaces/IEscrowVault.sol";
import { IIntentValidator } from "../../src/interfaces/IIntentValidator.sol";
import { IProtocolConfigRegistry } from "../../src/interfaces/IProtocolConfigRegistry.sol";
import { ISettlementEngine } from "../../src/interfaces/ISettlementEngine.sol";
import { ISettlementFeePolicy } from "../../src/interfaces/ISettlementFeePolicy.sol";

/// @dev Exact synchronous mock instantiating the scoped ASM-TOKEN-01 environment.
contract ExactTokenSourceProofMock is IERC20 {
    mapping(address account => uint256 amount) private _balances;
    mapping(address owner => mapping(address spender => uint256 amount)) private _allowances;

    uint256 private _totalSupply;
    address private _revertRecipient;
    address private _creditShortfallRecipient;
    address private _senderSurchargeRecipient;

    function setRevertRecipient(address recipient) external {
        _revertRecipient = recipient;
    }

    function setCreditShortfallRecipient(address recipient) external {
        _creditShortfallRecipient = recipient;
    }

    function setSenderSurchargeRecipient(address recipient) external {
        _senderSurchargeRecipient = recipient;
    }

    function mint(address recipient, uint256 amount) external {
        _totalSupply += amount;
        _balances[recipient] += amount;
        emit Transfer(address(0), recipient, amount);
    }

    function totalSupply() external view returns (uint256) {
        return _totalSupply;
    }

    function balanceOf(address account) external view returns (uint256) {
        return _balances[account];
    }

    function allowance(address owner, address spender) external view returns (uint256) {
        return _allowances[owner][spender];
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        _allowances[msg.sender][spender] = amount;
        emit Approval(msg.sender, spender, amount);
        return true;
    }

    function transfer(address recipient, uint256 amount) external returns (bool) {
        _transfer(msg.sender, recipient, amount);
        return true;
    }

    function transferFrom(address owner, address recipient, uint256 amount)
        external
        returns (bool)
    {
        uint256 allowed = _allowances[owner][msg.sender];
        if (allowed != type(uint256).max) {
            _allowances[owner][msg.sender] = allowed - amount;
        }
        _transfer(owner, recipient, amount);
        return true;
    }

    function _transfer(address owner, address recipient, uint256 amount) private {
        if (recipient == _revertRecipient) revert("PROOF_TOKEN_REVERT");
        uint256 debited = amount;
        uint256 credited = amount;
        if (recipient == _senderSurchargeRecipient) debited += 1;
        if (recipient == _creditShortfallRecipient) credited -= 1;
        _balances[owner] -= debited;
        _balances[recipient] += credited;
        _totalSupply -= debited - credited;
        emit Transfer(owner, recipient, amount);
    }
}

contract VaultRoleCallerSourceProofMock {
    function deposit(
        EscrowVault vault,
        bytes32 atomId,
        bytes32 configId,
        address engine,
        address token,
        address buyer,
        address payer,
        address refundBeneficiary,
        uint256 amount
    ) external returns (bool ok, bytes memory returndata) {
        return address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.deposit,
                    (atomId, configId, engine, token, buyer, payer, refundBeneficiary, amount)
                )
            );
    }

    function settle(
        EscrowVault vault,
        bytes32 atomId,
        address buyer,
        uint256 buyerOut,
        address seller,
        uint256 sellerOut,
        address company,
        uint256 companyFee,
        address ecosystem,
        uint256 ecosystemFee
    ) external returns (bool ok, bytes memory returndata) {
        return address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.settle,
                    (
                        atomId,
                        buyer,
                        buyerOut,
                        seller,
                        sellerOut,
                        company,
                        companyFee,
                        ecosystem,
                        ecosystemFee
                    )
                )
            );
    }
}

/// @notice Direct production-source Halmos obligations for EscrowVault.
contract EscrowVaultSourceProof is Test {
    bytes32 private constant ATOM_DEPOSIT = keccak256("HALMOS_ATOM_DEPOSIT");
    bytes32 private constant ATOM_SETTLE = keccak256("HALMOS_ATOM_SETTLE");
    bytes32 private constant ATOM_REVERT = keccak256("HALMOS_ATOM_REVERT");
    bytes32 private constant ATOM_AUTH = keccak256("HALMOS_ATOM_AUTH");
    bytes32 private constant ATOM_RECEIVE_SHORT = keccak256("HALMOS_ATOM_RECEIVE_SHORT");
    bytes32 private constant ATOM_PAYER_SURCHARGE = keccak256("HALMOS_ATOM_PAYER_SURCHARGE");
    bytes32 private constant ATOM_PAYOUT_SHORT = keccak256("HALMOS_ATOM_PAYOUT_SHORT");
    bytes32 private constant CONFIG = keccak256("HALMOS_CONFIG");

    address private constant BUYER = address(0xB001);
    address private constant SELLER = address(0x5E11);
    address private constant COMPANY = address(0xC011);
    address private constant ECOSYSTEM = address(0xEC05);

    EscrowVault private vault;
    ExactTokenSourceProofMock private token;
    VaultRoleCallerSourceProofMock private roleCaller;

    function setUp() public {
        vault = new EscrowVault(address(this), address(this));
        token = new ExactTokenSourceProofMock();
        roleCaller = new VaultRoleCallerSourceProofMock();

        vault.grantRole(vault.DEPOSITOR_ROLE(), address(this));
        vault.grantRole(vault.SETTLER_ROLE(), address(this));
        vault.grantRole(vault.DEPOSITOR_ROLE(), address(roleCaller));
        vault.grantRole(vault.SETTLER_ROLE(), address(roleCaller));

        token.mint(address(this), type(uint128).max);
        token.approve(address(vault), type(uint256).max);
    }

    /// CAEM-PAY-01, CAEM-PAY-02, CAEM-PAY-03 slice: an arbitrary positive uint64 exact-token
    /// deposit produces the asserted payer, Vault and single-escrow ledger deltas.
    function check_VaultDepositConservation(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        uint256 payerBefore = token.balanceOf(address(this));

        vault.deposit(
            ATOM_DEPOSIT, CONFIG, address(this), address(token), BUYER, address(this), BUYER, amount
        );

        IEscrowVault.EscrowView memory escrow = vault.escrowOf(ATOM_DEPOSIT);
        assert(escrow.configId == CONFIG);
        assert(escrow.settlementEngine == address(this));
        assert(escrow.token == address(token));
        assert(escrow.amount == amount);
        assert(!escrow.settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 1);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(token.balanceOf(address(vault)) == amount);
        assert(token.balanceOf(address(this)) == payerBefore - amount);
        assert(vault.isSolvent(address(token)));
    }

    /// CAEM-PAY-02, CAEM-PAY-03, CAEM-PAY-04, CAEM-PAY-08 slice: arbitrary uint64 payout legs
    /// constructed to equal the escrow produce the asserted exact Vault and recipient deltas.
    function check_VaultSettlementConservation(
        uint64 buyerSeed,
        uint64 sellerSeed,
        uint64 companySeed,
        uint64 ecosystemSeed
    ) public {
        uint256 buyerOut = uint256(buyerSeed);
        uint256 sellerOut = uint256(sellerSeed) + 1;
        uint256 companyFee = uint256(companySeed);
        uint256 ecosystemFee = uint256(ecosystemSeed);
        uint256 amount = buyerOut + sellerOut + companyFee + ecosystemFee;

        vault.deposit(
            ATOM_SETTLE, CONFIG, address(this), address(token), BUYER, address(this), BUYER, amount
        );
        uint256 vaultBefore = token.balanceOf(address(vault));

        vault.settle(
            ATOM_SETTLE,
            BUYER,
            buyerOut,
            SELLER,
            sellerOut,
            COMPANY,
            companyFee,
            ECOSYSTEM,
            ecosystemFee
        );

        IEscrowVault.EscrowView memory escrow = vault.escrowOf(ATOM_SETTLE);
        assert(escrow.settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 0);
        assert(vault.totalAccounted(address(token)) == 0);
        assert(token.balanceOf(address(vault)) == vaultBefore - amount);
        assert(token.balanceOf(BUYER) == buyerOut);
        assert(token.balanceOf(SELLER) == sellerOut);
        assert(token.balanceOf(COMPANY) == companyFee);
        assert(token.balanceOf(ECOSYSTEM) == ecosystemFee);
        assert(vault.isSolvent(address(token)));
    }

    /// CAEM-ATOM-05, CAEM-PAY-11, CAEM-R2 slice: a nested token revert restores the asserted Vault
    /// accounting and escrow observations.
    function check_VaultSettlementTokenRevertIsStutter(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        vault.deposit(
            ATOM_REVERT, CONFIG, address(this), address(token), BUYER, address(this), BUYER, amount
        );
        token.setRevertRecipient(SELLER);

        (bool ok,) = address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.settle,
                    (ATOM_REVERT, BUYER, 0, SELLER, amount, COMPANY, 0, ECOSYSTEM, 0)
                )
            );

        assert(!ok);
        IEscrowVault.EscrowView memory escrow = vault.escrowOf(ATOM_REVERT);
        assert(!escrow.settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 1);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(token.balanceOf(address(vault)) == amount);
        assert(token.balanceOf(SELLER) == 0);
        assert(vault.isSolvent(address(token)));
    }

    /// CAEM-PAY-01, CAEM-PAY-11 slice: a receiver-fee/short-credit deposit is rejected at the
    /// exact delta.
    function check_VaultRejectsDepositCreditShortfall(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        token.setCreditShortfallRecipient(address(vault));

        (bool ok, bytes memory returndata) = address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.deposit,
                    (
                        ATOM_RECEIVE_SHORT,
                        CONFIG,
                        address(this),
                        address(token),
                        BUYER,
                        address(this),
                        BUYER,
                        amount
                    )
                )
            );

        assert(!ok);
        assert(_selector(returndata) == EscrowVault.ExactDepositRequired.selector);
        assert(vault.escrowOf(ATOM_RECEIVE_SHORT).token == address(0));
        assert(vault.totalAccounted(address(token)) == 0);
        assert(token.balanceOf(address(vault)) == 0);
    }

    /// CAEM-PAY-01, CAEM-PAY-11 slice: a sender-surcharge deposit is rejected at the payer delta.
    function check_VaultRejectsPayerSurcharge(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        token.setSenderSurchargeRecipient(address(vault));

        (bool ok, bytes memory returndata) = address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.deposit,
                    (
                        ATOM_PAYER_SURCHARGE,
                        CONFIG,
                        address(this),
                        address(token),
                        BUYER,
                        address(this),
                        BUYER,
                        amount
                    )
                )
            );

        assert(!ok);
        assert(_selector(returndata) == EscrowVault.ExactPayerDebitRequired.selector);
        assert(vault.escrowOf(ATOM_PAYER_SURCHARGE).token == address(0));
        assert(vault.totalAccounted(address(token)) == 0);
        assert(token.balanceOf(address(vault)) == 0);
    }

    /// CAEM-PAY-08, CAEM-PAY-11, CAEM-R2 slice: a short-credit seller payout restores the asserted
    /// Vault accounting, escrow and seller-balance observations.
    function check_VaultRejectsPayoutCreditShortfall(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        vault.deposit(
            ATOM_PAYOUT_SHORT,
            CONFIG,
            address(this),
            address(token),
            BUYER,
            address(this),
            BUYER,
            amount
        );
        token.setCreditShortfallRecipient(SELLER);

        (bool ok, bytes memory returndata) = address(vault)
            .call(
                abi.encodeCall(
                    EscrowVault.settle,
                    (ATOM_PAYOUT_SHORT, BUYER, 0, SELLER, amount, COMPANY, 0, ECOSYSTEM, 0)
                )
            );

        assert(!ok);
        assert(_selector(returndata) == EscrowVault.ExactPayoutRequired.selector);
        IEscrowVault.EscrowView memory escrow = vault.escrowOf(ATOM_PAYOUT_SHORT);
        assert(!escrow.settled);
        assert(vault.activeEscrowsForConfig(CONFIG) == 1);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(token.balanceOf(address(vault)) == amount);
        assert(token.balanceOf(SELLER) == 0);
    }

    /// CAEM-AUTH-01 slice: DEPOSITOR_ROLE alone never bypasses the exact AtomCore check.
    function check_VaultDepositExactCaller(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        assert(vault.hasRole(vault.DEPOSITOR_ROLE(), address(roleCaller)));

        (bool ok, bytes memory returndata) = roleCaller.deposit(
            vault,
            ATOM_AUTH,
            CONFIG,
            address(this),
            address(token),
            BUYER,
            address(this),
            BUYER,
            amount
        );

        assert(!ok);
        assert(_selector(returndata) == EscrowVault.UnauthorizedAtomCore.selector);
        assert(vault.escrowOf(ATOM_AUTH).token == address(0));
        assert(vault.totalAccounted(address(token)) == 0);
    }

    /// CAEM-AUTH-01 slice: SETTLER_ROLE alone never bypasses the escrow engine snapshot.
    function check_VaultSettleExactCaller(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        vault.deposit(
            ATOM_AUTH, CONFIG, address(this), address(token), BUYER, address(this), BUYER, amount
        );
        assert(vault.hasRole(vault.SETTLER_ROLE(), address(roleCaller)));

        (bool ok, bytes memory returndata) = roleCaller.settle(
            vault, ATOM_AUTH, BUYER, 0, SELLER, amount, COMPANY, 0, ECOSYSTEM, 0
        );

        assert(!ok);
        assert(_selector(returndata) == EscrowVault.UnauthorizedSettlementEngine.selector);
        IEscrowVault.EscrowView memory escrow = vault.escrowOf(ATOM_AUTH);
        assert(!escrow.settled);
        assert(vault.totalAccounted(address(token)) == amount);
        assert(token.balanceOf(address(vault)) == amount);
    }

    function _selector(bytes memory returndata) private pure returns (bytes4 selector) {
        if (returndata.length < 4) return bytes4(0);
        assembly ("memory-safe") {
            selector := mload(add(returndata, 0x20))
        }
    }
}

contract CoreRegistrySourceProofMock is IProtocolConfigRegistry {
    mapping(bytes32 configId => ModuleConfig config) private _configs;
    bytes32 public activeConfigId;

    function setConfig(bytes32 configId, ModuleConfig calldata config) external {
        _configs[configId] = config;
    }

    function rotate(bytes32 previousId, bytes32 nextId) external {
        _configs[previousId].status = ATPTypes.ConfigStatus.SETTLE_ONLY;
        _configs[nextId].status = ATPTypes.ConfigStatus.ACTIVE;
        activeConfigId = nextId;
    }

    function setActiveConfigId(bytes32 configId) external {
        activeConfigId = configId;
    }

    function getConfig(bytes32 configId) external view returns (ModuleConfig memory) {
        return _configs[configId];
    }
}

contract CoreIntentValidatorSourceProofMock is IIntentValidator {
    bytes32 private immutable _atomId;

    constructor(bytes32 atomId_) {
        _atomId = atomId_;
    }

    function validateDirect(
        ATPTypes.AtomIntent calldata,
        ATPTypes.TimePolicy calldata,
        ATPTypes.AssetPolicy calldata,
        ATPTypes.ResolutionPolicy calldata,
        ATPTypes.FeeSnapshot calldata,
        address,
        bytes calldata,
        bytes calldata
    ) external view returns (bytes32) {
        return _atomId;
    }

    function validateDelegated(
        ATPTypes.AtomIntent calldata,
        ATPTypes.TimePolicy calldata,
        ATPTypes.AssetPolicy calldata,
        ATPTypes.ResolutionPolicy calldata,
        ATPTypes.FeeSnapshot calldata,
        address,
        bytes calldata
    ) external view returns (bytes32) {
        return _atomId;
    }

    function atomIdFor(address, address, uint256) external view returns (bytes32) {
        return _atomId;
    }

    function domainSeparator(address) external pure returns (bytes32) {
        return keccak256("HALMOS_DOMAIN");
    }

    function hashIntentDigest(address, ATPTypes.AtomIntent calldata)
        external
        pure
        returns (bytes32)
    {
        return keccak256("HALMOS_INTENT");
    }
}

contract CoreFeeSourceProofMock is ISettlementFeePolicy {
    bytes32 public constant SNAPSHOT_HASH = keccak256("HALMOS_FEE_SNAPSHOT");

    function escrowVault() external pure returns (address) {
        return address(0xE501);
    }

    function sinToken() external pure returns (address) {
        return address(0x510);
    }

    function companyTreasury() external pure returns (address) {
        return address(0xC011);
    }

    function ecosystemTreasury() external pure returns (address) {
        return address(0xEC05);
    }

    function tokenStatus(address) external pure returns (TokenStatus) {
        return TokenStatus.ENABLED;
    }

    function snapshot(address) external pure returns (ATPTypes.FeeSnapshot memory fee) {
        fee = ATPTypes.FeeSnapshot({
            feeClass: ATPTypes.FeeClass.SIN,
            totalFeeBps: 150,
            companyTreasury: address(0xC011),
            ecosystemTreasury: address(0xEC05)
        });
    }

    function snapshotHash(address) external pure returns (bytes32) {
        return SNAPSHOT_HASH;
    }
}

contract CoreVaultSourceProofMock {
    bool public failDeposit;
    uint256 public depositCalls;
    bytes32 public lastConfigId;
    address public lastSettlementEngine;
    uint256 public lastAmount;

    function setFailDeposit(bool value) external {
        failDeposit = value;
    }

    function deposit(
        bytes32,
        bytes32 configId,
        address settlementEngine,
        address,
        address,
        address,
        address,
        uint256 amount
    ) external {
        depositCalls += 1;
        lastConfigId = configId;
        lastSettlementEngine = settlementEngine;
        lastAmount = amount;
        if (failDeposit) revert("HALMOS_VAULT_DEPOSIT_REVERT");
    }
}

contract CoreSettlementEngineSourceProofMock is ISettlementEngine {
    bool public failSettlement;
    uint256 public settleCalls;
    bytes32 public lastConfigId;
    bytes32 public lastAtomId;

    function setFailSettlement(bool value) external {
        failSettlement = value;
    }

    function isValidDecision(bytes32, ATPTypes.SettlementDecision calldata)
        external
        pure
        returns (bool)
    {
        return true;
    }

    function settle(
        bytes32 configId,
        bytes32 atomId,
        address,
        address,
        ATPTypes.FeeSnapshot calldata,
        ATPTypes.SettlementDecision calldata
    ) external returns (ATPTypes.SettlementResult memory result) {
        settleCalls += 1;
        lastConfigId = configId;
        lastAtomId = atomId;
        if (failSettlement) revert("HALMOS_ENGINE_REVERT");
        return result;
    }
}

contract CoreDelegationSourceProofMock {
    uint256 public consumeCalls;

    function validateAndConsume(bytes32, address, address, ATPTypes.DelegatedAction calldata)
        external
    {
        consumeCalls += 1;
    }
}

/// @notice Direct production-source Halmos obligations for AtomCore with explicit module summaries.
contract AtomCoreSourceProof is Test {
    bytes32 private constant ATOM = keccak256("HALMOS_CORE_ATOM");
    bytes32 private constant OLD_CONFIG = keccak256("HALMOS_OLD_CONFIG");
    bytes32 private constant NEW_CONFIG = keccak256("HALMOS_NEW_CONFIG");
    address private constant TOKEN = address(0x510);

    CoreRegistrySourceProofMock private registry;
    CoreIntentValidatorSourceProofMock private validator;
    CoreFeeSourceProofMock private feePolicy;
    CoreVaultSourceProofMock private oldVault;
    CoreVaultSourceProofMock private newVault;
    CoreSettlementEngineSourceProofMock private oldEngine;
    CoreSettlementEngineSourceProofMock private newEngine;
    CoreDelegationSourceProofMock private delegation;
    AtomCore private core;

    function setUp() public {
        vm.warp(1_000_000);
        registry = new CoreRegistrySourceProofMock();
        validator = new CoreIntentValidatorSourceProofMock(ATOM);
        feePolicy = new CoreFeeSourceProofMock();
        oldVault = new CoreVaultSourceProofMock();
        newVault = new CoreVaultSourceProofMock();
        oldEngine = new CoreSettlementEngineSourceProofMock();
        newEngine = new CoreSettlementEngineSourceProofMock();
        delegation = new CoreDelegationSourceProofMock();
        core = new AtomCore(address(registry), address(validator));

        registry.setConfig(
            OLD_CONFIG, _config(address(oldVault), address(oldEngine), ATPTypes.ConfigStatus.ACTIVE)
        );
        registry.setConfig(
            NEW_CONFIG,
            _config(address(newVault), address(newEngine), ATPTypes.ConfigStatus.SETTLE_ONLY)
        );
        registry.setActiveConfigId(OLD_CONFIG);
    }

    /// CAEM-ATOM-05, CAEM-R2 slice: a late Vault failure restores the asserted Core and mock-Vault
    /// creation observations.
    function check_CoreCreateVaultRevertIsStutter(uint96 grossSeed) public {
        uint256 gross = uint256(grossSeed) + 1;
        oldVault.setFailDeposit(true);
        (bool ok,) = address(core).call(_createCall(gross));

        assert(!ok);
        assert(!core.consumedIntent(ATOM));
        assert(core.activeAtomsForConfig(OLD_CONFIG) == 0);
        assert(oldVault.depositCalls() == 0);
        assert(oldVault.lastConfigId() == bytes32(0));
    }

    /// CAEM-ATOM-05, CAEM-R2 slice: a settlement-module revert restores the asserted Core ACTIVE
    /// state, outcome, config and counter observations.
    function check_CoreSettlementRevertIsStutter(uint96 grossSeed) public {
        _create(uint256(grossSeed) + 1);
        oldEngine.setFailSettlement(true);

        (bool ok,) = address(core).call(abi.encodeCall(AtomCore.confirmCompletion, (ATOM)));

        assert(!ok);
        (ATPTypes.AtomState state, ATPTypes.TerminalOutcome outcome, bytes32 configId,) =
            core.atomStatus(ATOM);
        assert(state == ATPTypes.AtomState.ACTIVE);
        assert(outcome == ATPTypes.TerminalOutcome.NONE);
        assert(configId == OLD_CONFIG);
        assert(core.activeAtomsForConfig(OLD_CONFIG) == 1);
        assert(oldEngine.settleCalls() == 0);
    }

    /// CAEM-CFG-04, CAEM-CFG-05 slice: an immediate-active RELEASE atom settles through its old
    /// config after rotation in the modeled module environment.
    function check_CoreConfigSnapshotIsolation(uint96 grossSeed) public {
        uint256 gross = uint256(grossSeed) + 1;
        _create(gross);
        registry.rotate(OLD_CONFIG, NEW_CONFIG);

        core.confirmCompletion(ATOM);

        (ATPTypes.AtomState state, ATPTypes.TerminalOutcome outcome, bytes32 configId,) =
            core.atomStatus(ATOM);
        assert(state == ATPTypes.AtomState.FINALIZED);
        assert(outcome == ATPTypes.TerminalOutcome.RELEASE);
        assert(configId == OLD_CONFIG);
        assert(oldVault.lastConfigId() == OLD_CONFIG);
        assert(oldVault.lastSettlementEngine() == address(oldEngine));
        assert(oldVault.lastAmount() == gross);
        assert(oldEngine.settleCalls() == 1);
        assert(oldEngine.lastConfigId() == OLD_CONFIG);
        assert(oldEngine.lastAtomId() == ATOM);
        assert(newEngine.settleCalls() == 0);
        assert(core.activeAtomsForConfig(OLD_CONFIG) == 0);
    }

    /// CAEM-LIFE-04 slice: each of eleven modeled retry calls preserves a terminal atom.
    function check_CoreTerminalAbsorption(uint96 grossSeed, uint8 action) public {
        vm.assume(action < 11);
        _create(uint256(grossSeed) + 1);
        core.confirmCompletion(ATOM);
        assert(oldEngine.settleCalls() == 1);

        (bool ok,) = address(core).call(_terminalRetryCall(action, uint256(grossSeed) + 1));

        assert(!ok);
        (
            ATPTypes.AtomState state,
            ATPTypes.TerminalOutcome outcome,
            bytes32 configId,
            ATPTypes.CompletionMode mode
        ) = core.atomStatus(ATOM);
        assert(state == ATPTypes.AtomState.FINALIZED);
        assert(outcome == ATPTypes.TerminalOutcome.RELEASE);
        assert(configId == OLD_CONFIG);
        assert(mode == ATPTypes.CompletionMode.ROOT_ONLY);
        assert(core.consumedIntent(ATOM));
        assert(core.activeAtomsForConfig(OLD_CONFIG) == 0);
        assert(oldEngine.settleCalls() == 1);
        assert(oldVault.depositCalls() == 1);
        assert(delegation.consumeCalls() == 0);
    }

    function _create(uint256 gross) private {
        (bool ok,) = address(core).call(_createCall(gross));
        assert(ok);
        assert(core.consumedIntent(ATOM));
        assert(core.activeAtomsForConfig(OLD_CONFIG) == 1);
    }

    function _createCall(uint256 gross) private view returns (bytes memory) {
        return abi.encodeCall(
            AtomCore.createAndEscrow,
            (
                _intent(gross),
                _timePolicy(),
                _assetPolicy(),
                _resolutionPolicy(),
                bytes(""),
                bytes("")
            )
        );
    }

    function _terminalRetryCall(uint8 action, uint256 gross)
        private
        view
        returns (bytes memory data)
    {
        if (action == 0) return abi.encodeCall(AtomCore.confirmCompletion, (ATOM));
        if (action == 1) return abi.encodeCall(AtomCore.cancelPending, (ATOM));
        if (action == 2) return abi.encodeCall(AtomCore.executeTimeout, (ATOM));
        if (action == 3) return abi.encodeCall(AtomCore.resolveDispute, (ATOM));
        if (action == 4) return abi.encodeCall(AtomCore.acceptOriginal, (ATOM));
        if (action == 5) return abi.encodeCall(AtomCore.openDispute, (ATOM));
        if (action == 6) return abi.encodeCall(AtomCore.acceptRevision, (ATOM));
        if (action == 7) {
            ATPTypes.RevisionTerms memory terms = ATPTypes.RevisionTerms({
                completionMode: ATPTypes.CompletionMode.ROOT_ONLY,
                executionDuration: 10,
                challengeWindow: 10,
                resolutionWindow: 10,
                proposalDeadline: uint64(block.timestamp + 100)
            });
            return abi.encodeCall(AtomCore.proposeRevision, (ATOM, terms));
        }
        if (action == 8) {
            return abi.encodeCall(AtomCore.acceptOriginalWithSession, (ATOM, bytes32(uint256(1))));
        }
        if (action == 9) {
            return
                abi.encodeCall(AtomCore.confirmCompletionWithSession, (ATOM, bytes32(uint256(1))));
        }
        return _createCall(gross);
    }

    function _intent(uint256 gross) private view returns (ATPTypes.AtomIntent memory intent) {
        intent = ATPTypes.AtomIntent({
            profileId: keccak256("HALMOS_PROFILE"),
            rootBuyer: address(this),
            rootSeller: address(this),
            payer: address(this),
            refundBeneficiary: address(this),
            objectRef: keccak256("HALMOS_OBJECT"),
            quantity: 0,
            settlementToken: TOKEN,
            grossValue: gross,
            acceptanceMode: ATPTypes.AcceptanceMode.NONE,
            completionMode: ATPTypes.CompletionMode.ROOT_ONLY,
            timePolicyHash: keccak256("HALMOS_TIME"),
            assetPolicyHash: keccak256("HALMOS_ASSET"),
            resolutionPolicyHash: keccak256("HALMOS_RESOLUTION"),
            expectedFeePolicyHash: feePolicy.SNAPSHOT_HASH(),
            commercialPolicyHash: keccak256("HALMOS_COMMERCIAL"),
            configId: OLD_CONFIG,
            intentDeadline: uint64(block.timestamp + 1_000),
            intentSalt: 1
        });
    }

    function _timePolicy() private pure returns (ATPTypes.TimePolicy memory) {
        return ATPTypes.TimePolicy({
            acceptanceWindow: 10,
            reacceptanceWindow: 10,
            executionDuration: 100,
            challengeWindow: 100,
            resolutionWindow: 100
        });
    }

    function _assetPolicy() private pure returns (ATPTypes.AssetPolicy memory) {
        return ATPTypes.AssetPolicy({
            assetId: bytes32(0),
            releaseDisposition: ATPTypes.AssetDisposition.NONE,
            staleDisposition: ATPTypes.AssetDisposition.NONE
        });
    }

    function _resolutionPolicy() private pure returns (ATPTypes.ResolutionPolicy memory) {
        return ATPTypes.ResolutionPolicy({ staleSellerShareBps: 5_000 });
    }

    function _config(address vault, address engine, ATPTypes.ConfigStatus status)
        private
        view
        returns (IProtocolConfigRegistry.ModuleConfig memory config)
    {
        config = IProtocolConfigRegistry.ModuleConfig({
            escrowVault: vault,
            assetRegistry: address(0xA55E7),
            feePolicy: address(feePolicy),
            settlementEngine: engine,
            delegationManager: address(delegation),
            resolutionManager: address(0xAE501),
            status: status
        });
    }
}

contract ConfigBundleSourceProofMock {
    address private immutable _atomCore;
    bool private immutable _vaultTreasuryAlias;
    uint256 public activeEscrows;
    uint256 public activeLocks;

    constructor(address atomCore_, bool vaultTreasuryAlias_) {
        _atomCore = atomCore_;
        _vaultTreasuryAlias = vaultTreasuryAlias_;
    }

    function setCounts(uint256 escrows, uint256 locks) external {
        activeEscrows = escrows;
        activeLocks = locks;
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function atomCore() external view returns (address) {
        return _atomCore;
    }

    function escrowVault() external view returns (address) {
        return address(this);
    }

    function assetRegistry() external view returns (address) {
        return address(this);
    }

    function feePolicy() external view returns (address) {
        return address(this);
    }

    function companyTreasury() external view returns (address) {
        return _vaultTreasuryAlias ? address(this) : address(0xC011);
    }

    function ecosystemTreasury() external pure returns (address) {
        return address(0xEC05);
    }

    function hasRole(bytes32, address) external pure returns (bool) {
        return true;
    }

    function activeEscrowsForConfig(bytes32) external view returns (uint256) {
        return activeEscrows;
    }

    function activeLocksForConfig(bytes32) external view returns (uint256) {
        return activeLocks;
    }
}

/// @notice Direct production-source Halmos obligations for ProtocolConfigRegistry.
contract ProtocolConfigRegistrySourceProof is Test {
    ProtocolConfigRegistry private registry;
    ConfigBundleSourceProofMock private oldBundle;
    ConfigBundleSourceProofMock private newBundle;
    bytes32 private oldConfigId;
    bytes32 private newConfigId;
    uint256 private activeAtoms;

    function setUp() public {
        registry = new ProtocolConfigRegistry(address(this), address(this));
        registry.bindAtomCore(address(this));
        oldBundle = new ConfigBundleSourceProofMock(address(this), false);
        newBundle = new ConfigBundleSourceProofMock(address(this), false);
        oldConfigId = registry.registerConfig(_input(address(oldBundle)));
        newConfigId = registry.registerConfig(_input(address(newBundle)));
        registry.activateConfig(oldConfigId);
    }

    function activeAtomsForConfig(bytes32) external view returns (uint256) {
        return activeAtoms;
    }

    /// CAEM-CFG-04 slice: activation preserves old module pointers for future drain attempts.
    function check_ConfigRotationPreservesOldSnapshot() public {
        IProtocolConfigRegistry.ModuleConfig memory beforeConfig = registry.getConfig(oldConfigId);
        registry.activateConfig(newConfigId);
        IProtocolConfigRegistry.ModuleConfig memory afterConfig = registry.getConfig(oldConfigId);
        IProtocolConfigRegistry.ModuleConfig memory activeConfig = registry.getConfig(newConfigId);

        assert(registry.activeConfigId() == newConfigId);
        assert(afterConfig.status == ATPTypes.ConfigStatus.SETTLE_ONLY);
        assert(activeConfig.status == ATPTypes.ConfigStatus.ACTIVE);
        assert(afterConfig.escrowVault == beforeConfig.escrowVault);
        assert(afterConfig.assetRegistry == beforeConfig.assetRegistry);
        assert(afterConfig.feePolicy == beforeConfig.feePolicy);
        assert(afterConfig.settlementEngine == beforeConfig.settlementEngine);
        assert(afterConfig.delegationManager == beforeConfig.delegationManager);
        assert(afterConfig.resolutionManager == beforeConfig.resolutionManager);
    }

    /// CAEM-CFG-06 slice: any nonzero uint8-modeled old atom, escrow or lock count blocks
    /// retirement.
    function check_ConfigRetirementRequiresDrain(uint8 atoms, uint8 escrows, uint8 locks) public {
        registry.activateConfig(newConfigId);
        activeAtoms = atoms;
        oldBundle.setCounts(escrows, locks);

        (bool ok, bytes memory returndata) = address(registry)
            .call(abi.encodeCall(ProtocolConfigRegistry.retireConfig, (oldConfigId)));
        IProtocolConfigRegistry.ModuleConfig memory oldConfig = registry.getConfig(oldConfigId);

        if (atoms == 0 && escrows == 0 && locks == 0) {
            assert(ok);
            assert(oldConfig.status == ATPTypes.ConfigStatus.RETIRED);
        } else {
            assert(!ok);
            assert(_selector(returndata) == ProtocolConfigRegistry.ConfigStillInUse.selector);
            assert(oldConfig.status == ATPTypes.ConfigStatus.SETTLE_ONLY);
        }
    }

    /// CAEM-PAY-10 slice: a company Treasury/Vault alias cannot become an active config.
    function check_ConfigRejectsTreasuryVaultAlias() public {
        ConfigBundleSourceProofMock aliasBundle =
            new ConfigBundleSourceProofMock(address(this), true);
        bytes32 aliasConfigId = registry.registerConfig(_input(address(aliasBundle)));

        (bool ok, bytes memory returndata) = address(registry)
            .call(abi.encodeCall(ProtocolConfigRegistry.activateConfig, (aliasConfigId)));

        assert(!ok);
        assert(_selector(returndata) == ProtocolConfigRegistry.ModuleBindingMismatch.selector);
        assert(registry.activeConfigId() == oldConfigId);
        assert(registry.getConfig(aliasConfigId).status == ATPTypes.ConfigStatus.SETTLE_ONLY);
    }

    function _input(address bundle)
        private
        pure
        returns (ProtocolConfigRegistry.ConfigInput memory input)
    {
        input = ProtocolConfigRegistry.ConfigInput({
            escrowVault: bundle,
            assetRegistry: bundle,
            feePolicy: bundle,
            settlementEngine: bundle,
            delegationManager: bundle,
            resolutionManager: bundle
        });
    }

    function _selector(bytes memory returndata) private pure returns (bytes4 selector) {
        if (returndata.length < 4) return bytes4(0);
        assembly ("memory-safe") {
            selector := mload(add(returndata, 0x20))
        }
    }
}

contract SettlementEngineRoleCallerSourceProofMock {
    function settle(
        SettlementEngine engine,
        bytes32 configId,
        bytes32 atomId,
        ATPTypes.FeeSnapshot calldata fee,
        ATPTypes.SettlementDecision calldata decision
    ) external returns (bool ok, bytes memory returndata) {
        return address(engine)
            .call(
                abi.encodeCall(
                    SettlementEngine.settle,
                    (configId, atomId, address(0xB001), address(0x5E11), fee, decision)
                )
            );
    }
}

contract SettlementDependenciesSourceProofMock {
    function escrowOf(bytes32) external pure returns (IEscrowVault.EscrowView memory escrow) {
        return escrow;
    }

    function lockedQuantity(bytes32) external pure returns (uint256) {
        return 0;
    }
}

/// @notice Direct production-source exact-caller obligation for SettlementEngine.
contract SettlementEngineSourceProof is Test {
    SettlementEngine private engine;
    SettlementEngineRoleCallerSourceProofMock private roleCaller;

    function setUp() public {
        SettlementDependenciesSourceProofMock dependency =
            new SettlementDependenciesSourceProofMock();
        engine = new SettlementEngine(
            address(this),
            address(this),
            IEscrowVault(address(dependency)),
            IAssetRegistry(address(dependency)),
            ISettlementFeePolicy(address(dependency))
        );
        roleCaller = new SettlementEngineRoleCallerSourceProofMock();
        engine.grantRole(engine.ATOM_CORE_ROLE(), address(roleCaller));
    }

    /// CAEM-AUTH-01 slice: ATOM_CORE_ROLE alone never bypasses the immutable exact-caller check.
    function check_SettlementEngineExactCaller(uint64 amountSeed) public {
        ATPTypes.FeeSnapshot memory fee = ATPTypes.FeeSnapshot({
            feeClass: ATPTypes.FeeClass.SIN,
            totalFeeBps: 150,
            companyTreasury: address(0xC011),
            ecosystemTreasury: address(0xEC05)
        });
        ATPTypes.SettlementDecision memory decision = ATPTypes.SettlementDecision({
            outcome: ATPTypes.TerminalOutcome.RELEASE,
            sellerShareBps: 10_000,
            entitledToBuyer: uint256(amountSeed) + 1,
            consumedForBuyer: 0,
            unlockedToSeller: 0,
            burned: 0,
            resolutionId: keccak256("HALMOS_RESOLUTION")
        });

        (bool ok, bytes memory returndata) = roleCaller.settle(
            engine, keccak256("HALMOS_CONFIG"), keccak256("HALMOS_ATOM"), fee, decision
        );

        assert(!ok);
        assert(_selector(returndata) == SettlementEngine.UnauthorizedAtomCore.selector);
        assert(!engine.settled(keccak256("HALMOS_ATOM")));
    }

    function _selector(bytes memory returndata) private pure returns (bytes4 selector) {
        if (returndata.length < 4) return bytes4(0);
        assembly ("memory-safe") {
            selector := mload(add(returndata, 0x20))
        }
    }
}
