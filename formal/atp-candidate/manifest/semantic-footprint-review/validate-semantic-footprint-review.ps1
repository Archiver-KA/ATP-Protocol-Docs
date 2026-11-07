[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$reviewDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$manifestDir = Split-Path -Parent $reviewDir
$candidateDir = Split-Path -Parent $manifestDir
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $manifestDir '..\..\..')).Path
$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$assumptionsPath = Join-Path $manifestDir 'assumptions.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$candidateSourceManifestPath = Join-Path $manifestDir 'candidate-source-manifest.sha256'
$sourceManifestVerifier = Join-Path $candidateDir 'toolchain\generate-source-manifest.ps1'
$reviewPath = Join-Path $reviewDir 'semantic-footprint-review.json'
$checksumPath = Join-Path $reviewDir 'semantic-footprint-review.sha256'

$errors = [System.Collections.Generic.List[string]]::new()
function Add-ValidationError([string]$Message) {
    $script:errors.Add($Message)
}

function Get-StringArray([object]$Value, [string]$Field, [string]$Id) {
    if ($null -eq $Value) {
        Add-ValidationError "$Id has null $Field"
        return @()
    }
    $values = @($Value)
    foreach ($item in $values) {
        if ($item -isnot [string] -or [string]::IsNullOrWhiteSpace([string]$item)) {
            Add-ValidationError "$Id has non-string or empty item in $Field"
        }
    }
    return @($values | ForEach-Object { [string]$_ })
}

function Assert-NoDuplicates([string[]]$Values, [string]$Field, [string]$Id) {
    foreach ($duplicate in @($Values | Group-Object -CaseSensitive | Where-Object Count -gt 1)) {
        Add-ValidationError "$Id has duplicate $Field item: $($duplicate.Name)"
    }
}

function Assert-ExactOrderedArray(
    [string[]]$Actual,
    [string[]]$Expected,
    [string]$Field,
    [string]$Id
) {
    if (($Actual -join "`n") -cne ($Expected -join "`n")) {
        Add-ValidationError (
            "$Id $Field mismatch; actual=[$($Actual -join ', ')] expected=[$($Expected -join ', ')]"
        )
    }
}

function Assert-RepositoryFile([string]$RelativePath, [string]$Id, [string]$Field) {
    if (
        [string]::IsNullOrWhiteSpace($RelativePath) -or
        $RelativePath.Contains('\') -or
        $RelativePath -notmatch '^(?:src|script|lib)/[A-Za-z0-9_./-]+$' -or
        $RelativePath -match '(?:^|/)\.\.(?:/|$)'
    ) {
        Add-ValidationError "$Id has unsafe or non-production $Field path: $RelativePath"
        return
    }
    $candidate = Join-Path $repoRoot ($RelativePath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        Add-ValidationError "$Id $Field path does not exist: $RelativePath"
        return
    }
    $resolved = (Resolve-Path -LiteralPath $candidate).Path
    $rootPrefix = $repoRoot.TrimEnd('\') + '\'
    if (-not $resolved.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        Add-ValidationError "$Id $Field path escapes repository root: $RelativePath"
    }
}

foreach ($requiredFile in @(
    $catalogPath, $assumptionsPath, $sourceMapPath, $candidateSourceManifestPath,
    $sourceManifestVerifier, $reviewPath, $checksumPath
)) {
    if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
        Add-ValidationError "required file is missing: $requiredFile"
    }
}
if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

# This verifier is read-only in -Verify mode and proves that the current src/script/lib/config
# input set still equals the candidate source manifest reviewed here.
try {
    & $sourceManifestVerifier -Verify | Out-Null
} catch {
    Add-ValidationError "candidate source manifest verification failed: $($_.Exception.Message)"
}

$catalogText = Get-Content -Raw -LiteralPath $catalogPath
$catalogMatches = @([regex]::Matches(
        $catalogText,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
$catalogIds = @($catalogMatches | ForEach-Object { $_.Groups['id'].Value })
$catalogDependencies = @{}
$catalogFootprints = @{}
$catalogStatuses = @{}
foreach ($match in $catalogMatches) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $dependencyMatch = [regex]::Match($body, 'assumptions: \[(?<values>[^\]]*)\]')
    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    $statusMatch = [regex]::Match($body, 'status: (?<value>[A-Z_]+)\s*$')
    if (-not $dependencyMatch.Success -or -not $footprintMatch.Success -or -not $statusMatch.Success) {
        Add-ValidationError "cannot parse catalog dependencies, footprint, or status: $id"
        continue
    }
    $catalogDependencies[$id] = @(($dependencyMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $catalogFootprints[$id] = @(($footprintMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $catalogStatuses[$id] = $statusMatch.Groups['value'].Value
}

if ($catalogIds.Count -ne 83 -or @($catalogIds | Sort-Object -Unique).Count -ne 83) {
    Add-ValidationError "property catalog must contain exactly 83 unique IDs"
}
foreach ($id in $catalogIds) {
    if ($catalogStatuses[$id] -ne 'OPEN') {
        Add-ValidationError "$id full catalog claim must remain OPEN"
    }
}

$assumptionText = Get-Content -Raw -LiteralPath $assumptionsPath
$knownAssumptions = @([regex]::Matches(
        $assumptionText,
        '(?m)^\s*- id: (?<id>ASM-[A-Z0-9-]+)\s*$'
    ) | ForEach-Object { $_.Groups['id'].Value })
if ($knownAssumptions.Count -ne 19 -or @($knownAssumptions | Sort-Object -Unique).Count -ne 19) {
    Add-ValidationError "assumption ledger must contain exactly 19 unique IDs"
}

$expectedAffects = @{}
foreach ($assumptionId in $knownAssumptions) { $expectedAffects[$assumptionId] = @() }
foreach ($id in $catalogIds) {
    foreach ($assumptionId in @($catalogDependencies[$id])) {
        if ($assumptionId -notin $knownAssumptions) {
            Add-ValidationError "$id references unknown assumption: $assumptionId"
        } else {
            $expectedAffects[$assumptionId] += $id
        }
    }
}
$assumptionBlocks = @([regex]::Matches(
        $assumptionText,
        '(?ms)^\s*- id: (?<id>ASM-[A-Z0-9-]+)\s*$.*?^\s+affects: \[(?<values>.*?)\]\s*$.*?^\s+status:'
    ))
if ($assumptionBlocks.Count -ne 19) {
    Add-ValidationError "could not parse all 19 assumption dependency blocks"
}
foreach ($block in $assumptionBlocks) {
    $assumptionId = $block.Groups['id'].Value
    $declaredAffects = @(($block.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ } | Sort-Object -Unique)
    $catalogAffects = @($expectedAffects[$assumptionId] | Sort-Object -Unique)
    if (($declaredAffects -join "`n") -cne ($catalogAffects -join "`n")) {
        Add-ValidationError "$assumptionId affects list differs from exact catalog dependencies"
    }
}

$sourceMap = @(Import-Csv -LiteralPath $sourceMapPath)
$sourceMapPairs = @($sourceMap | ForEach-Object { "$($_.property_id)|$($_.source_path)" })
if ($sourceMap.Count -ne 201) {
    Add-ValidationError "source-map.csv must retain exactly 201 rows"
}
foreach ($duplicate in @($sourceMapPairs | Group-Object -CaseSensitive | Where-Object Count -gt 1)) {
    Add-ValidationError "duplicate source-map pair: $($duplicate.Name)"
}
foreach ($row in $sourceMap) {
    if ($row.status -ne 'OPEN') {
        Add-ValidationError "source-map full gate must remain OPEN: $($row.property_id)|$($row.source_path)"
    }
}

try {
    $review = Get-Content -Raw -LiteralPath $reviewPath | ConvertFrom-Json
} catch {
    Add-ValidationError "review JSON cannot be parsed: $($_.Exception.Message)"
    $review = $null
}
if ($null -eq $review) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

$expectedTopFields = @(
    'schema', 'generated_utc_date', 'scope', 'source_catalog_sha256',
    'assumption_ledger_sha256', 'source_map_sha256',
    'candidate_source_manifest_sha256', 'claim_count', 'all_full_claims_status', 'claims'
)
$actualTopFields = @($review.PSObject.Properties.Name)
Assert-ExactOrderedArray $actualTopFields $expectedTopFields 'top-level fields' 'review'
if ($review.schema -cne 'atp-caem-semantic-footprint-review-v1') {
    Add-ValidationError "unsupported review schema: $($review.schema)"
}
if ($review.generated_utc_date -cne '2026-08-12') {
    Add-ValidationError "review date changed without an intentional schema update"
}
if ($review.scope -cne 'F0 source-footprint adequacy review; not a proof and not a claim promotion') {
    Add-ValidationError "review scope disclaimer is missing or changed"
}
if ([int]$review.claim_count -ne 83 -or $review.all_full_claims_status -cne 'OPEN') {
    Add-ValidationError "review must record exactly 83 claims and all full claims OPEN"
}

$expectedHashes = [ordered]@{
    source_catalog_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $catalogPath).Hash.ToLowerInvariant()
    assumption_ledger_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $assumptionsPath).Hash.ToLowerInvariant()
    source_map_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $sourceMapPath).Hash.ToLowerInvariant()
    candidate_source_manifest_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $candidateSourceManifestPath).Hash.ToLowerInvariant()
}
foreach ($field in $expectedHashes.Keys) {
    if ([string]$review.$field -cne $expectedHashes[$field]) {
        Add-ValidationError "$field does not bind the current reviewed input"
    }
}

$checksumLine = (Get-Content -Raw -LiteralPath $checksumPath).Trim()
$reviewHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $reviewPath).Hash.ToLowerInvariant()
if ($checksumLine -cne "$reviewHash  semantic-footprint-review.json") {
    Add-ValidationError "review checksum sidecar is stale or malformed"
}

$claims = @($review.claims)
$reviewIds = @($claims | ForEach-Object { [string]$_.property_id })
if ($claims.Count -ne 83 -or @($reviewIds | Sort-Object -Unique).Count -ne 83) {
    Add-ValidationError "review must contain exactly 83 unique claim rows"
}
Assert-ExactOrderedArray $reviewIds $catalogIds 'claim order and IDs' 'review'

$expectedClaimFields = @(
    'property_id', 'assumption_dependencies', 'declared_paths',
    'semantically_required_paths', 'adequacy_status', 'missing_paths',
    'declared_but_not_required_paths', 'missing_symbol_families',
    'gap_severity', 'rationale', 'reviewer_status'
)
$adequacyCounts = @{ ADEQUATE = 0; PARTIAL = 0; ABSTRACT_ONLY = 0 }
$severityCounts = @{ CRITICAL = 0; HIGH = 0; MEDIUM = 0; NONE = 0 }
$missingPathReferenceCount = 0
$declaredOnlyReferenceCount = 0

foreach ($claim in $claims) {
    $id = [string]$claim.property_id
    Assert-ExactOrderedArray @($claim.PSObject.Properties.Name) $expectedClaimFields 'claim fields' $id
    if ($id -notin $catalogIds) {
        Add-ValidationError "review contains unknown claim: $id"
        continue
    }
    $dependencies = @(Get-StringArray $claim.assumption_dependencies 'assumption_dependencies' $id)
    $declared = @(Get-StringArray $claim.declared_paths 'declared_paths' $id)
    $required = @(Get-StringArray $claim.semantically_required_paths 'semantically_required_paths' $id)
    $missing = @(Get-StringArray $claim.missing_paths 'missing_paths' $id)
    $declaredOnly = @(Get-StringArray $claim.declared_but_not_required_paths 'declared_but_not_required_paths' $id)
    $missingSymbols = @(Get-StringArray $claim.missing_symbol_families 'missing_symbol_families' $id)
    foreach ($pair in @(
        @{ values = $dependencies; field = 'assumption_dependencies' },
        @{ values = $declared; field = 'declared_paths' },
        @{ values = $required; field = 'semantically_required_paths' },
        @{ values = $missing; field = 'missing_paths' },
        @{ values = $declaredOnly; field = 'declared_but_not_required_paths' },
        @{ values = $missingSymbols; field = 'missing_symbol_families' }
    )) {
        Assert-NoDuplicates $pair.values $pair.field $id
    }
    Assert-ExactOrderedArray $dependencies @($catalogDependencies[$id]) 'assumption dependencies' $id
    Assert-ExactOrderedArray $declared @($catalogFootprints[$id]) 'declared paths' $id
    foreach ($dependency in $dependencies) {
        if ($dependency -notin $knownAssumptions) {
            Add-ValidationError "$id review references unknown assumption: $dependency"
        }
    }
    foreach ($path in @($declared + $required + $missing + $declaredOnly | Sort-Object -Unique)) {
        Assert-RepositoryFile $path $id 'review'
    }
    foreach ($path in $declared) {
        if ("$id|$path" -notin $sourceMapPairs) {
            Add-ValidationError "$id declared path has no exact source-map row: $path"
        }
    }
    $expectedMissing = @($required | Where-Object { $_ -notin $declared })
    $expectedDeclaredOnly = @($declared | Where-Object { $_ -notin $required })
    Assert-ExactOrderedArray $missing $expectedMissing 'missing_paths derivative' $id
    Assert-ExactOrderedArray $declaredOnly $expectedDeclaredOnly 'declared-only derivative' $id
    $missingPathReferenceCount += $missing.Count
    $declaredOnlyReferenceCount += $declaredOnly.Count

    $adequacy = [string]$claim.adequacy_status
    $severity = [string]$claim.gap_severity
    if ($adequacy -notin @('ADEQUATE', 'PARTIAL', 'ABSTRACT_ONLY')) {
        Add-ValidationError "$id has unsupported adequacy_status: $adequacy"
    } else {
        $adequacyCounts[$adequacy] += 1
    }
    if ($severity -notin @('CRITICAL', 'HIGH', 'MEDIUM', 'NONE')) {
        Add-ValidationError "$id has unsupported gap_severity: $severity"
    } else {
        $severityCounts[$severity] += 1
    }
    if ($adequacy -eq 'ADEQUATE') {
        if ($missing.Count -ne 0 -or $declaredOnly.Count -ne 0 -or $missingSymbols.Count -ne 0) {
            Add-ValidationError "$id ADEQUATE row cannot retain path or symbol gaps"
        }
        if ($severity -ne 'NONE') { Add-ValidationError "$id ADEQUATE row must use severity NONE" }
    } elseif ($adequacy -eq 'PARTIAL') {
        if ($missing.Count -eq 0 -or $missingSymbols.Count -eq 0) {
            Add-ValidationError "$id PARTIAL row requires concrete missing paths and symbol families"
        }
        if ($severity -eq 'NONE') { Add-ValidationError "$id PARTIAL row cannot use severity NONE" }
    } elseif ($adequacy -eq 'ABSTRACT_ONLY') {
        if ($missingSymbols.Count -eq 0) {
            Add-ValidationError "$id ABSTRACT_ONLY row requires missing theorem or environment symbols"
        }
        if ($severity -eq 'NONE') { Add-ValidationError "$id ABSTRACT_ONLY row cannot use severity NONE" }
    }
    if ([string]$claim.reviewer_status -cne 'OPEN') {
        Add-ValidationError "$id independent reviewer gate must remain OPEN"
    }
    $rationale = [string]$claim.rationale
    if ([string]::IsNullOrWhiteSpace($rationale) -or $rationale.Length -lt 48) {
        Add-ValidationError "$id rationale is missing or too short"
    }
    if ($rationale -match '(?i)\b(?:SOURCE_PROVED|BYTECODE_PROVED|FORMALLY_PROVED|CLOSED|DISCHARGED)\b') {
        Add-ValidationError "$id rationale contains a forbidden promotion label"
    }
}

if (
    $adequacyCounts.ADEQUATE -ne 30 -or $adequacyCounts.PARTIAL -ne 51 -or
    $adequacyCounts.ABSTRACT_ONLY -ne 2
) {
    Add-ValidationError (
        "frozen adequacy counts changed: ADEQUATE=$($adequacyCounts.ADEQUATE) " +
        "PARTIAL=$($adequacyCounts.PARTIAL) ABSTRACT_ONLY=$($adequacyCounts.ABSTRACT_ONLY)"
    )
}
if (
    $severityCounts.CRITICAL -ne 19 -or $severityCounts.HIGH -ne 34 -or
    $severityCounts.MEDIUM -ne 0 -or $severityCounts.NONE -ne 30
) {
    Add-ValidationError (
        "frozen severity counts changed: CRITICAL=$($severityCounts.CRITICAL) " +
        "HIGH=$($severityCounts.HIGH) MEDIUM=$($severityCounts.MEDIUM) NONE=$($severityCounts.NONE)"
    )
}
if ($missingPathReferenceCount -ne 203 -or $declaredOnlyReferenceCount -ne 1) {
    Add-ValidationError (
        "frozen path-gap counts changed: missing=$missingPathReferenceCount declared_only=$declaredOnlyReferenceCount"
    )
}

$abstractIds = @($claims | Where-Object adequacy_status -eq 'ABSTRACT_ONLY' |
    ForEach-Object property_id)
Assert-ExactOrderedArray $abstractIds @('CAEM-C4', 'CAEM-L1') 'ABSTRACT_ONLY claim set' 'review'

$mandatoryGapPaths = [ordered]@{
    'CAEM-R2' = @(
        'src/automation/TimeExecutor.sol', 'src/delegation/SessionExecutor.sol',
        'src/resolution/ResolutionManager.sol', 'src/settlement/SettlementFeePolicy.sol',
        'src/config/ProtocolConfigRegistry.sol', 'src/receipt/ATPReceipt.sol'
    )
    'CAEM-ATOM-06' = @(
        'src/settlement/SettlementEngine.sol', 'src/asset/AssetRegistry.sol',
        'src/delegation/DelegationManager.sol', 'src/config/ProtocolConfigRegistry.sol',
        'src/resolution/ResolutionManager.sol', 'src/settlement/SettlementFeePolicy.sol'
    )
    'CAEM-S5' = @(
        'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
        'src/settlement/SettlementFeePolicy.sol', 'src/resolution/ResolutionManager.sol',
        'src/settlement/SettlementEngine.sol'
    )
    'CAEM-PAY-11' = @(
        'src/core/AtomCore.sol', 'src/settlement/SettlementEngine.sol',
        'src/asset/AssetRegistry.sol', 'src/delegation/SessionExecutor.sol'
    )
    'CAEM-AUTH-05' = @(
        'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol',
        'src/delegation/DelegationManager.sol', 'src/resolution/ResolutionManager.sol',
        'src/settlement/SettlementEngine.sol', 'src/settlement/SettlementFeePolicy.sol'
    )
    'CAEM-PAY-07' = @(
        'src/settlement/SettlementEngine.sol', 'src/core/AtomCore.sol', 'src/types/ATPTypes.sol'
    )
    'CAEM-ASSET-07' = @(
        'src/settlement/SettlementEngine.sol', 'src/settlement/EscrowVault.sol',
        'lib/openzeppelin-contracts/contracts/token/ERC20/utils/SafeERC20.sol'
    )
    'CAEM-REC-03' = @('lib/openzeppelin-contracts/contracts/token/ERC721/ERC721.sol')
    'CAEM-CFG-06' = @(
        'src/core/AtomCore.sol', 'src/settlement/EscrowVault.sol', 'src/asset/AssetRegistry.sol'
    )
}
foreach ($id in $mandatoryGapPaths.Keys) {
    $claim = @($claims | Where-Object property_id -ceq $id)
    if ($claim.Count -ne 1) {
        Add-ValidationError "mandatory gap row missing or duplicated: $id"
        continue
    }
    if ($claim[0].adequacy_status -eq 'ADEQUATE') {
        Add-ValidationError "$id cannot be ADEQUATE while the confirmed semantic gap remains"
    }
    foreach ($path in $mandatoryGapPaths[$id]) {
        if ($path -notin @($claim[0].missing_paths)) {
            Add-ValidationError "$id must retain confirmed missing path: $path"
        }
    }
}

$pay07 = @($claims | Where-Object property_id -ceq 'CAEM-PAY-07')
if (
    $pay07.Count -ne 1 -or
    @($pay07[0].declared_but_not_required_paths).Count -ne 1 -or
    @($pay07[0].declared_but_not_required_paths)[0] -cne 'src/libraries/ATPConstants.sol'
) {
    Add-ValidationError "CAEM-PAY-07 must record ATPConstants as declared but not a fee-rate source"
}

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output (
    "SEMANTIC_FOOTPRINT_REVIEW_OK claims=83 adequate=30 partial=51 abstract_only=2 " +
    "critical=19 high=34 missing_path_refs=203 declared_only_refs=1 full_claims=OPEN"
)
