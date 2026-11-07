[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$reviewDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$manifestDir = Split-Path -Parent $reviewDir
$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$assumptionsPath = Join-Path $manifestDir 'assumptions.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$candidateSourceManifestPath = Join-Path $manifestDir 'candidate-source-manifest.sha256'
$outputPath = Join-Path $reviewDir 'semantic-footprint-review.json'

$decisions = @{}
function Add-Decision {
    param(
        [Parameter(Mandatory)][string]$Id,
        [Parameter(Mandatory)][ValidateSet('PARTIAL', 'ABSTRACT_ONLY')][string]$Status,
        [string[]]$Extra = @(),
        [string[]]$Omit = @(),
        [Parameter(Mandatory)][string[]]$Symbols,
        [Parameter(Mandatory)][ValidateSet('CRITICAL', 'HIGH', 'MEDIUM')][string]$Severity,
        [Parameter(Mandatory)][string]$Rationale
    )
    if ($decisions.ContainsKey($Id)) { throw "duplicate decision: $Id" }
    $decisions[$Id] = [pscustomobject]@{
        status = $Status
        extra = @($Extra)
        omit = @($Omit)
        symbols = @($Symbols)
        severity = $Severity
        rationale = $Rationale
    }
}

$accessControl = 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol'
$pausable = 'lib/openzeppelin-contracts/contracts/utils/Pausable.sol'
$reentrancy = 'lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol'
$safeErc20 = 'lib/openzeppelin-contracts/contracts/token/ERC20/utils/SafeERC20.sol'
$erc20 = 'lib/openzeppelin-contracts/contracts/token/ERC20/ERC20.sol'
$erc20Permit = 'lib/openzeppelin-contracts/contracts/token/ERC20/extensions/ERC20Permit.sol'
$erc721 = 'lib/openzeppelin-contracts/contracts/token/ERC721/ERC721.sol'
$signatureChecker = 'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol'
$clones = 'lib/openzeppelin-contracts/contracts/proxy/Clones.sol'
$math = 'lib/openzeppelin-contracts/contracts/utils/math/Math.sol'

Add-Decision 'CAEM-S1' PARTIAL @(
    'src/config/ProtocolConfigRegistry.sol', 'src/settlement/SettlementEngine.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/delegation/DelegationManager.sol',
    'src/delegation/SessionExecutor.sol', 'src/delegation/SessionExecutorFactory.sol',
    'src/resolution/ResolutionManager.sol', 'src/receipt/ATPReceipt.sol', 'src/token/SIN.sol'
) @() @(
    'config and module status', 'settlement replay state', 'fee token admission state',
    'session and executor state', 'resolution case state', 'receipt projection state',
    'native token balance and allowance state'
) CRITICAL 'The inductive well-formedness bundle quantifies over every permitted protocol step, but the declared footprint covers only Core, Vault, Asset, and shared types.'

Add-Decision 'CAEM-S2' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/delegation/DelegationManager.sol',
    'src/resolution/ResolutionManager.sol', 'src/settlement/SettlementEngine.sol',
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol'
) @() @(
    'creation admission and signatures', 'configuration lookup', 'fee snapshot admission',
    'delegated transition consumption', 'resolution decision lifecycle',
    'terminal payment and asset effects'
) CRITICAL 'A single-atom transition includes creation, delegation, dispute, and terminal resource calls; Core plus enum vocabulary is not the complete semantic transition surface.'

Add-Decision 'CAEM-S5' PARTIAL @(
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementEngine.sol', 'src/delegation/SessionExecutor.sol',
    'src/delegation/SessionExecutorFactory.sol', $accessControl
) @() @(
    'all AccessControl grant revoke and renounce transitions', 'exact contract caller guards',
    'token policy administrator and guardian capabilities', 'resolver capabilities',
    'executor deployment initialization and forwarding capabilities'
) CRITICAL 'The formula says every privileged or delegated transition, while five role-bearing modules, executor construction, and inherited role administration are absent.'

Add-Decision 'CAEM-C1' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/receipt/ATPReceipt.sol'
) @() @('per-atom settlement replay bit', 'per-atom receipt claim and token record') HIGH 'Pairwise frame coverage omits two independent per-atom records that public actions can mutate.'

Add-Decision 'CAEM-C2' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/resolution/ResolutionManager.sol',
    'src/receipt/ATPReceipt.sol'
) @() @(
    'settlement replay ordering', 'config activation ordering', 'token admission ordering',
    'resolution approval ordering', 'receipt claim ordering'
) CRITICAL 'Disjoint commutativity explicitly ranges over config and session footprints but omits several mutable per-atom and administrative components.'

Add-Decision 'CAEM-C3' PARTIAL @('src/settlement/SettlementFeePolicy.sol') @() @(
    'stablecoin tokenStatus contention', 'fee-policy administration interleaved with creation snapshot'
) HIGH 'Shared-resource serialization includes policy admission state because enable or disable can contend with atom creation and snapshot selection.'

Add-Decision 'CAEM-C4' ABSTRACT_ONLY @(
    'src/settlement/SettlementEngine.sol', 'src/settlement/SettlementFeePolicy.sol',
    'src/resolution/ResolutionManager.sol', 'src/receipt/ATPReceipt.sol'
) @() @(
    'generic finite-index full CAEM transition relation', 'frame theorem for every action family',
    'indexed aggregate-delta induction', 'concrete-to-abstract lifting relation'
) CRITICAL 'No finite list of Solidity paths establishes generic-N lifting. The declared paths are concrete vocabulary only until a full parametric transition and refinement theorem exists.'

$wholeStateExtras = @(
    'src/config/ProtocolConfigRegistry.sol', 'src/delegation/DelegationManager.sol',
    'src/delegation/SessionExecutorFactory.sol', 'src/receipt/ATPReceipt.sol',
    'src/resolution/ResolutionManager.sol', 'src/settlement/SettlementFeePolicy.sol',
    'src/token/SIN.sol', $accessControl, $pausable, $reentrancy, $erc20, $erc20Permit,
    $erc721, $safeErc20, $clones
)
Add-Decision 'CAEM-R1' PARTIAL $wholeStateExtras @() @(
    'complete mutating ABI inventory', 'administrative AccessControl transitions',
    'pause state transitions', 'SIN transfer approval and permit transitions',
    'ERC721 approval transfer and projection transitions', 'executor clone creation',
    'classification of every callback and batch subtrace'
) CRITICAL 'Every successful concrete state-changing transaction is broader than the selected Core, adapter, and settlement paths recorded by the catalog.'

Add-Decision 'CAEM-R2' PARTIAL @(
    'src/automation/TimeExecutor.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/delegation/SessionExecutor.sol', 'src/delegation/SessionExecutorFactory.sol',
    'src/receipt/ATPReceipt.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/token/SIN.sol', $accessControl,
    $pausable, $reentrancy, $erc20, $erc20Permit, $erc721, $safeErc20, $clones
) @() @(
    'every revert site in every mutating ABI entry', 'batch caught failure versus outer revert',
    'low-level call and callback rollback', 'role administration rollback',
    'token permit and NFT transition rollback', 'constructor and clone initialization rollback'
) CRITICAL 'Revert-to-stutter quantifies over every reverted concrete transaction; six first-party modules and inherited token, NFT, role, pause, clone, and call semantics are absent.'

Add-Decision 'CAEM-R3' PARTIAL @(
    'src/settlement/EscrowVault.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/resolution/ResolutionManager.sol'
) @() @(
    'actual payout recipient and amount state', 'config observation and rotation state',
    'fee and treasury snapshot observation', 'recorded and consumed resolution observation'
) CRITICAL 'Observation preservation names payout and config explicitly, but Vault, registry, fee policy, and resolution records are not in the declared footprint.'

Add-Decision 'CAEM-L1' ABSTRACT_ONLY @(
    'src/config/ProtocolConfigRegistry.sol', 'src/settlement/SettlementEngine.sol',
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/delegation/DelegationManager.sol',
    'src/token/SIN.sol'
) @() @(
    'fair transition scheduler', 'transaction inclusion and gas environment',
    'token termination blacklist pause and issuer-freeze environment',
    'role and old-config drain persistence', 'strategy knowledge semantics',
    'non-vacuous enabled-path witnesses'
) CRITICAL 'Conditional progress is an environment and strategy theorem. Solidity entrypoints alone cannot establish fairness, token liveness, knowledge, or generic-N progress.'

Add-Decision 'CAEM-ID-02' PARTIAL @('src/libraries/ATPConstants.sol') @() @(
    'EIP-712 name and version domain constants'
) HIGH 'Typed-domain construction reads the EIP-712 name and version from ATPConstants, which is outside the declared validator, hashing, and type footprint.'

Add-Decision 'CAEM-ID-04' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/libraries/ATPConstants.sol'
) @() @('atom identifier construction and domain tag', 'chain core root and salt binding') HIGH 'The frame formula mentions atom IDs, but their constructor and domain tag are outside the declared Core and intent-struct hashing paths.'

Add-Decision 'CAEM-ID-05' PARTIAL @(
    'src/delegation/DelegationManager.sol', $signatureChecker
) @() @('delegated root and actor matching', 'EOA and ERC1271 root authentication') HIGH 'Root and refund integrity depends on delegated root matching and the concrete signature checker in addition to validator, Core, and executor checks.'

Add-Decision 'CAEM-ID-06' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/libraries/ATPConstants.sol'
) @() @('ATOM_ID_V1 domain constructor', 'atom chain core root and salt namespace') HIGH 'The atom identifier namespace is implemented in IntentValidator and ATPConstants, neither of which is declared for this cross-namespace claim.'

Add-Decision 'CAEM-LIFE-02' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/delegation/DelegationManager.sol'
) @() @('intentDeadline strict-before guard', 'session validUntil strict-before guard') HIGH 'The formula says every before-deadline guard; admission and delegated-session deadlines are additional production guards.'

Add-Decision 'CAEM-LIFE-03' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/delegation/DelegationManager.sol'
) @() @('intent deadline boundary partition', 'session expiration boundary partition') HIGH 'Exact boundary partition is not complete while intent and session deadline branches are omitted.'

Add-Decision 'CAEM-LIFE-06' PARTIAL @(
    'src/config/ProtocolConfigRegistry.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementEngine.sol', 'src/asset/AssetRegistry.sol'
) @() @(
    'snapshotted resolution-manager selection', 'decision availability validity and consumption',
    'settlement decision preflight against asset lock'
) HIGH 'Disputed timeout output depends on recorded decision state and Engine/Asset preflight, not only Core and the public timeout adapter.'

Add-Decision 'CAEM-LIFE-07' PARTIAL @(
    'src/libraries/ATPHashing.sol', 'src/libraries/ATPConstants.sol'
) @() @(
    'revision terms content hash', 'distinct delegated revision and reacceptance action identifiers'
) HIGH 'Fresh material-revision authority depends on the exact revision hash and distinct delegated action IDs as well as Core, validator, and session checks.'

Add-Decision 'CAEM-LIFE-09' PARTIAL @('src/delegation/SessionExecutor.sol') @() @(
    'low-level create forwarding path into AtomCore', 'complete production callgraph origin inventory'
) HIGH 'The executor is a concrete state-changing caller of Core creation and must be classified in the single-writer callgraph.'

Add-Decision 'CAEM-LIFE-10' PARTIAL @(
    'src/core/IntentValidator.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/settlement/EscrowVault.sol',
    'src/asset/AssetRegistry.sol', 'src/settlement/SettlementEngine.sol',
    'src/resolution/ResolutionManager.sol', 'src/delegation/DelegationManager.sol',
    'src/automation/TimeExecutor.sol'
) @() @(
    'valid creation admission witness', 'funded escrow and asset inventory witness',
    'resolution decision witness', 'delegated lifecycle witness',
    'terminal settlement resource witness'
) CRITICAL 'Reachability of every lifecycle state and outcome requires a configured, funded, authorized multi-module stack; Core source alone is not a non-vacuity witness.'

Add-Decision 'CAEM-ATOM-04' PARTIAL @('src/resolution/ResolutionManager.sol') @() @(
    'decision consumption commit synchronized with terminal settlement'
) HIGH 'Resolution finalization also commits DecisionConsumed state in the same transaction, which is outside the declared synchronization set.'

Add-Decision 'CAEM-ATOM-05' PARTIAL @(
    'src/automation/TimeExecutor.sol', 'src/config/ProtocolConfigRegistry.sol',
    'src/delegation/DelegationManager.sol', 'src/delegation/SessionExecutor.sol',
    'src/delegation/SessionExecutorFactory.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/receipt/ATPReceipt.sol',
    $accessControl, $reentrancy, $safeErc20, $erc721
) @() @(
    'all CAEM-observable administrative and delegated writes', 'caught batch failure versus transaction revert',
    'callback and low-level call rollback', 'receipt projection rollback',
    'role and policy aggregate rollback'
) CRITICAL 'Failure-refines-stutter is a whole-observation property, while the declared footprint covers only the central settlement transaction chain.'

Add-Decision 'CAEM-ATOM-06' PARTIAL @(
    'src/config/ProtocolConfigRegistry.sol', 'src/delegation/DelegationManager.sol',
    'src/delegation/SessionExecutorFactory.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementEngine.sol', 'src/settlement/SettlementFeePolicy.sol',
    'src/asset/AssetRegistry.sol', 'src/receipt/ATPReceipt.sol',
    $accessControl, $reentrancy, $safeErc20
) @() @(
    'cross-contract reentrancy guard state', 'all shared aggregates reached from token callbacks',
    'settlement and asset replay state', 'session budget and config state',
    'resolution and receipt state', 'batch prefix success versus outer rollback'
) CRITICAL 'All-invariant callback and batch serialization cannot be reviewed from Core, TimeExecutor, SessionExecutor, and Vault alone; callbacks may enter the remaining public modules.'

Add-Decision 'CAEM-PAY-01' PARTIAL @($safeErc20) @() @(
    'optional-return transferFrom wrapper and low-level call behavior'
) HIGH 'Exact ingress uses SafeERC20 low-level optional-return semantics, which is part of the concrete call path.'

Add-Decision 'CAEM-PAY-04' PARTIAL @($math) @() @(
    'full-precision mulDiv seller-gross and fee rounding'
) HIGH 'Payout decomposition relies on the inherited Math.mulDiv implementation at integer boundaries.'

Add-Decision 'CAEM-PAY-05' PARTIAL @('src/core/AtomCore.sol') @() @(
    'refund cancel and expiry decision construction with zero seller share'
) HIGH 'Zero-fee outcomes originate in Core decision constructors before Engine arithmetic; FeePolicy alone does not select them.'

Add-Decision 'CAEM-PAY-06' PARTIAL @($math) @() @(
    'Math.mulDiv exact floor semantics and overflow behavior'
) HIGH 'The exact integer-rounding claim depends directly on OpenZeppelin Math.mulDiv.'

Add-Decision 'CAEM-PAY-07' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/core/AtomCore.sol', 'src/types/ATPTypes.sol'
) @('src/libraries/ATPConstants.sol') @(
    'duplicate fee-rate acceptance in SettlementEngine', 'Core fee snapshot hash admission',
    'FeeClass encoding', 'absence of fee-rate symbols in ATPConstants'
) CRITICAL 'Fee rates are defined by FeePolicy and independently accepted by Engine; Core admits the snapshot. ATPConstants contains no fee-rate symbol and is not a semantic rate source.'

Add-Decision 'CAEM-PAY-08' PARTIAL @($safeErc20) @() @(
    'optional-return transfer wrapper and recipient callback behavior'
) HIGH 'Exact egress executes through SafeERC20 and its low-level return-data policy.'

Add-Decision 'CAEM-PAY-09' PARTIAL @($safeErc20) @() @(
    'emergency transfer low-level call and exact post-transfer delta checks'
) HIGH 'The excess bound is local to Vault, but the successful hostile-token transfer path includes SafeERC20 semantics.'

Add-Decision 'CAEM-PAY-10' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/settlement/EscrowVault.sol'
) @() @(
    'snapshot treasury routing into payout legs', 'Vault recipient collision rejection'
) HIGH 'Snapshot creation and registry compatibility do not by themselves prove the actual Engine-to-Vault routing path.'

Add-Decision 'CAEM-PAY-11' PARTIAL @(
    'src/core/AtomCore.sol', 'src/automation/TimeExecutor.sol',
    'src/config/ProtocolConfigRegistry.sol', 'src/asset/AssetRegistry.sol',
    'src/delegation/DelegationManager.sol', 'src/delegation/SessionExecutor.sol',
    'src/resolution/ResolutionManager.sol', 'src/settlement/SettlementEngine.sol',
    'src/receipt/ATPReceipt.sol', $reentrancy, $safeErc20
) @() @(
    'cross-module callback entry surface', 'victim atom lifecycle and settlement replay state',
    'victim asset locks and session budgets', 'batch timeout entry',
    'low-level ERC20 callback and revert behavior', 'cross-contract reentrancy guards'
) CRITICAL 'A hostile token callback can invoke public functions in other ATP modules; Vault and token admission policy alone cannot establish victim-escrow isolation.'

Add-Decision 'CAEM-ASSET-03' PARTIAL @(
    'src/core/AtomCore.sol', 'src/resolution/ResolutionManager.sol'
) @() @('automatic disposition construction', 'adjudicated disposition validation and recording') HIGH 'Disposition quantities are originated by Core or ResolutionManager before Engine and Asset validation.'

Add-Decision 'CAEM-ASSET-05' PARTIAL @(
    'src/core/AtomCore.sol', 'src/config/ProtocolConfigRegistry.sol'
) @() @('snapshotted settlement-engine selection at reserve', 'immutable config lookup across rotation') HIGH 'The lock records an Engine selected by Core from the registry; Asset and Engine alone do not prove snapshot origin across rotation.'

Add-Decision 'CAEM-ASSET-07' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/settlement/EscrowVault.sol', $safeErc20
) @() @(
    'Core-finalized intermediate call state', 'Vault token callback before AssetRegistry.settle',
    'Engine call ordering between payout and entitlement commit'
) CRITICAL 'Entitlement-before-projection is sensitive to the terminal call order and token callbacks; Engine, Vault, and SafeERC20 are required to review the intermediate state.'

Add-Decision 'CAEM-DEL-02' PARTIAL @('src/libraries/ATPConstants.sol') @() @(
    'canonical delegated action bit assignments'
) HIGH 'Exactly-one-bit enforcement depends on the canonical action constants used by both Core and DelegationManager.'

Add-Decision 'CAEM-DEL-09' PARTIAL @('src/libraries/ATPConstants.sol') @() @(
    'BUY_CONFIRM_COMPLETION action identifier'
) HIGH 'Double opt-in includes the exact delegated completion action bit, defined outside the declared footprint.'

Add-Decision 'CAEM-DEL-10' PARTIAL @('src/libraries/ATPConstants.sol') @() @(
    'all five independent delegated action bit assignments'
) HIGH 'Action non-implication is a relationship among constants as well as Core dispatch and Manager validation.'

Add-Decision 'CAEM-DEL-11' PARTIAL @(
    'src/delegation/DelegationManager.sol', 'src/delegation/SessionExecutorFactory.sol', $clones
) @() @(
    'session delegate and token binding', 'deterministic executor construction and initialization',
    'minimal-proxy implementation binding'
) HIGH 'Fixed forwarding assumes an executor instance bound to a live session; the factory, manager readback, and clone semantics establish that provenance.'

Add-Decision 'CAEM-DEL-12' PARTIAL @($safeErc20) @() @(
    'forceApprove reset path', 'sweep transfer optional-return and callback behavior'
) HIGH 'Allowance zeroing and sweep execute through SafeERC20, including its fallback zero-then-approve path.'

Add-Decision 'CAEM-CFG-02' PARTIAL @(
    'src/core/AtomCore.sol', 'src/settlement/EscrowVault.sol',
    'src/asset/AssetRegistry.sol', 'src/settlement/SettlementFeePolicy.sol',
    'src/settlement/SettlementEngine.sol', 'src/delegation/DelegationManager.sol',
    'src/resolution/ResolutionManager.sol', 'src/libraries/ATPConstants.sol', $accessControl
) @() @(
    'each module immutable backlink getter', 'each exact contract role identifier and enforcement',
    'protocol version implementation on every module', 'AccessControl membership semantics'
) CRITICAL 'Registry-side readbacks are insufficient to establish that every module exposes and enforces the exact backlink, version, and role being checked.'

Add-Decision 'CAEM-CFG-05' PARTIAL @(
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
    'src/settlement/SettlementFeePolicy.sol', 'src/resolution/ResolutionManager.sol',
    'src/automation/TimeExecutor.sol'
) @() @(
    'old Vault and Asset availability', 'old fee snapshot and token operation',
    'old resolution decision path', 'permissionless timeout progress',
    'role token and chain liveness environment'
) CRITICAL 'Every old-config drain path crosses the omitted custody, asset, policy, resolution, and keeper components and remains conditional on external liveness assumptions.'

Add-Decision 'CAEM-CFG-06' PARTIAL @(
    'src/core/AtomCore.sol', 'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol'
) @() @('active atom counter', 'active escrow counter', 'active asset lock counter') HIGH 'Retirement reads three external aggregate counters; the producers and decrement sites are semantically required.'

Add-Decision 'CAEM-AUTH-01' PARTIAL @($accessControl) @() @(
    'onlyRole precondition', 'grantRole revokeRole and renounceRole membership transitions'
) HIGH 'The formula explicitly distinguishes extra AccessControl holders, so inherited membership and administration behavior is required.'

Add-Decision 'CAEM-AUTH-02' PARTIAL @($accessControl, $pausable) @() @(
    'role membership and administration', 'Pausable storage transition and guards'
) HIGH 'Pause authority combines registry role semantics with inherited pause-state mutation.'

Add-Decision 'CAEM-AUTH-03' PARTIAL @($accessControl) @() @(
    'policy admin and guardian role membership transitions'
) HIGH 'Disable-only authority depends on inherited role membership and administration in addition to FeePolicy branches.'

Add-Decision 'CAEM-AUTH-04' PARTIAL @(
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol', $accessControl
) @() @(
    'direct custody and lock endpoint guards', 'resolver and contract role membership semantics'
) HIGH 'To show a resolver cannot transfer funds or settle locks, the guarded Vault and Asset endpoints and AccessControl semantics must be included.'

Add-Decision 'CAEM-AUTH-05' PARTIAL @(
    'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
    'src/delegation/DelegationManager.sol', 'src/resolution/ResolutionManager.sol',
    'src/settlement/SettlementEngine.sol', 'src/settlement/SettlementFeePolicy.sol', $accessControl
) @() @(
    'complete RoleGranted RoleRevoked and RoleAdminChanged history for every deployment contract',
    'all human and contract role constants', 'grant revoke and renounce semantics',
    'fixed-block event reconstruction and negative membership readback'
) CRITICAL 'Deployment-wide allowlisting spans seven AccessControl deployments and off-chain event history; the script and registry alone cannot establish exclusivity.'

Add-Decision 'CAEM-REC-01' PARTIAL @($erc721) @() @(
    'base ERC721 mint existence check and ownership write', 'mint failure rollback'
) HIGH 'Single successful claim includes the inherited ERC721 mint transition, not only the receipt mapping writes.'

Add-Decision 'CAEM-REC-02' PARTIAL @($erc721) @() @(
    'base ERC721 owner storage update during mint'
) HIGH 'Root ownership is realized by the inherited ERC721 ownership mapping after receipt data is read.'

Add-Decision 'CAEM-REC-03' PARTIAL @($erc721) @() @(
    'transferFrom and both safeTransferFrom entrypoints', 'operator authorization path',
    'internal burn path through virtual update'
) CRITICAL 'Soulbound behavior overrides _update, but every inherited transfer and burn route that dispatches to it must be part of the semantic footprint.'

Add-Decision 'CAEM-REC-04' PARTIAL @(
    'src/settlement/SettlementEngine.sol', 'src/settlement/EscrowVault.sol', $erc721
) @() @(
    'settlement call order and rollback', 'token callback interleavings',
    'ERC721 mint and ownership failure behavior'
) HIGH 'Receipt noninterference spans the complete terminal resource path and inherited mint behavior, not just Core, Asset, and receipt-local storage.'

$catalogText = Get-Content -Raw -LiteralPath $catalogPath
$matches = @([regex]::Matches($catalogText, '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'))
if ($matches.Count -ne 83) { throw "expected 83 catalog rows, found $($matches.Count)" }

$claims = [System.Collections.Generic.List[object]]::new()
foreach ($match in $matches) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $clauseMatch = [regex]::Match($body, 'clause: (?<value>[^,]+),')
    $assumptionMatch = [regex]::Match($body, 'assumptions: \[(?<values>[^\]]*)\]')
    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    if (-not $clauseMatch.Success -or -not $assumptionMatch.Success -or -not $footprintMatch.Success) {
        throw "cannot parse catalog row: $id"
    }
    $assumptions = @(($assumptionMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $declared = @(($footprintMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $decision = $decisions[$id]
    if ($null -eq $decision) {
        $status = 'ADEQUATE'
        $required = @($declared)
        $symbols = @()
        $severity = 'NONE'
        $rationale = "The declared footprint covers the identified in-repo semantic implementation surface for $($clauseMatch.Groups['value'].Value); this is footprint adequacy only and the full claim remains OPEN."
    } else {
        $status = $decision.status
        $required = @($declared | Where-Object { $_ -notin $decision.omit })
        foreach ($path in $decision.extra) {
            if ($path -notin $required) { $required += $path }
        }
        $symbols = @($decision.symbols)
        $severity = $decision.severity
        $rationale = $decision.rationale
    }
    $missing = @($required | Where-Object { $_ -notin $declared })
    $declaredOnly = @($declared | Where-Object { $_ -notin $required })
    $claims.Add([pscustomobject][ordered]@{
        property_id = $id
        assumption_dependencies = $assumptions
        declared_paths = $declared
        semantically_required_paths = $required
        adequacy_status = $status
        missing_paths = $missing
        declared_but_not_required_paths = $declaredOnly
        missing_symbol_families = $symbols
        gap_severity = $severity
        rationale = $rationale
        reviewer_status = 'OPEN'
    })
}

$unknownDecisions = @($decisions.Keys | Where-Object { $_ -notin @($claims.property_id) })
if ($unknownDecisions.Count -ne 0) { throw "unknown decision IDs: $($unknownDecisions -join ', ')" }

$review = [pscustomobject][ordered]@{
    schema = 'atp-caem-semantic-footprint-review-v1'
    generated_utc_date = '2026-08-12'
    scope = 'F0 source-footprint adequacy review; not a proof and not a claim promotion'
    source_catalog_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $catalogPath).Hash.ToLowerInvariant()
    assumption_ledger_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $assumptionsPath).Hash.ToLowerInvariant()
    source_map_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $sourceMapPath).Hash.ToLowerInvariant()
    candidate_source_manifest_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $candidateSourceManifestPath).Hash.ToLowerInvariant()
    claim_count = 83
    all_full_claims_status = 'OPEN'
    claims = @($claims)
}

$json = $review | ConvertTo-Json -Depth 12
[System.IO.File]::WriteAllText($outputPath, $json + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Output "WROTE $outputPath claims=$($claims.Count)"
