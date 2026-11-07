// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { Test } from "forge-std/Test.sol";
import { IERC20 } from "openzeppelin-contracts/token/ERC20/IERC20.sol";
import { Clones } from "openzeppelin-contracts/proxy/Clones.sol";

import { IDelegatedAtomCore, SessionExecutor } from "../../src/delegation/SessionExecutor.sol";
import { IProtocolConfigRegistry } from "../../src/interfaces/IProtocolConfigRegistry.sol";
import { ATPTypes } from "../../src/types/ATPTypes.sol";

contract SessionPeripheralToken is IERC20 {
    mapping(address account => uint256 amount) private _balances;
    mapping(address owner => mapping(address spender => uint256 amount)) private _allowances;
    uint256 private _totalSupply;

    function mint(address to, uint256 amount) external {
        _balances[to] += amount;
        _totalSupply += amount;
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

    function transfer(address to, uint256 amount) external returns (bool) {
        _transfer(msg.sender, to, amount);
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        uint256 allowed = _allowances[from][msg.sender];
        if (allowed != type(uint256).max) _allowances[from][msg.sender] = allowed - amount;
        _transfer(from, to, amount);
        return true;
    }

    function _transfer(address from, address to, uint256 amount) private {
        _balances[from] -= amount;
        _balances[to] += amount;
        emit Transfer(from, to, amount);
    }
}

contract SessionPeripheralVault {
    function pull(address token, address payer, uint256 amount) external {
        IERC20(token).transferFrom(payer, address(this), amount);
    }
}

contract SessionPeripheralRegistry is IProtocolConfigRegistry {
    bytes32 private immutable _configId;
    ModuleConfig private _config;

    constructor(bytes32 configId_, address vault) {
        _configId = configId_;
        _config = ModuleConfig({
            escrowVault: vault,
            assetRegistry: address(1),
            feePolicy: address(2),
            settlementEngine: address(3),
            delegationManager: address(4),
            resolutionManager: address(5),
            status: ATPTypes.ConfigStatus.ACTIVE
        });
    }

    function activeConfigId() external view returns (bytes32) {
        return _configId;
    }

    function getConfig(bytes32 configId) external view returns (ModuleConfig memory) {
        if (configId == _configId) return _config;
        ModuleConfig memory empty;
        return empty;
    }
}

contract SessionPeripheralCore is IDelegatedAtomCore {
    IProtocolConfigRegistry public configRegistry;
    bool public fail;

    constructor(IProtocolConfigRegistry registry) {
        configRegistry = registry;
    }

    function setFail(bool value) external {
        fail = value;
    }

    function createAndEscrowWithSession(
        bytes32 sessionId,
        ATPTypes.AtomIntent calldata intent,
        ATPTypes.TimePolicy calldata,
        ATPTypes.AssetPolicy calldata,
        ATPTypes.ResolutionPolicy calldata,
        bytes calldata, bytes calldata, bytes calldata
    ) external returns (bytes32 atomId) {
        if (fail) revert("PERIPHERAL_CORE_FAIL");
        address vault = configRegistry.getConfig(intent.configId).escrowVault;
        SessionPeripheralVault(vault).pull(intent.settlementToken, msg.sender, intent.grossValue);
        atomId = keccak256(abi.encode(sessionId, intent.intentSalt));
    }
}

contract SessionPeripheralFactory {
    address private immutable _implementation;

    constructor() {
        _implementation = address(new SessionExecutor());
    }

    function create(address root, address operator, address core, address token, bytes32 sessionId)
        external
        returns (SessionExecutor executor)
    {
        executor = SessionExecutor(Clones.clone(_implementation));
        executor.initialize(root, operator, core, token, sessionId);
    }
}

/// @notice Production-import source obligations for SessionExecutor.
/// @dev Bounded execution slices only. Full SESSION/CAEM claims remain OPEN.
contract SessionExecutorPeripheralProof is Test {
    address private constant ROOT = address(0xA11CE);
    address private constant OPERATOR = address(0x0B0B);
    address private constant OTHER = address(0xBAD);
    bytes32 private constant CONFIG = keccak256("PERIPHERAL_SESSION_CONFIG");
    bytes32 private constant SESSION = keccak256("PERIPHERAL_SESSION_ID");

    SessionPeripheralToken private token;
    SessionPeripheralVault private vault;
    SessionPeripheralRegistry private registry;
    SessionPeripheralCore private core;
    SessionExecutor private executor;

    function setUp() public {
        token = new SessionPeripheralToken();
        vault = new SessionPeripheralVault();
        registry = new SessionPeripheralRegistry(CONFIG, address(vault));
        core = new SessionPeripheralCore(registry);
        executor = new SessionPeripheralFactory()
            .create(ROOT, OPERATOR, address(core), address(token), SESSION);
    }

    /// SESSION-01/02 slice: exact operator, selector and bound fields gate the sole core call.
    function check_SessionExactOperatorAndBindings(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        token.mint(address(executor), amount);
        bytes memory validCall = _coreCall(_intent(amount), SESSION);

        vm.prank(OTHER);
        (bool outsider,) = address(executor)
            .call(abi.encodeCall(SessionExecutor.executeCreate, (validCall, amount)));
        assert(!outsider);

        vm.prank(OPERATOR);
        (bool wrongSelector,) = address(executor)
            .call(
                abi.encodeCall(
                    SessionExecutor.executeCreate, (abi.encodeCall(IERC20.transfer, (OTHER, 1)), 1)
                )
            );
        assert(!wrongSelector);

        vm.prank(OPERATOR);
        (bool wrongSession,) = address(executor)
            .call(
                abi.encodeCall(
                    SessionExecutor.executeCreate,
                    (_coreCall(_intent(amount), keccak256("WRONG_SESSION")), amount)
                )
            );
        assert(!wrongSession);
        assert(token.balanceOf(address(executor)) == amount);
        assert(token.allowance(address(executor), address(vault)) == 0);
    }

    /// SESSION-03 slice: success spends exactly once and clears the transient vault allowance.
    function check_SessionExactSpendClearsAllowance(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        token.mint(address(executor), amount);
        vm.prank(OPERATOR);
        bytes memory result = executor.executeCreate(_coreCall(_intent(amount), SESSION), amount);
        assert(abi.decode(result, (bytes32)) == keccak256(abi.encode(SESSION, uint256(42))));
        assert(token.balanceOf(address(executor)) == 0);
        assert(token.balanceOf(address(vault)) == amount);
        assert(token.allowance(address(executor), address(vault)) == 0);
        assert(token.allowance(address(executor), address(core)) == 0);
    }

    /// SESSION-03/R2 slice: a core revert restores balance and leaves no persistent allowance.
    function check_SessionCoreRevertIsStutter(uint64 amountSeed) public {
        uint256 amount = uint256(amountSeed) + 1;
        token.mint(address(executor), amount);
        core.setFail(true);
        vm.prank(OPERATOR);
        (bool ok,) = address(executor)
            .call(
                abi.encodeCall(
                    SessionExecutor.executeCreate, (_coreCall(_intent(amount), SESSION), amount)
                )
            );
        assert(!ok);
        assert(token.balanceOf(address(executor)) == amount);
        assert(token.balanceOf(address(vault)) == 0);
        assert(token.allowance(address(executor), address(vault)) == 0);
    }

    function _intent(uint256 amount) private view returns (ATPTypes.AtomIntent memory intent) {
        intent.profileId = keccak256("PERIPHERAL_PROFILE");
        intent.rootBuyer = ROOT;
        intent.rootSeller = address(0x5E11);
        intent.payer = address(executor);
        intent.refundBeneficiary = ROOT;
        intent.objectRef = keccak256("PERIPHERAL_OBJECT");
        intent.quantity = 1;
        intent.settlementToken = address(token);
        intent.grossValue = amount;
        intent.acceptanceMode = ATPTypes.AcceptanceMode.SELLER;
        intent.completionMode = ATPTypes.CompletionMode.ROOT_ONLY;
        intent.configId = CONFIG;
        intent.intentDeadline = uint64(block.timestamp + 1 days);
        intent.intentSalt = 42;
    }

    function _coreCall(ATPTypes.AtomIntent memory intent, bytes32 session)
        private
        pure
        returns (bytes memory)
    {
        ATPTypes.TimePolicy memory timePolicy;
        ATPTypes.AssetPolicy memory assetPolicy;
        ATPTypes.ResolutionPolicy memory resolutionPolicy;
        return abi.encodeCall(
            IDelegatedAtomCore.createAndEscrowWithSession,
            (session, intent, timePolicy, assetPolicy, resolutionPolicy, bytes(""), bytes(""), bytes(""))
        );
    }
}
