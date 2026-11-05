[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$inventoryRoot = $PSScriptRoot
$repo = (Resolve-Path (Join-Path $inventoryRoot '..\..\..')).Path
$entryPath = Join-Path $inventoryRoot 'entrypoints.csv'
$alphaPath = Join-Path $inventoryRoot 'alpha-map.csv'
$obligationPath = Join-Path $inventoryRoot 'trace-obligations.csv'
$exceptionPath = Join-Path $inventoryRoot 'claim-scope-exceptions.csv'
$catalogPath = Join-Path $repo 'formal\atp-candidate\manifest\property-catalog.yaml'

function Require([bool]$condition, [string]$message) {
    if (!$condition) { throw "REFINEMENT_INVENTORY_INVALID: $message" }
}

function New-OrdinalSet {
    param(
        [AllowNull()]
        [AllowEmptyCollection()]
        [string[]]$values = @()
    )
    $set = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
    foreach ($value in @($values)) {
        if ($null -ne $value) { [void]$set.Add([string]$value) }
    }
    return ,$set
}

function Require-CsvHeader([string]$path, [string]$expected) {
    Require (Test-Path -LiteralPath $path -PathType Leaf) "CSV missing: $path"
    $first = [System.IO.File]::ReadLines($path) | Select-Object -First 1
    Require ($first -ceq $expected) "CSV header drift: $path"
}

Require-CsvHeader $entryPath (
    'contract,source,source_dependencies,signature,authority,trace_kind,max_caem_actions,write_scope,' +
    'external_call_surface,status'
)
Require-CsvHeader $alphaPath (
    'abstract_component,contract,source,anchor,concrete_state,caem_observable,' +
    'abstraction_policy,status'
)
Require-CsvHeader $obligationPath 'trace_kind,claim_ids,required_refinement,full_claim_status'
Require-CsvHeader $exceptionPath 'trace_kind,claim_id,source,reason,status'

# Deliberate inventory edits must update these locks and survive every semantic check below.
# This prevents an allowed-vocabulary edit from silently weakening an individual row.
$frozenInventoryHashes = [ordered]@{
    $entryPath = '3aab5b182ada646fe5de4df4ffa035ba98addfa9f3dd9b87f7aa4ee7e265e494'
    $alphaPath = '6fc2361d8619e2730c2c6bf80973b1d9c1c3bf2a4bd356444f0b595779090a07'
    $obligationPath = '107bc7d794f49d9679135420d50505b4b8662dbaa39a368be39d91d1a199eae8'
    $exceptionPath = '99efcd8646b0e252a0b4e86a2847c464123fa5dcd9f1e6fa200da74e5edcff25'
}
foreach ($path in $frozenInventoryHashes.Keys) {
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    Require ($actualHash -ceq $frozenInventoryHashes[$path]) "frozen inventory hash drift: $path"
}

$artifacts = [ordered]@{
    AssetRegistry = 'out/AssetRegistry.sol/AssetRegistry.json'
    TimeExecutor = 'out/TimeExecutor.sol/TimeExecutor.json'
    ProtocolConfigRegistry = 'out/ProtocolConfigRegistry.sol/ProtocolConfigRegistry.json'
    AtomCore = 'out/AtomCore.sol/AtomCore.json'
    IdentityValidator = 'out/IdentityValidator.sol/IdentityValidator.json'
    IntentValidator = 'out/IntentValidator.sol/IntentValidator.json'
    DelegationManager = 'out/DelegationManager.sol/DelegationManager.json'
    SessionExecutor = 'out/SessionExecutor.sol/SessionExecutor.json'
    SessionExecutorFactory = 'out/SessionExecutorFactory.sol/SessionExecutorFactory.json'
    ATPReceipt = 'out/ATPReceipt.sol/ATPReceipt.json'
    ResolutionManager = 'out/ResolutionManager.sol/ResolutionManager.json'
    EscrowVault = 'out/EscrowVault.sol/EscrowVault.json'
    SettlementEngine = 'out/SettlementEngine.sol/SettlementEngine.json'
    SettlementFeePolicy = 'out/SettlementFeePolicy.sol/SettlementFeePolicy.json'
    SIN = 'out/SIN.sol/SIN.json'
}
Require ($artifacts.Count -eq 15) 'artifact set must remain exactly 15 production artifacts'

$expectedEntrypoints = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
foreach ($contract in $artifacts.Keys) {
    $path = Join-Path $repo $artifacts[$contract]
    Require (Test-Path -LiteralPath $path -PathType Leaf) "artifact missing: $path"
    $artifact = Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
    foreach ($item in @($artifact.abi)) {
        if ($item.type -ne 'function' -or $item.stateMutability -in @('view', 'pure')) { continue }
        $types = @($item.inputs | ForEach-Object { [string]$_.type })
        [void]$expectedEntrypoints.Add("$contract|$($item.name)($($types -join ','))")
    }
}
Require ($expectedEntrypoints.Count -eq 77) (
    "current mutating ABI count $($expectedEntrypoints.Count), expected frozen inventory count 77"
)

$allowedAuthorities = [System.Collections.Generic.HashSet[string]]::new([string[]]@(
    'ANY_CALLER_FOR_OWN_OPERATOR_APPROVAL', 'ANY_CALLER_REVERTS', 'BUYER_DELEGATE',
    'DISPUTE_ROOT', 'EMERGENCY_ROLE', 'EXACT_ATOM_CORE_AND_ATOM_CORE_ROLE',
    'EXACT_ATOM_CORE_AND_CONSUMER_ROLE', 'EXACT_ATOM_CORE_AND_CORE_ROLE',
    'EXACT_ATOM_CORE_AND_DEPOSITOR_ROLE', 'EXACT_ATOM_CORE_AND_RESERVER_ROLE', 'EXACT_OPERATOR',
    'EXACT_PAYER_WITH_ROOT_BUYER_CONSENT', 'EXACT_ROOT', 'EXACT_SESSION_ROOT',
    'FIRST_INITIALIZER', 'GOVERNANCE_ROLE', 'ISSUER_ROLE', 'PERMISSIONLESS',
    'POLICY_ADMIN', 'POLICY_ADMIN_OR_TOKEN_GUARDIAN',
    'REGISTRY_GOVERNANCE', 'REGISTRY_PAUSER_OR_GOVERNANCE', 'RESOLVER_ROLE',
    'ROLE_ADMIN', 'ROOT', 'ROOT_BUYER', 'ROOT_BUYER_OR_ROOT_SELLER', 'ROOT_SELLER',
    'SELF_ACCOUNT', 'SELLER', 'SELLER_DELEGATE', 'SIGNED_TOKEN_OWNER',
    'SNAPSHOT_SETTLEMENT_ENGINE_AND_SETTLER_ROLE', 'TOKEN_OWNER',
    'TOKEN_OWNER_OR_OPERATOR', 'TOKEN_SPENDER'
), [System.StringComparer]::Ordinal)
$allowedMaxActions = [System.Collections.Generic.HashSet[string]]::new(
    [string[]]@('ZERO', 'ZERO_OR_ONE', 'ONE', 'FINITE_SERIAL'),
    [System.StringComparer]::Ordinal
)
$allowedWrites = @{
    AssetRegistry = New-OrdinalSet @('_assets', '_locks', 'activeLocksForConfig', 'entitlementOf', 'consumedFor', '_roles')
    TimeExecutor = New-OrdinalSet @('NONE')
    ProtocolConfigRegistry = New-OrdinalSet @('_configs', 'activeConfigId', 'atomCore', '_roles')
    AtomCore = New-OrdinalSet @('consumedIntent', '_atoms', 'activeAtomsForConfig', '_paused', '_status')
    DelegationManager = New-OrdinalSet @('_sessions', 'nextSessionNonce', 'rootEpoch', 'lifetimeSpent', 'spentByPeriod', '_roles')
    SessionExecutor = New-OrdinalSet @('NONE', '_initialized', 'root', 'operator', 'core', 'settlementToken', 'sessionId', '_status')
    SessionExecutorFactory = New-OrdinalSet @('executorForSession')
    ATPReceipt = New-OrdinalSet @('NONE', 'isClaimed', 'receiptOf', '_owners', '_balances', '_tokenApprovals', '_operatorApprovals')
    ResolutionManager = New-OrdinalSet @('_cases', '_roles')
    EscrowVault = New-OrdinalSet @('NONE', '_escrows', 'activeEscrowsForConfig', 'totalAccounted', '_roles', '_status')
    SettlementEngine = New-OrdinalSet @('settled', '_roles', '_status')
    SettlementFeePolicy = New-OrdinalSet @('tokenStatus', '_roles')
    SIN = New-OrdinalSet @('_balances', '_allowances', '_nonces')
}
$writeOwner = @{
    AssetRegistry = 'AssetRegistry'; TimeExecutor = 'TimeExecutor';
    ProtocolConfigRegistry = 'ProtocolConfigRegistry'; AtomCore = 'AtomCore';
    DelegationManager = 'DelegationManager'; SessionExecutor = 'SessionExecutor';
    SessionExecutorFactory = 'SessionExecutorFactory'; ATPReceipt = 'ATPReceipt';
    ResolutionManager = 'ResolutionManager'; EscrowVault = 'EscrowVault';
    SettlementEngine = 'SettlementEngine'; SettlementFeePolicy = 'SettlementFeePolicy'; SIN = 'SIN'
}
$expectedDependencies = @{
    AssetRegistry = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
    TimeExecutor = 'NONE'
    ProtocolConfigRegistry = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
    AtomCore = 'lib/openzeppelin-contracts/contracts/utils/Pausable.sol;lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol'
    DelegationManager = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
    SessionExecutor = 'lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol;lib/openzeppelin-contracts/contracts/token/ERC20/utils/SafeERC20.sol'
    SessionExecutorFactory = 'lib/openzeppelin-contracts/contracts/proxy/Clones.sol;src/delegation/SessionExecutor.sol'
    ATPReceipt = 'lib/openzeppelin-contracts/contracts/token/ERC721/ERC721.sol'
    ResolutionManager = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
    EscrowVault = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol;lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol;lib/openzeppelin-contracts/contracts/token/ERC20/utils/SafeERC20.sol'
    SettlementEngine = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol;lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol;lib/openzeppelin-contracts/contracts/utils/math/Math.sol'
    SettlementFeePolicy = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
    SIN = 'lib/openzeppelin-contracts/contracts/token/ERC20/ERC20.sol;lib/openzeppelin-contracts/contracts/token/ERC20/extensions/ERC20Permit.sol;lib/openzeppelin-contracts/contracts/utils/Nonces.sol'
}

$rows = @(Import-Csv -LiteralPath $entryPath)
Require ($rows.Count -eq 77) "entrypoint count $($rows.Count), expected exactly 77"
$actualEntrypoints = New-OrdinalSet @()
foreach ($row in $rows) {
    $key = "$($row.contract)|$($row.signature)"
    Require ($actualEntrypoints.Add($key)) "duplicate entrypoint: $key"
    Require ($row.status -eq 'OPEN_REFINEMENT') "entrypoint gate is not open: $key"
    Require ($allowedAuthorities.Contains([string]$row.authority)) "unknown authority $($row.authority): $key"
    Require ($allowedMaxActions.Contains([string]$row.max_caem_actions)) (
        "unknown max_caem_actions $($row.max_caem_actions): $key"
    )
    Require (![string]::IsNullOrWhiteSpace([string]$row.trace_kind)) "empty trace kind: $key"
    Require (![string]::IsNullOrWhiteSpace([string]$row.external_call_surface)) "empty call surface: $key"
    $source = Join-Path $repo $row.source
    Require (Test-Path -LiteralPath $source -PathType Leaf) "source missing: $($row.source)"
    $expectedDependencyText = $expectedDependencies[[string]$row.contract]
    if ($row.contract -eq 'AtomCore' -and $row.signature -like 'createAndEscrow(*') {
        $expectedDependencyText += ';src/core/IntentValidator.sol;lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol'
    } elseif ($row.contract -eq 'AtomCore' -and $row.signature -like 'createAndEscrowWithSession(*') {
        $expectedDependencyText += ';src/core/IntentValidator.sol;lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol'
    }
    Require ([string]$row.source_dependencies -ceq $expectedDependencyText) (
        "source dependency provenance drift: $key"
    )
    $dependencyTokens = @(([string]$row.source_dependencies).Split(';'))
    Require ((New-OrdinalSet $dependencyTokens).Count -eq $dependencyTokens.Count) (
        "duplicate source dependency: $key"
    )
    foreach ($dependency in $dependencyTokens) {
        if ($dependency -eq 'NONE') { continue }
        Require (Test-Path -LiteralPath (Join-Path $repo $dependency) -PathType Leaf) (
            "source dependency missing for ${key}: $dependency"
        )
    }
    Require ($writeOwner.ContainsKey([string]$row.contract)) "no write vocabulary: $($row.contract)"
    $writeTokens = @(([string]$row.write_scope).Split(';'))
    Require ($writeTokens.Count -gt 0) "empty write scope: $key"
    $writeTokenSet = New-OrdinalSet $writeTokens
    Require ($writeTokenSet.Count -eq $writeTokens.Count) "duplicate write field: $key"
    if ($writeTokens -contains 'NONE') {
        Require ($writeTokens.Count -eq 1) "NONE mixed with write fields: $key"
    }
    foreach ($field in $writeTokens) {
        $owner = $writeOwner[[string]$row.contract]
        Require ($allowedWrites[$owner].Contains($field)) "invented write field ${field}: $key"
    }
}
Require ($expectedEntrypoints.SetEquals($actualEntrypoints)) (
    'CSV entrypoint set differs from the exact current mutating ABI set'
)
Require ($allowedAuthorities.SetEquals((New-OrdinalSet @($rows | ForEach-Object { [string]$_.authority })))) (
    'authority vocabulary differs from the exact frozen inventory vocabulary'
)
Require ($allowedMaxActions.SetEquals((New-OrdinalSet @($rows | ForEach-Object { [string]$_.max_caem_actions })))) (
    'action-cardinality vocabulary differs from the exact frozen inventory vocabulary'
)

$expectedP0Rows = @{
    'AssetRegistry|createAssetFor(address,bytes32,uint256,uint256,uint256)' = 'ISSUER_ROLE|ASSET_ISSUANCE|ONE|_assets|NONE'
    'AssetRegistry|increaseInventoryFor(bytes32,uint256)' = 'ISSUER_ROLE|ASSET_INVENTORY|ONE|_assets|NONE'
    'AssetRegistry|reserve(bytes32,bytes32,bytes32,address,address,uint256)' = 'EXACT_ATOM_CORE_AND_RESERVER_ROLE|ATOM_ASSET_RESERVE|ONE|_assets;_locks;activeLocksForConfig|NONE'
    'AssetRegistry|settle(bytes32,bytes32,address,tuple)' = 'SNAPSHOT_SETTLEMENT_ENGINE_AND_SETTLER_ROLE|ATOM_ASSET_SETTLE|ONE|_assets;_locks;activeLocksForConfig;entitlementOf;consumedFor|NONE'
    'TimeExecutor|executeBatch(bytes32[])' = 'PERMISSIONLESS|ADAPTER_TIMEOUT_BATCH|FINITE_SERIAL|NONE|AtomCore.executeTimeout'
    'ProtocolConfigRegistry|bindAtomCore(address)' = 'GOVERNANCE_ROLE|CONFIG_CORE_BINDING|ONE|atomCore|NONE'
    'AtomCore|cancelPending(bytes32)' = 'ROOT_BUYER_OR_ROOT_SELLER|ATOM_CANCEL|FINITE_SERIAL|_atoms;activeAtomsForConfig;_status|ConfigRegistry.getConfig;SettlementEngine.settle'
    'AtomCore|createAndEscrow(tuple,tuple,tuple,tuple,bytes,bytes)' = 'EXACT_PAYER_WITH_ROOT_BUYER_CONSENT|ATOM_CREATE_AND_ESCROW|FINITE_SERIAL|consumedIntent;_atoms;activeAtomsForConfig;_status|IntentValidator.validateDirect;SignatureChecker.isValidSignatureNow/EOA_or_ERC1271;ConfigRegistry.activeConfigId/getConfig;FeePolicy.snapshotHash/snapshot;AssetRegistry.reserve;EscrowVault.deposit'
    'AtomCore|acceptRevision(bytes32)' = 'ROOT_BUYER|ATOM_REVISION_ACCEPT|ONE|_atoms;_status|ConfigRegistry.getConfig;AssetRegistry.reserve'
    'AtomCore|acceptRevisionWithSession(bytes32,bytes32)' = 'BUYER_DELEGATE|ATOM_REVISION_ACCEPT|ONE|_atoms;_status|ConfigRegistry.getConfig;DelegationManager.validateAndConsume;AssetRegistry.reserve'
    'DelegationManager|validateAndConsume(bytes32,address,address,tuple)' = 'EXACT_ATOM_CORE_AND_CONSUMER_ROLE|DELEGATION_CONSUME|ONE|_sessions;lifetimeSpent;spentByPeriod|NONE'
    'SessionExecutor|initialize(address,address,address,address,bytes32)' = 'FIRST_INITIALIZER|ADAPTER_CLONE_INITIALIZE|ONE|_initialized;root;operator;core;settlementToken;sessionId|NONE'
    'SessionExecutor|sweepToRoot()' = 'EXACT_ROOT|ADAPTER_SWEEP|FINITE_SERIAL|_status|ERC20.balanceOf;ERC20.transfer'
    'SessionExecutorFactory|createExecutor(bytes32,address,address,bytes32)' = 'EXACT_SESSION_ROOT|ADAPTER_FACTORY_CREATE|ONE|executorForSession|DelegationManager.sessionRoot/isSessionActive/sessionDelegate/sessionSettlementToken;Clones.cloneDeterministic;SessionExecutor.initialize'
    'ATPReceipt|safeTransferFrom(address,address,uint256)' = 'ANY_CALLER_REVERTS|REVERT_STUTTER|ZERO|NONE|IERC721Receiver_callback_unreachable_after_soulbound_guard'
    'ATPReceipt|safeTransferFrom(address,address,uint256,bytes)' = 'ANY_CALLER_REVERTS|REVERT_STUTTER|ZERO|NONE|IERC721Receiver_callback_unreachable_after_soulbound_guard'
    'ATPReceipt|setApprovalForAll(address,bool)' = 'ANY_CALLER_FOR_OWN_OPERATOR_APPROVAL|PROJECTION_APPROVAL|ZERO|_operatorApprovals|NONE'
    'ATPReceipt|transferFrom(address,address,uint256)' = 'ANY_CALLER_REVERTS|REVERT_STUTTER|ZERO|NONE|NONE'
    'ResolutionManager|openCase(bytes32,address,address,uint64)' = 'EXACT_ATOM_CORE_AND_CORE_ROLE|RESOLUTION_OPEN|ONE|_cases|NONE'
    'EscrowVault|deposit(bytes32,bytes32,address,address,address,address,address,uint256)' = 'EXACT_ATOM_CORE_AND_DEPOSITOR_ROLE|ATOM_ESCROW_DEPOSIT|FINITE_SERIAL|_escrows;activeEscrowsForConfig;totalAccounted;_status|ERC20.balanceOf;ERC20.transferFrom'
    'EscrowVault|emergencyWithdrawExcess(address,address,uint256)' = 'EMERGENCY_ROLE|VAULT_EXCESS_WITHDRAW|FINITE_SERIAL|_status|ERC20.balanceOf;ERC20.transfer'
    'EscrowVault|settle(bytes32,address,uint256,address,uint256,address,uint256,address,uint256)' = 'SNAPSHOT_SETTLEMENT_ENGINE_AND_SETTLER_ROLE|ATOM_ESCROW_SETTLE|FINITE_SERIAL|_escrows;activeEscrowsForConfig;totalAccounted;_status|ERC20.balanceOf;ERC20.transfer'
    'SettlementEngine|settle(bytes32,bytes32,address,address,tuple,tuple)' = 'EXACT_ATOM_CORE_AND_ATOM_CORE_ROLE|ATOM_SETTLEMENT_COMPOSE|FINITE_SERIAL|settled;_status|EscrowVault.escrowOf/settle;AssetRegistry.lockedQuantity/settle'
}
$rowsByKey = @{}
foreach ($row in $rows) { $rowsByKey["$($row.contract)|$($row.signature)"] = $row }
foreach ($key in $expectedP0Rows.Keys) {
    Require ($rowsByKey.ContainsKey($key)) "required semantic row missing: $key"
    $row = $rowsByKey[$key]
    $actual = "$($row.authority)|$($row.trace_kind)|$($row.max_caem_actions)|$($row.write_scope)|$($row.external_call_surface)"
    Require ($actual -eq $expectedP0Rows[$key]) "semantic row drift: $key"
}
foreach ($key in @(
    'AtomCore|createAndEscrow(tuple,tuple,tuple,tuple,bytes,bytes)',
    'AtomCore|createAndEscrowWithSession(bytes32,tuple,tuple,tuple,tuple,bytes)'
)) {
    Require ($rowsByKey[$key].external_call_surface -match 'SignatureChecker\.isValidSignatureNow/EOA_or_ERC1271') (
        "create signature surface omits EOA/ERC1271 branch: $key"
    )
    Require ($rowsByKey[$key].source_dependencies -match 'SignatureChecker\.sol') (
        "create provenance omits SignatureChecker source: $key"
    )
}

foreach ($row in @($rows | Where-Object { $_.trace_kind -eq 'ROLE_GRAPH_MUTATION' })) {
    Require ($row.max_caem_actions -eq 'ZERO') (
        "hidden role mutation must refine zero CAEM actions: $($row.contract)|$($row.signature)"
    )
}
foreach ($row in @($rows | Where-Object { $_.trace_kind -eq 'PROJECTION_APPROVAL' })) {
    Require ($row.max_caem_actions -eq 'ZERO') (
        "hidden receipt approval must refine zero CAEM actions: $($row.signature)"
    )
}

$nonReentrantEntrypoints = New-OrdinalSet @(
    'AtomCore|acceptOriginal(bytes32)',
    'AtomCore|acceptOriginalWithSession(bytes32,bytes32)',
    'AtomCore|acceptRevision(bytes32)',
    'AtomCore|acceptRevisionWithSession(bytes32,bytes32)',
    'AtomCore|cancelPending(bytes32)',
    'AtomCore|confirmCompletion(bytes32)',
    'AtomCore|confirmCompletionWithSession(bytes32,bytes32)',
    'AtomCore|createAndEscrow(tuple,tuple,tuple,tuple,bytes,bytes)',
    'AtomCore|createAndEscrowWithSession(bytes32,tuple,tuple,tuple,tuple,bytes)',
    'AtomCore|executeTimeout(bytes32)', 'AtomCore|openDispute(bytes32)',
    'AtomCore|proposeRevision(bytes32,tuple)',
    'AtomCore|proposeRevisionWithSession(bytes32,bytes32,tuple)',
    'AtomCore|resolveDispute(bytes32)',
    'SessionExecutor|executeCreate(bytes,uint256)', 'SessionExecutor|sweepToRoot()',
    'EscrowVault|deposit(bytes32,bytes32,address,address,address,address,address,uint256)',
    'EscrowVault|emergencyWithdrawExcess(address,address,uint256)',
    'EscrowVault|settle(bytes32,address,uint256,address,uint256,address,uint256,address,uint256)',
    'SettlementEngine|settle(bytes32,bytes32,address,address,tuple,tuple)'
)
Require ($nonReentrantEntrypoints.Count -eq 20) 'nonReentrant entrypoint lock must remain exactly 20'
foreach ($row in $rows) {
    $key = "$($row.contract)|$($row.signature)"
    $hasTransientStatusWrite = @(([string]$row.write_scope).Split(';')) -contains '_status'
    Require ($hasTransientStatusWrite -eq $nonReentrantEntrypoints.Contains($key)) (
        "transient ReentrancyGuard write coverage drift: $key"
    )
}

$callbackEntrypoints = New-OrdinalSet @(
    'TimeExecutor|execute(bytes32)',
    'TimeExecutor|executeBatch(bytes32[])',
    'AtomCore|cancelPending(bytes32)',
    'AtomCore|confirmCompletion(bytes32)',
    'AtomCore|confirmCompletionWithSession(bytes32,bytes32)',
    'AtomCore|createAndEscrow(tuple,tuple,tuple,tuple,bytes,bytes)',
    'AtomCore|createAndEscrowWithSession(bytes32,tuple,tuple,tuple,tuple,bytes)',
    'AtomCore|executeTimeout(bytes32)', 'AtomCore|resolveDispute(bytes32)',
    'SessionExecutor|executeCreate(bytes,uint256)', 'SessionExecutor|sweepToRoot()',
    'EscrowVault|deposit(bytes32,bytes32,address,address,address,address,address,uint256)',
    'EscrowVault|emergencyWithdrawExcess(address,address,uint256)',
    'EscrowVault|settle(bytes32,address,uint256,address,uint256,address,uint256,address,uint256)',
    'SettlementEngine|settle(bytes32,bytes32,address,address,tuple,tuple)'
)
foreach ($key in $callbackEntrypoints) {
    Require ($rowsByKey[$key].max_caem_actions -eq 'FINITE_SERIAL') "callback path is not FINITE_SERIAL: $key"
}

$catalogIds = New-OrdinalSet @()
$catalogFootprints = @{}
foreach ($line in Get-Content -LiteralPath $catalogPath) {
    if ($line -match '\bid:\s*(CAEM-[A-Z0-9-]+)') { [void]$catalogIds.Add($matches[1]) }
    if ($line -match '\bid:\s*(CAEM-[A-Z0-9-]+).*source_footprint:\s*\[([^\]]*)\]') {
        $catalogFootprints[$matches[1]] = New-OrdinalSet @(
            $matches[2].Split(',') | ForEach-Object { $_.Trim() }
        )
    }
}
Require ($catalogIds.Count -eq 83) "catalog ID count $($catalogIds.Count), expected 83"
Require ($catalogFootprints.Count -eq 83) (
    "catalog source-footprint count $($catalogFootprints.Count), expected 83"
)
foreach ($claimId in $catalogFootprints.Keys) {
    Require ($catalogFootprints[$claimId].Count -gt 0) "empty catalog source footprint: $claimId"
    foreach ($sourcePath in $catalogFootprints[$claimId]) {
        Require (Test-Path -LiteralPath (Join-Path $repo $sourcePath) -PathType Leaf) (
            "catalog footprint path missing: $claimId -> $sourcePath"
        )
    }
}

$obligations = @(Import-Csv -LiteralPath $obligationPath)
Require ($obligations.Count -eq 44) "trace obligation count $($obligations.Count), expected exactly 44"
$traceKinds = New-OrdinalSet @($rows | ForEach-Object { [string]$_.trace_kind })
$mappedKinds = New-OrdinalSet @()
$obligationByKind = @{}
foreach ($obligation in $obligations) {
    $kind = [string]$obligation.trace_kind
    Require ($mappedKinds.Add($kind)) "duplicate trace obligation: $kind"
    $obligationByKind[$kind] = $obligation
    Require ($obligation.full_claim_status -eq 'OPEN') "trace obligation promoted a full claim: $kind"
    Require (![string]::IsNullOrWhiteSpace([string]$obligation.required_refinement)) (
        "empty refinement text: $kind"
    )
    $claimIds = @(([string]$obligation.claim_ids).Split(';') | Where-Object { $_ })
    if ($kind -eq 'ENVIRONMENT_TOKEN_ACTION') {
        Require ($claimIds.Count -eq 0) 'environment token actions must not silently claim R1 or R2'
    } else {
        Require ($claimIds.Count -gt 0) "empty claim mapping: $kind"
    }
    foreach ($claimId in $claimIds) {
        Require ($catalogIds.Contains($claimId)) "unknown trace claim ID: $claimId"
    }
}
Require ($traceKinds.SetEquals($mappedKinds)) 'trace obligation set differs from entrypoint trace kinds'

$registrationClaims = New-OrdinalSet @(
    ([string]$obligationByKind['CONFIG_REGISTRATION'].claim_ids).Split(';')
)
Require ($registrationClaims.SetEquals((New-OrdinalSet @(
    'CAEM-R1', 'CAEM-R2', 'CAEM-R3', 'CAEM-CFG-01'
)))) 'CONFIG_REGISTRATION must not claim activation-time CFG-02 or CFG-03 semantics'
$rotationClaims = New-OrdinalSet @(
    ([string]$obligationByKind['CONFIG_ROTATION'].claim_ids).Split(';')
)
foreach ($id in @('CAEM-CFG-02', 'CAEM-CFG-03')) {
    Require ($rotationClaims.Contains($id)) "CONFIG_ROTATION must carry activation-time $id semantics"
}
Require (
    ([string]$obligationByKind['ASSET_ISSUANCE'].required_refinement) -match
        'seller self creation' -and
    ([string]$obligationByKind['ASSET_ISSUANCE'].required_refinement) -match
        'issuer role createFor'
) 'ASSET_ISSUANCE must cover both seller self-create and issuer createFor paths'

$requiredR3Families = [ordered]@{
    finality = @(
        'ADAPTER_TIMEOUT', 'ADAPTER_TIMEOUT_BATCH', 'ATOM_CANCEL', 'ATOM_COMPLETE',
        'ATOM_RESOLVE', 'ATOM_TIMEOUT'
    )
    payout = @(
        'ATOM_CANCEL', 'ATOM_COMPLETE', 'ATOM_ESCROW_SETTLE', 'ATOM_RESOLVE',
        'ATOM_SETTLEMENT_COMPOSE', 'ATOM_TIMEOUT'
    )
    entitlement = @('ATOM_ASSET_SETTLE', 'ATOM_SETTLEMENT_COMPOSE')
    config = @(
        'ADAPTER_SESSION_CREATE', 'ATOM_CREATE_AND_ESCROW', 'CONFIG_CORE_BINDING',
        'CONFIG_REGISTRATION', 'CONFIG_RETIREMENT', 'CONFIG_ROTATION',
        'IMPLEMENTATION_PAUSE', 'IMPLEMENTATION_UNPAUSE', 'TOKEN_DISABLE', 'TOKEN_ENABLE'
    )
    receipt = @('FINALITY_PROJECTION', 'PROJECTION_APPROVAL', 'REVERT_STUTTER')
}
$requiredR3Kinds = New-OrdinalSet @()
foreach ($family in $requiredR3Families.Keys) {
    foreach ($kind in $requiredR3Families[$family]) {
        [void]$requiredR3Kinds.Add($kind)
        Require ($obligationByKind.ContainsKey($kind)) "R3 $family trace kind missing: $kind"
        $claims = New-OrdinalSet @(([string]$obligationByKind[$kind].claim_ids).Split(';'))
        Require ($claims.Contains('CAEM-R3')) "R3 $family observation missing trace kind: $kind"
    }
}

$requiredExceptions = New-OrdinalSet @()
foreach ($row in $rows) {
    $obligation = $obligationByKind[[string]$row.trace_kind]
    foreach ($claimId in @(([string]$obligation.claim_ids).Split(';') | Where-Object { $_ })) {
        Require ($catalogFootprints.ContainsKey($claimId)) "catalog footprint missing for $claimId"
        if (!$catalogFootprints[$claimId].Contains([string]$row.source)) {
            [void]$requiredExceptions.Add("$($row.trace_kind)|$claimId|$($row.source)")
        }
    }
}
$exceptions = @(Import-Csv -LiteralPath $exceptionPath)
$actualExceptions = New-OrdinalSet @()
foreach ($exception in $exceptions) {
    $key = "$($exception.trace_kind)|$($exception.claim_id)|$($exception.source)"
    Require ($actualExceptions.Add($key)) "duplicate scope exception: $key"
    Require ($exception.status -eq 'OPEN_EXCEPTION') "scope exception is not open: $key"
    Require (![string]::IsNullOrWhiteSpace([string]$exception.reason)) "scope exception lacks reason: $key"
    Require ($mappedKinds.Contains([string]$exception.trace_kind)) "exception has unknown trace kind: $key"
    Require ($catalogIds.Contains([string]$exception.claim_id)) "exception has unknown claim: $key"
    Require (Test-Path -LiteralPath (Join-Path $repo $exception.source) -PathType Leaf) (
        "scope exception source missing: $key"
    )
}
Require ($requiredExceptions.SetEquals($actualExceptions)) (
    "claim/source footprint mismatch set differs from explicit exceptions; required=$($requiredExceptions.Count) actual=$($actualExceptions.Count)"
)

$expectedAlphaComponents = New-OrdinalSet @(
    'ATOM_EXISTS', 'ATOM_LIFECYCLE', 'ATOM_OUTCOME', 'ATOM_IDENTITY', 'ATOM_POLICY',
    'ATOM_CONFIG', 'ATOM_CONFIG_USAGE', 'CREATION_PAUSE', 'CORE_CONFIG_REGISTRY_BINDING',
    'CORE_INTENT_VALIDATOR_BINDING', 'CORE_REENTRANCY_STATE', 'ESCROW_RECORD',
    'ESCROW_CONFIG_USAGE', 'TOKEN_ACCOUNTED', 'VAULT_TOKEN_BALANCE', 'VAULT_CORE_BINDING',
    'VAULT_ROLE_GRAPH', 'VAULT_REENTRANCY_STATE', 'SETTLEMENT_MARKER', 'ENGINE_CORE_BINDING',
    'ENGINE_VAULT_BINDING', 'ENGINE_ASSET_BINDING', 'ENGINE_FEE_BINDING', 'ENGINE_ROLE_GRAPH',
    'ENGINE_REENTRANCY_STATE', 'ASSET_RECORD', 'ASSET_LOCK', 'ASSET_CONFIG_USAGE',
    'ASSET_ENTITLEMENT', 'ASSET_CONSUMED', 'ASSET_CORE_BINDING', 'ASSET_ROLE_GRAPH',
    'DELEGATION_SESSION', 'DELEGATION_EPOCH', 'DELEGATION_NONCE', 'DELEGATION_LIFETIME',
    'DELEGATION_PERIOD', 'DELEGATION_CORE_BINDING', 'DELEGATION_ROLE_GRAPH', 'RESOLUTION_CASE',
    'RESOLUTION_CORE_BINDING', 'RESOLUTION_ROLE_GRAPH', 'CONFIG_RECORD', 'ACTIVE_CONFIG',
    'CORE_BINDING', 'CONFIG_ROLE_GRAPH', 'TOKEN_ADMISSION', 'FEE_VAULT_BINDING',
    'FEE_SIN_BINDING', 'FEE_TREASURIES', 'FEE_ROLE_GRAPH', 'RECEIPT_CLAIM', 'RECEIPT_RECORD',
    'RECEIPT_OWNER', 'RECEIPT_BALANCE', 'RECEIPT_TOKEN_APPROVAL',
    'RECEIPT_OPERATOR_APPROVAL', 'RECEIPT_CORE_BINDING', 'RECEIPT_SOULBOUND_BINDING',
    'EXECUTOR_INITIALIZED', 'EXECUTOR_ROOT_BINDING', 'EXECUTOR_OPERATOR_BINDING',
    'EXECUTOR_CORE_BINDING', 'EXECUTOR_TOKEN_BINDING', 'EXECUTOR_SESSION_BINDING',
    'EXECUTOR_REENTRANCY_STATE', 'EXECUTOR_FACTORY', 'FACTORY_CORE_BINDING',
    'FACTORY_DELEGATION_BINDING', 'FACTORY_IMPLEMENTATION_BINDING', 'SIN_BALANCES',
    'SIN_ALLOWANCES', 'SIN_NONCES', 'SIN_TOTAL_SUPPLY', 'TIME_CORE_BINDING',
    'SETTLEMENT_TOKEN_BALANCES', 'SETTLEMENT_TOKEN_ALLOWANCES'
)
$allowedAlphaPolicies = New-OrdinalSet @(
    'OBSERVE_DIRECT', 'OBSERVE_AGGREGATE', 'OBSERVE_BINDING', 'OBSERVE_DERIVED',
    'ENVIRONMENT_PARAMETER', 'HIDDEN_STUTTER'
)
$alpha = @(Import-Csv -LiteralPath $alphaPath)
Require ($alpha.Count -eq 77) "alpha row count $($alpha.Count), expected exactly 77"
$actualAlphaComponents = New-OrdinalSet @()
foreach ($row in $alpha) {
    $component = [string]$row.abstract_component
    Require ($actualAlphaComponents.Add($component)) "duplicate alpha component: $component"
    Require ($row.status -eq 'OPEN_REFINEMENT') "alpha gate is not open: $component"
    Require ($allowedAlphaPolicies.Contains([string]$row.abstraction_policy)) (
        "unknown alpha policy $($row.abstraction_policy): $component"
    )
    Require (![string]::IsNullOrWhiteSpace([string]$row.concrete_state)) "empty concrete state: $component"
    Require (![string]::IsNullOrWhiteSpace([string]$row.caem_observable)) "empty CAEM observation: $component"
    $path = Join-Path $repo $row.source
    Require (Test-Path -LiteralPath $path -PathType Leaf) "alpha source missing: $($row.source)"
    $text = [System.IO.File]::ReadAllText($path)
    Require ($text.Contains([string]$row.anchor)) "alpha anchor missing: $($row.anchor) in $($row.source)"
}
Require ($expectedAlphaComponents.SetEquals($actualAlphaComponents)) (
    'alpha component set differs from the exact expanded state-family inventory'
)

$requiredHidden = New-OrdinalSet @(
    'CORE_REENTRANCY_STATE', 'VAULT_ROLE_GRAPH', 'VAULT_REENTRANCY_STATE',
    'ENGINE_ROLE_GRAPH', 'ENGINE_REENTRANCY_STATE', 'ASSET_ROLE_GRAPH',
    'DELEGATION_ROLE_GRAPH', 'RESOLUTION_ROLE_GRAPH', 'CONFIG_ROLE_GRAPH', 'FEE_ROLE_GRAPH',
    'RECEIPT_TOKEN_APPROVAL', 'RECEIPT_OPERATOR_APPROVAL', 'EXECUTOR_REENTRANCY_STATE'
)
$alphaByComponent = @{}
foreach ($row in $alpha) { $alphaByComponent[[string]$row.abstract_component] = $row }
foreach ($component in $requiredHidden) {
    Require ($alphaByComponent[$component].abstraction_policy -eq 'HIDDEN_STUTTER') (
        "hidden implementation family lacks explicit stutter policy: $component"
    )
}

Write-Output (
    "REFINEMENT_INVENTORY_OK entrypoints=$($rows.Count) artifacts=$($artifacts.Count) " +
    "alpha_rows=$($alpha.Count) trace_obligations=$($obligations.Count) " +
    "scope_exceptions=$($exceptions.Count) status=OPEN_REFINEMENT"
)
